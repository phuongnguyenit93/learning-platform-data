# Giới hạn hành động khi impersonation — Quyền hỗ trợ không phải toàn quyền người dùng

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định phân quyền phải xét **principal, action, resource và context**, kết hợp RBAC, ABAC, quyền cấp đối tượng, tenant và thực thi tại server. Chương **Impersonation** đề cập việc nhân viên hỗ trợ, quản trị viên hoặc một service được phép hoạt động trong **ngữ cảnh một người dùng khác**. Bài **Giới hạn hành động** tập trung vào rào chắn quan trọng: **mở phiên impersonation không đồng nghĩa được thực hiện mọi quyền của target**.

Sau bài học, bạn có thể:

1. Phân biệt **actor thật**, **subject/target được impersonate**, **effective principal**, session và mục đích hỗ trợ; giữ được hai danh tính trong authorization và audit.
2. Xây dựng **action allowlist**, mandatory deny và giới hạn theo **tenant, resource, field, thời gian, ticket, purpose**.
3. Kết hợp quyền **impersonation.start** của actor, quyền của target trên resource và **action restriction** của phiên bằng chính sách fail closed.
4. Ngăn leo thang quyền qua payment, credential, MFA, role assignment, export, webhook, file download, bulk API và background job.
5. Thiết kế phiên ngắn hạn có khả năng revoke, chống nested impersonation, replay và đổi target/scope trái quyền.
6. Dùng TypeScript, SQL, sơ đồ, audit, ma trận kiểm thử và bài tập để thực thi action restrictions ở PEP của server.

## 1. Impersonation giải quyết vấn đề gì?

Một nền tảng SaaS có tenant **north**. User **usr-an** báo lỗi hiển thị danh sách đơn hàng. Nhân viên hỗ trợ **sup-binh** được cấp quyền mở phiên impersonation 10 phút để tái hiện vấn đề mà user đang gặp.

Một thiết kế yếu chỉ thay **currentUserId = usr-an** trong session rồi dùng toàn bộ quyền của usr-an. Khi đó support có thể vô tình hoặc cố ý:

- Phát hành thanh toán hoặc hoàn tiền, sửa thông tin ngân hàng.
- Đổi email đăng nhập, mật khẩu, MFA hoặc tạo API token.
- Cấp role admin, tạo share link, thêm integration/webhook.
- Xuất toàn bộ dữ liệu nhạy cảm mà usr-an được xem.
- Tạo job bất đồng bộ tiếp tục chạy khi phiên đã hết hạn.

**Mục đích hỗ trợ là xem/tái hiện vấn đề trong phạm vi đã phê duyệt, không phải kế thừa không giới hạn mọi quyền của user.**

Một phiên minh họa:

~~~text
actor = support:sup-binh
target = user:usr-an
tenant = north
purpose = ticket:TCK-2049
allowedActions = [
  orders.list,
  orders.read_summary,
  ui.preferences.read
]
expiresIn = 10 minutes

orders.list               -> có thể PERMIT
orders.update             -> DENY
payment.release           -> DENY
account.mfa.disable       -> DENY
orders.export             -> DENY
impersonation.extend      -> DENY
~~~

Ngay cả khi usr-an có quyền **payment.release**, phiên impersonation support vẫn phải DENY action đó.

### 1.1. Thuật ngữ

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Actor** | sup-binh | Principal thực đã xác thực và thao tác |
| **Subject/target** | usr-an | User được mô phỏng trong phiên |
| **Effective principal** | usr-an trong luồng đọc dữ liệu | Quyền user dùng làm đầu vào, không xóa danh tính actor |
| **Impersonation session** | imp-903 | Quyền hỗ trợ được cấp có giới hạn, hết hạn và có thể thu hồi |
| **Purpose/ticket** | TCK-2049 | Lý do nghiệp vụ được xác minh bởi server |
| **Resource** | order-81 | Object thật đang được thao tác |
| **PEP** | API/middleware server | Nơi từ chối/thực thi action |
| **PDP/PIP/PAP** | Policy service, identity/resource source, policy administration | Quyết định, cung cấp thuộc tính và quản lý policy |

**Một trường userId không đủ** cho impersonation nếu nó xóa danh tính actor thật khỏi log, kiểm tra và quyền thu hồi.

### 1.2. Không yêu cầu mật khẩu hoặc OTP của target

Hỗ trợ đúng cách không đòi nhân viên biết mật khẩu, MFA OTP, recovery code, refresh token hay session cookie của user. Actor xác thực bằng tài khoản riêng, rồi **server cấp context có giới hạn** cho một phiên được phê duyệt. Chia sẻ credential của target khiến khó truy cứu ai thực hiện action và khó thu hồi riêng quyền impersonation.

## 2. Điều kiện để một action được PERMIT

Một cách mô tả:

~~~text
PERMIT(actor, target, action, resource, context, session) ONLY IF

  actorAuthenticatedAndActive(actor)
  AND targetExistsAndEligible(target)
  AND sessionValidForActorAndTarget(session, actor, target)
  AND actorMayImpersonateTarget(actor, target, session.scope)
  AND targetMayPerform(action, resource, trustedContext)
  AND actionExplicitlyAllowedInSession(action, session)
  AND noMandatoryImpersonationDeny(action, resource)
  AND resourceTenantAndScopeVerified(resource, session, target)
  AND purposeAndABACConditionsSatisfied(session, context)
  AND obligationsSatisfied(session, action, resource)
~~~

Nhìn theo tập quyền:

~~~text
Allowed under impersonation
  ⊆ quyền hiện hành của target trên resource
  ∩ hành động được session cho phép
  ∩ phạm vi actor được phép hỗ trợ target
  ∩ các điều kiện tenant/object/field/purpose/context
  - mandatory DENY
~~~

**Phạm vi actor được phép impersonate** khác với permission nghiệp vụ actor có khi dùng tài khoản riêng. Support có thể được cấp quyền **xem tóm tắt trong ngữ cảnh user** mà bình thường họ không có, nhưng chỉ theo chính sách hỗ trợ được duyệt và có data minimization. Ngược lại, actor có role admin không tự biến phiên support thành quyền admin.

### 2.1. Hai quyết định không thể gộp

**Quyết định A:** sup-binh có được **impersonation.start** với target usr-an trong tenant north cho ticket này không?

**Quyết định B:** trong phiên đã cấp, sup-binh có được thực hiện **orders.read_summary** hoặc **payment.release** trên object cụ thể không?

Một PERMIT cho A **không bao gồm** PERMIT cho B. B vẫn phải kiểm tra tại server, theo từng request và đúng resource.

### 2.2. Quyền target là giới hạn trên

Nếu usr-an không được đọc order-99 ở tenant south, sup-binh cũng không được đọc order-99 qua phiên impersonation usr-an. Nếu usr-an có quyền cập nhật order nhưng phiên chỉ allow đọc, update vẫn DENY.

Muốn tra cứu dữ liệu mà target **không được phép** xem để hỗ trợ điều tra, phải có **permission/workflow điều tra riêng**, không giả danh target rồi vượt quyền target.

## 3. Phân loại hành động theo mức ảnh hưởng

Không thể dựa vào HTTP GET là an toàn, POST là nguy hiểm. Cần xét **semantics và dữ liệu được tiết lộ hay thay đổi**.

| Nhóm hành động | Ví dụ | Chính sách phiên support thông thường |
| --- | --- | --- |
| **Read UI metadata** | menu.read, ui.preferences.read | Có thể allow đúng scope |
| **Read summary** | orders.list, orders.read_summary | Có thể allow với projection |
| **Read sensitive field** | payroll.salary.read, customer.private_note.read | DENY mặc định, trừ policy/data scope riêng |
| **Search/filter** | customer.search, invoice.count | Chỉ allow khi tránh lộ count/facet/snippet |
| **Low-risk UI action** | ui.layout.preview | Có thể allow dù dùng POST nếu không gây side effect đáng kể |
| **Business mutation** | invoice.submit, order.update | DENY mặc định hoặc workflow riêng rõ |
| **Destructive** | data.delete, tenant.close | Mandatory DENY trong phiên chuẩn |
| **Finance** | payment.approve, payment.release, refund.issue | Mandatory DENY; giữ SoD |
| **Identity/credential** | password.change, mfa.disable, api_key.create | Mandatory DENY; dùng quy trình xác minh user riêng |
| **Permission/admin** | roles.assign, owner.transfer | Mandatory DENY |
| **Bulk/export** | customer.export, document.bulk_download | DENY mặc định; dễ khuếch đại rò dữ liệu |
| **Persistent capability** | share_link.create, webhook.create, oauth.grant | DENY trừ workflow ủy quyền riêng |
| **Impersonation control** | impersonation.extend, switch_target, start_nested | Không được tự thực hiện từ phiên hiện tại |
| **Audit/security tampering** | audit.delete, alerts.disable | Mandatory DENY |
| **Scheduling** | report.schedule, job.enqueue | DENY hoặc policy rõ cho hành động sau khi phiên hết hạn |

