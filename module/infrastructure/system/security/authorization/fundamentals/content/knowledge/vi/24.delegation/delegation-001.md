# Delegated authorization: Phân quyền khi một chủ thể hành động thay mặt chủ thể khác

Giả sử An được phép xem báo cáo `R42` thuộc tenant `alpha` nhưng cần nhờ một dịch vụ tạo bản tóm tắt hoặc nhờ Bình thay mình xem báo cáo trong hai giờ. Nếu hệ thống cho dịch vụ hoặc Bình dùng thẳng token của An, có thể họ sẽ nhận **mọi quyền của An**, không có giới hạn tài nguyên và rất khó phân biệt ai thật sự thực hiện thao tác. Nếu chỉ tin câu `"onBehalfOf":"an"` trong request, bất kỳ ai cũng có thể tự nhận đang thay mặt An.

**Delegated authorization** là cơ chế cho phép một **bên thực hiện (delegate/actor)** sử dụng **một phần thẩm quyền được ủy quyền hợp lệ** từ **chủ thể gốc (principal/delegator)**, trong **phạm vi hành động, tài nguyên, tenant, thời gian và ngữ cảnh xác định**. Hệ thống vẫn phải kiểm tra danh tính của actor, nguồn thẩm quyền, tính hiệu lực của grant/token, quyền trên đối tượng thật và những giới hạn bắt buộc. Delegation không đồng nghĩa chuyển toàn bộ identity hoặc trao role admin.

Bài thuộc chương **Delegation** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**: nắm nền tảng chủ thể–hành động–tài nguyên–ngữ cảnh, phân biệt xác thực với quyết định cấp quyền; thực hành RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi ở server, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập. Trọng tâm ở đây là **quyết định quyền trong một hành động được ủy quyền**, bao gồm cả người dùng thay người dùng và dịch vụ thay người dùng, chứ không chỉ lưu quan hệ ReBAC.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **original principal**, **delegator**, **delegatee/actor**, **issuer**, **resource owner** và dịch vụ/API nhận yêu cầu.
2. Giải thích vì sao **đăng nhập hợp lệ**, **service identity** hay **bearer token còn hạn** chưa đủ cho một quyết định delegated authorization.
3. Mô hình hóa grant/token với permission, resource, tenant, audience, người nhận, thời hạn, purpose, nguồn thẩm quyền và trạng thái thu hồi.
4. Áp nguyên tắc **least privilege/attenuation**: delegation không làm quyền rộng hơn điều principal được phép và điều policy cho phép ủy quyền.
5. Thiết kế luồng **cấp, sử dụng, đánh giá lại và thu hồi** qua PEP–PDP–PIP–PAP; phân biệt delegated grant với impersonation và OAuth/OIDC token exchange.
6. Kiểm tra BOLA/IDOR, cross-tenant, confused deputy, token replay, chuỗi delegation, cache/TOCTOU và audit trên HTTP, job, export và API phụ.

## 2. Ai đang làm gì, thay mặt ai?

Một yêu cầu có thể chứa nhiều danh tính liên quan:

| Vai trò | Ví dụ | Ý nghĩa |
|---|---|---|
| **Original principal / delegator** | An | Chủ thể có thẩm quyền gốc và được policy cho phép ủy quyền |
| **Delegatee / actor** | Bình hoặc `svc:report-worker` | Bên **thực sự** gửi request/thực hiện hành động |
| **Issuer / authorization service** | Dịch vụ cấp grant/token | Kiểm chứng điều kiện cấp rồi phát chứng cứ ủy quyền |
| **Resource owner** | An, team hoặc người khác theo metadata report | Quan hệ đối tượng dùng trong policy; không nhất thiết là người phát token |
| **PEP / protected API** | Reports API | Xác minh request và thực thi khi có quyết định hợp lệ |
| **PDP** | Authorization service | Quyết định actor có được thực hiện action trên resource trong context hay không |

Ví dụ:

```text
Principal/delegator = user:an
Actor/delegatee     = service:summary-worker
Action             = report:read
Resource           = report:R42
Tenant             = alpha
Audience           = reports-api
Grant              = g-802, hết hạn lúc 11:00

Actor xác thực bằng danh tính riêng.
API chỉ chấp nhận thao tác khi grant + policy cho phép đọc đúng R42.
```

Hai định danh **actor thực tế** và **principal nguồn** không được gộp thành một biến `currentUser` mơ hồ. Audit cần cho biết **dịch vụ nào đã đọc R42** và **đang dùng thẩm quyền nào của An**. Cùng một dịch vụ có thể chạy job thay mặt nhiều người, nên danh tính dịch vụ không tự cho phép truy cập mọi report mà khách hàng của nó từng dùng.

### Một số hành động gần giống nhưng khác delegation

| Cơ chế | Đặc trưng | Điều không được suy ra |
|---|---|---|
| **Delegation** | Grant cho actor một tập action/resource giới hạn, truy vết được principal nguồn | Actor không nhận mọi quyền hoặc toàn bộ identity của principal |
| **Impersonation** | Một actor vận hành dưới ngữ cảnh giống người khác, thường cho hỗ trợ/kiểm thử | Không hợp lệ nếu thiếu chính sách đặc biệt, lý do, approval và audit hai danh tính |
| **Role assignment** | Cấp role trực tiếp cho một subject trong scope | Không phải bằng chứng subject được thay mặt một principal cụ thể |
| **ACL/ReBAC** | Gán quan hệ `viewer/editor` với object | Quan hệ có thể là căn cứ của delegation, nhưng không tự tạo token on-behalf-of |
| **Service account** | Xác thực dịch vụ khi gọi API | Không chứng minh có người dùng ủy quyền việc truy cập tài nguyên |
| **Application permission** | Ứng dụng có thẩm quyền riêng không phụ thuộc người dùng | Không được tự diễn giải thành quyền thay mặt mọi user |

Trong một số nền tảng, chữ “delegated permission” chỉ một loại quyền OAuth được cấp cho ứng dụng trong sự hiện diện/ngữ cảnh của người dùng. Vẫn phải đọc **ngữ nghĩa của hệ thống cung cấp**: quyền OAuth, token claim và object-level authorization không tự tương đương nhau.

## 3. Một quyết định delegated authorization cần dữ liệu nào?

Xét API đọc báo cáo theo grant:

```http
GET /api/reports/R42
Authorization: Bearer <actor-credential-or-delegated-token>
```

PEP/PDP cần phân biệt bốn nhóm:

| Nhóm | Attribute và nguồn có thẩm quyền |
|---|---|
| **Subject/actor** | `actor.id`, `actor.type`, identity/session hoặc client credential đã xác thực; trạng thái active |
| **Delegation** | `grant.id`, `grant.delegatorId`, `grant.delegateeId`, `grant.allowedActions`, `grant.resourceId`, `grant.tenantId`, `grant.audience`, validity/revocation, chain nếu có |
| **Resource/action** | Action **do API xác định** (`report:read`); report canonical ID, tenant, owner, classification, status/ACL lấy từ resource service |
| **Context** | Active tenant/tenant-bound credential, session assurance, thời gian server, source/policy revision, mục đích đã được kiểm chứng nếu policy yêu cầu |

Một mô hình quyết định minh họa:

```text
Permit(actor, action, resource, context) nếu:
  actor đã xác thực và còn hoạt động
  AND grant đáng tin, không giả mạo, còn hiệu lực
  AND grant.delegateeId == actor.id
  AND action ⊆ grant.allowedActions
  AND resource == grant.resourceScope (hoặc thuộc tập được mô tả hợp lệ)
  AND context.tenant == grant.tenant == resource.tenant
  AND target audience/service đúng
  AND principal/nguồn ủy quyền còn thẩm quyền theo chính sách
  AND mọi điều kiện RBAC/ABAC/object/field/session của action thỏa
  AND không có explicit Deny / lỗi đánh giá bắt buộc
```

