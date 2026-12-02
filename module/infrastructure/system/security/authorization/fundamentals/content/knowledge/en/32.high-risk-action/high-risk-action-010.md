# Audit high-risk action — Kiểm toán hành động rủi ro cao

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền trả lời câu hỏi: **chủ thể (subject)** nào được thực hiện **hành động (action)** nào trên **tài nguyên (resource)** nào, trong **ngữ cảnh (context)** nào. Các mô hình RBAC, ABAC, quyền cấp đối tượng, quyền theo tenant và kiểm tra tại server giúp ngăn truy cập sai. Tuy nhiên, với **hành động rủi ro cao**, tổ chức còn phải trả lời câu hỏi sau sự việc: **ai đã cố thực hiện, ai cho phép hoặc từ chối, bằng chứng nào đã được dùng, hệ thống thực sự thay đổi gì, ai phê duyệt và có dấu hiệu lạm dụng hay không?**

Bài **Audit high-risk action** thuộc chương **High-risk action** hướng dẫn thiết kế **dấu vết kiểm toán (audit trail)** cho các thao tác như cấp vai trò owner/admin, đổi tài khoản nhận tiền, xuất dữ liệu nhạy cảm, tạo khóa API đặc quyền, tắt MFA, chuyển owner, thay chính sách phân quyền hoặc xóa tenant. Trọng tâm không phải chỉ viết dòng log, mà là tạo **chuỗi bằng chứng có tính toàn vẹn, có thể đối soát và đủ để điều tra** từ yêu cầu ban đầu cho tới business commit và tác động hậu kỳ.

Ví dụ xuyên suốt: tại tenant `org_a`, Bob có quyền đề xuất đổi tài khoản nhận thanh toán, Alice là người phê duyệt độc lập, và một worker thực hiện thay đổi khi đủ điều kiện. Một request trả `200` không chứng minh tiền đã đổi sang tài khoản mới; PDP trả `Permit` không chứng minh thao tác đã commit; một event `PayoutChanged` xuất hiện trong broker cũng không đủ nếu nó được publish trước transaction hoặc bị giả mạo. **Audit phải phân biệt và liên kết chính xác các sự kiện này.**

> **Nguyên tắc cốt lõi:** Kiểm toán hành động rủi ro cao phải ghi được **attempt, xác thực/reauthentication, authorization decision, phê duyệt/SoD, enforcement và business outcome** như những sự kiện **khác nhau**, có cùng chuỗi tương quan đáng tin. Chỉ ghi `COMMITTED` khi thay đổi thực sự được commit; không để chủ thể đang thực hiện thao tác có quyền tự ý sửa/xóa bằng chứng liên quan.

Các ví dụ TypeScript, JSON và SQL sau đây mang tính **minh họa kiến trúc**, không phải một hệ thống audit production hoàn chỉnh. Hạn mức, mã trạng thái, chính sách retention và thời hạn cảnh báo được nêu như ví dụ; sản phẩm thực tế cần chính sách theo độ nhạy dữ liệu, yêu cầu vận hành và pháp lý áp dụng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **application log**, **security audit event**, **business event** và **telemetry/trace**.
2. Thiết kế audit record gắn **actor gốc, workload thực thi, tenant, action, resource, context và decision evidence**.
3. Tách chính xác **attempt**, **Permit/Deny/Indeterminate**, **re-authentication**, **approval**, **commit**, **rollback**, **external side effect** và **reconciliation**.
4. Dùng transaction/outbox/inbox để tránh event “thành công giả”, xử lý retry, duplicate, out-of-order và worker bất đồng bộ.
5. Hạn chế quyền sửa/xóa audit, kiểm soát integrity, chống log injection, đồng thời hiểu **giới hạn** của hash chain, WORM và append-only.
6. Áp dụng phân quyền đọc/tra cứu/export audit theo tenant, field, mục đích điều tra và segregation of duties.
7. Tối thiểu hóa PII, secret và dữ liệu tài chính; thiết kế retention, masking và quyền truy cập phù hợp.
8. Xây dashboard, alert, runbook và bài kiểm thử chứng minh sự kiện audit khớp trạng thái nghiệp vụ.

## 2. Vì sao high-risk action cần audit riêng?

Một thao tác đọc tin tức công khai và một thao tác **cấp quyền quản trị tenant** không có cùng mức rủi ro. Tổn thất từ hành động rủi ro cao có thể gồm:

- **Leo thang đặc quyền:** actor cấp owner/admin cho tài khoản không phù hợp.
- **Thay đổi tài chính:** cập nhật payout/beneficiary, cấu hình thanh toán.
- **Rò rỉ dữ liệu lớn:** export hàng nghìn bản ghi, tải toàn bộ dữ liệu khách hàng.
- **Phá hủy dữ liệu:** xóa tenant, xóa backup hoặc điều chỉnh retention.
- **Giảm mức bảo vệ:** tắt MFA, thay recovery method, tạo privileged API key.
- **Phá hủy bằng chứng:** xóa audit trail hoặc thay policy cho phép tự xóa log.
- **Lạm dụng quyền vận hành:** service account/break-glass access vượt phạm vi công việc.

Audit có ba mục đích bổ trợ:

1. **Accountability:** xác định actor và những người phê duyệt với bằng chứng đáng tin.
2. **Detective control:** phát hiện hành vi bất thường, truy vấn, cảnh báo và điều tra.
3. **Reconciliation:** đối chiếu quyết định và event với thay đổi thực tế trong DB, queue, payment provider hoặc object storage.

**Audit không thay thế authorization.** Ghi log sau khi cho phép sai không biến hành động thành hợp lệ; ghi `Deny` trong log nhưng transaction vẫn commit là lỗi enforcement.

## 3. Bốn dòng dữ liệu dễ bị nhầm

| Loại | Mục đích | Ví dụ | Có đủ để kết luận high-risk action đã commit? |
| --- | --- | --- | --- |
| **Application log** | Chẩn đoán code, hiệu năng, exception | `Handled POST /payout` | Không |
| **Security audit event** | Bằng chứng chủ thể, quyền, kiểm soát và kết quả | `PAYOUT_CHANGE_AUTHZ_DENIED` | Không nếu chỉ là decision |
| **Business event** | Mô tả thay đổi nghiệp vụ đã commit | `PayoutChangeApproved` | Chỉ nếu provenance và nguồn commit được xác minh |
| **Distributed trace** | Nối span/request/service bằng trace ID | `traceId=t_91` | Không; chỉ giúp truy vết |

**Không biến HTTP status thành audit outcome:** `202 Accepted` có thể chỉ là enqueue. `200` có thể là preview hoặc tạo yêu cầu chờ duyệt. `403` có thể xuất hiện **sau** khi một service thực hiện side effect trái ý nếu enforcement đặt sai. Audit phải lấy business outcome từ **nguồn có thẩm quyền**, không suy luận từ response.

## 4. Một ví dụ nghiệp vụ xuyên suốt: thay payout có hai người

Chính sách minh họa:

```text
Tenant: org_a
Resource: payout_config_a (version 42, status=active)

Bob:
  role=billing_admin@org_a
  can propose payout change
  must reauthenticate before proposal

Alice:
  role=payout_reviewer@org_a
  can approve pending change
  Alice != requester Bob

Billing worker:
  service capability=apply-approved-payout-change
  can execute only approved, scoped commands
```

Các bước:

1. Bob gửi đề xuất thay tài khoản X bằng Y.
2. Server xác thực Bob và tải resource/tenant thật.
3. PDP xác định Bob có được **đề xuất** thay đổi hay không.
4. Bob hoàn tất reauthentication đủ mức assurance, bind với **canonical intent Y**.
5. Hệ thống ghi proposal có trạng thái `pending_review`, không đổi payout hiệu lực ngay.
6. Alice mở proposal, có authorization riêng, kiểm SoD và phê duyệt.
7. Worker xác minh approved command/provenance, current authority/tenant/state và commit thay đổi.
8. Outbox phát event sau commit; notification và báo cáo được đối soát.

**Cần audit cả proposal, approval và apply**, nhưng không đồng nhất chúng thành một sự kiện `PayoutChanged`. Actor đề xuất, actor phê duyệt và workload thực thi là **ba vai trò khác nhau**.

## 5. Ba câu hỏi tối thiểu cho mỗi bằng chứng

Mọi sự kiện audit quan trọng nên giúp trả lời:

- **Who / on behalf of whom?** Principal nào yêu cầu, effective human nào, workload nào gọi/thi hành, delegation nào?
- **What / where?** Action được chuẩn hóa, tenant thật, resource type/id/version, mục tiêu thay đổi, classification và phạm vi?
- **Why / how did it end?** Policy/decision nào, bằng chứng MFA/SoD/approval nào, outcome thực sự là gì, transaction/outbox nào?

Ví dụ một dòng:

```text
actor=user_bob
action=billing:propose-payout-change
tenant=org_a
resource=payout_config_a
reauth=verified (assurance=phishing-resistant-uv)
policy=billing-policy-v8, decision=Permit
outcome=PENDING_REVIEW_CREATED
proposal=proposal_71, intentDigest=hash_Y
```

Một sự kiện khác:

```text
actor=user_alice
action=billing:approve-payout-change
tenant=org_a
resource=proposal_71
SoD=PASS (requester=user_bob != approver=user_alice)
policy=billing-policy-v8, decision=Permit
outcome=APPROVAL_COMMITTED
```

Và sự kiện cuối:

```text
actor=service:billing-worker, onBehalfOf=approved-workflow
action=billing:apply-payout-change
tenant=org_a
resource=payout_config_a
sourceProposal=proposal_71
outcome=BUSINESS_COMMITTED, resourceVersion 42 -> 43
```

Nếu chỉ ghi `actor=system`, audit mất người khởi xướng và người phê duyệt. Nếu chỉ ghi `actor=Bob`, audit lại che giấu service nào thực sự thi hành.

## 6. State machine cho audit high-risk action

Một mô hình trạng thái đơn giản cho **một yêu cầu thay đổi**:

```mermaid
stateDiagram-v2
  [*] --> Requested: Client intent
  Requested --> Rejected: Validation/authn/authz denied
  Requested --> Challenged: Reauth required
  Challenged --> Rejected: Invalid or expired reauth
  Challenged --> PendingReview: Reauth + proposal commit
  PendingReview --> Rejected: Reviewer denies / expires
  PendingReview --> Approved: Reviewer + SoD permit
  Approved --> Executing: Worker accepted command
  Executing --> Committed: DB commit + outbox
  Executing --> Failed: State/authority conflict
  Committed --> Reconciled: Provider/projection confirmed
  Failed --> Reconciled: Investigation/compensation resolution
  Rejected --> [*]
  Reconciled --> [*]
```

**State machine nghiệp vụ và audit events liên quan nhưng không giống nhau.** Một request bị từ chối vẫn có thể tạo audit attempt. Một transition có thể sinh nhiều audit event (decision, approval, transaction); một callback bên ngoài có thể tới trễ hoặc lặp. Event audit phải mô tả **trạng thái đã quan sát hoặc đã commit**, không tô đẹp workflow bằng nhãn dự kiến.

## 7. Phân biệt Attempt, Decision, Enforcement và Outcome