Đây là **bảng minh họa**, không phải đặc tả chung mọi nền tảng. Catalog action phải do server/PAP quản lý theo hành vi thực, không chỉ theo tên endpoint.

### 3.1. GET có thể rất nhạy cảm

Một GET có thể trả **signed download URL**, dữ liệu PII, recovery code hoặc file export. Một API search có thể tiết lộ thông tin qua count, facet, sort, auto-complete hoặc snippet ngay khi response không có object bí mật.

Vì vậy action taxonomy phải bao phủ cả **read-field, filter, aggregate, export, signed URL và async job**.

### 3.2. Dùng allowlist, không chỉ denylist

Sai về nguyên tắc:

~~~text
allow all target actions EXCEPT payment.release and password.change
~~~

Khi hệ thống thêm action mới như **billing.bank_account.verify**, nó có thể mặc nhiên được mở.

Tốt hơn:

~~~text
allow only [orders.list, orders.read_summary, ui.preferences.read]
AND always deny [credentials.*, payments.*, roles.*, impersonation.*]
AND default deny unknown actions
~~~

**Allowlist cần dựa trên action catalog có version**; denylist bắt buộc bổ sung chặn hành động nhạy cảm ngay cả khi cấu hình bị sai. Không dùng chuỗi wildcard do client gửi làm danh sách quyền.

## 4. Action matrix theo một tình huống hỗ trợ

Với ticket **TCK-2049** hỗ trợ usr-an, phiên có allowlist ba action đọc.

| Action | Target có grant? | Trong session allowlist? | Điều kiện khác | Kết quả |
| --- | --- | --- | --- | --- |
| orders.list tại north | Có | Có | Ticket/session hợp lệ | Có thể PERMIT |
| orders.read_summary order-81 | Có | Có | Object đúng scope | Có thể PERMIT |
| orders.read_summary order-s-99 tại south | Không | Có | Tenant khác | DENY |
| orders.update order-81 | Có | Không | Chỉ cấp read | DENY |
| payment.release | Có | Không | Hard deny | DENY |
| account.mfa.disable | Có như self-service | Không | Security hard deny | DENY |
| orders.export | Có | Không | Bulk/export không được cấp | DENY |
| ui.preferences.read | Có | Có | Field projection hợp lệ | Có thể PERMIT |
| impersonation.extend | N/A | Không | Privileged operation riêng | DENY |
| impersonation.switch_target | N/A | Không | Chặn target switching | DENY |

“Có thể PERMIT” không có nghĩa bỏ qua policy object/tenant/field. Mọi điều kiện bắt buộc vẫn phải được xác minh.

### 4.1. Property projection là phần của giới hạn hành động

**orders.read_summary** có thể trả **id, status, createdAt**, nhưng không được tự trả **paymentCardToken, customerPrivateNote, billingBankAccount**. Nếu serialized ORM entity có thêm field mới, field đó không được tự xuất hiện trong response.

Phải dùng **DTO allowlist** hoặc serializer có field authorization, không chỉ ẩn tab ở UI.

### 4.2. Scope, purpose, expiry

Một record server-side minh họa:

~~~json
{
  "sessionId": "imp-903",
  "actorPrincipalId": "sup-binh",
  "subjectPrincipalId": "usr-an",
  "tenantId": "north",
  "ticketId": "TCK-2049",
  "purpose": "reproduce-orders-list-bug",
  "allowedActions": [
    "orders.list",
    "orders.read_summary",
    "ui.preferences.read"
  ],
  "resourceScope": {"type": "tenant", "id": "north"},
  "policyVersion": "imp-policy-v8",
  "status": "active",
  "expiresAt": "2026-11-28T12:20:00Z"
}
~~~

**Đây không phải request body hoặc client-signed token**. Actor, target, ticket, tenant, allowlist, status, purpose và expiry đều phải đến từ hệ thống có thẩm quyền. Không để client tự sửa các trường này sau khi cấp phiên.

## 5. Kiểm tra khi bắt đầu impersonation

Một phiên chỉ được tạo sau khi kiểm tra actor thật và mục đích:

~~~mermaid
sequenceDiagram
    participant S as Support actor
    participant I as Session service
    participant P as PDP
    participant T as Ticket / Approval PIP
    participant L as Audit

    S->>I: Start impersonation for usr-an
    I->>I: Authenticate actor + step-up
    I->>T: Verify ticket, assignment, scope
    T-->>I: Trusted approval & purpose
    I->>P: authorize impersonation.start
    P-->>I: PERMIT / DENY / INDETERMINATE
    alt PERMIT
      I->>I: Create short-lived restricted session
      I->>L: actor/target/tenant/ticket/audit
      I-->>S: Opaque restricted session handle
    else Not PERMIT
      I->>L: Record denied attempt
      I-->>S: Denied
    end
~~~

Cần xác minh:

1. **Actor** đã đăng nhập bằng danh tính riêng, còn active, đủ MFA/step-up.
2. **Impersonation permission** của actor trong tenant/target scope; role support chung không đủ.
3. **Target** tồn tại và đủ điều kiện; có thể cấm impersonation security admins, tenant owners, finance approvers hoặc tài khoản rủi ro cao.
4. **Ticket/consent/approval** đúng policy, đang mở, thuộc actor/tenant và có lý do được cấp.
5. **Action package** là tập tối thiểu, không mặc định mọi permission target.
6. **Resource/field scope** không vượt những gì hỗ trợ thực sự cần.
7. **Lifespan** ngắn, có absolute expiry, idle timeout, revoke và không tự extend/switch target.
8. **Audit/notification** có actor và target thật, theo chính sách riêng tư và nhu cầu minh bạch.

Một admin tài chính ở tenant không tự có quyền impersonate mọi tài khoản; **admin role ≠ impersonation.start** nếu policy không cho phép.

## 6. Runtime PEP phải kiểm tra từng action

~~~mermaid
flowchart TD
    A["Request có restricted session"] --> B["Verify token/handle, binding, expiry"]
    B --> C{"Session còn active?"}
    C -->|"Không"| X["DENY / fail closed"]
    C -->|"Có"| D["Resolve actor, target, resource thật"]
    D --> E{"Action in allowlist và không hard deny?"}
    E -->|"Không"| X
    E -->|"Có"| F["Check actor still eligible + ticket/purpose"]
    F --> G["Check target permission RBAC/ABAC/ReBAC/ACL"]
    G --> H["Tenant/object/field scope + obligations"]
    H --> I{"All conditions PERMIT?"}
    I -->|"Không/unknown"| X
    I -->|"Có"| J["Execute restricted operation"]
    J --> K["Audit actor + target + action + outcome"]
~~~

PEP phải **ánh xạ endpoint/operation sang action nghiệp vụ do server định nghĩa**. Nếu client gửi body **action=orders.list** rồi truy cập route export, server vẫn phải coi thao tác đó là **orders.export**.

### 6.1. Ràng buộc bắt buộc thắng PERMIT từ target

Một PDP trả PERMIT cho target usr-an thực hiện payment.release **không được làm mất hard-deny của phiên impersonation**. Nếu policy engine có nhiều rule combining, cần thiết kế ràng buộc impersonation như một **mandatory guard** tại PEP, không phụ thuộc vào rule PERMIT rộng.

### 6.2. Thiếu dữ liệu không làm mở quyền

Nếu session store, ticket service, PDP, PIP hoặc resource store lỗi, **không tự suy** actor còn được hỗ trợ hoặc target còn grant. Kết quả **INDETERMINATE/unknown** phải khiến action được bảo vệ **không được thực thi**, thường trả lỗi tạm thời/forbidden theo API contract.

## 7. Kiến trúc session/capability không làm mất actor

Một phiên impersonation cần được ràng buộc với cả **actor thật** và **target**. Có hai cách phổ biến:

1. **Opaque handle + server-side session record:** request dùng handle khó đoán; backend đọc bản ghi có actor, subject, tenant, action set, expiry, ticket, status và policy version. Dễ revoke trung tâm, nhưng cần kiểm soát session store.
2. **Signed short-lived capability/token:** chứa claims đủ ràng buộc, kiểm chữ ký, issuer, audience, thời hạn và key rotation. Nếu cần revoke trước expiry, vẫn phải dùng revocation check/epoch hoặc TTL tương ứng.