Ký hiệu `⊆` nhấn mạnh **phạm vi action không được rộng hơn grant**. Đây không phải thuật toán tiêu chuẩn duy nhất; hệ thống phải quyết định rõ policy kết hợp các nguồn quyền và **khi nào cần kiểm tra lại thẩm quyền của principal**.

### Delegation không biến role thành quyền rộng hơn

An có role `editor` tại `alpha` nhưng chỉ là `viewer` tại `beta`. Một grant do An cấp trong `alpha` không thể được dùng để sửa tài liệu tại `beta`. Ngay cả trong `alpha`, việc An có `report:update` trên R42 **không tự cho phép** An cấp `report:update` cho Bình nếu policy chỉ cho owner cấp `report:read`. **Can use** khác **can delegate**.

## 4. Nguyên tắc attenuation: Quyền được ủy quyền phải thu hẹp

Nên hình dung delegation là một **sự giới hạn tiếp theo**, không phải phép hợp quyền:

```text
effectiveDelegatedAuthority =
  delegateableAuthorityOfPrincipal
  ∩ issuedGrantScope
  ∩ actorEligibilityAndPolicy
  ∩ resourceAndTenantConstraints
  ∩ currentContextConstraints
```

| Chiều giới hạn | Ví dụ hợp lệ | Ví dụ không hợp lệ |
|---|---|---|
| **Action** | `report:read` | Từ read tự nâng thành delete/approve |
| **Resource** | Chỉ `R42` | Dùng grant R42 để đọc R99 |
| **Tenant** | `alpha` | Dùng grant alpha trong beta |
| **Audience** | Chỉ `reports-api` | Dùng cùng chứng cứ để gọi `billing-api` |
| **Actor** | Grant cho `svc:summary-worker` | Dịch vụ khác dùng grant dù không phải người nhận |
| **Validity** | Từ 09:00 đến 11:00, có thể thu hồi trước | Không có expiry khi policy yêu cầu |
| **Field/sensitivity** | Chỉ các trường title/status | Dùng quyền đọc để xuất PII, secret hoặc file đính kèm |
| **Depth** | Một bước, không cho cấp lại | Actor được tự tạo grant có quyền rộng hơn |
| **Context** | Session/service credential còn hiệu lực, clearance đủ | Bỏ qua MFA/risk policy do có grant |

Các điều kiện bắt buộc luôn có hiệu lực **kể cả khi grant còn hạn**. Nếu principal mất permission `report:read`, owner thay đổi, report trở thành `restricted` hoặc tenant suspend, hệ thống phải áp chính sách thu hồi/độ mới đã định nghĩa. Không coi `expiresAt` là đảm bảo quyền giữ nguyên đến hết hạn.

### Không bắt buộc actor phải có role giống principal

Một delegated actor thường **không có role editor trực tiếp** tại tenant, vì chính grant là một đường cấp quyền hẹp được policy công nhận. Tuy nhiên actor vẫn phải qua các chốt chặn riêng, như identity được phép sử dụng delegation, tenant boundary, clearance hoặc dữ liệu được phép cho loại actor đó. Không buộc “actor phải có toàn bộ role của principal” nếu mục đích delegation là cho phép một actor **chỉ** đọc R42; cũng không bỏ mọi điều kiện chỉ vì đã có grant.

## 5. Ai có quyền cấp ủy quyền?

**Cấp một grant** bản thân là action bảo mật riêng, ví dụ `report:delegate_read` hoặc `delegation:create`. Một policy minh họa:

> Chỉ owner R42 còn hoạt động trong tenant alpha, có quyền `report:delegate_read` và đáp ứng assurance phù hợp, mới được cấp quyền đọc R42 cho actor trong danh sách loại được phép, không quá hai giờ. Nếu R42 restricted, chỉ cho actor có clearance phù hợp và không tự cho phép export.

Điều kiện tạo grant:

1. Xác minh danh tính **grantor** và phiên; không dùng `grantorId` từ client.
2. Resolve **resource thật** trong tenant đã xác minh; kiểm tra owner/ACL, trạng thái và classification.
3. Kiểm tra quyền **delegate** cho action và phạm vi được yêu cầu, không chỉ kiểm tra quyền **use**.
4. Xác minh **delegatee** tồn tại, không bị khóa, đúng tenant/scope, là user/service được phép nhận grant.
5. Validate danh sách action, audience, thời hạn, phạm vi field/resource và chain depth.
6. Ghi grant có điều kiện theo revision của resource và thẩm quyền, audit kết quả commit.

```json
{
  "delegateeId": "svc:summary-worker",
  "actions": ["report:read"],
  "resourceType": "report",
  "resourceId": "R42",
  "audience": "reports-api",
  "expiresInSeconds": 3600
}
```

Các trường trên là **yêu cầu**. Server tự gán `grantorId`/`tenantId` từ ngữ cảnh đáng tin, áp hạn tối đa và tạo `grantId` khó đoán. Nếu client gửi `ownerId=an` hay `isAuthorized=true`, chúng không trở thành chứng cứ.

## 6. Hợp đồng grant và bản ghi nguồn

Một bản ghi có thể chứa:

```json
{
  "grantId": "g_802",
  "grantorId": "an",
  "delegateeId": "svc:summary-worker",
  "delegateeType": "service",
  "tenantId": "alpha",
  "resourceType": "report",
  "resourceId": "R42",
  "actions": ["report:read"],
  "audience": "reports-api",
  "validFrom": "2026-11-28T09:00:00Z",
  "expiresAt": "2026-11-28T10:00:00Z",
  "revokedAt": null,
  "allowRedelegation": false,
  "parentGrantId": null,
  "policyVersionAtIssue": "delegation-v3",
  "resourceVersionAtIssue": 12
}
```

Đây là **schema ví dụ**, không phải chuẩn bắt buộc hay bearer token hoàn chỉnh. Thông tin cần phân biệt:

- **Grant ID:** tham chiếu bản ghi đã cấp. Một ID khó đoán **không phải** chứng cứ đủ để gọi API nếu chưa chứng minh actor đúng và grant hợp lệ.
- **Principal/grantor:** nguồn quyền ủy quyền; khi principal bị vô hiệu hóa, policy phải nói rõ grant tiếp tục hay chấm dứt.
- **Actor/delegatee:** định danh user/service cụ thể; kiểm tra actor trong request **trùng người nhận**.
- **Scope:** action, resource type/ID, tenant, field/audience, purpose nếu liên quan; càng hẹp càng an toàn.
- **Validity:** `validFrom` và `expiresAt` theo server time, trạng thái revoked, thời điểm tạo, phương thức cấp.
- **Provenance:** ai đã phê duyệt, dựa trên thẩm quyền nào, policy version/revision nào; không dùng metadata từ client làm bằng chứng.
- **Parent chain:** nếu có re-delegation, ràng buộc grant con vào grant cha với chiều sâu/expiry/permission không vượt phạm vi nguồn.

Một grant có thể lưu ở authorization service và được kiểm tra qua lookup, hoặc được biểu diễn bằng token/credential không thể giả mạo. Trong cả hai trường hợp, **kiểm tra việc cấp hợp lệ tại một thời điểm** chưa đủ để chứng minh grant vẫn còn hiệu lực tại mọi thời điểm sau đó.

## 7. Luồng cấp và sử dụng delegation qua PEP – PDP – PIP – PAP

