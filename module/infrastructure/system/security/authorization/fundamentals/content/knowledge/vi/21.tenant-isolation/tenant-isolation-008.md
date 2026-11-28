# Tenant switching: Chuyển tenant an toàn mà không làm rò rỉ quyền và dữ liệu

Trong một ứng dụng SaaS đa tenant, cùng một người dùng có thể làm việc cho nhiều tổ chức. Chẳng hạn, An là **editor** của tenant `north` nhưng chỉ là **viewer** của tenant `south`. Trên giao diện, An chọn một tổ chức trong menu để xem dữ liệu tương ứng. Nếu backend chỉ đổi tên tenant đang hiển thị mà không xác minh lại quyền, thao tác rất bình thường này có thể dẫn tới **rò rỉ dữ liệu liên tenant**.

**Tenant switching** là quá trình chuyển **ngữ cảnh tenant đang hoạt động** của một phiên, token hoặc request từ tenant này sang tenant khác. Đây **không phải** hành động cấp membership hay tự động trao quyền ở tenant mới. Server phải xác minh người dùng được phép hoạt động tại tenant đích, cập nhật/binding ngữ cảnh một cách nhất quán và **đánh giá lại quyền trên mọi tài nguyên** theo tenant đã chọn.

Bài học thuộc chương **Tenant isolation** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Chúng ta kết nối **subject – action – resource – context**, RBAC/ABAC, quyền cấp đối tượng, tenant-scoped permissions, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử lỗi truy cập như IDOR/BOLA. Trọng tâm là những điều kiện phát sinh **đúng lúc chuyển tenant** và khi các request/job dùng ngữ cảnh mới hoặc cũ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **identity**, **tenant membership**, **active tenant**, **role theo tenant** và **permission trên object**.
2. Giải thích vì sao tenant ID do client chọn chỉ là một **yêu cầu chuyển ngữ cảnh**, không phải bằng chứng được cấp quyền.
3. Thiết kế luồng chuyển tenant qua phiên tại server, token gắn tenant hoặc lựa chọn tenant theo từng request, nêu trade-off của mỗi cách.
4. Tránh nhầm quyền, đối tượng, cache, kết quả API và tác vụ nền giữa tenant cũ và tenant mới.
5. Triển khai kiểm tra membership, tenant status và role/permission tại PEP/PDP/PIP, cùng query/transaction đảm bảo tenant boundary.
6. Lập ma trận kiểm thử đa tenant, thay đổi membership, race giữa nhiều tab, session/token cũ và những đường truy cập phụ.

## 2. Tenant switching khác với đăng nhập và chuyển quyền

Giả sử người dùng `user:an` đã xác thực và có các membership sau:

| Tenant | Membership | Role tại tenant | Những gì role có thể đóng góp |
|---|---|---|---|
| `north` | Active | `editor` | `report:read`, `report:update` theo policy |
| `south` | Active | `viewer` | `report:read` theo policy |
| `east` | Không có | Không có | Không có quyền từ tenant `east` |

Khi chọn `south`, An **vẫn là cùng một identity**. Nhưng **role hiệu lực, tập đối tượng và chính sách ngữ cảnh** phải được tính trong `south`:

```text
subject.id = "an"                     // identity ổn định
context.activeTenantId = "south"       // ngữ cảnh tenant mới được xác minh
subject.roles["south"] = ["viewer"]     // không dùng role editor của north
resource.tenantId = "south"            // điều kiện trên đối tượng thật
action = "report:update"               // route quyết định, không phải client

Kết quả: Deny nếu viewer không có report:update.
```

**Authentication** xác nhận An là ai. **Tenant membership** xác nhận An thuộc tổ chức nào. **Active tenant** chọn phạm vi công việc hiện tại. **Authorization** xét An được làm gì trên đối tượng nào trong phạm vi đó. Bốn khái niệm có liên quan nhưng không được thay thế cho nhau.

### Những điều tenant switch không làm

- Không đăng ký An làm thành viên tenant mới.
- Không sao chép role, permission, ACL hoặc clearance từ tenant cũ sang tenant mới.
- Không đổi `resource.tenantId` của bất kỳ bản ghi nào.
- Không mở quyền đọc dữ liệu chéo tenant chỉ vì người dùng thuộc cả hai.
- Không cấp quyền `tenant:admin` hoặc quyền cấp nền tảng chỉ vì màn hình đổi tổ chức thành công.
- Không đảm bảo rằng tất cả tab, request đang bay, job đang chạy hoặc cache đều ngay lập tức dùng ngữ cảnh mới.

Nếu sản phẩm thực sự cần **chuyển dữ liệu sang tenant khác**, **chia sẻ liên tenant** hoặc **chuyển quyền sở hữu**, đó là những action riêng với chính sách riêng; không dùng endpoint tenant switch để thực hiện ngầm.

## 3. Bước chuyển tenant phải xác minh những gì?

Một yêu cầu chuyển:

```http
POST /api/session/active-tenant
Authorization: Bearer <verified-token>
Content-Type: application/json

{"tenantId":"south"}
```

Trường `tenantId` từ client chỉ có nghĩa **“tôi muốn làm việc trong south”**. Server cần kiểm chứng:

| Điều kiện | Nguồn dữ liệu tin cậy | Nếu không thỏa |
|---|---|---|
| Subject/phiên có thật và còn hiệu lực | Identity/session authority | Không cho chuyển |
| Tenant đích tồn tại và còn được phục vụ | Tenant directory | Không chuyển; response tránh tiết lộ tenant ngoài quyền |
| Subject có membership active trong tenant đích | Membership/entitlement service | Không chuyển |
| Membership bị đình chỉ/chờ phê duyệt? | Membership service | Không coi là active |
| Tenant đích có ràng buộc đăng nhập bổ sung? | Policy/tenant security configuration | Yêu cầu step-up hợp lệ hoặc từ chối |
| Phiên có được phép chuyển tenant theo policy? | Session/PDP (ví dụ tenant-bound session) | Không chuyển |
| Role/permissions mới có thể truy xuất an toàn? | Entitlement service của tenant đích | Không âm thầm giữ role tenant cũ |
| Request chuyển có đúng phiên và bảo vệ CSRF khi dùng cookie? | Session middleware + CSRF policy | Chặn thao tác giả mạo |

Nếu tenant không tồn tại hoặc user không phải thành viên, response có thể dùng cùng một thông điệp an toàn để hạn chế **tenant enumeration**. Nội bộ vẫn nên lưu reason code phù hợp phục vụ vận hành.

### Tenant ID đến từ URL, header hay body?

Tùy thiết kế, tenant có thể nằm trong path `/tenants/south/reports`, hostname `south.example.test`, header `X-Tenant-Id` hoặc body. **Vị trí của ID không tạo ra độ tin cậy.** Server phải kiểm tra tenant đích, membership và điều kiện phiên, dù ID đến từ đâu.

Trong API mang tenant ở path và active tenant trong session, phải xác định **ngữ nghĩa khi hai giá trị khác nhau**: yêu cầu phải khớp active tenant, hay chọn tenant theo từng request sau khi xác minh membership. Không được âm thầm “ưu tiên giá trị nào có quyền rộng hơn”.

## 4. Ba mô hình quản lý tenant context

Không có duy nhất một cách triển khai. Điều quan trọng là ngữ cảnh của **mỗi request phải xác định được, có nguồn tin cậy, không bị thay đổi giữa chừng**.