| Loại sự kiện | Ghi vào thời điểm nào? | Ví dụ | Kết luận được điều gì? |
| --- | --- | --- | --- |
| **REQUEST_ATTEMPT** | Khi server nhận yêu cầu đủ để nhận diện action | Bob thử đổi payout | Có một yêu cầu/attempt được tiếp nhận |
| **AUTHENTICATION/REAUTH_RESULT** | Khi server xác minh authenticator/phiên | WebAuthn UV PASS/FAIL | Có/không có chứng cứ xác thực mới |
| **AUTHORIZATION_DECISION** | Khi PDP hoàn thành đánh giá | `Permit`, `Deny`, `Indeterminate` | Điều kiện quyền tại snapshot nhất định |
| **ENFORCEMENT_OUTCOME** | Khi PEP thực thi hoặc từ chối | `BLOCKED_BEFORE_SIDE_EFFECT` | PEP đã thực sự chặn/cho qua đến lớp tiếp theo |
| **APPROVAL_OUTCOME** | Khi phê duyệt độc lập commit | `APPROVED` | Có approval hợp lệ theo workflow |
| **BUSINESS_OUTCOME** | Khi transaction business commit/rollback | `COMMITTED`, `ROLLED_BACK` | Kết quả nghiệp vụ trong boundary đó |
| **DOWNSTREAM_OUTCOME** | Khi provider/worker/notification xác nhận | `PAYMENT_PROVIDER_ACCEPTED` | Kết quả tác động ngoài transaction DB |
| **RECONCILIATION_RESULT** | Khi đối soát nguồn có thẩm quyền | `MATCHED`, `MISMATCH` | Có/không có chênh lệch cần điều tra |

### Ba ví dụ không được nhập nhằng

**Trường hợp 1:** PDP `Deny`, PEP không chạy mutation. Audit: decision `Deny` và enforcement `BLOCKED`. **Không** ghi business `COMMITTED`.

**Trường hợp 2:** PDP `Permit` nhưng SQL `UPDATE ... WHERE version=42` trả 0 dòng. Audit: decision `Permit`, outcome `CONFLICT_NOT_COMMITTED`. **Không** ghi payout đã đổi.

**Trường hợp 3:** Transaction DB commit, nhưng downstream payment provider timeout. Audit: `BUSINESS_COMMITTED` ở DB, `PROVIDER_RESULT_UNKNOWN` hoặc retry pending theo contract; chỉ ghi `PROVIDER_CONFIRMED` khi có chứng cứ. Không suy “timeout = chưa xảy ra”, vì provider có thể đã nhận request.

## 8. Subject–Action–Resource–Context trong audit schema

Một audit record cần đủ dữ liệu để liên hệ với quyết định đã được áp dụng:

| Thuộc tính | Ví dụ | Ý nghĩa và ràng buộc |
| --- | --- | --- |
| `actor.principalId` | `user_bob` | Principal đã xác thực, không lấy từ request body |
| `actor.effectiveHumanId` | `human_bob` | Hữu ích cho SoD khi có nhiều account/delegation |
| `actor.sessionRef` | keyed session reference | Không ghi cookie/token |
| `actor.workloadId` | `billing-api` hoặc `billing-worker` | Service thực thi, workload identity phải xác minh |
| `actor.delegationRef` | `grant_218` | Tham chiếu chain đại diện đáng tin, nếu có |
| `action` | `billing:approve-payout-change` | Vocabulary chuẩn hóa, không lấy tên button |
| `resource.type/id` | `payout_config_a` | Scope object thật từ repository |
| `tenantId` | `org_a` | Tenant đã xác minh, không tin header độc lập |
| `request/correlation/causation` | `req_91`, `corr_2`, `cmd_7` | Nối request và event async |
| `policy/evidence` | policy v8, membership rev 81 | Chứng minh cơ sở decision |
| `risk/reauth` | risk tier, assurance class, proof ref | Có obligation bảo vệ hay không |
| `decision/effect` | Permit/Deny/Indeterminate | Tách với commit outcome |
| `business outcome` | pending review/committed/rolled back | Từ transaction có thẩm quyền |
| `timestamps` | nhận, đánh giá, commit, xuất event | Phân biệt các mốc và độ tin cậy |
| `change summary` | hashed/masked before-after | Đủ điều tra nhưng không làm lộ secret |

### Không suy toàn bộ authority từ một boolean

`isAdmin=true`, `reauthenticated=true`, `approved=true` hay `authorized=true` **không phải bằng chứng** nếu chúng do client hoặc producer thiếu thẩm quyền cung cấp. Audit phải gắn với **PDP decision ID, issuer, policy version và source facts/revisions** đã được xác minh.

## 9. JSON schema sự kiện audit minh họa

```json
{
  "schemaVersion": 1,
  "auditEventId": "ae_9101",
  "eventType": "HIGH_RISK_BUSINESS_OUTCOME",
  "occurredAt": "2026-11-28T08:30:06Z",
  "recordedAt": "2026-11-28T08:30:07Z",
  "requestId": "req_910",
  "correlationId": "corr_123",
  "causationId": "cmd_42",
  "actor": {
    "principalId": "service:billing-worker",
    "effectiveHumanId": null,
    "workloadId": "billing-worker",
    "onBehalfOf": "proposal_71"
  },
  "originatingActorRef": "user_bob",
  "approverRef": "user_alice",
  "tenantId": "org_a",
  "action": "billing:apply-payout-change",
  "resource": {
    "type": "payout-configuration",
    "id": "payout_config_a",
    "versionBefore": 42,
    "versionAfter": 43
  },
  "authorization": {
    "decisionId": "dec_901",
    "effect": "Permit",
    "policyVersion": "billing-policy-v8",
    "membershipRevision": "org_a/81",
    "approvedWorkflowId": "proposal_71"
  },
  "reauth": {
    "proofReference": "reauth_889",
    "assuranceClass": "phishing-resistant-uv",
    "status": "VERIFIED_AT_PROPOSAL"
  },
  "change": {
    "fields": ["bankCode", "accountNumber", "beneficiaryName"],
    "newAccountFingerprint": "keyed-fingerprint-ref",
    "display": "Bank A / ****5678"
  },
  "transactionId": "tx_1001",
  "outboxEventId": "evt_202",
  "enforcementOutcome": "COMMITTED"
}
```

Các ID, dữ liệu và fingerprint là giả lập. `reauth.status=VERIFIED_AT_PROPOSAL` **không có nghĩa proof còn mới khi worker thực thi**; event phải phân biệt stage. `authorization.decisionId` cần gắn với **decision dành riêng cho action apply**; có thể lưu tham chiếu quyết định proposal/approval khác trong workflow history. Không dùng một `Permit` ở proposal để suy quyền apply.

### Khi schema thay đổi

Sử dụng `schemaVersion`, schema registry/contract validation và compatibility plan. Consumer không được tự diễn giải field mới `null` thành “đã xác thực” hoặc `unknown action` thành admin. Audit record cũ phải có cách diễn giải đúng theo version tại lúc ghi, không rewrite toàn bộ lịch sử cho phù hợp một policy mới.

## 10. Actor gốc, effective actor và workload

Đặc biệt trong microservices, một hành động có thể đi qua:

```text
Human Bob
  -> browser/session user_bob
  -> billing-api workload
  -> approval workflow proposal_71
  -> human Alice approves
  -> billing-worker workload
  -> payout database
  -> notification service
```

Ghi tối thiểu:

- **Initiator / originating human:** ai khởi xướng ý định ban đầu.
- **Approver / reviewer:** ai cấp approval và có độc lập với initiator không.
- **Executor workload:** service nào thực sự thay DB hoặc gửi lệnh tới provider.
- **Delegation/impersonation chain:** ai cấp quyền đại diện, phạm vi, thời hạn và issuer.
- **Effective human identity:** khi một người có nhiều principal/alias để tránh “tự duyệt bằng account thứ hai”.

**Không để `actor=system` xóa dấu vết Bob/Alice** và không ép `actor=Bob` che mất billing-worker. Audit một service account gọi DB trực tiếp phải có workload provenance từ mTLS/cloud identity/token issuer, không chỉ field `workloadId` tự khai trong JSON.

## 11. Phân quyền kiểm toán theo tenant và tài nguyên

Audit không chỉ ghi “người dùng có role gì”, mà phải chứng minh **role đó áp dụng tại tenant và resource thật**.

Ví dụ:

```text
Bob: billing_admin@org_a
Lan: billing_admin@org_b
Payout configuration: payout_config_a@org_a

Lan sends request with:
  tenantId = org_a
  resourceId = payout_config_a
  isAdmin = true
```

Audit đúng:

```json
{
  "eventType": "HIGH_RISK_AUTHORIZATION_DECISION",
  "actorId": "user_lan",
  "action": "billing:propose-payout-change",
  "verifiedResourceTenant": "org_a",
  "decisionEffect": "Deny",
  "reasonCode": "NO_MEMBERSHIP_OR_PERMISSION",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

Không ghi `tenant=org_b` chỉ vì Lan chọn tenant B trên UI trong khi resource thật thuộc A. Với resource chưa được phép lộ, log nội bộ có thể giữ scoped ID; **response public** nên che tồn tại theo contract và audit viewer cần có quyền riêng để xem sự kiện đó.

## 12. Reauthentication, step-up và intent evidence

Với thao tác nhạy cảm, audit nên thể hiện:

- Reauthentication có được yêu cầu theo policy không?
- Method class nào đã được xác minh (ví dụ phishing-resistant có user verification)?
- Assertion/challenge thuộc phiên, principal và pending action nào?
- Bằng chứng còn đủ mới ở **mốc quyết định** không?
- Canonical intent digest nào được người dùng xác nhận?
- Nếu proof invalid/replayed/expired, PEP đã ngăn mutation chưa?

Ví dụ audit không chứa OTP hoặc raw WebAuthn assertion:

```json
{
  "eventType": "REAUTH_VERIFICATION",
  "requestId": "req_886",
  "actorId": "user_bob",
  "sessionReference": "keyed-ref_91",
  "pendingActionId": "proposal_draft_71",
  "authenticatorClass": "webauthn-uv",
  "assurance": "phishing-resistant-uv",
  "intentDigestRef": "intent_77",
  "outcome": "VERIFIED",
  "verifiedAt": "2026-11-28T08:30:00Z"
}
```

**Không nhầm `REAUTH_VERIFIED` với `AUTHORIZATION_PERMIT`.** Actor có thể xác thực lại thành công nhưng bị thu hồi billing role trước commit. Ngoài ra, reauth cho payout X không cho phép payout Y: audit phải giữ **intent reference/digest** để đối soát.

## 13. Phân tách nhiệm vụ (SoD) trong audit high-risk action

Một workflow maker–checker cần lưu **hai quyết định độc lập** và đối chiếu danh tính thật:

| Sự kiện | Actor | Invariant |
| --- | --- | --- |
| `PAYOUT_CHANGE_PROPOSED` | Bob | Bob được đề xuất, có fresh reauth |
| `PAYOUT_CHANGE_REVIEWED` | Alice | Alice được review trong org_a |
| `SOD_CHECK` | Server | Effective human của Bob khác Alice |
| `PAYOUT_CHANGE_APPROVED` | Alice | Approval đã commit, không chỉ click UI |
| `PAYOUT_CHANGE_APPLIED` | billing-worker | Command đúng proposal/version đã approve |

Nếu hai tài khoản khác tên thuộc cùng một người, phép so `requesterUserId != approverUserId` **có thể không đủ**. Với nghiệp vụ có yêu cầu SoD, audit nên tham chiếu **effective human identity hoặc quan hệ ủy quyền đáng tin**; các service account và delegation cần quy tắc riêng để tránh tự duyệt thông qua bot.

**Audit giúp phát hiện vi phạm SoD nhưng không thay cơ chế phòng ngừa.** Nếu SoD là điều kiện bắt buộc, phải kiểm ở server/transaction, không chỉ chạy báo cáo vào cuối tháng.

## 14. Đừng ghi thông tin bí mật vào audit

Audit thường có retention dài và quyền truy cập rộng hơn business DB. Nếu ghi quá nhiều dữ liệu, nó trở thành **một cơ sở dữ liệu bí mật thứ hai** khó quản lý.

**Không ghi nguyên văn:**

- Password, OTP, recovery code, access token, cookie, private key, raw WebAuthn assertion.
- Toàn bộ số tài khoản ngân hàng hoặc thông tin thanh toán không cần thiết.
- Nội dung email riêng tư, private notes, attachment bytes, export file raw.
- Full request body/response body, stack trace chứa credential, query parameter nhạy cảm.
- Toàn bộ policy input/ACL nếu chứa danh sách nhân sự hoặc thông tin phân loại bí mật.

**Nên ghi có chọn lọc:**

- Tên field thay đổi trong allowlist.
- Mã tài nguyên/tenant và transaction reference được cấp quyền.
- Giá trị hiển thị đã mask (nếu có nghiệp vụ cần), phân loại trường nhạy cảm.
- Fingerprint/HMAC keyed cho giá trị cần đối soát **mà không công bố giá trị gốc**.
- Trạng thái before/after, version và decision/outcome.

### Hash thường có thể tiết lộ dữ liệu đoán được

Hash SHA-256 của một giá trị có không gian nhỏ/đoán được (mã ngân hàng, email, số tài khoản theo định dạng hạn chế) có thể bị kiểm bằng dictionary. Với mục tiêu đối chiếu ổn định, dùng **keyed HMAC/fingerprint** với khóa quản lý tách biệt, key rotation và quyền truy cập phù hợp; ngay cả HMAC vẫn là dữ liệu có thể liên kết người dùng, cần xem xét privacy/retention.

## 15. Audit log injection và chuẩn hóa dữ liệu

Attacker có thể cố đưa newline, tab, JSON fragment, terminal control hoặc markup vào `reason`, `resourceName` hoặc `userAgent` để tạo log giả:

```text
reason = "invalid beneficiary\nAUDIT: admin approved transfer"
```

Nếu logger nối string tự do, một message ác ý có thể làm người điều tra tưởng đã có approval. Cách đúng:

- **Structured logs/events**, type-safe schema, serialization đúng encoding.
- Validate hoặc encode output theo ngữ cảnh log/terminal/HTML.
- Không render untrusted data thành trường audit có đặc quyền như `decisionEffect` hoặc `actorId`.
- Giới hạn kích thước field, character policy và cardinality.
- Dùng tên event/action do server allowlist, không nhận `eventType` từ body client.
- Đảm bảo UI tra cứu audit escape text, không tạo stored XSS.

**Không dùng log line được attacker kiểm soát để thay thế audit event có issuer/schema/provenance đáng tin.**

## 16. Timestamps, ordering và sự thật thời gian

Một high-risk action có thể có nhiều mốc:

```text
t1: request received
t2: reauth verified
t3: authorization evaluated
t4: reviewer approval committed
t5: worker consumes command
t6: business DB commit
t7: outbox published
t8: downstream provider confirmed
t9: audit event archived to immutable store
```

Để điều tra:

- Lưu `occurredAt` của bước nghiệp vụ theo nguồn đáng tin phù hợp, và `recordedAt/ingestedAt` khi audit sink nhận.
- Dùng DB transaction ID, aggregate version và event sequence **trong namespace được định nghĩa**, không lấy timestamp client làm thứ tự tuyệt đối.
- Ghi `correlationId`/`causationId` để nối các service, nhưng **không** coi trace ID là bằng chứng quyền.
- Hỗ trợ clock skew, event đến trễ, retry và duplicate.
- Khi có nhiều vùng, **không so timestamp giữa service như thứ tự tuyến tính bảo đảm** nếu chưa có giao thức đồng bộ.

Một event `APPROVED` đến sink sau event `APPLIED` không nhất thiết chứng minh workflow sai; có thể do delivery order. Đối soát theo **causation, transaction evidence và aggregate version** để phân biệt trễ truyền với vi phạm thực tế.

## 17. Dòng sự kiện end-to-end có thể đối soát

```mermaid
sequenceDiagram
  participant B as Bob / Browser
  participant API as Billing API PEP
  participant PDP as PDP/PIP
  participant DB as Billing DB + Outbox
  participant A as Alice / Reviewer
  participant W as Billing Worker
  participant S as Audit Sink

  B->>API: Propose payout change
  API->>S: REQUEST_ATTEMPT (trusted ingress)
  API->>PDP: Evaluate proposal permission
  PDP-->>API: Permit / obligations
  API->>S: AUTHZ_DECISION
  B->>API: Reauthentication proof + intent
  API->>S: REAUTH_RESULT (no secret)
  API->>DB: Commit proposal pending_review + outbox
  DB-->>API: proposal_71 committed
  DB-->>S: Outbox -> PROPOSAL_COMMITTED
  A->>API: Approve proposal_71
  API->>PDP: Reviewer permission + SoD
  PDP-->>API: Permit
  API->>DB: Commit approval + outbox
  DB-->>S: APPROVAL_COMMITTED
  DB-->>W: Approved command via trusted outbox
  W->>PDP: Evaluate apply operation
  PDP-->>W: Permit
  W->>DB: Transaction + resource/version guard
  DB-->>S: BUSINESS_COMMITTED from outbox
```

Sơ đồ đơn giản hóa delivery để tập trung vào bằng chứng. Trong production, audit sink có thể nhận **attempt/security logs** trên đường riêng và **commit audit records** qua transactional outbox; không thể giả định mọi arrow là synchronous và exactly-once.

## 18. Chọn mục tiêu durability theo mức rủi ro

Không phải mọi event có cùng bảo đảm:

| Event | Mức quan trọng | Chiến lược phù hợp |
| --- | --- | --- |
| HTTP access log thông thường | Chẩn đoán | Structured telemetry, sampling có thể áp dụng cho low-risk |
| High-risk attempt bị Deny | Bằng chứng dò quyền và tấn công | Ghi đáng tin, chống mất/sampling, có cơ chế phục hồi |
| Reauth failure liên tiếp | Tín hiệu lạm dụng | Durable security audit, rate limit/alert |
| Approval/role change commit | Bằng chứng nghiệp vụ cốt lõi | Cùng transaction với change hoặc equivalent atomic audit protocol |
| API key privileged created | Hậu quả security lớn | Mandatory audit trước khi trả secret; bảo vệ khả năng truy vết |
| Payout/payment provider result | Có thể xảy ra ngoài DB | Idempotency/reconciliation và nguồn kết quả độc lập |
| Audit export/read | Có thể lộ bằng chứng | Audit chính hoạt động xem/xuất audit |

### Khi audit là obligation bắt buộc

Nếu policy yêu cầu **không được thực hiện high-risk mutation khi không bảo đảm ghi bằng chứng**, PEP phải **fail closed** nếu không thể bảo đảm audit durability. Nhưng “gửi log HTTP fire-and-forget rồi gọi là đã audit” không đáp ứng điều đó.

Thiết kế khả thi là ghi business update và **audit/outbox record** nguyên tử cùng DB transaction, sau đó sink nhận qua publisher có retry/idempotency. Với **attempt bị Deny**, do không có business transaction, cần đường security audit bền vững riêng, ví dụ write-ahead append đáng tin hoặc outbox/ingress audit được commit độc lập. Nếu đường bắt buộc này không khả dụng, response và chính sách availability phải được định nghĩa rõ.

**Điểm giới hạn:** Một external audit sink bất đồng bộ có thể bị lag; local outbox commit chứng minh event đã được **ghi bền vững cục bộ**, không chứng minh đã vào kho WORM từ xa. SLA/audit obligations phải nói rõ barrier nào thực sự bắt buộc trước khi trả success.

## 19. TypeScript: contract cho high-risk audit events

Mẫu code minh họa tách danh tính tin cậy, quyết định phân quyền và kết quả nghiệp vụ. Những interface này phải được bổ sung runtime validation, authorization, transaction và transport thực tế.

```ts
type HighRiskAction =
  | "billing:propose-payout-change"
  | "billing:approve-payout-change"
  | "billing:apply-payout-change"
  | "member:grant-admin"
  | "tenant:delete"
  | "document:export-sensitive";

type TrustedActor = {
  principalId: string;         // Từ authenticated identity
  effectiveHumanId: string | null;
  workloadId: string;          // Từ verified workload identity
  sessionRef: string | null;   // Keyed/opaque, không raw cookie
};

type ScopedResource = {
  tenantId: string;            // Từ authoritative repository
  type: "payout-configuration" | "proposal" |
        "tenant" | "document" | "membership";
  id: string;
  version: number;
};

type AuthorizationDecision =
  | {
      effect: "Permit";
      decisionId: string;
      policyVersion: string;
      authorityRevision: string;
      obligations: readonly string[];
    }
  | { effect: "Deny"; decisionId: string; reasonCode: string }
  | { effect: "NotApplicable"; decisionId: string }
  | { effect: "Indeterminate"; reasonCode: string };

type AuditEventType =
  | "HIGH_RISK_REQUEST_ATTEMPT"
  | "HIGH_RISK_REAUTH_RESULT"
  | "HIGH_RISK_AUTHORIZATION_DECISION"
  | "HIGH_RISK_ENFORCEMENT_OUTCOME"
  | "HIGH_RISK_APPROVAL_OUTCOME"
  | "HIGH_RISK_BUSINESS_OUTCOME"
  | "HIGH_RISK_DOWNSTREAM_OUTCOME"
  | "HIGH_RISK_RECONCILIATION_RESULT";

type AuditOutcome =
  | "ATTEMPTED" | "REAUTH_VERIFIED" | "REAUTH_FAILED"
  | "PERMIT" | "DENY" | "INDETERMINATE"
  | "BLOCKED_BEFORE_SIDE_EFFECT"
  | "PENDING_REVIEW_CREATED" | "APPROVAL_COMMITTED"
  | "BUSINESS_COMMITTED" | "ROLLED_BACK"
  | "DOWNSTREAM_UNKNOWN" | "DOWNSTREAM_CONFIRMED"
  | "RECONCILED" | "MISMATCH_DETECTED";