```mermaid
sequenceDiagram
    autonumber
    participant U as An / Grantor
    participant A as Actor / Worker
    participant E as API / PEP
    participant D as PDP
    participant I as PIP / Membership, Grants, Reports
    participant G as Grant store / Issuer
    U->>E: POST /reports/R42/delegations
    E->>D: CanDelegate(An, report:read, R42, delegatee)?
    D->>I: Owner, permission, tenant, session, delegatee eligibility
    I-->>D: Attributes từ nguồn có thẩm quyền
    D-->>E: Permit / Deny / Indeterminate
    alt Permit và ghi có điều kiện thành công
        E->>G: Tạo grant scope hẹp + audit
        G-->>E: grantId g_802
        E-->>U: Grant được tạo
    else Không Permit hoặc commit thất bại
        E-->>U: Từ chối hoặc conflict
    end
    A->>E: GET /reports/R42 kèm credential và grant reference
    E->>E: Xác thực actor thực tế
    E->>D: CanUseDelegation(actor, grant, action, resource)?
    D->>I: Grant revocation, resource/tenant, principal authority
    I-->>D: Nguồn tin cậy + phiên bản/độ mới
    D-->>E: Permit / Deny / Indeterminate
    alt Chỉ khi Permit
        E-->>A: Nội dung được phép theo field policy
    else Không Permit
        E-->>A: Không tiết lộ resource
    end
```

**PEP** thực thi tại server; **PDP** đánh giá cả lúc cấp và lúc dùng; **PIP** cung cấp grants, owner, membership, permission, resource status và session; **PAP** quản lý chính sách delegation, giới hạn token, quyền re-delegate và phiên bản. Quy trình “An đã click đồng ý trên UI” không thay thế việc server xác minh An thật sự có quyền cấp.

## 8. Grant nội bộ và delegated token: Các lựa chọn triển khai

| Cách | Mô tả | Điểm cần kiểm soát |
|---|---|---|
| **Server-side grant lookup** | API nhận grant ID/opaque credential, hỏi grant store có thẩm quyền | Actor binding, DB lookup/expiry/revocation, độ mới, rate limit |
| **Token mang scope đã ký** | Issuer phát token có subject/actor/audience/tenant/action/resource theo hợp đồng | Chữ ký, issuer, audience, expiry, thuật toán, revocation/short TTL, token confusion |
| **Token exchange/on-behalf-of** | Thành phần được ủy quyền đổi token đầu vào sang credential phù hợp resource server đích | Xác minh actor, token nguồn, quan hệ, audience/resource/scope đầu ra |
| **Delegation trong ReBAC** | Grant là cạnh/tuple cho actor trên object và policy kiểm tra | Quan hệ còn hiệu lực, owner/membership, chiều sâu và graph evaluation |

Trong OAuth 2.0, **Token Exchange** (ví dụ RFC 8693) cung cấp cách trao đổi token theo các tham số/hợp đồng của authorization server; **không tự bảo đảm** mọi application hoặc IdP sẽ hỗ trợ actor/delegation theo cùng một ý nghĩa. Claim `act` hoặc `sub`, audience, resource và scope phải được diễn giải đúng profile triển khai; **không** tự chấp nhận một JWT có claim `act` là bằng chứng được phép thao tác mọi record.

### Scope của token khác quyền trên tài nguyên

Token chứa scope `reports.read` có thể chỉ nói API được gọi loại chức năng “đọc báo cáo”. Nó **không chứng minh** actor có quyền đọc report `R42`, thuộc `alpha` hay xem trường `customerEmail`. PEP/PDP vẫn cần resolve report và kiểm tra object/field-level authorization từ nguồn tin cậy. Tương tự, một grant `R42` không được dùng trên R99 chỉ vì hai report cùng loại.

### Actor credential khác delegated authority

Dịch vụ nên xác thực bằng danh tính dịch vụ riêng (ví dụ mTLS hoặc client credential phù hợp) **và** chứng minh nguồn ủy quyền đã được cấp cho đúng dịch vụ/action/resource. Không chuyển nguyên access token của người dùng cho mọi worker hoặc lưu refresh token dài hạn trong job queue chỉ để né việc xây cơ chế grant có phạm vi.

## 9. Ví dụ TypeScript: Cấp quyền đọc có phạm vi và dùng quyền thay mặt

Mô hình ví dụ sau chọn chính sách **single-hop**, chỉ cho **owner có quyền `report:delegate_read`** cấp **`report:read`** trên **một report** cho **một actor đã đăng ký**, tối đa hai giờ. Khi dùng, **principal vẫn phải là owner hiện hành và còn thẩm quyền**; actor phải được chấp nhận trong tenant, có clearance đủ và grant phải đúng audience. Đây là lựa chọn chính sách của ví dụ, không phải mọi delegation đều bắt buộc phụ thuộc owner hiện hành.

```ts
type Permission = "report:read" | "report:delegate_read";
type Effect = "Permit" | "Deny" | "Indeterminate";

type OriginalPrincipal = {
  id: string;
  active: boolean;
  memberTenantIds: string[];
  permissionsByTenant: Record<string, Permission[]>;
  clearance: "internal" | "restricted";
};

type VerifiedActor = {
  id: string;
  kind: "user" | "service";
  active: boolean;
  eligibleTenantIds: string[]; // được registry/membership xác minh
  clearance: "internal" | "restricted";
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "internal" | "restricted";
  status: "draft" | "locked";
  version: number;
};

type ReadDelegation = {
  id: string;
  grantorId: string;
  delegateeId: string;
  tenantId: string;
  resourceType: "report";
  resourceId: string;
  permission: "report:read";
  audience: "reports-api";
  validFromMs: number;
  expiresAtMs: number;
  revokedAtMs: number | null;
  parentGrantId: null; // không cho re-delegation trong policy này
  policyVersion: string;
};

type TrustedContext = {
  tenantId: string; // từ job/session/token đã xác minh, không từ body tùy ý
  audience: "reports-api"; // API này tự cấu hình
  nowMs: number; // clock server
};

type Decision = {
  effect: Effect;
  reason: string;
  grantId?: string;
};

const POLICY_VERSION = "delegation-v3";
const MAX_DELEGATION_MS = 2 * 60 * 60_000;
const deny = (reason: string): Decision => ({ effect: "Deny", reason });
const permit = (reason: string, grantId?: string): Decision =>
  ({ effect: "Permit", reason, grantId });

function principalPermissions(
  principal: OriginalPrincipal, tenantId: string,
): Permission[] | undefined {
  const permissions = principal.permissionsByTenant[tenantId];
  return Array.isArray(permissions) ? permissions : undefined;
}

function clearanceAllowed(
  classification: Report["classification"],
  clearance: OriginalPrincipal["clearance"] | VerifiedActor["clearance"],
): boolean {
  return classification === "internal" || clearance === "restricted";
}

function principalCanDelegateRead(
  principal: OriginalPrincipal, report: Report,
): boolean {
  const perms = principalPermissions(principal, report.tenantId);
  return principal.active &&
    principal.memberTenantIds.includes(report.tenantId) &&
    report.ownerId === principal.id &&
    perms !== undefined &&
    perms.includes("report:read") &&
    perms.includes("report:delegate_read") &&
    clearanceAllowed(report.classification, principal.clearance);
}

function authorizeIssueReadDelegation(
  principal: OriginalPrincipal,
  actor: VerifiedActor,
  report: Report,
  ctx: TrustedContext,
  requestedExpiryMs: number,
): Decision {
  if (!Number.isFinite(ctx.nowMs) ||
      !Number.isFinite(requestedExpiryMs))
    return deny("invalid_time");
  if (report.tenantId !== ctx.tenantId ||
      !principalCanDelegateRead(principal, report))
    return deny("grantor_not_authorized");
  if (!actor.active || actor.id === principal.id ||
      !actor.eligibleTenantIds.includes(ctx.tenantId))
    return deny("invalid_delegatee_or_tenant");
  if (!clearanceAllowed(report.classification, actor.clearance))
    return deny("delegatee_clearance_insufficient");
  if (requestedExpiryMs <= ctx.nowMs ||
      requestedExpiryMs - ctx.nowMs > MAX_DELEGATION_MS)
    return deny("grant_duration_out_of_bounds");
  return permit("may_issue_read_grant");
}

function authorizeDelegatedRead(
  principal: OriginalPrincipal,
  actor: VerifiedActor,
  report: Report,
  grant: ReadDelegation,
  ctx: TrustedContext,
): Decision {
  const now = ctx.nowMs;
  if (!Number.isFinite(now) ||
      !Number.isFinite(grant.validFromMs) ||
      !Number.isFinite(grant.expiresAtMs))
    return deny("invalid_clock_or_grant_time");

  // Actor phải được xác thực bằng danh tính RIÊNG ở PEP.
  if (!actor.active ||
      !actor.eligibleTenantIds.includes(ctx.tenantId))
    return deny("actor_not_eligible");

  if (grant.delegateeId !== actor.id ||
      grant.grantorId !== principal.id ||
      grant.tenantId !== ctx.tenantId ||
      report.tenantId !== ctx.tenantId ||
      grant.resourceType !== "report" ||
      grant.resourceId !== report.id ||
      grant.permission !== "report:read" ||
      grant.audience !== ctx.audience)
    return deny("delegation_scope_mismatch");

  if (grant.parentGrantId !== null ||
      grant.policyVersion !== POLICY_VERSION ||
      grant.revokedAtMs !== null ||
      grant.validFromMs > now || now >= grant.expiresAtMs ||
      grant.expiresAtMs <= grant.validFromMs ||
      grant.expiresAtMs - grant.validFromMs > MAX_DELEGATION_MS)
    return deny("delegation_not_effective");

  // Ví dụ chọn kiểm tra thẩm quyền của owner hiện tại ở MỖI request.
  if (!principalCanDelegateRead(principal, report))
    return deny("source_authority_revoked");
  if (!clearanceAllowed(report.classification, actor.clearance))
    return deny("actor_clearance_insufficient");
  return permit("delegated_report_read", grant.id);
}
```