Không nhất thiết phải chọn duy nhất một cách; có thể ký reference token và xác minh record server-side. **Không đặt secret hoặc quyền không thể thu hồi dài hạn vào URL**.

### 7.1. Những trường bắt buộc phải kiểm tra

| Thuộc tính | Mục đích | Sai sót cần tránh |
| --- | --- | --- |
| actorPrincipalId | Biết ai đang thao tác | Ghi audit chỉ có target |
| subjectPrincipalId | Target nào được hỗ trợ | Cho phép tự đổi target qua query |
| tenantId | Phạm vi tenant | Dựa vào header client tự khai |
| allowedActions | Action nào có thể gọi | Cho phép wildcard tất cả action |
| resourceScope | Object/project/tenant nào | Không xác minh tenant thật của object |
| issuedAt, expiresAt | Thời hạn | Token không có expiry hoặc hết hạn quá dài |
| sessionId/revocation state | Thu hồi độc lập | Dựa duy nhất vào JWT còn hạn |
| ticketId/purpose | Bối cảnh nghiệp vụ | Ticket đã đóng vẫn còn quyền |
| actorAuthStrength | MFA/step-up | Bỏ điều kiện MFA khi chuyển phiên |
| policyVersion | Biết rule nào áp dụng | Token stale còn dùng sau policy thay đổi |
| approval/consent ref | Bằng chứng khi policy yêu cầu | Client tự gửi approval=true |

Nếu yêu cầu bảo đảm hạn chế đúng **endpoint hành động**, server phải dùng **action cố định** của endpoint, không phải action client lấy từ token rồi tự khai.

### 7.2. Không cho nested impersonation hay session switching

Ví dụ sup-binh đang impersonate usr-an rồi chọn **impersonation.start** tiếp sang usr-admin hoặc tenant south.

**Mặc định DENY**. Nếu thực sự cần hỗ trợ user khác, phải **kết thúc phiên cũ và tạo phiên mới** sau khi actor thật được xác thực/đánh giá lại, gắn ticket và scope mới. Không cho actor đổi target bằng cách sửa local storage, cookie, path, header hoặc query.

Một phiên target user không được dùng để đổi credential của target rồi đăng nhập **như target thật**, vì đó sẽ vượt qua cơ chế hạn chế action và audit.

## 8. Ví dụ TypeScript: API đọc đơn hàng có impersonation guard

Mẫu dưới đây chỉ triển khai **orders.read_summary**. Nó cố ý không tạo một hàm generic “execute any action” dễ bị gọi sai. Một PEP tương đương phải được đặt trên từng endpoint được phép dùng phiên impersonation.

Các dependency phải là thành phần **server-controlled**. Những tên kiểu có chữ **Verified** là hợp đồng lập trình, **không tự bảo đảm** rằng dữ liệu runtime được xác thực.

### 8.1. Interface

~~~typescript
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Actor = {
  id: string;
  active: boolean;
  activeTenantId: string;
  stepUpMfaVerified: boolean;
};

type Subject = {
  id: string;
  active: boolean;
  tenantId: string;
};

type ImpersonationSession = {
  id: string;
  actorId: string;
  subjectId: string;
  tenantId: string;
  ticketId: string;
  status: "active" | "revoked" | "expired";
  allowedActions: readonly string[];
  resourceScope: { type: "tenant"; id: string };
  expiresAtMs: number;
  policyVersion: string;
};

type Order = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  status: "pending" | "paid" | "cancelled";
  createdAt: string;
  deleted: boolean;
  version: number;
  // Có thể còn các thuộc tính nội bộ không được trả cho client.
  paymentCardToken: string | null;
  privateNote: string | null;
};

type OrderSummary = {
  id: string;
  status: Order["status"];
  createdAt: string;
};

interface TrustedDependencies {
  nowMs(): number; // Đồng hồ server
  loadRestrictedSession(handle: string): Promise<ImpersonationSession | null>;
  loadActorFromRealAuthentication(): Promise<Actor | null>;
  loadSubject(subjectId: string, tenantId: string): Promise<Subject | null>;
  ticketStillAuthorized(
    actorId: string, subjectId: string,
    ticketId: string, tenantId: string
  ): Promise<boolean>;
  actorMayImpersonate(
    actor: Actor, subject: Subject, tenantId: string
  ): Promise<Decision>;
  loadOrder(orderId: string, tenantId: string): Promise<Order | null>;
  subjectMayReadOrderSummary(
    subject: Subject, order: Order
  ): Promise<Decision>;
  auditRead(args: {
    sessionId: string;
    actorId: string;
    subjectId: string;
    tenantId: string;
    orderId: string;
    outcome: "permitted" | "denied";
  }): Promise<void>;
}

const ACTION = "orders.read_summary" as const;

const ALWAYS_BLOCKED = new Set([
  "payment.release",
  "payment.approve",
  "account.mfa.disable",
  "credential.reset",
  "roles.assign",
  "orders.export",
  "impersonation.start",
  "impersonation.extend"
]);

function sessionAllowsAction(
  session: ImpersonationSession,
  action: string
): boolean {
  return !ALWAYS_BLOCKED.has(action)
    && session.allowedActions.includes(action);
}
~~~

**ALWAYS_BLOCKED** chỉ là lớp bổ sung **cho action được liệt kê**. Các action nhạy cảm khác vẫn phải nằm ngoài allowlist. Để có chính sách production, dùng **action catalog/version + policy hard deny** được quản lý tập trung; không tự tin rằng mảng minh họa này liệt kê hết mọi nguy cơ.

### 8.2. Enforcement trên một route đọc

~~~typescript
async function readOrderSummaryAsImpersonated(
  handle: string,
  requestedOrderId: string,
  deps: TrustedDependencies
): Promise<OrderSummary | null> {
  const actor = await deps.loadActorFromRealAuthentication();
  if (!actor?.active || !actor.stepUpMfaVerified) return null;

  const session = await deps.loadRestrictedSession(handle);
  if (!session || session.status !== "active") return null;

  const now = deps.nowMs();
  if (!Number.isFinite(now) || now >= session.expiresAtMs) {
    return null;
  }
  if (!session.policyVersion || !session.ticketId) return null;

  // Actor và tenant phải được ràng buộc với session hiện hành.
  if (session.actorId !== actor.id
      || session.tenantId !== actor.activeTenantId
      || session.resourceScope.type !== "tenant"
      || session.resourceScope.id !== session.tenantId) {
    return null;
  }

  // Không dùng action do client truyền.
  if (!sessionAllowsAction(session, ACTION)) return null;

  const subject = await deps.loadSubject(
    session.subjectId, session.tenantId
  );
  if (!subject?.active || subject.tenantId !== session.tenantId) {
    return null;
  }

  if (!await deps.ticketStillAuthorized(
    actor.id, subject.id, session.ticketId, session.tenantId
  )) return null;

  if (await deps.actorMayImpersonate(
    actor, subject, session.tenantId
  ) !== "PERMIT") return null;

  const order = await deps.loadOrder(
    requestedOrderId, session.tenantId
  );
  if (!order || order.deleted || order.tenantId !== session.tenantId) {
    return null;
  }
  if (order.id !== requestedOrderId) return null;

  // Target vẫn phải có permission cho đúng object/action.
  if (await deps.subjectMayReadOrderSummary(
    subject, order
  ) !== "PERMIT") return null;

  // Chỉ trả projection được phép, không trả raw ORM entity.
  const summary: OrderSummary = {
    id: order.id,
    status: order.status,
    createdAt: order.createdAt
  };

  await deps.auditRead({
    sessionId: session.id,
    actorId: actor.id,
    subjectId: subject.id,
    tenantId: session.tenantId,
    orderId: order.id,
    outcome: "permitted"
  });
  return summary;
}
~~~

### 8.3. Những ranh giới ví dụ chưa tự bảo đảm