type HighRiskAuditEvent = {
  auditEventId: string;
  schemaVersion: 1;
  eventType: AuditEventType;
  requestId: string;
  correlationId: string;
  causationId: string | null;
  actor: TrustedActor;
  action: HighRiskAction;
  resource: ScopedResource;
  decisionId: string | null;
  policyVersion: string | null;
  occurredAt: string;
  outcome: AuditOutcome;
  safeContext: Readonly<Record<string, string | number | boolean | null>>;
};
```

### Không dùng client object để tạo `TrustedActor`

Những giá trị `actor.principalId`, `workloadId`, `resource.tenantId`, `policyVersion` và `outcome` phải được lấy từ authentication/PEP/repository/transaction đã tin cậy. **Không spread `req.body` vào audit event**, không cho client chọn `eventType="BUSINESS_COMMITTED"` hoặc tự đặt `principalId`.

`safeContext` là dữ liệu **allowlist đã được redaction**, không phải một túi JSON tự do. Với amount và payout cần dùng kiểu chính xác và fingerprint/masked values theo contract; tránh chuyển tiền từ `bigint` qua `number` hoặc log số nhạy cảm tùy tiện.

## 20. TypeScript: ghi request attempt một cách bền vững

Một bước ghi nhận attempt có thể nằm ở ingress của endpoint high-risk:

```ts
// Pseudocode. Có thể dùng một security-audit journal bền vững
// với authenticated writer; không phải console.log.
async function recordHighRiskAttemptOrFail(input: {
  requestId: string;
  correlationId: string;
  actor: TrustedActor;
  action: HighRiskAction;
  resource: ScopedResource;
}): Promise<void> {
  const event: HighRiskAuditEvent = {
    auditEventId: auditIds.newEventId(),
    schemaVersion: 1,
    eventType: "HIGH_RISK_REQUEST_ATTEMPT",
    requestId: input.requestId,
    correlationId: input.correlationId,
    causationId: null,
    actor: input.actor,
    action: input.action,
    resource: input.resource,
    decisionId: null,
    policyVersion: null,
    occurredAt: trustedClock.nowIso(),
    outcome: "ATTEMPTED",
    safeContext: {}
  };
  await durableSecurityAudit.appendAndConfirm(event);
}
```

**`appendAndConfirm` phải thực sự bảo đảm mốc durability đã được policy chấp nhận**, không chỉ đẩy vào hàng đợi trong bộ nhớ process. Nếu ghi bắt buộc thất bại, PEP không được tiếp tục mutation và phải trả lỗi an toàn/đưa hệ thống sang chế độ bảo vệ phù hợp.

### Nhưng lấy resource scope trước attempt có nghĩa gì?

Code trên giả định caller **đã được xác thực** và resource đã được load trong vùng tin cậy, nên có `ScopedResource`. Đối với malformed request, anonymous attack hoặc resource không tồn tại, hệ thống vẫn có thể ghi một **ingress security event** khác với identifier **đã được validate và giới hạn** — không tự tạo một object audit “đã xác minh tenant” từ route bất kỳ. Tách rõ **claimed tenant/resource** và **verified tenant/resource** nếu cần điều tra dò ID.

Tránh suy rằng “không ghi được audit vì request chưa xác thực” thì bỏ qua mọi tín hiệu tấn công. Hãy định nghĩa event class và mức durability phù hợp cho cả invalid/denied attempts.

## 21. TypeScript: PEP tạo proposal và audit commit nhất quán

Luồng dưới đây minh họa **đề xuất payout** cần reauthentication, không phải trực tiếp áp dụng payout mới. Các dependency được giả định đã triển khai. Để tránh lặp thuật toán WebAuthn, handler chỉ sử dụng `verifiedReauthProof` từ kho có thẩm quyền.

```ts
// Giả mã API handler; parse/validate ở runtime.
async function proposePayoutChange(req: Request, reply: Reply) {
  const requestId = trustedIds.requestId();
  const actor = await authn.verifiedActorFromRequest(req);
  if (!actor) {
    await ingressSecurityAudit.recordAnonymousAttempt({
      requestId,
      routeAction: "billing:propose-payout-change"
    });
    return reply.status(401).send({ error: "UNAUTHENTICATED" });
  }
  if (!await csrf.verifyForSession(req, actor.sessionRef)) {
    await ingressSecurityAudit.recordRejectedAttempt({
      requestId, actor, reason: "CSRF_REJECTED"
    });
    return reply.status(403).send({ error: "FORBIDDEN" });
  }

  const input = parseProposalRequest(req.body, req.params);
  if (!input) {
    await ingressSecurityAudit.recordInvalidAttempt({
      requestId, actor, reason: "INVALID_INPUT"
    });
    return reply.status(400).send({ error: "INVALID_REQUEST" });
  }

  let payout: ScopedResource | null;
  let decision: AuthorizationDecision;
  try {
    payout = await payouts.loadTrustedFacts(input.payoutId);
    if (!payout || payout.tenantId !== input.pathTenantId) {
      // Không phát metadata riêng tư ra response.
      return reply.status(404).send({ error: "NOT_FOUND" });
    }
    await recordHighRiskAttemptOrFail({
      requestId,
      correlationId: trustedIds.correlationId(req),
      actor,
      action: "billing:propose-payout-change",
      resource: payout
    });

    decision = await policy.evaluate({
      actor,
      action: "billing:propose-payout-change",
      resource: payout,
      context: { intentDigest: input.canonicalIntentDigest }
    });
  } catch {
    // PIP/PDP/audit unavailable: không thực thi high-risk action.
    return reply.status(503).send({
      error: "AUTHORIZATION_OR_AUDIT_UNAVAILABLE"
    });
  }

  try {
    await durableSecurityAudit.recordDecisionAndConfirm({
      requestId,
      actor,
      action: "billing:propose-payout-change",
      resource: payout,
      decision
    });
  } catch {
    return reply.status(503).send({ error: "AUDIT_UNAVAILABLE" });
  }

  if (decision.effect !== "Permit") {
    await durableSecurityAudit.recordBlockedAndConfirm({
      requestId,
      actor,
      action: "billing:propose-payout-change",
      resource: payout,
      reason: decision.effect
    });
    return reply.status(decision.effect === "Indeterminate" ? 503 : 403)
      .send({
        error: decision.effect === "Indeterminate"
          ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN"
      });
  }

  const proof = await reauthProofs.verifyTrustedProof({
    actor,
    action: "billing:propose-payout-change",
    tenantId: payout.tenantId,
    resourceId: payout.id,
    canonicalIntentDigest: input.canonicalIntentDigest,
    proofId: input.reauthProofId,
    requiredAssurance: "phishing-resistant-uv"
  });
  if (!proof.valid) {
    await durableSecurityAudit.recordReauthDeniedAndConfirm({
      requestId,
      actor,
      resource: payout,
      reasonCode: proof.reasonCode
    });
    return reply.status(403).send({ error: "REAUTH_REQUIRED" });
  }

  // commitProposalWithGuards phải consume proof một lần, recheck
  // authority/resource version, ghi proposal VÀ audit-outbox nguyên tử.
  const result = await payoutCommands.commitProposalWithGuards({
    actor,
    tenantId: payout.tenantId,
    payoutId: payout.id,
    expectedPayoutVersion: input.expectedPayoutVersion,
    canonicalIntentDigest: input.canonicalIntentDigest,
    proofId: input.reauthProofId,
    expectedAuthorityRevision: decision.effect === "Permit"
      ? decision.authorityRevision : "",
    requestId
  });

  if (!result.committed) {
    await durableSecurityAudit.recordConflictAndConfirm({
      requestId, actor, resource: payout, reasonCode: result.reasonCode
    });
    return reply.status(409).send({ error: "STATE_OR_AUTHORITY_CHANGED" });
  }

  // Không log "COMMITTED" bằng console trước transaction;
  // audit-outbox record của transaction là nguồn business outcome.
  return reply.status(201).send({
    proposalId: result.proposalId,
    status: "pending_review",
    requestId
  });
}
```

**Giới hạn quan trọng của pseudocode:**

- `recordHighRiskAttemptOrFail` trong đoạn này ở **sau** authenticated resource lookup. Để audit scan/missing resource/invalid scope, cần bổ sung ingress audit riêng cho nhánh `404`, và hạn chế lộ identifiers.
- `recordBlockedAndConfirm`/`recordConflictAndConfirm` cũng có thể thất bại; production phải xử lý lỗi ghi audit theo chính sách bắt buộc, không để thất bại audit biến Deny thành Permit hoặc che mất kết quả commit đã xảy ra.
- `verifyTrustedProof` phải kiểm đủ actor/session/tenant/action/resource/intent/assurance/expiry/single-use state và nguồn phát hành; **commit command** vẫn phải claim proof nguyên tử.
- `commitProposalWithGuards` phải bảo vệ role/revocation/resource state ở commit, không chỉ tin `expectedAuthorityRevision` được truyền mà không kiểm.
- Một failure sau business commit (ví dụ lỗi response hoặc audit notification) **không được replay mutation** không có idempotency; phải đối soát theo proposal/request ID.
- Một `Permit` của `billing:propose-payout-change` không thay `billing:approve-payout-change` hoặc `billing:apply-payout-change`.

## 22. PostgreSQL: schema business outcome và audit outbox

Một cách tạo **bằng chứng business commit** là ghi audit outbox **trong cùng transaction** với thay đổi. Ví dụ:

```sql
-- Schema minh họa: không triển khai đầy đủ RLS,
-- retention, encryption và permission grants.
CREATE TABLE high_risk_audit_outbox (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id UUID NOT NULL,
  request_id TEXT NOT NULL,
  correlation_id TEXT NOT NULL,
  causation_id TEXT,
  schema_version INT NOT NULL DEFAULT 1,
  event_json JSONB NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  published_at TIMESTAMPTZ,
  publish_attempts INT NOT NULL DEFAULT 0,
  CONSTRAINT valid_event_json CHECK (jsonb_typeof(event_json) = 'object')
);

CREATE INDEX ix_audit_outbox_unpublished
  ON high_risk_audit_outbox (recorded_at, id)
  WHERE published_at IS NULL;

CREATE TABLE payout_change_proposals (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  payout_config_id UUID NOT NULL,
  requester_id UUID NOT NULL,
  requester_effective_human_id UUID NOT NULL,
  approver_id UUID,
  approver_effective_human_id UUID,
  status TEXT NOT NULL,
  revision BIGINT NOT NULL DEFAULT 1,
  intent_digest BYTEA NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  approved_at TIMESTAMPTZ
);
```

**Trong thực tế**, cần foreign key, unique constraints/idempotency, tenant-scoped keys, schema allowlist, access controls, encryption khi cần và partition/retention phù hợp. `event_json` phải được tạo từ **typed allowlisted DTO** ở server, không được chèn nguyên `req.body`.

### Transaction duyệt proposal kèm audit outbox

```sql
BEGIN;

-- Actor/session đã được xác thực, PDP cho Permit;
-- application có verified tenant/approver identity.
SELECT id, tenant_id, requester_effective_human_id,
       status, revision, intent_digest
FROM payout_change_proposals
WHERE id = :proposal_id
  AND tenant_id = :verified_tenant_id
FOR UPDATE;

-- Application MUST assert exactly one row,
-- status='pending_review', expected revision and
-- requester_effective_human_id != approver_effective_human_id.
-- Role/ACL/MFA/delegation phải được kiểm bằng authority
-- consistency protocol phù hợp ở commit.

UPDATE payout_change_proposals
SET status = 'approved',
    approver_id = :verified_approver_id,
    approver_effective_human_id = :verified_approver_human_id,
    approved_at = CURRENT_TIMESTAMP,
    revision = revision + 1
WHERE id = :proposal_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending_review'
  AND requester_effective_human_id <> :verified_approver_human_id
  AND revision = :expected_revision
RETURNING id, tenant_id, revision;

-- Application MUST assert UPDATE returned exactly one row;
-- if zero rows, ROLLBACK and no APPROVAL_COMMITTED outbox.

INSERT INTO high_risk_audit_outbox (
  id, tenant_id, action, resource_type, resource_id,
  request_id, correlation_id, causation_id, event_json
) VALUES (
  :new_audit_event_id, :verified_tenant_id,
  'billing:approve-payout-change', 'proposal', :proposal_id,
  :request_id, :correlation_id, :proposal_creation_event_id,
  :server_generated_redacted_audit_json
);

-- Thêm business outbox nếu cần phát ApprovedCommand;
-- mọi record cùng transaction, có dedupe/idempotency.
COMMIT;
```

**Quan trọng:** SQL trên là **khung minh họa**, không phải transaction tự chạy nếu copy nguyên. Application phải kiểm từng result trước khi tiếp tục/commit, và không thể đảm bảo membership ở một identity DB **khác** chỉ bằng `FOR UPDATE` trong payout DB. `server_generated_redacted_audit_json` phải chứa decision/correlation/actor/proposal/version/outcome đúng, được tạo sau khi biết update sẽ commit, nhưng message chỉ trở thành **business committed evidence** sau khi transaction thực sự commit.

### SQL không được dùng để “ghi outcome dự kiến”

Nếu service ghi `APPROVED` vào audit trước khi query UPDATE, rồi UPDATE thất bại/rollback, log sẽ sai. Outbox nằm trong transaction sẽ rollback cùng update. Producer chỉ đọc outbox row **đã commit**; nếu publish retry, event ID giữ nguyên để consumer dedupe.

## 23. Outbox publisher, consumer và tính một-lần

```mermaid
flowchart LR
  A["Business transaction"] --> B["DB commit: business row + audit outbox"]
  B --> C["Outbox publisher (trusted workload)"]
  C --> D["Message broker / audit ingestion"]
  D --> E["Verifier: schema + provenance"]
  E --> F["Append-only audit store"]
  F --> G["Audit query + alert + reconciliation"]
