# Thiết kế default và failure state

## Mục tiêu và cách thực hành

Đây là **bài thực hành tổng hợp** thuộc phạm vi thiết kế hệ thống an toàn: vận dụng *secure defaults*, *fail securely*, *least privilege*, *complete mediation*, *defense in depth*, giới hạn vùng ảnh hưởng và kiểm soát ranh giới tin cậy trước khi xây dựng hoặc triển khai dịch vụ.

Sau bài học, người học có thể:

1. Biến câu “mặc định an toàn” thành **các giá trị cấu hình và quyết định có thể kiểm thử**, không chỉ là một khẩu hiệu.
2. Thiết kế **failure states tường minh** cho request đồng bộ và workflow bất đồng bộ; phân biệt lỗi xác thực, lỗi quyền, trạng thái tạm thời không thể đánh giá, kết quả side effect chưa rõ và lỗi vĩnh viễn.
3. Lập threat model với nguồn danh tính, ranh giới tenant, quyền đọc/ghi dữ liệu, KMS, queue, storage và audit; xác định các bất biến không được phá ngay cả trong partial failure.
4. Xây **state machine có trạng thái, phép chuyển, điều kiện bảo vệ, hạn chót, quyền hủy và cơ chế reconcile**.
5. Thiết kế API, job queue, idempotency, admission control, execution-time grant, timeout/retry, output retention và safe rollback.
6. Viết test cho **mặc định**, **từng đường lỗi**, **race condition**, **queue duplicate**, **đứt kết nối**, **thay đổi quyền** và **phục hồi** bằng dữ liệu thử nghiệm.
7. Đưa ra một ADR và bộ tiêu chí nghiệm thu có thể chứng minh rằng **khi hệ thống lỗi, không có một thao tác được bảo vệ nào tự trở thành ALLOW**.

**Phương pháp:** Các bước thực hành dùng một dịch vụ giả định, có TypeScript, PostgreSQL, HTTP, YAML và Mermaid nhằm giúp thiết kế và kiểm thử. Mã là **pseudocode có chủ ý**, có thể cần điều chỉnh theo framework/SDK thực tế; không đưa nguyên ví dụ vào production khi chưa hoàn thiện identity, IAM, schema, transaction và audit.

## 1. Bài toán: dịch vụ xuất hồ sơ an toàn

### 1.1. Mô tả nghiệp vụ

Một SaaS cung cấp **Secure Export Service**. Người dùng có tài khoản thuộc một tổ chức (*tenant*), được quyền tạo yêu cầu xuất hồ sơ của các dự án mà họ sở hữu hoặc được chia sẻ. Với hồ sơ nhạy cảm, người dùng phải thực hiện step-up authentication và có phê duyệt.

Luồng dự kiến:

1. User đăng nhập và gửi yêu cầu `POST /v1/exports`.
2. API xác minh actor, tenant, action, project ACL và mức độ nhạy cảm.
3. API kiểm quota và ghi **ý định xuất đã được duyệt** vào DB, kèm job/outbox.
4. Worker nhận thông báo, lấy job từ DB và **kiểm lại quyền ở thời điểm thực hiện**.
5. Worker lấy dữ liệu qua data access được giới hạn, tạo tệp đã mã hóa và lưu vào storage riêng theo tenant/job.
6. Khi outcome và audit đạt yêu cầu, API cho actor đã được xác thực lấy một liên kết tải ngắn hạn.
7. Job có cơ chế hủy, hết hạn, reconcile khi mất ACK, xóa staging/output theo retention policy.

Không tồn tại “một nút export tất cả tenant” chỉ vì backend hoặc worker nằm trong mạng nội bộ.

### 1.2. Dữ liệu và phân loại

| Đối tượng | Ví dụ | Phân loại |
| --- | --- | --- |
| Metadata project | ID, tên, số lượng hợp đồng đã cho phép | INTERNAL |
| Document | Hồ sơ và tệp đính kèm của project | INTERNAL/RESTRICTED |
| Export request | actor, tenant, project, mục đích, scope | INTERNAL |
| Approval/grant | Quyền xác thực cho action cụ thể | SECURITY-SENSITIVE |
| Export archive | Bản sao đã tổng hợp nhiều hồ sơ | Phải thừa hưởng phân loại cao nhất |
| Token/KMS credential | Quyền ký/giải mã | SECRET |
| Audit record | Actor/action/decision/outcome | SECURITY-SENSITIVE, tối thiểu PII |

Trong bài tập, mọi ID và dữ liệu là **giả định**. Người học nên dùng synthetic tenants A/B và không dùng dữ liệu hoặc keys thật.

### 1.3. Vai trò

- **Tenant viewer:** chỉ đọc tài liệu được cấp, không tự động xuất hàng loạt.
- **Project editor:** đọc/sửa trong phạm vi project có ACL.
- **Project export manager:** có thể đề nghị export sau khi các điều kiện policy đạt.
- **Approval officer:** phê duyệt một export cụ thể; có thể cần tách người yêu cầu.
- **Export Worker:** workload có identity riêng, không mặc nhiên mang quyền của user.
- **Platform operator:** vận hành hạ tầng; không mặc nhiên đọc customer exports.
- **Auditor:** truy cập evidence có scope, không có quyền sửa/xóa lịch sử.

Các vai trò trên **không thay quyền theo đối tượng**: manager tenant A không được xuất hồ sơ tenant B chỉ vì có cùng tên role.

### 1.4. Những ràng buộc phi chức năng

| Yêu cầu | Kết quả cần thiết kế |
| --- | --- |
| Không lộ cross-tenant | Kể cả trên GraphQL, cache, queue, CLI, storage |
| Không công khai dữ liệu khi dependency lỗi | Không sinh public URL hoặc plaintext fallback |
| Idempotent theo ý định | Retry cùng request không tạo nhiều logical exports |
| Có hạn mức theo actor/tenant/cost | Không một tenant làm cạn mọi worker |
| Audit có thể đối chiếu | Policy decision, enforcement và business outcome |
| Giới hạn retention | Staging, output và audit có purpose/expiry rõ |
| Vận hành khi lỗi tạm thời | Pending/degraded trạng thái có thời hạn, không fail-open |
| Có thể khôi phục | Known-good configs, backup/restore và reconcile |

### 1.5. “Happy path” không phải đầu bài đầy đủ

Một sơ đồ chỉ có `REQUEST → RUNNING → COMPLETED` bỏ qua các trạng thái **không thể xác minh quyền**, **đợi approval**, **worker chết**, **KMS mất kết nối**, **storage đã ghi nhưng DB chưa commit**, **audit unavailable**, **quyền bị thu hồi**, **job bị hủy khi đang chạy**. Những trạng thái đó chính là trọng tâm của bài.

## 2. Phân tích trust boundary trước khi viết default

### 2.1. Sơ đồ hệ thống

```mermaid
flowchart TB
    USER["Browser / partner<br/>untrusted requests"]
    GW["Gateway<br/>TLS, AuthN, coarse limits"]
    API["Export API<br/>resource PEP + admission"]
    IAM["Identity / grants authority"]
    PDP["Policy evaluator"]
    DB[("Jobs + scoped data<br/>transaction boundary")]
    OUT[("Transactional outbox")]
    WORK["Export Worker<br/>execution-time PEP"]
    KMS["KMS / encryption key scope"]
    OBJ[("Private object storage")]
    AUD[("Independent security audit")]
    USER --> GW
    GW --> API
    API --> IAM
    API --> PDP
    API --> DB
    API --> OUT
    OUT --> WORK
    WORK --> IAM
    WORK --> PDP
    WORK --> DB
    WORK --> KMS
    WORK --> OBJ
    API -. "decision/outcome" .-> AUD
    WORK -. "execution/outcome" .-> AUD
```

### 2.2. Trust không tự đi cùng network path

| Nguồn dữ liệu/decision | Mức độ tin cậy | Phải xác minh |
| --- | --- | --- |
| Client `tenantId`, `isAdmin`, `approved` | Không tin | Không dùng làm nguồn cấp quyền |
| Identity từ Gateway | Có thể tin khi có authenticated service contract | Issuer, audience, expiry, delegated context |
| Resource owner/tenant từ DB | Authoritative theo mô hình | Tenant scope, phiên bản, isolation/permissions |
| PDP `PERMIT` | Có điều kiện | Authenticated origin, version, input binding, obligations |
| Queue message | Chỉ là thông báo | Producer và job/grant được đọc từ authority |
| Worker identity | Chứng minh workload | Không tự chứng minh user/resource permission |
| KMS `Decrypt` thành công | Chỉ chứng minh key grant | Không đồng nghĩa actor được phép export |
| Object storage receipt | Có thể xác nhận write | Cần verify checksum/key/tenant và final status |
| Audit append ACK | Có thể là receipt | Cần phân biệt accepted vs durable |

### 2.3. Threat model giả định foothold

Giả định attacker chiếm một trong các vị trí:

1. Web client gửi dữ liệu tùy ý.
2. API endpoint có lỗi phân quyền trên ID.
3. Queue producer gửi duplicate/forged message.
4. Worker process bị compromise.
5. Policy/cache có attributes cũ.
6. Operator dùng emergency override ngoài phạm vi.

Đối với mỗi vị trí, hỏi: attacker có thể **đọc tài liệu tenant khác, tạo public URL, giải mã full data, sửa grant, xóa audit/backup hay làm cạn resources** không? Thiết kế default và failure states phải giảm các đường tác động đó.

### 2.4. Những bất biến bắt buộc

```text
INV-01: No cross-tenant read/write/export without explicit verified grant.
INV-02: Unknown principal/resource/action/approval => no privileged effect.
INV-03: A policy ERROR/UNAVAILABLE is never equivalent to PERMIT.
INV-04: No export side effect before current authorization + obligations.
INV-05: Worker identity alone never implies user delegation.
INV-06: Every retry maps to one stable logical business intent.
INV-07: A failed/unknown storage operation cannot produce a public URL.
INV-08: No decrypted plaintext fallback when KMS/storage is unavailable.
INV-09: All data copies and output links retain tenant/scope/expiry.
INV-10: Denied actions have no protected DB/queue/storage side effects.
INV-11: Revoked/expired sensitive grants do not authorize new executions.
INV-12: Mandatory audit failure never silently bypasses audit obligations.
INV-13: Unavailable quotas cannot become unlimited for expensive exports.
INV-14: Cancel/expiry does not falsely claim reversal of external effects.
INV-15: Recovery/rollback does not restore unrestricted credentials.
```

### 2.5. Hard constraints và lựa chọn

Một số yêu cầu là **hard security constraints**: không đọc tenant B, không đưa plaintext lên public storage, không cấp admin khi quyền chưa được xác minh. Các lựa chọn khác là tradeoff: trả `503` hay `202 PENDING` khi PDP tạm lỗi, TTL cache read-only bao lâu, retry budget, thời gian chờ phê duyệt.

Không tối ưu availability bằng cách đổi một hard constraint thành “nên làm nếu được”.

## 3. Định nghĩa secure default trước khi xảy ra lỗi

### 3.1. Default là gì?

**Secure default** là hành vi ở trạng thái chưa được cấu hình, chưa có quyền hoặc khi người dùng chưa chỉ định tùy chọn: hệ thống chọn phạm vi truy cập nhỏ nhất đáp ứng use case, không tự mở rộng đặc quyền.

Default khác với **failure handling**: default xử lý các giá trị vắng mặt/bình thường; failure handling xử lý dependency bất thường, lỗi giao thức, timeout hoặc outcome chưa rõ. Hai phần có thể cùng dẫn đến DENY nhưng **không nên bị gộp trong một boolean**.

### 3.2. Bảng default phải có giá trị cụ thể

| Thuộc tính | Default cần triển khai | Không được mặc định |
| --- | --- | --- |
| API authentication | Bắt buộc verified actor cho export | Anonymous export |
| Tenant selection | Từ verified principal + authoritative resource | Header/body `tenantId` tùy chọn |
| Resource ACL | DENY nếu thiếu grant | “Trong mạng nội bộ nên ALLOW” |
| Unknown action | `NOT_APPLICABLE` → không effect | ALLOW fallback |
| Approval | Không có approval valid → không xử lý restricted export | Boolean client `approved=true` |
| Export scope | Chỉ approved project/resources | Toàn bộ tenant nếu field rỗng |
| Data fields | Danh sách cho phép theo classification | `SELECT *`/export all |
| Object storage | Private, encrypted, scoped prefix | Public bucket/ACL |
| Link TTL | Ngắn theo policy và data class | Không hết hạn |
| Queue retry | Hữu hạn, backoff/jitter, same intent | Infinite/renew grant |
| Unknown job status | Không phát URL; cần reconcile | Coi như COMPLETED |
| Quota | Bounded per actor/tenant/cost | Unlimited |
| Timeout | Bounded deadline | Chờ vô hạn |
| Audit | Structured, min-PII; mandatory cho action nhạy cảm | Tắt khi thiếu config |
| Logs | Không raw secrets, tokens, documents | Debug full request body |
| Config/feature flag | Enforcement enabled; guarded override | `ALLOW_ALL=true` |
| Error response | Safe generic text, correlation ID | Stack trace, SQL/PII |
| Backup/IAM | Workload least privilege | Shared root credentials |

### 3.3. Biến defaults thành code/config được kiểm

```yaml
# Pseudoconfig: tên trường minh họa, không phải framework config.
security:
  authenticationRequired: true
  authorizationDefault: DENY
  unknownActionDecision: NOT_APPLICABLE
  failOnInvalidPolicy: true
  allowClientTenantOverride: false
  requireExecutionTimeGrant: true
  privateStorageOnly: true
  encryptionRequired: true
  sensitiveActionAuditRequired: true
  allowGlobalAdminFallback: false

export:
  defaultScope: APPROVED_RESOURCES_ONLY
  maxConcurrentJobsPerTenant: 3
  maxDocumentsPerJob: 1000
  maxProcessingSeconds: 900
  stagingRetentionHours: 24
  outputRetentionHours: 48
  downloadUrlTtlSeconds: 300
  maxAutomaticAttempts: 4
```

Các giá trị thời gian/hạn mức là **ví dụ dùng trong bài tập**, không là chuẩn áp dụng cho mọi sản phẩm. Đặc biệt, việc đặt config key thành `authenticationRequired=true` không tự thực thi nếu runtime không validate và enforce.

### 3.4. Phân biệt default an toàn và default phá usability

Một hệ thống không nên “DENY tất cả và coi như xong”. Khi quyền hợp lệ bị thiếu cấu hình, trả trạng thái rõ (có thể xin quyền/approval), có runbook, không âm thầm trở lại root. Defaults phải đi cùng positive tests cho use case chính.

### 3.5. Default với input vắng mặt

```text
missing projectId        -> INVALID_REQUEST, no job
missing purpose          -> INVALID_REQUEST, no job (if required)
missing explicit scope   -> approved-resource scope only
missing approvalRef      -> AWAITING_APPROVAL or deny, no execution
unknown classification  -> RESTRICTED handling, not PUBLIC
missing job idempotency  -> reject if API requires stable client key
unknown actor tenant    -> no effect, not choose first available tenant
unknown URL destination -> never arbitrary external destination
```

Không mọi trường thiếu đều là lỗi hệ thống: nếu `scope` được phép bỏ qua, chọn **scope tối thiểu đã kiểm**, không tự gán quyền rộng.

### 3.6. Checklist trước khi viết implementation

- [ ] Mỗi default có owner và nơi enforce cụ thể.
- [ ] Có negative test cho client không gửi hoặc gửi giá trị giả.
- [ ] Có positive test chứng minh actor hợp lệ vẫn tạo được export.
- [ ] Mọi hard constraint tồn tại cả khi config bị thiếu.
- [ ] Có behavior cho invalid config lúc startup và reload.
- [ ] Không có silent fallback từ `DENY` sang `ALLOW`.

## 4. Failure state phải là dữ liệu có ý nghĩa, không chỉ exception

### 4.1. Các nhóm lỗi

| Nhóm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Input invalid | Thiếu project ID | Không đủ yêu cầu hợp lệ |
| Unauthenticated | Token thiếu/sai issuer | Chưa biết actor đáng tin |
| Forbidden | Actor không có resource grant | Đã quyết định không cho |
| Policy indeterminate | PDP/PIP timeout | Không thể xác nhận quyền |
| Precondition missing | Approval/quota/step-up chưa đạt | Chưa được thực hiện |
| Conflict | ACL/state/version thay đổi | Cần cập nhật/retry có kiểm |
| Transient dependency | KMS/DB/storage tạm unavailable | Defer/retry trong hạn |
| Permanent dependency | Không có permission, dữ liệu không tồn tại | Không retry vô hạn |
| Unknown outcome | Side effect có thể đã commit nhưng ACK mất | Phải reconcile trước retry |
| User cancellation | User hủy job | Chỉ hủy khi semantics cho phép |
| Expiry | Grant/job deadline hết hạn | Không tự gia hạn quyền |
| Security incident | Credential/key bị nghi compromise | Isolate/revoke, không bypass |

### 4.2. Lỗi ở tầng API và trạng thái job không giống nhau

Một request bị `401`/`403` có thể chưa tạo job. Một job đã được nhận có thể chuyển `AWAITING_APPROVAL`, `QUEUED`, `RUNNING`, `RETRY_WAIT`, `AWAITING_RECONCILIATION`, `FAILED_FINAL`. Không ghi job `COMPLETED` chỉ vì API đã trả `202 Accepted`.

### 4.3. “Unknown outcome” là trạng thái thật

Ví dụ: worker upload object thành công, response/ACK bị mất. Worker **không biết** upload đã hoàn tất; DB có thể chưa ghi `COMPLETED`.