### Cách đọc quyết định

- `authorizeIssueReadDelegation` là **kiểm tra quyền cấp**. Chỉ trả `Permit` khi grantor đủ thẩm quyền, actor được phép nhận, tenant/resource rõ và thời hạn không vượt chính sách.
- `authorizeDelegatedRead` là **kiểm tra quyền sử dụng**. Actor có thể dùng grant để đọc **R42**, không tự được update/export/approve R42.
- `principalCanDelegateRead` ở pha sử dụng thể hiện **continuous authority**: grant ngừng hiệu lực khi grantor mất quyền share/read hoặc không còn owner. Nếu nghiệp vụ chọn grant sống độc lập sau khi cấp, phải đặc tả và kiểm toán mô hình đó riêng; không vô tình bỏ kiểm tra.
- `ctx.tenantId` phải đến từ ngữ cảnh đã xác minh: token tenant-bound, phiên hoặc job payload server-issued. Client đưa `X-Tenant: alpha` không đủ để tạo `TrustedContext`.
- `grant.policyVersion` được kiểm tra theo policy hiện hành; khi nâng phiên bản, phải migrate/reissue/revalidate grant cũ có kiểm soát. Đây là chiến lược nghiêm ngặt của ví dụ, không phải quy tắc mọi hệ thống.
- `parentGrantId = null` thực thi **không cho ủy quyền tiếp**, tránh actor dùng grant nhận được để phát grant mới.

**Các type trong đoạn mã không phải bộ xác minh runtime.** Khi PIP/DB/token trả dữ liệu, adapter phải validate schema, signature/nguồn, ID/tenant/resource type, trạng thái account và độ mới. Sai/mất dữ liệu bắt buộc hoặc PIP timeout phải cho `Indeterminate` rồi PEP chặn; không thể dùng `as ReadDelegation` như một bước bảo mật. Trong ứng dụng thật, kiểm tra trạng thái phiên của actor người dùng và hạn credential dịch vụ cũng bắt buộc, trước khi gọi hàm thuần.

## 10. PEP: Xác thực actor và lấy grant từ nguồn tin cậy

Không được để client tự đóng vai An:

```http
GET /api/reports/R42
X-Acting-As: an
X-Delegatee: svc:summary-worker
X-Grant: {"permission":"report:read","resourceId":"R42"}
```

Những header trên **không có giá trị cấp quyền** nếu chỉ là dữ liệu client tự khai. Một PEP có thể nhận **opaque grant ID** do actor gửi, nhưng phải tra cứu grant có thẩm quyền rồi kiểm tra actor binding và mọi điều kiện.

```ts
// Pseudocode: helper do framework, authn và repositories cung cấp.
async function getReportAsDelegate(req: HttpRequest) {
  // Identity actor được xác minh thực tế qua authn service.
  const actor = await requireVerifiedActor(req);
  const requestedReportId = validateReportId(req.params.reportId);
  const tenant = await requireVerifiedTenantContext(req, actor);

  // Client chỉ cung cấp mã tham chiếu, không được tự tạo grant.
  const grantId = validateOpaqueGrantId(req.headers["x-grant-id"]);
  const [grant, report] = await Promise.all([
    grantRepository.getVerifiedGrant(grantId),
    reportRepository.getWithinTenant(requestedReportId, tenant.id),
  ]);
  if (!grant || !report) return notFoundOrForbidden();

  // principal lấy từ grant nguồn; không lấy từ X-Acting-As.
  const principal = await identityService.getPrincipalWithEntitlements(
    grant.grantorId, report.tenantId,
  );
  if (!principal) return forbiddenOrUnavailable();

  const decision = authorizeDelegatedRead(
    principal, actor, report, grant,
    { tenantId: tenant.id, audience: "reports-api", nowMs: Date.now() },
  );
  await auditDelegatedDecision({
    principalId: principal.id, actorId: actor.id,
    tenantId: tenant.id, reportId: report.id,
    action: "report:read", grantId, decision,
  });
  if (decision.effect !== "Permit") return denyOrUnavailable(decision);

  // Chỉ dữ liệu theo object/field-level policy, với độ mới phù hợp.
  return sendAuthorizedReportView(report, actor, principal);
}
```

**Điểm chốt:** Không có `Permit` trên đúng actor, principal, report và grant thì API không trả dữ liệu. `sendAuthorizedReportView` không được serialize cả entity nếu còn field-level restrictions. Pseudocode chưa mô tả timeout, runtime validation hay nghĩa HTTP cụ thể; các lớp đó phải được triển khai an toàn chứ không cho phép fallback sang principal token không rõ nguồn.

Nếu grant được mã hóa thành token, bước `getVerifiedGrant` tương ứng có thể gồm **xác minh chữ ký/issuer/audience và kiểm tra thu hồi**, sau đó chuẩn hóa thành một cấu trúc grant tin cậy. Một bearer token nếu bị đánh cắp có thể bị replay trước khi hết hạn nếu không có sender constraint; khi cần, dùng credential ràng buộc actor và kênh bảo mật thích hợp.

## 11. Lưu grant và ghi có điều kiện trong SQL

Ví dụ schema giản lược dùng PostgreSQL, chỉ cho `report:read` và **một grant trực tiếp**:

```sql
CREATE TABLE report_read_delegations (
  id                UUID PRIMARY KEY,
  tenant_id         TEXT NOT NULL,
  report_id         TEXT NOT NULL,
  grantor_id        TEXT NOT NULL,
  delegatee_id      TEXT NOT NULL,
  audience          TEXT NOT NULL CHECK (audience = 'reports-api'),
  permission        TEXT NOT NULL CHECK (permission = 'report:read'),
  valid_from        TIMESTAMPTZ NOT NULL,
  expires_at        TIMESTAMPTZ NOT NULL,
  revoked_at        TIMESTAMPTZ,
  policy_version    TEXT NOT NULL,
  resource_version  BIGINT NOT NULL,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (expires_at > valid_from),
  CHECK (grantor_id <> delegatee_id)
);

CREATE INDEX report_read_delegations_lookup
ON report_read_delegations (
  tenant_id, report_id, delegatee_id, permission
);
```