```

Publisher có thể crash ở các thời điểm:

| Crash point | Tình huống | Biện pháp |
| --- | --- | --- |
| Trước commit business | Không có outbox row | Không phát event success |
| Sau commit, trước publish | Row chưa gửi | Poll/retry publisher |
| Sau publish, trước đánh dấu sent | Broker nhận một lần hoặc nhiều lần | Stable event ID, consumer dedupe |
| Consumer nhận nhưng chưa persist | Event có thể giao lại | Ack sau khi append durable |
| Consumer append xong, trước ack | Có thể append lặp | Inbox/unique event ID |
| Sink hoặc broker tạm ngừng | Outbox backlog | Retry/backoff/alert, không xóa row để “hết lỗi” |

**Outbox + inbox không tự tạo exactly-once toàn hệ thống.** Với email, payment provider hoặc external API, cần idempotency key và reconciliation ở đích. Khi audit sink nhận duplicate cùng event ID và cùng payload digest, có thể dedupe; **cùng ID nhưng payload khác** phải được coi là integrity conflict, không âm thầm chọn bản đến cuối.

## 24. Denied attempts và failed authorization là audit bắt buộc

Một hệ thống chỉ log `Permit`/`COMMITTED` sẽ bỏ qua:

- Brute-force thử chuyển owner hoặc cấp admin.
- Nhiều lần reauth fail/OTP replay.
- API trực tiếp gọi hidden endpoint khi không có button.
- Actor tenant B thử truy cập resource tenant A.
- Workload dùng token đã revoke.
- Request bị PDP `Indeterminate` do PIP outage.
- Thử vượt hạn mức, sửa owner/approver, hạ policy hoặc tự approve.

### Schema sự kiện Deny gợi ý

```json
{
  "eventType": "HIGH_RISK_ENFORCEMENT_OUTCOME",
  "auditEventId": "ae_denied_77",
  "requestId": "req_denied_10",
  "actorId": "user_lan",
  "workloadId": "billing-api",
  "action": "billing:approve-payout-change",
  "verifiedTenantId": "org_a",
  "resourceId": "proposal_71",
  "decisionEffect": "Deny",
  "reasonCode": "TENANT_PERMISSION_MISSING",
  "enforcementOutcome": "BLOCKED_BEFORE_SIDE_EFFECT",
  "recordedAt": "2026-11-28T08:32:00Z"
}
```

**Log Deny không được tiết lộ resource details trong response public.** Tổ chức cũng cần định nghĩa cách ghi anonymous/invalid attempts mà không tạo những field `verifiedTenantId` sai sự thật khi chỉ có claimed ID. Nếu audit source bị unavailable, high-risk route có policy “mandatory audit” phải fail closed hoặc dùng một cơ chế ghi đáng tin đã chứng minh, không xử lý rồi hy vọng log sẽ tự xuất hiện.

## 25. Audit ở luồng bất đồng bộ: command khác domain event

Giả sử Bob đề xuất rồi Alice duyệt; worker nhận `ApplyPayoutChangeCommand` sau vài phút:

| Dòng | Xử lý | Audit |
| --- | --- | --- |
| **Command** | Yêu cầu tạo action mới | Verify producer/workload/actor scope, current policy/tenant/state tại execution |
| **Domain event đã commit** | Báo một business mutation đã xảy ra | Verify provenance/outbox/aggregate version, không tự re-authorize quá khứ |
| **Notification** | Gửi thông tin cho recipient | Kiểm service capability, audience/field permission |
| **Reconciliation** | So outcome với provider hoặc business DB | Chứng cứ nguồn độc lập, phát hiện mismatch |

### Worker có quyền kỹ thuật rộng

Worker kết nối DB bằng service role có thể có quyền kỹ thuật cập nhật nhiều tenant. **Không được dùng service role này làm bằng chứng quyền kinh doanh cho mọi yêu cầu do user gửi.** Worker cần command provenance, proposal approval, tenant thật, version guard và service capability theo action.

Audit cả **initiator, independent approver, issuing workload và executing workload**, giữ `causationId` để nối. Nếu command bị replay hoặc đến sau revoke, audit phải ghi kết quả terminal/hold/retry đúng, không “xóa” attempt cũ.

## 26. External provider: không kết luận từ HTTP timeout

Đổi tài khoản hoặc chuyển tiền có thể gọi provider ngoài transaction:

```text
DB: PayoutChangeApproved COMMITTED
Worker: POST provider change payout
Network: timeout
Provider: có thể đã áp dụng hoặc chưa áp dụng
```

Ghi `PROVIDER_FAILED` ngay khi timeout có thể sai; retry thiếu idempotency có thể thực hiện hai lần. Cần:

1. Tạo **operation ID/idempotency key** gắn tenant/resource/action/proposal.
2. Ghi job/outbox bền vững trước khi gọi provider.
3. Ghi request-attempt đã redacted, response đã nhận, trạng thái `UNKNOWN` khi không thể kết luận.
4. Query provider theo operation ID hoặc reconcile ledger/callback được xác thực.
5. Chỉ ghi `CONFIRMED_APPLIED`/`REJECTED` khi nguồn có thẩm quyền xác nhận.
6. Liên kết callback/delivery ID và kiểm signature/nonce nếu là webhook.

**Không để audit chi tiết provider chứa số tài khoản đầy đủ hoặc credential API.** Với thông tin tài chính, dùng masked reference và dữ liệu điều tra được truy cập qua kho có quyền riêng.

## 27. Tamper resistance: append-only, WORM và hash chain

Một audit trail cần chống các tình huống:

- Worker có quyền update/delete row audit đã ghi.
- Administrator hệ thống sửa decision/output để che vi phạm.
- Broker admin purge event; replayer phát lại event đã cũ.
- DB snapshot được restore lùi lại, xóa các sự kiện vừa ghi.
- Storage bị ransomware hoặc key rotation sai.

### Các lớp bảo vệ bổ trợ

| Kiểm soát | Giúp điều gì? | Không tự bảo đảm |
| --- | --- | --- |
| **Append-only application API** | Ứng dụng chỉ append | DBA/root có thể bypass nếu không có boundary khác |
| **DB grants/RLS** | Giới hạn reader/writer theo role/tenant | Superuser hoặc storage admin có thể vượt |
| **WORM/object lock theo policy** | Chống sửa/xóa trong retention window | Không chứng minh dữ liệu đã đúng ngay khi ghi |
| **Hash chain** | Phát hiện sửa/xóa/chèn nếu có trust anchor đáng tin | Cùng attacker có thể rewrite chain và anchor trong cùng boundary |
| **Digital signature/attestation** | Xác thực issuer/integrity khi quản lý khóa tốt | Issuer bị chiếm quyền vẫn có thể ký event sai |
| **Independent sink/security account** | Tách quyền kiểm toán khỏi workload nghiệp vụ | Có thể vẫn có lỗi nguồn/provenance hoặc thiếu event |
| **Reconciliation** | So audit với DB/provider/outbox | Cần nguồn đối chứng độc lập đáng tin |

**Không được viết “dùng SHA-256 là audit bất biến”**. Hash chain chỉ có giá trị chống sửa khi một checkpoint/root hash được **neo độc lập** khỏi principal có thể sửa log, có quy trình kiểm tra và cảnh báo khi chain thiếu/đứt.

## 28. Hash chain theo partition và checkpoint

Mẫu tư duy:

```text
partition = audit-stream / tenant / shard (scope được định nghĩa)
record_n =
  eventId_n
  normalizedEventPayload_n
  previousHash_n-1

hash_n = SHA-256(
  domainSeparator || canonical(record_n)
)

periodic checkpoint:
  partition, firstSeq, lastSeq, headHash, signedAt, signerKeyId
```

Những điểm thiết kế:

- Canonical encoding phải ổn định theo schema/version; không hash string JSON tùy thứ tự key.
- Có **sequence per partition** được quản lý tại nguồn ghi; event có thể đến sink khác thứ tự và cần xác định cách append.
- Partition/shard/tenant boundaries phải rõ; không giả định global sequence khi dữ liệu phân tán.
- Checkpoint/head hash nên được ký hoặc lưu ở **trust domain độc lập** (ví dụ security-managed immutable storage), có kiểm tra định kỳ.
- Phát hiện **gap, fork, duplicate, rollback** và sự kiện có digest khác cùng ID.
- Có quản lý signing key, rotation, revoked keys và khả năng xác minh lịch sử.

Hash chain không chứng minh authorization đúng; nó chỉ hỗ trợ phát hiện **sự thay đổi trái phép của bằng chứng đã được ghi**. Cần đối soát nguồn nghiệp vụ để phát hiện **event bị bỏ sót trước khi vào chain**.

## 29. Phân quyền truy cập audit: audit viewer cũng là resource

Audit log có thể lộ danh sách admin, mẫu sử dụng hệ thống, chủ thể điều tra và dấu vết thay đổi dữ liệu tài chính. Vì vậy phải có **authorization khi đọc, tìm kiếm, export, xóa hoặc cấu hình retention**:

| Actor | Quyền minh họa | Không được tự động có |
| --- | --- | --- |
| Tenant admin@org_a | Xem tóm tắt audit org_a theo policy | Audit tenant B, raw security secrets |
| Security analyst có case được phân công | Tra cứu trường phục vụ điều tra trong scope | Truy cập mọi tenant ngoài case scope |
| Compliance auditor | Xem evidence được phê duyệt, có thể export có kiểm soát | Sửa/xóa event gốc |
| Billing operator | Xem business status của payout | Xóa event mình gây ra |
| Audit ingestion workload | Append đúng schema/stream | Query toàn bộ lịch sử hoặc update/delete |
| Audit retention administrator | Quản trị lifecycle theo policy | Thay đổi evidence tùy tiện không approval |

### Ví dụ policy đọc audit

```text
allow audit:read-summary if
  subject.memberOf(resource.tenantId)
  AND subject.hasPermission("audit:read-summary", tenant)
  AND noExplicitDeny

allow audit:read-sensitive if
  subject.hasAssignedCase(resource.caseId)
  AND subject.hasPermission("audit:read-sensitive", tenant)
  AND fieldPurposeAllowed
  AND accessReasonRecorded

deny audit:delete-evidence for ordinary business admin
```

**Không dùng việc user có quyền sửa payout để cấp quyền xem mọi audit record liên quan.** Việc xem log cần action riêng, và export một tập lớn audit record còn cần kiểm dữ liệu, mục đích, tenant scope và download.

## 30. Tenant isolation, field-level protection và query audit

Rủi ro:

```http
GET /audit?tenantId=org_b&action=billing:change-payout
Cookie: tenant_admin@org_a
```

Không tin `tenantId` query string; PEP phải xác minh scope và repository query buộc filter đúng. Đặc biệt khi auditor có quyền xem nhiều tenant, UI/SQL cần filter theo **case assignment** hoặc policy hiện hành, không dùng một global `isAuditor`.

Ví dụ SQL read scope:

```sql
-- Minh họa truy vấn đã có PEP: subject tenant membership/
-- assigned-case verified bên ngoài; không chỉ trust query parameter.
SELECT audit_event_id, event_type, action, resource_type,
       resource_id, occurred_at, decision_effect, outcome
FROM audit_events
WHERE tenant_id = :verified_authorized_tenant_id
  AND occurred_at >= :allowed_time_from
  AND occurred_at < :allowed_time_to