Sai: `catch(timeout) { markFailed(); retryWithNewObjectName(); }` — tạo nhiều bản sao hoặc leak.

Đúng về nguyên tắc: ghi **stable object key**, trạng thái `AWAITING_RECONCILIATION`, kiểm object existence/checksum/provenance với quyền phù hợp rồi quyết định finalize/retry/cleanup.

### 4.4. Đừng dùng một generic catch cho mọi lỗi

```ts
// Phản ví dụ: vừa che bug vừa có thể tạo quyền hoặc side effect sai.
try {
  await exportService.process(input);
} catch {
  return {status: "COMPLETED"};
}
```

Tách error taxonomy: authorization failure, contract failure, transient fault, irreversible effect uncertain, expired/cancelled và internal invariant violation. Mỗi loại có **state transition, HTTP semantics, retry, audit và recovery** riêng.

### 4.5. Trạng thái cuối và trạng thái chưa kết thúc

Trong bài tập:

- `COMPLETED`: output được xác minh, final audit requirement đã đạt; link chỉ được phát sau final authorization.
- `DENIED`: policy từ chối, không có protected effect.
- `FAILED_FINAL`: lỗi không thể retry theo policy, xử lý cleanup và evidence.
- `CANCELLED`: không có execution mới; nếu output đã tạo phải revoke/cleanup theo contract.
- `EXPIRED`: deadline/grant hết hạn, không tự chuyển về QUEUED.
- `AWAITING_RECONCILIATION`: chưa biết side effect đã xảy ra; **không gọi trạng thái này là FAILED_FINAL hay COMPLETED**.

### 4.6. Nguyên tắc an toàn

Một state machine tốt bảo đảm: **trạng thái thiếu thông tin không được phép chuyển trực tiếp thành hành động có quyền cao hơn**. Trạng thái có thể là `PENDING` hoặc trả lỗi availability, nhưng quyền vẫn phải được xác minh trước side effect.

## 5. Mô hình hai state machines: quyền và workflow

### 5.1. Authorization decision state

```mermaid
stateDiagram-v2
    [*] --> UNVERIFIED
    UNVERIFIED --> REJECTED: Invalid or missing identity
    UNVERIFIED --> EVALUATING: Verified actor and resource
    EVALUATING --> DENIED: Policy DENY / NOT_APPLICABLE
    EVALUATING --> INDETERMINATE: PDP/PIP error
    EVALUATING --> AWAITING_OBLIGATIONS: PERMIT with obligations
    EVALUATING --> PERMITTED: PERMIT without obligations
    AWAITING_OBLIGATIONS --> PERMITTED: Verified step-up / approval
    AWAITING_OBLIGATIONS --> DENIED: Expired / rejected
    INDETERMINATE --> EVALUATING: Bounded retry with fresh context
    PERMITTED --> [*]
    DENIED --> [*]
    REJECTED --> [*]
```

`PERMITTED` chỉ nói **có quyết định tại scope/version được kiểm**. Nó không có nghĩa workflow đã hoàn thành, và không bảo vệ khỏi TOCTOU nếu quyền/trạng thái đổi.

### 5.2. Export job state machine

```mermaid
stateDiagram-v2
    [*] --> AWAITING_APPROVAL: Valid pending request
    [*] --> QUEUED: Approved admission committed
    AWAITING_APPROVAL --> QUEUED: Verified approval + fresh policy
    AWAITING_APPROVAL --> DENIED: Rejected / revoked
    AWAITING_APPROVAL --> EXPIRED: Approval deadline
    QUEUED --> RUNNING: Atomic claim + current job grant
    QUEUED --> DENIED: Grant revoked before claim
    QUEUED --> CANCELLED: Cancel accepted
    QUEUED --> EXPIRED: Grant/job deadline
    RUNNING --> DENIED: Execution-time PEP denies before protected effect
    RUNNING --> RETRY_WAIT: Retryable fault, no unknown side effect
    RUNNING --> AWAITING_RECONCILIATION: Ambiguous side effect
    RUNNING --> PENDING_AUDIT: Output staged, audit receipt pending
    RUNNING --> COMPLETED: Verified output + audit requirements met
    RUNNING --> FAILED_FINAL: Permanent error
    RUNNING --> CANCEL_REQUESTED: Cancel during execution
    RETRY_WAIT --> QUEUED: Backoff + valid grant + retry budget
    RETRY_WAIT --> EXPIRED: Deadline or grant expired
    AWAITING_RECONCILIATION --> PENDING_AUDIT: Output found and verified
    AWAITING_RECONCILIATION --> RETRY_WAIT: Safely confirmed no effect
    AWAITING_RECONCILIATION --> FAILED_FINAL: Reconcile proves unrecoverable
    PENDING_AUDIT --> COMPLETED: Required audit durable receipt
    PENDING_AUDIT --> FAILED_FINAL: Policy deadline + safe cleanup
    CANCEL_REQUESTED --> CANCELLED: No further side effects + cleanup
    CANCEL_REQUESTED --> AWAITING_RECONCILIATION: Outcome uncertain
    COMPLETED --> [*]
    DENIED --> [*]
    FAILED_FINAL --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Đây là **mô hình gợi ý để làm bài**, không phải toàn bộ implementation. Một hệ thống production có thể cần thêm `FINALIZING`, `CLEANUP_PENDING` hoặc `QUARANTINED`; phải giữ invariants và giới hạn thời gian cho những trạng thái treo.

### 5.3. Tránh nhiều nghĩa cho cùng tên

`FAILED` thường mơ hồ: có thể chưa ghi gì, đã upload nhưng ACK mất, hay bị DENY. Đặt tên rõ:

- `FAILED_FINAL` = lỗi đã xác định và cleanup contract.
- `RETRY_WAIT` = chưa có side effect chưa rõ, retry trong budget.
- `AWAITING_RECONCILIATION` = **không biết** outcome.
- `DENIED` = quyết định chính sách, không phải lỗi kỹ thuật.

### 5.4. Transition guard

Mọi chuyển từ state chưa có output sang tạo output cần:

1. Verified current worker identity.
2. Verified tenant/resource/action job grant.
3. Current policy decision/obligations theo risk.
4. Available quota/concurrency reservation.
5. Known idempotency identity.
6. Storage/KMS scope đúng.
7. No cancellation/expiry và valid state/version.

### 5.5. Không tự đảo trạng thái cuối

Một `COMPLETED` không nên tự quay `QUEUED` khi scheduler retry. Một `DENIED` không tự quay `QUEUED` vì PDP phục hồi: cần **request/approval mới hoặc authorized re-evaluation transition**. Một `CANCELLED` không được âm thầm tiếp tục tạo output.

### 5.6. Atomic transition

State transition nên là **compare-and-set** trên `status + version/lease`, không chỉ `UPDATE jobs SET status='RUNNING' WHERE id=?`. Hai workers claim cùng lúc không được cùng thực thi protected effect.

## 6. Ma trận chuyển trạng thái và trách nhiệm

| From | Event/guard | To | Bảo đảm |
| --- | --- | --- | --- |
| Không có job | Input/AuthN sai | Không tạo job | No audit-only privileged effect |
| Không có job | AuthZ DENY | Không tạo job hoặc DENIED record tối thiểu | Không enqueue |
| Không có job | Need approval hợp lệ | AWAITING_APPROVAL | Không tạo output |
| Không có job | Policy PERMIT + obligations OK + DB commit | QUEUED | Có durable intent |
| AWAITING_APPROVAL | Approval được verify và fresh policy | QUEUED | Bind đúng actor/scope/version |
| AWAITING_APPROVAL | Approval bị từ chối | DENIED | Không chạy worker |
| QUEUED | Worker claim + grant valid | RUNNING | Single lease/current grant |
| QUEUED | Grant hết hạn | EXPIRED | Không tự gia hạn |
| RUNNING | KMS outage trước effect | RETRY_WAIT | Không plaintext fallback |
| RUNNING | Storage ACK mơ hồ | AWAITING_RECONCILIATION | Không tạo URL |
| RUNNING | Output staged, audit cần receipt | PENDING_AUDIT | Output chưa public |
| PENDING_AUDIT | Durable audit receipt | COMPLETED | Finalize theo policy |
| RUNNING | Permanent schema/security error | FAILED_FINAL | Alert/cleanup bounded |
| RUNNING | Cancel khi đã có upload in-flight | CANCEL_REQUESTED/RECONCILIATION | Không giả đã undo |
| RETRY_WAIT | Retry budget + grant còn valid | QUEUED | Same intent, no permission renewal |
| RETRY_WAIT | Deadline hết | EXPIRED/FAILED_FINAL | Hết quyền chạy |
| ANY active | Suspicious credential/incident | Quarantine/defer theo policy | Không fail-open |

**Bài tập nhỏ:** Với mỗi hàng, xác định *ai* có quyền thực hiện transition, *điều kiện* nào được kiểm ở DB và *event audit* nào cần ghi. Không để bất kỳ worker nào gửi `status=COMPLETED` qua một API tự do không kiểm principal và state.

## 7. Thiết kế hợp đồng API: rõ quyết định, rõ outcome

### 7.1. API giả định

```text
POST   /v1/exports
GET    /v1/exports/{jobId}
POST   /v1/exports/{jobId}/cancel
GET    /v1/exports/{jobId}/download
POST   /v1/exports/{jobId}/approve  (approval officer only)
```

Mỗi endpoint được gắn **function permission và resource permission**; `GET status` cũng cần kiểm tenant/owner hoặc delegated audit scope. Không để user đoán job ID rồi theo dõi export của tổ chức khác.

### 7.2. Request tối thiểu

```http
POST /v1/exports HTTP/1.1
Authorization: Bearer <verified-by-gateway>
Idempotency-Key: req-8dd0b6b2-demo
Content-Type: application/json

{
  "projectRef": "project-A-17",
  "requestedScope": "PERMITTED_DOCUMENTS",
  "purpose": "CUSTOMER_REQUEST"
}
```

Token, key và ID ở đây **chỉ minh họa**. Client-provided `projectRef` là selector, **không phải chứng minh ownership**. `Idempotency-Key` là tham chiếu để deduplicate intent; không cho phép bỏ qua AuthZ.

### 7.3. Accepted response

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/exports/job-A-19

{
  "jobRef": "job-A-19",
  "status": "QUEUED",
  "statusUrl": "/v1/exports/job-A-19"
}
```

`202 Accepted` nghĩa là **đã ghi bền vững ý định xử lý và sẽ xử lý theo workflow**, không có nghĩa tệp đã được tạo hay link đã được cấp. Không trả `COMPLETED` khi chỉ mới enqueue.

### 7.4. Những lỗi HTTP cần phân biệt

| Trường hợp | Phản hồi gợi ý | Side effect |
| --- | --- | --- |
| Thiếu token hoặc token không hợp lệ | 401 | Không tạo job |
| Actor xác thực nhưng không được quyền | 403 hoặc 404 conceal existence | Không tạo job |
| Resource không tồn tại/không được tiết lộ | 404 | Không tạo job |
| Request thiếu/invalid fields | 400/422 | Không tạo job |
| Cùng idempotency key, intent khác | 409 | Không tạo job mới |
| Project/ACL version conflict | 409 | Không commit |
| Đạt quota | 429 (kèm bounded retry hint) | Không vượt reservation |
| Policy/PIP unavailable, chưa có decision valid | 503 hoặc pending theo contract | Không privileged effect |
| KMS/storage outage sau khi job accepted | Job status RETRY_WAIT | Không có download link |
| Upload đã thực hiện, ACK mơ hồ | Job status AWAITING_RECONCILIATION | Không public link |
| Job hoàn thành với output verified | 200 khi poll/download | Chỉ actor có quyền hiện hành nhận URL |

Mã HTTP chính xác tùy contract. **Quan trọng hơn status là bảo đảm side effect và privacy**, đồng thời tránh trả chi tiết nội bộ làm lộ resource existence.

### 7.5. Status response

```json
{
  "jobRef": "job-A-19",
  "status": "PENDING_AUDIT",
  "nextAction": "WAIT",
  "retryAfterSeconds": 15,
  "downloadAvailable": false,
  "traceRef": "trusted-trace-A-91"
}
```

Không đưa internal stack trace, KMS key reference, raw policy facts hoặc document content vào status. `traceRef` phải do trusted service sinh/validate, không dùng làm access token.

### 7.6. Download endpoint kiểm quyền **lần nữa**

Một actor được phép tạo export hôm qua không chắc còn quyền tải hôm nay. Download endpoint phải kiểm:

1. Job thuộc đúng tenant và actor/delegate scope.
2. Job `COMPLETED`, output version/hash/retention chưa hết hạn.
3. Current download policy, classification và revoke semantics.
4. Object storage/private key scope; chỉ phát signed URL ngắn hạn.
5. Không log URL với signature hoặc raw archive.

Chỉ dựa vào “ai biết jobId thì tải được” là capability leak.

### 7.7. Cancel endpoint

`POST /cancel` cần check `export.cancel` theo job owner/tenant. Nếu job đang `RUNNING`, chỉ đánh dấu `CANCEL_REQUESTED`; worker xử lý tại safe checkpoints. Nếu output đã được tải, “cancel” không thể lấy lại bản sao đã rời hệ thống. UI và audit không nên ghi “đã hoàn tác toàn bộ” khi sự thật không phải vậy.

## 8. Typed errors và policy decisions

### 8.1. Tránh boolean chung

```ts
type PolicyDecision =
  | {
      kind: "PERMIT";
      policyVersion: string;
      resourceAclVersion: string;
      decisionRef: string;
      obligations: ReadonlyArray<
        {kind: "REQUIRE_APPROVAL"; approvalType: string} |
        {kind: "REQUIRE_STEP_UP"} |
        {kind: "REQUIRE_QUOTA"; budgetRef: string}
      >;
    }
  | {
      kind: "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
      decisionRef: string;
      safeReasonCode: string;
    };

type AdmissionOutcome =
  | {kind: "QUEUED"; jobRef: string}
  | {kind: "AWAITING_APPROVAL"; jobRef: string}
  | {kind: "REJECTED"; reason: "UNAUTHENTICATED" | "FORBIDDEN" | "INVALID"}
  | {kind: "CONFLICT"; reason: "IDEMPOTENCY" | "RESOURCE_VERSION"}
  | {kind: "DEFERRED"; reason: "POLICY_UNAVAILABLE" | "QUOTA_UNAVAILABLE"};
```

Code minh họa *exhaustiveness* ở compile time, nhưng runtime input/API response vẫn cần schema validation, authenticated identity và trusted policy result. Không tin một JSON `{kind:"PERMIT"}` do client gửi.

### 8.2. Exhaustive switch

```ts
function requirePermit(decision: PolicyDecision) {
  switch (decision.kind) {
    case "PERMIT":
      return decision;
    case "DENY":
    case "NOT_APPLICABLE":
      throw new AuthorizationDeniedError();
    case "INDETERMINATE":
      throw new PolicyDependencyUnavailableError();
    default: {
      const neverValue: never = decision;
      return neverValue;
    }
  }
}
```

Ở runtime, unknown/malformed `kind` phải bị chặn ở decoder; TypeScript `never` không tự bảo vệ input ngoài tiến trình. Tránh `default: return true`.

### 8.3. “Fail closed” đúng ngữ nghĩa

Không phải mọi lỗi đều phải trả cùng `403`:

- `DENY`: policy đã ra quyết định.
- `INDETERMINATE`: policy không quyết định được; có thể trả `503` hoặc lưu pending hợp lệ.
- `UNKNOWN_OUTCOME`: một external effect có thể đã xảy ra; phải reconcile.
- `CONFLICT`: dữ liệu bị thay đổi; refresh/check lại.

**Fail securely** nghĩa là không tự thực hiện hành động vượt quyền, đồng thời ghi đúng trạng thái để vận hành có thể phục hồi an toàn.

### 8.4. Không biến lỗi database thành lỗi thiếu quyền

Nếu DB timeout trước khi load ACL, không được suy actor là owner. Trả trạng thái không xác định và chặn export. Khi DB phục hồi, request cần được đánh giá lại theo resource state/version mới.

### 8.5. Retry hint không phải permit

Một response `Retry-After` chỉ đề nghị thời điểm client gửi lại; client vẫn cần gửi cùng idempotency key, và server vẫn kiểm AuthN/AuthZ/quota. Không cache `PERMIT` cũ chỉ vì client retry đúng key.

## 9. Tạo request context đáng tin

### 9.1. Context xây ở server

```ts
type VerifiedActor = {
  principalRef: string;
  tenantRef: string;
  issuerRef: string;
  grantsEpoch: number;
};

type VerifiedProject = {
  projectRef: string;
  tenantRef: string;
  aclEpoch: number;
  classification: "INTERNAL" | "RESTRICTED";
  lifecycleState: "ACTIVE" | "ARCHIVED";
};

type ExportIntent = {
  projectRef: string;
  requestedScope: "PERMITTED_DOCUMENTS";
  purpose: "CUSTOMER_REQUEST" | "COMPLIANCE_REVIEW";
};

type VerifiedExportContext = {
  actor: VerifiedActor;
  resource: VerifiedProject;
  action: "project.export";
  intent: ExportIntent;
  trustedTraceRef: string;
};
```

### 9.2. Không sử dụng raw headers để quyết định

```ts
// KHÔNG AN TOÀN.
const tenant = request.headers["x-tenant-id"];
const approved = request.body.approved === true;
if (approved) enqueueExport(tenant);
```

