# Approval token — Bằng chứng phê duyệt an toàn cho hành động rủi ro cao

> **Chương:** High-risk action  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Thiết kế, phát hành, xác minh và tiêu thụ **approval token** cho hành động nhạy cảm; luôn gắn bằng chứng phê duyệt với **subject – action – resource – context**, ngăn replay, chuyển mục đích, chuyển tenant, tự phê duyệt và thực thi bằng token đã hết hiệu lực.

Một ứng dụng SaaS cho quản trị viên yêu cầu cấp role `billing_admin` cho user `u30` trong tenant `t1`. Thay đổi này có thể cho phép xem thông tin thanh toán, tạo refund hoặc quản lý hạn mức. Vì rủi ro cao, doanh nghiệp yêu cầu **người thứ hai phê duyệt** trước khi áp dụng.

Một cách thiết kế yếu:

~~~http
POST /api/tenants/t1/users/u30/roles
Authorization: Bearer <user-access-token>
Content-Type: application/json

{
  "role": "billing_admin",
  "approved": true,
  "approvedBy": "u18"
}
~~~

Nếu backend tin `approved=true` hoặc `approvedBy=u18` do client khai, người yêu cầu có thể **tự tạo bằng chứng giả** và cấp role trái chính sách.

Một thiết kế tốt tách rõ: **tạo yêu cầu thay đổi → kiểm người duyệt → phê duyệt đúng nội dung → phát hành bằng chứng ngắn hạn → người thực thi xuất trình bằng chứng → server kiểm lại quyền và điều kiện → commit thay đổi cùng việc tiêu thụ token**.

**Approval token không phải access token, không phải session cookie và không tự là permission.** Nó là một phần của quyết định cho phép hành động rủi ro cao, chứng minh một approval cụ thể đã được cấp theo workflow đã xác thực.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt approval token, approval record, access token, MFA/OTP và signed URL.
2. Mô hình hóa người đề xuất, người duyệt, người thực thi, người được tác động và các điều kiện SoD.
3. Xác định khi nào cần approval cho delete, refund, role grant, data export, key rotation hoặc break-glass.
4. Ràng token vào tenant, resource, action, tham số, policy/version, actor và hạn dùng.
5. Chọn opaque token hoặc signed token phù hợp; không dùng raw secrets trong URL, log hoặc queue.
6. Kiểm authentication, RBAC/ABAC, object/tenant/field permission và approval ở server.
7. Tiêu thụ token **một lần, nguyên tử** cùng thay đổi dữ liệu, chống TOCTOU và concurrent redemption.
8. Xử lý expiry, revoke, retry, idempotency, async execution và hậu quả qua hệ thống ngoài database.
9. Audit tách **approval decision**, **authorization decision** và **enforcement outcome**.
10. Viết policy, SQL transaction, API examples và kiểm thử bảo mật chuyên biệt.

## 1. Approval token là gì và không phải gì?

Trong bài này, **approval token** là một giá trị hoặc artifact **được server/authorization service cấp sau khi xác nhận approval hợp lệ**, dùng để chứng minh một yêu cầu cụ thể đã qua bước phê duyệt. Nó có thể là:

- **Opaque random token:** Chuỗi ngẫu nhiên entropy cao; server tra bản ghi đã lưu để xác định approval, scope, expiry và trạng thái tiêu thụ.
- **Signed approval assertion:** Artifact có chữ ký, chứa claims đã ràng phạm vi, được service đích xác minh chữ ký và kiểm trạng thái/revocation/one-time-use.
- **Internal approval reference:** Một identifier trỏ tới approval record bảo vệ ở server; nếu chỉ là ID đoán được, nó **không được** coi là bearer credential.

Cần phân biệt:

| Cơ chế | Câu hỏi trả lời | Có tự cấp quyền hành động rủi ro cao? |
|---|---|---|
| Authentication/session | Ai đang đăng nhập? | Không |
| Access token | Chủ thể được cấp scope/capability gì? | Không đủ nếu action đòi approval |
| MFA/OTP | Chủ thể đáp ứng yếu tố xác thực bổ sung? | Không chứng minh một người khác đã duyệt nội dung |
| Approval record | Workflow đã có quyết định phê duyệt nào? | Chỉ khi trạng thái, scope, validity và policy đạt |
| Approval token | Bằng chứng để đối chiếu approval đã cấp | **Không**, còn phải kiểm runtime authorization và state |
| CSRF token | Request có phù hợp session/origin protection? | Không |
| Idempotency key | Đây có phải cùng request retry? | Không |
| Resource version/ETag | Bản ghi có đổi từ lúc xem/duyệt? | Không |

**Bearer approval token** (ai cầm được có thể xuất trình) có rủi ro bị đánh cắp. Tốt hơn là ràng nó với một executor/session/audience được xác thực; token chỉ là một điều kiện trong phép kiểm.

## 2. Vì sao hành động rủi ro cao cần approval ngoài RBAC?

Một user có role `tenant_admin` có thể được phép **yêu cầu** cấp quyền nhưng không được phép **tự cấp ngay** role rủi ro cao. Policy cần nhiều điều kiện:

~~~text
ALLOW_EXECUTE =
  authenticatedExecutor
  AND permissionToExecuteAction
  AND eligibleTenantAndResource
  AND validIndependentApproval
  AND approvalBindsExactMutation
  AND currentObjectAndWorkflowStateAllowed
  AND noExplicitDeny
  AND noApprovalReuse
~~~

Approval giúp tạo ranh giới độc lập trước các thao tác:

| Nhóm rủi ro | Ví dụ | Điều cần kiểm bên cạnh approval |
|---|---|---|
| Cấp đặc quyền | Grant `billing_admin`, owner transfer | Chống self-grant, role eligibility, tenant scope |
| Dữ liệu nhạy cảm | Bulk export salary, investigation records | Row/field scope, purpose, retention, download rights |
| Tiền/giá trị | Refund, payout, tăng hạn mức | Amount/currency, payment state, limits, SoD |
| Vận hành nguy hiểm | Delete tenant, disable logging | Blast radius, impact preview, recovery/rollback plan |
| Khóa và credential | Rotate signing key, disable MFA policy | Security authority, key scope, dual control |
| Truy cập khẩn cấp | Break-glass, impersonation nhạy cảm | Strong authentication, TTL, monitoring, post-review |

**Không mọi hành động đều cần approval**. Approval bổ sung độ trễ/chi phí; phân loại theo impact, likelihood, compliance và khả năng đảo ngược. Tuy nhiên với hành động đã được phân loại bắt buộc approval, không có token hợp lệ thì **fail closed**.

## 3. Case xuyên suốt: cấp role cho user tại một tenant

Hệ thống nhiều tenant:

~~~text
Tenant t1:
  u17: requester, được đề nghị role change
  u18: security approver, được duyệt role grant t1
  u20: executor, được áp dụng role grant t1
  u30: target user, member t1; hiện có role viewer

Tenant t2:
  u40: admin t2
  u30: không có membership t2

Request:
  requestId = ar42
  action = tenant.role.grant
  tenantId = t1
  targetUserId = u30
  targetRole = billing_admin
  expectedMembershipVersion = 7
  requestedBy = u17
  policyVersion = role-grant-v4
  expiresAt = server-defined
~~~

Người `u18` chỉ được duyệt khi độc lập với u17, đủ quyền duyệt role này trong t1, còn active, đáp ứng step-up/SoD và nhìn thấy **chính xác vai trò, đối tượng, tenant, phạm vi hiệu lực** sẽ được áp dụng.

`u20` chỉ được thực thi nếu bản thân đủ permission `tenant.role.grant.execute`, approval token còn hạn, toàn bộ dữ liệu ràng buộc khớp, u30 vẫn eligible, membership version vẫn 7 hoặc một chính sách re-approval phù hợp được áp dụng.

### Ma trận yêu cầu

| Tình huống | Kết quả |
|---|---|
| u17 tạo yêu cầu `ar42` đúng scope t1 | Có thể tạo REQUESTED |
| u17 tự duyệt ar42 | DENY theo Separation of Duties |
| u18 duyệt đúng nội dung ar42 | Có thể APPROVED |
| u18 duyệt yêu cầu thuộc t2 khi chỉ có quyền t1 | DENY |
| u20 thực thi đúng ar42 với token hợp lệ | Có thể PERMIT nếu tất cả guards đạt |
| u20 đổi target từ u30 sang u40 sau approval | DENY |
| u20 đổi role từ billing_admin thành owner | DENY |
| u20 dùng token ar42 để cấp role trong t2 | DENY |
| Token ar42 đã tiêu thụ, dùng lại | DENY / idempotent replay theo contract, không áp dụng lần hai |
| Role grant policy bị revoke trước lúc execute | Recheck theo chính sách hiện hành, không fail-open |
| Membership u30 đổi version 7 → 8 trước execute | CONFLICT/reapproval nếu thay đổi làm approval stale |

**Một token từ t1 không tạo thẩm quyền cho t2**, dù cùng một user ID hoặc cùng issuer ký token.

## 4. Ai có quyền yêu cầu, duyệt, nhận token và thực thi?

Cần phân biệt ít nhất năm vai trò:

| Vai trò | Trách nhiệm | Quyền riêng cần thiết |
|---|---|---|
| Requester | Đề xuất thay đổi | `tenant.role.grant.request` |
| Approver | Đánh giá và xác nhận nội dung | `tenant.role.grant.approve` |
| Executor | Gọi API áp dụng thay đổi | `tenant.role.grant.execute` |
| Target | User/resource chịu tác động | Eligibility, tenant membership, consent khi policy yêu cầu |
| Issuer/Verifier service | Phát và xác minh token | Chỉ theo workflow đã duyệt, trust keys/grants giới hạn |

Đôi khi requester cũng là executor nếu policy cho phép, nhưng **không được mặc nhiên là approver**. Một hệ thống có thể yêu cầu hai người duyệt, hoặc một người duyệt thuộc tổ chức độc lập, hoặc approval phải diễn ra ngoài hệ thống đang bị thay đổi.

### SoD (Separation of Duties)

~~~text
requesterId != approverId
approverId != targetUserId   (nếu policy cấm tự nâng quyền)
approver not conflicted with requested action
approver possesses grant at approval time
approval may require two distinct human reviewers
~~~