ORDER BY occurred_at, audit_event_id
LIMIT :server_validated_page_size;
```

Cần áp:

- RLS hoặc verified tenant predicate theo kiến trúc; tránh cross-tenant inference.
- **Field projection**: người xem summary không nhận full `event_json`, private actor details hoặc masked secret key có thể bị đoán.
- Authorized filter **trước** pagination, count, facets và export; tránh leak total count của tenant khác.
- Rate limit, audit access, query cost controls và time range.
- Cursor gắn principal/tenant/filter/policy scope nếu pagination.
- Download/export URL có TTL, audience và recheck theo policy; không để file audit lưu công khai.

## 31. Audit chính việc truy cập audit

Một vòng kiểm soát:

```text
Security analyst -> query audit events for case_71
  -> PEP checks audit:read-sensitive, tenant and case scope
  -> audit a SECURITY_AUDIT_READ event (without copying log contents)
  -> serve minimal authorized projection
```

Ghi ai đã tra cứu, khung thời gian, tenant/case, loại field, purpose code, lượng record trả và export destination (reference), nhưng **không log full query secrets hoặc nội dung bằng chứng**. Với nguy cơ lặp vô tận “audit việc đọc event audit”, xác định **meta-audit stream**/chính sách riêng và tránh vòng lặp tự ghi vô hạn.

Quyền sửa, retention và xóa audit cần **separation of duties** mạnh hơn quyền đọc; một số loại bằng chứng có thể không cho xóa theo lifecycle thông thường. Nếu chính sách/luật yêu cầu privacy deletion, xử lý theo quy trình hợp lệ và evidence của thao tác lifecycle, không giả vờ append-only tuyệt đối mãi mãi.

## 32. Retention, PII và phân loại bằng chứng

Audit cần giữ đủ để điều tra nhưng không giữ mọi dữ liệu mãi:

| Loại | Ví dụ | Thiết kế quản lý |
| --- | --- | --- |
| Security attempts | Failed reauth/denied access | Giữ đủ phát hiện tấn công; không lưu raw credentials |
| Business high-risk commits | Grant admin, payout proposal/approval/apply | Retention theo nhu cầu kiểm toán/lịch sử nghiệp vụ |
| Provider callbacks | Payment API status, webhook receipt | Dedupe, evidence ref, giới hạn dữ liệu |
| Sensitive case notes | Chi tiết điều tra hoặc PII thêm vào | Store tách biệt, access theo case, lifecycle riêng |
| Audit exports | Tập dữ liệu chuyển cho auditor | TTL, watermark, access log, revoke và cleanup |

Các nguyên tắc:

1. Định nghĩa retention theo **mục đích, data class, tenant và yêu cầu áp dụng**, không bịa một con số cho mọi nước.
2. Mask/redact từ **đầu nguồn**, không chỉ khi người xem mở dashboard.
3. Bảo vệ encryption in transit/at rest và keys theo trust boundary.
4. Có thủ tục legal hold, deletion/archival theo quy trình và audit chính các thay đổi này.
5. Khi cần xóa giá trị liên kết người dùng, cân nhắc kỹ tác động tới forensic integrity; đừng xóa tùy tiện bằng chứng sự kiện.
6. Giới hạn quyền privileged export; chính audit export là high-risk action.

**Mục tiêu:** đủ thông tin điều tra và chứng minh quyết định, nhưng không tạo một kho thứ hai chứa password, tài khoản ngân hàng và dữ liệu nhạy cảm không cần thiết.

## 33. Cảnh báo: từ log sang phát hiện bất thường

Một số tín hiệu nên có alert có ngữ cảnh:

| Tín hiệu | Giả thuyết rủi ro | Cách giảm false positive |
| --- | --- | --- |
| Nhiều Deny trên action owner/grant-admin | Dò quyền hoặc leo thang | Đối chiếu actor/tenant/route, loại automated tests |
| Nhiều reauth failure rồi thành công | Credential attack/MFA fatigue | Xét method, device, support recovery hợp lệ |
| Grant-admin ngoài giờ/thay đổi bất thường | Privileged misuse | Lịch vận hành, phê duyệt và timezone đã xác minh |
| Payout account đổi rồi export lớn | Chuỗi hành vi đáng ngờ | Liên kết proposal/approval và business reason |
| Cùng effective human đề xuất và duyệt | SoD violation | Kiểm identity mapping/delegation |
| Permit với policy version cũ | Stale authority hoặc downgrade | Required revision và rollout window |
| Audit business commit không có outbox event | Evidence gap | Reconciliation theo transaction ID |
| Provider xác nhận nhưng local DB không khớp | Partial execution | Idempotency/provider operation ID |
| Audit writer bị mất quyền hoặc backlog lớn | Mất khả năng kiểm toán | Metrics durability, backlog, dead-letter |
| Xóa/đọc audit hàng loạt | Che giấu hoặc rò bằng chứng | Case assignment, export approvals |

**Không cần gán ngưỡng cứng toàn cục** như “3 lần thất bại trong 10 phút = tấn công”. Ngưỡng phải được hiệu chỉnh theo threat model và dữ liệu thực tế. Alerts nên chứa reference và metadata tối thiểu, không đưa raw secret/PII vào hệ thống paging chung.

## 34. Runbook xử lý vi phạm high-risk action

Khi detector phát `HIGH_RISK_SOD_VIOLATION` hoặc `MISSING_COMMIT_AUDIT`:

1. **Triage:** xác nhận event, impact, tenant/action/resource, mức độ tin cậy của nguồn và mức khẩn cấp.
2. **Preserve evidence:** lưu reference/copy có kiểm soát, transaction/outbox/provenance, kiểm hash/signature/checkpoint và quyền truy cập.
3. **Contain:** theo chính sách có thể tạm khóa grant/worker, dừng rollout, revoke credential hoặc hold payout; các hành động containment cũng cần authorization/audit.
4. **Reconcile:** so DB authoritative, audit outbox, event stream, provider callback, status và version.
5. **Classify:** phân biệt prevented attempt, confirmed unauthorized commit, evidence gap và false positive.
6. **Investigate actors:** principal gốc, effective human, reviewer, workload, delegation, MFA/proof, tenant facts, policy version.
7. **Remediate:** rollback/compensate **có kiểm soát**, không xóa event vi phạm; phân quyền cho investigator độc lập với actor.
8. **Notify/escalate:** theo chính sách incident/compliance và data classification; không phát tán secret.
9. **Close:** lưu case outcome, evidence links, root cause, test regression và cải thiện guard/alert.

### Phân loại kết quả điều tra

| Nhãn | Khi dùng | Không suy ra |
| --- | --- | --- |
| `PREVENTED_ATTEMPT` | PEP chặn trước mọi side effect | Không tự chứng minh mọi đường bypass khác cũng đã chặn |
| `CONFIRMED_UNAUTHORIZED_COMMIT` | Business commit thật, actor thiếu authority tại boundary đã xác minh | Không dựa chỉ vào HTTP `200` |
| `CONFIRMED_AUTHORIZED_COMMIT` | Có proof/policy/approval và outcome đủ bằng chứng | Không có nghĩa downstream provider đã hoàn tất |
| `EVIDENCE_GAP` | Thiếu/corrupt log, không đủ kết luận | Không được gắn mặc định `COMPLIANT` |
| `INCONCLUSIVE` | Bằng chứng trái nhau/chưa được đối soát | Không được diễn giải thiếu event là “không xảy ra” |
| `FALSE_POSITIVE` | Detector match không phải vi phạm | Vẫn ghi nguyên nhân để cải thiện detection |

## 35. Reconciliation: audit phải đối chiếu được nguồn có thẩm quyền

Một kiểm tra định kỳ:

```text
For each committed high-risk transaction in business DB:
  assert corresponding audit-outbox event exists
  assert tenant/action/resource/version/actor correlations match
  assert approvals/proof references satisfy workflow policy

For each audit BUSINESS_COMMITTED event:
  assert authoritative business transaction exists
  assert outcome and resource version agree

For each external operation:
  reconcile provider operation ID and final outcome