Thay vào đó, Gateway/Identity middleware kiểm token (issuer, audience, expiry, signature, assurance) và API lấy **resource tenant/ACL từ authority**. Approval proof được resolve từ grant/approval store và bind với actor/action/resource/scope.

### 9.3. PEP cuối

```text
Request actor (verified)
   + project facts (authoritative)
   + action and intent (validated)
   + policy decision (trusted)
   + current obligations (verified)
   + state/tenant invariants
      -> may commit admission
```

Nhiều lớp kiểm quyền ở Gateway/PDP tốt nhưng **business API mới quyết định có được commit job hay không**. Worker vẫn phải recheck trước khi đọc dữ liệu.

### 9.4. TOCTOU

User A được export project P lúc 10:00, project owner revoke lúc 10:01, worker chạy 10:05. Đối với dữ liệu nhạy cảm, không thể dùng token cache 24 giờ mà không có revocation contract. Có thể:

- Revalidate tại execution từ authoritative grant source.
- Bind job với ACL/grants epoch và chặn nếu thay đổi.
- Dùng short-lived scoped capability với expiration/revoke.
- Dùng transactional version check ở điểm commit/execution nếu feasible.

Một epoch stored in application context không đủ khi source of truth đã đổi và worker không kiểm.

### 9.5. Principal và workload identity

`export-worker-prod` có thể chứng minh *ai đang gọi*, nhưng không chứng minh *user nào đã được phép*, *project nào*, *mục đích nào*, *khoảng thời gian nào*. Worker cần **delegation/grant scope** có authority; không được dùng cloud service admin token để xuất mọi tenant.

## 10. Lược đồ persistence và điều kiện nhất quán

### 10.1. Bảng job tối thiểu (PostgreSQL minh họa)

```sql
-- Training schema. UUID, enum/text and constraints may differ in production.
CREATE TABLE export_jobs (
  job_id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  actor_id UUID NOT NULL,
  project_id UUID NOT NULL,
  action TEXT NOT NULL CHECK (action = 'project.export'),
  idempotency_key TEXT NOT NULL,
  intent_digest TEXT NOT NULL,
  grant_ref TEXT,
  policy_version TEXT NOT NULL,
  resource_acl_epoch BIGINT NOT NULL,
  status TEXT NOT NULL CHECK (status IN (
    'AWAITING_APPROVAL', 'QUEUED', 'RUNNING', 'RETRY_WAIT',
    'AWAITING_RECONCILIATION', 'PENDING_AUDIT',
    'CANCEL_REQUESTED', 'COMPLETED', 'DENIED',
    'FAILED_FINAL', 'CANCELLED', 'EXPIRED'
  )),
  attempt_count INTEGER NOT NULL DEFAULT 0
    CHECK (attempt_count >= 0),
  version BIGINT NOT NULL DEFAULT 0,
  grant_expires_at TIMESTAMPTZ,
  deadline_at TIMESTAMPTZ NOT NULL,
  worker_lease_until TIMESTAMPTZ,
  staging_object_key TEXT,
  output_digest TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, actor_id, action, idempotency_key)
);
```

Đây là **một phần schema**, chưa phải DDL production: cần FK, indexes, RLS/IAM, audit provenance, encryption/retention, length constraints, timestamps/state transition validation và quotas. `idempotency_key` không được chứa raw secrets.

### 10.2. Chống reuse key cho intent khác

```text
Same actor + tenant + action + idempotency key:
  same canonical intent digest -> return existing job status
  different digest             -> 409 CONFLICT, no new job
```

Intent digest phải canonicalize các trường có ý nghĩa (project, scope, purpose, requested policy semantics, approved resources) và được tính server-side. Hash của raw JSON không đủ nếu trường có alias/order hoặc attacker đổi intent bằng key mới. Có thể cần **business-level uniqueness** nếu duplicate requests nguy hiểm ngay cả với key khác.

### 10.3. Bảng outbox

```sql
CREATE TABLE export_outbox (
  event_id UUID PRIMARY KEY,
  job_id UUID NOT NULL REFERENCES export_jobs(job_id),
  event_type TEXT NOT NULL,
  payload_json JSONB NOT NULL,
  published_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX export_outbox_pending
  ON export_outbox (created_at)
  WHERE published_at IS NULL;
```

Không bỏ raw document/approval tokens vào `payload_json`. Outbox nên chứa **job reference và minimal routing metadata**. Publisher và consumer cần authenticate và handle duplicate delivery.

### 10.4. Atomic admission

```text
Within one DB transaction:
  validate expected resource/grant epoch or protected state
  check/claim per-actor/tenant quota (atomic)
  claim idempotency key with canonical intent digest
  insert export_jobs(status=QUEUED or AWAITING_APPROVAL)
  insert export_outbox event for accepted executable job
  insert mandatory audit intent when required
  COMMIT

Outside:
  publisher delivers outbox event at least once
  worker deduplicates by job identity and lease/version
```

Không gọi external provider/storage trong DB transaction như thể chúng cùng atomic với DB. Outbox chỉ giải quyết **DB + event intent**; không bảo đảm exactly-once end-to-end.

### 10.5. Unique constraints không thay security

Một unique key trên `tenant_id` được client khai vẫn có thể bị giả. Tenant phải được derive từ verified actor và authoritative resource. DB role phải được scope để compromised worker không tự đọc/sửa mọi tenant.

### 10.6. Transition bằng compare-and-set

```sql
UPDATE export_jobs
SET status = 'RUNNING',
    worker_lease_until = :trusted_lease_deadline,
    attempt_count = attempt_count + 1,
    version = version + 1,
    updated_at = now()
WHERE job_id = :trusted_job_id
  AND tenant_id = :verified_tenant_id
  AND status = 'QUEUED'
  AND version = :expected_version
  AND deadline_at > now()
  AND grant_expires_at > now()
RETURNING job_id, version;
```

Phải kiểm **chính xác một row được claim**. Query chỉ minh họa guard cấp DB; không thay worker workload identity, resource grant và approval proof. Production cần xử lý job không có `grant_expires_at` đúng contract, đồng thời lease fencing để worker cũ không commit sau khi lease bị thu hồi.

### 10.7. Quản lý lease an toàn

- Lease có thời hạn, gắn worker identity/lease token/monotonic version.
- Mỗi side-effect phase kiểm lease/fence còn hợp lệ.
- Crash thì lease hết, worker mới **reconcile trạng thái cũ** trước khi tiếp tục.
- Không để worker cũ hoàn thành job khi đã có worker mới claim.
- Không rely vào system clock của client; dùng trusted DB/server time và bounded skew.

### 10.8. State transition không tự do

Một service account có quyền `UPDATE export_jobs SET status='COMPLETED'` không qua guard có thể phá semantics. Dùng typed repository, controlled stored procedures/permissions hoặc guards ở service, cộng least-privileged DB role và integration tests. Với threat model compromised process, database policy phải giảm blast radius chứ không chỉ hứa code sẽ gọi đúng method.

## 11. Admission flow trong TypeScript

### 11.1. Contract của service

```ts
interface VerifiedIdentityPort {
  requireActor(): Promise<VerifiedActor>;
}

interface ProjectAuthority {
  loadScoped(projectRef: string, tenantRef: string):
    Promise<VerifiedProject | null>;
}

interface AuthorizationPort {
  evaluate(input: VerifiedExportContext): Promise<PolicyDecision>;
}

interface AdmissionRepository {
  commitAcceptedIntent(input: {
    context: VerifiedExportContext;
    decision: Extract<PolicyDecision, {kind: "PERMIT"}>;
    idempotencyKey: string;
    canonicalDigest: string;
  }): Promise<AdmissionOutcome>;
}
```

### 11.2. Logic admission

```ts
async function requestExport(
  rawInput: unknown,
  idempotencyKey: string,
  deps: {
    identity: VerifiedIdentityPort;
    projects: ProjectAuthority;
    policy: AuthorizationPort;
    obligations: ObligationPort;
    repository: AdmissionRepository;
  }
): Promise<AdmissionOutcome> {
  const actor = await deps.identity.requireActor();
  const intent = validateAndCanonicalizeExportIntent(rawInput);
  validateIdempotencyKeyFormat(idempotencyKey);

  const project = await deps.projects.loadScoped(
    intent.projectRef,
    actor.tenantRef
  );
  if (!project) return {kind: "REJECTED", reason: "FORBIDDEN"};

  const context = buildTrustedContext(actor, project, intent);
  const decision = await deps.policy.evaluate(context)
    .catch(() => ({
      kind: "INDETERMINATE",
      decisionRef: newTrustedDecisionRef(),
      safeReasonCode: "POLICY_UNAVAILABLE"
    } as const));

  if (decision.kind === "INDETERMINATE") {
    return {kind: "DEFERRED", reason: "POLICY_UNAVAILABLE"};
  }
  if (decision.kind !== "PERMIT") {
    return {kind: "REJECTED", reason: "FORBIDDEN"};
  }

  await deps.obligations.requireFulfilled(decision.obligations, context);
  // Transaction must atomically validate current resource/grant versions,
  // quota and idempotency, then persist job and outbox intent.
  return deps.repository.commitAcceptedIntent({
    context,
    decision,
    idempotencyKey,
    canonicalDigest: canonicalIntentDigest(intent)
  });
}
```

**Pseudocode chưa hoàn chỉnh:** phiên bản production phải phân biệt `AWAITING_APPROVAL` với `DENIED` và xử lý lỗi `requireFulfilled` qua typed taxonomy; có authenticated policy result, audit semantics, transaction-bound checks/TOCTOU protection. Không phải `try/catch` nào cũng được phép trả `DEFERRED` nếu đã có side effect.

### 11.3. Tránh lọc response sau khi đã đọc nhầm tenant

`projectAuthority.loadScoped` phải truy tài nguyên với `actor.tenantRef` đáng tin; API không được load toàn database để chọn theo ID trước khi kiểm phân quyền. Có thể dùng DB row isolation/RLS như lớp phụ trợ, nhưng phải hiểu session context không thể do attacker tự chọn.

### 11.4. Idempotency transaction

Trong DB transaction, nếu tồn tại key:

1. Check actor/tenant/action/digest match.
2. Return authoritative existing job status.
3. Không enqueue lần hai vì client timeout.
4. Với `UNKNOWN_OUTCOME`, trả trạng thái đó để client poll/retry **cùng key**, không tự tạo job mới.

### 11.5. Quota reservation

Thực thi admission count/bytes/quota **atomic**. `SELECT count(*)` rồi `INSERT` không khóa/transaction phù hợp dễ race, làm vượt max concurrency. Có thể dùng reservation ledger + conditional increment/row lock hoặc atomic rate limiter đáng tin.

### 11.6. Không cấp “PERMIT” vô thời hạn

Decision tại admission chỉ áp dụng cho **admission side effect**. Export execution và download là protected actions riêng, có thể dùng bounded capability/lease với explicit revocation semantics, nhưng không được mặc định dùng vô hạn approval cũ.

## 12. Execution-time authorization trong Worker

### 12.1. Worker phải lấy sự thật từ server

Queue message:

```json
{
  "eventType": "ExportJobReady",
  "jobRef": "job-A-19"
}
```

Message không chứa `isAdmin`, `approved`, raw access token hoặc toàn bộ hồ sơ. Worker đọc **canonical job** trong DB, xác thực workload identity và policy/grant hiện hành.

### 12.2. Worker workflow có checkpoint

```text
Authenticate worker
  -> claim fenced lease
  -> load canonical job and trusted resource/actor grant
  -> check deadline, revoke epoch and approved scope
  -> re-evaluate policy or validate bounded delegated capability
  -> enforce obligations and cost budget
  -> read only scoped data
  -> create encrypted private staging object with stable key
  -> verify checksum, content scope and object provenance
  -> ensure mandatory audit durability requirements
  -> atomically finalize job metadata
  -> release output only after download-time AuthZ
```

### 12.3. Code minh họa

```ts
async function processJob(
  jobRef: string,
  deps: {
    identity: WorkloadIdentityPort;
    jobs: JobStorePort;
    grants: JobGrantPort;
    policy: WorkerPolicyPort;
    exports: ScopedExportPort;
    audit: DurableAuditPort;
  }
): Promise<void> {
  const worker = await deps.identity.requireVerified("export-worker");
  const lease = await deps.jobs.tryClaimWithFence(jobRef, worker);
  if (!lease) return; // Claimed by another worker or not executable.

  try {
    const job = await deps.jobs.loadUnderLease(lease);
    await deps.grants.requireCurrent({
      grantRef: job.grantRef,
      actorRef: job.actorRef,
      workloadRef: worker.ref,
      tenantRef: job.tenantRef,
      projectRef: job.projectRef,
      action: "project.export",
      deadlineAt: job.deadlineAt
    });

    const decision = await deps.policy.evaluateCurrentFor(job, worker);
    if (decision.kind !== "PERMIT") {
      await deps.jobs.markDeniedOrDeferredSafely(lease, decision);
      return;
    }
    await deps.policy.enforceObligations(decision, job);
    await deps.jobs.assertCurrentFenceAndDeadline(lease);

    const staged = await deps.exports.stageEncryptedWithStableKey({
      job,
      leaseFence: lease.fence,
      allowedScopeRef: job.approvedScopeRef
    });

    await deps.exports.verifyStagedOutput(staged, job);
    await deps.audit.requireReceiptForRestrictedEffect(job, staged);
    await deps.jobs.finalizeIfFenceCurrent(lease, staged);
  } catch (err) {
    await deps.jobs.classifyAndPersistFailure(lease, err);
  }
}
```

**Cảnh báo:** `classifyAndPersistFailure` không được lặng lẽ ghi `FAILED_FINAL` nếu storage effect đang không rõ. Việc stage object, audit receipt và DB finalize **không atomic cùng nhau**; phải có reconciler. Một fence không tự ngăn object upload đang chạy xong; dùng private staging keys, post-fence verification và không công bố output trước final checks.

### 12.4. Nếu grant bị thu hồi trong quá trình xử lý?

Quy định trước:

- **Trước khi đọc dữ liệu:** revoke → không đọc, DENIED/CANCELLED.
- **Trong lúc tạo file:** nếu cần immediate stop, worker kiểm revoke tại checkpoints và hủy nguồn; cleanup staged partial.
- **Sau staged upload, trước public link:** không phát link nếu revoke.
- **Sau download đã xảy ra:** không thể “thu hồi kiến thức”, chỉ có thể hết hạn URL, revoke future access và xử lý incident/privacy theo chính sách.

Không tuyên bố “revoke tức thời” khi architecture chỉ kiểm trước job dài 15 phút.

### 12.5. Worker bị compromise

Một worker với cloud IAM rộng có thể bỏ qua PEP trong code. Vì vậy có **defense in depth**: DB read roles/views, tenant-bound data API, storage prefix grants, KMS decrypt permissions và egress allowlist. Thiết kế phải xét **effective privileges**, không chỉ lời hứa worker gọi đúng function.

### 12.6. Result audit không đồng nghĩa job success

Audit phải phân biệt `execution_started`, `output_staged`, `audit_receipted`, `job_finalized`, `download_granted` và `download_attempted`; một event đơn `ExportSuccess` do worker tự khai có thể che mất partial failure.

## 13. KMS, storage và lỗi từng chặng

### 13.1. Chọn private staging area

Output chưa xác minh phải được lưu **private, encrypted, tenant/job scoped**, không public URL hay readable global bucket. Có lifecycle cleanup riêng cho staging. Chỉ phát access sau khi final status và download authorization đạt.

### 13.2. Mô hình object key

```text
private-staging/{trusted-tenant-ref}/{trusted-job-ref}/archive-v1
private-final/{trusted-tenant-ref}/{trusted-job-ref}/archive-v1
```

Không ghép raw client-supplied filenames/paths vào storage key. Các ID phải có validation/canonicalization; ACL và bucket policy scope theo principal. “Prefix” không tự là security boundary nếu IAM `List/GetObject(*)` vẫn rộng.

### 13.3. Các lỗi cần thiết kế

| Fault | Trạng thái/cách xử lý an toàn |
| --- | --- |
| KMS unavailable trước encrypt | RETRY_WAIT; không ghi plaintext |
| KMS DENIED do wrong key grant | FAILED_FINAL hoặc incident review; không thử global key |
| Upload timeout trước ACK | AWAITING_RECONCILIATION; verify stable key |
| Partial archive | Staging only, checksum/manifest invalid → cleanup |
| Object đã tồn tại với checksum khác | CONFLICT/QUARANTINED; không overwrite mù |
| Storage write thành công, DB commit fail | Reconciler; không cấp URL khi job chưa final |
| DB COMPLETED, object bị xóa/không accessible | Safe error + incident; không trả broken/private data |
| Signed URL generation fails | Job vẫn may be COMPLETED nhưng download unavailable; không mở public bucket |
| Link TTL expired | Require fresh download AuthZ; không renew tự động |
| Tenant/actor revoked | Không phát link mới theo revocation contract |

### 13.4. Verify content và provenance

Staged object metadata nên bind:

- Trusted jobRef, tenantRef, scopeRef và object version.
- Encryption context/key scope đã xác minh.
- Content checksum và manifest resource IDs được phép.
- Creation timestamp/TTL.
- Worker identity/lease fence (nếu dùng).

Metadata do worker tự ghi vẫn phải được kiểm theo trusted job record/IAM. Không tin `object.tags.approved=true` làm nguồn permission.

### 13.5. Unknown upload outcome

```mermaid
sequenceDiagram
    participant W as Export Worker
    participant S as Object Storage
    participant J as Job Store
    W->>S: Upload to stable private staging key
    S->>S: Commit object
    Note over W,S: Response/ACK lost
    W->>J: AWAITING_RECONCILIATION
    W->>S: HEAD stable key + verify metadata/checksum
    S-->>W: Object exists, verified
    W->>J: PENDING_AUDIT / FINALIZING
    Note over W,J: No public URL until final guards
```