Các điều kiện không chỉ dựa trên `userId` do client nhập. Phải lấy identity từ phiên đăng nhập có xác thực và policy/identity source tin cậy; đối với support impersonation, lưu **actor thực và effective subject** để ngăn người dùng giả mạo người duyệt.

## 5. Approval request khác approval token

Một workflow phải có **approval request record** độc lập trước khi token được phát hành:

~~~json
{
  "requestId": "ar42",
  "tenantId": "t1",
  "action": "tenant.role.grant",
  "target": {"type": "user", "id": "u30"},
  "parameters": {
    "role": "billing_admin",
    "membershipVersion": 7
  },
  "requestedBy": "u17",
  "status": "PENDING",
  "createdAt": "2026-11-28T09:00:00Z",
  "expiresAt": "2026-11-28T10:00:00Z",
  "policyVersion": "role-grant-v4"
}
~~~

**Bản ghi approval** là dữ liệu workflow do server quản lý. **Token** là bằng chứng truy xuất/áp dụng approval theo phạm vi đã đóng. Request ID `ar42` và token là hai thứ khác nhau; ID có thể hiện trên UI nhưng không được coi là secret đủ quyền.

### Hai kiểu "token" thường bị nhầm

**Kiểu A — Approval invitation/challenge:** Một link hay challenge được gửi cho người cần duyệt để họ mở đúng request. Đó chỉ là **đường dẫn vào bước duyệt**; approver vẫn phải authenticate, kiểm role, step-up, review và quyết định. Email link đơn độc **không** được biến thành phê duyệt không cần xác thực cho thao tác đặc biệt nhạy cảm.

**Kiểu B — Approval evidence/redemption token:** Artifact được cấp **sau khi yêu cầu đã APPROVED**, dùng trong bước execute để kiểm approved request đã qua workflow. Bài này tập trung kiểu B, đồng thời chỉ rõ kiểu A không được làm đường bypass.

### Approval không phải một Boolean trong body

~~~json
{"approved": true, "approvedBy": "u18"}
~~~

Những trường này nếu đến từ client không tạo authority. Server phải tra decision record, chữ ký/provenance, trạng thái, version và identity của người đã thực sự approve.

## 6. State machine của một approval

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: requester creates
    PENDING --> REJECTED: authorized approver rejects
    PENDING --> CANCELLED: requester cancels
    PENDING --> EXPIRED: review deadline
    PENDING --> APPROVED: independent review passes
    APPROVED --> TOKEN_ISSUED: issuer creates proof
    APPROVED --> REVOKED: policy/admin revokes
    TOKEN_ISSUED --> EXECUTED: atomic validation and apply
    TOKEN_ISSUED --> REVOKED: revocation
    TOKEN_ISSUED --> EXPIRED: token deadline
    TOKEN_ISSUED --> CONFLICT: resource/policy changed
    CONFLICT --> PENDING: new reviewed request required
    REJECTED --> [*]
    CANCELLED --> [*]
    EXECUTED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

Sơ đồ minh họa lifecycle, không ép mọi sản phẩm có các state giống nhau. Điều cốt lõi:

- Không phát token từ `PENDING`, `REJECTED`, `CANCELLED`.
- `APPROVED` không cho phép thay nội dung request; nếu action/params thay, tạo request mới hoặc quay lại review.
- Token đã `EXECUTED` không được dùng thực thi lần hai.
- `REVOKED` và `EXPIRED` không được phục hồi bằng việc client tự thay thời gian.
- `CONFLICT` phải không phát sinh side effect trái policy, và cần revalidation/reapproval khi dữ liệu đổi có ý nghĩa.
- Chỉ **commit thành công** mới chuyển request/token sang trạng thái thể hiện action được áp dụng.
- Nếu transaction rollback, không được ghi `EXECUTED` giả.

## 7. Mô hình bất biến cho approval token

Một approval token tốt phải ràng chính xác:

~~~text
issuer/trust domain
token ID (jti) or opaque digest
audience/target service
approval request ID
tenant ID
business action
resource type + resource ID
canonical parameters / request fingerprint
requester and approver provenance
allowed executor or executor policy
issuedAt / notBefore / expiresAt
policy version / resource version or revision
single-use/revocation state
optional approval quorum/step-up assurance
~~~

Bản ràng buộc càng rõ, khả năng token bị đổi mục đích càng thấp.

### Những trường phải khớp nguyên văn/ngữ nghĩa

Một token approved cho:

~~~text
tenant=t1
action=tenant.role.grant
targetUserId=u30
role=billing_admin
expectedMembershipVersion=7
~~~

**không được** cho phép:

~~~text
tenant=t2
action=tenant.role.grant
targetUserId=u30
role=billing_admin
~~~

hoặc:

~~~text
tenant=t1
action=tenant.role.grant
targetUserId=u30
role=owner
~~~

So sánh phải dựa trên **canonical domain values**, không chỉ raw JSON text mà client có thể thay thứ tự keys, Unicode representation, numeric formats hoặc optional field defaults để gây lỗi binding.

## 8. Ràng token với canonical action payload

Token phải gắn **đúng mutation đã được xem và duyệt**, không phải một nhãn chung như `approved=true`.

~~~json
{
  "tenantId": "t1",
  "action": "tenant.role.grant",
  "targetUserId": "u30",
  "role": "billing_admin",
  "expectedMembershipVersion": 7
}
~~~

Các bước tạo dấu vân tay:

1. Validate chặt schema, loại bỏ/deny fields lạ.
2. Chuẩn hóa tenant/resource IDs và role theo domain registry.
3. Áp dụng defaults từ server, không dùng defaults do client tùy ý đổi.
4. Định nghĩa canonical JSON/binary encoding ổn định, numeric types, Unicode/time precision.
5. Hash cấu trúc chuẩn bằng SHA-256 hoặc thuật toán được phê duyệt.
6. Gắn fingerprint vào approval record và token.
7. Khi execute, tạo lại fingerprint từ **command đã validate** rồi so với artifact.
8. Nếu action, tenant, target, role hoặc version thay đổi, token cũ **không hợp lệ**.

~~~ts
type RoleGrantCommand = {
  tenantId: string;
  targetUserId: string;
  role: "billing_admin";
  expectedMembershipVersion: number;
};

function canonicalRoleGrant(c: RoleGrantCommand): string {
  // Input IDs/role đã được parse thành domain values chuẩn.
  return JSON.stringify({
    action: "tenant.role.grant",
    tenantId: c.tenantId,
    targetUserId: c.targetUserId,
    role: c.role,
    expectedMembershipVersion: c.expectedMembershipVersion
  });
}

const fingerprint = hashSha256(canonicalRoleGrant(command));
~~~

`hashSha256` là một interface cryptographic library phía server, không phải hàm tự viết hash. **Fingerprint chỉ chứng minh nội dung khớp yêu cầu đã được duyệt, không chứng minh actor có quyền hay target còn eligible.**

Với refund, `currency`, `amountMinor`, `paymentId`, `recipientAccount`, `refundMethod`, `tenant` đều có thể ảnh hưởng kết quả. Token chỉ ràng invoice ID nhưng không ràng số tiền là không đủ.

## 9. Opaque random token và signed approval assertion

| Tiêu chí | Opaque token + server state | Signed token (JWT/CWT hoặc tương đương) |
|---|---|---|
| Giá trị token | Chuỗi bí mật ngẫu nhiên | Claims có chữ ký |
| Xác định scope | Server lookup | Verify claims và policy |
| One-time use | Atomic consume DB | **Vẫn cần registry/state** để chống replay |
| Revoke trước hạn | Trực tiếp từ DB | Cần state/introspection/denylist |
| Confidentiality | Opaque không lộ claims | Signed-only **không tự mã hóa payload** |
| Rủi ro chính | Token theft, DB state consistency | Key/alg confusion, scope/replay/claim leakage |
| Ứng dụng | Giao dịch rủi ro cao với DB state | Kiến trúc phân tán có trust/consume contract rõ |

Một opaque token nên có entropy cao, ví dụ **256 bit từ CSPRNG**, được tạo một lần và không lưu raw value ở backend nếu chỉ cần kiểm digest. Với signed assertion, chữ ký hợp lệ **không** chứng minh token chưa dùng, chưa bị thu hồi, hoặc actor vẫn có quyền.

**Không có lý do coi signed JWT là one-time-use chỉ vì có `jti`**. `jti` giúp định danh token, còn khả năng sử dụng một lần phải được enforce bởi trạng thái dùng chung và giao dịch phù hợp.

## 10. Ví dụ claims của signed approval token

Dưới đây là **payload minh họa chưa ký**, không phải credential thật:

~~~json
{
  "iss": "https://approval.example.invalid",
  "aud": "tenant-iam-api",
  "sub": "approval:ar42",
  "jti": "approval-proof-42",
  "token_use": "approval_proof",
  "tenant_id": "t1",
  "action": "tenant.role.grant",
  "resource_type": "tenant_member",
  "resource_id": "u30",
  "request_fingerprint": "sha256:example-only",
  "request_id": "ar42",
  "policy_version": "role-grant-v4",
  "bound_executor": "u20",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000300
}
~~~

Các trường tùy biến như `token_use` và `bound_executor` cần được service đích validate theo **hợp đồng issuer**, không phải tiêu chuẩn JWT nào cũng tự xử lý chúng.

Kiểm tối thiểu:

- Verify signature/algorithm/key và trusted issuer; không chỉ decode.
- Exact target `aud`, token purpose/type, allowed claims/schema.
- `exp`, `nbf`, `iat`, TTL tối đa và server clock.
- Tenant, action, resource, fingerprint, executor binding.
- Quorum/SoD/reviewer evidence trong approval record có thẩm quyền.
- `jti`/record còn active, chưa revoked/chưa consumed.
- Role/resource/user/policy còn hợp lệ tại execution.
- Không chấp nhận access token hoặc invitation link thay approval token.
- Không follow untrusted key URLs, tùy ý `kid` hoặc ký với thuật toán không được phép.

Một signed token chỉ là **định dạng đóng gói bằng chứng**, không thay PDP, PEP và DB guards.

## 11. Tạo opaque approval token an toàn

Node.js pseudocode:

~~~ts
import { randomBytes, createHmac } from "node:crypto";

function newApprovalToken(): string {
  return randomBytes(32).toString("base64url");
}