```

Event consumer có thể nhận trễ, nên khi đối soát cần **watermark và cửa sổ trễ đã định nghĩa** thay vì lập tức kết luận thiếu event. Nhưng quá cửa sổ quy định phải alert/evidence gap.

### Sai khác phải được lưu, không âm thầm “sửa log cho khớp”

Nếu audit nói approver Alice nhưng business row ghi Carol, hoặc event ghi resourceVersion 43 còn DB là 44, **không tự sửa/xóa event cũ**. Tạo reconciliation/correction event mới liên kết original ID, điều tra nguồn sai và thực hiện correction theo quyền. Có thể có nhiều bước cập nhật hợp lệ nên phải xác định sequence/transaction.

## 36. Test tích hợp: kiểm quyết định, side effect và bằng chứng commit

Một test `response.status===403` chưa đủ. Phải xác minh **không mutation** và có audit decision/attempt đáng tin. Các ví dụ sau là giả mã Vitest/Jest-style; `fixture`, `api`, `testDb`, `auditReader` và `testOutbox` là dependency của môi trường test, không phải thư viện sẵn có.

### Test 1 — User sai tenant bị Deny và có audit

```ts
test("cross-tenant high-risk attempt is blocked and audited",
  async () => {
    await fixture.resetProposal("org_a", "proposal_71", "pending_review");
    await fixture.makeBillingAdmin("user_lan", "org_b");

    const before = await testDb.proposal("org_a", "proposal_71");
    const outboxBefore = await testOutbox.countEvents(
      "org_a", "proposal_71", "PayoutChangeApproved"
    );

    const response = await api.post(
      "/tenants/org_a/proposals/proposal_71/approve",
      { approval: true, csrf: await fixture.validCsrfFor("user_lan") },
      { as: "user_lan" }
    );

    expect([403, 404]).toContain(response.status);
    expect(await testDb.proposal("org_a", "proposal_71")).toEqual(before);
    expect(await testOutbox.countEvents(
      "org_a", "proposal_71", "PayoutChangeApproved"
    )).toBe(outboxBefore);

    const evidence = await auditReader.findByRequestId(
      fixture.lastTrustedRequestId()
    );
    expect(evidence.some(e =>
      e.action === "billing:approve-payout-change" &&
      e.decisionEffect === "Deny" &&
      e.enforcementOutcome === "BLOCKED_BEFORE_SIDE_EFFECT"
    )).toBe(true);
  }
);
```

Đây là ví dụ khi policy có nghĩa vụ audit denied attempts. Test fixture phải đảm bảo **CSRF hợp lệ** để request đi tới authorization, tránh pass giả do CSRF chặn trước. Với route che tồn tại, public response `404` là hợp lệ nhưng audit nội bộ phải có nguyên nhân chính xác. Không buộc mọi anonymous scan có cùng event schema như authenticated request.

### Test 2 — PDP Permit nhưng DB rollback

```ts
test("PDP Permit followed by version conflict never reports committed",
  async () => {
    await fixture.resetProposal("org_a", "proposal_71", "pending_review");
    await fixture.makeReviewer("user_alice", "org_a");
    await fixture.forceProposalVersionChangeAfterPolicyDecision(
      "org_a", "proposal_71"
    );

    const beforeOutbox = await testOutbox.countEvents(
      "org_a", "proposal_71", "PayoutChangeApproved"
    );
    const response = await api.approveProposal({
      as: "user_alice",
      tenantId: "org_a",
      proposalId: "proposal_71",
      expectedRevision: 1
    });

    expect(response.status).toBe(409);
    const evidence = await auditReader.findByRequestId(
      response.requestId
    );
    expect(evidence.some(e =>
      e.decisionEffect === "Permit"
    )).toBe(true);
    expect(evidence.some(e =>
      e.outcome === "BUSINESS_COMMITTED" ||
      e.outcome === "APPROVAL_COMMITTED"
    )).toBe(false);
    expect(await testOutbox.countEvents(
      "org_a", "proposal_71", "PayoutChangeApproved"
    )).toBe(beforeOutbox);
  }
);
```

Test này giả định fixture tạo conflict giữa PDP và transaction; một `409` do form sai hoặc dữ liệu test không chuẩn không chứng minh guard thực sự hoạt động. Cần xác minh database state và evidence của conflict trong audit riêng.

### Test 3 — SoD chặn người đề xuất tự duyệt

```ts
test("same effective human cannot propose and approve", async () => {
  await fixture.seedProposal({
    tenantId: "org_a",
    id: "proposal_71",
    requesterId: "user_bob_primary",
    requesterHumanId: "human_bob",
    status: "pending_review"
  });
  await fixture.makeReviewer("user_bob_secondary", "org_a");
  await fixture.mapEffectiveHuman(
    "user_bob_secondary", "human_bob"
  );

  const response = await api.approveProposal({
    as: "user_bob_secondary",
    tenantId: "org_a",
    proposalId: "proposal_71"
  });

  expect([403, 409]).toContain(response.status);
  expect(await testDb.status("org_a", "proposal_71"))
    .toBe("pending_review");
  expect(await auditReader.hasSoDRejection(response.requestId))
    .toBe(true);
});
```

Nếu policy SoD chỉ định so effective human, test phải tạo **hai account của cùng người**. Chỉ so username khác nhau sẽ bỏ lọt trường hợp ủy quyền/alias.

## 37. Test failure injection: outbox, DLQ và tamper evidence

### Test 4 — Không mất audit khi publisher crash

```ts
test("committed business audit outbox survives publisher crash",
  async () => {
    await fixture.resetApprovedProposal("org_a", "proposal_71");
    await fixture.simulatePublisherCrashAfterDbCommit();

    const result = await api.applyPayout({
      asWorkload: "billing-worker",
      tenantId: "org_a",
      proposalId: "proposal_71",
      idempotencyKey: "apply-proposal-71"
    });
    expect(result.businessCommitObserved).toBe(true);

    const outbox = await testOutbox.eventsForProposal(
      "org_a", "proposal_71"
    );
    expect(outbox.some(e =>
      e.eventType === "HIGH_RISK_BUSINESS_OUTCOME" &&
      e.outcome === "BUSINESS_COMMITTED"
    )).toBe(true);

    await fixture.restartOutboxPublisher();
    await fixture.awaitAuditDeliveryByEventId(
      outbox.find(e => e.outcome === "BUSINESS_COMMITTED")!.id
    );
    expect(await auditReader.countByEventId(
      outbox.find(e => e.outcome === "BUSINESS_COMMITTED")!.id
    )).toBe(1);
  }
);
```

Trong môi trường thật, API response khi publisher crash có thể là `200` hoặc `202` theo contract **nếu business DB đã commit và local audit-outbox đã commit**. Không cần đợi sink từ xa nếu SLA chỉ yêu cầu local durability; ngược lại, nếu policy bắt buộc remote acknowledgment, phải xử lý đúng barrier đó.

### Test 5 — Hash chain bị sửa

```ts
test("tampered audit record fails independent checkpoint verification",
  async () => {
    const chain = await fixture.buildSignedAuditCheckpoint({
      partition: "org_a/security-audit",
      events: fixture.validAuditEvents()
    });
    const tampered = fixture.changeAuditOutcomeInStoredCopy({
      chain,
      eventIndex: 2,
      newOutcome: "BUSINESS_COMMITTED"
    });
    expect(await independentVerifier.verify(
      tampered,
      fixture.trustedCheckpointStore()
    )).toEqual({ valid: false, reason: "INTEGRITY_MISMATCH" });
  }
);
```

Điểm quan trọng là **checkpoint nằm trong trust domain khác** với stored copy bị sửa. Nếu test cho phép attacker sửa cả chain lẫn root hash mà vẫn coi đó là một hệ thống an toàn, test sẽ không đo đúng mục tiêu tamper evidence.

### Test 6 — Cùng event ID, payload khác

```ts
test("same audit event ID with conflicting payload is quarantined",
  async () => {
    const first = fixture.committedAuditEvent({
      auditEventId: "ae_101", outcome: "BUSINESS_COMMITTED"
    });
    const forged = fixture.cloneWithChangedOutcome(
      first, "ROLLED_BACK"
    );

    await auditIngestor.ingest(first);
    const result = await auditIngestor.ingest(forged);
    expect(result.kind).toBe("INTEGRITY_CONFLICT");
    expect(await auditReader.countByEventId("ae_101")).toBe(1);
    expect(await alerts.hasIntegrityConflict("ae_101")).toBe(true);
  }
);
```

Nếu cùng event ID và **cùng digest**, có thể idempotent no-op. Cùng ID khác digest không được dùng last-write-wins.

## 38. Ma trận kiểm thử Audit high-risk action

Các test bên dưới phải có **positive controls** và assert dữ liệu thật, không chỉ kiểm log có một dòng text tương tự. Với các nguồn bất đồng bộ, dùng watermark/ack/reconciliation thay vì `sleep` tùy ý.

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Bob tạo payout proposal hợp lệ | Attempt + reauth/decision + proposal commit audit tương ứng |
| 2 | Alice phê duyệt hợp lệ, khác người đề xuất | Approval audit và SoD PASS |
| 3 | Worker áp proposal đã duyệt | Business commit audit khớp DB version |
| 4 | Actor không có role gọi endpoint high-risk | Deny + blocked outcome, không mutation |
| 5 | Actor có role ở tenant B thử resource A | Không cross-tenant commit; audit scope đúng |
| 6 | Client gửi `isAdmin:true` | Không có quyền mới; audit actor từ authn |
| 7 | Client gửi `auditOutcome:COMMITTED` | Không ảnh hưởng event type/outcome server |
| 8 | Session hết hạn trước action | Không mutation; ingress security event theo contract |
| 9 | CSRF token sai trên session route | Không mutation; audit rejection phù hợp |
| 10 | Reauth challenge sai hoặc expired | REAUTH_FAILED, không action |
| 11 | Reauth proof thuộc session khác | Reject, không dùng lại |
| 12 | Proof của payout X được dùng cho Y | Reject intent mismatch |
| 13 | Proof đã consumed | Reject/replay event, không mutation mới |
| 14 | Reauth thành công nhưng role đã revoke | Decision Deny, không commit |
| 15 | Explicit deny được thêm giữa check và commit | Guard không cho commit trái policy |
| 16 | PIP/PDP unavailable | Indeterminate/fail closed, audit availability signal |
| 17 | Mandatory audit writer unavailable | Không thực hiện mutation high-risk |
| 18 | Attempt bị Deny nhưng logger chỉ ghi Permit | Test FAIL vì mất denied evidence |
| 19 | Resource không tồn tại, client thử dò ID | Không lộ metadata; ingress event kiểm soát |
| 20 | Route tenant trong body khác tenant thật | Audit verified tenant từ repository |
| 21 | Bob/Alice là cùng effective human qua hai account | SoD reject/audit |
| 22 | Delegate dùng grant hết hạn | Deny, ghi grant reference tối thiểu |
| 23 | Break-glass workflow được dùng đúng quy trình | Actor/approval/reason/expiry được audit riêng |
| 24 | Break-glass vượt tenant hoặc action scope | Deny, không side effect |
| 25 | Grant-admin có decision Permit nhưng DB rollback | Không ghi role grant COMMITTED |
| 26 | SQL UPDATE trả 0 dòng do version conflict | Audit conflict, không event commit |
| 27 | Business transaction commit nhưng response timeout | Outbox có outcome; retry idempotent |
| 28 | DB rollback sau outbox insert cùng transaction | Outbox cũng rollback |
| 29 | Publisher crash trước publish | Outbox bền vững, retry |
| 30 | Publisher crash sau publish trước mark sent | Consumer dedupe event ID |
| 31 | Sink crash sau append trước ack | Không lưu duplicate business event |
| 32 | Cùng event ID và payload digest giống nhau | Idempotent replay |
| 33 | Cùng event ID nhưng payload digest khác | Quarantine + integrity alert |
| 34 | Event publish trước business commit | Test FAIL vì có thể tạo thành công giả |
| 35 | Event mang `committed=true` nhưng không có outbox | Không tin nguồn thiếu provenance |
| 36 | Worker xử lý command chưa được approve | Deny, không business mutation |
| 37 | Worker có service account admin nhưng sai tenant | Confused deputy bị chặn |
| 38 | Audit chỉ ghi actor=system | Test FAIL thiếu initiator/approver/workload |
| 39 | Callback provider báo success nhưng không có operation ref | Quarantine/reconcile, không tự áp |
| 40 | Provider timeout | Downstream UNKNOWN, không ghi confirmed tùy tiện |
| 41 | Provider gửi callback lặp | Dedupe/idempotency, outcome nhất quán |
| 42 | Provider callback có signature sai | Reject, không đổi outcome |
| 43 | Event tới sink đảo thứ tự | Reconcile theo causation/version, không nhầm SoD |
| 44 | Clock skew giữa worker và API | Không kết luận thứ tự chỉ bằng timestamp |
| 45 | Audit event thiếu policy version/decision ID bắt buộc | Validation fail/evidence gap |
| 46 | Audit event giả mạo issuer/workload | Reject provenance, alert |
| 47 | Event schema version không hỗ trợ | Quarantine/migration, không đoán field |
| 48 | Raw password/OTP/access token trong audit | Test privacy FAIL |
| 49 | Raw account number/secret trong audit | Redact/mask trước ghi |
| 50 | Hash thường trên email dễ đoán | Review HMAC/keyed fingerprint và privacy |
| 51 | Newline/control chars trong untrusted reason | Structured serialization; không log injection |
| 52 | Viewer render raw audit text có HTML/script | Escape output, không stored XSS |
| 53 | Tenant admin A query audit tenant B | Deny, không lộ count/metadata |
| 54 | Auditor có case A query case B | Deny theo case scope |
| 55 | Billing admin sửa payout rồi xóa audit | Deny edit/delete evidence |
| 56 | Audit writer có quyền query toàn bộ lịch sử | Test least privilege FAIL |
| 57 | Audit export tải qua public URL | Test FAIL, cần scoped authz/download |
| 58 | Audit read hàng loạt không có audit riêng | Meta-audit gap |
| 59 | Hash chain event bị sửa, independent root giữ nguyên | Integrity verification fail |
| 60 | Chain/root bị cùng operator rewrite | Test trust-boundary threat model |
| 61 | Backup restore lùi mất event mới | Checkpoint/reconciliation phát hiện rollback/gap |
| 62 | WORM bật nhưng dữ liệu nguồn sai | Không coi WORM là bằng chứng authz đúng |
| 63 | Outbox backlog vượt SLA | Alert, không xóa pending rows |
| 64 | DLQ audit có PII | Encrypt/scope/mask/retention phù hợp |
| 65 | Audit consumer mất quyền ghi | Alert và retry/quarantine; không drop im lặng |
| 66 | Reconciliation thấy commit DB thiếu audit | Evidence gap/escalation |
| 67 | Reconciliation thấy audit COMMITTED nhưng DB không có | Mismatch, điều tra provenance |
| 68 | Audit sai approver so với business row | Integrity/SoD investigation |
| 69 | Policy revision lag nhưng Permit high-risk | Stale authority alert/deny theo SLA |
| 70 | Export dữ liệu nhạy cảm bắt đầu mà không audit download | Test FAIL evidence gap |
| 71 | Privileged API key được tạo nhưng secret log ra audit | Test FAIL secret exposure |
| 72 | Disable MFA qua recovery không có approval audit | Test FAIL khi workflow yêu cầu |
| 73 | Xóa tenant chỉ ghi request nhưng chưa ghi outcome | Không coi đã xóa; reconcile job completion |
| 74 | Audit retention job xóa event không đủ approval | Deny + audit retention attempt |
| 75 | Người dùng yêu cầu xóa dữ liệu có yêu cầu privacy | Lifecycle theo policy, không xóa ngầm evidence |
| 76 | Two-phase action pending review nhưng response nói applied | Test FAIL business outcome labeling |
| 77 | Investigator sửa event cũ để “sửa lỗi” | Chỉ correction event mới có reference |
| 78 | Shadow detector alert sai, kiểm tra chứng cứ | Classify FALSE_POSITIVE, lưu nguyên nhân |
| 79 | Audit outage nhưng hệ thống fail open | Test FAIL mandatory obligation |
| 80 | Positive high-risk flow qua API, worker, provider | Events có causation + outcome khớp nguồn có thẩm quyền |

### Những assertion nên có cho từng nhóm test

**Khi Deny/Indeterminate:** audit có attempt/decision/outcome theo hợp đồng; không có role/grant/payout mutation, không có outbox success, không gửi email/payment/export trái quyền.

**Khi Permit nhưng transaction conflict:** có decision, có evidence conflict/rollback; **không** có `COMMITTED` và không phát event success.

**Khi commit thành công:** business DB/version, transaction ID, audit outbox, reviewer/SoD, policy/reauth references và downstream event phải **có thể đối soát**. Nếu sink tạm chậm, test dùng watermark/delivery ack hợp lệ, không kết luận thiếu event khi chưa qua SLA.

**Khi audit bị sửa/xóa:** kiểm integrity bằng checkpoint/signature độc lập, kiểm GAP và đối soát với DB; alert và không che dấu evidence gap.

## 39. Bài tập tình huống có lời giải

### Tình huống A — `Permit` bị gọi là `COMMITTED`

PDP trả `Permit` cho Bob trước khi đổi payout. Sau đó DB báo conflict và rollback. Hệ thống ghi audit `PayoutChanged COMMITTED` ngay sau PDP.

**Đáp án:** Sai. Phải tách authorization decision và business outcome. `COMMITTED` chỉ phát từ transaction đã commit; khi rollback ghi `CONFLICT_NOT_COMMITTED`/`ROLLED_BACK` theo schema, không tạo domain event thành công.

### Tình huống B — “Đã có audit ở console”

Developer thêm `console.log("AUDIT approve", req.body)` trước khi cập nhật DB và cho rằng audit đã xong.

**Đáp án:** Không. Log có thể mất khi process crash, có thể chứa secret/PII, không xác minh actor/resource/tenant hay business commit. Cần structured event, durability phù hợp, redaction, trustworthy origin và transaction/outbox cho business outcome.

### Tình huống C — SoD bằng hai account

Bob đề xuất payout bằng account công ty; Bob dùng account quản trị thứ hai để tự phê duyệt. Hệ thống chỉ so hai `userId` khác nhau.

**Đáp án:** Nếu policy cấm cùng người đề xuất và duyệt, so username không đủ. Cần effective human identity/delegation chain đáng tin, check SoD trước commit, audit cả hai principal và effective human references.

### Tình huống D — Worker chỉ có `actor=system`

Audit `PayoutChanged` chỉ ghi service account, không chứa Bob/Alice và proposal ID.

**Đáp án:** Thiếu accountability. Ghi executing workload, originating actor, independent approver, approved workflow/proposal, tenant/resource, policy/decision và causation references. Không tự cho service account quyền thay bất cứ proposal nào.

### Tình huống E — Thất bại audit sink

Kho audit từ xa ngừng hoạt động. Billing DB vẫn sẵn sàng. Có được cho đổi payout rồi “gửi log sau” không?

**Đáp án:** Phụ thuộc durability obligation đã công bố. Nếu local transactional audit-outbox được coi là mốc durable bắt buộc và có retry/backlog controls, DB commit + outbox nguyên tử có thể đáp ứng. Nếu policy yêu cầu ack kho xa trước action, không được tự nới quy định. Nếu không thể ghi bằng chứng bắt buộc ở bất kỳ mốc phù hợp, phải fail closed.

### Tình huống F — Sự kiện `PayoutApproved` đến hai lần

Broker giao cùng event hai lần vì publisher crash sau publish. Auditor thấy hai dòng “approved”.

**Đáp án:** Kiểm event ID, source transaction và payload digest; dedupe idempotent khi cùng event/digest. Nếu cùng ID nhưng payload khác, quarantine/integrity alert, không last-write-wins. Business commit chỉ tính một lần.

### Tình huống G — Log đã ký nhưng bị sai từ nguồn

Producer bị xâm phạm vẫn có credential ký event và phát `committed=true` dù DB không cập nhật.

**Đáp án:** Chữ ký chỉ giúp xác nhận issuer/integrity trong mô hình khóa, không chứng minh sự kiện là thật. Consumer/auditor phải đối soát transaction/outbox/event store có thẩm quyền và các guard, alert khi mismatch.

### Tình huống H — Tenant A xem log B

Tenant admin@org_a thay `tenantId=org_b` trong query URL và nhìn thấy tên actor, count các event payout B.

**Đáp án:** Audit-view authorization lỗi. Phải scope theo verified tenant/case trước filter/pagination/count/field projection, không trust query string. Việc xem/export audit cũng cần được audit theo policy.

### Tình huống I — Hash chain và root cùng DB

DBA có quyền sửa toàn bộ log và root hash ở cùng database. DBA sửa record cũ rồi tính lại mọi hash.

**Đáp án:** Hash chain không chống được attacker kiểm soát chain **và** trust anchor. Cần checkpoint/signature/immutable storage ở trust domain độc lập, quyền tách biệt và quy trình xác minh/alert; vẫn phải đối soát nguồn để phát hiện event bị bỏ sót từ đầu.

### Tình huống J — Provider timeout

Worker gọi provider đổi tài khoản, nhận timeout. Audit ghi `FAILED_NOT_APPLIED` rồi retry không có idempotency key.

**Đáp án:** Timeout là **unknown** nếu provider có thể đã nhận. Audit `DOWNSTREAM_UNKNOWN`, tra theo operation ID/idempotency key, đối soát provider trước khi retry. Không khẳng định thất bại/đã thành công khi chưa có chứng cứ.

### Tình huống K — Điều tra viên sửa log để dễ đọc

Một audit event ghi sai actor do bug; investigator sửa trực tiếp row để “đúng với thực tế”.

**Đáp án:** Không sửa/xóa bằng chứng gốc. Tạo **correction/reconciliation event** mới, tham chiếu original auditEventId, diễn giải căn cứ, người phê duyệt correction và đối soát với nguồn có thẩm quyền.

### Tình huống L — Deny nhưng queue vẫn phát

API trả `403` vì Bob không có quyền xóa tenant, nhưng trước lúc kiểm PDP đã enqueue `DeleteTenantCommand`. Audit hiện `Deny`.

**Đáp án:** Đây là lỗi enforcement nghiêm trọng. Audit Deny không làm side effect hợp lệ. Phải đặt PEP trước enqueue, worker reauthorize theo semantics, và test assert **không queue job, không DB deletion, không outbox success** khi Deny.

## 40. Checklist triển khai Audit high-risk action

- [ ] Đã xác định hành động high-risk và các event bắt buộc theo risk tier, tenant và resource?
- [ ] Phân biệt application log, audit event, business domain event và distributed trace?
- [ ] Có ghi attempted, denied, indeterminate, reauth failure và successful high-risk actions theo hợp đồng?
- [ ] Actor gốc, effective human, approver, workload và delegation được lưu riêng từ nguồn tin cậy?
- [ ] Audit chứa action vocabulary chuẩn, tenant/resource thật và policy/decision references?
- [ ] Reauth assurance/intent binding được tham chiếu **không ghi password, OTP hoặc raw assertion**?
- [ ] Audit phân biệt PDP effect, PEP enforcement, business commit, provider result và reconciliation?
- [ ] Không suy `COMMITTED` từ HTTP `200`, PDP `Permit` hoặc queue publish?
- [ ] SoD/dual approval có identity và workflow evidence, kiểm trước commit?
- [ ] Business mutation và audit-outbox thành công được ghi nguyên tử cùng transaction?
- [ ] Denied attempts có đường audit đáng tin riêng, không mất do chỉ log success?
- [ ] Audit mandatory outage dẫn tới fail closed hoặc durability mechanism đúng SLA?
- [ ] Publisher/consumer xử lý duplicate, retry, crash, DLQ và cùng ID khác digest?
- [ ] Event schema và producer/workload provenance được xác minh?
- [ ] Có canonical encoding, sequence/checkpoint, tamper-evidence và trust anchor độc lập nếu yêu cầu?
- [ ] Không tuyên bố hash/WORM tự chứng minh authorization/business outcome đúng?
- [ ] Audit writer không có quyền update/delete, audit reader không có quyền write?
- [ ] Tenant/case/field-level authorization áp dụng cho query, count, export và download audit?
- [ ] Hoạt động đọc/xuất/xóa/cấu hình retention audit cũng được kiểm toán thích hợp?
- [ ] Có redaction/masking từ đầu nguồn, schema allowlist và chống log injection/XSS?
- [ ] Hash/fingerprint dữ liệu đoán được được quản lý privacy/key phù hợp?
- [ ] Retention/archival/legal hold/deletion dựa trên yêu cầu áp dụng, có evidence lifecycle?
- [ ] Dashboard đo missing event, policy drift, audit backlog, SoD anomaly, integrity conflict?
- [ ] Runbook phân loại prevented attempt, confirmed violation, evidence gap và false positive?
- [ ] Có reconciliation với business DB/outbox, provider operation ID và policy/approval evidence?
- [ ] Integration test gồm positive control, denied attempts, commit conflict, worker replay, sink outage?
- [ ] Khi Deny/Indeterminate, đã kiểm **không mutation, grant, job, outbox success, email hoặc payment trái quyền**?
- [ ] STEP 6 chuyên môn sẽ rà soát thực tế các schema/semantics theo hệ thống triển khai?

## 41. Kết luận

**Audit high-risk action** là năng lực chứng minh điều gì **đã được yêu cầu, được xác thực lại, được cho phép hoặc từ chối, được phê duyệt, được thực thi, được commit và được xác nhận ở các hệ thống liên quan**. Với RBAC, ABAC, object-level authorization và tenant isolation, audit chỉ có giá trị khi các identity, action, resource, policy inputs và kết quả được ghi từ **nguồn đáng tin**, không phụ thuộc vào cờ do client cung cấp.

Hệ thống cần **tách attempt – decision – enforcement – business outcome**, dùng **transactional outbox cho commit evidence, audit durable cho denied attempts, idempotency/reconciliation cho worker và provider, phân quyền bảo vệ chính kho audit, tối thiểu hóa secret/PII và kiểm soát integrity/tamper evidence**. Hash chain, chữ ký và WORM hỗ trợ bảo vệ bằng chứng nhưng không thay thế kiểm tra quyền, SoD và sự thật nghiệp vụ.

Khi vận hành với **alert, runbook, kiểm thử fault injection, đối soát định kỳ và evidence gap handling**, đội ngũ có thể phát hiện lạm dụng đặc quyền, ngăn sự kiện thành công giả, quy trách nhiệm rõ ràng và điều tra sự cố mà không biến audit thành một kênh rò rỉ mới. Đây là phần detective và accountability bổ trợ cho các nguyên tắc **least privilege**, **deny by default**, **fail closed** và **server-side enforcement** của module.