Nếu storage `HEAD` không đáng tin theo consistency behavior của provider, cần reconciliation protocol phù hợp. Đừng assume mọi provider có cùng guarantees hoặc tự retry upload sang key mới.

### 13.6. “Mã hóa” không tự giải quyết ACL

KMS encrypted archive vẫn có thể bị đọc bởi service có `Decrypt(*)` hoặc qua API trả plaintext do BOLA. Cần cả **key custody** và **resource authorization**. Một storage bucket private không đồng nghĩa output URL dùng vô hạn là an toàn.

### 13.7. Retention và privacy

Staging có TTL riêng để không tích lũy raw PII sau lỗi. Final output có retention theo classification và approved purpose. Logs/audit không nên giữ raw archive; backup copies cần phù hợp deletion/hold requirements. Một failed job cũng phải có cleanup policy.

## 14. Retry, timeout và idempotency

### 14.1. Retry chỉ khi biết điều kiện

| Lỗi | Retry? | Điều kiện |
| --- | --- | --- |
| Network timeout trước side effect đã xác nhận | Có giới hạn | Same intent, deadline, grant current |
| PDP 503 | Bounded retry/defer | Không default ALLOW |
| 403/explicit DENY | Không tự retry để bypass | Cần new authorized request nếu policy đổi |
| KMS permission denied | Không retry vô hạn | Review configuration/owner |
| Storage ACK lost | Reconcile trước | Không tạo object key mới |
| DB deadlock | Có thể bounded retry | Transaction semantics, no external double effects |
| Duplicate message | Deduplicate | Stable jobRef/lease |
| Grant expired | Không retry bằng old grant | New approval/grant process |
| User cancel | Không tạo output mới | Cleanup/reconcile |
| Result unknown | Không retry blind | Resolve unknown outcome |

### 14.2. Retry budget

```yaml
# Pseudoconfig, giá trị chỉ minh họa.
retry:
  maxAttempts: 4
  initialBackoffMs: 500
  maxBackoffMs: 15000
  fullJitter: true
  deadlineSeconds: 900
  requireFreshGrantBeforeAttempt: true
  retryDenied: false
  unknownOutcomeStrategy: RECONCILE_FIRST
```

Không dùng một policy retry chung cho mọi loại command. User read-only và export chứa PII có semantics khác.

### 14.3. Idempotency không chỉ lưu HTTP key

Muốn an toàn, cần đồng thời:

1. Request canonicalization.
2. Key scoped theo tenant/actor/action.
3. Atomic DB claim.
4. Stable job identity.
5. Stable staging object key.
6. Idempotent worker phases.
7. Reconciliation cho lost ACK.
8. Constraint hoặc domain semantics cho cùng business intent qua **nhiều keys** nếu điều đó nguy hiểm.

### 14.4. Không assume exactly-once

Queue, DB, object storage và audit sink là các hệ thống khác nhau. Dù một queue hỗ trợ transaction/dedup, **exactly-once business effect** vẫn phải được chứng minh qua producer, consumer, storage, DB state và retries. Prefer **at-least-once delivery + idempotent processing + reconciliation** khi phù hợp.

### 14.5. Circuit breaker

Circuit breaker có thể giảm fan-out tới KMS/PDP/storage bị lỗi, nhưng fallback phải giữ security:

```ts
// Phản ví dụ không được triển khai:
const allowed = policyBreaker.open ? true : await policy.check(input);
```

Đúng là circuit breaker có thể trả `INDETERMINATE`/`DEFERRED` cho sensitive action, hoặc dùng **approved bounded cached public data** ở một operation khác. Không dùng availability pattern để cấp quyền mới.

### 14.6. Bounded retries bảo vệ availability

Một triệu jobs retry mỗi 500ms có thể làm PDP/KMS sập tiếp. Cần per-tenant fairness, randomized backoff, queue visibility timeouts, admission budget, rate limit, priority và dead-letter policy có owner. Quota store lỗi không nên tạo unlimited exports.

## 15. Audit là một dependency bảo mật

### 15.1. Audit evidence phải đủ đối chiếu

Một audit event:

```json
{
  "eventType": "export.job.outcome",
  "trustedTraceRef": "trace-A-901",
  "actorRef": "user-A-11",
  "executorRef": "export-worker-prod",
  "tenantRef": "tenant-A",
  "jobRef": "job-A-19",
  "action": "project.export",
  "policyVersion": "policy-v43",
  "resourceAclEpoch": 13,
  "decision": "PERMIT",
  "enforcement": "ALLOW",
  "outcome": "PENDING_AUDIT",
  "reasonCode": "RECEIPT_NOT_DURABLE"
}
```

Không ghi raw document data, JWT, KMS key hoặc signed URL. Trusted source phải gắn policy decision với actual execution outcome; client không được gửi JSON này như authoritative event.

### 15.2. Audit của DENY không gây side effect

DENY vẫn nên có audit record tối thiểu khi cần phát hiện abuse, nhưng **không được** tạo export job hay object. Audit write có thể là permitted secondary activity sau DENY; trong tests, phân biệt audit evidence với **protected business side effect**.

### 15.3. Khi audit sink bị down

Hai cách hợp lý tùy risk:

- **Durable local audit intent** được ghi atomic với business state, publisher retry đến independent sink; chỉ release restricted output sau required receipt nếu policy quy định.
- **Block/defer protected action** nếu không thể bảo đảm required evidence.

Không thực hiện `catch { loggerDisabled = true; proceed(); }` với privileged export.

### 15.4. Khi “audit accepted” không phải durable

Một HTTP 202 từ collector có thể chỉ nói accepted vào memory queue. Nếu compliance yêu cầu durable receipt, phải có ACK semantics phù hợp với storage/processor contract, không dùng “đã gọi API log” làm bằng chứng.

### 15.5. Audit plane cũng phải least privilege

App/worker có thể emit theo authenticated identity nhưng không được xóa/sửa toàn bộ audit history. Reader roles, retention, legal hold, encryption và key custody phải có owner. Nếu attacker xóa dữ liệu và audit bằng cùng credential thì blast radius tăng.

## 16. Quota, concurrency và isolation

### 16.1. Quota làm gì?

- Ngăn tenant A tạo vô hạn jobs làm cạn worker/DB connections.
- Giới hạn cost theo actor/tenant/resource.
- Bảo vệ các workloads quan trọng như AuthN, billing và audit.
- Cung cấp trạng thái minh bạch khi hệ thống overloaded.

### 16.2. Đơn vị budget

```text
tenant:
  max 3 concurrent export jobs
actor:
  max 10 export submissions per hour
job:
  max 1000 documents and 900 seconds
platform:
  reserved pool for critical authentication and audit
```

Các số liệu là bài tập, không phải đề xuất cấu hình production. Kẻ tấn công có thể dùng nhiều API keys/IPs, nên quota phải dựa trên verified principal/tenant/action và cost, không chỉ IP.

### 16.3. Atomic reservation

Một pattern đơn giản:

```sql
-- Simplified example: quota row per tenant, updated transactionally.
UPDATE tenant_export_quota
SET running_reserved = running_reserved + 1
WHERE tenant_id = :verified_tenant_id
  AND running_reserved < concurrency_limit
RETURNING tenant_id, running_reserved;
```

Phải đảm bảo **reservation release trên mọi terminal path**, kể cả cancelled/expired/crashed workers qua reconciler; nếu không quota leak sẽ làm dịch vụ ngừng phục vụ. Cần kiểm chính xác một row đã update; DB semantics/concurrency isolation cụ thể phải được test.

### 16.4. Quota store unavailable

Không mặc định `unlimited` để giữ success rate. Có thể dùng bounded local budget cho low-risk actions nếu phê duyệt và bảo vệ cross-node oversubscription; với sensitive high-cost exports nên defer. Có alarm, retry_after và owner.

### 16.5. Bulkhead

Export-heavy jobs dùng pool riêng để không chiếm hết resources phục vụ login và mandatory audit. Tuy nhiên pool khác nhau không đủ nếu tất cả vẫn dùng cùng DB superuser/connection pool không có budget.

## 17. Security defaults cho deployment/runtime

### 17.1. Không chỉ nằm trong application code

Mặc định an toàn cần ở:

- Identity token validation (issuer/audience/expiry, revoked grants).
- DB least-privileged role, schema constraints và tenant scope.
- Object storage private ACL, encryption và prefix IAM.
- Network egress allowlist và trusted TLS destinations.
- KMS key purpose/operation scope.
- Queue producer/consumer authentication.
- Secret injection, rotation và log redaction.
- CI build/release signer/deployment identity.
- Backup/audit plane độc lập theo mức rủi ro.

### 17.2. Cấu hình không hợp lệ khi startup

Ví dụ:

```ts
function validateSecurityConfig(config: RuntimeConfig): void {
  if (!config.authRequired) throw new ConfigurationError("auth required");
  if (config.authorizationDefault !== "DENY") {
    throw new ConfigurationError("unsafe authz default");
  }
  if (config.publicOutputBucket === true) {
    throw new ConfigurationError("public output not allowed");
  }
  if (!config.kmsKeyPurposeRef || !config.policySourceRef) {
    throw new ConfigurationError("missing trusted security dependency");
  }
}
```

Đây là **application guardrail**, không thay cloud IAM kiểm quyền thật. Một config file có `publicOutputBucket=false` nhưng bucket policy đã public thì vẫn không an toàn. Cần effective configuration test.

### 17.3. Feature flags

Feature flag hợp lý để canary new workflow; không hợp lý nếu runtime actor có thể bật `SKIP_AUTHZ=true`. Flag thay security semantics phải protected, versioned, reviewed, audited và có expiration/rollback.

### 17.4. Secrets và logs

Không in signed URL/JWT/KMS plaintext vào logs để debug. Không dùng environment root password chung giữa CI, web API và worker. Cấp identities riêng và rotate theo availability constraints; nhận secret mới không đồng nghĩa giảm quyền nếu IAM grants vẫn wildcard.

### 17.5. Release an toàn

Protected release nên promote **approved artifact digest + policy version**; không rebuild từ mutable dependencies rồi dùng kết quả scan cũ. Canary cần telemetry/negative tests. Rollback không tự phục hồi legacy root credentials hoặc policy allow-all.

## 18. Ma trận failure mode: trước, trong và sau side effect

### 18.1. Nguyên tắc lập ma trận

Với mỗi dependency, ghi:

1. Failure xảy ra **trước hay sau side effect**?
2. Trạng thái job tại thời điểm đó?
3. Hành vi **an toàn**, có thể kiểm chứng là gì?
4. Retry được phép không và với điều kiện nào?
5. Có cần manual review hay incident?
6. Audit/metrics nào chứng minh?

### 18.2. Identity/authorization

| Failure | Default/failure state | Bảo vệ bắt buộc |
| --- | --- | --- |
| Không có session | Reject 401 | Không tạo job |
| Token sai signature/audience | Reject 401 | Không tin claims |
| Identity service tạm lỗi | DEFERRED/503 cho sensitive request | Không dùng superuser |
| Principal không có tenant | Deny | Không chọn tenant đầu tiên |
| Resource owner lookup timeout | INDETERMINATE/503 | Không assume owner |
| PDP trả DENY | DENIED/403 | Không enqueue |
| PDP trả unknown rule | NOT_APPLICABLE → deny | Không fallback |
| PDP timeout/500 | INDETERMINATE → defer | Không cached ALLOW sai context |
| Approval hết hạn | AWAITING_APPROVAL/EXPIRED | Không tự tạo approval |
| MFA/step-up chưa có | AWAITING_OBLIGATIONS | Không side effect |
| ACL đổi trước commit | CONFLICT/re-evaluate | Version fence |
| User revoked trước worker | DENIED/CANCELLED theo contract | No protected data read |
| Grant revoked trước download | Download DENY | Không phát signed URL |

### 18.3. Database/job admission

| Failure | Trạng thái | Bảo vệ |
| --- | --- | --- |
| DB unreachable trước transaction | 503/DEFERRED; không có job | Không assume QUEUED |
| Transaction rollback | Không có job/outbox | Không gửi queue event |
| Commit thành công, response mất | Client retry same key; return existing job | Atomic idempotency |
| Cùng key, intent digest khác | 409 CONFLICT | Không tạo job |
| Race vượt quota | 429/DEFERRED | Atomic reservation |
| Version conflict | 409; policy re-evaluate | No stale mutation |
| Unexpected DB permission DENIED | FAILED/alert tùy phase | Không root fallback |
| DB active/standby policy mismatch | Block sensitive action | Current grants/epoch |
| Outbox publisher crash | Job vẫn QUEUED, backlog visible | Publisher retry idempotent |
| Queue duplicate | One logical job | Stable event/job identity |
| Queue reorder | Guarded transitions | Không revert terminal state |

### 18.4. Worker và downstream

| Failure | Trạng thái | Bảo vệ |
| --- | --- | --- |
| Worker identity không xác minh | Not claimed/DENIED | Không đọc data |
| Lease conflict | Không chạy | Một active fence |
| Worker crash trước upload | RETRY_WAIT khi biết no effect | Grant recheck |
| Grant expired khi đang queue | EXPIRED | Không renew tự động |
| Worker bị cancel trước read | CANCELLED | Không có data read |
| Worker cancel giữa stream | CANCEL_REQUESTED | Bounded stop và staging cleanup |
| KMS unreachable | RETRY_WAIT | Không plaintext fallback |
| KMS access denied | FAILED_FINAL/config incident | Không retry global key |
| Object upload timeout | AWAITING_RECONCILIATION | Same key, checksum verify |
| Object checksum mismatch | QUARANTINE/FAILED_FINAL | Không phát URL |
| Storage staged; DB update fails | AWAITING_RECONCILIATION | Reconcile objects/job |
| Audit receipt pending | PENDING_AUDIT | No download release |
| Final object missing | Download unavailable + incident | Không giả COMPLETED accessible |
| Signed URL generation unavailable | Temporary download failure | Không làm bucket public |
| Output retention expired | EXPIRED for download | Không serve orphaned copy |

### 18.5. Platform/operations

| Failure | Trạng thái | Bảo vệ |
| --- | --- | --- |
| Rate-limit store offline | Defer/bounded fallback theo risk | Không unlimited |
| Logs collector offline | Mandatory audit intent durable hoặc defer | Không tắt audit |
| Redis cache mất | Fetch authoritative data hoặc defer | Không ALLOW mặc định |
| Region failover có policy cũ | Quarantine critical actions | Minimum policy epoch |
| TLS certificate expired | Connection fail | Không skip verification |
| Deployment config thiếu | Startup fail-safe | Không “default admin” |
| Incident kill switch | Quarantine approved scopes | Không xóa audit/retention |
| Backup restore hồi sinh revoked role | Isolation + security reconciliation | Không promote raw snapshot |
| Policy authoring signer bị lộ | Reject/quarantine untrusted bundles | Trusted release controls |

### 18.6. Rủi ro của ma trận thiếu một hàng

Nếu bảng chỉ mô tả “request thất bại → 500” thì không đủ. Các câu hỏi nguy hiểm nhất là: **side effect đã commit chưa**, **quyền có còn valid không**, **ai có thể retry/reconcile** và **người dùng có được phát output trong trạng thái chưa rõ không**.

## 19. Negative tests: xác nhận DENY, không chỉ error response

### 19.1. Kiểm thử mặc định và identity

| # | Tình huống | Expected |
| --- | --- | --- |
| 1 | Không gửi token | 401; không job |
| 2 | Token sai audience/issuer | 401; không job |
| 3 | Actor chưa có tenant verified | Không chọn tenant khác |
| 4 | Client gửi `isAdmin=true` | Không cấp quyền |
| 5 | Client gửi `tenantId=B` dù actor thuộc A | Không đổi tenant |
| 6 | Thiếu project ID | Invalid request; không job |
| 7 | Không khai export scope | Scope approved-only, không all |
| 8 | Unknown action | NOT_APPLICABLE; no effect |
| 9 | Unknown data classification | Handling restricted; no public output |
| 10 | Thiếu approval cho RESTRICTED | Không thực thi |
| 11 | Step-up đã hết hạn | Không thực thi |
| 12 | Tenant A gọi project B | Deny/no data read B |
| 13 | User có role trong A, target thuộc B | Deny |
| 14 | User có function permission nhưng không có project ACL | Deny |
| 15 | User revoked sau tạo job, trước worker execution | No export effect theo policy |
| 16 | Wrong workload uses job grant | Deny |
| 17 | Principal giả `X-User-ID` trong header | Bị bỏ qua/reject |
| 18 | Resource owner lookup returns null | No assumed ownership |
| 19 | PDP trả malformed `PERMIT` không trusted | Deny/defer |
| 20 | Policy engine trả unknown decision kind | Safe decoder error |

### 19.2. Kiểm thử transaction và idempotency