| Mô hình | Cách hoạt động | Điểm mạnh | Rủi ro cần kiểm soát |
|---|---|---|---|
| **Active tenant lưu trong server session** | `POST /session/active-tenant` cập nhật một thuộc tính phiên | Dễ dùng với web app truyền thống | Nhiều tab cùng sửa phiên, request cũ/đang chạy, CSRF, cache cũ |
| **Tenant-bound token/session** | Sau chọn tenant, phát token có tenant scope riêng từ thành phần có thẩm quyền | Request tự mang ngữ cảnh tenant đã xác minh | Phải xác thực issuer/audience/expiry, scope và thu hồi; token cũ còn hạn |
| **Tenant theo từng request đã kiểm tra** | URL/header chứa tenant ứng viên; server xác minh membership và policy ở mỗi request | Nhiều tab có thể đồng thời làm việc ở hai tenant rõ ràng | Không tin tenant ID client; mọi đường phải có middleware và data scoping |

Trong mô hình **server session**, switching là **mutation trạng thái ngữ cảnh phiên**. Trong mô hình **tenant-bound token**, switching có thể là **trao đổi/đổi token có scope** được server kiểm chứng, không phải chỉ thay claim JWT ở frontend. Trong mô hình **per-request tenant**, việc người dùng đổi lựa chọn trên UI không cần mutation phiên, nhưng middleware vẫn phải đảm bảo tenant trong request đã qua xác minh.

**Không trộn mô hình một cách ngẫu nhiên.** Ví dụ không nên xác thực token `tenant=north` rồi tin header `X-Tenant-Id: south` để đưa request sang south, trừ khi policy có phép kiểm rõ ràng và ngữ nghĩa được thiết kế riêng.

### Nhiều tab và tính ổn định của ngữ cảnh

Giả sử tab A đang sửa báo cáo `N-101` ở `north`, tab B chuyển active tenant session sang `south`. Nếu tab A gửi `PATCH /reports/N-101` sau khi chuyển:

1. **Session-wide tenant:** server có thể thấy active tenant hiện hành là `south` và từ chối vì `N-101` thuộc `north`. Đây là kết quả an toàn; UI cần làm rõ trạng thái, không tự chuyển ghi sang report `south` có ID tương tự.
2. **Per-request tenant:** tab A gửi tenant `north` như tham số có xác minh, nên có thể tiếp tục làm việc ở `north` nếu membership và quyền còn hiệu lực.
3. **Tenant-bound token:** tab A có token riêng cho `north`; server vẫn kiểm tra hiệu lực, quyền và tài nguyên theo token ấy, không coi việc tab B chuyển tenant là lý do tự đổi scope của token A.

Tránh kiểu mã dùng biến toàn cục `currentTenant` cho toàn bộ tiến trình hoặc gắn tenant vào singleton service có thể được tái sử dụng giữa request. **Ngữ cảnh tenant là dữ liệu theo request/session đã xác thực**, không phải cấu hình dùng chung cho mọi người.

## 5. Quy trình tenant switching tại server

```mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant E as API / PEP
    participant I as Identity + Membership PIP
    participant D as PDP
    participant S as Session store
    participant R as Resource DB
    U->>E: POST /session/active-tenant {tenantId: south}
    E->>I: Xác minh subject, session, tenant đích
    I-->>E: Membership & tenant status từ nguồn tin cậy
    E->>D: authorize(subject, tenant:switch, south, context)
    D-->>E: Permit / Deny / StepUpRequired / Indeterminate
    alt Permit
      E->>S: CAS update activeTenant=south + session revision
      S-->>E: Session context/version mới
      E-->>U: Switch thành công, trả tenant đã xác minh
    else Không có Permit
      E-->>U: Không đổi tenant; từ chối/step-up phù hợp
    end
    U->>E: GET /reports
    E->>S: Đọc/verify tenant context theo request
    E->>I: Role/permission của subject tại tenant mới
    E->>D: authorize(report:list, south, context)
    D-->>E: Permit nếu đủ điều kiện
    E->>R: Query chỉ tenant=south + ACL/object policy
    R-->>E: Authorized data
    E-->>U: Kết quả chỉ thuộc phạm vi được phép
```

**PEP** thực thi tại server; **PDP** đánh giá `tenant:switch` và các action tiếp theo; **PIP** cung cấp account, membership, role, tenant status và resource metadata; **PAP** quản lý policy chuyển tenant và giới hạn quyền theo tenant.

Thành công ở `tenant:switch` **không phải Permit vĩnh viễn** đối với mọi API trong tenant đích. Sau chuyển, mỗi request `report:read`, `report:update`, `invoice:approve`, `file:download` vẫn cần kiểm tra permission, resource và context.

### Trình tự đề xuất

1. **Authenticate:** xác minh subject, session/token, trạng thái tài khoản và cơ chế chống giả mạo request nếu dùng cookie.
2. **Validate tenant candidate:** ID hợp lệ, canonical, không chấp nhận chuỗi bất kỳ để xây query/URL.
3. **Resolve membership/tenant status:** chỉ từ PIP có thẩm quyền; membership phải active và có hiệu lực đúng thời điểm.
4. **Evaluate switch policy:** user có được chọn tenant này, có cần MFA/step-up hoặc điều kiện bổ sung nào không?
5. **Commit context an toàn:** cập nhật tenant ở server session có kiểm soát phiên bản hoặc phát tenant-bound token bởi authority thích hợp. Không làm mutation từng phần dẫn tới tenant mới nhưng role cũ.
6. **Response và UI reset:** báo tenant đã xác minh và context version; client xóa dữ liệu hiển thị/selection/cache đã thuộc tenant cũ theo thiết kế.
7. **Mọi request tiếp theo:** lấy tenant cố định cho request, nạp role/ACL đúng tenant, resolve object theo tenant và enforce ở server.

## 6. Cố định tenant context cho từng request

Một request cần có một **authorization context bất biến về mặt logic** trong suốt quá trình đánh giá và sử dụng. Nếu active tenant trong session bị chuyển giữa khi nạp record và khi ghi, hệ thống không được dùng tenant lúc đầu để kiểm tra nhưng tenant lúc sau để thực thi.

Ví dụ sai:

```ts
// SAI: gọi mutable global/session nhiều lần, có thể thay đổi giữa await.
const report = await db.findReport(req.params.id, session.activeTenantId);
await checkRole(user.id, session.activeTenantId, "report:update");
await db.updateReport(req.params.id, patch, session.activeTenantId);
```

Mẫu tốt hơn:

```ts
// Cần session đã xác minh, version và membership hợp lệ.
const ctx = await getVerifiedRequestTenantContext(req);
const tenantId = ctx.tenantId; // snapshot bất biến cho request này
const report = await db.findReportWithinTenant(req.params.id, tenantId);
if (!report) return notFound();

const decision = await authorizeUpdate(ctx, report);
if (decision.effect !== "Permit") return forbidden();

const updated = await db.updateDraftReportConditionally({
  tenantId, reportId: report.id,
  subjectId: ctx.subjectId, expectedVersion: report.version,
  patch: validateEditableFields(req.body),
});
return updated ? ok(updated) : conflict();
```

Một snapshot ngữ cảnh **không đóng băng quyền vĩnh viễn**. Membership, role, trạng thái report hoặc session có thể bị thu hồi sau snapshot; với hành động nhạy cảm phải quy định mức nhất quán/độ mới, kiểm tra lại tại điểm ghi và cơ chế version phù hợp. Snapshot chỉ giúp tránh **trộn tenant trong một request**.

### Chuyển tenant ngay khi đang có request chậm

Ví dụ T1 request A đã resolve `north`; T2 tab B chuyển phiên sang `south`; T3 request A tiếp tục:

- Nếu sản phẩm **cho phép các request đã bắt đầu hoàn tất theo context được xác minh ở T1**, các quyết định tenant của A phải nhất quán và quyền vẫn được kiểm tra theo cam kết.
- Nếu sản phẩm yêu cầu **mọi request phiên cũ bị chặn ngay khi switch**, dùng session context revision/epoch ở PEP hoặc kiểm tra lại trước side effect, không chỉ đổi một biến.
- Với tác vụ có tác động lớn hoặc nhiều bước, cần quyết định nhất quán, không mặc định mọi request chậm được Permit chỉ vì nó bắt đầu trước switch.

## 7. Role/permission theo tenant và điều kiện cấp đối tượng

Tại `north` An có `editor`, tại `south` chỉ có `viewer`:

```text
roleAssignments:
  an@north → editor
  an@south → viewer

permissions:
  editor → report:read, report:update
  viewer → report:read
```

Khi An chuyển sang `south`, `report:update` phải bị từ chối nếu viewer không được cấp. Quan hệ owner, ACL, classification và trạng thái thực của report cũng phải được đánh giá ở **south**. Không có quy tắc “người đã từng là editor ở north thì có thể sửa tài nguyên south”.

Một điều kiện quyết định có thể mô tả:

```text
Permit(subject, report:update, resource, context) khi:
  authenticated(subject)
  AND sessionValid(context)
  AND activeMember(subject, context.tenantId)
  AND roleHasPermission(subject, context.tenantId, report:update)
  AND resource.tenantId == context.tenantId
  AND (resource.ownerId == subject.id OR explicitObjectAcl(subject, resource))
  AND resource.status == draft
  AND requiredSessionAssuranceSatisfied(context)
  AND không có Deny/Indeterminate bắt buộc
```

**Tenant switching không biến membership thành object permission.** Một viewer thuộc `south` có thể vẫn không được đọc report private của người khác trong `south`. Còn một owner `north` không được sửa report `south` chỉ vì ID trùng hoặc trông giống nhau.

### Platform admin và ủy quyền liên tenant

Nếu có role **platform administrator** cần vận hành nhiều tenant, hãy xây **policy đặc biệt**, có phạm vi và audit rõ ràng, thay vì bỏ mọi predicate `tenant_id` khi thấy tên role `superadmin`. Quyền vận hành xuyên tenant, hỗ trợ khách hàng, break-glass và impersonation đều có rủi ro riêng, có thể cần step-up, approval, thời hạn, giới hạn chức năng và cơ chế truy vết.

API chuyển tenant của người dùng thông thường **không nên** được tái sử dụng để tạo một superuser context thiếu ranh giới. Tương tự, delegation hoặc chia sẻ liên tenant phải có đối tượng và người nhận được xác minh, không suy ra từ lựa chọn tenant trên UI.

## 8. TypeScript: Xác minh tenant đích và cập nhật session có kiểm soát

Ví dụ sử dụng mô hình **active tenant ở server session**. Người dùng gọi API để chuyển context, còn PIP lấy tenant, membership và session từ nguồn có thẩm quyền. Khi cập nhật, server dùng **compare-and-set (CAS)** theo phiên bản session để tránh hai request chuyển tenant cùng ghi đè mà không biết.

```ts
type Role = "viewer" | "editor" | "approver";

type VerifiedIdentity = {
  subjectId: string;
  sessionId: string; // từ middleware authn đã xác minh
};

type TrustedSession = {
  id: string;
  subjectId: string;
  subjectActive: boolean; // identity service xác minh account chưa bị khóa
  valid: boolean;
  revoked: boolean;
  expiresAtMs: number;
  activeTenantId: string | null;
  contextVersion: number;
  mfaVerifiedAtMs?: number; // từ identity/session authority
};

type TenantFacts = {
  id: string;
  state: "active" | "suspended";
  requiresRecentMfaToSwitch: boolean;
};

type MembershipFacts = {
  subjectId: string;
  tenantId: string;
  state: "active" | "suspended" | "pending" | "removed";
  roles: Role[];
  revision: number;
};

// Các adapter PIP phải validate dữ liệu nguồn ở runtime và xác thực
// dịch vụ. Đoạn mã giả định kiểu bên dưới đã được kiểm chứng.
interface TenantPip {
  getSession(sessionId: string): Promise<TrustedSession | null>;
  getTenant(tenantId: string): Promise<TenantFacts | null>;
  getMembership(
    subjectId: string, tenantId: string,
  ): Promise<MembershipFacts | null>;
}

interface SessionStore {
  compareAndSetTenant(input: {
    sessionId: string;
    expectedContextVersion: number;
    nextTenantId: string;
  }): Promise<
    | { ok: true; newContextVersion: number }
    | { ok: false }
  >;
}

type SwitchResult =
  | { effect: "Switched"; tenantId: string; contextVersion: number }
  | { effect: "Deny"; reason: string }
  | { effect: "StepUpRequired"; reason: string }
  | { effect: "Retry"; reason: string }
  | { effect: "Unavailable"; reason: string };

function isTenantId(value: unknown): value is string {
  // Chỉ ví dụ về định dạng canonical; production có thể dùng UUID/slug.
  return typeof value === "string" &&
    /^[a-z][a-z0-9-]{1,47}$/.test(value);
}

function recentMfa(session: TrustedSession, nowMs: number): boolean {
  const at = session.mfaVerifiedAtMs;
  return typeof at === "number" &&
    Number.isFinite(at) && at <= nowMs &&
    nowMs - at <= 5 * 60_000;
}

async function switchActiveTenant(
  identity: VerifiedIdentity,
  requestedTenant: unknown,
  pip: TenantPip,
  store: SessionStore,
  nowMs: number,
): Promise<SwitchResult> {
  const deny = (reason: string): SwitchResult => ({ effect: "Deny", reason });
  if (!isTenantId(requestedTenant)) return deny("invalid_tenant_id");
  if (!Number.isFinite(nowMs)) return deny("invalid_server_time");

  let session: TrustedSession | null;
  let tenant: TenantFacts | null;
  let membership: MembershipFacts | null;
  try {
    // Các thuộc tính phải đến từ PIP đã xác thực và có deadline.
    [session, tenant, membership] = await Promise.all([
      pip.getSession(identity.sessionId),
      pip.getTenant(requestedTenant),
      pip.getMembership(identity.subjectId, requestedTenant),
    ]);
  } catch {
    return { effect: "Unavailable", reason: "trusted_source_unavailable" };
  }

  if (!session || !session.subjectActive ||
      !session.valid || session.revoked ||
      session.subjectId !== identity.subjectId ||
      session.id !== identity.sessionId ||
      !Number.isFinite(session.expiresAtMs) ||
      nowMs >= session.expiresAtMs ||
      !Number.isSafeInteger(session.contextVersion) ||
      session.contextVersion < 0)
    return deny("invalid_session");

  if (!tenant || !membership ||
      tenant.id !== requestedTenant ||
      membership.tenantId !== requestedTenant ||
      membership.subjectId !== identity.subjectId ||
      tenant.state !== "active" || membership.state !== "active")
    return deny("tenant_not_available_to_subject");

  if (tenant.requiresRecentMfaToSwitch &&
      !recentMfa(session, nowMs)) {
    return { effect: "StepUpRequired", reason: "mfa_for_tenant_switch" };
  }

  // CAS cần được triển khai nguyên tử tại session store; không chỉ
  // load, thay field và save mà không có điều kiện version.
  try {
    const update = await store.compareAndSetTenant({
      sessionId: session.id,
      expectedContextVersion: session.contextVersion,
      nextTenantId: requestedTenant,
    });
    if (!update.ok) return { effect: "Retry", reason: "context_changed" };
    return {
      effect: "Switched",
      tenantId: requestedTenant,
      contextVersion: update.newContextVersion,
    };
  } catch {
    return { effect: "Unavailable", reason: "session_store_unavailable" };
  }
}
```