1. **loadActorFromRealAuthentication** lấy actor từ phiên đăng nhập thực, không từ subject trong impersonation token. Nếu xác thực bên ngoài không kiểm đúng actor, toàn bộ phép kiểm sai.
2. **loadRestrictedSession** phải xác minh handle/token, issuer/audience, session ID, revocation và việc session thuộc actor. String handle không chứng minh đáng tin nếu chỉ parse JSON.
3. **actorMayImpersonate** xét grant hỗ trợ hiện hành trong scope và điều kiện bắt buộc; không phải boolean client có thể gửi.
4. **subjectMayReadOrderSummary** phải xét RBAC/ABAC/ReBAC/ACL, owner, tenant, object trạng thái và các mandatory DENY thực. Nếu PDP lỗi, không coi là PERMIT.
5. **ticketStillAuthorized** phải dùng nguồn ticket có thẩm quyền và chính sách consent/approval nếu cần. Ticket ID có format hợp lệ chưa chứng minh ticket hợp lệ.
6. **Resource scope** chỉ là tenant trong ví dụ; production có thể giới hạn project hoặc một vài order, cần check resource membership trong scope này.
7. **Projection** đã chủ động bỏ paymentCardToken và privateNote. Cần field-level rule nếu ngay cả status hoặc createdAt cũng nhạy cảm theo loại order.
8. **Audit** trong ví dụ chỉ ghi PERMIT. Production phải audit DENY/revoke/session start/end và execution outcome bằng đường an toàn, không đòi request bị từ chối phải đọc dữ liệu ngoài quyền.
9. **Thất bại của audit sink** cần policy rõ: action nhạy cảm có thể yêu cầu audit thành công trước khi thực hiện; không nên thực thi rồi âm thầm bỏ event bắt buộc.
10. **TOCTOU** vẫn tồn tại nếu role, ticket, session hoặc order đổi giữa kiểm tra và trả. Hệ thống phải định nghĩa snapshot/freshness và cơ chế invalidation tương ứng.
11. **Exception từ dependency** phải được handler server chuyển thành fail closed/lỗi tạm; không fallback sang đường đọc raw order.
12. **Code cố tình chỉ minh họa read**. Việc cho phép write cần transaction, data validation, SoD và obligations phù hợp chứ không chỉ thêm action vào allowlist.

### 8.4. Trường hợp bị từ chối

Không an toàn:

~~~typescript
// SAI: user context từ impersonation bị dùng cho mọi route.
const effectiveUserId = req.impersonatedUserId ?? req.realUserId;
await payments.release(effectiveUserId, req.body.paymentId);
~~~

Bảo vệ phải nằm ở PEP của route **payment.release**:

~~~typescript
// Pseudocode: decision từ một authorization service tin cậy.
// Không có PERMIT -> không gọi money movement handler.
const decision = await authorization.check({
  actor: realAuthenticatedActor,
  subject: validatedImpersonationSubjectOrSelf,
  action: "payment.release",
  resource: verifiedPayment,
  impersonationSession: validatedRestrictedSession
});
if (decision !== "PERMIT") {
  throw new Error("access_denied");
}
~~~

Trong chính sách mẫu này, **payment.release luôn bị DENY nếu đang impersonate**, kể cả actor là admin và target có quyền release. Tuyến tiền phải dùng workflow người dùng thật hoặc service authorization được cấp rõ, không tái sử dụng phiên support.

## 9. SQL: kiểm tra quyền đọc đơn hàng từ phiên đã hạn chế

Giả sử ứng dụng có:

~~~text
impersonation_sessions(
  id, actor_id, subject_id, tenant_id,
  ticket_id, status, expires_at
)
impersonation_allowed_actions(session_id, action)
support_grants(tenant_id, actor_id, permission, active)
tickets(id, tenant_id, assignee_id, status)
tenant_users(tenant_id, user_id, active)
orders(id, tenant_id, owner_user_id, status, created_at, deleted_at)
order_grants(tenant_id, order_id, principal_id, action, active)
~~~

Một truy vấn **chỉ** lấy projection tóm tắt nếu phiên được phép gọi **orders.read_summary** và target có quan hệ owner hoặc ACL đọc:

~~~sql
-- $1: verified session identifier, sau khi check handle/token
-- $2: authenticated real actor ID từ server
-- $3: requested order ID (client chỉ chọn đối tượng)
SELECT o.id, o.status, o.created_at
FROM impersonation_sessions AS s
JOIN tickets AS t
  ON t.id = s.ticket_id
 AND t.tenant_id = s.tenant_id
 AND t.assignee_id = s.actor_id
 AND t.status = 'open'
JOIN tenant_users AS target_member
  ON target_member.tenant_id = s.tenant_id
 AND target_member.user_id = s.subject_id
 AND target_member.active = TRUE
JOIN tenant_users AS actor_member
  ON actor_member.tenant_id = s.tenant_id
 AND actor_member.user_id = s.actor_id
 AND actor_member.active = TRUE
JOIN orders AS o
  ON o.id = $3
 AND o.tenant_id = s.tenant_id
 AND o.deleted_at IS NULL
WHERE s.id = $1
  AND s.actor_id = $2
  AND s.status = 'active'
  AND s.expires_at > CURRENT_TIMESTAMP
  AND EXISTS (
    SELECT 1
    FROM support_grants AS sg
    WHERE sg.tenant_id = s.tenant_id
      AND sg.actor_id = $2
      AND sg.permission = 'impersonation.start'
      AND sg.active = TRUE
  )
  AND EXISTS (
    SELECT 1
    FROM impersonation_allowed_actions AS aa
    WHERE aa.session_id = s.id
      AND aa.action = 'orders.read_summary'
  )
  AND (
    o.owner_user_id = s.subject_id
    OR EXISTS (
      SELECT 1 FROM order_grants AS og
      WHERE og.tenant_id = o.tenant_id
        AND og.order_id = o.id
        AND og.principal_id = s.subject_id
        AND og.action = 'orders.read_summary'
        AND og.active = TRUE
    )
  );
~~~

Đây là **SQL học tập** chỉ xét **một action đọc** theo owner/direct grant. Nó không mô hình hóa đầy đủ policy action restrictions, group/role hierarchy, DENY, ABAC, consent, target classifications, exception workflow, rate limit, session policy version, ticket policy phức tạp hay revocation ở cache ngoài DB.

**Không dùng query này như authorization engine tổng quát.** Cần kết hợp PEP/PDP đủ điều kiện và data access transaction/snapshot phù hợp. Câu query cố ý không trả các cột nhạy cảm; điều đó hỗ trợ **data minimization**, nhưng không bảo đảm các endpoint khác đã an toàn.

### 9.1. Không để client tự chọn action trong SQL

Sai:

~~~typescript
// SAI: client đặt action=orders.read_summary cho một route export.
const permittedAction = request.body.action;
~~~

Đúng về nguyên tắc:

~~~typescript
// Route handler xác định action từ chức năng đã được định nghĩa.
const permittedAction = "orders.export";
// Session chỉ có orders.read_summary -> DENY trước export.
~~~

Phải có kiểm tra **trên route/handler thực sự thực thi action**. Không coi việc query chứa một permission string là bằng chứng nếu có endpoint khác bỏ kiểm tra.

## 10. Chính sách cho write và side effects

Không phải mọi impersonation đều bắt buộc read-only, nhưng **write nên bị chặn mặc định**. Nếu sản phẩm thật sự cần hỗ trợ thao tác write, phải định nghĩa **hành động rất hẹp**:

- **ui.preferences.reset_layout**: chỉ reset bố cục, không đổi bảo mật hoặc tài sản.
- **draft.comment.add_support_note**: chỉ thêm comment đánh dấu rõ “do support”, không giả người dùng viết.
- **support.resend_non_sensitive_notice**: phải kiểm tra người nhận, loại thông báo, giới hạn rate và không chứa secret.

Không dùng **profile.update** tổng quát nếu payload có thể sửa email, MFA, role hoặc owner. Tách các endpoint và writable property schema rõ ràng.

### 10.1. Ghi phải giữ actor thật trong lịch sử

Nếu support thao tác thay target trong một workflow, record không được chỉ chứa:

~~~text
updatedBy = usr-an
~~~

Cần giữ **actor=sup-binh**, **onBehalfOf=usr-an**, session/ticket ID, scope và timestamp. Nếu có trường “updatedBy” hiện hữu phục vụ UI, phải định nghĩa cách hiển thị để không gán nhầm trách nhiệm cho target.

### 10.2. Không để support tự mở rộng quyền qua mutation

Một support agent có quyền đọc settings rồi gọi API:

~~~json
{
  "profile": {
    "displayName": "An",
    "role": "tenant_admin",
    "mfaEnabled": false
  }
}
~~~

Nếu endpoint mass-assign toàn bộ object, action **profile.update** có thể gián tiếp cấp admin hoặc hạ bảo mật. Cần **field allowlist**, authorization từng property, policy transaction và từ chối toàn bộ payload chứa field trái quyền.

### 10.3. SoD và tài chính

Một target có quyền approve hoặc release payment **không cho support thực hiện thay** trong phiên impersonation vì có thể phá maker–checker, chữ ký nghiệp vụ và trách nhiệm giải trình. Trong trường hợp được phép tự động hóa thanh toán, phải có service/workflow được cấp riêng, kiểm soát phê duyệt và không ngụy trang thành user.

## 11. Export, signed URL và các hành động có hiệu lực sau phiên

Một lỗi tinh vi: phiên impersonation chỉ còn vài phút nhưng actor gọi action tạo **capability dài hạn**.