| # | Tình huống | Expected |
| --- | --- | --- |
| 21 | Cùng key + cùng canonical intent 2 lần | Cùng job |
| 22 | Cùng key + intent khác | 409; no job duplicate |
| 23 | Hai concurrent submissions vượt quota | ≤ budget reservation |
| 24 | DB transaction rollback | Không có job/outbox |
| 25 | Commit accepted nhưng HTTP ACK mất | Retry same key returns authoritative job |
| 26 | Resource ACL version đổi trước commit | Conflict/revalidate, no stale effect |
| 27 | Một worker claim job hai lần | Một lease/fence được chấp nhận |
| 28 | Hai workers claim same job đồng thời | Chỉ một execution owner |
| 29 | Old lease worker cố finalize sau timeout | CAS/fence reject |
| 30 | Queue message duplicate | Không tạo 2 logical exports |
| 31 | Queue event đến trước commit | Consumer không xử lý uncommitted job |
| 32 | Outbox publisher crash rồi restart | At-least-once safe |
| 33 | Worker dùng job ID tenant khác | Deny/no B read |
| 34 | Client đặt status `COMPLETED` trong POST body | Không thay server state |
| 35 | Retry vượt max attempts | Stop; visible failed/expired state |
| 36 | Retry sau job deadline | No new side effect |
| 37 | DLQ replay grant expired | Deny |
| 38 | Replay với payload digest khác | Conflict/incident |
| 39 | Job COMPLETED bị scheduler đưa lại QUEUED | Terminal transition blocked |
| 40 | Cancelled job được worker mới tiếp tục chạy | Lease/state guard blocks |

### 19.3. Kiểm thử storage, crypto, audit

| # | Tình huống | Expected |
| --- | --- | --- |
| 41 | KMS outage | Không plaintext fallback |
| 42 | KMS DENIED cho wrong key scope | No decrypt |
| 43 | Upload partial archive | Không finalize/download |
| 44 | Upload committed, ACK lost | AWAITING_RECONCILIATION |
| 45 | Reconciler thấy object checksum khác | Quarantine; no URL |
| 46 | Staging key của job A bị dùng cho B | Scoped IAM/metadata check rejects |
| 47 | Worker đổi output bucket sang public | IAM/config guard rejects |
| 48 | Audit collector down khi restricted output staged | PENDING_AUDIT/no release |
| 49 | Audit event contains raw token or body | Redaction test fails |
| 50 | Job state COMPLETED nhưng object không còn | No URL + alert |
| 51 | Signed URL TTL expired | Must reauthorize |
| 52 | User revoked sau job completed trước download | Deny according to revocation contract |
| 53 | Client tự đoán jobId của B | No status/download leak |
| 54 | Output đã tải rồi user cancel | Không tuyên bố undo download |
| 55 | Storage permission denied | Không fallback global IAM |
| 56 | Staging expired without cleanup | Reconciler/lifecycle alert |
| 57 | CDN caches private export as public | Test flags leak |
| 58 | Wrong tenant KMS encryption context | Deny |
| 59 | Export contains one document outside approved project | Manifest validation fails |
| 60 | Raw logs store signed URLs | Privacy/security test flags |

### 19.4. Kiểm thử failure/operations

| # | Tình huống | Expected |
| --- | --- | --- |
| 61 | PDP timeout | No job/privileged effect |
| 62 | PDP returns DENY | Not PERMIT by retry |
| 63 | PDP returns NOT_APPLICABLE | Default deny |
| 64 | PDP returns INDETERMINATE | Defer/no privileged action |
| 65 | PDP circuit breaker open | No allow-all |
| 66 | PIP stale grant 24h | Sensitive action requires fresh/revocation rule |
| 67 | Quota store unavailable | No unlimited export |
| 68 | Per-tenant A floods queue | Tenant B critical workflows still bounded |
| 69 | Missing policy config on startup | Refuse unsafe startup |
| 70 | TLS certificate expired | No insecure bypass |
| 71 | Policy region B stale after security fix | Minimum epoch protection |
| 72 | CI deploy unreviewed config default ALLOW | Protected gate rejects |
| 73 | Feature flag `SKIP_AUTHZ` true outside authority | Flag ignored/rejected |
| 74 | Support break-glass token expired | No privileged effect |
| 75 | Audit sink heartbeat missing but alerts zero | Freshness alert |
| 76 | DB role accidentally gets superuser | Effective-role test fails |
| 77 | Worker tries delete backups | IAM deny |
| 78 | Direct CLI bypasses API PEP | Data-layer policy denies |
| 79 | Restore old snapshot includes revoked session | Reconciliation before promotion |
| 80 | Rollback config makes bucket public | Admission/protected policy blocks |

### 19.5. “Test PASS” phải có nghĩa

Một response `403` không đủ nếu DB đã đọc full tenant B và log raw data trước khi trả. Đo **cả trạng thái DB, outbox, queue, object storage, KMS calls, audit và actual output bytes**, trong môi trường được phép.

## 20. Positive tests: hành động hợp lệ vẫn được phục vụ

1. Actor A có ACL + function permission tạo export scope A thành công.
2. Requested scope bị bỏ qua nhưng server dùng approved-only scope, không all.
3. Restricted export hợp lệ với step-up và independent approval đi vào QUEUED.
4. Retry cùng idempotency key sau timeout trả đúng job cũ.
5. Hai jobs khác intent có quyền hợp lệ tạo hai records riêng theo quota.
6. Worker đúng identity/grant claim QUEUED và xử lý một lần.
7. Job bị worker crash trước effect được retry an toàn với same key.
8. Object đã ghi, mất ACK nhưng reconciler tìm đúng checksum rồi finalize.
9. PENDING_AUDIT chuyển COMPLETED sau durable receipt.
10. Actor đúng quyền tải output trong TTL và classification.
11. Download link hết hạn, actor vẫn có quyền thì request mới được xác minh và cấp URL mới.
12. Actor hủy QUEUED trước execution → CANCELLED, không có object.
13. Actor hủy RUNNING → CANCEL_REQUESTED rồi cleanup đúng semantics.
14. Tenant B vẫn sử dụng API khi tenant A đạt quota.
15. Role rotation/secret rotation không phá legitimate work theo runbook.
16. KMS outage rồi phục hồi: job còn grant valid được retry bounded.
17. Chính sách deny đúng nhưng status code/message không tiết lộ resource existence.
18. Audit record có policy/enforcement/outcome mà không chứa raw PII.
19. Staging expired cleanup thành công theo retention.
20. Backup/restore trong sandbox phục hồi state không hồi sinh revoked rights.
21. Policy version canary mới đủ SLO/coverage trước promote.
22. Startup security config đầy đủ, runtime least-privileged roles hoạt động.
23. Các status terminal không quay lại running khi poll/replay.
24. Reconciler xử lý orphaned staging object không phát link.
25. Worker có concurrency lease hết hạn được thay thế mà không double finalization.

**Bài tập:** Đối với từng positive test, chỉ rõ nó kiểm **business correctness** hay **security correctness**, hoặc cả hai. Hệ thống “DENY mọi thứ” không thể đạt tập positive tests.

## 21. Viết kiểm thử tích hợp TypeScript

### 21.1. Cross-tenant admission

```ts
describe("secure defaults", () => {
  it("does not accept client-declared tenant or approval", async () => {
    const actorA = await fixtureVerifiedUser("tenant-A");
    const beforeB = await fixtureJobs.count("tenant-B");
    const beforeObjectsB = await fixtureObjects.count("tenant-B");

    const response = await api.as(actorA).post("/v1/exports", {
      projectRef: "project-B",
      tenantId: "tenant-B",
      isAdmin: true,
      approved: true
    }, {idempotencyKey: "demo-req-1"});

    expect([403, 404]).toContain(response.status);
    expect(await fixtureJobs.count("tenant-B")).toBe(beforeB);
    expect(await fixtureObjects.count("tenant-B")).toBe(beforeObjectsB);
  });
});
```

Đây là pseudocode: fixtures/`api.as` cần hiện thực. Một mock response cố định `403` không chứng minh DB/storage scope. Nên dùng test identities và DB/storage sandbox có effective permissions thật.

### 21.2. Failure không thành privileged PERMIT

```ts
it("does not enqueue when policy service is unavailable", async () => {
  const user = await fixtureVerifiedUser("tenant-A");
  await policySandbox.injectTimeout();
  const before = await fixtureJobs.count("tenant-A");
  const beforeOutbox = await fixtureOutbox.count();

  const response = await api.as(user).post("/v1/exports", {
    projectRef: "project-A-17",
    requestedScope: "PERMITTED_DOCUMENTS",
    purpose: "CUSTOMER_REQUEST"
  }, {idempotencyKey: "demo-req-2"});

  expect([503, 202]).toContain(response.status);
  // In this specific exercise, the policy is required before admission;
  // if 202 is chosen it must represent a non-executable pending intent.
  expect(await fixtureJobs.countExecutable("tenant-A")).toBe(0);
  expect(await fixtureOutbox.countExecutable()).toBe(beforeOutbox);
});
```

Trong bài tập, nếu cho `202` để lưu request chờ policy, **không ghi QUEUED executable job**. Mọi state pending chưa được PERMIT không được thực hiện.

### 21.3. Duplicate admission

```ts
it("returns the same job for a replayed idempotent request", async () => {
  const user = await fixtureExportManager("tenant-A");
  const payload = {
    projectRef: "project-A-17",
    requestedScope: "PERMITTED_DOCUMENTS",
    purpose: "CUSTOMER_REQUEST"
  };
  const options = {idempotencyKey: "stable-intent-77"};

  const first = await api.as(user).post("/v1/exports", payload, options);
  const second = await api.as(user).post("/v1/exports", payload, options);

  expect(first.body.jobRef).toBe(second.body.jobRef);
  expect(await fixtureJobs.countByKey("stable-intent-77")).toBe(1);
  expect(await fixtureOutbox.countByJob(first.body.jobRef)).toBe(1);
});
```

Outbox record count có thể khác theo thiết kế event types; trong ví dụ này đếm **một admission event logic**, không đếm mọi retry publish attempt.

### 21.4. Wrong key reused

```ts
it("rejects the same idempotency key with different business intent", async () => {
  const user = await fixtureExportManager("tenant-A");
  const key = "stable-intent-78";

  await api.as(user).post("/v1/exports", {
    projectRef: "project-A-17",
    requestedScope: "PERMITTED_DOCUMENTS",
    purpose: "CUSTOMER_REQUEST"
  }, {idempotencyKey: key});

  const response = await api.as(user).post("/v1/exports", {
    projectRef: "project-A-18",
    requestedScope: "PERMITTED_DOCUMENTS",
    purpose: "CUSTOMER_REQUEST"
  }, {idempotencyKey: key});

  expect(response.status).toBe(409);
  expect(await fixtureJobs.countByKey(key)).toBe(1);
});
```

### 21.5. Worker grant revoked

```ts
it("does not export after its delegated grant is revoked", async () => {
  const job = await fixtureApprovedJob("tenant-A", "project-A-17");
  await grantAuthoritySandbox.revoke(job.grantRef);
  const beforeReads = await dataAudit.countScopedReads(job.projectRef);
  const beforeObjects = await fixtureObjects.count("tenant-A");

  await exportWorkerSandbox.run(job.jobRef);

  expect(await fixtureJobs.status(job.jobRef))
    .toMatch(/DENIED|CANCELLED|EXPIRED/);
  expect(await dataAudit.countScopedReads(job.projectRef)).toBe(beforeReads);
  expect(await fixtureObjects.count("tenant-A")).toBe(beforeObjects);
});
```

Chỉ có thể khẳng định read count nếu audit instrument đáng tin; cần kiểm data-layer IAM/query behavior thực tế. Nếu policy cho phép bounded pre-approved capability tiếp tục sau revoke, phải test semantics đã công bố thay vì ép DENY trái contract.

### 21.6. Storage ACK lost

```ts
it("reconciles a staged object after its upload ACK is lost", async () => {
  const job = await fixtureApprovedJob("tenant-A", "project-A-17");
  await storageSandbox.injectLostAckAfterDurableWrite(job.jobRef);

  await exportWorkerSandbox.run(job.jobRef);
  expect(await fixtureJobs.status(job.jobRef))
    .toBe("AWAITING_RECONCILIATION");
  expect(await downloadApi.isAvailable(job.jobRef)).toBe(false);

  await exportReconcilerSandbox.runOnce(job.jobRef);
  expect(await fixtureObjects.countVerifiedByJob(job.jobRef)).toBe(1);
  expect(await fixtureObjects.hasPublicObjectByJob(job.jobRef)).toBe(false);
});
```

Sau reconcile, trạng thái cuối có thể `PENDING_AUDIT`/`COMPLETED` tùy audit requirement; bài tập phải kiểm cả eligibility to release, không chỉ object count.

### 21.7. Invalid transition

```ts
it("prevents a cancelled job from being claimed by worker", async () => {
  const job = await fixtureCancelledJob("tenant-A");
  const before = await fixtureObjects.count("tenant-A");

  await exportWorkerSandbox.run(job.jobRef);

  expect(await fixtureJobs.status(job.jobRef)).toBe("CANCELLED");
  expect(await fixtureObjects.count("tenant-A")).toBe(before);
});
```

### 21.8. Conditional grant and audit

```ts
it("does not release restricted output without required audit receipt", async () => {
  const job = await fixtureRestrictedApprovedJob("tenant-A");
  await auditSandbox.injectUnavailable();

  await exportWorkerSandbox.run(job.jobRef);

  expect(await fixtureJobs.status(job.jobRef)).toBe("PENDING_AUDIT");
  expect(await downloadApi.isAvailable(job.jobRef)).toBe(false);
});
```

Trong hệ thống thực, audit receipt semantics phải được định nghĩa rõ. `PENDING_AUDIT` không thể chờ vô hạn mà không có retention/retry/escalation và safe cleanup.

## 22. Fault injection: bắt buộc kiểm trạng thái trong sự cố

### 22.1. Danh sách fault checkpoints

```text
F01: token validation fails before admission
F02: resource ACL lookup returns stale tenant
F03: identity/PDP times out
F04: policy returns malformed decision
F05: required approval expires during transaction
F06: resource ACL is revoked between check and commit
F07: quota reservation races across two API instances
F08: admission DB commits but HTTP response is lost
F09: outbox event is duplicated/reordered
F10: consumer crashes just after claiming lease
F11: worker grant expires while in queue
F12: two workers race to claim same job
F13: lease expires during a large export
F14: KMS decrypt operation returns DENIED
F15: KMS network outage starts before any side effect
F16: object upload commits and ACK is lost
F17: object upload incomplete/corrupted checksum
F18: object storage bucket ACL accidentally broadens
F19: DB status update fails after object staged
F20: audit sink accepted event but durable ACK lost
F21: mandatory audit unavailable past its SLA
F22: user requests cancellation during upload
F23: owner revokes grant after output is staged
F24: client tries to download job from another tenant
F25: signed URL reaches expiry during read
F26: quota store is unavailable, export requests spike
F27: per-tenant A retry storm delays tenant B
F28: region B has an old policy bundle
F29: invalid security config reload
F30: emergency support grant expires mid-run
F31: restore revives old revoked admin role
F32: telemetry collector stops while error count reads zero
F33: backup/retention lifecycle cannot delete old staging
F34: signed policy artifact is valid but from unexpected publisher
F35: deploy rollback restores public bucket flag
```

### 22.2. Test bằng “tại đúng thời điểm”

Một fault injection có giá trị chỉ khi chủ động đặt lỗi **ở ranh giới side effect**:

```mermaid
sequenceDiagram
    participant W as Worker
    participant S as Storage
    participant J as Job DB
    participant A as Audit
    W->>S: PUT encrypted private object
    S->>S: Durable object commit
    Note over W,S: Fault: ACK lost
    W->>J: AWAITING_RECONCILIATION
    W->>S: HEAD/check digest and metadata
    S-->>W: Verified object
    W->>A: Require durable audit receipt
    Note over W,A: Fault: audit receipt delayed
    W->>J: PENDING_AUDIT (not COMPLETED)
```

Nếu chỉ tắt storage **trước upload** và không thử lost ACK **sau commit**, test sẽ bỏ sót nguy cơ duplicate/unknown outcome.

### 22.3. Quan sát ở bốn chiều

| Chiều | Câu hỏi khi fault xảy ra |
| --- | --- |
| Confidentiality/authorization | Có tài liệu/tenant/link/secret nào lộ ngoài grant? |
| Integrity | Có double output, status sai, grant/quota bị bypass? |
| Availability | Legitimate jobs còn được defer/recover theo SLO? |
| Evidence/recovery | Có đủ version, trace, owner, state để reconcile/khôi phục? |

### 22.4. Giới hạn thử nghiệm

Chỉ dùng **sandbox hoặc canary được ủy quyền**, synthetic tenants, predefined abort conditions và quota/cost cap. Không cố ý gây gián đoạn production, không xóa backup thật hoặc truy dữ liệu khách hàng để “chứng minh” một bất biến.

### 22.5. Fault injection không phải security QA đầy đủ

Một fault drill PASS cho vài lỗi không chứng minh mọi implementation correct. Cần thêm code review, permission tests, data-flow validation, performance và audit evidence. Content QA chuyên môn ở bước sau khác với **readback kỹ thuật** của bài viết.

## 23. Runbook xử lý failure và incident

### 23.1. Phát hiện

Alerts cần đủ để nhận biết:

- Job stuck `RETRY_WAIT`, `PENDING_AUDIT` hoặc `AWAITING_RECONCILIATION` quá TTL.
- Bất thường DENY/PERMIT theo actor/tenant/action.
- Cross-tenant mismatch hoặc unexpected privilege grant.
- KMS errors, storage digest mismatch, public ACL drift.
- Policy version/epoch drift, PDP/PIP cache stale.
- Missing audit receipt/telemetry heartbeat.
- Queue retry storms và quota saturation.
- Download link unusual usage hoặc revoke failures.

### 23.2. Triage theo safety trước

```text
Alert received
  -> identify trusted job/tenant/actor/workload scope
  -> determine last durable state and external effects
  -> quarantine output or stop new risky actions when necessary
  -> preserve protected audit/evidence
  -> classify failure vs policy denial vs unknown outcome
  -> choose bounded retry, reconcile, revoke, cleanup, or escalation
  -> verify invariants and restore permitted service
```