### Những giới hạn cần hiểu đúng

- **CAS trên session** bảo vệ việc ghi ngữ cảnh theo phiên bản. Triển khai thật còn phải ràng buộc điều kiện session chưa bị thu hồi/hết hạn ngay trong thao tác cập nhật, không chỉ so `contextVersion`.
- **Membership có thể bị thu hồi giữa lúc PIP trả kết quả và lúc CAS commit.** Hệ thống cần cam kết độ mới/revision, invalidation hoặc kiểm tra có thẩm quyền thích hợp; **mọi API dữ liệu vẫn phải xác minh membership mới** theo rủi ro hành động.
- Ví dụ trả `StepUpRequired` khi tenant đích cần MFA, nhưng không tự thực thi chuyển tenant sau khi client nói “đã MFA”. PEP phải gọi luồng step-up thật, ràng buộc subject/session/tenant và đánh giá lại yêu cầu chuyển sau khi thành công.
- Nếu token **đã gắn cứng tenant** `north` và không cho phép switch qua session, handler cần từ chối hoặc dùng luồng token exchange được thiết kế, không tự ghi `south` vào session làm token đổi ý nghĩa.
- Mã giả định `getSession`, `getTenant`, `getMembership` đã xác minh schema ở runtime; `subjectActive` từ identity source không được phép là cờ tự khai. Dữ liệu `roles` từ membership chỉ cần cho quyết định các API kế tiếp; **không được sao chép** role `north` vào trường role toàn cục của session khi chuyển.

### Handler thực thi bước switch

```ts
// Pseudocode: helper/response tùy framework, không phải file chạy độc lập.
async function switchTenantHandler(req: HttpRequest) {
  const identity = await requireVerifiedIdentity(req);
  await requireCsrfProtectionIfCookieSession(req);

  const outcome = await switchActiveTenant(
    identity,
    req.body.tenantId,
    tenantPip,
    serverSessionStore,
    Date.now(),
  );
  await auditTenantSwitch({
    actorId: identity.subjectId,
    sessionId: identity.sessionId,
    requestedTenant: isTenantId(req.body.tenantId)
      ? req.body.tenantId : undefined,
    effect: outcome.effect,
  });

  if (outcome.effect === "StepUpRequired")
    return beginVerifiedStepUpForTenant(req, outcome);
  if (outcome.effect === "Retry") return conflictResponse();
  if (outcome.effect === "Unavailable") return serviceUnavailableResponse();
  if (outcome.effect === "Deny") return forbiddenOrNotFoundResponse();
  return okResponse({
    activeTenantId: outcome.tenantId,
    contextVersion: outcome.contextVersion,
  });
}
```

Một lỗi thường gặp là client gửi `{tenantId, role:"admin"}` rồi server lưu cả hai field vào session. Endpoint switch **chỉ được phép thay ngữ cảnh tenant đã xác minh**; role, permission, owner và các thuộc tính quyền luôn được lấy từ nguồn đáng tin trong tenant mới.

## 9. Kiểm tra tenant boundary trong SQL và ghi dữ liệu

Ngay cả khi request context đã xác minh, truy vấn đối tượng cần giữ **tenant ID trong predicate**, đặc biệt khi ID là UUID hoặc số ID được dùng ở nhiều tenant.

### Đọc và danh sách

```sql
-- reportId là định danh ứng viên. Tenant lấy từ request context đã kiểm tra.
SELECT id, tenant_id, owner_id, title, status, version
FROM reports
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId;
```

Danh sách phải lọc thêm quyền object, ví dụ owner hoặc ACL, không chỉ membership:

```sql
SELECT r.id, r.title, r.status
FROM reports r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1
      FROM report_acl a
      WHERE a.report_id = r.id
        AND a.tenant_id = r.tenant_id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_read = TRUE
    )
  )
ORDER BY r.id
LIMIT :limit OFFSET :offset;
```

Đây là policy ví dụ về owner/ACL; hệ thống có thể cần kiểm tra classification, role, trạng thái và điều kiện khác. Dùng tenant-scoped SQL **không thay** PDP/permission `report:list` hoặc `report:read`.

### Ghi có điều kiện: Không chỉ check tenant một lần

```sql
UPDATE reports
SET title = :validatedTitle,
    version = version + 1
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

Chỉ coi thành công nếu đúng một record được cập nhật. Kiểm tra tenant, owner, trạng thái và version **ngay lúc ghi** giúp hạn chế time-of-check to time-of-use (TOCTOU) nếu report thay đổi sau quyết định. Quyền role/membership ở một dịch vụ khác vẫn cần chiến lược độ mới riêng; SQL ở một database không tự tạo transaction giữa các hệ thống.

### Tạo đối tượng trong tenant mới

`POST /reports` cần permission `report:create` ở tenant **đã xác minh**. Server phải tự gán `tenant_id` và `created_by/owner_id` từ context, không tin các giá trị này trong JSON body. Sau khi chuyển tenant, nếu client vẫn gửi payload của tenant cũ chứa `tenantId=north`, server nên từ chối trường cấm/không khớp hoặc bỏ qua theo hợp đồng rõ ràng, nhưng **không** dùng nó làm phạm vi ghi.

```sql
INSERT INTO reports (id, tenant_id, owner_id, title, status, version)
VALUES (
  :serverGeneratedId,
  :verifiedTenantId,
  :verifiedSubjectId,
  :validatedTitle,
  'draft',
  1
);
```

## 10. Database row-level security (RLS) và connection pooling

Với database hỗ trợ **row-level security**, có thể tạo một lớp bảo vệ bổ sung. Ví dụ PostgreSQL:

```sql
ALTER TABLE reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE reports FORCE ROW LEVEL SECURITY;

CREATE POLICY reports_tenant_boundary
ON reports
FOR ALL
USING (tenant_id = current_setting('app.current_tenant', true))
WITH CHECK (tenant_id = current_setting('app.current_tenant', true));
```

Trong ứng dụng dùng connection pool, gán tenant **theo transaction**:

```sql
BEGIN;

-- :verifiedTenantId phải là dữ liệu do server xác minh.
SELECT set_config('app.current_tenant', :verifiedTenantId, true);

SELECT id, title FROM reports WHERE id = :reportId;