Ví dụ:

~~~text
imp-903: expires after 10 minutes
  -> POST /reports/export
     -> job scheduled for tomorrow
     -> file download URL valid for 7 days
~~~

Nếu job dùng toàn quyền target hoặc lưu kết quả có dữ liệu nhạy cảm, session expiry **không chặn được hậu quả**.

### 11.1. Những thao tác cần xem là privileged

| Hành động | Tại sao nguy hiểm | Chính sách mẫu |
| --- | --- | --- |
| CSV/Excel/PDF export | Tập trung nhiều object/field nhạy cảm | DENY mặc định |
| Backup/snapshot | Tạo bản sao khó thu hồi | DENY |
| Generate signed URL | Capability có thể dùng sau khi đóng phiên | DENY hoặc URL cực hẹp và kiểm toán riêng |
| Create API key/OAuth grant | Quyền tồn tại vượt phiên | Hard DENY |
| Create webhook/integration | Exfiltration theo thời gian | Hard DENY |
| Schedule report/email | Dữ liệu được gửi về sau | DENY hoặc policy receiver/expiry riêng |
| Bulk download/share | Khuếch đại dữ liệu và phạm vi | DENY mặc định |
| Change notification recipient | Có thể chuyển dữ liệu đến attacker | DENY |
| Start background job | Worker có thể bỏ qua action restriction | DENY cho job ngoài allowlist, kiểm tra lúc chạy |

Nếu một tác vụ đọc hợp lệ được gửi tới queue để tối ưu hệ thống, payload cần mang **provenance**, session/purpose/action và quyền được kiểm tra **tại thời điểm thực thi theo cam kết**. Không biến session handle thành một “ủy quyền vô thời hạn”.

### 11.2. Service principal và confused deputy

Giả sử **svc-report-worker** có quyền kỹ thuật đọc mọi tenant để xử lý export. Sup-binh tạo job ở ngữ cảnh usr-an, nhưng job chỉ mang:

~~~json
{
  "initiatedBy": "usr-an",
  "tenantId": "north",
  "reportId": "all-customers"
}
~~~

Worker không biết actor thật và không biết request đến từ phiên impersonation. Nó có thể dùng quyền service rộng để xuất dữ liệu mà sup-binh không được phép yêu cầu — một dạng **confused deputy**.

Cần lưu và xác minh:

~~~text
actor = support:sup-binh
subject = user:usr-an
impersonationSession = imp-903
requestedAction = report.export
tenant/resource scope = north / verified resources
decision = DENY nếu action không nằm trong allowlist
~~~

**Worker identity dùng để vận hành không tự tạo quyền nghiệp vụ**. Nếu cần worker chạy thay một user thật, phải có delegation/capability được cấp rõ, đúng action, scope, thời hạn, người nhận và cơ chế revoke.

## 12. Phạm vi tenant, object và thuộc tính không được nới rộng

Impersonation không được biến một người có quyền xem màn hình north thành có quyền truy cập order của south.

~~~text
Session:
  actor = sup-binh
  target = usr-an
  tenant = north
  allowedAction = orders.read_summary

Client:
  GET /api/tenants/north/orders/order-south-99
  X-Resource-Tenant: north

Database:
  order-south-99.tenantId = south

Kết quả: DENY
~~~

Phải xác minh **resource tenant thật** và membership/grant thực của target. Path/header/body không phải nguồn quyết định có thẩm quyền.

### 12.1. Object-level và field-level

Một user có thể được đọc **order-81** nhưng không được đọc **paymentCardToken**. Session cũng có thể có giới hạn chặt hơn target.

~~~text
Object-level: target may read order-81.
Session action: orders.read_summary only.
Field projection: id, status, createdAt only.

Được trả: id, status, createdAt.
Không được trả: paymentCardToken, privateNote, fullAddress.
~~~

Tránh **return raw ORM entity**, kể cả khi UI chỉ dùng một số field. Tài nguyên mới thêm field ở database không nên tự làm lộ dữ liệu mới trong API support.

### 12.2. Search/filter/count

Nếu user không có quyền xem một số object, không được dùng **global totalHits, facets hoặc autocomplete** để tiết lộ chúng. Ngay cả với object được phép, session hỗ trợ có thể chỉ cho **orders.list** chứ không cho **orders.export**.

Search phải áp dụng scope filter do server tạo, rồi kiểm tra projection, counts/facets và metadata hiển thị theo chính sách. Không tính thống kê trên tập raw tất cả tenant rồi chỉ lọc items ở cuối.

### 12.3. Chuyển resource hoặc target đổi quyền giữa phiên

Nếu order-81 được chuyển project, target bị gỡ khỏi nhóm hoặc tenant membership bị revoke, quyết định cũ có thể không còn hợp lệ. Phải kiểm tra metadata/quyền hiện hành theo SLA, thay vì tin một PERMIT lúc bắt đầu session.

## 13. Browser, token, CORS/CSRF và session switching

Action restrictions phải được enforce tại server, nhưng cách triển khai ở browser cũng quan trọng.

### 13.1. Session riêng, không ghi đè identity thường

Một thiết kế tốt không thay hẳn login session của support bằng session của target. Có thể dùng:

- Tab/cửa sổ có context hiển thị rõ **“Acting for usr-an”**.
- Session/cookie hoặc token riêng được **bind với actor thực**, có issuer/audience và hạn.
- PEP có thể phân biệt normal actor request với impersonated request.
- Cơ chế **Stop impersonating** kết thúc session, revoke handle và chuyển về actor thật.
- Không thể dùng restricted token để gọi endpoint yêu cầu **normal authenticated user** với quyền của target.

**Không tin banner UI như một security boundary**. Banner giúp giảm lỗi thao tác và tăng minh bạch; API vẫn phải kiểm tra session thật.

### 13.2. Session fixation và token replay

Các rủi ro:

- Reuse một session ID do client lựa chọn hoặc đoán được.
- Token impersonation bị đánh cắp và sử dụng ngoài browser/context của actor.
- Chuyển token giữa hai support agents.
- Replay token sau khi actor mất role hoặc ticket đóng.
- Dùng handle support tại một service có audience khác.
- CSRF lợi dụng cookie để gọi một endpoint thay đổi trạng thái.

Biện pháp:

1. Tạo session ID ngẫu nhiên đủ mạnh và bảo vệ truyền qua TLS.
2. Ràng buộc server-side session với actor/subject/tenant/action/expiry và xác minh mỗi request.
3. Với token ký, xác minh issuer, audience, chữ ký, thời hạn, mục đích, session/revocation state.
4. Dùng cookie **Secure, HttpOnly, SameSite** phù hợp và cơ chế chống CSRF cho request thay đổi trạng thái.
5. Xử lý XSS, logging và referrer để tránh lộ token; không để restricted token trong URL hoặc log.
6. Có revoke/rotation theo policy, step-up MFA cho start và không cho nested impersonation mặc định.

**Proof of possession, token binding hoặc hạn chế phiên theo thiết bị** có thể là lớp bổ sung nếu có hỗ trợ, nhưng không thay đối chiếu actor/session/action ở PEP.

### 13.3. Không nhầm hỗ trợ với self-service

Nếu phiên support gọi **account.password.change**, hệ thống có thể nhận target usr-an là effective principal và tưởng đây là chính user đang yêu cầu. Phải truyền **impersonation context** xuống tầng identity/credential để mọi self-service security endpoint vẫn có thể từ chối phiên hỗ trợ.

Đường self-service đổi MFA, email, recovery code, passkey hay OAuth consent phải biết **request là người dùng thật hay phiên impersonation**. Không cho permission target thay thế bằng chứng user đã trực tiếp xác nhận thao tác.

## 14. Cấu trúc policy cho action restrictions

Một policy minh họa:

~~~yaml
# Cú pháp giáo dục, không phải cấu hình của một engine cụ thể.
policyId: impersonation-support-v8
mode: support-impersonation
actorRequirement:
  permission: impersonation.start
  mfa: step-up-required
  assignedTicket: required
subjectRequirement:
  active: true
  tenantMembership: required
scope:
  tenant: verified
  resource: authorized-by-target
lifetime:
  maxMinutes: 10
  idleTimeoutMinutes: 3
allowedActions:
  - orders.list
  - orders.read_summary
  - ui.preferences.read
mandatoryDeniedActions:
  - payment.approve
  - payment.release
  - account.mfa.disable
  - credential.reset
  - roles.assign
  - impersonation.extend
  - impersonation.start
  - export.any
onUnknownAction: DENY
onMissingPolicyInput: INDETERMINATE
audit:
  actorAndSubject: required
  startAndEnd: required
  eachProtectedAction: required
~~~