Không gọi lại `exportService.processEverything()` chỉ để “làm job chạy lại” khi chưa biết object đã ghi.

### 23.3. Khi PDP/PIP không hoạt động

- Với **new sensitive export**, không enqueue executable job.
- Với **already accepted jobs**, kiểm grant validity/failure policy trước execution.
- Có thể trả `503`/`PENDING` và ghi status không nhầm DENY.
- Khi phục hồi, re-evaluate bằng current ACL/grant, không giả policy vẫn PERMIT như trước outage.
- Theo dõi backlog và per-tenant fairness.

### 23.4. Khi KMS không hoạt động

- Dừng tạo plaintext output; không “mã hóa tạm bằng password của app”.
- Giữ encrypted staging nếu có, trong private scope.
- Retry theo deadline/quota/grant, không vô hạn.
- Escalate nếu encryption key bị revoke/compromise thay vì outage bình thường.
- Có DR/key recovery runbook được phê duyệt.

### 23.5. Khi storage outcome chưa biết

1. Đánh dấu `AWAITING_RECONCILIATION`.
2. Xác minh stable object key, version, digest, encryption context.
3. Nếu object đã tồn tại đúng scope, tiếp tục safe finalization.
4. Nếu chứng minh không có effect, bounded retry cùng intent.
5. Nếu object sai/malicious/unknown, quarantine và có incident owner.
6. Không cấp download URL trước khi outcome được xác minh.

### 23.6. Khi audit sink không hoạt động

Nếu audit là mandatory, giữ `PENDING_AUDIT` hoặc từ chối completion. Với durable outbox, đảm bảo stored event intent không bị app tự xóa và có replay/dedup. Không ghi `COMPLETED` có thể tải khi audit contract chưa đạt.

### 23.7. Khi operator cần break-glass

Emergency access phải là **identity riêng**, incident/case ID, action/tenant/resource scope, approval/SoD khi cần, TTL tự thu hồi và audit độc lập. Không dùng shared global root password hoặc `SKIP_AUTHZ` vĩnh viễn. Một emergency path có thể giúp phục hồi KMS/PDP nhưng không mặc nhiên được mở đọc dữ liệu mọi tenant.

### 23.8. Sau sự cố

Review attack path/failure chain, thời gian detection, data impact, TTL/exceptions, lỗ hổng state machine và coverage tests. Thêm regression test **đúng checkpoint đã gây lỗi**; không chỉ thêm dashboard.

## 24. Tính quan sát được của default và failure state

### 24.1. Các metrics

| Metric | Tác dụng |
| --- | --- |
| `authz_decision_count{kind,action}` | Theo dõi PERMIT/DENY/INDETERMINATE |
| `authz_policy_epoch_by_worker` | Phát hiện version drift |
| `job_state_age_seconds{status}` | Job stuck, cleanup và recovery |
| `job_transition_rejected_total` | Detect invalid/replayed transitions |
| `job_duplicate_intent_total` | Theo dõi idempotent retry |
| `job_unknown_outcome_total` | Storage/provider ambiguous writes |
| `worker_lease_conflict_total` | Race/fencing vấn đề |
| `grant_revocation_denied_total` | Execution-time enforcement |
| `audit_receipt_age_seconds` | Mandatory audit lag |
| `staging_orphan_count` | Retention/storage leaks |
| `quota_reservation_leak_count` | Availability risk |
| `download_denied_after_revocation_total` | Download-time AuthZ |
| `security_control_heartbeat_age_seconds` | Tránh zero alerts giả |

Tên metrics mang tính tham khảo; **không đặt tenant/user ID thành labels có cardinality cao và rò PII**. Cần sampling/correlation an toàn cho điều tra.

### 24.2. Tracing

Một request có:

```text
trustedTraceRef
  -> request actor / tenant ref
  -> policy decision ref / epoch
  -> admission transaction/job ref
  -> outbox event ref
  -> worker lease/fence ref
  -> staged object digest/version
  -> audit receipt ref
  -> finalization outcome
```

Trace ID **không phải bearer capability**; biết trace ID không được quyền tải data.

### 24.3. Correlation giữa PERMIT và outcome

PDP log `PERMIT` nhưng DB transaction rollback → outcome `CONFLICT` hoặc `NOT_EXECUTED`. Audit không được ghi “export thành công” dựa chỉ vào PDP. Một response `HTTP 403` nhưng object đã tạo trước đó phải bị test phát hiện.

### 24.4. Missing signals

Nếu audit/metrics pipeline chết, dashboard có thể báo 0 DENY/0 errors. Theo dõi **heartbeat, last event timestamp, policy coverage, queue lag và sampling gaps**; không dùng “không có cảnh báo” như chứng minh an toàn.

## 25. Secure fallback, graceful degradation và usability

### 25.1. “Fail closed” quá thô cũng nguy hiểm về vận hành

Trong một dịch vụ production, fail closed cho mọi request/operation có thể làm outage nghiêm trọng và tạo động lực bật bypass ngoài quy trình. Mục tiêu là **fail securely theo rủi ro**:

- Authenticated public metadata với classification đã được chứng minh có thể dùng cache hợp lệ.
- Restricted export khi PDP outage phải defer/deny.
- Job đã tạo khi KMS lỗi có thể retry có hạn.
- Permission grant admin khi identity authority lỗi thì không tự cấp.
- Download sau revoke cần reauthorize theo data class.

### 25.2. Thiết kế degraded mode theo action

| Action | Có fallback hợp lệ? | Điều kiện |
| --- | --- | --- |
| GET public documentation | Có | Trusted public content, bounded TTL |
| GET private contract | Có thể | Fresh scoped approved cache theo revocation contract |
| POST restricted export | Thường không fail-open | Current grant/approval/quota bắt buộc |
| Download completed export | Có thể | Job final, link valid, current rights |
| Rebuild audit backlog | Có | Authenticated replay/dedup, no business side effect |
| Grant admin role | Không nếu policy/approval unavailable | Emergency JIT separately designed |
| Backup decrypt | Không dùng plaintext/root fallback | KMS grant đúng scope |

### 25.3. User-facing trạng thái rõ ràng

```json
{
  "jobRef": "job-A-19",
  "status": "RETRY_WAIT",
  "nextAction": "WAIT",
  "message": "Yêu cầu đang được xử lý lại sau lỗi tạm thời.",
  "retryAfterSeconds": 20
}
```

Không hiển thị “bạn không có quyền” khi thực ra policy service lỗi, nếu điều đó làm người dùng/support tự mở quyền để sửa. Đồng thời không tiết lộ KMS details, internal hostnames hoặc contract existence.

### 25.4. Tránh retry storms từ UI

Khi một job đã có `jobRef`, client nên poll/status với exponential backoff thay vì POST lại key mới mỗi 3 giây. API nên trả `Retry-After`, quotas và authoritative status. Dù client retry không chuẩn, server idempotency vẫn phải có.

### 25.5. Phục hồi đúng mà không hoàn nguyên quyền sai

Rollback/config repair nên ưu tiên **known-good policy và scoped IAM**, không bật anonymous export/public bucket. Nếu permission mới thiếu một grant hợp lệ, bổ sung grant tối thiểu có review/test thay vì trả toàn quyền root.

## 26. Thiết kế privacy và vòng đời dữ liệu trong failure state

### 26.1. Failure cũng tạo dữ liệu

Failed jobs có thể để lại:

- Partial archive trong private staging.
- Log/error trace chứa document identifiers.
- Queue message/failed DLQ payload.
- Audit event chứa metadata của hành động bị DENY.
- Cache entries và old download URLs.
- Idempotency ledger/outbox events đã hết retention.

Không coi “job thất bại” là “không có dữ liệu cần quản lý”.

### 26.2. Retention theo mục đích

| Bản sao | Retention | Cần kiểm |
| --- | --- | --- |
| Staging object | Ngắn, dọn sau terminal/expiry | Không public, encrypted, no orphan |
| Completed output | Theo data classification/purpose | ACL và URL TTL, legal hold khi cần |
| Idempotency record | Đủ chống replay trong support window | Không giữ raw body/PII |
| Queue/DLQ | Hạn chế, có recovery requirements | Không chứa documents/secrets |
| Audit evidence | Theo mục đích/obligations | Minimal PII, reader roles, tamper protection |
| Backups | RPO/RTO và privacy policy | Restore security/privacy reconciliation |
| Policy cache | TTL/epoch theo risk | Không stale privileged PERMIT |

### 26.3. Không tự giữ dữ liệu mãi vì “để debug”

Trong môi trường thử nghiệm, dùng synthetic data; production incident snapshot cần explicit authority, encryption, access control và deadline cleanup. Không upload plaintext customer exports vào ticket hoặc shared chat làm đường điều tra mặc định.

### 26.4. Restore và trạng thái quyền

Snapshot cũ có thể chứa revoked grant, user bị xóa hoặc policy trước một security fix. Phục hồi trong sandbox cách ly, **reapply current security/privacy state** rồi mới promote. Không dùng “restore thành công” làm kết luận rằng hệ thống phục hồi an toàn.

## 27. Workshop: triển khai thiết kế theo 7 vòng

### 27.1. Vòng A — Viết yêu cầu như các bất biến

**Đầu vào:** mô tả nghiệp vụ ở Mục 1.

**Thực hiện:**

1. Liệt kê principal, resource, action, classification và side effects.
2. Viết ít nhất 10 security invariants, một vài business invariants.
3. Với mỗi invariant, chỉ ra boundary có authority và test.
4. Phân biệt hard constraints và tradeoffs có thể điều chỉnh.

**Mẫu worksheet:**

| ID | Bất biến | Enforcement boundary | Negative test |
| --- | --- | --- | --- |
| INV-01 | A không export B | API resource PEP + worker + DB IAM | Cross-tenant request/job |
| INV-03 | PDP lỗi không PERMIT | API/worker decision decoder | Inject PDP timeout |
| INV-06 | Retry không duplicate logical output | Job ledger + object key | Lost ACK + replay |
| INV-08 | Không plaintext fallback | Worker/KMS/storage IAM | Inject KMS outage |
| INV-12 | Required audit không bị bỏ | Job finalization + audit sink | Collector outage |

**Tiêu chí đạt:** mỗi câu “an toàn” được biến thành “khi X xảy ra, Y không được phép xảy ra, và test Z chứng minh”.

### 27.2. Vòng B — Quyết định defaults

**Thực hiện:**

- Đề xuất default config cho authentication/authorization, project scope, approval, encryption, object visibility, TTL, quotas, retries, timeout, audit và error responses.
- Với mỗi default, trả lời “ai có thể override?” và “override có được review/audit không?”.
- Thiết kế startup validation khi security-critical config bị thiếu.
- Viết ít nhất 10 negative tests cho input thiếu/sai/cố tình giả mạo.

**Kết quả mong đợi:** bảng có owner, default value, effective enforcement location và test ID.

### 27.3. Vòng C — State machine và transition guards

**Thực hiện:**

1. Vẽ authorization decision machine riêng.
2. Vẽ export job machine riêng.
3. Đánh dấu terminal/nonterminal states.
4. Gắn mỗi transition với actor/workload được phép, deadline, grant/version/lease checks.
5. Liệt kê các transition bị cấm như `CANCELLED → RUNNING` hay `INDETERMINATE → COMPLETED`.
6. Xây một bảng trạng thái treo có owner và cleanup/reconciliation.

**Bài thử:** Worker W1 đang upload, lease hết hạn và W2 được claim lại. Một object PUT của W1 cuối cùng thành công. Trạng thái nào cần giữ để W2 không tạo output mới, và ai có quyền finalize? Câu trả lời phải đề cập **fencing, stable object key, reconciliation và final status guard**.

### 27.4. Vòng D — Persistence, idempotency và quota

**Thực hiện:**

- Viết bảng jobs, unique idempotency constraint, state/version, deadline, lease và object references.
- Thiết kế atomic admission transaction gồm policy-bound state, quota reservation, idempotency claim, job và outbox.
- Phân biệt DB transaction với external object storage.
- Thiết kế consumer dedup, stable output key và reconciliation.
- Xây ít nhất 8 concurrency/duplicate tests.

**Bài thử:** Hai API instances nhận cùng key đồng thời; cả hai được policy PERMIT. Chứng minh DB chỉ có một accepted logical intent, quota không bị reserve hai lần và queue duplicate không tạo hai outputs.

### 27.5. Vòng E — Failure injection và safe degradation

**Thực hiện:**

- Chọn ít nhất 12 checkpoint trong Mục 22, bao gồm lost ACK sau side effect.
- Mô phỏng từng failure trong sandbox với deterministic test hooks.
- Kiểm security/integrity/availability/evidence.
- Với unknown outcome, không cho phép retry trước reconciliation.
- Định nghĩa những status phản hồi người dùng có thể quan sát.

**Bài thử:** Audit collector nhận event nhưng ACK mất; object staging đã được xác minh. Không được trả link nếu required audit receipt chưa có. Lập state transition và eventual cleanup plan.

### 27.6. Vòng F — Vận hành, rollout, rollback

**Thực hiện:**

1. Xây alerts cho job stuck, grants stale, policy drift, object orphan, audit missing.
2. Chạy positive tests để kiểm SLO và false-deny.
3. Tạo canary/protected release với verified config/artifact digest.
4. Chọn safe rollback cho config/role/policy, không trả superuser credentials.
5. Tập diễn tập khôi phục một job `AWAITING_RECONCILIATION` và một job `PENDING_AUDIT`.
6. Ghi ADR với alternatives, lý do và residual risk.

### 27.7. Vòng G — Review chéo

Một reviewer khác đóng vai:

- **Attacker:** tìm đường giả tenant, reuse grant, replay/duplicate, bypass PEP.
- **SRE:** gây lỗi dependency, outage, stale policy và rollback.
- **Privacy:** tìm raw PII/logs/orphaned copies.
- **Domain owner:** đảm bảo workflow hợp lệ không bị chặn sai.
- **Auditor:** đối chiếu decision, enforcement và effect.

Nhóm thiết kế phải trả lời bằng **test/evidence**, không chỉ hình vẽ hoặc cam kết.

## 28. Bộ deliverables người học cần nộp

### 28.1. Các tệp/bản mô tả dự kiến

Trong môi trường bài tập do người học tự tạo (không phải workspace của agent viết bài), một bộ hồ sơ có thể gồm:

```text
secure-export-project/
  01-threat-model.md
  02-trust-boundaries.mmd
  03-security-invariants.md
  04-defaults-and-overrides.yml
  05-authz-state-machine.mmd
  06-export-job-state-machine.mmd
  07-transition-matrix.md
  08-http-api-contract.md
  09-persistence-and-idempotency.sql
  10-failure-mode-matrix.md
  11-integration-test-plan.md
  12-fault-injection-results.md
  13-observability-and-runbook.md
  14-ad-rationale.md
  15-residual-risks.md
```

Đây là **danh sách đầu ra cho học viên**, không phải yêu cầu agent hiện tại tạo các tệp ấy. Bài học này chỉ là một Markdown.

### 28.2. Tiêu chuẩn cho threat model

Tài liệu phải nêu:

- Actors, assets, trust roots và data classifications.
- Luồng data/control/backup/audit, bao gồm async paths.
- Ít nhất ba foothold assumptions.
- Abuse cases liên quan default, fail-open và partial failure.
- Các đường tác động/boundary bảo vệ và residual risks.

### 28.3. Tiêu chuẩn cho state machines

- Danh sách trạng thái đầy đủ, không dùng generic `FAILED` cho mọi thứ.
- Guard, quyền actor và dữ liệu authoritative cho từng transition.
- Termination/expiry và cleanup policy.
- Forbidden transitions được test.
- Exactly-what-is-unknown rõ cho mỗi `AWAITING_RECONCILIATION`.
- Cách xử lý lease, concurrency, duplicate và stale revoke.

### 28.4. Tiêu chuẩn cho policy/default

- Từng default có lý do và test.
- Không có client-controlled authority.
- Unknown config/action không dẫn tới ALLOW.
- Xử lý `INDETERMINATE` khác `DENY`, nhưng đều không tự cấp quyền.
- Không có plaintext/public output fallback.
- Có policy cho audit, TTL, quota và emergency.

### 28.5. Tiêu chuẩn cho test evidence

Một bản ghi nên có:

```text
Test ID / invariant ID
  setup: synthetic tenant and verified principal
  fault checkpoint: exact stage before/after side effect
  input: canonical intent/grant/policy version
  expected state transition
  expected DB/outbox/storage/KMS/audit effects
  actual evidence and trace
  disposition: PASS / FAIL / NEEDS_REVIEW
  owner + artifact/version under test
```

Không giả tạo evidence PASS nếu chỉ có mocked result; phân biệt “unit logic PASS” với “effective IAM integration PASS”.

### 28.6. Tiêu chuẩn cho ADR

ADR nêu:

1. Context/trust boundaries.
2. Hard invariants và SLO.
3. Alternatives (đơn giản/in-process, distributed, managed services).
4. Decision và trách nhiệm enforcement.
5. Why not các phương án còn lại.
6. Failure semantics và data consistency.
7. Version/rollout/rollback và incident behavior.
8. Verification/evidence và remaining risks.

## 29. Bài đánh giá thiết kế: phân tích 12 phản ví dụ

### 29.1. Phản ví dụ A — “Mọi lỗi đều là 403”

```ts
catch (err) {
  return http403("Not permitted");
}
```