function digestApprovalToken(token: string, key: Buffer): string {
  return createHmac("sha256", key)
    .update(token, "utf8")
    .digest("hex");
}
~~~

Khi phát hành:

1. Lock/resolve approval record do server quản lý.
2. Đảm bảo request còn `APPROVED`, không expired/revoked/consumed.
3. Verify reviewer identities, SoD, quorum và exact request fingerprint.
4. Đặt target audience, permitted executor, policy/resource revision, expiry ngắn.
5. Lưu digest (và key version nếu rotation) ở token registry cùng scope/record ID.
6. Commit issuance state trước khi cung cấp token thô qua TLS cho executor.
7. Trả raw token **một lần**, không hiển thị trong API history/status, không log.
8. Không phát nhiều token độc lập đồng thời cho cùng approval nếu workflow không cho phép.

Secret HMAC key phải được quản lý bằng secret manager, kiểm soát access và rotation. Token ngẫu nhiên entropy cao không cần password-style slow hash như mật khẩu do người đặt, nhưng threat model và DB exposure phải được xem xét.

### Không đặt token dài hạn trong URL

~~~text
GET /execute?approval_token=secret
~~~

dễ rò qua access logs, browser history, analytics, Referer và screenshot. Tốt hơn gửi proof qua **HTTPS POST body/header** từ authenticated session; bảo vệ CSRF khi dùng cookie và redact token trong observability. Không lưu raw token lâu dài trong browser storage hoặc trả lại sau khi đã tiêu thụ.

## 12. Review deadline khác redemption deadline

Có nhiều hạn cần tách:

~~~text
T0: Request submitted.
T1: Approver authorized và APPROVED.
T1 + 5min: Redemption token expires.
T2: Executor session expires/revoked.
T3: Resource version/state changes.
~~~

Request có thể hết thời gian review trước khi được duyệt. Approval được chấp nhận ở T1 không tự có hiệu lực mãi mãi. Token chưa expired nhưng reviewer bị revoke theo chính sách hồi tố, policy đổi hoặc resource version không còn đúng vẫn có thể bị DENY/CONFLICT.

- Dùng **server clock**, không tin client-provided expiry.
- Validate `iat/nbf/exp` và clock skew nhỏ, cố định.
- Cân bằng TTL với rủi ro và UX; không một TTL nào an toàn cho mọi loại action.
- Cần phương án revoke ngay khi token lộ hoặc approval bị hủy.
- Không tự extend TTL do client retry hoặc vì service tạm lỗi.
- Nếu token expires trước khi execute, tạo request/reapproval hoặc reissue theo policy, **không sửa timestamp phía client**.

## 13. Identity, MFA và Separation of Duties

Một reviewer được phép duyệt khi:

~~~text
reviewer is an authenticated active human
AND role/tenant scope allows approve
AND reviewer != requester
AND reviewer != target when self-grant disallowed
AND reviewer has reviewed exact canonical action
AND required step-up/MFA satisfied
AND no conflict of interest / explicit deny
~~~

MFA chỉ xác nhận assurance của actor, **không chứng minh nội dung đã được duyệt chính xác**. UI cần hiển thị target, role, tenant, ảnh hưởng, thời hạn và đặc quyền phát sinh; decision phải gắn **fingerprint của chính thông tin đó**.

Nếu có support impersonation, cần giữ cả **actor thực** và **effective user**. Không cho support admin giả identity reviewer bằng cách chuyển header hoặc tự điền `approvedBy`.

## 14. Invitation link qua email khác execution proof

Một email có thể chứa link mở trang review, nhưng link có thể:

- Bị forward, leak hoặc mở bởi email security scanners.
- Đến sau khi reviewer đổi role, session logout hoặc tenant membership hết hạn.
- Bị quét/prefetch bởi hệ thống bảo vệ mail.
- Được mở lại sau approval deadline.

Với high-risk actions:

1. Link chỉ là **invitation/challenge** để tìm đúng approval request.
2. `GET` mở trang review, **không tự chuyển sang APPROVED**.
3. Reviewer authenticate, kiểm role/tenant/SoD/assurance.
4. Server hiển thị canonical action/parameters cho reviewer xem.
5. `POST /approve` có CSRF protection (nếu dùng cookie session).
6. Server ghi approval decision với actor/fingerprint và state hợp lệ.
7. Issuer phát execution proof sau khi approval thật sự đạt.
8. Email link bị forward **không** thay quyền reviewer.

Một email “Click Yes” đủ quyền duyệt mà không reauthenticate là quyết định rủi ro riêng, không nên mặc định cho role grant/delete/export nhạy cảm.

## 15. Nhiều người duyệt và quorum

Một số hành động cần hai approval độc lập:

~~~text
request ar42:
  security_approver >= 1
  tenant_owner >= 1
  reviewer identities distinct
  requester excluded
  all decisions bind same fingerprint/version
~~~

Không chỉ đếm `approval_count=2`: cùng một người có thể có hai roles, một approval đã hết hạn, hai records có cùng actor hoặc một decision thuộc payload cũ.

Quorum phải được xác minh trên:

- Distinct human actors và role categories đúng policy.
- Approval status, actor membership, timestamp/expiry và provenance.
- Đúng tenant, action, resource, fingerprint/policy version.
- Quy tắc reviewer có còn đủ quyền lúc token issuance/execute hay không.
- Chỉ phát token sau khi quorum thực sự đạt, không cấp sớm khi mới có một phiếu.

## 16. PEP/PDP/PIP/PAP trong workflow Approval token

~~~mermaid
flowchart TD
    A[Requester creates approval request] --> B[PEP authenticate + authorize request]
    B --> C[PIP resource tenant role and workflow]
    C --> D[PDP request policy]
    E[PAP: roles SoD quorum token policy] --> D
    D --> F{Request allowed?}
    F -- No --> G[DENY and audit]
    F -- Yes --> H[Persist immutable pending request]
    H --> I[Reviewer authenticates, reads exact change]
    I --> J[PDP approve policy, SoD, MFA]
    J --> K{Approval quorum met?}
    K -- No --> L[Wait or reject]
    K -- Yes --> M[Issuer mints scoped short-lived token]
    M --> N[Executor presents token + same command]
    N --> O[PEP verifies actor token scope and current policy]
    O --> P{PERMIT?}
    P -- No --> Q[Reject without side effect]
    P -- Yes --> R[DB transaction locks token, request, resource]
    R --> S[Recheck and apply exact mutation]
    S --> T[Consume token + audit/outbox atomic]
~~~

- **PEP:** Chặn ở API tạo request, approve, issue token và execute; backend đích phải xác minh trước ghi dữ liệu.
- **PDP:** Quyết định `request`, `approve` và `execute` **khác nhau**, không dùng một permission cho cả ba.
- **PIP:** Session actor, reviewer grant, target membership, resource status/version, approval decision records, revoke/expiry và purpose.
- **PAP:** Role permissions, approval quorum, SoD, TTL, trusted issuer/audience, exception rules và policy revisions.
- **Repository/DB:** Khóa, guarded mutation, consume-once, audit/outbox bảo đảm kết quả giao dịch.

Một gateway hoặc frontend kiểm được nút Approve không đủ. Nếu direct API hoặc worker gọi backend, PEP tại điểm **thực sự thay đổi role** vẫn phải hoạt động.

## 17. Thiết kế schema lưu yêu cầu, quyết định và token

Ví dụ PostgreSQL tối giản, với ID ở dạng `text` chỉ để bài học dễ đọc. Production nên dùng dạng ID/domain phù hợp, constraints và indexes được thiết kế theo workload.

~~~sql
CREATE TABLE approval_requests (
  id text PRIMARY KEY,
  tenant_id text NOT NULL,
  action text NOT NULL,
  target_user_id text NOT NULL,
  target_role text NOT NULL,
  request_fingerprint text NOT NULL,
  expected_membership_version bigint NOT NULL,
  requested_by text NOT NULL,
  policy_version text NOT NULL,
  status text NOT NULL CHECK (status IN (
    'PENDING','APPROVED','REJECTED','CANCELLED',
    'REVOKED','EXPIRED','EXECUTED','CONFLICT'
  )),
  created_at timestamptz NOT NULL DEFAULT now(),
  approved_at timestamptz,
  expires_at timestamptz NOT NULL,
  executed_at timestamptz
);

CREATE TABLE approval_decisions (
  id text PRIMARY KEY,
  request_id text NOT NULL REFERENCES approval_requests(id),
  approver_id text NOT NULL,
  decision text NOT NULL CHECK (decision IN ('APPROVE','REJECT')),
  request_fingerprint text NOT NULL,
  policy_version text NOT NULL,
  assurance_level text NOT NULL,
  decided_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (request_id, approver_id)
);

CREATE TABLE approval_tokens (
  id text PRIMARY KEY,
  request_id text NOT NULL REFERENCES approval_requests(id),
  token_digest text NOT NULL UNIQUE,
  token_key_version integer NOT NULL,
  audience text NOT NULL,
  bound_executor_id text,
  request_fingerprint text NOT NULL,
  status text NOT NULL CHECK (status IN (
    'ISSUED','CONSUMED','REVOKED','EXPIRED'
  )),
  not_before timestamptz NOT NULL,
  expires_at timestamptz NOT NULL,
  consumed_at timestamptz,
  issued_at timestamptz NOT NULL DEFAULT now(),
  CHECK (expires_at > not_before)
);

CREATE TABLE tenant_memberships (
  tenant_id text NOT NULL,
  user_id text NOT NULL,
  status text NOT NULL CHECK (
    status IN ('ACTIVE','SUSPENDED','REMOVED')
  ),
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE tenant_role_grants (
  tenant_id text NOT NULL,
  user_id text NOT NULL,
  role text NOT NULL,
  granted_by text NOT NULL,
  request_id text NOT NULL REFERENCES approval_requests(id),
  granted_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, user_id, role)
);
~~~

Cần bổ sung trong production:

- Tenant-scoped constraints/foreign keys và row/role policies phù hợp.
- Các decision/quorum metadata và policy revision tin cậy.
- Unique issuance rule (ví dụ chỉ **một token active** trên mỗi request theo policy), tránh cấp nhiều token dùng cùng approval.
- Index trạng thái/expiry phục vụ cleanup, cơ chế retention và không cho reuse digest.
- Phân quyền DB: app runtime chỉ được gọi các transition/procedures cần thiết, không sửa `approval_decisions` tùy ý.
- Auditable workflow transitions, không cho user tự update `status='APPROVED'`.
- Signed token `jti` registry hoặc opaque token digest cùng semantics.
- Với một số operation, artifact là record có scope nhiều resources; thiết kế khác tương ứng, không dùng một token nhiều mutation nếu policy yêu cầu one-time per mutation.