COMMIT;
```

Ý nghĩa bảo vệ và giới hạn:

- `set_config(..., true)` trong PostgreSQL đặt giá trị **local trong transaction**. Phải bảo đảm mọi truy vấn được bảo vệ dùng đúng transaction/connection. Không dựa vào `SET` ở scope connection lâu dài rồi trả connection về pool, vì tenant của request sau có thể kế thừa nhầm.
- Nếu `app.current_tenant` chưa được đặt thì `current_setting(..., true)` trả `NULL`; biểu thức so sánh tenant không cho match trong ví dụ này. Tuy vậy phải kiểm tra toàn bộ policy và đặc quyền DB; không giả định tất cả code path sẽ tự deny.
- Role database của ứng dụng **không được BYPASSRLS** hoặc sở hữu bảng với đặc quyền vượt qua policy không kiểm soát. `FORCE ROW LEVEL SECURITY` giúp owner tuân thủ policy trong những trường hợp liên quan, nhưng **superuser và role BYPASSRLS** vẫn có thể vượt RLS.
- RLS bảo vệ theo **tenant row**, không tự cấp/giới hạn permission nghiệp vụ, ACL object, cột field, hoặc quyết định step-up. Cũng cần ràng buộc cho bảng `comments`, `attachments` và các quan hệ/join tương ứng.
- Các công cụ migration, admin/job hay truy vấn analytics có thể có connection/role đặc biệt: phải thiết kế riêng, không dùng RLS như lý do bỏ kiểm tra ủy quyền.

**Khi switching**, lỗi nguy hiểm là đặt `app.current_tenant=north` trên kết nối dùng chung, rồi request của `south` mượn đúng kết nối đó. Cách gắn ngữ cảnh theo transaction và test pool reuse giúp phát hiện lớp rò rỉ này.

## 11. Cache, client state và phản hồi của request cũ

Ngay cả khi backend lọc dữ liệu đúng, UI và cache có thể trộn dữ liệu từ hai tenant:

```text
T1  Tab hiển thị north, gửi GET /reports (request chậm).
T2  Người dùng chọn south, UI xóa danh sách north.
T3  GET /reports của south trả về, UI hiển thị south.
T4  GET /reports cũ của north hoàn tất sau, UI ghi đè màn hình south.
```

Đây thường là lỗi **state isolation ở client**, có thể làm lộ dữ liệu vốn đã được cấp cho tenant khác trong một ngữ cảnh UI không mong muốn. Nó **không thay thế** việc bảo vệ backend, và có thể làm người dùng sửa nhầm dữ liệu khi hành động tiếp theo sử dụng ID của màn hình cũ.

Biện pháp:

1. Key client cache/query bằng **tenant đã xác minh** cùng subject, resource, filter và điều kiện ảnh hưởng tới quyền.
2. Khi đổi tenant, reset selection, form nháp, pagination, state báo cáo và dữ liệu hiển thị tenant cũ; hủy request cũ nếu có thể.
3. Gắn context generation/version cho request; khi response đến, **chỉ render nếu version/tenant còn phù hợp**. Cancellation không bảo đảm response đã về không bị render.
4. Không lưu private data trong global store hoặc local storage dùng lại giữa tenant mà thiếu phân vùng/xóa theo policy.
5. Dùng cache HTTP/CDN thận trọng: response tùy authorization/tenant không được đặt public cache key chỉ theo `/reports`.

### Cache quyền và object trên server

| Cache | Khóa/phạm vi cần xem xét | Rủi ro nếu thiếu |
|---|---|---|
| Role/membership | Subject ID, tenant ID, entitlement revision | Dùng role `editor` của north trong south |
| Resource metadata | Tenant, type, canonical resource ID, version | Trả object cùng ID nhưng tenant khác |
| Authorization decision | Subject, tenant, action, resource, policy version, context/ACL phụ thuộc | Dùng `Permit` cũ khi đổi tenant hoặc thu hồi |
| Session context | Session ID, active tenant, context version, expiry | Request dùng context bị thay đổi mà không biết |
| API response | Tenant/subject và các filter/field permission liên quan | Lộ dữ liệu trong cache/CDN hoặc tab khác |

Chỉ thêm tenant vào cache key **chưa đủ** khi role, ACL, session assurance hoặc classification thay đổi; cần TTL/invalidation đúng cam kết thu hồi. Không dùng `Permit` cache từ tenant cũ làm fallback khi PIP tenant mới timeout.

## 12. Tenant context trong các đường thực thi phụ

Tenant switching không chỉ ảnh hưởng các request REST thông thường. Một hệ thống đầy đủ còn có worker, WebSocket, GraphQL, file storage, tìm kiếm và báo cáo phân tích.

### 12.1. Job nền và hàng đợi

Giả sử An đang ở `north` và tạo job export; ngay sau đó chuyển sang `south`. Nếu worker lúc chạy đọc một biến `session.activeTenantId` hiện hành thay vì tenant được xác minh khi tạo job, nó có thể xuất nhầm dữ liệu south bằng quyền north hoặc ngược lại.

Job phải mang **ngữ cảnh đã được kiểm chứng có phạm vi** và thời hạn phù hợp, ví dụ:

```json
{
  "jobId": "job_opaque_103",
  "requestedBy": "an",
  "tenantId": "north",
  "action": "report:export",
  "resourceScope": "authorized-report-selection-reference",
  "policyVersion": "report-export-v5",
  "requestedAt": "2026-11-28T09:00:00Z",
  "status": "queued"
}
```

`tenantId` ở job là giá trị do **server ghi sau khi xác minh**, không phải chuỗi client tự khai. Khi worker chạy phải có cơ chế thích hợp để **kiểm tra lại quyền export, membership và đối tượng**, hoặc một grant/snapshot ngắn hạn được cấp rõ ràng theo chính sách. Không chạy job bằng quyền của service account rồi bỏ qua phạm vi user. Chuyển active tenant sau khi tạo job **không tự động làm đổi tenant của job**; muốn hủy job cũ khi switching là chính sách riêng, cần thực thi và kiểm thử.

### 12.2. WebSocket, SSE và subscriptions

Một kết nối WebSocket có thể mở trong `north` rồi người dùng chuyển UI sang `south`. Cần xác định:

- **Kết nối gắn tenant:** subscription `north` tiếp tục hoặc bị hủy theo policy, nhưng không tự chuyển nhận sự kiện `south` khi chưa xác minh lại.
- **Subscribe lại tenant mới:** server kiểm tra membership, quyền theo topic/object và các điều kiện session. Không nhận `{"subscribeTenant":"south"}` như bằng chứng.
- **Quyền bị thu hồi:** hệ thống cần cơ chế cập nhật quyền, recheck khi subscribe và/hoặc khi phát sự kiện theo độ mới cam kết.
- **Cache/pub-sub topic:** key sự kiện cần ràng buộc tenant và resource; không phát cùng một topic toàn cục rồi để client tự lọc dữ liệu.

### 12.3. GraphQL, batch và nested routes

Một GraphQL query có thể yêu cầu nhiều tài nguyên:

```graphql
query {
  report(id: "N-101") { id title }
  recentReports { id title }
}
```

Nếu request đã gắn ngữ cảnh `south`, các resolver phải cùng dùng **tenant context được kiểm tra** của request và đánh giá object-level cho từng tài nguyên. Không để root resolver dùng south nhưng nested resolver gọi service bằng quyền all-tenant rồi trả report north.

Với batch `POST /reports/bulk-update`, mọi ID phải thuộc tenant đang được phép và đáp ứng policy trên từng object; không chỉ kiểm tra ID đầu. Các đường `/folders/:id/reports/:reportId` cần xác minh report thật sự thuộc folder và tenant đã xác minh.

### 12.4. File storage và signed URL

Không suy tenant từ tên file tùy ý hoặc đường dẫn storage do client truyền. Khi tạo link tải, API cần xác minh người gọi có quyền với **file/job ở tenant cụ thể**, file thuộc đúng resource/owner hoặc ACL. Signed URL có thể tiếp tục hợp lệ đến hạn dù user vừa switch tenant hoặc mất quyền; nếu cần thu hồi tức thời, phải có cơ chế kiểm tra/revoke URL hoặc object phù hợp, không chỉ cập nhật session.

### 12.5. Search index, analytics và dữ liệu tổng hợp

Kết quả `search`, `count`, `dashboard` hay `export all` cũng phải lọc theo tenant và đối tượng. Dù response không chứa nội dung report, số lượng, tên chủ đề hoặc thống kê tổng hợp của tenant khác vẫn có thể là rò rỉ. Search index có thể lưu bản ghi thuộc nhiều tenant; query cần tenant filter từ context tin cậy, và chỉ những field/search facet được policy cho phép.

## 13. Token, phiên, CSRF và ngữ cảnh chuyển tenant

### Tenant trong access token

Giả sử access token được ký với `tenant_id=north`. Khi UI chọn `south`, **không thể tự sửa claim token**. Phải dùng cơ chế được hệ thống xác thực hỗ trợ:

1. Client yêu cầu chuyển tenant theo luồng do server/IdP quản lý.
2. Server/authority xác minh membership và policy của tenant đích.
3. Nếu được phép, phát token/credential **scope phù hợp** cho tenant đích hoặc chuyển sang mô hình per-request đã định nghĩa.
4. API xác minh signature, issuer, audience, expiration, token type và tenant binding trước khi xử lý.
5. Role/permission token phải có ngữ nghĩa rõ về tenant, độ mới và thu hồi; không giữ entitlement tenant cũ làm quyền của tenant mới.

Một token hợp lệ vẫn có thể mang membership/role **đã cũ**. Với yêu cầu cần thu hồi nhanh, cần thời hạn token, introspection, version hoặc invalidation thích hợp. Không dùng claim `tenant_id` như bằng chứng resource thuộc tenant đó — `resource.tenantId` vẫn phải xác minh từ nguồn tài nguyên.

### Cookie session và CSRF

Với cookie authentication, `POST /session/active-tenant` thay đổi trạng thái. Cần chống **CSRF** phù hợp với framework, kiểm tra origin/referer nếu áp dụng, dùng cookie `Secure`, `HttpOnly`, `SameSite` thích hợp và phiên đủ hạn. **GET** chỉ để chọn tenant không nên làm mutation trạng thái phiên.

Việc rotate session ID sau thao tác nhạy cảm có thể là một biện pháp phòng vệ tùy mô hình; đặc biệt cần chống session fixation tại đăng nhập. Đừng đổi tenant bằng cách tạo cookie mới cho một tài khoản khác mà không buộc identity hoặc dùng session ID do client tự đặt.

### Step-up theo tenant đích

Một tenant có chính sách MFA mạnh hơn tenant khác. Nếu từ `north` sang `south` cần step-up, PEP phải yêu cầu một **challenge thực** được ràng buộc subject, session và tenant đích. Khi challenge hoàn tất, server **đọc lại membership/tenant status và quyết định switch**; không coi callback MFA là Permit vĩnh viễn. Nếu user không phải thành viên south, không nên yêu cầu MFA rồi sau đó mới phát hiện thiếu quyền một cách gây rò thông tin.

### Đăng xuất, thu hồi và trạng thái phiên

Khi subject bị khóa hoặc membership tại tenant hiện hành bị thu hồi, thao tác sau đó phải bị chặn **dù active tenant trên session vẫn lưu ID cũ**. Không cần đợi user switch sang tenant khác mới kiểm tra. Nếu user mất membership south trong lúc đang ở south, hệ thống có thể yêu cầu chọn tenant khác, nhưng không nên tự chuyển về north và thực thi request cũ dưới context mới. Request bị từ chối phải giữ nguyên đối tượng/action và tránh side effect.

## 14. Lỗi thường gặp khi tenant switching

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Client tự đặt `X-Tenant: other` rồi được phục vụ | Bypass membership, đọc/ghi xuyên tenant | Resolve tenant ứng viên; kiểm tra membership và token/session binding |
| Gộp role của mọi tenant | Role `admin` ở north thành admin ở south | Lấy entitlement theo `(subject, tenant)` và action/resource |
| Dùng ID report mà không có tenant predicate | BOLA/IDOR khi ID trùng hoặc bị đoán | Query `WHERE id AND tenant_id`, kiểm tra ACL |
| Session-wide tenant thay đổi khi request đang chạy | Check north, ghi south hoặc lỗi hiển thị | Immutable request context, version/conditional write |
| Hai tab chia sẻ state nhưng không xử lý response muộn | Dữ liệu north hiển thị trong south | Reset state, cache tenant-scoped, context generation |
| Cache key chỉ theo `userId` hoặc `reportId` | Trả permission/data của tenant khác | Scope cache theo tenant, resource, policy, entitlement |
| Connection pool giữ `current_tenant` cũ | Query của tenant mới dùng context DB cũ | Gắn RLS context theo transaction và test pool reuse |
| Worker đọc active tenant mới thay vì tenant của job | Xuất/sửa nhầm dữ liệu trong tenant khác | Immutable job scope, reauthorize lúc chạy |
| Mọi WebSocket topic đều dùng `reports` | Sự kiện nhiều tenant bị trộn | Tenant-scoped topic và check subscription |
| UI ẩn tenant mà user không thuộc | API vẫn cho truy cập tenant bằng URL | Phân quyền ở server, không dựa vào menu |
| Platform admin bypass toàn bộ policy mặc định | Lộ dữ liệu không liên quan nhiệm vụ | Permission admin có phạm vi, approval, audit |
| PIP membership timeout rồi dùng role tenant trước | Fail open khi thiếu dữ liệu | Không có Permit thì không thực thi |
| Dùng tenant của body để ghi object mới | Mass assignment trường `tenantId` | Tenant lấy từ request context đáng tin |
| Báo switch thành công trước khi session commit | Client/backend không nhất quán | Chỉ trả thành công sau CAS/transaction thành công |

### Một tình huống “confused deputy”

Service A nhận `tenantId=south` từ frontend rồi gọi service B bằng credential toàn quyền. Nếu B chỉ thấy “service A đã xác thực” và không xác minh subject cuối/tenant/resource, A trở thành **confused deputy**: quyền kỹ thuật của dịch vụ bị lợi dụng để vượt tenant boundary.

Thiết kế service-to-service cần chuyển **ngữ cảnh ủy quyền được xác minh hoặc token có phạm vi**, bảo đảm B cũng áp chính sách cần thiết đối với subject, tenant và action. Không dựa duy nhất vào nguồn mạng nội bộ hoặc tên service để cấp quyền truy cập mọi tenant.

## 15. Kiểm toán, vận hành và thay đổi policy

Tenant switch là sự kiện thay đổi ngữ cảnh có thể ảnh hưởng đến những thao tác tiếp theo. Audit nên phân biệt:

- **Switch attempted:** subject/session, tenant đích được yêu cầu, tenant hiện tại nếu được phép ghi log, thời điểm, reason code.
- **Switch denied/step-up:** vì thiếu membership, session invalid, tenant suspended, cần assurance hay PIP lỗi; không tiết lộ metadata nhạy cảm cho client.
- **Switch committed:** tenant trước/sau, context version trước/sau và kết quả commit thật.
- **Data action:** mỗi request đọc/ghi vẫn có tenant đã xác minh, action, canonical resource ID/type, policy version, decision và kết quả nghiệp vụ.
- **Background action/download:** job/file được tạo trong tenant nào, quyền được đánh giá lúc nào, ai tải và outcome.

Không log bearer token, cookie, MFA secret, tenant nội bộ không cần thiết hoặc toàn bộ payload dữ liệu khách hàng. Với tenant ID nhạy cảm, áp chính sách hạn chế quyền đọc log.

Theo dõi chỉ số như số lần switch bị từ chối, số mismatch session/path/token tenant, nguồn membership unavailable, cache cross-tenant contamination trong test, RLS context missing và query trả đối tượng ngoài tenant. Những tín hiệu này giúp phát hiện regression khi thêm tính năng hoặc đổi chính sách.

### Thay đổi role và membership

Khi user bị xóa khỏi tenant, role bị giảm, tenant bị suspend hoặc policy permission thay đổi, **không chỉ cập nhật menu tenant trên UI**. Quyết định dữ liệu, subscription, worker, access token và cache phải tuân thủ cam kết hiệu lực thu hồi quyền. Một session có `activeTenantId=south` cũ không tạo quyền sống mãi trong south.

Nếu cần migrate một tenant sang shard/database khác, phải giữ đúng bản đồ tenant→data store được server kiểm chứng. Không cho client chọn connection string, schema hoặc shard tùy ý theo tenant ID. RLS, ACL, unique constraint và identifier mapping cần được kiểm tra trong suốt quá trình chuyển đổi.

## 16. Ma trận kiểm thử Tenant switching

Giả sử An là `editor` ở `north`, `viewer` ở `south` và không thuộc `east`. Tenant `paused` bị tạm ngừng. Một số report của north/south có ID số giống nhau; đối với report private, chỉ owner/ACL hợp lệ được đọc. Hệ thống dùng **server session active tenant** với `contextVersion` và database pool.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | An chuyển `north → south`, membership south active | Switch thành công, context version tăng |
| T02 | An chuyển sang `east` không có membership | Từ chối, session vẫn giữ tenant trước |
| T03 | An chuyển sang `paused` (suspended) | Từ chối dù trước đây có membership |
| T04 | Membership south là `pending` hoặc `removed` | Từ chối, không coi là active |
| T05 | Client gửi tenant ID không đúng format / sai kiểu | Validation failure, không thay session |
| T06 | Session đã revoked/hết hạn, client gửi switch | Từ chối, không cập nhật session |
| T07 | Client gửi `role=admin` cùng `tenantId=south` | Role trong session/permission không bị client thay đổi |
| T08 | An đọc report south được phép sau switch | Chỉ dữ liệu south theo object policy |
| T09 | An cố update report south bằng role editor của north | Từ chối vì chỉ có viewer tại south |
| T10 | An có quyền đọc south nhưng cố đọc report north theo ID | Từ chối, không lộ metadata/record north |
| T11 | Hai tenant có report cùng ID `42` | Không trả nhầm record do thiếu tenant predicate/cache key |
| T12 | User có role viewer south nhưng report south private của Bob | Object-level tiếp tục chặn |
| T13 | Hai switch `north→south` và `north→north` chạy đồng thời | CAS/version phát hiện xung đột; không có ghi đè mù |
| T14 | Tab A gửi GET north chậm, tab B switch sang south | Response north không ghi đè UI south; server không trộn query |
| T15 | Request update north bắt đầu trước switch, hoàn tất sau switch | Tuân thủ policy request context/revision; không ghi nhầm south |
| T16 | Client đổi `X-Tenant-Id` hoặc URL nhưng token còn gắn north | Bị từ chối nếu binding không cho override; không vượt quyền |
| T17 | Token south chưa ký/không đúng audience/đã hết hạn | Không trở thành trusted context |
| T18 | Membership north bị thu hồi sau khi session vẫn active north | Request tiếp theo bị chặn theo cam kết độ mới |
| T19 | Role editor south bị thu hồi nhưng cache còn `Permit` | Không dùng lại quyết định cũ trái cam kết |
| T20 | PIP membership bị timeout khi switch | Không chuyển tenant; báo lỗi an toàn |
| T21 | PIP resource/classification lỗi ở request sau switch | Fail closed, không xuất dữ liệu đoán quyền |
| T22 | Client gửi `tenantId=north` trong POST create khi context south | Server không tạo record north bằng giá trị body |
| T23 | RLS context trong DB bị thiếu hoặc bị reuse từ connection trước | Không có row sai tenant; transaction reset đúng |
| T24 | Export job tạo trong north, UI switch sang south trước khi worker chạy | Worker dùng scope/job north đã xác minh, recheck đúng policy |
| T25 | WebSocket subscribe north trước switch sang south | Không tự phát sự kiện south/north sai scope |
| T26 | Download file của job tenant khác với job ID biết trước | Từ chối theo quyền job/file và tenant |
| T27 | GraphQL nested resolver, search/count/analytics sau switch | Không trả dữ liệu/metadata ngoài tenant |
| T28 | Switch bằng cookie session nhưng thiếu CSRF token hợp lệ | Từ chối mutation theo cơ chế CSRF được áp dụng |
| T29 | Tenant south yêu cầu MFA mới, An chưa step-up | Yêu cầu xác thực bổ sung, không commit context |
| T30 | Step-up hoàn tất nhưng membership south bị thu hồi trước khi retry | Đánh giá lại, từ chối switch |

**Chỉ test HTTP status chưa đủ.** Với các ca trên, cần kiểm tra kết quả thực tế:

1. **Session store**: tenant, version, session/identity có giữ đúng trạng thái trước/sau các lần switch thất bại?
2. **Database**: report ở tenant không được phép có bị đọc, cập nhật hoặc tạo không; query có tenant predicate thật không?
3. **UI/cache**: data của tenant cũ có xuất hiện sau khi switch hoặc sau khi response muộn trả về không?
4. **Worker/event**: file, job, WebSocket, GraphQL, analytics có thực thi theo đúng scope không?
5. **Audit**: có phân biệt switch request, commit, Deny và action trên tài nguyên không?

### Unit test TypeScript cho switch có kiểm soát

Các ví dụ dưới sử dụng giao diện ở mục 8; `expect` giả định Jest/Vitest và chỉ minh họa điều kiện quyết định. Một bộ integration test cần dùng session store/DB/PIP thật.

```ts
const NOW = 1_800_000_000_000;