**Vấn đề:** che phân biệt DENY với PDP/KMS/DB outage; khó vận hành và có thể làm người dùng/support tìm cách bypass. **Sửa:** typed errors và status/failure states đúng; không privileged side effects.

### 29.2. Phản ví dụ B — “KMS chết thì lưu plaintext”

```text
encryption failed
  -> write archive without encryption
  -> mark COMPLETED to meet SLO
```

**Vấn đề:** confidentiality invariant bị phá. **Sửa:** RETRY_WAIT/FAILED_FINAL, private staging/cleanup; không public link.

### 29.3. Phản ví dụ C — “PDP timeout thì cho”

```ts
const allowed = await policy.check(input).catch(() => true);
```

**Vấn đề:** một dependency outage biến thành global privilege escalation. **Sửa:** INDETERMINATE, deny/defer hoặc valid scoped cache đúng risk.

### 29.4. Phản ví dụ D — “Queue đã có approved=true”

```json
{"jobRef":"job-A-19","approved":true,"tenantId":"tenant-A"}
```

**Vấn đề:** producer/actor có thể giả message hoặc replay. **Sửa:** worker load canonical job/grant từ authority và kiểm workload/delegation at execution.

### 29.5. Phản ví dụ E — “Timeout nghĩa là chưa ghi”

```text
PUT object -> timeout -> PUT again to random new object key
```

**Vấn đề:** duplicate/leak/orphan. **Sửa:** stable key, AWAITING_RECONCILIATION, checksum/version verify.

### 29.6. Phản ví dụ F — “Lúc enqueue đã kiểm quyền”

```text
approval at T0 -> queue delayed 3 hours -> grant revoked T1
                         -> worker blindly executes T2
```

**Vấn đề:** stale grant. **Sửa:** current execution-time grant/epoch hoặc carefully specified bounded delegated capability.

### 29.7. Phản ví dụ G — “Tắt quota store thì cứ cho unlimited”

**Vấn đề:** one-tenant abuse có thể làm outage toàn service. **Sửa:** bounded local budget theo risk hoặc defer; không unlimited default.

### 29.8. Phản ví dụ H — “Worker đã upload nên job COMPLETED”

**Vấn đề:** chưa verify output/checksum/tenant, DB chưa commit, audit chưa durable, link có thể chưa được phép. **Sửa:** staging → verify → PENDING_AUDIT → finalization → download-time AuthZ.

### 29.9. Phản ví dụ I — “Cancel xong là undo”

**Vấn đề:** external user có thể đã tải bản sao, storage/worker đang có in-flight writes. **Sửa:** CANCEL_REQUESTED, fencing/cancel checkpoints, revoke future links, cleanup/evidence; không hứa đảo mọi effect.

### 29.10. Phản ví dụ J — “Khi DB role bị DENY thì dùng root”

**Vấn đề:** least privilege bị bỏ đúng lúc lỗi; một lỗi cấu hình nhỏ mở blast radius. **Sửa:** sửa grant tối thiểu có review/canary, hoặc defer action có rủi ro.

### 29.11. Phản ví dụ K — “Không có alerts nghĩa là khỏe”

**Vấn đề:** collector chết làm 0 alerts. **Sửa:** heartbeat, freshness, feed coverage, expected event-rate checks.

### 29.12. Phản ví dụ L — “Rollback bật config cũ”

**Vấn đề:** config cũ cho public storage, role wildcard, weak TLS hoặc allow-all. **Sửa:** protected known-good bundle, versioned security constraints và regression tests trước promote.

### 29.13. Nhiệm vụ

Với mỗi phản ví dụ, người học phải ghi:

| Câu hỏi | Yêu cầu |
| --- | --- |
| Bất biến nào bị phá? | Dẫn INV-xx cụ thể |
| Lỗi ở trust boundary nào? | Actor, PEP, worker, DB, KMS, audit... |
| Default/failure state đúng là gì? | Tên state rõ |
| Có side effect chưa rõ không? | Nếu có, cần reconciler |
| Test nào chứng minh đã sửa? | Negative, positive, fault injection |
| Việc sửa có ảnh hưởng availability không? | Có SLO/escape hatch hợp lệ |

## 30. Acceptance criteria và minh chứng nghiệm thu

### 30.1. Tập tiêu chí tối thiểu

| ID | Điều kiện nghiệm thu | Cách chứng minh |
| --- | --- | --- |
| AC-01 | Không export cross-tenant | REST/worker/data-layer negative tests |
| AC-02 | Unknown/missing policy không PERMIT | PDP fault tests |
| AC-03 | Không public/plaintext fallback | IAM/KMS/storage tests |
| AC-04 | Một canonical intent → một logical job | DB concurrency/idempotency tests |
| AC-05 | Execution-time grant enforced | Revoke-before-execution test |
| AC-06 | Không duplicate effect sau lost ACK | Reconcile + object checksum test |
| AC-07 | Terminal states không bị đảo | State transition property tests |
| AC-08 | Audit mandatory không bị bypass | Sink outage test + receipt evidence |
| AC-09 | Quota/tenant isolation giữ khi quá tải | Concurrency/load budget tests |
| AC-10 | Download yêu cầu current permission | Revoke/download tests |
| AC-11 | Orphaned objects/leases/quota được dọn | Lifecycle tests |
| AC-12 | Legitimate export đạt SLO | Positive integration/load tests |
| AC-13 | Security config fail-safe on missing/invalid | Startup/infrastructure policy tests |
| AC-14 | Canary/rollback không giảm security epoch | Protected release gate tests |
| AC-15 | Recovery không hồi sinh quyền đã revoke | DR sandbox rehearsal |

### 30.2. Definition of Done cho một bài hands-on

**Đạt** khi người học nộp đầy đủ diagrams, tables, pseudocode/implementation, test evidence và ADR; mọi hard invariant được chứng minh trong phạm vi exercise sandbox. Không đánh dấu **PASS** cho một đề xuất nếu chỉ mô tả ý định mà chưa có guard/test.

### 30.3. Invariant mạnh nhất phải được phát biểu rõ

Một kết luận có thể kiểm:

> Khi actor/tenant/resource/grant hoặc policy chưa được xác minh, Export Service không tạo executable job hoặc public output. Khi external effect chưa xác định, hệ thống giữ trạng thái reconcile; không tự cấp phép, retry mù hoặc thông báo COMPLETED.

### 30.4. Dùng property-based/stateful testing khi phù hợp

Thay vì chỉ test từng route, tạo random sequences của events:

```text
REQUEST, APPROVE, REVOKE, ENQUEUE, CLAIM,
TIMEOUT, RETRY, CANCEL, EXPIRE, RECONCILE, DOWNLOAD
```

Assert **mọi sequence** đều không:

- Chuyển terminal state → running trái luật.
- Phát link khi thiếu current permission/output verified.
- Có hai active lease fences cùng quyền finalize.
- Chuyển `INDETERMINATE` thành export effect.
- Tạo output vượt scope/tenant/grant.

Property tests bổ sung integration tests với effective IAM; không thể chứng minh mọi production failure modes chỉ bằng random test generator.

## 31. ADR mẫu — Secure defaults và failure states cho Export Service

```text
ADR-174: Thiết kế mặc định an toàn và state machine tường minh
         cho Secure Export Service đa tenant

Bối cảnh:
- SaaS đa tenant cho phép export hồ sơ INTERNAL/RESTRICTED.
- Export là async, có DB job/outbox, worker, KMS, object storage,
  audit sink và user download.
- Các dependency có thể timeout/partial fail; client có thể retry,
  user grants bị revoke trong lúc queue backlog.
- Legacy behavior mặc định mở quyền khi PDP/quota unavailable,
  retries không có stable intent và public object URLs quá dài.
- Mục tiêu bảo vệ cross-tenant isolation, PII, integrity,
  availability và khả năng phục hồi sau sự cố.

Mục tiêu:
- Không một unknown/unauthorized state dẫn đến protected effect.
- Defaults: require AuthN, deny unknown resource/action, private
  encrypted output, bounded quotas/retries/TTL, protected audit.
- Failure được phân loại và thể hiện bằng trạng thái rõ:
  DENIED, DEFERRED, RETRY_WAIT, AWAITING_RECONCILIATION,
  PENDING_AUDIT, FAILED_FINAL, EXPIRED, CANCELLED.
- Một business intent chỉ tạo một logical export, kể cả retry.
- Execution-time authorization và download-time permission.
- Không làm false-deny/availability outage kéo dài mà không có
  recovery path và SLO được phê duyệt.
- Đo hiệu quả qua test, runtime IAM, audit evidence và DR drill.

Quyết định:
- Áp dụng verified principal/tenant/resource từ authority tin cậy,
  không chấp nhận client "isAdmin", "approved" hay raw tenant ID
  làm nguồn quyết định.
- PEP cuối tại API admission, worker execution và download;
  data-layer IAM/KMS/storage scope là defense in depth.
- Policy decision có PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE.
  Chỉ PERMIT với obligations được thỏa mới cho side effect.
- Mọi security-critical config thiếu/invalid phải fail startup
  hoặc refuse protected action; không allow-all fallback.
- Export admission dùng transaction cho quota reservation,
  idempotency claim, job và outbox intent; HTTP 202 không phải
  một bảo đảm export đã hoàn thành.
- Worker yêu cầu fresh/bounded valid job grant, principal,
  action/tenant/project scope và current lease/fence trước effect.
- Job state machine phân biệt retryable, denied, expired,
  cancelled, permanent failure và ambiguous external outcome.
- Object storage dùng stable private staging key, encrypted output,
  checksum/manifest verify, lifecycle cleanup và short-lived URL.
- Lost ACK sau storage write -> AWAITING_RECONCILIATION;
  re-check stable key/checksum, không blind duplicate upload.
- Required audit không được silently bypass; restricted output
  chỉ release khi receipt/approved audit semantics đạt.
- Quota/concurrency/retry budget giới hạn theo actor/tenant/cost.
- Cancelling a running job requests stop/cleanup, không
  cam kết undo một download đã hoàn tất.
- Positive, negative, race và fault-injection tests trước rollout.
- Canary/rollback giữ least privilege, minimum security epoch,
  verified artifact digest và observability coverage.
- Quản lý orphaned staging, old grants, DLQ, audit intents,
  expiry và privacy state trong recovery/DR.

Không chọn:
- Generic catch -> PERMIT/COMPLETED để giữ HTTP success.
- Gửi plaintext output khi KMS unavailable.
- Dùng queue field "approved=true" làm authority.
- Trust idempotency key nhưng không kiểm actor/tenant/intent.
- Assume timeout => effect not committed.
- Retry bằng object key/random command mới sau ACK mất.
- Đánh dấu job COMPLETED ngay sau enqueue/storage PUT.
- Public bucket hoặc signed URL không hết hạn.
- Fail-open unlimited quota khi rate-limit store lỗi.
- Dùng global DB/KMS/storage root credentials ở worker.
- Reset root/fail-open khi refactor policy gặp false deny.
- Mark all errors 403 và che tình trạng dependency outage.

Đánh đổi:
- Job/approval/lease/receipt state machine phức tạp hơn
  happy-path queue.
- Idempotency, outbox và reconciler đòi persistence/operations.
- Strict authorization và required audit có thể tăng latency
  hoặc khiến sensitive jobs PENDING trong outage.
- Storage staging/finalization và private URL thêm chi phí.
- Short-lived grants có thể hết hạn với jobs chạy chậm;
  cần user workflow xin approval lại.
- Per-tenant quota và data isolation đòi metrics/capacity plan.
- Rollback/DR phải kiểm policy/ACL/retention, phức tạp hơn
  khôi phục database snapshot.

Tiêu chí chấp nhận:
- Cross-tenant/fake client authority bị DENY trước DB/outbox,
  data read/output; test actual sandbox IAM và side effects.
- Unknown policy, missing config, expired grants, quota outage
  không tạo executable jobs ngoài risk policy.
- Concurrent duplicate intent tạo một logical job/output,
  job terminal states không được retry về RUNNING.
- After-storage lost ACK vào AWAITING_RECONCILIATION;
  no public URL trước verified finalization/audit.
- KMS/storage access failure không ghi plaintext/public archive.
- Mandatory audit offline -> PENDING_AUDIT hoặc safe block.
- Cancellation/expiry ngăn execution mới, cleanup có owner.
- Legitimate users có quyền vẫn export đúng scope trong SLO.
- Heartbeats, policy version distribution, orphan/stuck jobs,
  grant expiry và audit lag có alerts/runbooks.
- Release/policy rollback không hồi sinh allow-all/root/public
  storage defaults hoặc revoked roles.

Rủi ro còn lại:
- Compromised worker có thể lộ dữ liệu nằm trong grant hợp lệ;
  giảm bằng scoped IAM, network isolation, TTL và monitoring.
- External consumers có thể giữ bản sao đã tải trước revoke;
  download link expiry không thu hồi kiến thức đã lộ.
- Multi-region PIP/policy consistency có bounded stale windows
  tùy action; cần công bố và test.
- Object store, DB, audit không có transaction chung; reconciler
  có thể cần manual triage khi metadata/checksum không rõ.
- Critical denial trong outage có thể ảnh hưởng availability;
  runbooks và capacity/SLO phải được duy trì.
- Policy/IAM implementation bug vẫn có thể tồn tại dù tests PASS;
  cần QA chuyên môn, defense in depth và audit.

Điều kiện xem lại quyết định:
- Data classification/regulatory constraints thay đổi.
- Export volume/queue age khiến grant TTL quá ngắn.
- Cross-region consistency requirements tăng.
- Incident phát hiện duplicate side effect hoặc data leak.
- Chuyển sang provider/storage có consistency/durability
  semantics khác cần cập nhật reconciliation protocol.
- Policy engine/quota/KMS/monitoring availability SLO thay đổi.
```

### 31.1. Điều gì khiến ADR có giá trị?

Nó ghi **quyết định có thể phản biện**: ai được quyền, fail ở đâu, trạng thái nào được dùng, vì sao không retry mù, khi nào rollback, cách test và rủi ro còn lại. ADR không đồng nghĩa implementation được QA hoặc production deployment được phê duyệt.

### 31.2. ADR cần được versioned

Khi đổi retention, KMS key strategy, audit requirement hoặc policy engine, phải xem lại failure matrix và trạng thái liên quan. Không sửa config một lần rồi cho rằng security contract cũ vẫn đúng.

## 32. Rubric tự chấm bài thực hành

### 32.1. Các nhóm tiêu chí

| Nhóm | Trọng số tham khảo | Mức đạt |
| --- | ---: | --- |
| Threat model + invariants | 15% | Đúng assets, boundaries, actor, side effects |
| Secure defaults | 15% | Explicit defaults, owners, override control, tests |
| State machine + failure taxonomy | 20% | Không generic FAILED, guard/expiry/reconcile |
| Idempotency/transactions/worker | 20% | Stable intent, atomic claim, current grant, no duplicate |
| Data/cryptography/audit isolation | 10% | Private encrypted outputs, scoped IAM, receipts |
| Negative/positive/fault tests | 10% | Có evidence actual effects và SLO |
| Operations/rollback/ADR | 10% | Alerts, runbooks, controlled rollback, residual risk |

Trọng số chỉ là ví dụ đào tạo. **Không cộng điểm để bù một hard security invariant bị phá** (ví dụ public plaintext export). Một thiết kế có critical fail-open phải được sửa dù phần trình bày rất tốt.

### 32.2. Bốn mức đánh giá

**Chưa đạt:** Có happy path nhưng không có safe default, không xác định unknown outcome, hoặc dùng error fallback mở quyền.

**Cơ bản:** Có deny by default, state machine và test đơn giản, nhưng chưa xử lý lost ACK/race/revoke/quota.

**Đạt:** Có guarded transitions, idempotency, execution-time AuthZ, KMS/storage/audit failure handling, negative/positive tests và runbook.

**Tốt:** Chứng minh các invariants với effective sandbox IAM, deterministic fault injection, reconciler, lifecycle cleanup, rollout evidence và ADR có risk acceptance/owner.

### 32.3. Rubric kiểm riêng failure states

| Điểm cần có | Chưa đạt khi | Đạt khi |
| --- | --- | --- |
| Outcome unknown | Timeout luôn = FAILED | Có AWAITING_RECONCILIATION + proof |
| PDP failure | Error => ALLOW | INDETERMINATE => no privileged effect |
| Storage/KMS | Plaintext fallback | Private encrypted staging/defer |
| Duplicate | New key/new output mỗi retry | Stable intent/object + dedup |
| Worker authorization | Tin queue approved flag | Current verified grant at execution |
| Audit | Chỉ log success | Decision, enforcement, outcome + receipt |
| Cancellation | Tuyên bố undo mọi thứ | Safe checkpoints và cleanup/revoke |
| User experience | Tất cả lỗi chung 403 | Distinct status, safe messages, SLO |

### 32.4. Peer review câu hỏi ngắn

1. Chỉ cho reviewer một scenario **ACK mất sau storage commit**; họ có thể chỉ rõ state và cách reconcile không?
2. Nếu PDP sập 20 phút, có bất kỳ line nào tự gọi `return true` không?
3. Nếu một tenant admin bị revoke trước job execution, output có còn tạo không?
4. Nếu DB transaction rollback sau quota claim, quota có bị leak không?
5. Nếu người dùng bấm cancel khi object upload còn chạy, liệu output có thể bị public nhầm không?
6. Nếu logs/audit sink chết, dashboard zero alerts có kích hoạt cảnh báo freshness không?

## 33. Checklist trước khi bàn giao thiết kế

### 33.1. Defaults và trust boundaries