### Không xem `approval_request.id` là secret

`ar42` là identifier để hiển thị/truy vấn; mỗi `GET /approval-requests/ar42` vẫn phải kiểm actor/tenant/quyền xem. `approval_tokens.token_digest` là secret verifier lookup, cần bảo vệ DB/query/logs.

## 18. Các API và permissions riêng cho từng bước

Gợi ý HTTP contract:

~~~http
POST /api/tenants/t1/approval-requests
Authorization: Bearer <user-token>
Content-Type: application/json

{
  "action": "tenant.role.grant",
  "targetUserId": "u30",
  "role": "billing_admin",
  "expectedMembershipVersion": 7
}
~~~

Sau request hợp lệ:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"requestId":"ar42","status":"PENDING"}
~~~

Approver gọi:

~~~http
POST /api/tenants/t1/approval-requests/ar42/approve
Authorization: Bearer <approver-token>
Content-Type: application/json

{"decision":"APPROVE","expectedFingerprint":"sha256:..."}
~~~

Server **không tin `approvedBy` từ body**; authenticated approver identity lấy từ session/token đã verify. `expectedFingerprint` chỉ giúp chống stale UI, server vẫn so sánh với fingerprint của request đã lưu và quyết định từ user thực.

Executor gọi:

~~~http
POST /api/tenants/t1/role-grants
Authorization: Bearer <executor-token>
Content-Type: application/json
Idempotency-Key: exec-role-grant-ar42

{
  "targetUserId": "u30",
  "role": "billing_admin",
  "expectedMembershipVersion": 7,
  "approvalToken": "<opaque-proof>"
}
~~~

Server tự xác định action từ route `tenant.role.grant`, tenant scope từ authenticated executor/DB và command đã được validate. Chứng chỉ/token của **executor** khác approval token; **cả hai đều cần được verify**.

### Permissions khác nhau

~~~text
tenant.role.grant.request
tenant.role.grant.approve
tenant.role.grant.execute
tenant.role.grant.viewApprovalStatus
tenant.role.grant.cancelApproval
tenant.role.grant.revokeApproval
~~~

Quyền approve một request không tự cấp quyền execute, và quyền execute không tự cho phép **phát token approval**. Điều này ngăn một API admin quá rộng cho phép người dùng đi vòng workflow.

## 19. TypeScript: trust types và approval records

Các kiểu mô hình hóa để học, không thay validation runtime:

~~~ts
type RoleGrantAction = "tenant.role.grant";
type RoleName = "billing_admin";

type Actor = {
  id: string;
  active: boolean;
  tenantId: string;
  sessionId: string;
  roles: readonly string[];
};

type VerifiedExecutionContext = {
  actor: Actor;                       // Từ authentication.
  canExecuteRoleGrant: boolean;       // Từ PDP/PIP.
  strongSession: boolean;             // Verified step-up.
  tenantMember: boolean;              // Current tenant membership.
  targetEligible: boolean;            // Trusted target record.
  currentPolicyVersion: string;       // PAP revision.
  nowMs: number;                      // Server clock.
};

type ApprovalRequest = {
  id: string;
  tenantId: string;
  action: RoleGrantAction;
  targetUserId: string;
  targetRole: RoleName;
  requestedBy: string;
  expectedMembershipVersion: number;
  fingerprint: string;
  policyVersion: string;
  status: "APPROVED" | "EXECUTED" | "REVOKED" |
          "CONFLICT" | "PENDING" | "EXPIRED";
  expiresAtMs: number;
};

type TokenRecord = {
  id: string;
  requestId: string;
  fingerprint: string;
  audience: "tenant-iam-api";
  boundExecutorId: string | null;
  status: "ISSUED" | "CONSUMED" | "REVOKED" | "EXPIRED";
  notBeforeMs: number;
  expiresAtMs: number;
};

type RoleGrantCommand = {
  tenantId: string;
  targetUserId: string;
  role: RoleName;
  expectedMembershipVersion: number;
};

type AuthorizationDecision =
  | { effect: "PERMIT"; reason: string }
  | { effect: "DENY"; reason: string };

function permitted(reason: string): AuthorizationDecision {
  return { effect: "PERMIT", reason };
}
function denied(reason: string): AuthorizationDecision {
  return { effect: "DENY", reason };
}
~~~

**Đầu vào được tin cậy:** TokenRecord/ApprovalRequest được tải từ DB authority dưới role hợp lệ, không phải toàn bộ JSON do client gửi. `canExecuteRoleGrant`, `tenantMember`, `targetEligible` và `strongSession` phải tính cho đúng **actor, tenant, target, action, thời điểm**. Các Boolean này chỉ giúp mô tả PDP, không được lấy từ request body.

## 20. TypeScript: quyết định sử dụng approval token

~~~ts
const POLICY_VERSION = "role-grant-v4";

function decideRoleGrantExecution(
  command: RoleGrantCommand,
  request: ApprovalRequest | null,
  token: TokenRecord | null,
  ctx: VerifiedExecutionContext,
  commandFingerprint: string
): AuthorizationDecision {
  if (!ctx.actor.active ||
      !ctx.tenantMember ||
      !ctx.canExecuteRoleGrant ||
      !ctx.strongSession) {
    return denied("EXECUTOR_NOT_AUTHORIZED");
  }

  if (!request || !token ||
      request.status !== "APPROVED" ||
      token.status !== "ISSUED" ||
      token.requestId !== request.id) {
    return denied("APPROVAL_NOT_ACTIVE");
  }

  if (request.action !== "tenant.role.grant" ||
      request.tenantId !== command.tenantId ||
      request.targetUserId !== command.targetUserId ||
      request.targetRole !== command.role ||
      request.expectedMembershipVersion !==
        command.expectedMembershipVersion) {
    return denied("COMMAND_MISMATCH");
  }

  if (ctx.actor.tenantId !== command.tenantId ||
      !ctx.targetEligible ||
      !Number.isFinite(ctx.nowMs) ||
      ctx.nowMs < token.notBeforeMs ||
      ctx.nowMs >= token.expiresAtMs ||
      ctx.nowMs >= request.expiresAtMs) {
    return denied("SCOPE_OR_TIME_DENIED");
  }

  if (request.fingerprint !== commandFingerprint ||
      token.fingerprint !== commandFingerprint ||
      token.audience !== "tenant-iam-api" ||
      (token.boundExecutorId !== null &&
       token.boundExecutorId !== ctx.actor.id)) {
    return denied("PROOF_BINDING_MISMATCH");
  }

  if (request.policyVersion !== POLICY_VERSION ||
      ctx.currentPolicyVersion !== POLICY_VERSION) {
    return denied("POLICY_REVALIDATION_REQUIRED");
  }

  return permitted("APPROVED_ACTION_MAY_EXECUTE");
}
~~~

Đây là **PDP thuần**; nó không khóa DB hay consume token. Những điều kiện trong request record phải được load nhất quán, reviewer/quorum/SoD đã được bảo vệ ở bước approve và **rechecked tại execute nếu policy yêu cầu**.

Một attacker có thể gửi đúng token nhưng sai role, target, tenant, resource version, executor identity hoặc action: tất cả phải DENY.

### Không biến approval thành permission tự động

~~~ts
// SAI: chỉ kiểm token có trong database.
if (await db.approvalToken.exists(approvalToken)) {
  await grantRole(body.targetUserId, body.role);
}
~~~

`exists=true` chưa kiểm expiry, consumed, revoked, actor, target, tenant, current state, fingerprint hoặc exact action. **Token validation là một phép hội nhiều điều kiện**, không phải một Boolean lookup.

## 21. Unit tests cho policy redemption

~~~ts
const now = 1_800_000_000_000;

const command: RoleGrantCommand = {
  tenantId: "t1",
  targetUserId: "u30",
  role: "billing_admin",
  expectedMembershipVersion: 7
};
const hash = "sha256:approved-command";

const request: ApprovalRequest = {
  id: "ar42",
  tenantId: "t1",
  action: "tenant.role.grant",
  targetUserId: "u30",
  targetRole: "billing_admin",
  requestedBy: "u17",
  expectedMembershipVersion: 7,
  fingerprint: hash,
  policyVersion: POLICY_VERSION,
  status: "APPROVED",
  expiresAtMs: now + 900_000
};

const token: TokenRecord = {
  id: "at42", requestId: "ar42",
  fingerprint: hash,
  audience: "tenant-iam-api",
  boundExecutorId: "u20",
  status: "ISSUED",
  notBeforeMs: now - 5000,
  expiresAtMs: now + 300_000
};

const ctx: VerifiedExecutionContext = {
  actor: {
    id: "u20", active: true, tenantId: "t1",
    sessionId: "sess20", roles: ["role_executor"]
  },
  canExecuteRoleGrant: true,
  strongSession: true,
  tenantMember: true,
  targetEligible: true,
  currentPolicyVersion: POLICY_VERSION,
  nowMs: now
};

expect(decideRoleGrantExecution(
  command, request, token, ctx, hash
).effect).toBe("PERMIT");

expect(decideRoleGrantExecution(
  { ...command, tenantId: "t2" },
  request, token, ctx, hash
).effect).toBe("DENY");

expect(decideRoleGrantExecution(
  command, request,
  { ...token, status: "CONSUMED" }, ctx, hash
).effect).toBe("DENY");

expect(decideRoleGrantExecution(
  command, request, token,
  { ...ctx, actor: { ...ctx.actor, id: "u17" } },
  hash
).effect).toBe("DENY");

expect(decideRoleGrantExecution(
  command, request, token, ctx, "sha256:tampered"
).effect).toBe("DENY");

expect(decideRoleGrantExecution(
  command, request, token,
  { ...ctx, nowMs: token.expiresAtMs }, hash
).effect).toBe("DENY");
~~~

Các tests này kiểm phép quyết định, **chưa chứng minh** one-time use, race và transaction. Phải có integration tests qua DB/HTTP với concurrent redemption và rollback.

## 22. Vì sao check-then-write không bảo đảm dùng một lần?