Tài khoản dịch vụ cũng được biểu diễn bằng một `delegatee_id` canonical đã đăng ký. Schema này là **minh họa**, chưa bao gồm foreign key theo tenant, identity namespace, unique/idempotency, lịch sử sự kiện, ràng buộc max TTL và kiểm tra cấp quyền ở authorization service.

### Không ghi grant chỉ vì controller vừa trả Permit

Một thao tác tạo grant cần tránh trường hợp owner đổi giữa lúc check và insert. Với ownership và grant trong cùng DB, có thể kết hợp predicate:

```sql
-- PEP/PDP đã xác minh can_delegate, actor eligibility,
-- thời hạn và permission. Cần transaction/isolation phù hợp.
INSERT INTO report_read_delegations (
  id, tenant_id, report_id, grantor_id, delegatee_id,
  audience, permission, valid_from, expires_at,
  policy_version, resource_version
)
SELECT
  :serverGrantId, r.tenant_id, r.id,
  :verifiedGrantorId, :verifiedDelegateeId,
  'reports-api', 'report:read', CURRENT_TIMESTAMP,
  :validatedExpiresAt, :policyVersion, r.version
FROM reports r
WHERE r.id = :resolvedReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.owner_id = :verifiedGrantorId
  AND r.version = :expectedReportVersion
  AND :validatedExpiresAt > CURRENT_TIMESTAMP;
```

**Quan trọng:** `INSERT ... SELECT` trên **không tự chứng minh** quyền `report:delegate_read`, clearance, membership hay sự phù hợp của actor nhận grant. Các điều kiện đó phải được xác minh qua PDP/PIP với độ mới/consistency đã phê duyệt, và nếu cần thì lặp lại trong transaction/conditional operation tương đương. Nếu quyền nằm ở dịch vụ khác, transaction SQL này **không nguyên tử xuyên dịch vụ**. Việc owner đổi đồng thời còn phải được kiểm soát bằng version/lock/isolation thích hợp; một kiểm tra version riêng không tự loại bỏ mọi race phức tạp.

### Kiểm tra và thu hồi ở grant store

```sql
SELECT g.id, g.grantor_id, g.delegatee_id, g.tenant_id,
       g.report_id, g.permission, g.audience,
       g.valid_from, g.expires_at, g.revoked_at,
       g.policy_version
FROM report_read_delegations g
WHERE g.id = :grantId
  AND g.tenant_id = :verifiedTenantId
  AND g.report_id = :requestedReportId
  AND g.delegatee_id = :verifiedActorId
  AND g.permission = 'report:read'
  AND g.audience = 'reports-api'
  AND g.revoked_at IS NULL
  AND g.valid_from <= CURRENT_TIMESTAMP
  AND g.expires_at > CURRENT_TIMESTAMP;
```

Câu `SELECT` chỉ xác minh **bản ghi grant**. PEP/PDP vẫn phải kiểm tra principal còn quyền, resource vẫn trong tenant, actor đủ điều kiện, session, classification và các Deny khác. Để thu hồi:

```sql
UPDATE report_read_delegations
SET revoked_at = CURRENT_TIMESTAMP
WHERE id = :grantId
  AND tenant_id = :verifiedTenantId
  AND revoked_at IS NULL
  AND grantor_id = :verifiedAuthorizedRevokerId;
```

SQL thu hồi minh họa chính sách người cấp được tự thu hồi. Nếu tenant admin/security team cũng có quyền revoke, cần policy và đường thực thi riêng, không nhận `revokerId` từ body. Không xóa mất audit cấp/thu hồi chỉ để xóa quyền hiện hành.

## 12. Revocation: Thu hồi từ nguồn nào và ở thời điểm nào?

Delegated authorization có nhiều căn cứ có thể bị thu hồi:

| Sự kiện | Ảnh hưởng trong policy mẫu |
|---|---|
| Grant bị thu hồi trực tiếp | Quyết định mới phải không dùng grant sau khi nguồn thu hồi có hiệu lực |
| Đến `expiresAt` | Grant không còn hiệu lực dù record vẫn ở DB |
| Principal mất quyền share/read hoặc ownership | Delegation mất thẩm quyền nguồn theo mô hình continuous authority |
| Actor bị khóa/đình chỉ hoặc mất tenant eligibility | Không được dùng grant dù principal còn quyền |
| Tenant bị suspend / resource chuyển tenant | Tenant boundary không còn thỏa |
| Report đổi `internal` thành `restricted` | Actor cần clearance/field policy hiện hành |
| Policy version thay đổi | Cần re-evaluate/migrate/reissue theo chiến lược của authorization server |
| Parent grant bị thu hồi (nếu có re-delegation) | Hậu duệ phụ thuộc parent không còn đường quyền hợp lệ |

Không có một thời hạn thu hồi mặc định phù hợp cho mọi action. Thiết kế phải ghi rõ **cam kết độ mới** và cách thực hiện: đọc grant store lúc request, token TTL ngắn, introspection, revocation list, revision/epoch, cache invalidation hoặc backchannel notification. Nếu chỉ dựa vào token tự chứa không có kênh thu hồi, token có thể tiếp tục dùng tới khi hết hạn; không được tuyên bố “thu hồi ngay” chỉ vì DB đã đánh dấu grant.

**Cache `Permit` phải có thời hạn không vượt `expiresAt` của grant.** Cache key cần xét actor, principal/grant, action, resource, tenant, audience, policy revision và những attribute ảnh hưởng. Khi grant bị revoke trước hạn, phải invalidate hoặc recheck theo cam kết; không dùng `Permit` cũ làm fallback khi PIP lỗi.

## 13. Nhiều tầng delegation và chuỗi thẩm quyền

Mô hình an toàn đơn giản là **non-transitive**: An → Bình được đọc R42; Bình **không** được cấp tiếp cho Chi. Nếu cần cho phép chuỗi An → Bình → Chi, phải có quy tắc rõ ràng:

```text
grant: G1 An -> Bình
  allowed = {report:read on R42}, expires = T2, mayDelegate = true
grant: G2 Bình -> Chi
  parent = G1
  allowed = {report:read on R42}, expires = T1 <= T2

Chi chỉ được đọc nếu G2 hợp lệ VÀ G1 còn hiệu lực
  VÀ actor/tenant/resource/audience/context đều thỏa.
```

Một chuỗi delegation cần:

- **Provenance:** nguồn quyền của từng cạnh và danh tính grantor/delegatee chuẩn; không cho actor tự tạo chuỗi claim ở client.
- **Attenuation qua từng bước:** action, resource, field, audience, thời hạn của grant con không rộng hơn grant cha.
- **Depth limit:** số tầng tối đa; không cho đường đi vô hạn.
- **Cycle detection:** visited set và giới hạn số node/cạnh duyệt; chu trình không được tự cho ra Permit.
- **Revocation propagation:** grant cha hết hạn/thu hồi khiến grant con không còn đường quyền hợp lệ; nếu một actor có **nhiều grant độc lập**, thu hồi một nhánh không xóa nhánh còn hiệu lực.
- **Consistent combining:** thêm một nhánh Permit không làm mất các Deny bắt buộc về tenant, classification, trạng thái hoặc session.

Nếu graph evaluation quá giới hạn, PIP timeout hoặc không thể chứng minh chuỗi thẩm quyền, trả `Indeterminate` và **PEP chặn**. Không bỏ qua tầng không tra cứu được để “giúp request hoàn thành”.

## 14. Những tình huống confused deputy, token confusion và replay

### Confused deputy qua service account

Một service A có credential nội bộ được phép gọi Reports API nhiều tenant. Attacker gửi cho A:

```http
POST /api/summary-jobs
Content-Type: application/json

{
  "onBehalfOf": "an",
  "tenantId": "alpha",
  "reportId": "R42",
  "grantId": "g_802"
}
```

Nếu A dùng quyền service account rộng để đọc R42 mà không kiểm tra **người tạo job, actor được grant, đối tượng thật, tenant và scope**, A đã trở thành **confused deputy**. Cách phòng vệ là service A và downstream PEP dùng **identity người gọi/actor đã xác minh**, một grant hợp lệ gắn với actor thực tế và một decision trên resource thật.

### Token confusion và audience

Một token được cấp cho `reports-api` không tự được dùng ở `billing-api`. Token của client A không tự dùng cho actor B. Cần kiểm tra **issuer, audience, signature, expiry, token type, scope và subject/actor semantics**, không chỉ decode payload và đọc `sub`. Đừng nhận ID token như access token chỉ vì hai dạng cùng là JWT; loại token và mục đích phải đúng hợp đồng của API.

### Replay và token theft

Grant ID bí mật, bearer token hoặc URL có chữ ký nếu bị lộ có thể bị kẻ khác sử dụng, tùy cơ chế binding. Để giảm rủi ro:

1. Ràng buộc grant vào actor đã xác thực và API audience; không coi grant ID là mật khẩu đủ để truy cập.
2. Giới hạn TTL/action/resource, dùng HTTPS, bảo vệ credential ở storage/log/queue.
3. Dùng sender-constrained token hoặc chứng cứ sở hữu khóa nếu rủi ro đòi hỏi.
4. Với thao tác cấp hoặc tiêu thụ grant **one-time**, dùng nonce, idempotency key và trạng thái tiêu thụ nguyên tử; không áp one-time mặc định cho grant read nhiều lần nếu chính sách cho phép nhiều lần.
5. Rate limit và phát hiện sử dụng bất thường; khi bị lộ, có đường revoke/invalidate phù hợp.

### Gọi thay người dùng không đồng nghĩa user đang hiện diện

Một job được ủy quyền chạy ban đêm có thể hợp lệ **không có phiên trình duyệt đang mở** nếu policy cho phép offline delegation, scope và TTL phù hợp. Ngược lại, thao tác chuyển tiền/phê duyệt có thể đòi **user presence**, step-up và phê duyệt mới ngay lúc hành động; không tự suy ra từ token được cấp ngày hôm qua. Cần đặc tả **có cần hiện diện/assurance của principal ở thời điểm dùng không** thay vì áp cùng một quy tắc cho mọi action.

## 15. Delegated authorization trong job, export, batch và tài nguyên lồng nhau

Một permission được ủy quyền chỉ có ý nghĩa **với action và đối tượng đúng phạm vi**; không có quyền “kế thừa tự do” qua API khác.

### Job bất đồng bộ

Khi dịch vụ tạo job thay người dùng, lưu **ngữ cảnh đã được xác minh ở server**:

```json
{
  "jobId": "job_491",
  "actorId": "svc:summary-worker",
  "originalPrincipalId": "an",
  "grantId": "g_802",
  "tenantId": "alpha",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R42",
  "audience": "reports-api",
  "requestedAt": "2026-11-28T09:10:00Z",
  "status": "queued"
}
```

Job payload **không phải chứng cứ tự đủ**: worker phải xác thực danh tính dịch vụ, đọc lại hoặc xác minh grant theo policy khi thực thi và kiểm tra resource/tenant, quyền nguồn, session/context cần thiết. Không lấy `currentTenant` từ phiên người dùng tại lúc chạy, vì người dùng có thể đã chuyển tenant. Không lưu access token của An dạng plaintext trong job queue.

**Quyết định thời điểm thực thi** cần được đặc tả: quyền có phải còn hợp lệ tại lúc worker chạy hay snapshot ở lúc tạo job được chấp nhận? Với các job nhạy cảm, recheck grant và các ràng buộc tại thời điểm sử dụng thường giúp thu hồi quyền hiệu quả hơn. Nếu chính sách dùng snapshot, snapshot phải được cấp và bảo vệ rõ, có thời hạn và phạm vi; không biến nó thành quyền vô hạn.

### Export và download

Grant chỉ có `report:read` **không cấp** `report:export`. Export còn cần quyền trên từng bản ghi, field/PII policy, giới hạn số lượng và assurance tùy loại dữ liệu. Nếu actor đã được cấp `report:export` theo một policy riêng, job và file kết quả vẫn là tài nguyên cần bảo vệ: quyền tạo file, chạy export, xem trạng thái và tải file có thể là những quyết định riêng.

Một signed URL tồn tại đến hết hạn có thể tiếp tục tải file sau khi grant gốc bị thu hồi, nếu không có kênh revoke; vì vậy cần TTL phù hợp, storage private và PEP ở đường download khi yêu cầu bảo đảm cao. Không thể thu hồi mọi bản sao dữ liệu **đã tải xuống** chỉ bằng cách xóa grant.

### Batch và collection

Một actor có grant đọc R42 không tự có quyền `GET /reports?all=true` hoặc `POST /reports/bulk-update`. Với tập ID, policy cần chỉ rõ **all-or-nothing** hay **authorized subset**; kiểm tra **từng object** và không dùng grant của ID đầu để cho phép ID còn lại. Tránh response liệt kê ID ngoài quyền tồn tại hay không tồn tại.

### Nested API, ReBAC, GraphQL và webhooks

Nếu R42 nằm trong project P7, việc actor có grant trên **R42** không tự cho phép đọc tất cả project P7, attachment A9 hoặc bình luận C10. Phải xác minh quan hệ parent-child thật và policy kế thừa khi có. GraphQL nested resolvers, subscriptions và webhooks cũng cần giới hạn tenant/resource/field ở nơi phát dữ liệu; không bỏ PEP vì một root query hoặc một webhook dispatcher đã có service credential.

## 16. Audit, quản lý policy và bảo vệ dữ liệu ủy quyền

Delegated authorization cần **truy vết hai chiều**: ai thật sự làm, và người đó đang sử dụng quyền của ai, theo grant nào.

| Sự kiện | Dữ liệu audit hữu ích |
|---|---|
| `delegation.requested` | Actor đề nghị cấp, grantor thật, delegatee, tenant/resource/action, yêu cầu hạn dùng |
| `delegation.issued` | Grant ID, người cấp được xác minh, scope thực tế, audience, policy version, kết quả commit |
| `delegation.denied` | Reason code an toàn, điều kiện từ chối, không lưu secret hay nội dung report |
| `delegation.used` | Actor thực tế, original principal, grant ID, target action/resource, tenant, effect của PDP |
| `delegation.revoked` | Ai thu hồi, loại quyền thu hồi, thời điểm, hiệu lực/invalidation |
| `job.executed` / `file.downloaded` | Job/file scope, actor, grant còn hiệu lực hay không, hành động có thực sự hoàn tất |

Ví dụ log sự kiện sử dụng:

```json
{
  "eventType": "delegation.used",
  "requestId": "req-921",
  "actorId": "svc:summary-worker",
  "originalPrincipalId": "an",
  "grantId": "g_802",
  "action": "report:read",
  "tenantId": "alpha",
  "resourceType": "report",
  "resourceId": "R42",
  "audience": "reports-api",
  "policyVersion": "delegation-v3",
  "effect": "Permit",
  "reasonCode": "delegated_report_read"
}
```

Đây là nội dung audit ví dụ. Không log bearer token, mTLS private key, refresh token, OTP, link ký, toàn bộ file xuất hoặc thông tin cá nhân nhạy cảm ngoài mục đích kiểm toán. Với tenant/resource identifier nhạy cảm, hạn chế người xem audit và thời hạn lưu.

### Khi thay đổi policy