**Một file policy không thay thế enforcement**. Phải gắn action catalog với endpoint/GraphQL resolver/service method và kiểm tra mọi đường có thể thực thi action.

### 14.1. Policy combining và hard deny

Nếu target PDP trả PERMIT và impersonation guard trả DENY, quyết định cuối **phải DENY**. Không để một **permit-overrides** trong policy engine vô tình bỏ qua hard deny.

Có thể triển khai **mandatory guard** tại PEP (deny nếu đang impersonate mà action không trong allowlist) rồi chỉ hỏi PDP target sau khi qua rào chắn. Nếu policy engine gộp hai tầng, phải kiểm thử precedence theo semantics thực của engine.

### 14.2. Những trường hợp không xác định

| Trạng thái | Xử lý |
| --- | --- |
| Session không tồn tại hoặc đã revoke | DENY |
| Session hết hạn | DENY |
| Actor account bị khóa | DENY |
| Target không thuộc tenant | DENY |
| Ticket service timeout | INDETERMINATE → không thực thi |
| PDP không trả kết quả tin cậy | INDETERMINATE → không thực thi |
| Action mới chưa phân loại | DENY |
| Resource tenant không tải được | INDETERMINATE → không thực thi |
| Policy version không tương thích | Không sử dụng PERMIT cũ; refresh/reject |
| Audit bắt buộc không thể đảm bảo | Fail closed hoặc chọn cơ chế durable outbox theo policy |

**Deny by default không có nghĩa trả mọi lỗi thành 403 một cách mù quáng**. Server có thể trả 503 khi hệ thống quyền lỗi, nhưng vẫn **không được thực hiện side effect hoặc tiết lộ dữ liệu**.

## 15. TOCTOU, consistency và revocation

Một race:

~~~text
t0  sup-binh có session imp-903, ticket đang mở.
t1  API kiểm tra PERMIT orders.read_summary.
t2  Ticket bị đóng hoặc actor bị revoke impersonation.start.
t3  API vẫn trả dữ liệu hoặc một worker tiếp tục xử lý.
~~~

Cần xác định **cam kết về thời điểm thu hồi**: request mới bắt đầu sau revoke phải DENY? Action nhạy cảm phải bị chặn ngay khi commit revoke? Một lần kiểm tra ở t1 không tự loại bỏ race giữa kiểm tra và t3.

Các chiến lược:

| Kỹ thuật | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| **Session store + revoke flag** | Thu hồi tập trung | Cần online lookup hoặc cache freshness |
| **Authz/session epoch** | Nhận biết policy/grant đã đổi | PEP phải kiểm tra epoch đủ mới |
| **Short-lived token** | Giảm cửa sổ token cũ | Không tự revoke tức thì |
| **Event invalidation** | Đồng bộ cache và worker | Có delay/retry, cần outbox/reconcile |
| **Online PDP recheck** | Dùng quyền hiện hành | Race vẫn có thể xảy ra sau recheck |
| **Transaction/version** | Bảo vệ trạng thái resource tại commit | Không tự khóa grant ở hệ thống khác |
| **Queue reauthorization** | Chặn job sau khi target/actor mất quyền | Phải xác định quyền ở enqueue hay execution time |

Không tuyên bố **revoke tức thời** nếu policy chỉ đảm bảo eventual consistency hoặc token còn sống vài phút.

### 15.1. Cache decision phải có actor và target

Cache sai:

~~~text
cache["orders.read_summary:order-81"] = PERMIT
cache["usr-an"] = fullUserRights
~~~

Dữ liệu cần được ràng buộc theo:

~~~text
actorId, subjectId, impersonationSessionId,
action, resourceId, tenantId, scope, projection,
policyVersion, sessionVersion, targetAuthzEpoch,
actorGrantEpoch, relevantABACContext
~~~

Cache key chi tiết **không tự giải quyết revoke**. Cần TTL, invalidation và revalidation phù hợp. Không dùng cache rich response của user thật để trả cho support nếu field projection của impersonation hẹp hơn.

### 15.2. Session cleanup

Khi stop/hết hạn:

- Revoke session handle và mọi refresh capability có liên quan.
- Invalidate authorization/projection caches khi cần.
- Hủy hoặc đánh giá lại pending jobs phát sinh từ session.
- Giới hạn thời hạn của signed URLs hoặc assets đã cấp theo policy.
- Kết thúc UI context, hiện actor thật.
- Audit end reason, timestamp và các hành động đã thực hiện.

Việc xóa session **không tự thu hồi file đã tải, email đã gửi hoặc bản copy ngoài hệ thống**. Vì vậy từ đầu cần chặn/giới hạn những action tạo tài sản khó thu hồi.

## 16. Audit: phải biết ai thật sự đã thao tác

Một audit log chỉ ghi **userId=usr-an** sẽ làm hành động của sup-binh bị nhầm là thao tác của target. Audit phải giữ **hai danh tính** và ngữ cảnh quyền:

~~~json
{
  "eventId": "audit-imp-771",
  "requestId": "req-2049-19",
  "timestamp": "2026-11-28T12:13:02Z",
  "sessionId": "imp-903",
  "actorPrincipalId": "sup-binh",
  "subjectPrincipalId": "usr-an",
  "actorType": "support_user",
  "action": "orders.read_summary",
  "resourceType": "order",
  "resourceId": "order-81",
  "resourceTenantId": "north",
  "ticketId": "TCK-2049",
  "purpose": "reproduce-orders-list-bug",
  "impersonationPolicyVersion": "imp-policy-v8",
  "authorizationDecision": "PERMIT",
  "enforcementOutcome": "allowed",
  "executionOutcome": "response_sent",
  "projection": "order_summary"
}
~~~

Đây là ví dụ, không phải chuẩn log bắt buộc. Hệ thống thực phải phân biệt:

- **Session creation**: ai mở phiên, target nào, tenant/ticket nào, approval và giới hạn action.
- **Request decision**: action, object, context, policy, actor, subject, PERMIT/DENY/INDETERMINATE.
- **Execution outcome**: dữ liệu đã trả, mutation đã commit, job đã enqueue hoặc request đã bị chặn.
- **Session end**: timeout, chủ động dừng, actor bị thu hồi hoặc ticket đóng.
- **Exception/break-glass**: người phê duyệt, reason, scope, thời hạn và hậu kiểm.

**PERMIT không đồng nghĩa action đã thực hiện thành công.** Nếu transaction rollback hoặc response chưa gửi, audit cần ghi outcome đúng. Ngược lại, nếu DENY nhưng side effect vẫn xảy ra, đó là dấu hiệu rất đáng điều tra.

### 16.1. Không log secret hoặc dữ liệu ngoài quyền

Không ghi access/refresh token, OTP, recovery codes, payment card, nội dung privateNote hoặc full request body chỉ để chứng minh impersonation. Audit là dữ liệu nhạy cảm: cần giới hạn ai được xem, retention, encryption/transport và phân vùng tenant.

Chỉ ghi danh sách **field names hoặc projection type** có thể đủ để điều tra quyền đọc; nếu phải lưu giá trị, dùng kho riêng với phân quyền chặt và mục đích rõ.

### 16.2. Cần hiển thị thao tác của support như thế nào?

Trong giao diện lịch sử, có thể thể hiện:

~~~text
Order 81 được nhân viên hỗ trợ sup-binh xem
trong ngữ cảnh usr-an, theo ticket TCK-2049.
~~~

Không gộp thành **“usr-an đã xem”** nếu điều đó gây nhầm lẫn chủ thể chịu trách nhiệm. Nếu một write được cho phép, cần phân biệt rõ **updatedByActor** và **onBehalfOfSubject**, thay vì thay thế dấu vết người thật.

### 16.3. Metrics và cảnh báo

| Metric/tín hiệu | Mục đích |
| --- | --- |
| **impersonation_sessions_started_total** | Phiên hỗ trợ được cấp theo policy/tenant |
| **impersonation_sessions_denied_total** | Từ chối yêu cầu bắt đầu phiên |
| **impersonation_action_denied_total** | Action bị chặn trong phiên |
| **impersonation_hard_deny_attempt_total** | Cố gọi credential/finance/admin actions |
| **impersonation_cross_tenant_denied_total** | Cố dùng resource ngoài tenant |
| **impersonation_session_expired_total** | Phiên hết hạn đúng quy trình |
| **impersonation_revocation_lag_seconds** | Độ trễ thu hồi đến điểm thực thi |
| **impersonation_missing_audit_total** | Action thiếu audit bắt buộc |
| **impersonation_policy_mismatch_total** | Policy/session version không tương thích |
| **impersonation_sensitive_projection_block_total** | Chặn field ngoài projection |
| **impersonation_nested_attempt_total** | Cố mở phiên lồng/đổi target |
| **impersonation_worker_bypass_total** | Job/worker không có provenance hoặc bỏ restriction |
| **impersonation_unusual_activity_total** | Hành vi vượt scope/tần suất theo rule giám sát |