Một cách triển khai sai:

~~~ts
// SAI: Hai requests song song có thể cùng thấy ISSUED.
const token = await db.getApprovalToken(rawToken);
if (token.status !== "ISSUED") throw new Error("Denied");

await grantRole("t1", "u30", "billing_admin");
await db.updateTokenStatus(token.id, "CONSUMED");
~~~

Race:

~~~text
Request A                  Request B
---------                  ---------
READ status=ISSUED         READ status=ISSUED
PERMIT                     PERMIT
GRANT role                 GRANT role
SET status=CONSUMED        SET status=CONSUMED
~~~

Không có lock/atomic compare-and-swap, cả hai request có thể thực thi side effect. Với refund, hậu quả có thể là hoàn tiền hai lần.

**One-time use phải được enforce ở cùng transactional boundary với side effect**, không chỉ bằng `jti`, short TTL, JWT signature hay idempotency key.

Một giao dịch đúng cần:

1. Xác thực executor và phân quyền action trước side effect.
2. Tính token digest từ raw token và lookup registry.
3. **Lock token record**, approval record và target resource theo thứ tự nhất quán.
4. Verify ISSUED, APPROVED, expiry, audience, action, tenant, target, fingerprint, executor và quorum.
5. Check target state/version, reviewer/SoD/revoke/policy context.
6. Apply **chỉ đúng mutation đã duyệt**.
7. Consume token và chuyển approval sang EXECUTED.
8. Ghi audit/outbox transactionally nếu cùng DB.
9. COMMIT khi mọi bước đạt; nếu không thì ROLLBACK toàn bộ.

Một phần policy có thể đánh giá trước transaction để giảm thời gian giữ lock, nhưng phải có **guard/recheck** thích hợp trước commit, đặc biệt với resource state và permission revision.

## 23. PostgreSQL: lookup và khóa token/approval/resource

Giả sử request đã được authenticate và endpoint tính `tokenDigest` từ raw token một cách an toàn:

~~~sql
BEGIN;

-- $1 = HMAC digest của raw approval token.
SELECT id, request_id, token_digest, audience,
       bound_executor_id, request_fingerprint,
       status, not_before, expires_at
FROM approval_tokens
WHERE token_digest = $1
FOR UPDATE;
-- Nếu không có row: DENY + ROLLBACK.

-- $2 = request ID từ token row đã xác thực.
SELECT id, tenant_id, action, target_user_id,
       target_role, request_fingerprint, requested_by,
       expected_membership_version, policy_version,
       status, expires_at
FROM approval_requests
WHERE id = $2
FOR UPDATE;
-- Nếu missing hoặc state không là APPROVED: ROLLBACK.

-- $3 = trusted tenant, $4 = target ID từ request record.
SELECT tenant_id, user_id, status, version
FROM tenant_memberships
WHERE tenant_id = $3 AND user_id = $4
FOR UPDATE;

-- Sau khi kiểm policy, dùng guarded role grant,
-- consume token và update request status trong transaction.
~~~

**Lock ordering phải nhất quán giữa execute, revoke, cancel, reissue và admin change flows**. Ví dụ trên khóa token → approval → membership. Nếu một endpoint revoke làm ngược lại, có thể dẫn đến deadlock; thiết kế cùng thứ tự hoặc có retry safe/idempotent.

**Không có transaction SQL nào tự khóa authorization facts tại service khác.** Nếu reviewer grants, tenant membership hoặc PAP nằm ở hệ thống riêng, cần consistency/revision contract, snapshot được chứng minh, remote decision với validity window và phối hợp phù hợp. Không tuyên bố đã hết TOCTOU chỉ nhờ `FOR UPDATE`.

## 24. PostgreSQL: guarded role grant + consume trong một transaction

Sau khi đã lock và tái kiểm toàn bộ conditions, ứng dụng chỉ dùng **server-approved values**:

~~~sql
-- $3 = tenantId, $4 = targetUserId,
-- $5 = expectedMembershipVersion.
UPDATE tenant_memberships
SET version = version + 1
WHERE tenant_id = $3
  AND user_id = $4
  AND status = 'ACTIVE'
  AND version = $5
RETURNING tenant_id, user_id, version;
-- Nếu 0 rows => ROLLBACK (stale/change conflict).

-- $6 = authenticated executorId
-- $7 = approvalRequestId
-- $8 = "billing_admin" lấy từ approved request record.
INSERT INTO tenant_role_grants (
  tenant_id, user_id, role, granted_by, request_id
)
VALUES ($3, $4, $8, $6, $7)
ON CONFLICT DO NOTHING
RETURNING tenant_id, user_id, role;
-- Nếu 0 rows => xử lý conflict/idempotent outcome
-- theo contract; không tiếp tục commit một role grant giả.

-- $9 = token ID đã khóa.
UPDATE approval_tokens
SET status = 'CONSUMED',
    consumed_at = clock_timestamp()
WHERE id = $9
  AND status = 'ISSUED'
  AND not_before <= clock_timestamp()
  AND expires_at > clock_timestamp()
RETURNING id;
-- Nếu 0 rows => ROLLBACK toàn bộ.

UPDATE approval_requests
SET status = 'EXECUTED',
    executed_at = clock_timestamp()
WHERE id = $7
  AND status = 'APPROVED'
  AND expires_at > clock_timestamp()
RETURNING id;
-- Nếu 0 rows => ROLLBACK.

-- Ghi audit/outbox theo kết quả thực trong transaction.
COMMIT;
~~~

Các SQL statements này **là mẫu nghiệp vụ ghép bằng transaction**, không phải script tự chạy với placeholders `$1...$9`. Ứng dụng phải kiểm row count/`RETURNING` từng bước và ROLLBACK nếu có bước không đạt, trước khi báo APPLIED.

**Bắt buộc kiểm trước hoặc trong giao dịch:** Scope/actor/SoD/quorum, exact action/tenant/resource/role/fingerprint, audience, current policy, consent/approval eligibility. Chỉ chạy SQL trên mà không có PDP vẫn chưa an toàn.

### Chống tiêu thụ sai thời điểm

- Nếu consume token **commit trước** mutation, token có thể mất nhưng role chưa được cấp.
- Nếu mutation **commit trước** consume, retry có thể cấp role hoặc gây side effect lần hai.
- Nếu token được consume nhưng transaction rollback, trạng thái token cũng phải rollback.
- Nếu DB commit thành công nhưng response timeout, dùng idempotency record để trả kết quả, không redeem lần nữa.

Đối với stateful DB role grant, cùng một database transaction có thể bao phủ mutation/consume/outbox. Với payment gateway hay secret manager ngoài DB, cần thiết kế distributed workflow riêng.

## 25. TypeScript: một endpoint redeem với giao dịch

Pseudocode minh họa liên kết PEP, PDP và repository:

~~~ts
async function redeemRoleGrant(
  authenticatedExecutor: Actor,
  rawApprovalToken: string,
  command: RoleGrantCommand,
  idempotencyKey: string
): Promise<{ outcome: "APPLIED" }> {
  // Trước transaction: validate DTO, executor session,
  // CSRF nếu dùng cookie, rate limits, action và tenant.
  const fingerprint = hashSha256(canonicalRoleGrant(command));

  return db.transaction(async (tx) => {
    // Token registry có thể lưu nhiều HMAC key versions.
    const token = await tx.tokens.findByOpaqueTokenForUpdate(
      rawApprovalToken, approvalKeyRing
    );
    if (!token) throw new AuthorizationDenied();

    const request = await tx.requests.findByIdForUpdate(
      token.requestId
    );
    if (!request) throw new AuthorizationDenied();

    const target = await tx.memberships.findForUpdate(
      request.tenantId, request.targetUserId
    );
    if (!target) throw new ResourceConflict();

    // Tất cả facts phải có provenance đáng tin, ràng đúng
    // actor/tenant/request/target và revision.
    const ctx = await loadVerifiedExecutionContext({
      tx,
      actor: authenticatedExecutor,
      request,
      target
    });

    const decision = decideRoleGrantExecution(
      command, request, token, ctx, fingerprint
    );
    if (decision.effect !== "PERMIT") {
      throw new AuthorizationDenied();
    }

    if (target.version !== request.expectedMembershipVersion ||
        target.status !== "ACTIVE") {
      throw new ResourceConflict();
    }

    const added = await tx.roleGrants.insertExactApprovedRole({
      tenantId: request.tenantId,
      userId: request.targetUserId,
      role: request.targetRole,
      approvedRequestId: request.id,
      executorId: authenticatedExecutor.id
    });
    if (added !== 1) throw new ResourceConflict();

    const bumped = await tx.memberships.bumpVersionIfExpected(
      target.tenantId, target.userId, target.version
    );
    if (bumped !== 1) throw new ResourceConflict();

    const consumed = await tx.tokens.consumeIfIssuedAndFresh(
      token.id, ctx.nowMs
    );
    const executed = await tx.requests.markExecutedIfApproved(
      request.id, ctx.nowMs
    );
    if (consumed !== 1 || executed !== 1) {
      throw new AuthorizationDenied();
    }

    await tx.outbox.record({
      eventType: "role_grant.applied",
      requestId: request.id,
      tokenId: token.id,
      executorId: authenticatedExecutor.id,
      tenantId: request.tenantId,
      idempotencyKey
    });

    return { outcome: "APPLIED" };
  });
}
~~~

**Pseudocode về contract:** `findByOpaqueTokenForUpdate` cần thực hiện keyed digest lookup đúng key version; repository có transaction connection thống nhất. Error/abort phải rollback. `ctx.nowMs` từ trusted clock có thể cần recheck sát commit; `PERMIT` từ remote PDP phải có consistency phù hợp và không được sử dụng quá hạn.

`APPLIED` chỉ được trả sau transaction commit. Nếu HTTP request bị timeout sau commit, query idempotent outcome theo executor/tenant/fingerprint, **không gọi lại mutation với token CONSUMED**.

## 26. One-time use khác idempotency

Một client nhấn Apply hai lần hoặc retry khi mạng lỗi. Cần tách:

| Cơ chế | Mục tiêu | Điều không bảo đảm |
|---|---|---|
| One-time approval token | Một proof không cho phép hai executions | Không tự xác minh người thực thi |
| Idempotency key | Retry cùng command không tạo side effect lặp | Không phải authorization grant |
| Resource version | Ngăn ghi stale object | Không chứng minh approver đã duyệt |
| Transaction + locks | Đồng bộ token consume và mutation | Không khóa quyền ở service khác |
| Outbox | Phát event sau commit đáng tin | Không thay permission của consumers |