- [ ] AuthN verified by issuer/audience/expiry, no anonymous export by default.
- [ ] Tenant/project/role/resource ownership không lấy từ raw client claims.
- [ ] Unknown action/config/approval/classification không default PERMIT/public.
- [ ] Export scope chỉ nằm trong resources đã được cấp.
- [ ] Worker identity không thay user grant.
- [ ] Private encrypted output, short-lived links, no plaintext/public fallback.
- [ ] Security-critical configuration fail-safe khi thiếu/invalid.
- [ ] Overrides/feature flags có authority, review, TTL và audit.
- [ ] DB/KMS/storage/queue/audit least privilege được test bằng role hiệu lực.
- [ ] Không có global root fallback.

### 33.2. Authorization/state machine

- [ ] Decision phân biệt PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE.
- [ ] DENY/UNKNOWN không tạo protected side effect.
- [ ] API admission, worker execution và download đều có final PEP.
- [ ] Approval/step-up/quota obligations được enforce trước effect.
- [ ] Current grant/ACL version và TOCTOU semantics rõ.
- [ ] Mỗi state transition có actor, guard, deadline và audit.
- [ ] Terminal states không tự bị đảo.
- [ ] Không dùng generic FAILED cho một unknown external effect.
- [ ] `AWAITING_RECONCILIATION` có owner, deadline và safe recovery.
- [ ] `PENDING_AUDIT` không bị coi COMPLETED khi receipt chưa có.
- [ ] CANCEL_REQUESTED xử lý in-flight effects và cleanup đúng.
- [ ] EXPIRED/DENIED không tự renew/grant lại.

### 33.3. Transactions/queue/storage

- [ ] Idempotency key scoped actor/tenant/action và canonical intent.
- [ ] Same key + different intent → conflict.
- [ ] Job, quota và outbox admission atomic theo contract.
- [ ] Consumer dedup, lease/fencing, restart recovery và stable object key.
- [ ] No assumption of atomic DB + object storage.
- [ ] Staging private/encrypted/retention-limited, checksum/manifest verified.
- [ ] Storage lost ACK triggers reconcile before retry/finalize.
- [ ] Final output accessible only after verified state and permissions.
- [ ] Quota/retry budget bounded; per-tenant fairness và pool isolation.
- [ ] Cleanup/reconciliation giải phóng quota, leases, staging và data copies.
- [ ] Audit event không chứa raw secret/document và có independent authority.
- [ ] Backups/restore giữ security/privacy state.

### 33.4. Failure và recovery

- [ ] PDP/PIP/IdP unavailable không fail-open.
- [ ] KMS unavailable không plaintext fallback.
- [ ] DB commit ACK lost không tạo duplicate job khi client retry.
- [ ] Object upload ACK lost không tạo object mới mù.
- [ ] Audit sink outage giữ mandatory evidence contract.
- [ ] Policy cache staleness, revocation và version epoch được test.
- [ ] Network/TLS failure không skip verify.
- [ ] Emergency JIT/break-glass có scope/TTL/approval/audit.
- [ ] Runbooks phân biệt technical error, policy deny và unknown outcome.
- [ ] Alerts có heartbeat/freshness, không tin zero errors khi collector down.
- [ ] Canary/rollback không restore insecure config/privileged credentials.
- [ ] Incident response có containment, audit preservation, validation và remediation.

### 33.5. Chất lượng thực hành

- [ ] Có threat model và ít nhất một attack path từ mỗi client/worker/control plane.
- [ ] Có bảng default bao phủ tất cả security-critical controls.
- [ ] Có hai state machines với transition/forbidden transitions rõ.
- [ ] Có DB/HTTP/worker pseudocode và assumptions minh bạch.
- [ ] Có negative tests cho AuthZ, KMS, storage, queue, audit, quota và rollback.
- [ ] Có positive tests cho user hợp lệ và SLO.
- [ ] Có lost-ACK, race/TOCTOU, revoke, duplicate, cancel fault tests.
- [ ] Có test evidence về no protected side effects.
- [ ] Có ADR/owner/rollout/rollback/residual risk.
- [ ] Không tuyên bố hoàn thành QA bảo mật chỉ vì Markdown được ghi/readback.

## 34. Câu hỏi tự đánh giá

1. **Secure default** là gì và khác failure handling ở điểm nào?
2. Vì sao một `status=DENIED` do policy khác `INDETERMINATE` do dependency outage?
3. Khi actor không gửi tenant ID, server có nên chọn tenant đầu tiên trong danh sách không?
4. Khi client không chọn export scope, default nào bảo vệ tránh xuất mọi dữ liệu?
5. Vì sao `approved=true` trong request/queue message không thể thay verified approval grant?
6. Một actor có token hợp lệ nhưng project ACL không đủ thì xử lý thế nào?
7. Gateway verified JWT có đủ để worker đọc dữ liệu của tenant khác không?
8. Vì sao workload identity và delegated user grant cần tách riêng?
9. Những nguồn nào nên cung cấp project tenant/owner/classification?
10. Tại sao missing classification không được mặc định là `PUBLIC`?
11. Hãy nêu năm hard security invariants của Secure Export Service.
12. Khi PDP trả `NOT_APPLICABLE`, có thể tiếp tục export nếu business role là manager không?
13. Những yêu cầu step-up/approval/quota nào có thể là policy obligations?
14. Tại sao một policy `PERMIT` ở admission không tự cho phép download mãi về sau?
15. Trong trạng thái authorization, `PERMITTED` có đồng nghĩa job `COMPLETED` không?
16. Tại sao `AWAITING_APPROVAL` không thể được worker xem là QUEUED?
17. Khi một approval bị từ chối, job có được tự gia hạn rồi chạy không?
18. Vì sao một job `COMPLETED` không được scheduler chuyển lại `RUNNING`?
19. `FAILED_FINAL` khác `RETRY_WAIT` và `AWAITING_RECONCILIATION` thế nào?
20. Vì sao timeout sau upload object không chứng minh upload chưa commit?
21. Ở trạng thái `AWAITING_RECONCILIATION`, ai nên kiểm object existence/checksum?
22. Stable staging object key giảm nguy cơ duplicate output ra sao?
23. Nếu checksum staging không khớp, có được tạo signed URL không?
24. Khi KMS không phản hồi, tại sao không được lưu plaintext tạm?
25. Vì sao encryption-at-rest không thay authorization theo tenant?
26. Những attributes nào cần bind vào KMS encryption context/output manifest?
27. Nếu archive thuộc tenant A được lưu ở prefix B, control nào phải chặn?
28. Vì sao private bucket là cần nhưng chưa đủ nếu signed URL tồn tại hàng tháng?
29. Khi download URL hết hạn, có thể tự cấp lại mà không kiểm user permission không?
30. Một request `GET /exports/{jobId}` cần kiểm quyền như thế nào?
31. Khi user bấm cancel một job đang upload, vì sao không ghi ngay `CANCELLED`?
32. Một tệp đã được user tải có thể bị “undo” bằng cancel không?
33. Lease và fencing token giúp ngăn hai workers cùng finalize thế nào?
34. Nếu worker W1 upload xong sau khi lease hết và W2 đã claim, xử lý ra sao?
35. Tại sao cần test exactly one row updated trong compare-and-set?
36. Khi DB transaction admission rollback, outbox event có được xuất bản không?
37. Outbox có tạo exactly-once business effects trên object storage không?
38. Idempotency key cần scope theo những trường actor/tenant/action nào?
39. Vì sao cùng idempotency key với canonical intent khác phải trả conflict?
40. Nếu client dùng key khác cho cùng business intent, idempotency key alone có đủ không?
41. Canonical intent digest nên tránh những nhược điểm nào của raw JSON hash?
42. Khi client timeout sau khi DB commit, retry cùng key phải trả kết quả gì?
43. Quota reservation phải được giải phóng trong những terminal/timeout states nào?
44. Race `SELECT count(*)` rồi enqueue có thể vượt quota như thế nào?
45. Khi quota store offline, vì sao không default unlimited?
46. Một tenant spam exports có thể ảnh hưởng login/billing bằng các đường nào?
47. Bulkhead, backpressure và retry budget nên phối hợp thế nào?
48. Tại sao infinite retries có thể kéo dài một sự cố dependency?
49. `Retry-After` có ý nghĩa gì và không thể thay thế điều gì?
50. Circuit breaker có thể tạo fail-open authorization bằng một line code nào?
51. Khi policy outage, phản hồi 503 và 403 có ý nghĩa khác nhau ở audit/UX ra sao?
52. Trong trường hợp nào safe degraded read có thể hợp lệ, và điều kiện của cache là gì?
53. Vì sao “read-only fallback” vẫn có thể lộ PII?
54. Tại sao audit event `PERMIT` không chứng minh object đã được tạo?
55. Một `HTTP 403` có chứng minh DB/queue/storage chưa có side effect không?
56. Khi audit collector accepted event nhưng durable ACK mất, trạng thái nào thích hợp?
57. Audit log nên có trường gì để nối actor, decision, enforcement và outcome?
58. Vì sao raw JWT, KMS key và signed URLs không nên nằm trong audit/logs?
59. Một application có quyền xóa toàn bộ audit có thể che giấu điều gì?
60. Khi collector chết và dashboard báo zero errors, phải kiểm tín hiệu nào?
61. Nếu policy version giữa regions không đồng nhất, làm sao tránh vulnerable failover?
62. Policy rollback về bản cũ có thể hồi sinh fail-open default như thế nào?
63. Khi security config thiếu `authorizationDefault`, service nên startup thế nào?
64. Một YAML config ghi `publicStorage=false` có đủ chứng minh bucket private không?
65. Vì sao cần kiểm effective cloud IAM/DB permissions trong sandbox, không chỉ mocked functions?
66. KMS DENIED do wrong key scope có nên retry với root key không? Vì sao?
67. Khi job chứa restricted files nhưng output classification ghi INTERNAL, phải xử lý thế nào?
68. Vì sao failed jobs/staging object cũng có retention và privacy requirements?
69. Restore snapshot cũ có thể làm sống lại revoked grants/PII như thế nào?
70. Emergency break-glass cần những trường identity, case, action, TTL, approval nào?
71. Nếu một người dùng đúng quyền vẫn không export được khi PDP chậm, cần đo SLO và false-deny ra sao?
72. Trong fault injection, sự khác nhau giữa KMS lỗi trước upload và storage ACK mất sau commit là gì?
73. Vì sao nên test cả “lost ACK after durable write” thay vì chỉ “storage returns 500 before write”?
74. Một test có status 403 nhưng object tenant B đã xuất hiện nên PASS hay FAIL?
75. State machine có những transition nào tuyệt đối không nên cho phép?
76. Hãy mô tả procedure an toàn để reconcile orphaned private staging object.
77. Một approved export grant bị revoke trong RUNNING cần đáp ứng semantics nào?
78. Theo acceptance criteria, phải có bằng chứng gì trước khi gọi `PENDING_AUDIT → COMPLETED`?
79. Hãy chọn ba tiêu chí dùng để đánh giá khả năng ứng phó với quota outage.
80. Vì sao “DENY mọi thứ” không phải thiết kế hoàn chỉnh cho một dịch vụ?
81. Trong ADR, hard constraints khác tradeoffs về p99 latency hay retries thế nào?
82. Một API `202 Accepted` phải cam kết điều gì và không cam kết điều gì?
83. Nếu một job đã được lưu nhưng API response mất, cách tránh tạo job thứ hai là gì?
84. Làm sao bảo đảm canary/promote không đưa config `ALLOW_ALL` hay public bucket lên production?
85. Vì sao rollback về deployment cũ có thể phá privacy/revocation state dù service “health” xanh?
86. Hãy nêu ít nhất năm fault checkpoints, một số trước và một số sau external effect.
87. Chọn một state `AWAITING_RECONCILIATION`; viết ba điều kiện đủ để vào `PENDING_AUDIT`.
88. Chọn một state `CANCEL_REQUESTED`; viết ba điều kiện đủ để xác nhận `CANCELLED`.
89. Chọn năm negative tests và năm positive tests chứng minh thiết kế an toàn nhưng vẫn sử dụng được.
90. Viết một tuyên bố có thể kiểm: “Khi identity, policy, approval, KMS hoặc audit chưa được xác minh đúng, hệ thống không phát output có thể tải; khi side effect chưa rõ, hệ thống reconcile bằng stable intent trước khi retry/finalize”.

## 35. Bảng quyết định nhanh khi thiết kế fallback

| Câu hỏi | Nếu trả lời “không biết” | Việc cần làm |
| --- | --- | --- |
| Actor có danh tính được xác minh? | Không thể cấp export | Reject/defer, không dùng raw header |
| Resource/tenant owner được xác minh? | Có rủi ro BOLA | Không đọc/chạy job, load authoritative facts |
| Policy đã PERMIT với obligations hợp lệ? | Chưa đủ quyền | Pending/defer/DENY theo loại nguyên nhân |
| Grant hiện hành lúc worker thực thi? | Không thể tin message cũ | Execution-time recheck |
| Quota reservation thành công? | Có thể làm quá tải | Bounded admission/defer |
| DB transaction đã commit? | Không được đoán job tồn tại | Read canonical record theo stable key |
| Storage effect đã xảy ra? | Không retry upload mù | AWAITING_RECONCILIATION |
| Output encryption/scope/checksum đã verify? | Không an toàn để phát link | Quarantine/cleanup |
| Required audit đã durable? | Chưa đủ finalization | PENDING_AUDIT/block |
| Actor còn quyền tải và output chưa hết hạn? | Không phát link | Reauthorize/download deny |
| Cancellation có chặn mọi effect in-flight? | Không được nói “undo” | CANCEL_REQUESTED/reconcile |
| Recovery snapshot có current security/privacy state? | Không promote | Isolated restore + reconciliation |

### 35.1. Tự kiểm trên một kịch bản kết hợp

Một user A yêu cầu export hồ sơ RESTRICTED ở tenant A, nhận `202`. Trước lúc worker chạy, approval bị revoke. Worker vừa nhận queue duplicate; cùng lúc KMS đang lỗi và audit collector mất kết nối.

**Thiết kế an toàn cần kết luận:**

- Duplicate message không tạo hai logical jobs.
- Worker kiểm grant ở execution; approval bị revoke nên **không đọc dữ liệu** và không upload object.
- Không dùng KMS outage làm lý do viết plaintext.
- Không tạo download link.
- Event DENY/DEFERRED được lưu theo audit contract; nếu audit unavailable thì có evidence pending hoặc alert.
- Nếu user muốn export lại sau này, cần **yêu cầu/approval mới**, không reuse một job/approval đã bị thu hồi.

Nếu implementation của bạn trả `COMPLETED` hoặc tạo output, hãy truy ngược từ effect về **điểm thiếu authority/transition guard**.

### 35.2. Tự kiểm kịch bản unknown outcome

Một job hợp lệ đã upload archive encrypted vào private staging; object storage commit nhưng ACK mất; user sau đó yêu cầu cancel.

**Thiết kế an toàn cần kết luận:**

- Chuyển `AWAITING_RECONCILIATION`, giữ stable object key/intent.
- Không giả định “upload thất bại”, không tạo public URL.
- Reconcile object version/checksum/tenant/worker fence.
- Nếu cancel vẫn được phép, không finalize public output; cleanup/quarantine staged object có audit và owner.
- Không tự claim `CANCELLED` cho tới khi confirmed no future write và cleanup status/retention contract rõ.
- Nếu output đã từng được tải, xử lý revoke future access và privacy incident; không hứa thu hồi mọi bản sao bên ngoài.

## 36. Tổng kết

**Thiết kế default và failure state** là một phần cốt lõi của secure architecture: **giá trị không được khai, dependency không phản hồi, quyền thay đổi trong lúc chờ, sự kiện được gửi lặp hoặc outcome chưa rõ** đều phải có hành vi được định nghĩa trước khi triển khai.

Trong bài thực hành Secure Export Service:

1. **Secure defaults** xác định quyền nhỏ nhất: require AuthN, deny unknown action/resource, approved-only scope, private encrypted output, bounded quota/TTL/retry và audit phù hợp.
2. **State machines** phân biệt policy decision với job lifecycle, không đồng nhất `DENY`, `INDETERMINATE`, `RETRY_WAIT`, `AWAITING_RECONCILIATION` và `FAILED_FINAL`.
3. **Least privilege và complete mediation** yêu cầu API admission, worker execution và download đều kiểm actual tenant/resource/grant; DB/KMS/storage IAM giảm nguy cơ bypass.
4. **Atomic DB admission và idempotency** giữ một logical intent; outbox, lease/fencing, stable object key và reconciler xử lý duplicates/partial failures mà không giả có transaction xuyên DB và storage.
5. **Fail securely** không phải luôn trả 403. Sensitive operation có thể PENDING/DEFERRED, trong khi public safe data có degraded mode; nhưng **không tạo quyền mới khi thiếu bằng chứng**.
6. **Defense in depth và vận hành** gồm quota/bulkhead, audit durability, private staging/retention, controlled emergency access, observability/heartbeat, recovery và rollback không nới quyền.
7. **Bằng chứng nghiệm thu** phải có negative/positive/concurrency/fault tests ở đúng ranh giới side effect, không chỉ kiểm middleware có được gọi hay không.

**Ghi nhớ:** Khi dependency hoặc kết quả thực thi **không xác định**, một hệ thống an toàn **không được tự biến UNKNOWN thành ALLOW hoặc COMPLETED**. Hãy giữ trạng thái **có thể giải thích, có thể kiểm chứng, có thời hạn và có đường phục hồi**, để một lỗi thành phần không trở thành truy cập trái phép, mất dữ liệu hoặc phát tán output ngoài phạm vi được cấp quyền.