Nếu policy mới bỏ quyền `report:delegate_read` của một nhóm hoặc thêm ràng buộc MFA, phải xác định **grant đang tồn tại được xử lý thế nào**. Các chiến lược gồm đánh giá lại theo policy mới, tăng authorization epoch rồi invalidate, hoặc revoke/reissue grant cũ. Không âm thầm giữ `Permit` cache khi nguồn entitlement/policy đã đổi.

Chính sách `can_delegate` nên được quản trị riêng với `can_use` và `can_redelegate`; quản trị viên có thể có quyền **thu hồi** nhưng không được tự đọc nội dung report. Tách trách nhiệm giúp hạn chế người vận hành dùng quyền quản lý grant làm đường truy cập dữ liệu.

### Những thông số cần giám sát

Theo dõi số grant đang hiệu lực/hết hạn/sắp hết hạn, tỉ lệ cấp bị từ chối, sử dụng sai tenant/audience, mismatch actor, revocation lag, lỗi PIP/issuer, graph query quá sâu, bất thường về export và các quyết định `Indeterminate`. Audit phải cho phép điều tra mà không biến hệ thống log thành kho tập trung chứa chính dữ liệu được bảo vệ.

## 17. Ma trận kiểm thử Delegated authorization

Thiết lập thử nghiệm:

- `alpha` chứa report `R42` owner An, `R99` owner Bình; `beta` chứa `B17`. Một số resource có classification `restricted`.
- An active trong `alpha`, có `report:read` và `report:delegate_read` đối với R42.
- `svc:summary-worker` là actor active được đăng ký cho `alpha`, clearance `internal`, có credential riêng.
- Grant `G1` cho đúng actor đọc **R42** trong một giờ, audience `reports-api`, không re-delegate.
- User Lan không là owner R42; grant `G2` bị revoke; quyền owner/entitlement có thể thay đổi trong quá trình test.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| A01 | An cấp G1 read R42 cho actor hợp lệ, hạn trong giới hạn | Tạo grant, audit đúng scope |
| A02 | Actor có credential riêng hợp lệ và G1, đọc R42 ở alpha | `Permit` khi đủ mọi điều kiện hiện hành |
| A03 | Actor có G1 nhưng gọi `report:update` R42 | `Deny`, không cập nhật |
| A04 | Actor dùng G1 để đọc R99 | `Deny` dù R99 cùng tenant |
| A05 | Actor dùng G1 để đọc B17 thuộc beta | `Deny` và không lộ metadata beta |
| A06 | Service khác dùng G1, `delegateeId` không khớp actor | `Deny`, ngăn dùng grant đánh cắp |
| A07 | Token/credential không xác thực, actor tự khai `X-Actor` | `Deny` trước khi dùng grant |
| A08 | Client tự ghi `X-Acting-As: an` | Không trở thành bằng chứng principal |
| A09 | Grant dành cho `reports-api` bị gửi tới `billing-api` | Từ chối vì audience không khớp |
| A10 | Token hết hạn, chữ ký sai, issuer/audience không hợp lệ | Từ chối, không fallback sang trust client claims |
| A11 | G1 chưa đến `validFrom` hoặc đã quá `expiresAt` | `Deny` |
| A12 | G1 bị revoke trước hạn | Quyết định mới không cấp quyền theo cam kết thu hồi |
| A13 | An mất `report:delegate_read` sau khi cấp G1 | `Deny` theo mô hình continuous authority |
| A14 | An mất ownership R42 | G1 không còn đường thẩm quyền trong policy mẫu |
| A15 | Actor bị khóa hoặc mất tenant eligibility | `Deny` |
| A16 | Tenant alpha bị suspend/không còn có thể phục vụ | Không dùng grant để vượt tenant policy |
| A17 | R42 đổi classification thành `restricted`, actor clearance internal | `Deny` theo ABAC |
| A18 | Scope grant chỉ đọc title/status, API cố trả PII hoặc attachment | Không trả field/đối tượng ngoài quyền |
| A19 | An có read R42 nhưng không có quyền delegate | Không thể phát grant chỉ dựa vào can_read |
| A20 | Grantor cố phát quyền delete/export khi policy chỉ cho read | Không tạo grant quyền rộng hơn |
| A21 | Grantor cố cấp hạn ba ngày khi tối đa hai giờ | Từ chối hoặc chuẩn hóa hạn theo hợp đồng an toàn |
| A22 | Client gửi `grantorId`, `tenantId`, `ownerId` giả trong body | Server chỉ dùng nguồn đã xác minh |
| A23 | Hai yêu cầu cấp grant đồng thời lúc R42 đổi owner | Không commit grant trái quyền theo nhất quán đã chọn |
| A24 | Actor dùng G1 để tạo grant mới cho Lan | `Deny` vì non-transitive |
| A25 | Re-delegation có chu trình/độ sâu vượt giới hạn | Fail closed; không vòng lặp vô hạn |
| A26 | Parent grant bị revoke trong mô hình multi-hop | Các grant con phụ thuộc mất hiệu lực |
| A27 | Actor có hai grant độc lập; một grant bị revoke | Chỉ đường bị thu hồi mất hiệu lực nếu grant kia vẫn hợp lệ |
| A28 | Cache còn `Permit` sau revoke hoặc hết hạn | Không tiếp tục cấp quyền trái cam kết |
| A29 | PIP membership/grant store timeout hoặc grant sai schema | `Indeterminate`, PEP chặn và không có side effect |
| A30 | Worker dùng service credential nhưng không có G1 hợp lệ | Không đọc R42 chỉ nhờ service identity |
| A31 | Export/download file trên cơ sở grant chỉ `report:read` | Từ chối hành động không được cấp riêng |
| A32 | Batch gồm R42 và R99 chỉ có grant R42 | Không đọc/xuất R99; xử lý batch theo hợp đồng |
| A33 | Nested GraphQL resolver đọc attachment của R42 | Kiểm tra quyền riêng của attachment nếu policy yêu cầu |
| A34 | Actor/principal thay đổi tenant context trong request chậm | Không dùng grant alpha cho resource tenant khác |
| A35 | Grant ID đoán được và API xem metadata grant của người khác | Không lộ grant/đối tượng nếu thiếu quyền quản trị |
| A36 | Revoke thành công nhưng UI/job vẫn gọi API với grant cũ | Không được `Permit` khi điều kiện thu hồi có hiệu lực |
| A37 | Policy version đổi làm G1 không tương thích | Xử lý theo migration/revocation; không bỏ check version |
| A38 | Audit gửi sự kiện `Permit` nhưng DB/file operation thất bại | Audit phân biệt decision và outcome thực tế |

**Bộ test phải xác minh dữ liệu thật**, không chỉ mã HTTP: nội dung JSON/CSV, các dòng DB thay đổi, file/job được tạo, signed URL, trạng thái grant và audit. Cần có cả ca **Permit hợp lệ** để tránh test suite “đạt” chỉ vì hệ thống luôn trả từ chối.

### Unit test TypeScript cho grant một bước