const baseSession: TrustedSession = {
  id: "sess-1", subjectId: "an", subjectActive: true,
  valid: true, revoked: false,
  expiresAtMs: NOW + 60 * 60_000,
  activeTenantId: "north", contextVersion: 3,
  mfaVerifiedAtMs: NOW - 60_000,
};
const identity: VerifiedIdentity = {
  subjectId: "an", sessionId: "sess-1",
};
const tenant: TenantFacts = {
  id: "south", state: "active", requiresRecentMfaToSwitch: false,
};
const membership: MembershipFacts = {
  subjectId: "an", tenantId: "south", state: "active",
  roles: ["viewer"], revision: 4,
};

function testPip(overrides: {
  session?: TrustedSession | null;
  tenant?: TenantFacts | null;
  membership?: MembershipFacts | null;
} = {}): TenantPip {
  return {
    getSession: async () =>
      Object.prototype.hasOwnProperty.call(overrides, "session")
        ? overrides.session ?? null : baseSession,
    getTenant: async () =>
      Object.prototype.hasOwnProperty.call(overrides, "tenant")
        ? overrides.tenant ?? null : tenant,
    getMembership: async () =>
      Object.prototype.hasOwnProperty.call(overrides, "membership")
        ? overrides.membership ?? null : membership,
  };
}