Một idempotency key cần bind:

~~~text
authenticated executor / service principal
tenant ID
business action
canonical command fingerprint
approval request ID và token ID
idempotency key
previously committed outcome
~~~

Nếu cùng key nhưng actor, tenant, target hoặc payload khác, không cho đọc kết quả cũ hay coi là một request hợp lệ.

### Hai requests chạy cùng lúc

~~~text
Transaction A locks token at42.
Transaction B waits for same token.
A validates, grants role, consumes token, COMMIT.
B resumes, sees CONSUMED -> DENY
  hoặc lấy recorded idempotent result nếu same actor/command.
~~~

Không “hồi sinh” token chỉ để request B không bị lỗi UI. Một token raw bị đánh cắp không thể trở thành quyền bằng cách gửi cùng idempotency key.

## 27. Thu hồi, hết hạn và thay đổi policy

Một approval có thể mất hiệu lực khi:

- Requester hủy request trước execute.
- Reviewer rút lại decision hoặc quorum không còn hợp lệ theo policy.
- Token bị nghi ngờ lộ, issuer/key bị compromise.
- Target user bị removed/suspended hoặc đổi tenant.
- Resource version/state khác lúc duyệt.
- Executor bị revoke role/tenant membership hoặc session assurance hết hạn.
- PAP thay policy từ `role-grant-v4` sang phiên bản không còn chấp nhận proof cũ.
- Token đã được consume hoặc hết hạn.

Ở API execute, phải kiểm current state/permission và **trạng thái revocation trong registry**. Signed token còn signature hợp lệ không có nghĩa vẫn được phép.

### Revocation và cache

Một cache `approval:ar42=APPROVED` sống 30 phút có thể làm token bị revoke vẫn được áp dụng. Hãy dùng state/revision có invalidation hoặc lookup gần commit, nhất là privileged grants. Không hứa revoke “ngay lập tức” nếu caches, queue, replicas hay worker vẫn có thể dùng bản cũ; đặt SLA có thể kiểm thử và ưu tiên fail closed.

### Reissue token

Nếu token hết hạn mà action chưa thực thi, việc cấp token mới phải có rule:

1. Approval record vẫn hợp lệ, không revoked/expired.
2. Command fingerprint, tenant, target, role và version còn khớp.
3. Reviewer/quorum/assurance còn đủ theo semantics.
4. Token cũ bị revoke/expire theo single-active-proof rule.
5. Mint token mới với TTL hẹp và audit reason, không client tự gia hạn.
6. Nếu resource thay đổi đáng kể, **bắt buộc request/reapproval mới**.

## 28. Async worker và service-to-service execution

Một workflow có thể không apply ngay:

~~~text
Human requester -> approval-service: request
Human reviewer  -> approval-service: approve
approval-service -> queue: apply approved role grant
iam-worker      -> tenant-iam-api: execute
~~~

**Không để queue message trở thành approval token giả**:

~~~json
{
  "jobId": "job42",
  "approvalRequestId": "ar42",
  "tenantId": "t1",
  "action": "tenant.role.grant",
  "targetUserId": "u30",
  "role": "billing_admin",
  "producerService": "approval-service"
}
~~~

Đây chỉ là message minh họa; worker phải xác minh producer/job provenance và được cấp một authorization artifact có đúng scope hoặc lookup approval record tin cậy. Trường `producerService` do client điền không tạo identity.

### Quyền của worker khác quyền user

- Worker có workload identity riêng.
- Target API xác minh worker mTLS/token audience và exact `tenant.role.grant.execute`.
- Human approval phải nằm trong server authority/quorum record, không chỉ message payload.
- Tenant, target, role, version lấy từ trusted request record, không tin message override.
- Token/approval còn hiệu lực khi worker thực sự apply theo execution policy.
- Queue retry có thể xử lý idempotently, không dùng một approval để mutate nhiều lần.
- Sau revoke, dead-letter/retry queue không được “hồi sinh” quyền.

### Token có thể hết hạn trước khi worker chạy

Nếu queue latency lâu hơn TTL 5 phút, không tạo bản copy raw bearer token dài hạn trong message để “chắc ăn”. Có thể dùng approval record + short-lived execution grant được cấp tại thời điểm worker bắt đầu theo policy; hoặc committed authorization artifact có semantics/TTL rõ. Không tự nới token lifetime theo thời gian queue.

## 29. Side effects ở hệ thống ngoài PostgreSQL

Role grant trong cùng DB có thể commit cùng tiêu thụ token. Nhưng các thao tác như:

- Refund qua payment gateway.
- Xóa tài nguyên ở cloud provider.
- Rotate key trong external KMS.
- Xuất dữ liệu ra object storage.
- Gửi email/notification hoặc cập nhật ReBAC graph từ xa.

**không nằm tự động trong PostgreSQL transaction**.

### Mô hình operation state

~~~text
APPROVED
  -> EXECUTION_RESERVED (proof consumed/claimed atomically)
  -> EXTERNAL_REQUEST_SENT
  -> VERIFIED_SUCCESS / VERIFIED_FAILURE / UNKNOWN
  -> COMPLETED hoặc COMPENSATION_REQUIRED
~~~

Với external action, cần chọn một **commit/claim point** có durable state, idempotency key gắn approval/action/fingerprint, request có provenance, reconciliation khi network timeout và kiểm được outcome trước khi retry. Không gọi refund hai lần chỉ vì trạng thái đầu tiên là `UNKNOWN`.

**Không hứa exactly-once end-to-end nếu external provider không hỗ trợ hoặc hệ thống chưa có protocol bảo đảm.** Một approval token phải được tiêu thụ để **không mở thêm quyền tái thực thi**, còn workflow/saga/outbox đảm nhận việc tiếp tục/khôi phục an toàn khi operation đang dở.

## 30. Least privilege, lỗi policy và blast radius

Kể cả approval token hợp lệ, hành động vẫn cần:

- Action/function permission của executor hoặc service.
- Tenant membership, object-level grant/ACL, eligible target.
- Field-level authorization với các trường thay đổi.
- Resource state và role/version constraints.
- SoD/step-up/approval quorum theo chính sách rủi ro.
- Rate limit, quota, cảnh báo số lần approve/redeem thất bại.
- Giới hạn phạm vi token theo một resource/mutation và TTL ngắn.
- Audit và phát hiện bất thường trên issuer/reviewer/executor.

Nếu PDP/PIP/token registry không có dữ kiện hoặc timeout, **DENY/ERROR/RETRYABLE** theo contract, không tự dùng cached PERMIT hoặc `isAdmin=true` để bypass.

Một token bị lộ nhưng ràng `executor=u20` và `aud=tenant-iam-api` có blast radius thấp hơn token wildcard. Tuy nhiên account u20 bị xâm nhập vẫn có thể lợi dụng nó; cần session assurance, revoke, monitoring và one-time state.

## 31. Audit: decision, token lifecycle và enforcement outcome

Một approval workflow có ít nhất ba loại quyết định:

1. **Requester authorization:** Có được tạo yêu cầu này?
2. **Reviewer authorization/approval:** Ai được duyệt nội dung này, bằng assurance nào?
3. **Executor authorization/enforcement:** Ai được thực thi, token nào được kiểm, dữ liệu đã commit hay chưa?

Không nên chỉ log “Approved” mà không biết approval được dùng để làm gì.

### Audit event cho approval decision

~~~json
{
  "eventType": "approval.decision",
  "requestId": "ar42",
  "tenantId": "t1",
  "requestedBy": "u17",
  "reviewedBy": "u18",
  "action": "tenant.role.grant",
  "resourceType": "tenant_member",
  "resourceId": "u30",
  "requestFingerprint": "sha256:example-only",
  "decision": "APPROVE",
  "policyVersion": "role-grant-v4",
  "assurance": "phishing_resistant_mfa",
  "outcome": "APPROVAL_RECORDED"
}
~~~

### Audit event khi redemption

~~~json
{
  "eventType": "approval.redeemed",
  "requestId": "ar42",
  "tokenId": "at42",
  "tenantId": "t1",
  "actorId": "u20",
  "action": "tenant.role.grant",
  "targetUserId": "u30",
  "targetRole": "billing_admin",
  "authorizationDecision": "PERMIT",
  "enforcementOutcome": "APPLIED",
  "affectedRoleGrants": 1,
  "policyVersion": "role-grant-v4",
  "requestIdempotencyKeyHash": "example-only",
  "traceId": "trace42"
}
~~~

Nếu PDP PERMIT nhưng target version đổi hoặc transaction rollback:

~~~json
{
  "eventType": "approval.redemption_failed",
  "requestId": "ar42",
  "tokenId": "at42",
  "authorizationDecision": "PERMIT",
  "enforcementOutcome": "CONFLICT",
  "affectedRoleGrants": 0,
  "reasonCode": "TARGET_VERSION_CHANGED"
}
~~~

**Không ghi `APPLIED` khi chỉ xác minh token thành công.** `PERMIT` không đồng nghĩa side effect đã commit; với external payment còn có `PENDING/UNKNOWN` và reconciliation.

### Những gì không nên log

- Raw approval token, bearer access token, session cookie, secret/OTP.
- Full request body chứa thông tin thanh toán/PII nhạy cảm không cần thiết.
- Private signing keys/HMAC key hoặc raw token digest nếu có thể bị lạm dụng.
- Reviewer device/session secrets hay dữ liệu bên ngoài cần thiết tối thiểu.
- Tài nguyên thuộc tenant khác trong error message hoặc query trace không được bảo vệ.

Log có actor IDs, role, request fingerprint và token ID cũng là thông tin nhạy cảm theo tenant; cần quyền đọc audit riêng, retention, integrity và monitoring.

### Monitoring và điều tra

Những dấu hiệu đáng cảnh báo:

- Một executor liên tục thử token sai/đã consume/ngoài tenant.
- Nhiều token mint từ cùng approval khi policy chỉ cho một active token.
- Một requester tự approve hoặc hai approvals từ cùng actor với hai roles.
- Token có `aud` sai hoặc request fingerprint mismatch.
- Chứng chỉ/service identity của issuer bất thường.
- Quorum bị thay đổi, reviewer role bị revoke gần thời điểm execute.
- Lượng role grants, refunds hoặc exports tăng đột biến.
- Redemption thành công nhưng downstream outcome UNKNOWN kéo dài.
- Policy engine không sẵn sàng dẫn tới fallback suspicious.
- Thời gian giữa issue và redeem khác thường, requests từ IP/device rủi ro.

## 32. Kịch bản tấn công và phòng vệ

### A. Client tự khai approved=true

~~~json
{"targetUserId":"u30","role":"billing_admin","approved":true}
~~~

**Lỗi:** Backend tin field client, không kiểm approval record.  
**Phòng vệ:** Ignore/reject unsupported fields, lookup approved request + proof, thực thi server-side PDP.

### B. Token role thấp dùng cho role cao

Token đã approve `role=billing_admin` nhưng client đổi thành `role=owner`. **Phòng vệ:** Fingerprint trên canonical action, role validation, exact parameter comparison và guarded DB write.

### C. Dùng token t1 để grant role t2

Attacker đổi URL `/tenants/t2` trong khi token có `tenant=t1`. **Phòng vệ:** Verify actor tenant, token/request tenant, resource tenant và data-layer scope khớp nhau.

### D. Tự duyệt bằng impersonation

Requester `u17` dùng support impersonation như reviewer `u18`. **Phòng vệ:** Giữ cả authenticated actor thật và effective user; SoD/quorum kiểm true human identity và support mode restrictions.

### E. Phê duyệt với màn hình cũ

Reviewer duyệt request v1. Requester đổi target/amount/role v2 sau đó executor dùng proof v1. **Phòng vệ:** Immutable request/fingerprint, expectedVersion, stale UI detection và reapproval khi đổi nội dung.

### F. Replay token do hai request song song

Hai requests cùng đọc `ISSUED` rồi thực thi hai lần. **Phòng vệ:** Row locks/conditional consume và mutation cùng transaction, unique constraints, idempotency.

### G. Email link bị quét thành approval

Scanner tự mở GET link và server ghi APPROVED. **Phòng vệ:** GET chỉ đọc, reviewer authenticate + POST explicit decision + CSRF + MFA/SoD.

### H. Ký token nhưng không lưu consume state

Server chỉ verify JWT signature và expiry, cho phép replay trong 5 phút. **Phòng vệ:** Registry `jti`/digest, atomic consume và server-side revoke.

### I. Token bị đánh cắp qua URL/log

Raw approval token nằm trong access log; người khác dùng ngay trước executor. **Phòng vệ:** Không gửi token qua query URL, redact logs, bound executor/audience/session, TTL ngắn và one-time registry.

### J. Quorum đếm trùng một người

Reviewer `u18` giữ cả security và tenant-owner roles, backend đếm hai phê duyệt. **Phòng vệ:** Distinct human identities, role independence và policy review.

### K. Token đúng nhưng target thay đổi

Membership version `u30` tăng từ 7 lên 8, approval dựa trên trạng thái cũ. **Phòng vệ:** Check expectedVersion, conditional update, CONFLICT/reapproval.

### L. Dùng approval cũ sau revoke

Quyền reviewer hoặc token bị revoke nhưng cache APPROVED còn sống. **Phòng vệ:** Registry/current policy/revision checks, invalidation và fail closed gần commit.

### M. Worker giả tạo job có approvalId

Một queue message chứa `approvalRequestId=ar42` nhưng do producer không được tin cậy gửi; worker dùng root credential để grant role. **Phòng vệ:** Trusted producer, workload identity, job provenance, action/resource binding và target PEP.

### N. Approval token đổi sang access token

API execute chấp nhận bất kỳ JWT signed bởi issuer, không kiểm `aud`/`token_use`; attacker gửi user access token. **Phòng vệ:** Strict token type/audience, không dùng generic “valid signature ⇒ allow”.

### O. Thất bại bên payment provider nhưng token đã consumed

Service gửi refund rồi timeout, client retry bằng proof cũ; nếu tạo refund mới sẽ nhân đôi. **Phòng vệ:** Durable execution state, provider idempotency, reconcile UNKNOWN, không mint token thay thế để retry mù quáng.

### P. Brute-force hoặc existence oracle

API trả “token hợp lệ cho tenant t2 nhưng đã dùng” hoặc “user u30 chưa có role” cho unauthenticated caller. **Phòng vệ:** Authenticate trước, rate limit, generic public errors, constant-time crypto comparison phù hợp và không tiết lộ metadata token/resource ngoài scope.

## 33. Ma trận kiểm thử Approval token

| Trường hợp | Kết quả mong đợi |
|---|---|
| Requester authenticated có exact request permission | Có thể tạo PENDING |
| Requester không có permission | DENY, không tạo approval |
| User chưa authenticated tạo request | DENY |
| Client gửi `approved=true` | Không tạo approval |
| Requester tự approve | DENY |
| Approver inactive hoặc thiếu role | DENY |
| Approver có role t1 nhưng duyệt request t2 | DENY |
| Reviewer không có MFA/step-up bắt buộc | Không approve |
| Same human xuất hiện hai lần trong quorum | Không tính hai phiếu |
| Một decision thuộc fingerprint cũ | Không tính quorum cho fingerprint mới |
| Invitation GET tự đánh APPROVED | Không được |
| Invitation link forward cho non-reviewer | Không cho approve |
| Token phát từ request PENDING | DENY |
| Token phát từ REJECTED/CANCELLED | DENY |
| Token phát với thiếu quorum | DENY |
| Raw token entropy thấp hoặc predictable | Security test fail |
| Approval token xuất hiện trong URL/access log | Security test fail |
| Signed proof sai signature/issuer | DENY |
| Signed proof đúng signature nhưng sai audience | DENY |
| Signed proof sai token class | DENY |
| Token hết `exp` hoặc chưa `nbf` | DENY |
| Token bị revoke nhưng chưa hết hạn | DENY |
| Token đã CONSUMED | DENY/recorded-idempotent replay |
| Token wrong tenant t2 | DENY |
| Token wrong target user | DENY |
| Token role khác approved role | DENY |
| Token action khác approved action | DENY |
| Token fingerprint không khớp command | DENY |
| Token bound executor u20 nhưng actor u17 redeem | DENY |
| Executor thiếu `tenant.role.grant.execute` | DENY |
| Executor đúng role nhưng tenant membership inactive | DENY |
| Target member không còn eligible | DENY |
| Target membership version đã đổi | CONFLICT, không role grant |
| Token đúng nhưng role grant policy v5 đổi | Revalidate/reapproval theo policy |
| Token đúng nhưng reviewer/quorum bị revoke | Theo temporal policy, không fail-open |
| Token approve self-grant bị cấm | DENY |
| Token dùng để sửa hai resources | Không được nếu one-mutation |
| Two concurrent redemptions một token | Tối đa một commit |
| Insert role bị conflict | Không consume giả nếu transaction rollback |
| DB UPDATE member trả 0 row | CONFLICT/NOT_APPLIED |
| Consume token thất bại sau insert | Rollback role grant |
| Audit PERMIT nhưng transaction rollback | Không ghi APPLIED |
| HTTP timeout sau successful COMMIT | Idempotent query, không grant lại |
| Retry same key nhưng khác actor/body | Không dùng lại kết quả/quyền |
| Queue worker không có provenance | Fail closed |
| Worker job chạy sau expiry/revoke | Không áp trái quyền |
| Payment provider timeout/unknown outcome | Không refund lặp vô kiểm soát |
| PDP/PIP/token registry timeout | Không fail-open |
| Token status cache stale | Không vượt revoke consistency contract |
| Debug/admin/legacy API bỏ redemption PEP | Test phát hiện |
| Mass assignment `role=owner` qua endpoint grant | DENY |
| Error response token ngoài scope tiết lộ metadata | Không leak |
| Logging raw approval proof | Không chấp nhận |

### Test cạnh tranh ở mức integration

Pseudocode:

~~~ts
it("cùng approval token chỉ commit một role grant", async () => {
  const requestA = redeemAs("u20", "t1", token42, command42);
  const requestB = redeemAs("u20", "t1", token42, command42);

  const results = await Promise.allSettled([
    requestA, requestB
  ]);

  const grants = await db.tenantRoleGrants.findMany({
    where: {
      tenantId: "t1",
      userId: "u30",
      role: "billing_admin",
      requestId: "ar42"
    }
  });

  expect(grants).toHaveLength(1);
  expect(await countCommittedRoleGrantEffects("ar42")).toBe(1);
  expect(await loadTokenStatus("at42")).toBe("CONSUMED");

  // Với idempotency, cả hai HTTP responses có thể thành công
  // theo cách "same committed outcome"; vẫn chỉ có 1 DB effect.
  expect(results).toHaveLength(2);
});
~~~

Trong bài test thật, **khởi tạo state chưa có grant**, dùng DB isolation/runtime roles thật, kiểm rows/outbox/audit, test một request bị hủy/rollback, chạy executor khác tenant và so sánh hành vi với token/key khác. Unit test PDP đơn lẻ không xác minh one-time semantics.

## 34. Bài tập thực hành Approval token

Sử dụng case `ar42`:

~~~text
tenant=t1
requester=u17
approver=u18
executor=u20
target=u30
action=tenant.role.grant
role=billing_admin
expectedMembershipVersion=7
policyVersion=role-grant-v4

request ar42 = APPROVED
token at42 = ISSUED, bound to u20,
  audience=tenant-iam-api, expires in 5 minutes
~~~

Giả định dữ liệu role, membership và approval đang hợp lệ, trừ khi câu hỏi nói khác.

**Câu hỏi:**