```ts
// Giả định import các kiểu/hàm từ mục 9, expect của Jest/Vitest.
const NOW = 1_800_000_000_000;
const ctx: TrustedContext = {
  tenantId: "alpha", audience: "reports-api", nowMs: NOW,
};
const principal: OriginalPrincipal = {
  id: "an", active: true, memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["report:read", "report:delegate_read"],
  },
  clearance: "restricted",
};
const actor: VerifiedActor = {
  id: "svc:summary-worker", kind: "service", active: true,
  eligibleTenantIds: ["alpha"], clearance: "internal",
};
const report: Report = {
  id: "R42", tenantId: "alpha", ownerId: "an",
  classification: "internal", status: "draft", version: 12,
};
const grant: ReadDelegation = {
  id: "g-802", grantorId: "an", delegateeId: actor.id,
  tenantId: "alpha", resourceType: "report", resourceId: "R42",
  permission: "report:read", audience: "reports-api",
  validFromMs: NOW - 1_000, expiresAtMs: NOW + 60_000,
  revokedAtMs: null, parentGrantId: null,
  policyVersion: "delegation-v3",
};

expect(authorizeIssueReadDelegation(
  principal, actor, report, ctx, NOW + 60_000,
).effect).toBe("Permit");
expect(authorizeIssueReadDelegation(
  { ...principal, permissionsByTenant: { alpha: ["report:read"] } },
  actor, report, ctx, NOW + 60_000,
).effect).toBe("Deny");
expect(authorizeIssueReadDelegation(
  principal, actor, report, ctx, NOW + 3 * 60 * 60_000,
).effect).toBe("Deny");

expect(authorizeDelegatedRead(
  principal, actor, report, grant, ctx,
).effect).toBe("Permit");
expect(authorizeDelegatedRead(
  principal, { ...actor, id: "svc:other" }, report, grant, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, { ...report, id: "R99" }, grant, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, report, { ...grant, revokedAtMs: NOW - 100 }, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, report, { ...grant, expiresAtMs: NOW - 1 }, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, { ...report, ownerId: "binh" }, grant, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, { ...report, classification: "restricted" }, grant, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, report, { ...grant, policyVersion: "delegation-v2" },
  ctx,
).effect).toBe("Deny");
```

Ví dụ kiểm tra policy version không tương thích. **Grant có `parentGrantId` khác `null` bị từ chối** theo policy một bước; vì type `ReadDelegation` cố ý chỉ nhận `null`, muốn mô phỏng dữ liệu mạng sai schema cần test riêng tại lớp parser/validator `unknown`, không ép kiểu để coi dữ liệu không tin cậy là hợp lệ. Integration test còn phải chứng minh actor authentication, issuer/token verification, grant store, SQL tenant scoping, revocation/invalidation, parent chain và PEP ở mọi endpoint đều hoạt động thực tế.

## 18. Bài tập tình huống: Dịch vụ tổng hợp báo cáo thay người dùng

Một hệ thống SaaS có tenant `north` và `south`. Mai là owner báo cáo `R10` ở north, có `report:read` và `report:delegate_read`. Bình có quyền đọc báo cáo `R11` nhưng **không** có quyền delegate. Dịch vụ `svc:summary` được phép thực hiện công việc tổng hợp cho các tenant mà nó đã đăng ký, nhưng không có quyền tự đọc mọi báo cáo.

Mai cấp grant `G10` cho `svc:summary` với action `report:read` trên `R10` trong một giờ, audience `reports-api`. Dịch vụ tạo một job. Sau đó:

1. Một tác nhân khác gửi `{"onBehalfOf":"mai","grantId":"G10","reportId":"R11"}` tới summary API.
2. Worker cố dùng G10 để đọc `R10`, rồi đọc attachment `A9` chứa dữ liệu riêng.
3. Mai chuyển quyền sở hữu R10 cho Nam trong lúc job chờ xử lý.
4. Người dùng đổi active tenant từ north sang south; worker được lập trình đọc `session.activeTenantId` hiện tại.
5. Grant bị revoke nhưng một bản `Permit` cache vẫn tồn tại.
6. Worker muốn xuất file CSV và đưa link tải cho một người dùng khác.

**Câu hỏi cần giải quyết:**

1. Phân biệt actor, principal, resource owner, issuer và protected API trong từng bước.
2. Vì sao `onBehalfOf` và grant ID client đưa ra không đủ? Cần những bằng chứng nào để ngăn giả mạo?
3. G10 được cấp những quyền nào? Có cho đọc R11, attachment A9, export hoặc chuyển owner không?
4. Sau khi owner R10 đổi, trong mô hình continuous authority việc dùng grant phải ra sao? Điểm kiểm tra nào chịu trách nhiệm?
5. Tenant context của job phải được lưu và xác minh ở đâu? Vì sao không lấy active tenant hiện hành của phiên khi worker chạy?
6. Một cached `Permit` được phép sống đến bao giờ? Cần gì để revoke trước hạn có hiệu lực theo cam kết?
7. Thiết kế quyền tạo file, job và download như những action/tài nguyên riêng; chỉ rõ field policy và signed URL có giới hạn gì.
8. Đề xuất ít nhất tám test HTTP/DB/queue và audit, gồm ca thành công, actor mismatch, owner đổi, cross-tenant, timeout và replay.

**Gợi ý:** G10 cho phép một actor cụ thể đọc một report cụ thể trong một tenant/audience và thời hạn cụ thể. Nó không thay identity của Mai, không cho dịch vụ dùng quyền hệ thống rộng và không tự mở attachment hay export. Worker phải dùng scope job đã xác minh, đánh giá lại grant theo policy tại lúc chạy, không sử dụng tenant mutable hoặc cached `Permit` đã quá hiệu lực. Thu hồi ở server không thể lấy lại mọi bản sao file đã được tải.

## 19. Checklist triển khai và ghi nhớ

Trước khi đưa delegated authorization vào production, xác nhận:

1. **Hai danh tính rõ:** actor thực tế và original principal/grantor đều được ghi nhận theo nguồn xác thực; không nhận `onBehalfOf` tự khai.
2. **Quyền cấp riêng:** `can_delegate` khác `can_use`; kiểm tra grantor, tenant, owner/ACL và action thực sự được phép chuyển giao.
3. **Grant hẹp:** actor cụ thể, resource cụ thể, action, tenant, audience, thời hạn, field/purpose, depth và giới hạn context rõ ràng.
4. **Không khuếch đại:** grant con không rộng hơn grant cha; mặc định không cho re-delegation nếu không cần.
5. **Tách credential:** service identity chứng minh actor là ai; grant/token hợp lệ chứng minh actor được thay mặt principal trong phạm vi nào.
6. **PEP/PDP trên server:** kiểm tra token/issuer/audience, grant, permission, resource thật, membership, classification và session; lỗi PIP/timeout không tạo `Permit`.
7. **Chính sách nguồn hiện hành:** biết khi nào owner/role/tenant/entitlement thay đổi sẽ làm grant mất hiệu lực và cam kết độ mới được thực hiện thế nào.
8. **Thu hồi thực sự:** trạng thái grant, expiry, cache key, TTL, invalidation/revision và token lifecycle phù hợp; không hứa thu hồi tức thời khi chỉ có bearer token tự chứa dài hạn.
9. **Chống confused deputy:** worker và downstream API không coi credential dịch vụ toàn quyền là permission của user; kiểm tra actor/tenant/action/object.
10. **Bảo vệ mọi đường:** REST, GraphQL, batch, nested object, export, queue, webhook, file storage và download đều giữ scope.
11. **Audit đầy đủ:** ghi actor + principal + grant + action + resource + tenant + decision và kết quả thực thi, không lưu secret hay dữ liệu bị từ chối.
12. **Test âm tính và đồng thời:** actor khác, resource khác, tenant khác, audience khác, sai thời hạn, revoke, owner đổi, graph cycle, PIP lỗi và concurrency không thể vượt quyền.

**Ghi nhớ:** **Delegated authorization cho phép một actor hành động bằng thẩm quyền được cấp hẹp từ principal, không cho actor trở thành principal hoặc nhận toàn bộ role của họ.** Một quyết định an toàn phải kiểm tra **ai đang hành động, thay mặt ai, với grant nào, để làm action gì, trên đúng resource nào, trong tenant/audience/context nào, và nguồn quyền còn hiệu lực không**. PEP chỉ thực thi khi PDP có `Permit` đáng tin, với attribute từ PIP và policy được PAP quản trị. Giới hạn quyền, truy vết hai danh tính, thu hồi nhất quán và kiểm thử BOLA/confused deputy giúp ngăn delegated access trở thành đường leo thang đặc quyền.