let commits = 0;
const store: SessionStore = {
  compareAndSetTenant: async input => {
    commits++;
    expect(input.expectedContextVersion).toBe(3);
    expect(input.nextTenantId).toBe("south");
    return { ok: true, newContextVersion: 4 };
  },
};

const success = await switchActiveTenant(
  identity, "south", testPip(), store, NOW,
);
expect(success).toEqual({
  effect: "Switched", tenantId: "south", contextVersion: 4,
});
expect(commits).toBe(1);

const noMember = await switchActiveTenant(
  identity, "south", testPip({ membership: null }), store, NOW,
);
expect(noMember.effect).toBe("Deny");
expect(commits).toBe(1);

const badTenant = await switchActiveTenant(
  identity, "south", testPip({
    tenant: { ...tenant, state: "suspended" },
  }), store, NOW,
);
expect(badTenant.effect).toBe("Deny");
expect(commits).toBe(1);

const needMfa = await switchActiveTenant(
  identity, "south", testPip({
    tenant: { ...tenant, requiresRecentMfaToSwitch: true },
    session: { ...baseSession, mfaVerifiedAtMs: NOW - 10 * 60_000 },
  }), store, NOW,
);
expect(needMfa.effect).toBe("StepUpRequired");
expect(commits).toBe(1);