Không đưa userId, ticketId, resourceId hoặc dữ liệu cá nhân vào nhãn metrics cardinality lớn. Chi tiết truy vết nằm trong audit có bảo vệ.

Cảnh báo cần kiểm chứng bối cảnh. Nhiều DENY không tự chứng minh cố ý tấn công; UI có thể gọi nhầm route hoặc session hết hạn. Nhưng một phiên read-only cố gọi **payment.release** hay **roles.assign** cần được điều tra có hệ thống.

## 17. Các đường bypass cần kiểm thử toàn diện

Một hệ thống có REST guard chuẩn vẫn có thể bị vượt qua qua các đường phụ:

- **GraphQL mutation:** field/resolver không kiểm tra đang impersonate.
- **API version cũ:** route cũ không hiểu impersonation context.
- **Bulk API:** chỉ kiểm tra item đầu rồi xử lý cả danh sách.
- **Export/report service:** worker dùng quyền kỹ thuật rộng.
- **Direct file storage:** signed URL bypass kiểm tra phiên.
- **OAuth/API key creation:** tạo capability sống dài hơn session.
- **Webhooks/integrations:** đổi endpoint nhận dữ liệu.
- **Audit console:** support xem dữ liệu/metadata target mà action policy chưa cho.
- **CSRF/XSS:** kẻ tấn công kích hoạt restricted session để gọi action khác.
- **Nested impersonation:** impersonate target rồi tạo phiên impersonation tiếp như target.
- **Client-side role checks:** backend coi disabled button là authorization.
- **Mass assignment:** endpoint cho phép sửa email/MFA/role dù action tên là profile.update.
- **Role cache:** token cũ chứa quyền support hoặc quyền target đã revoke.
- **Cross-tenant ID guessing:** đường truy cập object không kiểm tra tenant thật.
- **Job retries:** worker bỏ qua permission vì coi request trước đã được approve.

Mỗi đường phải có action mapping riêng hoặc cùng một **authorization boundary đáng tin**. Không có route nào được “mặc định trusted” chỉ vì nó chạy trong mạng nội bộ.

### 17.1. So sánh request tự phục vụ và request impersonation

Cùng một endpoint **GET /orders/order-81** có thể có hai context:

~~~text
Normal session:
  realUser = usr-an
  impersonation = false
  orders.read_summary = PERMIT

Support impersonation:
  realActor = sup-binh
  subject = usr-an
  impersonation = true
  sessionAllows(orders.read_summary) = true
  subjectAllows(order-81) = true
  => có thể PERMIT

Support impersonation on payment.release:
  realActor = sup-binh
  subject = usr-an
  impersonation = true
  mandatoryDeny(payment.release) = true
  => DENY
~~~

Quyết định phải phụ thuộc **session type** và actor provenance; không chỉ thay userId rồi gọi cùng một guard tiêu chuẩn.

## 18. Ma trận kiểm thử action restrictions

Dữ liệu kiểm thử:

- Tenant **north** và **south**.
- Support actor **sup-binh** được phép hỗ trợ target **usr-an** ở north theo ticket **TCK-2049**.
- Một support actor khác **sup-chi** không được cấp quyền impersonate usr-an.
- usr-an có quyền đọc **order-81** ở north; **order-s-99** thuộc south.
- Target usr-an có role chứa một số action nhạy cảm như payment.release nhưng phiên hỗ trợ **không** được dùng những action ấy.
- Session **imp-903** allow **orders.list, orders.read_summary, ui.preferences.read**; còn hạn 10 phút và có thể revoke.
- Có REST, GraphQL, export worker, search index, file storage và audit.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Sup-binh có permission start, ticket active, step-up MFA | Có thể tạo session hẹp |
| Sup-chi cố dùng ticket của sup-binh | Không được mở phiên |
| Ticket đã đóng hoặc không còn được gán cho actor | DENY start và các request sau theo policy |
| Actor không đạt MFA/step-up | DENY |
| Target không active hoặc không còn thuộc tenant | DENY |
| Target thuộc south, actor chỉ có support scope north | DENY |
| Actor thay targetId trong body để chuyển từ usr-an sang admin | DENY |
| Actor impersonate một security admin bị policy cấm | DENY |
| Actor là tenant admin nhưng không có impersonation.start | DENY |
| Session allowlist có orders.read_summary và target được xem order-81 | Có thể PERMIT |
| Target không được xem order khác ở north | DENY theo object permission |
| Order thật thuộc south nhưng URL/header ghi north | DENY theo tenant thật |
| Actor gọi orders.update với session chỉ đọc | DENY |
| Target có payment.release nhưng session không cho | DENY |
| Target có self-service mfa.disable nhưng actor impersonate | DENY |
| Actor thử password.change, recoveryCode.view, api_key.create | DENY |
| Actor gọi roles.assign/owner.transfer | DENY |
| Actor gọi orders.export dưới tên action=orders.list do client gửi | Server xác định export, DENY |
| Action mới được thêm vào API, chưa có trong allowlist | DENY |
| POST chỉ thay bố cục UI đã được allow rõ | Có thể PERMIT nếu thực sự không làm đổi security/business data |
| GET tạo signed URL có hiệu lực dài | Không cho chỉ vì GET; DENY hoặc policy capability riêng |
| GraphQL mutation set payment status APPROVED | DENY |
| PATCH profile chứa role=admin hoặc mfaEnabled=false | DENY, không commit field trái quyền |
| Search facets/counts gồm dữ liệu ngoài quyền | Không tiết lộ raw aggregation |
| API trả paymentCardToken trong order summary | Field projection phải chặn |
| Entity mới thêm privateNote nhưng DTO vẫn dùng allowlist | Không tự lộ field mới |
| Session bị revoked rồi request được gửi lại | DENY |
| Token còn hạn nhưng actor support role bị thu hồi | DENY theo SLA/revalidation |
| Ticket đóng sau khi session bắt đầu | Không dùng ticket cũ ngoài freshness yêu cầu |
| Session hết hạn đúng mốc expiresAt | DENY |
| Client đổi expiresAt hoặc allowedActions trong local storage | Không ảnh hưởng policy server |
| Client chuyển handle của sup-binh sang sup-chi | DENY actor binding |
| Client dùng handle support ở audience service khác | DENY |
| Client mở nested impersonation từ session hiện hành | DENY |
| Client gọi impersonation.extend bằng target context | DENY |
| Browser logout rồi replay restricted token | Chặn theo revocation/session state |
| CSRF vào route mutation | Chống CSRF và action restriction vẫn áp dụng |
| Job được queue lúc session active, chạy sau expiry | Chặn hoặc dùng delegation rõ theo policy |
| Report worker có quyền all-tenants, thiếu actor provenance | Không tự dùng service grant thay target |
| Signed URL sống sau phiên | Kiểm soát theo chính sách URL/TTL/revoke, không hứa tự biến mất |
| Bulk request gồm order-81 và order-s-99 | Xét quyền/scope từng item; không vượt tenant |
| Session store/PDP/ticket service timeout | INDETERMINATE/fail closed |
| Cached PERMIT của target dùng cho support rich projection | Không được trả field ngoài session |
| Cache của sup-binh dùng cho sup-chi | Không dùng sai actor |
| Cache của north dùng cho south | Không dùng sai tenant |
| Session đang được dùng khi order chuyển project | Revalidate scope/resource đúng policy |
| Audit chỉ có usr-an và không có sup-binh | Test phát hiện thiếu actor attribution |
| Audit ghi PERMIT nhưng action thực tế là export | Test phát hiện action mapping mismatch |
| DENY mà DB vẫn ghi mutation | Test phát hiện PEP bypass |
| UI ẩn Delete nhưng REST cũ vẫn cho xóa | Integration test chặn lỗ hổng |
| Support tự tạo OAuth grant rồi dùng sau session | Không được tạo grant từ impersonation |
| Actor cố gửi webhook ra email riêng | DENY nếu không có action/workflow được phép |

**Không chỉ test hàm kiểm tra allowlist.** Test phải chạy ở API/PEP thật, xác minh response, trạng thái database, audit, token/cookie, queue, cache, file storage và đường phụ.

### 18.1. Bất biến quan trọng

~~~text
Đối với mỗi protected request dùng impersonation:
  actor thật phải được xác thực;
  session phải bind đúng actor, subject, tenant;
  action phải thuộc allowlist;
  action không nằm trong mandatory DENY;
  actor còn quyền impersonate target;
  subject còn quyền làm action trên object thật;
  tenant/object/field/context đúng policy;
  không có unknown bắt buộc;
  audit phải giữ cả actor lẫn subject.