1. Approval token có thay thế access token của executor không?
2. Vì sao `approved=true` trong JSON body không đủ?
3. Có quyền request role grant thì tự có quyền approve không?
4. `u17` có được tự duyệt request ar42 không?
5. `u18` có quyền approve t1 thì được duyệt request t2 không?
6. Tại sao phải bind token với `action`?
7. Token approved `billing_admin` có cho cấp `owner` không?
8. Token approved `u30` có cho cấp role cho `u40` không?
9. Vì sao token cần bind tenant dù role name trùng nhau?
10. `request_fingerprint` chứng minh điều gì và không chứng minh điều gì?
11. Client đổi expectedMembershipVersion từ 7 sang 8 thì sao?
12. Token chưa hết hạn nhưng request bị REVOKED thì sao?
13. Token chưa hết hạn nhưng u20 bị mất quyền execute thì sao?
14. Một signed JWT đúng chữ ký có chứng minh chưa được dùng không?
15. `jti` trong JWT có tự chặn replay không?
16. Vì sao cần token registry hoặc trạng thái consume?
17. Nên lưu raw opaque token trong database không?
18. Ngẫu nhiên 256-bit có vai trò gì trong bảo vệ token?
19. Approval invitation link gửi qua email có nên tự approve khi GET không?
20. Nếu link bị forward cho user khác, cần kiểm gì?
21. MFA của reviewer có thay việc hiển thị đúng action/amount/target không?
22. Nếu cần hai reviewer, hai role của cùng một người được đếm hai phiếu không?
23. Nếu requester sửa amount sau approval, dùng proof cũ có được không?
24. Dùng role grant API khác để né PEP là loại lỗi gì?
25. Vì sao `SELECT token.status` rồi `UPDATE token.status` riêng giao dịch là race?
26. Hai request cùng redeem token, kết quả commit tối đa là mấy lần?
27. Nếu role grant commit thành công nhưng HTTP timeout, client phải làm gì?
28. Idempotency key có được dùng như một capability token không?
29. Nếu token CONSUMED mà transaction role grant đã rollback, có đúng không?
30. Nếu DB `UPDATE ... RETURNING` trả 0 rows, audit outcome là gì?
31. Nếu operation là refund qua external gateway, database transaction có bảo đảm exactly-once toàn hệ thống không?
32. Có thể đưa raw approval token vào URL queue message để dễ debug không?
33. Khi policy engine unavailable, có được bỏ qua approval cho admin không?
34. Nếu reviewer bị revoke sau khi duyệt, approval cũ còn hiệu lực không?
35. Nếu token hết hạn do queue chậm, worker có được tự tăng TTL không?
36. Vì sao cần bảo vệ API xem approval status?
37. SoD cần kiểm actor thật hay chỉ effective user khi impersonation?
38. `EXECUTED` nghĩa là PDP PERMIT hay mutation đã commit?
39. Một worker có root service credential và approval ID có tự đủ quyền không?
40. Những field nào phải có trong audit khi một token được redeem?

### Đáp án gợi ý

1. **Không**, executor vẫn cần authenticated identity và business permission.
2. Client tự khai không có provenance từ approver/authorization service.
3. Không, request/approve/execute là permissions độc lập.
4. Không nếu SoD maker–checker bắt buộc.
5. Không, tenant scope của reviewer là điều kiện.
6. Để token không chuyển mục đích sang operation khác.
7. Không, role phải khớp exact approved parameters.
8. Không, resource/target phải khớp.
9. Tenant isolation ngăn dùng bằng chứng t1 tác động t2.
10. Chứng minh command khớp nội dung canonical, không chứng minh quyền actor hiện hành.
11. Fingerprint/version mismatch, DENY hoặc CONFLICT/reapproval.
12. DENY vì approval state không còn active.
13. DENY; token không tự cấp quyền executor.
14. Không, chữ ký chỉ chứng minh issuer/signature integrity.
15. Không, cần registry/consume state.
16. Để kiểm trạng thái REVOKED/CONSUMED và enforce one-time atomic.
17. Nên lưu digest/keyed hash, trả raw token một lần, không log.
18. Ngăn đoán/brute-force token trong threat model hợp lý.
19. Không; GET chỉ hiển thị review, không đổi trạng thái.
20. Authentication, reviewer role, SoD, tenant, assurance và TTL.
21. Không; còn phải review/ràng exact canonical action.
22. Không nếu policy yêu cầu distinct humans.
23. Không; phải reapprove payload/fingerprint thay đổi.
24. Authorization bypass qua entry point khác, có thể là BFLA/BOLA.
25. Hai requests có thể cùng thấy ISSUED trước khi ai đó consume.
26. **Tối đa một mutation commit** với one-time contract.
27. Lấy outcome bằng authenticated idempotency lookup, không redeem lại tùy ý.
28. Không, idempotency chỉ tránh duplicate effects.
29. Không; token consumption và mutation cùng transaction phải rollback nhất quán.
30. NOT_APPLIED/CONFLICT, affectedRows=0, không APPLIED giả.
31. Không; cần durable state, external provider idempotency và reconciliation.
32. Không; raw secrets qua URL/log/queue gây rủi ro leak.
33. Không, fail closed.
34. Phụ thuộc temporal policy được xác định; phải revalidate đúng semantics, không đoán.
35. Không; reissue/reapproval phải qua policy và audit.
36. Có thể tiết lộ target, reviewer, role, tenant và security metadata.
37. Actor thật và delegation/impersonation mode; không chỉ effective user.
38. `EXECUTED` chỉ khi action đã được áp dụng theo transaction/commit contract.
39. Không, phải kiểm worker identity, action, proof scope, state, current policy.
40. Token ID không secret, request ID, actor, tenant, action, resource, policy, decision, outcome, correlation và affectedRows, **không raw token**.

## 35. Checklist triển khai Approval token

- [ ] Phân loại action rủi ro cao theo impact/irreversibility; chỉ định action bắt buộc approval.
- [ ] Tách `request`, `approve`, `execute`, `revoke` và `status.view` permissions.
- [ ] Authenticate requester/reviewer/executor riêng; không tin body `approvedBy`/`approved`.
- [ ] Định nghĩa SoD: requester–reviewer độc lập, target self-grant và conflicts.
- [ ] Quorum có distinct human reviewers, đúng roles và same request fingerprint.
- [ ] Step-up/MFA assurance cho reviewer/executor theo rủi ro và action.
- [ ] UI review hiển thị chính xác tenant, target, action, role, amount/params và impact.
- [ ] Approval request lưu immutable canonical domain parameters, fingerprint và version.
- [ ] Thay đổi bất kỳ security-relevant field nào phải reapproval hoặc từ chối.
- [ ] Token scope có issuer, audience, action, tenant, resource, parameters/fingerprint, TTL, token ID.
- [ ] Token được bind với permitted executor/workload khi workflow yêu cầu.
- [ ] Mint token chỉ sau khi APPROVED/quorum/SoD đạt; không từ PENDING/REJECTED.
- [ ] Opaque token entropy cao từ CSPRNG; không dùng predictable IDs làm bearer proof.
- [ ] Chỉ lưu digest/HMAC và key version khi dùng opaque token.
- [ ] Signed token verify issuer, signature, algorithm/key, audience, purpose, exp/nbf và schema.
- [ ] Signed-only JWT không bị coi là one-time; có registry/revocation/consume state.
- [ ] Token được truyền bằng TLS POST body/header, không query URL/logs.
- [ ] Không gửi raw approval tokens vào queue, analytics, traces hoặc notification.
- [ ] Email invitation `GET` không tự approve; reviewer phải login + explicit POST.
- [ ] CSRF protection áp dụng với session cookie và endpoints mutation.
- [ ] Token lifecycle `ISSUED/CONSUMED/REVOKED/EXPIRED` rõ, không hồi sinh bằng retry.
- [ ] Approval lifecycle `PENDING/APPROVED/REJECTED/REVOKED/EXECUTED/CONFLICT` rõ.
- [ ] Executor hiện hành có đúng action/tenant/object permission, token không thay authz.
- [ ] Business state, target eligibility, role-grant policy, actor/SoD được recheck khi execute.
- [ ] Ràng approval với resource expectedVersion/revision và kiểm chống TOCTOU.
- [ ] DB locks/guarded writes dùng thứ tự khóa nhất quán và transaction phù hợp.
- [ ] One-time consumption và mutation commit cùng transaction nếu trong cùng DB.
- [ ] Kiểm affectedRows/`RETURNING`; không báo APPLIED khi UPDATE/INSERT 0 rows.
- [ ] Rollback không để token consumed/approval executed khi mutation chưa commit.
- [ ] Unique constraints/idempotency ngăn double-submit, concurrent redemption và retry.
- [ ] Idempotency result bind actor/tenant/action/fingerprint/token/request; không thành permission.
- [ ] Async worker có workload identity, trusted job provenance và permission ở target.
- [ ] Worker execution recheck approval hoặc dùng committed artifact có semantics rõ.
- [ ] External payment/KMS/storage operations dùng durable state, idempotency, outbox/reconciliation.
- [ ] Approval/token revoke, policy changes, role removal và key compromise có SLA rõ.
- [ ] Permission/token caches có invalidation/revision, không dùng cached ALLOW vô hạn.
- [ ] PDP/PIP/registry lỗi phải fail closed; không skip approval cho internal/admin.
- [ ] Audit lưu requester, reviewer, executor, tenant, action, resource, policy, decision và actual outcome.
- [ ] Không ghi raw token, secrets, auth headers hoặc dữ liệu nhạy cảm vào audit/logs.
- [ ] Monitoring phát hiện token theft/replay, quorum anomalies, role grant spikes, wrong audience.
- [ ] Test self-approval, cross-tenant BOLA, wrong action/resource/role/fingerprint/expiry/revoke.
- [ ] Test hai redemptions đồng thời và failure/rollback ở từng bước transaction.
- [ ] Test HTTP timeout sau commit, idempotency reuse và external UNKNOWN outcomes.
- [ ] Test direct admin/legacy/GraphQL/gRPC/worker paths không bypass approval PEP.
- [ ] Test bằng runtime DB identities và token verifier thật, không chỉ mock PDP.
- [ ] Rà soát privilege drift, temporal approval semantics và disaster-recovery/break-glass workflow.

**Điểm ghi nhớ:** **Approval token là bằng chứng có phạm vi của một quyết định phê duyệt, không phải giấy phép toàn quyền.** Token chỉ có giá trị cho **đúng người thực thi, hành động, tenant, tài nguyên, tham số, phiên bản và thời hạn** đã được duyệt; approval phải qua **reviewer có thẩm quyền và SoD**. Tại thời điểm execute, server vẫn phải kiểm **subject – action – resource – context** và dùng **giao dịch/consume state để token không thể bị replay**, đồng thời phân biệt **PDP PERMIT** với **side effect đã commit**. Với tác vụ bất đồng bộ hoặc external providers, cần idempotency/reconciliation và audit xuyên suốt.