const revoked = await switchActiveTenant(
  identity, "south", testPip({
    session: { ...baseSession, revoked: true },
  }), store, NOW,
);
expect(revoked.effect).toBe("Deny");
expect(commits).toBe(1);
```

Unit test trên chứng minh một số trường hợp từ chối **không gọi store commit**, nhưng chưa kiểm chứng CAS nguyên tử hay session thật có thực sự được cập nhật. Với kiểm thử đồng thời, dùng store có khả năng so phiên bản thật, gửi hai request switch đồng thời và khẳng định chỉ thao tác có `expectedContextVersion` khớp được commit.

### Integration test cho RLS connection pooling

Trong môi trường thử nghiệm có **ít nhất hai tenant với dữ liệu gần giống nhau**, hãy liên tục chạy transaction `north` rồi `south` trên một connection pool nhỏ. Kiểm tra rằng query không gắn tenant context trả **0 record**, query tenant south không nhận bản ghi north, và connection bị reuse sau commit/rollback không còn `app.current_tenant` cũ. Đồng thời chạy test role DB không có đặc quyền BYPASSRLS và mọi bảng liên quan có chính sách đúng. Phép thử này nhắm đúng lỗi có thể chỉ xuất hiện khi traffic cao và tái sử dụng kết nối.

## 17. Bài tập tình huống: Hai tab, hai tenant và một export job

Một ứng dụng quản lý hóa đơn có hai tenant `alpha` và `beta`. Người dùng Hòa là `billing_admin` ở `alpha`, nhưng chỉ `viewer` ở `beta`. Cả hai tenant có hóa đơn với ID `INV-42` (ID chỉ duy nhất trong tenant).

Ứng dụng lưu `activeTenantId` trong server session, dùng một React Query cache với key `["invoices"]` và có API:

```http
POST  /session/active-tenant
GET   /invoices/:id
PATCH /invoices/:id
POST  /invoices/export
GET   /exports/:jobId/download
```

Diễn biến:

1. Tab A đang ở `alpha`, gửi `GET /invoices/INV-42` nhưng mạng chậm.
2. Tab B chuyển phiên sang `beta` và bắt đầu xem danh sách.
3. Tab A nhận response cũ của `alpha`, đồng thời người dùng nhấn nút sửa hóa đơn.
4. Một export job đã tạo tại `alpha` đang chờ worker chạy; sau switch, worker đọc `session.activeTenantId` hiện tại.
5. Lúc này Hòa còn cố gửi `PATCH /invoices/INV-42` với body `{"tenantId":"alpha","status":"paid"}` trong context `beta`.

**Câu hỏi:**

1. Có những điểm nào có thể trộn tenant ở API, client cache, job và database? Phân biệt lỗi UI với lỗ hổng authorization.
2. Hóa đơn `INV-42` được resolve như thế nào để không nhầm bản ghi giữa alpha và beta?
3. Tại bước sửa, backend phải kiểm tra những điều kiện nào ngoài `billing_admin`? Có được tin `tenantId` từ body không?
4. Nếu dùng session-wide tenant, tab A cần xử lý thế nào khi context version đã thay đổi? Nếu dùng per-request tenant, điều kiện nào khác đi?
5. Export job cần mang thông tin tenant và quyền nào? Việc switch beta có tự làm job alpha chuyển thành beta hoặc hủy job không?
6. Nếu DB dùng RLS theo `app.current_tenant`, bạn sẽ thiết kế transaction và test reuse connection ra sao?
7. Viết ít nhất tám ca kiểm thử âm tính và hai ca thành công kiểm tra cả response, database, cache, job và audit.

**Gợi ý:** Bảo vệ tenant trong mọi lớp; canonical object key cần xét tenant. Cache key `["invoices"]` là không đủ; response cũ phải được kiểm tra generation trước khi render. Request update phải lấy tenant đã xác minh cho chính request đó, kiểm tra role **trong beta**, object owner/ACL/trạng thái và ghi có điều kiện. Job alpha phải có scope riêng, không hỏi active tenant mutable của phiên tại lúc chạy. RLS local tenant context phải được đặt trong transaction; không dựa vào giá trị connection còn sót.

## 18. Checklist triển khai và ghi nhớ

Trước khi phát hành chức năng tenant switch, xác nhận:

1. **Identity được xác thực** và tenant đích là lựa chọn có kiểm tra; không tin role, permission hoặc membership do client tự khai.
2. **Membership và trạng thái tenant** được nạp từ nguồn có thẩm quyền, còn active, đúng chủ thể, đủ độ mới và thỏa policy/assurance.
3. **Mô hình ngữ cảnh rõ ràng:** server session, tenant-bound token hay per-request tenant; không tự trộn những nguồn không tương thích.
4. **Thay đổi có kiểm soát:** mutation an toàn, kiểm tra phiên bản/điều kiện session, CSRF phù hợp, chỉ phản hồi thành công sau commit.
5. **Request context ổn định:** không đọc biến tenant mutable nhiều lần cho check và write; xác định hành vi khi switch giữa request.
6. **Permission theo tenant:** role/ACL ở tenant cũ không rò sang tenant mới; membership không thay thế quyền object hoặc field.
7. **Dữ liệu và SQL có scope:** read/list/create/update/delete, join, batch, search, export, storage và RLS đều dùng tenant đã xác minh.
8. **Pool/cache không trộn tenant:** RLS context được đặt local theo transaction; client/server cache key và invalidation có scope đầy đủ.
9. **Job và subscription có ngữ cảnh riêng:** không dùng active tenant mutable của session để quyết định scope của worker đang chạy.
10. **Thu hồi và lỗi là deny-safe:** session/role/membership đổi, PIP timeout, policy Indeterminate hay resource mismatch không gây `Permit` mặc định.
11. **Audit được cả switch và thao tác dữ liệu:** log kết quả commit thật, policy version, context version, tenant và action với dữ liệu tối thiểu.
12. **Có test chéo hai tenant:** nhiều tab, request chậm, token cũ, ID trùng, DB pool reuse, file/job và đường truy cập phụ.

**Ghi nhớ:** **Tenant switching là thay đổi ngữ cảnh được xác minh, không phải thay đổi danh tính hoặc cấp thêm quyền.** Trong mỗi request, PEP/PDP phải đánh giá subject, action, resource và context theo **tenant hiện hành hợp lệ**, với role/permission, object và trường dữ liệu thuộc đúng phạm vi. Tenant từ URL/body/header không được tự quyết định quyền; session version, cache, query, RLS, tác vụ nền và file download cũng cần cùng ranh giới. Khi không xác nhận được tenant/membership/permission hoặc dữ liệu cần thiết, mặc định từ chối an toàn. Nhờ đó việc chuyển qua lại giữa các tổ chức không làm mất tính cô lập dữ liệu.