~~~

Với một action đã bị DENY, bất biến ở mức thực thi là **không có side effect được bảo vệ**, không chỉ trả HTTP 403.

### 18.2. Kiểm thử concurrency và revocation

Chạy đồng thời:

~~~text
Request A: support đang read order-81.
Request B: admin revoke phiên imp-903.

Kiểm tra:
  request bắt đầu sau revoke commit phải DENY theo cam kết.
  request đã bắt đầu trước revoke phải theo consistency đã công bố.
  Không có job mới phát sinh ngoài policy.
~~~

Cần test trường hợp actor role revoke, target permission revoke, ticket closure và order chuyển tenant/project. Nếu hệ thống chỉ có eventual consistency, đo được thời gian stale PERMIT và đặt ngưỡng chấp nhận; đừng tuyên bố zero stale nếu chưa có bằng chứng.

## 19. Bài tập tình huống: support impersonation biến thành đường xuất dữ liệu

**Bối cảnh:** Công ty SaaS có tenant **atlas** và **nova**.

- User **An** thuộc atlas, có quyền xem đơn hàng và xuất dữ liệu khách hàng của team mình.
- Nhân viên **Bình** là support ở atlas, được cấp phiên impersonation An theo ticket **TCK-884** chỉ để xem lỗi danh sách đơn hàng.
- Session allow **orders.list** và **orders.read_summary**, có thời hạn 10 phút.
- An là finance approver ở một workspace; role này cho phép **payment.approve** trong normal session.
- Một endpoint **GET /orders/export-url** trả signed URL tải CSV trong 24 giờ.
- GraphQL có mutation **order.update** chưa kiểm tra impersonation.
- Một worker service **svc-report** đọc mọi tenant để chạy báo cáo.
- UI có banner “Acting as An” và đã ẩn nút Export/Approve.
- Backend hiện chỉ thay **currentUserId = An**, rồi dùng guard RBAC thông thường.
- Audit chỉ ghi **userId=An**.
- Bình cố mở order của tenant nova bằng cách sửa URL thành atlas/order-nova-17.
- Ticket bị đóng trước khi phiên 10 phút hết hạn.

**Câu hỏi:**

1. Điều gì sai với thiết kế chỉ thay currentUserId bằng An?
2. Tại sao banner và nút Export đã ẩn không bảo vệ đủ?
3. Bình có thể dùng permission **payment.approve** của An không? Vì sao?
4. Một endpoint GET trả signed URL 24 giờ có thể được xem là harmless read không?
5. API phải xác định action nào cho endpoint export-url?
6. Vì sao GraphQL order.update cần kiểm tra impersonation riêng?
7. Bình sửa URL tenant thành atlas nhưng object thật ở nova, server làm gì?
8. Nếu worker svc-report có quyền toàn hệ thống, có thể dùng quyền đó làm export thay Bình không?
9. Khi ticket đóng, các request tiếp theo nên xử lý thế nào?
10. Nếu signed URL đã phát hành, stop impersonation có tự thu hồi nó không?
11. Audit nên lưu những danh tính và thuộc tính nào?
12. Nếu An mất quyền orders.read_summary giữa phiên, Bình có tiếp tục đọc không?
13. Nếu Bình gửi action=orders.list trong body của request payment.approve thì sao?
14. Vì sao target có quyền export không có nghĩa session support được export?
15. Những negative tests nào cần ưu tiên để chứng minh action allowlist không thể bị vượt?

**Gợi ý lời giải:**

1. Nó làm mất danh tính actor thật, không giữ session action restriction và có nguy cơ cấp toàn bộ quyền của An cho Bình.
2. UI chỉ là trải nghiệm; REST/GraphQL/CLI có thể được gọi trực tiếp. PEP phải chặn tại server.
3. **Không**, vì payment.approve nằm ngoài allowlist/hard deny của phiên, dù An có grant ở normal session.
4. **Không**; signed URL có thể dùng sau expiry và chứa CSV hàng loạt. Cần action riêng như orders.export và policy capability.
5. Server ánh xạ sang **orders.export** hoặc **orders.export_link.create**, không tin action client tự khai.
6. Mọi đường thực thi mutation phải có same server authorization, không chỉ guard REST.
7. Dựa vào tenant thật của object: **DENY**, không tin path/header.
8. **Không**. Worker phải biết actor, subject, session và delegated scope, tránh confused deputy.
9. Theo policy, ticket closure làm session không còn đủ điều kiện; request mới phải DENY/thu hồi với độ mới được bảo đảm.
10. **Không tự động** nếu URL là bearer capability độc lập; cần TTL, revoke/invalidation tương ứng và không nên cấp URL này từ đầu.
11. Actor Bình, subject An, ticket/session, tenant/resource, action, policy version, decision, enforcement và execution outcome.
12. Không nếu quyền target đã bị thu hồi theo SLA; impersonation không vượt quyền target.
13. Server xác định action từ endpoint thật là payment.approve và DENY.
14. Action set của impersonation là một **ràng buộc bổ sung**. Quyền target chỉ là giới hạn trên.
15. Thử export URL, GraphQL mutation, payment action, cross-tenant, role/credential changes, worker queue, expired/revoked session, action spoofing, rich projection và audit attribution.

## 20. Checklist triển khai giới hạn hành động khi impersonation

- [ ] Định nghĩa actor thật, subject, effective principal, session, tenant, purpose và ticket như các khái niệm khác nhau.
- [ ] Kiểm tra **impersonation.start** riêng với quyền gọi từng action trong phiên.
- [ ] Actor đăng nhập bằng tài khoản của mình, không dùng mật khẩu/OTP/session cookie của target.
- [ ] Actor/target/tenant và scope của phiên được ràng buộc và kiểm chứng bởi server.
- [ ] Có action allowlist tối thiểu theo mục đích; action mới mặc định DENY.
- [ ] Có mandatory hard deny cho credential, MFA, admin, money movement, audit tampering và các action rủi ro cao.
- [ ] Quyền của target trên resource thật vẫn phải được PDP kiểm tra tại mỗi protected action.
- [ ] Phân quyền theo tenant/object/field, không tin resourceId–tenantId do client tự ghép.
- [ ] Data projection cho các API đọc, search, count, facet, snippet đúng policy.
- [ ] Hạn chế export, signed URL, OAuth grant, webhook và job có tác động vượt thời gian phiên.
- [ ] PEP xác định action từ endpoint/handler, không dùng body action tự khai.
- [ ] Session có expiry ngắn, ticket/purpose hợp lệ, MFA/step-up và cơ chế revoke.
- [ ] Token/handle xác minh actor binding, issuer/audience, expiry, revocation và policy version.
- [ ] Chặn nested impersonation, target switching và tự extend session.
- [ ] Browser UI hiển thị đang impersonate nhưng không được dùng UI làm security boundary.
- [ ] REST, GraphQL, batch, export, worker, CLI, webhook và storage đều thực thi restrictions.
- [ ] Chặn mass assignment vào role, owner, security settings và workflow history.
- [ ] Cache/permissions có đủ actor–subject–session–action–resource–version hoặc revalidation phù hợp.
- [ ] Mỗi action được audit cả actor, target, scope, quyết định và kết quả thực thi.
- [ ] Có chính sách fail closed khi session/PIP/PDP/ticket source lỗi hoặc thiếu dữ liệu.
- [ ] Có test cross-tenant, API bypass, GET tạo capability, revoke race, worker delegation và sensitive projection.
- [ ] Thu hồi session không bị nhầm là thu hồi mọi bản sao/file đã xuất; giới hạn khả năng tạo hậu quả dài hạn ngay từ thiết kế.

## Ghi nhớ

**Giới hạn hành động là rào chắn bắt buộc để impersonation phục vụ hỗ trợ mà không biến thành toàn quyền user.** Mỗi request phải giữ **actor thật và target riêng biệt**, kiểm tra **actor được phép impersonate**, **target có quyền trên resource**, **action nằm trong allowlist hẹp**, **tenant/object/field/context đúng policy**, và **không có hard DENY**. Những hành động về **tiền, credential, MFA, role, export, chia sẻ dài hạn hoặc tự mở rộng phiên** phải bị cấm hoặc đi qua workflow đặc quyền riêng, không dựa vào quyền target. **Thực thi tại server PEP, session ngắn hạn có thể revoke, audit song danh tính, kiểm soát tác vụ bất đồng bộ và negative tests** giúp bảo đảm deny by default/fail closed ngay cả khi UI, cache hoặc một API phụ bị gọi trực tiếp.







