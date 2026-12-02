# Gateway không thay service check: Phân quyền tại từng ranh giới microservice

Trong một hệ thống SaaS có nhiều microservice, API gateway xác thực access token và chỉ chuyển request từ người có role `editor` tới `Report API`. Nhìn qua, endpoint `PATCH /reports/R42` có vẻ đã được bảo vệ. Nhưng nếu Report API gọi `Document Service` bằng service account chung, một worker có thể gọi thẳng Document Service, hoặc request đã qua gateway được phép sửa **một báo cáo khác** mà người dùng không sở hữu, thì **quyền trên dữ liệu thực** vẫn chưa được kiểm tra.

**“Gateway không thay service check”** nghĩa là: gateway có thể xác thực, giới hạn traffic và từ chối sớm những request rõ ràng không đủ điều kiện, nhưng **mỗi service sở hữu nghiệp vụ hoặc tài nguyên phải thực thi authorization tại ranh giới của chính mình**. Service cần biết **ai đang yêu cầu, hành động gì, trên tài nguyên nào, trong tenant/ngữ cảnh nào**, từ đó quyết định có cho đọc, sửa, duyệt, xóa, chia sẻ hay xuất dữ liệu hay không. Gateway không tự nhìn thấy mọi ACL, ownership, trạng thái và kết quả ghi xảy ra sâu bên trong hệ thống.

Bài thuộc chương **Microservices** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Module giúp người học nắm phân quyền theo **subject – action – resource – context**, phân biệt authentication với quyết định authorization, vận dụng RBAC/ABAC, quyền theo object/tenant, thực thi ở server, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập. Trong kiến trúc phân tán, những nguyên tắc đó cần được thực thi **ở từng service xử lý dữ liệu** thay vì dựa vào một lớp gateway duy nhất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích gateway có thể bảo vệ những gì và **vì sao chỉ xác thực/kiểm scope ở gateway là không đủ**.
2. Xác định **Policy Enforcement Point (PEP)** tại service, bên cạnh gateway, trong cả đường synchronous và asynchronous.
3. Phân biệt **danh tính người dùng**, **danh tính service gọi**, **principal được ủy quyền**, **resource owner** và **tenant**.
4. Thiết kế truyền identity/authorization context xuyên service an toàn, không tin header/claim do client tự khai.
5. Kết hợp RBAC, ABAC, quyền object/field và tenant với các điều kiện workflow ngay trước side effect.
6. Chống lỗ hổng **BFLA, BOLA/IDOR, confused deputy**, cross-tenant và **TOCTOU** khi gateway đã Permit nhưng dữ liệu thay đổi.
7. Xây dựng service guard, SQL conditional update, chiến lược fail closed, audit, caching/revocation và kiểm thử nhiều entry point.

## 2. Phân biệt “được vào hệ thống” và “được thao tác dữ liệu”

Một request `PATCH /reports/R42` phải vượt nhiều lớp quyết định khác nhau:

| Lớp kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| **Authentication** | Ai đang kết nối? Token/certificate có hợp lệ? | Gateway xác thực token của Alice |
| **Gateway coarse authorization** | Actor/token có được gọi nhóm API/route này? | Token có scope `reports:write` để vào Report API |
| **Service function-level** | Actor có quyền nghiệp vụ `report:update`? | Alice có quyền update tại tenant alpha |
| **Service object-level** | Actor có quyền sửa **R42 cụ thể** không? | Alice là owner hoặc editor ACL của R42 |
| **Tenant/ABAC** | Resource và actor có cùng tenant, đúng trạng thái/context? | R42 thuộc alpha, ở `draft`, session hợp lệ |
| **Field-level** | Actor được thay hoặc thấy những field nào? | Được sửa `title`, không được sửa `ownerId` |
| **Commit-time enforcement** | Những điều kiện quan trọng còn đúng khi DB ghi? | Predicate tenant/ACL/status/version vẫn thỏa |

Một `Permit` ở gateway thường chỉ phản ánh **thông tin mà gateway có**: route, credential, một số scope hoặc policy tương đối tĩnh. Nó **không tự chứng minh** các điều kiện về **bản ghi hiện tại**.

Nếu gateway không truy vấn owner/ACL của mọi report, nó không thể quyết định Alice có được sửa R42 hay R99. Ngay cả khi gateway có thể gọi PDP với resource attributes, service vẫn phải bảo đảm request không **đổi ID, tenant, action, field hoặc trạng thái** sau khi kiểm. **Ủy quyền quyết định có thể tập trung ở một PDP; trách nhiệm enforce tại service không được biến mất.**

## 3. Gateway làm tốt những việc gì?

Một API gateway hoặc ingress proxy thường phù hợp để:

- Xác thực token, issuer, chữ ký, hạn dùng và audience **đối với request đến gateway** theo cấu hình.
- Định tuyến request tới service đúng, áp TLS, giới hạn kích thước payload, rate limit và chống tấn công phổ biến.
- Từ chối sớm khi thiếu scope hoặc entitlement cấp chức năng thô, ví dụ `reports:read` không được gọi nhóm route write.
- Ghi request ID, trace ID và thông tin bảo mật tối thiểu để quan sát traffic.
- Loại bỏ header identity do client tự khai và chỉ chuyển ngữ cảnh đã xác minh qua một kênh tin cậy **nếu kiến trúc có cơ chế đó**.
- Hỗ trợ chính sách nhất quán ở edge và giảm tải cho service với những request hiển nhiên không hợp lệ.

Gateway **không nên được xem là nguồn sự thật duy nhất** cho quyền trên đối tượng chỉ vì nó đứng ở đầu đường mạng.

### Những việc gateway không tự giải quyết

| Vấn đề | Vì sao cần service check |
|---|---|
| Owner/ACL của R42 | Thường nằm trong DB hoặc domain service sở hữu report |
| Trạng thái `draft/submitted/locked` | Có thể đổi giữa kiểm ở edge và commit |
| Permission theo tenant hiện hành | Một role ở tenant alpha không áp cho beta |
| Phân quyền từng field/attachment | Payload và data model của domain service mới biết chính xác |
| Action gián tiếp | Một request có thể tạo payment, file export, job, email hoặc webhook |
| Internal RPC và queue consumer | Có thể không đi qua public gateway |
| Service account quá rộng | Gateway không chứng minh quyền nghiệp vụ của end-user cho downstream |
| Dữ liệu xuất qua cache, file/CDN hoặc GraphQL | Không phải mọi đường đọc đều là một REST route tại gateway |

**Authentication ở gateway vẫn có ích và cần thiết**, nhưng khi service nhận request, nó không được hiểu “gateway đã cho đi qua” thành “mọi side effect phía sau đều được phép”.

## 4. Ví dụ lỗ hổng: Gateway Permit nhưng Document Service bị vượt quyền

Giả sử có ba thành phần:

```text
Browser của Alice
       │ JWT đã xác minh, scope reports:write
       ▼
API Gateway  ──Permit route──▶ Report API
                                   │ service credential
                                   ▼
                              Document Service
                                   │
                                   ▼
                             reports/documents DB
```

Policy nghiệp vụ: Alice là editor tại tenant `alpha`, có quyền sửa report `R42`, nhưng **không có ACL** của `R99` cũng thuộc alpha; report `B17` thuộc tenant `beta`. Gateway chỉ xem `reports:write`, rồi chuyển mọi request `PATCH /reports/:id` cho Report API.

Một implementation sai:

```ts
// SAI ở Report API: gateway đã kiểm token nên bỏ qua object-level.
async function updateReport(req: HttpRequest) {
  return documentClient.updateById({
    reportId: req.params.reportId,
    patch: req.body,
    // Document Service chỉ thấy service credential của Report API.
  });
}

// SAI ở Document Service: tin mọi caller nội bộ.
async function updateById(input: { reportId: string; patch: unknown }) {
  return db.reports.update(input.reportId, input.patch);
}
```

Alice thay URL `/reports/R42` thành `/reports/R99` hoặc gửi `{"ownerId":"alice","tenantId":"beta"}`. Gateway vẫn thấy token có `reports:write` nên cho qua. Document Service dùng quyền database của service và có thể sửa R99/B17 nếu thiếu tenant/object/field checks: **BOLA/IDOR** cùng với khả năng **mass assignment**. Nếu một webhook, worker hay RPC khác gọi `updateById` trực tiếp, đường bypass này không cần đi qua gateway nữa.

### Ba câu hỏi giúp tìm lỗi

1. **Gateway đã chứng minh điều gì?** Alice có credential hợp lệ và scope đủ để đi vào route ở mức thô.
2. **Gateway chưa chứng minh điều gì?** Alice là owner/editor của **R99**, resource tenant hợp lệ, report còn được chỉnh sửa hay patch chỉ có field được phép.
3. **Ai là người cuối cùng có thể chặn tác động?** Service xử lý use case và DB khi ghi. Chúng phải có PEP và conditional operations không thể bị bypass bởi caller mới.

## 5. Điểm kiểm soát đặt ở đâu trong microservices?

Kiến trúc có thể có **gateway PEP** và **service PEP** cùng sử dụng một PDP/policy registry hoặc các policy component liên kết:

```mermaid
sequenceDiagram
    autonumber
    participant U as Alice / Browser
    participant G as API Gateway / Edge PEP
    participant R as Report API / Service PEP
    participant I as PIP / Identity + ACL + Report
    participant P as PDP
    participant D as Report Database
    U->>G: PATCH /reports/R42 với access token
    G->>G: Verify credential, audience, route/scope
    G->>R: Request + actor context đáng tin
    R->>I: Resolve role@tenant, R42, ACL, state, version
    I-->>R: Canonical subject/resource attributes
    R->>P: Decide(Alice, report:update, R42, context)
    P-->>R: Permit / Deny / Indeterminate / StepUpRequired
    alt Permit và obligations thỏa
        R->>D: UPDATE theo tenant, ACL, status, version
        D-->>R: Row updated hoặc 0 rows
        R-->>G: Outcome / conflict
    else Không có Permit
        R-->>G: Deny/unavailable, không có side effect
    end
    G-->>U: Response phù hợp
```

**PEP (Policy Enforcement Point)** tại service là nơi **không thể bỏ qua trước khi thực thi nghiệp vụ**. **PDP (Policy Decision Point)** tính quyết định; **PIP (Policy Information Point)** cung cấp role, ACL, owner, tenant, classification và trạng thái hiện hành; **PAP (Policy Administration Point)** quản lý policy, permission catalog, quy tắc phân quyền và version/rollout.

Không nhất thiết mọi microservice phải tự viết một policy engine khác nhau: các service có thể gọi **PDP tập trung** hoặc dùng policy bundle đồng nhất, nhưng **phải thực thi quyết định tại ranh giới resource-owning**. Nếu PDP timeout hoặc thiếu attribute, service không được tự chuyển sang Permit.

### Những vị trí PEP cần phân biệt

| Điểm | Phạm vi thích hợp | Rủi ro nếu chỉ dùng điểm này |
|---|---|---|
| **Edge gateway** | Authn, route/scope/traffic; chặn sớm | Thiếu object/field, internal calls bypass |
| **API adapter/controller** | Validate request, dựng trusted context, gắn action | GraphQL/RPC/worker có thể gọi service trực tiếp |
| **Application/domain service** | Quyền use case, subject–action–resource–context | Nếu repository ghi không điều kiện còn TOCTOU |
| **Resource-owning service** | Sở hữu DB/ACL/business invariants, kiểm tra cuối trước data/side effect | Không được tin tuyệt đối upstream service identity |
| **DB/RLS/conditional SQL** | Tenant/object predicate, version, trạng thái đúng lúc commit | Không tự biết policy MFA, chức năng, delegation hoặc purpose |
| **Downstream/worker** | Side effect mới, job/file/message resource | Dùng lại Permit cũ cho action khác |

## 6. Authentication của service khác authorization của người dùng

Trong một RPC:

```text
Alice → Report API → Document Service
              ▲              ▲
        User identity    Service identity
                              +
                    user/delegated authority?
```

Hai loại câu hỏi cần được tách:

1. **Service authentication/authorization:** Report API có phải workload đáng tin và được phép gọi phương thức `DocumentService.Update`? mTLS, service identity, issuer/audience của workload token và RPC scopes có thể phục vụ mục tiêu này.
2. **Business authorization:** Alice có `report:update` tại tenant alpha và có quyền trên **document R42** ở trạng thái hiện hành không?

Một service certificate hoặc token cho phép **giao tiếp** không tự thay thế user authorization. Ngược lại, access token của Alice không chứng minh một service chưa xác thực được phép gọi các RPC quản trị.

### Các trường hợp principal khác nhau

| Luồng | Principal nghiệp vụ | Bằng chứng cần có |
|---|---|---|
| User trực tiếp | `user:alice` | Authn, tenant membership, permission/object, session context |
| API thực thi thay user | Alice + service actor | Identity của cả hai, grant/on-behalf-of phù hợp, audience và scope |
| Worker tự động | `svc:retention`/system principal | Policy workload cho action, resource và tenant; không mạo danh admin |
| Nhân viên hỗ trợ impersonate user | Actor support + effective user | Phiên hỗ trợ được cấp, giới hạn action/tenant/TTL, dual audit |
| Delegated authorization | Principal gốc + delegatee actor | Grant cụ thể, hạn dùng, resource/action, revocation và policy |

**Confused deputy** xảy ra khi một service có quyền rộng bị người ít quyền điều khiển để làm việc họ không được phép. Ví dụ Document Service tin “Report API là dịch vụ nội bộ nên được update mọi report”; Alice chỉ cần gọi Report API đúng cách để lợi dụng quyền rộng của Document Service. Giải pháp là truyền **context nguồn đã được xác minh** và thực thi **business authorization** tại Document Service, không chỉ tin nơi kết nối tới.

## 7. Quy tắc truyền identity và context giữa services

Một `TrustedActorContext` phải được dựng từ **nguồn có thẩm quyền**, không phải từ header tùy ý:

| Attribute | Nguồn tin cậy | Điều không nên làm |
|---|---|---|
| `actorId` | Authn gateway/IdP hoặc authn service | Dùng `X-User-Id` do client tự gửi |
| `tenantId` | Phiên/token tenant-bound hoặc tenant selection đã kiểm membership | Tin `X-Tenant` mà không kiểm tenant |
| `permissions/roles` | PIP/entitlement theo tenant, có revision/TTL | Tin `role:"admin"` trong JSON |
| `resourceId` | ID request được parse rồi resolve canonical resource | Tin `ownerId`, `canEdit` từ body |
| `serviceCaller` | mTLS/SPIFFE-like identity hoặc workload credential đã xác minh | Tin tên service trong header tự khai |
| `delegationGrant` | Issuer/grant store hợp lệ, bind actor/action/tenant/resource/audience | Forward nguyên token user tới mọi service |
| `policyVersion` | PDP/PAP, policy bundle/decision metadata | Cho client chọn policy cũ dễ hơn |
| `assurance/context` | Session/IdP và source đáng tin khác | Tin `mfa:true` do frontend gửi |

### Có thể chuyển context bằng cách nào?

- **Token exchange / down-scoped token:** authorization server phát token cho đúng downstream audience và action, có giới hạn actor/principal/tenant; downstream vẫn kiểm object.
- **Signed assertion nội bộ:** gateway/service đáng tin ký một thông điệp context có issuer, audience, expiry, nonce/ID và binding, downstream xác minh chữ ký cùng policy.
- **Mốc tham chiếu server-issued:** downstream tra cứu actor/context và grant từ authority qua opaque reference; phù hợp khi cần thu hồi dễ dàng.
- **Header qua proxy tin cậy:** chỉ chấp nhận nếu kiến trúc bảo đảm không có đường trực tiếp đưa header giả vào, ingress strip/overwrite headers trước khi phát và service xác thực gateway/workload; **không phải giải pháp mặc định cho mọi mạng**.

Không có một phương án duy nhất cho mọi hệ thống. Chúng phải thỏa **tính toàn vẹn, ràng buộc người gọi, tenant, audience và thời hạn**, cùng cách refresh/thu hồi. **Ngay cả khi claim được ký hợp lệ, service vẫn phải kiểm action và object theo policy hiện hành hoặc grant scope đã được chấp thuận.**

## 8. Tenant isolation: Gateway biết tenant chưa đủ

Một hệ thống đa tenant có thể dùng hostname `alpha.example.test`, route `/t/alpha/reports/R42` hoặc header `X-Tenant: alpha`. Những dữ kiện này **chỉ xác định tenant mà request muốn truy cập**; sau đó phải kiểm:

1. Actor có membership/permission hợp lệ trong **tenant được chọn** không?
2. Token/session hoặc authorization context có thực sự cho phép tenant đó không?
3. Resource ID đã resolve từ service sở hữu dữ liệu có `resource.tenantId` đúng tenant không?
4. Role có được đánh giá **theo tenant**, hay vô tình dùng role admin của tenant khác?
5. Service downstream, worker, cache và database connection có giữ đúng tenant scope suốt request không?

Giả sử Alice có `report:update` ở `alpha` và chỉ `report:read` ở `beta`. Nếu gateway chỉ kiểm `reports:write` từ access token ở một tenant, Document Service vẫn phải kiểm **permission `report:update@beta`** khi sửa B17. Một request `PATCH /tenants/beta/reports/B17` không được nhận quyền update của alpha.

### Cách một lỗi cross-tenant sinh ra qua nhiều hop

```text
GET /tenants/alpha/reports/R42
  Gateway verify Alice
  Report API chuyển X-Tenant: alpha
  Document Service dùng connection pool còn tenant=beta
  SQL SELECT ... WHERE id='R42'
  => dữ liệu của tenant khác có thể bị trả hoặc ghi nhầm
```

Trong một hệ thống có ID trùng giữa tenant, chỉ dùng `WHERE id = :id` càng nguy hiểm. Dù ID là globally unique, vẫn phải **authorize tenant và object**: unique ID chỉ giúp định vị chứ không cấp quyền.

### Một tập bất biến xuyên service

```text
trustedRequestTenant == actorAuthorizedTenant
trustedRequestTenant == resourceTenant
serviceTokenAudience == receivingService
requestedAction == serviceCanonicalAction
effectivePrincipal phù hợp grant/actor context
object/field rules == policy hiện hành trong scope
```

Không dùng thông tin từ một object khác làm bằng chứng. Kiểm **R42** nhưng thực tế ghi **R99** là lỗi *check one object, use another*. Từ lúc resolve đến lúc ghi, service phải giữ **canonical resource ID**, tenant và version/predicate.

## 9. Sự khác nhau giữa kiểm route, function và object

Một gateway có thể áp:

```text
PATCH /api/reports/*   → requires scope "reports:write"
GET   /api/reports/*   → requires scope "reports:read"
```

Đây là **coarse authorization theo transport**. Service nên chuyển route thành **action nghiệp vụ**:

| Request hoặc command | Action canonical | Điều kiện sau gateway |
|---|---|---|
| `GET /reports/R42` | `report:read` | Read permission trong tenant, owner/ACL, classification và field policy |
| `PATCH /reports/R42/title` | `report:update_title` | Edit quyền trên R42, trạng thái draft, field allowlist |
| `POST /reports/R42/approve` | `report:approve` | Assigned approver, MFA/SoD, status submitted |
| `POST /reports/R42/share` | `report:share` | Can-share, recipient eligibility, grant scope, không vượt quyền |
| `POST /reports/export` | `report:export` | Quyền export riêng, filter từng row/field, giới hạn job |
| `GET /exports/J91/download` | `export:download` | Scope trên đúng file/job và tenant, expiry |
| `POST /admin/users/U7/roles` | `user_role:assign` | Grantable roles, tenant admin scope, target hợp lệ |

**Broken Function Level Authorization (BFLA)** xảy ra khi actor có quyền đọc nhưng dùng chức năng approve/export/admin không được cấp. **Broken Object Level Authorization (BOLA/IDOR)** xảy ra khi actor có quyền `report:update_title` nhưng sửa report của người khác. Một gateway scope quá rộng có thể không phân biệt cả hai trường hợp.

### Function-level Permit không tự thay object-level

```text
Gateway:
  scope reports:write       → Permit route
Report Service:
  permission report:update  → Permit function
  owner/ACL trên R99        → Deny object
  => Không thực hiện update.
```

Một service có thể đánh giá nhiều điều kiện bằng một PDP call, hoặc thành các bước kiểm riêng. Phải bảo đảm **quyết định cuối phụ thuộc tất cả điều kiện bắt buộc**, chứ không chỉ condition được kiểm đầu tiên.

## 10. TypeScript: Quyết định quyền trên đúng report tại service

Ví dụ dưới chọn policy: user được `report:update` trong tenant, là **owner hoặc editor ACL** của report, clearance đủ để xem/sửa phân loại và report còn `draft`. Không có `Permit` cho bất kỳ route hoặc RPC nào nếu dữ liệu bắt buộc bị thiếu hoặc sai schema.

### 10.1. Mô hình dữ liệu authorization

```ts
type Permission =
  | "report:read"
  | "report:update"
  | "report:approve"
  | "report:export";

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Permission[]>>;
  clearance: "internal" | "restricted";
}>;

type TrustedRequestContext = Readonly<{
  actorId: string;
  tenantId: string;
  sessionValid: boolean;
  requestId: string;
  authorizationRevision: number;
}>;

type ReportRecord = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  editorIds: readonly string[];
  readerIds: readonly string[];
  status: "draft" | "submitted" | "approved" | "locked";
  classification: "internal" | "restricted";
  version: number;
  title: string;
}>;

type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

const deny = (reason: string): Decision =>
  ({ effect: "Deny", reason });
const unknown = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });
const permit = (reason: string): Decision =>
  ({ effect: "Permit", reason });

function permissionsFor(
  subject: SubjectFacts, tenantId: string,
): readonly Permission[] | null {
  const permissions = subject.permissionsByTenant[tenantId];
  return Array.isArray(permissions) ? permissions : null;
}
```

Trong code thật, `TrustedRequestContext` **không được tạo bằng cast từ body/header client**. Một adapter đáng tin phải xác minh token/phiên, tenant membership, service caller, bảo vệ spoofed headers và validate runtime schema. TypeScript `Readonly` chỉ ngăn một số thao tác sửa ở compile time, **không chứng minh xuất xứ, tính bất biến runtime hoặc tính xác thực**.

### 10.2. Hàm PDP minh họa

```ts
function authorizeReportAction(
  subject: SubjectFacts,
  ctx: TrustedRequestContext,
  action: Permission,
  report: ReportRecord,
): Decision {
  if (!subject.id || !ctx.actorId || !ctx.tenantId ||
      !report.id || !report.ownerId || !report.tenantId ||
      !Array.isArray(subject.memberTenantIds) ||
      !Array.isArray(report.editorIds) ||
      !Array.isArray(report.readerIds) ||
      !Number.isSafeInteger(report.version) ||
      report.version < 0 ||
      (report.classification !== "internal" &&
       report.classification !== "restricted"))
    return unknown("required_attributes_invalid");

  if (!subject.active || !ctx.sessionValid ||
      subject.id !== ctx.actorId)
    return deny("invalid_actor_or_session");
  if (report.tenantId !== ctx.tenantId ||
      !subject.memberTenantIds.includes(ctx.tenantId))
    return deny("tenant_boundary");

  const granted = permissionsFor(subject, ctx.tenantId);
  if (!granted) return unknown("permission_source_unavailable");
  if (!granted.includes(action))
    return deny("action_permission_missing");

  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("clearance_insufficient");

  const isOwner = report.ownerId === subject.id;
  const isEditor = report.editorIds.includes(subject.id);
  const isReader = report.readerIds.includes(subject.id);

  if (action === "report:read") {
    return isOwner || isEditor || isReader
      ? permit("object_read_allowed")
      : deny("object_read_not_allowed");
  }
  if (action === "report:update") {
    return report.status === "draft" && (isOwner || isEditor)
      ? permit("draft_edit_allowed")
      : deny("object_or_state_not_editable");
  }

  // Các action khác cần policy riêng; permission trong role
  // không tự cho phép approve/export trên bất kỳ object nào.
  return deny("action_not_implemented_in_this_policy");
}
```

Điều kiện **function + object + tenant + classification + trạng thái** áp dụng **trong Report Service** khi service thực hiện `report:update`. Nếu một client gửi request với role admin giả, PIP không trả permission đó; nếu R99 thuộc người khác, `object_or_state_not_editable` được trả dù gateway Permit.

Ví dụ cố ý không dùng role tên `admin` để bypass object/tenant. Nếu nghiệp vụ có `tenant_admin` được can-edit một số report ngoài owner/ACL, phải định nghĩa rule rõ, scope đúng tenant, policy về classification và audit; không đặt `isAdmin ? true` toàn cục.

### 10.3. Permission cho field khác permission cho object

Ngay cả khi `authorizeReportAction` trả Permit cho `report:update`, không có nghĩa caller được gửi:

```json
{
  "title": "Báo cáo đã sửa",
  "ownerId": "user:alice",
  "tenantId": "beta",
  "status": "approved"
}
```

Đó là **mass assignment**: request update một trường nhưng cố sửa owner/tenant/workflow. Service cần dùng **DTO allowlist** chỉ nhận `title` và có action `report:transfer_owner`/`report:approve` riêng nếu cần. Cả JSON serializer đầu ra cũng phải lọc field theo quyền trước khi gửi cho client hoặc downstream.

## 11. ReportService phải là PEP chung cho REST, RPC và worker

Ví dụ một service có method cập nhật title, gọi authorization trên resource thật và ghi thông qua repository có điều kiện. Các interface thể hiện hợp đồng cần implement ở ứng dụng:

```ts
interface SubjectPip {
  loadCurrentSubject(id: string): Promise<SubjectFacts | null>;
}

interface ReportRepository {
  findWithinTenant(
    id: string, tenantId: string,
  ): Promise<ReportRecord | null>;

  updateTitleIfAuthorized(input: {
    canonicalReportId: string;
    verifiedTenantId: string;
    verifiedActorId: string;
    expectedVersion: number;
    validatedTitle: string;
  }): Promise<
    | { kind: "updated"; newVersion: number }
    | { kind: "not_updated" }
  >;
}

interface AuditPort {
  recordDecision(input: {
    requestId: string;
    actorId: string;
    tenantId: string;
    reportId: string;
    action: "report:update";
    decision: Decision;
  }): Promise<void>;
  recordOutcome(input: {
    requestId: string;
    reportId: string;
    outcome: "updated" | "not_updated";
  }): Promise<void>;
}

type UpdateResult =
  | { kind: "updated"; newVersion: number }
  | { kind: "denied" }
  | { kind: "not_found_or_denied" }
  | { kind: "conflict" }
  | { kind: "unavailable" };

function parseReportId(raw: unknown): string | null {
  return typeof raw === "string" &&
    /^R[0-9]{1,12}$/.test(raw) ? raw : null;
}

function parseTitle(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const title = raw.trim();
  return title.length > 0 && title.length <= 200 ? title : null;
}

class ReportService {
  constructor(
    private readonly subjects: SubjectPip,
    private readonly reports: ReportRepository,
    private readonly audit: AuditPort,
  ) {}

  async updateTitle(
    ctx: TrustedRequestContext,
    requestedReportId: unknown,
    proposedTitle: unknown,
  ): Promise<UpdateResult> {
    const reportId = parseReportId(requestedReportId);
    const title = parseTitle(proposedTitle);
    if (!reportId || title === null || !ctx.sessionValid ||
        !ctx.tenantId || !ctx.actorId)
      return { kind: "denied" };

    let subject: SubjectFacts | null;
    let report: ReportRecord | null;
    try {
      [subject, report] = await Promise.all([
        this.subjects.loadCurrentSubject(ctx.actorId),
        this.reports.findWithinTenant(reportId, ctx.tenantId),
      ]);
    } catch {
      return { kind: "unavailable" }; // PIP/DB lỗi: fail closed
    }
    if (!subject) return { kind: "denied" };
    if (!report) return { kind: "not_found_or_denied" };

    // Action cố định bởi use case, không từ req.body.action.
    const decision = authorizeReportAction(
      subject, ctx, "report:update", report,
    );

    try {
      await this.audit.recordDecision({
        requestId: ctx.requestId,
        actorId: ctx.actorId,
        tenantId: ctx.tenantId,
        reportId: report.id,
        action: "report:update",
        decision,
      });
    } catch {
      // Policy ví dụ yêu cầu audit bền vững trước mutation.
      return { kind: "unavailable" };
    }
    if (decision.effect !== "Permit")
      return { kind: "denied" };

    try {
      const outcome = await this.reports.updateTitleIfAuthorized({
        canonicalReportId: report.id,
        verifiedTenantId: ctx.tenantId,
        verifiedActorId: subject.id,
        expectedVersion: report.version,
        validatedTitle: title,
      });
      await this.audit.recordOutcome({
        requestId: ctx.requestId, reportId: report.id,
        outcome: outcome.kind === "updated" ? "updated" : "not_updated",
      });
      return outcome.kind === "updated"
        ? { kind: "updated", newVersion: outcome.newVersion }
        : { kind: "conflict" };
    } catch {
      // Có thể DB đã commit trước khi audit outcome lỗi.
      // Không retry mù; reconciliation/idempotency do hệ thống cung cấp.
      return { kind: "unavailable" };
    }
  }
}
```

**Đây là mã minh họa**, chưa bao gồm runtime adapters và tất cả ABAC/assurance của sản phẩm. Service **không công khai** một method `updateUnsafe(id, patch)` cho các controller khác gọi. Nếu có đường bảo trì cần quyền đặc biệt, phải là action quản trị riêng, được xác thực/phê duyệt/audit; không bật `skipAuth` cho mọi caller.

Điểm chốt: dù caller đến từ HTTP gateway, internal gRPC hay worker, **cùng operation `updateTitle` vẫn enforce quyền**, và repository giữ điều kiện tới lúc ghi. Một library guard không có hiệu lực nếu có đường khác ghi trực tiếp DB.

## 12. Service-to-service: Một downstream call cần hai lớp xác minh

Một mô hình tương tác an toàn:

```mermaid
sequenceDiagram
    autonumber
    participant U as User Alice
    participant G as API Gateway
    participant A as Report API
    participant T as Token / Grant Authority
    participant B as Document Service / PEP
    participant P as PDP + PIP
    U->>G: PATCH /reports/R42/title, user credential
    G->>G: Verify user credential + route scope
    G->>A: Actor context được xác minh
    A->>A: Kiểm quyền use case của Alice
    A->>T: Xin downstream token đúng audience/scope
    T-->>A: Token proof cho Document Service
    A->>B: mTLS + scoped credential + R42/title
    B->>B: Verify caller service, issuer, audience, expiry
    B->>P: Alice có update R42 trong alpha không?
    P-->>B: Permit / Deny / Indeterminate
    alt Permit
        B->>B: Enforce field/state/version + write
        B-->>A: Outcome
    else Không Permit
        B-->>A: Deny/unavailable
    end
    A-->>G: Outcome
    G-->>U: Response
```

Trong hình, token exchange/downscoping là **một cách thiết kế có thể chọn**, không bắt buộc mọi hệ thống. Nếu kiến trúc dùng signed assertion hay trusted server-side reference, mục tiêu vẫn là **đúng service caller, principal, action, audience, tenant và hạn hiệu lực**. Document Service **không dùng nguyên scope token user của Report API để suy ra quyền của mình** nếu audience không đúng.

### Một context có ý nghĩa rõ

```json
{
  "callerService": "report-api",
  "actorId": "user:alice",
  "principalId": "user:alice",
  "targetService": "document-service",
  "action": "report:update",
  "tenantId": "alpha",
  "resourceType": "report",
  "resourceId": "R42",
  "issuedAt": "2026-11-28T09:10:00Z",
  "expiresAt": "2026-11-28T09:11:00Z",
  "grantRef": "server-issued-reference"
}
```

JSON trên chỉ minh họa **ý nghĩa các thuộc tính**, **không phải token có hiệu lực**. Việc xuất hiện `actorId` và `grantRef` trong một header/body chưa xác thực không tạo quyền. Downstream phải xác minh cryptographic proof hoặc authoritative lookup, sau đó tự lấy resource facts và chạy PDP.

### Quy tắc audience, scopes và token confusion

- **Audience:** credential được cấp cho `report-api` không tự được dùng ở `document-service`. Kiểm `aud` phù hợp service nhận.
- **Issuer/signature/algorithm/type:** verify bằng thư viện được cấu hình tin cậy; không chỉ decode JWT, không nhận ID token thay access token nếu API không cho phép.
- **Expiry/not-before:** dùng clock server với tolerance hợp lý; không tự kéo dài quyền vì job chạy chậm.
- **Actor/principal semantics:** phân biệt user thực, service caller và principal được ủy quyền; không ghi `sub=alice` rồi đánh mất caller service.
- **Scope:** scope chỉ là **giới hạn quyền**; scope `reports:write` không tự cấp object ACL với R99.
- **Revocation:** token tự chứa dài hạn có thể tiếp tục hợp lệ sau khi role/grant bị thu hồi nếu không introspect/invalidate; phải có chiến lược độ mới rõ.

**Không forward refresh token của Alice** tới các microservice để “cho tiện”. Credential dùng cho downstream nên **ngắn hạn, có audience/scope hẹp**, và secrets không xuất hiện trong log/queue. Nếu hệ thống cần offline execution, thiết kế grant riêng thay vì giữ phiên người dùng vô thời hạn.

## 13. SQL và TOCTOU: Quyết định ở gateway chưa bảo đảm commit an toàn

Ngay cả khi gateway và Report Service đã kiểm quyền ở T1, report có thể thay đổi ở T2:

```text
T1  PDP cho Alice Permit update R42 (Alice là owner; status=draft).
T2  R42 chuyển owner sang Bob hoặc status thành locked.
T3  Repository ghi UPDATE reports SET title=... WHERE id='R42'.
```

Với `WHERE id = :id`, thao tác có thể vẫn thành công dù điều kiện đã mất. Vì vậy repository cần enforce tại thời điểm ghi:

```sql
UPDATE reports AS r
SET title = :validatedTitle,
    version = r.version + 1
WHERE r.id = :canonicalReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.status = 'draft'
  AND r.version = :expectedVersion
  AND (
    r.owner_id = :verifiedActorId
    OR EXISTS (
      SELECT 1
      FROM report_acl AS a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedActorId
        AND a.can_update = TRUE
    )
  )
RETURNING r.id, r.version;
```

**0 row được cập nhật** phải được xử lý như conflict/deny theo chính sách, không phải “thành công nhưng không có gì thay đổi”. SQL này **không tự biết** actor có permission `report:update` trong tenant, session còn hiệu lực hay MFA đủ mới; đó là điều kiện service PEP/PDP phải kiểm từ nguồn có thẩm quyền.

Với ACL/role ở dịch vụ khác, `UPDATE` trong một database **không nguyên tử** với việc quyền bị thu hồi ở dịch vụ identity. Cần cam kết consistency phù hợp: recheck gần commit, entitlement revision, transaction/lock khi cùng data source hoặc bounded proof TTL/epoch. Không được khẳng định một predicate version trên report giải quyết mọi race của authorization phân tán.

### Không kiểm một ID rồi ghi ID khác

```ts
// SAI: kiểm report theo path, nhưng ghi target ID đến từ body.
const checked = await reports.findWithinTenant(
  req.params.reportId, trustedTenant,
);
await requirePermit(actor, "report:update", checked);
await reports.updateById(req.body.reportId, req.body);
```

Client có thể xin kiểm R42 rồi ghi R99. Sau kiểm quyền, giữ **canonical report ID đã resolve**, chỉ allowlist field title, và gắn tenant/owner/version vào conditional write. Từ phía repository, hạn chế API `updateAny(id, arbitraryPatch)` được gọi bởi service không có chốt PEP.

## 14. Đọc và xuất dữ liệu cũng cần service check

Đội phát triển thường tập trung vào mutation vì có side effect. Nhưng **đọc danh sách, search, count, GraphQL và file download** cũng có thể lộ dữ liệu dù gateway xác thực đúng.

### Đọc một record

```ts
// Pseudocode: subject/context được xác minh tại service boundary.
async function readReport(
  ctx: TrustedRequestContext,
  candidateId: unknown,
) {
  const id = parseReportId(candidateId);
  if (!id) return { kind: "not_found_or_denied" };
  const [subject, report] = await Promise.all([
    subjectPip.loadCurrentSubject(ctx.actorId),
    reportRepo.findWithinTenant(id, ctx.tenantId),
  ]);
  if (!subject || !report) return { kind: "not_found_or_denied" };
  const decision = authorizeReportAction(
    subject, ctx, "report:read", report,
  );
  if (decision.effect !== "Permit") return { kind: "not_found_or_denied" };
  return {
    kind: "ok",
    // Projection phải áp field policy của response, không raw entity.
    model: buildAuthorizedReportView(report, subject, ctx),
  };
}
```

Từ chối trên resource không được phép nên tránh tiết lộ owner/classification và nội dung qua error message. `403` hay `404` tùy chính sách chống enumeration; điểm quan trọng là **không trả dữ liệu trái quyền**.

### Đọc danh sách phải lọc row trước count/pagination

```sql
SELECT r.id, r.title, r.status
FROM reports AS r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedActorId
    OR EXISTS (
      SELECT 1 FROM report_acl AS a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedActorId
        AND a.can_read = TRUE
    )
  )
ORDER BY r.id
LIMIT :validatedLimit OFFSET :validatedOffset;
```

Đây là **predicate owner/ACL minh họa**, chưa tự bao gồm permission `report:list`, classification, ACL expiry hoặc policy view khác. Service cần chứng minh việc tối ưu authorization bằng query **tương đương policy thực tế**. `COUNT(*)`, filter, sort, facet và search cũng có thể tiết lộ sự tồn tại hoặc thuộc tính bị cấm; không query toàn tenant rồi chỉ ẩn record ở UI.

### Export/download là action riêng

Grant `report:read` không tự cho phép `report:export`. Một export worker có thể dùng service account để truy vấn nhiều report, nhưng file phải chứa **đúng row/field actor được phép xuất** và phải có scope job, TTL, owner/tenant. Khi download, `GET /exports/J91/download` cần `export:download` hoặc policy file riêng; biết job ID hay có URL ký không tự cấp quyền ngoài hợp đồng của URL/grant.

**Bảo vệ dữ liệu không kết thúc ở response API**: SSR HTML, GraphQL nested fields, cache/CDN, object storage, URL ký và analytics aggregation đều là đường dữ liệu. Mỗi nơi có thể tiết lộ thông tin cần có PEP hoặc một cơ chế data scoping tương đương.

## 15. Tạo tài nguyên, duyệt, xóa và thay đổi quyền

Với `report:create`, resource chưa có; service cần authorize trên **tenant/collection và parent project**, không dựa vào `ownerId`/`tenantId` client gửi. Khi commit, server tự gán owner, tenant và trạng thái ban đầu theo chính sách.

```sql
-- PEP đã xác minh report:create và parent policy.
INSERT INTO reports (id, project_id, tenant_id, owner_id, title, status, version)
SELECT :serverGeneratedId, p.id, p.tenant_id,
       :verifiedActorId, :validatedTitle, 'draft', 1
FROM projects AS p
WHERE p.id = :canonicalProjectId
  AND p.tenant_id = :verifiedTenantId
  AND (
    p.owner_id = :verifiedActorId
    OR EXISTS (
      SELECT 1 FROM project_acl AS a
      WHERE a.project_id = p.id
        AND a.tenant_id = p.tenant_id
        AND a.subject_id = :verifiedActorId
        AND a.can_create_report = TRUE
    )
  );
```

Câu SQL **không thay** permission cấp function `report:create` hoặc tenant membership; chúng được kiểm trong service PEP. Khi insert được 0 row, không tự tạo ở root hoặc tenant khác để “không lỗi”.

Những action sau cần policy độc lập:

| Command | Điều kiện phải xét thêm |
|---|---|
| `ApproveReport` | `report:approve`, state `submitted`, assigned approver, maker-checker, assurance |
| `DeleteReport` | `report:delete`, retention/hold, owner/ACL, tenant |
| `ShareReport` | `report:share`, recipient tenant eligibility, grant scope/expiry, không khuếch đại quyền |
| `TransferOwnership` | `report:transfer_owner`, người nhận hợp lệ, version/ACL sau chuyển |
| `AssignUserRole` | `user_role:assign`, scope admin, allowlist role cấp được, tránh tự leo thang |
| `ExportReport` | `report:export`, field-level, job/file tenant, giới hạn PII và số lượng |

Không có một role `admin` trong gateway có nghĩa tự động được làm tất cả các command này. Chức năng quản trị cần phân quyền **theo permission cụ thể và cấp đối tượng/tenant**.

## 16. Các đường bypass gateway trong microservices

Không phải mọi request đều đi từ trình duyệt vào public gateway. Một service có thể nhận:

- **REST nội bộ/gRPC:** service A gọi service B qua private network.
- **GraphQL:** resolver thực hiện action qua domain service, đôi khi bỏ controller REST.
- **Message queue:** consumer xử lý command bất đồng bộ nhiều phút sau request đầu tiên.
- **Webhook:** bên thứ ba gửi payload; một service trung gian phát sinh action nội bộ.
- **Scheduler/cron:** job tự chạy theo lịch, không có HTTP request user đang hoạt động.
- **CLI/admin tool:** script hoặc console gọi application service hoặc repository.
- **Service mesh sidecar:** giúp xác thực và policy ở lớp mạng nhưng không tự biết owner/ACL của mọi resource.
- **Direct database access:** một workload có DB credential rộng có thể bỏ qua hẳn application PEP.

### Bảng các điểm vào với cùng một hành động

| Entry point | Actor và scope cần xác minh | Chốt thực thi |
|---|---|---|
| `PATCH /reports/R42/title` (REST) | Token user, tenant, report update | `ReportService.updateTitle` |
| `Mutation.updateReportTitle` (GraphQL) | Actor GraphQL context, tenant, object | Cùng use case có PEP |
| `DocumentService.UpdateTitle` (gRPC) | Caller service identity, user/grant scope, tenant | Resource-owning service PEP |
| `report.update.requested` (queue) | Producer hợp lệ, server-issued intent, current/granted authority | Consumer PEP và commit guard |
| `POST /internal/maintenance/update` | Workload/admin có purpose, approval, resource scope riêng | Maintenance operation có policy riêng |
| `ReportImportWorker` (scheduled) | System principal và batch scope có thẩm quyền | Worker PEP + per-object check |
| `GET /reports/export/:id` | Actor/job/file tenant, action download | Export service / object-storage gate |

Nếu một route được bảo vệ bằng decorator `@RequiresRole` nhưng GraphQL resolver hoặc queue consumer gọi `repository.updateById` trực tiếp, **lỗi không được giải quyết bằng cách bổ sung một header ở gateway**. Cần sửa **kiến trúc đường đi**: mọi caller phải đi qua một use case có PEP hoặc cơ chế tương đương, và hạn chế quyền ghi trực tiếp vào dữ liệu.

### HTTP “nội bộ” không đồng nghĩa “được cấp quyền”

Không nên dùng:

```ts
// SAI: mọi request từ private network bỏ qua policy nghiệp vụ.
if (req.headers["x-internal-request"] === "true") {
  return repository.updateById(req.params.id, req.body);
}
```

Một kẻ tấn công có thể giả header nếu ingress không loại bỏ, hoặc lợi dụng SSRF/endpoint trung gian, hoặc chiếm một workload đã có quyền gọi mạng nội bộ. Ngay cả khi `x-internal-request` là header do proxy được tin cậy tạo, nó chỉ minh chứng **đường gọi**, không cấp permission trên object.

## 17. Message, queue và event: Thẩm quyền phải tồn tại khi thực thi

Giả sử Alice có quyền xuất R42 ở thời điểm T1. Report API tạo job và gửi vào queue; sau đó admin rút role của Alice hoặc report chuyển owner trước lúc worker chạy.

```text
T1  Alice gọi API /reports/export → gateway Permit
T2  Report API gửi export job vào queue
T3  Role/ACL của Alice bị thu hồi
T4  Export Worker lấy job ra và đọc các báo cáo
```

Nếu worker chỉ dùng service account toàn quyền và dữ liệu `{"userId":"alice","tenantId":"alpha"}` trong job, lệnh có thể vẫn chạy trái chính sách.

### Hai thời điểm cần mô tả rõ

**Tại ingress**, API xác thực actor và kiểm permission để **tiếp nhận yêu cầu**; nó lưu một intent do server cấp với action, resource, tenant, actor, scope, thời hạn, policy version và idempotency key. **Tại consumer**, worker xác minh producer/source intent và **kiểm thẩm quyền trước side effect**.

Ba chiến lược có thể áp dụng:

1. **Current authority:** actor còn active, còn permission/ACL theo PIP hiện hành tại T4. Nếu role mất, job bị Deny.
2. **Scoped delegation/grant:** job dùng grant hẹp được issuer cấp hợp lệ, actor/action/resource/tenant/audience/time/revocation được ràng buộc; worker không cần browser session còn mở.
3. **Approved immutable snapshot:** nghiệp vụ chủ động cho phép hoàn tất lệnh dựa trên approval/snapshot được bảo vệ và giới hạn thời gian, kể cả một số quyền đã đổi; phải mô tả chính sách rõ, không dùng như mặc định.

**Một HTTP `202 Accepted` không có nghĩa file đã được xuất hoặc action đã được thực hiện.** Mỗi job có status và outcome riêng. Service nhận command không được xem một event “đã được enqueue” như một quyền vô hạn.

### Worker cần những kiểm tra gì?

```json
{
  "jobId": "job-492",
  "actorId": "user:alice",
  "tenantId": "alpha",
  "action": "report:export",
  "selectionRef": "server-validated-selection",
  "issuedBy": "report-api",
  "expiresAt": "2026-11-28T10:00:00Z",
  "authzMode": "current-authority"
}
```

Payload này **chỉ có ý nghĩa** nếu được tạo/đọc từ nguồn server tin cậy, không phải JSON tùy ý client gửi thẳng lên broker. Worker phải xác minh service identity/producer, resource selection, authorization mode, expiry/tenant và quyền user hoặc grant. Nếu queue retry, vẫn cần idempotency và recheck thích hợp. File được tạo phải được bảo vệ tại **download**, không chỉ lúc enqueue.

### Event không truyền nguyên quyền sang service khác

Một event `ReportApproved` có thể khiến Notification Service gửi email hoặc Billing Service tạo bút toán. Event từ producer đáng tin là **bằng chứng một sự kiện nguồn**, không tự cho service khác quyền gửi thông tin cho mọi người hoặc trừ tiền. Consumer cần policy **cho action mới** và object/resource mà nó sở hữu. Với saga, compensating action như `CancelInvoice` cũng phải có workflow/system principal riêng, không dùng `skipAuth`.

## 18. Trust boundary và least privilege trong infrastructure

Mô hình bảo vệ nhiều lớp cần phân biệt **network policy** và **business authorization**:

| Lớp | Mục đích | Không thể thay |
|---|---|---|
| **TLS/mTLS** | Bảo vệ kênh, xác thực workload khi cấu hình đúng | Quyền user trên R42, permission field |
| **Service mesh policy** | Cho service A gọi method/port của B | ACL/owner/state trong DB của B |
| **IAM/workload identity** | Cấp permission workload dùng API/broker/storage | BOLA/BFLA của người dùng cuối |
| **Broker topic ACL** | Ai được publish/subscribe topic | Ai được phát lệnh `ApproveOrder` trên O-42 |
| **Database roles** | Giới hạn bảng/query/operation mà workload có thể dùng | Rule SoD/MFA/tenant permission từ các PIP khác |
| **RLS/DB constraints** | Lọc row và kiểm điều kiện ở data layer | Toàn bộ chức năng và policy nghiệp vụ |
| **Application PEP/PDP** | Enforce subject–action–resource–context | Không tự thay hạ tầng xác thực và bảo vệ credential |

**Defense in depth** có nghĩa mỗi lớp bảo vệ phần nó thấy, không lớp nào mặc định tin hoàn toàn vào lớp trước khi mình có dữ liệu/nghĩa vụ riêng.

### Giới hạn quyền thực tế của service account

Nếu Document Service có credential DB cho phép sửa mọi bảng và Report API có token gọi mọi RPC, một lỗi application guard sẽ gây hậu quả lớn. Hãy cấp quyền DB, service mesh, topic publish/subscribe và object storage theo **least privilege**. Khi có thể, tách identity cho read service, write service, export worker và maintenance job, để một service không tự được access các nghiệp vụ không liên quan.

Một **emergency/break-glass** operation có thể cần quyền rộng hơn, nhưng phải là workflow riêng với approval, scope, TTL, audit và giám sát; không gắn `internal=true` là xong.

### PostgreSQL RLS và connection pooling

Nếu dùng row-level security để chặn tenant:

```sql
-- Ví dụ ý tưởng RLS: khi query có transaction-scoped tenant context.
ALTER TABLE reports ENABLE ROW LEVEL SECURITY;

CREATE POLICY reports_tenant_boundary
ON reports
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
);
```

Application cần đặt context **trong transaction thích hợp**:

```sql
BEGIN;
SELECT set_config('app.tenant_id', :verifiedTenantId, true);
-- Query/UPDATE theo policy trên connection và transaction này.
COMMIT;
```

Tham số `true` của `set_config` giới hạn setting ở **transaction hiện hành**, giúp giảm rủi ro request trước để lại tenant setting trên connection pool. Cấu hình DB cần bảo đảm application role không bypass RLS vì ownership/superuser/`BYPASSRLS`, và phải kiểm tra chính sách khi chuyển tenant, connection reuse, transaction nesting, migration và connection pooler.

**RLS có thể ngăn dữ liệu tenant khác** nhưng không tự định nghĩa `report:approve`, field restrictions hoặc quyền trong cùng tenant. Nếu toàn bộ workload truy cập DB bằng superuser, policy RLS mong đợi có thể không được thực thi. Không tuyên bố đã “giải quyết toàn bộ authorization” bằng một DB policy.

## 19. Cache, consistency và thay đổi quyền giữa các hop

Microservices thường cache token introspection, entitlements, ACL, resource metadata, PDP decision và JSON response. Nếu một service giữ role cũ trong khi service khác đã thu hồi quyền, người dùng có thể thấy kết quả khác nhau theo từng đường gọi.

| Cache/State | Scope bắt buộc | Nguy cơ nếu sai |
|---|---|---|
| Gateway token/scope | Issuer, audience, subject, TTL | Token hợp lệ nhưng role đã bị thu hồi |
| Subject entitlements | Subject, tenant, permission revision | Dùng role `editor@alpha` ở beta |
| Resource metadata | Tenant, type, ID, version | Owner/ACL/status cũ |
| PDP decision `Permit` | Subject, action, resource, tenant, context, policy version, expiry | Reuse Permit từ R42 sang R99 |
| Service-to-service grant | Actor/principal, caller, audience, action, resource, expiry | Token/grant dùng sai service hoặc quá hạn |
| File/job và response cache | Actor/tenant, job, field set, resource ACL revision | Tải dữ liệu sau revoke/cross-tenant |

Một **Permit cache** phải có TTL tối đa phù hợp với proof expiry, và chiến lược invalidate/recheck theo **cam kết thu hồi**. Nếu một token tự chứa còn hạn nhưng role đã bị thu hồi, hệ thống phải rõ mình cung cấp eventual revocation trong khoảng nào; không tuyên bố “thu hồi ngay lập tức” chỉ vì DB cập nhật role. Với các lệnh tài chính hoặc nhạy cảm, nên recheck gần commit hoặc buộc permission revision/epoch phù hợp.

### TOCTOU xuyên service

```text
Gateway kiểm token: Permit
Report Service kiểm owner: Permit
Document Service đọc R42: version=8
ACL service thu hồi quyền Alice
Document Service ghi R42 theo version=8?
```

Resource version giúp phát hiện thay đổi **ở report**, nhưng ACL ở service khác có thể đổi mà report version không tăng. Cần **version nguồn quyền**, deadline, policy consistency hoặc transaction/lock khi nằm cùng hệ thống để đáp ứng yêu cầu. Với hệ thống phân tán không có transaction chung, policy phải nói rõ độ mới và rủi ro được chấp nhận; một lần gateway Permit không giải quyết được race này.

### HTTP/CDN cache và file storage

Một response HTML/JSON đã chứa report nhạy cảm không thể thu hồi khỏi client chỉ bằng cách xóa ACL. Service phải không cache chung dữ liệu riêng tư, chọn cache key theo actor/tenant/field permissions và header phù hợp. Link file ký có TTL riêng: nếu cần revoke trước hạn, cần một gate kiểm quyền tại download, đổi/thu hồi credential, hoặc cơ chế storage phù hợp. **File đã được tải xuống** không thể lấy lại bằng cách thu hồi token.

## 20. Deny, Indeterminate, StepUp và lỗi liên service

Một service không nên chuyển mọi lỗi PDP/PIP thành boolean mặc định. Những effect phổ biến:

| Effect/tình huống | Điều PEP cần làm | Không được làm |
|---|---|---|
| **Permit** hợp lệ | Thực thi action **và obligations** trên object được phép; conditional commit | Mở rộng sang object/action/field khác |
| **Deny** | Từ chối; không có side effect, response ít lộ dữ liệu | Tự retry bằng service admin token để vượt chặn |
| **Indeterminate** | Fail closed, có thể trả unavailable/retry có kiểm soát | Coi thiếu thông tin đồng nghĩa với quyền được phép |
| **StepUpRequired** | Yêu cầu actor làm bước assurance mới; sau đó re-evaluate | Cho mutation chạy rồi xác thực sau |
| Gateway timeout nhưng request đã tới service | Service vẫn enforce local boundary | Cho mọi internal request đi qua vì edge không phản hồi |
| Downstream PDP lỗi | Service chặn side effect, log correlation phù hợp | Dùng cached Permit sai TTL/epoch |
| Resource đổi sau Permit | Conditional update trả 0/conflict | Bỏ predicate owner/status/version để “cố ghi” |
| Identity service thiếu membership | Không giả định tenant hiện hành có quyền | Gán tenant mặc định hoặc role viewer/admin tùy tiện |
| Audit bắt buộc không lưu được trước mutation | Áp cơ chế fail closed/outbox đã chọn | Ghi mutation mà làm mất yêu cầu audit bắt buộc |
| Operation đã commit nhưng response thất bại | Truy vấn idempotency/outcome, reconcile | Khẳng định chưa ghi hoặc retry lệnh không idempotent |

**Fail closed** không bắt buộc mọi trường hợp trả HTTP 403. Không có quyền có thể là 403, resource ngoài scope có thể được che bằng 404, còn PDP unavailable có thể là 503; điều bắt buộc là **không có Permit đáng tin thì không thực thi hành động được bảo vệ**.

### Policy obligations không thể bị bỏ qua

Một quyết định từ PDP có thể chứa:

```json
{
  "effect": "Permit",
  "obligations": {
    "redactFields": ["paymentAccount"],
    "auditRequired": true,
    "maxRows": 100,
    "requireFreshMfa": true
  }
}
```

Đây chỉ là ví dụ schema; service PEP phải hiểu và thực thi các nghĩa vụ theo contract. **Không chỉ check `effect === "Permit"`** rồi trả toàn bộ entity. Nếu không thực hiện được redaction bắt buộc hoặc fresh MFA chưa được chứng minh, PEP không được trả dữ liệu/ghi.

### Bảo vệ khi một service bị compromise

Không có hệ thống nào chống hoàn toàn một service bị xâm nhập và sở hữu credential DB toàn quyền. Defense in depth giảm hậu quả bằng DB least privilege, RLS, tách data ownership, mTLS, workload identity, audit và hạn chế đường mạng. Khi service bị compromise, cần có khả năng **revoke service credential, cô lập workload và rà soát các action đã thực hiện**, không chỉ disable một route gateway.

## 21. Audit xuyên service và việc không nhầm Permit với kết quả

Gateway access log như `PATCH /reports/R42 200` không đủ để kết luận Alice có quyền và R42 đã cập nhật chính xác. Microservices cần correlate **identity, policy decision, resource và operation outcome** ở các hop.

### Một chuỗi sự kiện minh họa

```json
{
  "eventType": "authorization.decision",
  "traceId": "trace-184",
  "requestId": "req-429",
  "service": "document-service",
  "callerService": "report-api",
  "actorId": "user:alice",
  "tenantId": "alpha",
  "action": "report:update",
  "resourceType": "report",
  "resourceId": "R42",
  "policyVersion": "reports-v6",
  "effect": "Permit",
  "reasonCode": "draft_edit_allowed",
  "resourceVersion": 8
}
```

Sau đó, event `report.update_outcome` có thể chứa `outcome=updated`, `newVersion=9`, hoặc `outcome=conflict` nếu conditional write không cập nhật. **Quyết định `Permit` không đồng nghĩa đã commit**. Với queue, còn cần `jobId`/`commandId`/`attempt`; với delegation/impersonation, thêm actor thật và principal/effective user riêng. `traceId` hỗ trợ theo dõi nhưng không tạo quyền.

### Không log dữ liệu bí mật

Audit nên ghi **metadata tối thiểu** để xác minh quyền: actor, service caller, tenant, action, resource type/ID, effect, policy version, request correlation và outcome. Không ghi raw access token, refresh token, mTLS private key, OTP, signed URL, toàn bộ report/CSV, PII hoặc giá trị field bị từ chối. Event log cần RBAC/ABAC, retention và bảo vệ tính toàn vẹn như một resource riêng.

### Theo dõi dấu hiệu vượt gateway

Những chỉ báo cần theo dõi:

- Internal RPC gọi operation nhạy cảm nhưng thiếu actor/verified grant context.
- Gia tăng `Deny` tại service trong khi gateway liên tục Permit cùng route/scope.
- Actor có role tenant alpha cố truy cập object beta, hoặc nhiều ID liên tiếp trong cùng tenant.
- Giao dịch update điều kiện DB trả 0 nhiều lần do owner/ACL/version mismatch.
- Worker dùng system principal trên quá nhiều tenant/resource không thuộc job scope.
- PDP/PIP timeout khiến request bị parked/rejected; cache Permit sống quá lâu.
- Webhook/GraphQL/admin tool xuất hiện đường bypass không có audit use case.
- Token có sai audience, expired grant hoặc issuer không nằm trong trust list.

Số liệu quan sát giúp tìm cấu hình sai, nhưng **alert không thay chức năng chặn**. Một service phát hiện hành vi bất thường sau khi dữ liệu đã bị trả ra chỉ giúp điều tra, không sửa được lần tiết lộ đó.

## 22. Ma trận kiểm thử: Gateway đã Permit, service còn chặn đúng không?

Thiết lập môi trường thử nghiệm:

- Tenant `alpha` có R42 (owner Alice, `draft`, `internal`), R99 (owner Bob, `draft`, `internal`), R77 (owner Alice, `locked`) và R88 (`restricted`).
- Tenant `beta` có B17. Alice là editor trong alpha, chỉ viewer trong beta; không có object ACL với R99/B17.
- API Gateway kiểm token, issuer/audience và scope thô `reports:read/reports:write`.
- Report API gọi Document Service qua RPC; Document Service sở hữu DB. Ngoài REST có GraphQL, queue consumer, admin CLI, export worker và CDN/file storage.
- Chính sách yêu cầu `report:update` trong tenant, owner/editor ACL, status draft, classification phù hợp và title field allowlist.

| ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| M01 | Alice sửa title R42 qua gateway đúng scope | Gateway Permit, service Permit, DB đổi đúng R42, audit outcome |
| M02 | Alice sửa R99 của Bob trong cùng alpha | Gateway có thể Permit route nhưng service **Deny BOLA** |
| M03 | Alice sửa B17 thuộc beta bằng scope write của alpha | Service chặn tenant/permission dù token đã qua gateway |
| M04 | Alice sửa R77 trạng thái locked | Service/SQL chặn theo ABAC trạng thái |
| M05 | Alice có scope `reports:write` nhưng PIP không có `report:update` | Scope không tự tạo permission nghiệp vụ |
| M06 | Alice có permission update nhưng token không được cấp scope write phù hợp | Gateway/service contract chặn, không tự mở rộng token |
| M07 | Alice có `report:update` nhưng thiếu owner/editor ACL R99 | Không dùng function permission thay object grant |
| M08 | Alice chỉ có `report:read` cố gọi `report:approve` | Không dùng read để bypass BFLA |
| M09 | Client gửi `{"role":"admin","tenantId":"beta"}` | Không biến body thành actor/tenant/permission |
| M10 | Client giả `X-User-Id: bob` ở request | Header không vượt trusted context |
| M11 | Client giả `X-Internal-Request: true` | Không bypass service PEP |
| M12 | Workload kết nối trực tiếp RPC Document Service, bỏ gateway | RPC vẫn xác thực caller và enforce use case |
| M13 | Document Service chấp nhận mTLS nhưng thiếu user/grant authority | Không coi service identity là business permission |
| M14 | Report API dùng token có `aud=report-api` gọi Document Service | Downstream từ chối token sai audience |
| M15 | Token sai issuer/chữ ký/hết hạn nhưng có `reports:write` trong payload | Không chấp nhận chưa verify |
| M16 | Actor muốn update R99, nhưng assertion ký cho R42 | Resource binding chặn, không chuyển grant giữa object |
| M17 | Service A gửi RPC với scope read để yêu cầu update | Downstream function check từ chối |
| M18 | Service A dùng grant/identity của tenant alpha trên report beta | Tenant và grant scope không khớp |
| M19 | GraphQL mutation gọi Document Service trực tiếp với R99 | Service chặn giống đường REST |
| M20 | REST route cũ/alias bỏ qua controller guard | Cùng service PEP vẫn chặn |
| M21 | Admin CLI gọi `updateTitle` không có actor context | Không tự cấp quyền từ việc chạy CLI nội bộ |
| M22 | Admin CLI gọi repository unsafe trực tiếp | Architectural/DB role test phát hiện lối bypass |
| M23 | Queue worker xử lý update job có `userId=alice` tự khai | Không chấp nhận payload làm proof |
| M24 | Worker xử lý job khi role Alice đã bị thu hồi | Current-authority Deny hoặc xử lý theo grant hợp lệ |
| M25 | Service tự động có system principal chỉ được giữ dữ liệu hết hạn | Không dùng principal đó để update report tùy ý |
| M26 | SSR/REST trả report internal R42 nhưng JSON chứa field restricted | Serializer/field policy không lộ field |
| M27 | User đọc R99 qua `GET /reports/:id` dù gateway read scope Permit | Document Service read PEP chặn |
| M28 | User `GET /reports` và filter/sort/count tập private | Chỉ authorized rows/metadata được trả |
| M29 | Export worker đọc toàn bộ tenant bằng service credential | Không xuất row/field ngoài actor job scope |
| M30 | Một user biết job ID của tenant khác rồi gọi download | File/job PEP chặn object access |
| M31 | R42 đổi owner sau PDP Permit, trước UPDATE | SQL owner/ACL/version predicate ngăn ghi trái quyền |
| M32 | ACL editor bị thu hồi ở service khác sau PDP Permit | Tuân thủ cam kết consistency/revision, không giả định gateway bảo đảm |
| M33 | Hai request update R42 cùng expectedVersion | Không lost update; một request conflict/version check |
| M34 | Request kiểm R42 nhưng body truyền `reportId=R99` | Chỉ ghi canonical R42 và field allowlist |
| M35 | Client dùng patch thay `ownerId`, `tenantId` hoặc `status=approved` | Mass assignment bị loại, permission chức năng riêng |
| M36 | Tenant context beta còn lưu trên pooled DB connection | RLS/transaction-scoped context không làm rò row beta |
| M37 | DB app role bypass RLS do owner/superuser config | Test phát hiện và sửa role; không tuyên bố RLS đang chặn |
| M38 | Gateway PDP timeout | Không biến exception thành Permit; service tiếp tục giữ boundary |
| M39 | Service PDP/PIP timeout dù gateway đã Permit | Service Indeterminate/fail closed, không ghi |
| M40 | Service audit bắt buộc không lưu được trước mutation | Không ghi nếu policy yêu cầu audit bền vững |
| M41 | DB commit xong nhưng response/audit outcome lỗi | Có reconciliation/idempotency; không retry update mù |
| M42 | Role revoked nhưng cache PDP còn Permit R42 | Cache invalidation/recheck theo độ mới cam kết |
| M43 | Một cache Permit theo action R42 được áp cho R99 | Cache key có actor/action/resource/tenant/policy revision |
| M44 | User chuyển tenant khi request cũ chưa xong | Không dùng response/session context cũ để ghi tenant mới |
| M45 | Webhook giả một event `ReportApproved` rồi gọi downstream | Authn producer và action policy của downstream chặn |
| M46 | Producer event hợp lệ kích hoạt CapturePayment | Payment service áp policy/payment state riêng |
| M47 | DLQ replay message update cũ sau khi owner đổi | Replay không bỏ quyền/object/expiry/version |
| M48 | GraphQL nested `report.attachments` trỏ attachment của report khác | Kiểm quan hệ parent-child và object/field |
| M49 | Tenant admin được `user_role:assign` cố cấp platform superadmin | Grantable-role policy chặn leo thang |
| M50 | User có quyền create trong alpha nhưng body gán owner khác/tenant beta | Create service lấy owner/tenant từ trusted context |
| M51 | 403/404 từ service trả kèm owner/metadata R99 | Không lộ dữ liệu trong error response |
| M52 | Chính sách mới thu hồi một permission, gateway vẫn giữ role cũ | Service quyết định theo nguồn/độ mới được cam kết |
| M53 | CDN cache HTML/JSON của Alice được trả cho Bob | Cache private partition/field policy chặn |
| M54 | Token delegate đã hết hạn nhưng caller là internal mTLS service | Không dùng service identity bỏ qua grant expiry |
| M55 | Actor impersonation support chỉ có read cố gọi update | Dual identity/scope giới hạn hành động ở downstream |
| M56 | Hệ thống thiếu route authz metadata cho API mới | Default deny/CI coverage, không tự mở quyền |

### Test theo ranh giới chứ không chỉ theo endpoint

**Không đủ chỉ assert HTTP 403.** Với M02/M03/M04/M31/M35, đọc lại row/version và outbox để xác nhận **không có side effect**. Với M26–M30/M48/M53, kiểm **JSON/HTML/file/cached response** thật không chứa data ngoài quyền. Với M12–M24, gọi trực tiếp từng entry point service/RPC/worker để chứng minh không cần qua gateway vẫn không thể vượt PEP.

Các ca **Permit thực sự** như M01 cũng cần thiết: bộ kiểm thử luôn từ chối mọi request sẽ không chứng minh authorization đúng nghiệp vụ. Mỗi tenant nên có **cả** object được phép và object bị cấm **trong cùng tenant** để không bỏ sót BOLA, và một object ở tenant khác để kiểm ranh giới cô lập.

## 23. Unit test TypeScript: PEP tại service không bị gateway Permit đánh lừa

Ví dụ dùng kiểu/hàm ở mục 10–11 và cú pháp Jest/Vitest. Test đối chứng là Alice được sửa **R42**, nhưng không được sửa **R99** hoặc report beta, kể cả khi gateway đã cho request đi tiếp.

```ts
const alice: SubjectFacts = {
  id: "user:alice",
  active: true,
  memberTenantIds: ["alpha", "beta"],
  permissionsByTenant: {
    alpha: ["report:read", "report:update"],
    beta: ["report:read"],
  },
  clearance: "internal",
};

const ctx: TrustedRequestContext = {
  actorId: "user:alice",
  tenantId: "alpha",
  sessionValid: true,
  requestId: "req-429",
  authorizationRevision: 12,
};

const r42: ReportRecord = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "user:alice",
  editorIds: [],
  readerIds: [],
  status: "draft",
  classification: "internal",
  version: 8,
  title: "Kế hoạch",
};
const r99: ReportRecord = {
  ...r42, id: "R99", ownerId: "user:bob",
};

// 1. Permit đúng function, object, tenant và status.
expect(authorizeReportAction(
  alice, ctx, "report:update", r42,
).effect).toBe("Permit");

// 2. Có function permission nhưng không có ACL của R99.
expect(authorizeReportAction(
  alice, ctx, "report:update", r99,
).effect).toBe("Deny");

// 3. Không dùng role alpha với resource beta.
expect(authorizeReportAction(
  alice, ctx, "report:update", { ...r42, tenantId: "beta" },
).effect).toBe("Deny");

// 4. Không được ghi report locked hoặc vượt classification.
expect(authorizeReportAction(
  alice, ctx, "report:update", { ...r42, status: "locked" },
).effect).toBe("Deny");
expect(authorizeReportAction(
  alice, ctx, "report:update",
  { ...r42, classification: "restricted" },
).effect).toBe("Deny");

// 5. Session/actor không hợp lệ phải bị chặn.
expect(authorizeReportAction(
  alice, { ...ctx, sessionValid: false }, "report:update", r42,
).effect).toBe("Deny");
expect(authorizeReportAction(
  alice, { ...ctx, actorId: "user:bob" }, "report:update", r42,
).effect).toBe("Deny");

// 6. Thiếu role/attribute không được tạo Permit.
expect(authorizeReportAction(
  { ...alice, permissionsByTenant: { beta: ["report:read"] } },
  ctx, "report:update", r42,
).effect).toBe("Indeterminate");

// 7. Action khác chưa có policy object ở ví dụ không tự Permit.
expect(authorizeReportAction(
  alice, ctx, "report:approve", r42,
).effect).toBe("Deny");
```

### Test service: Không gọi write repository khi Deny

```ts
let writes = 0;
let auditDecisions = 0;

const testPip: SubjectPip = {
  loadCurrentSubject: async () => alice,
};
const testRepo: ReportRepository = {
  findWithinTenant: async (id, tenant) =>
    tenant !== "alpha" ? null :
    id === "R42" ? r42 : id === "R99" ? r99 : null,
  updateTitleIfAuthorized: async input => {
    writes++;
    // Giả lập conditional predicate; SQL thật cần integration test.
    return input.canonicalReportId === "R42" &&
      input.verifiedTenantId === "alpha" &&
      input.verifiedActorId === "user:alice" &&
      input.expectedVersion === 8
      ? { kind: "updated", newVersion: 9 }
      : { kind: "not_updated" };
  },
};
const testAudit: AuditPort = {
  recordDecision: async () => { auditDecisions++; },
  recordOutcome: async () => {},
};
const service = new ReportService(testPip, testRepo, testAudit);

// Gateway có thể đã Permit scope reports:write, nhưng service vẫn Deny.
const denied = await service.updateTitle(ctx, "R99", "Trái quyền");
expect(denied.kind).toBe("denied");
expect(writes).toBe(0);

const updated = await service.updateTitle(ctx, "R42", "Được sửa");
expect(updated).toEqual({ kind: "updated", newVersion: 9 });
expect(writes).toBe(1);

const betaDenied = await service.updateTitle(
  { ...ctx, tenantId: "beta" }, "R42", "Sai tenant",
);
expect(betaDenied.kind).toBe("not_found_or_denied");
expect(writes).toBe(1);
expect(auditDecisions).toBeGreaterThan(0);
```

**Giới hạn của unit test:** Mock repository chưa chứng minh DB giữ tenant/ACL/status/version, gateway loại spoofed headers, downstream token đúng audience hoặc worker không bypass. Test tích hợp phải chạy với **ít nhất hai user, hai tenant, một resource bị khóa**, gọi REST, gRPC, GraphQL và job, đồng thời xác nhận SQL/DB state, file output, audit và credential validation thực tế.

### Một integration test có giá trị cao

```text
Given:
  Gateway xác thực Alice, Permit coarse scope reports:write.
  Alice có report:update trong alpha.
  R42 thuộc Alice; R99 thuộc Bob, cũng trong alpha.

When:
  Gọi PATCH /reports/R99/title qua gateway.
  Gọi tương đương bằng GraphQL mutation và internal RPC.

Then:
  Gateway có thể chuyển request tới Report API.
  Document/Report Service từ chối R99 trên object policy.
  Không row nào của R99 thay đổi; không có event update R99.
  Audit giữ actor Alice, tenant alpha, canonical action và Deny.
  Gọi R42 hợp lệ được cập nhật đúng một lần.
```

Khi cần kiểm tra race, cho owner R42 đổi sang Bob **sau** khi PDP trả Permit nhưng **trước** câu SQL UPDATE. Kỳ vọng conditional write trả 0 và không phát event `ReportUpdated`. Nếu ACL ở PIP khác database, kiểm tra riêng cơ chế consistency/revision theo cam kết.

## 24. Bài tập tình huống: Gateway an toàn nhưng service lọt quyền

Một ứng dụng SaaS gồm `API Gateway`, `Project Service`, `Document Service` và `Export Worker`. Hai tenant: `north` và `south`. User **Mai** có role `project_editor` trong north nhưng chỉ `viewer` trong south. Document Service quản lý:

| Document | Tenant | Owner | ACL của Mai | Status |
|---|---|---|---|---|
| `N-101` | north | Mai | Owner | draft |
| `N-102` | north | Bình | Không có | draft |
| `N-103` | north | Mai | Owner | locked |
| `S-201` | south | Mai | Owner | draft |

Project Service chỉ kiểm scope `documents:write` do gateway chuyển, sau đó gọi Document Service bằng service credential `project-api`. Document Service có RPC:

```ts
// CODE CÓ LỖ HỔNG: chỉ dùng để phân tích.
async function saveDocument(request: RpcRequest) {
  if (!request.serviceAuthenticated) throw new Error("unauthorized");
  await db.documents.update({
    id: request.documentId,
    changes: request.patch,
  });
  return { success: true };
}
```

Ngoài REST, GraphQL mutation `saveDocument` gọi trực tiếp RPC này. Export Worker tiêu thụ message:

```json
{
  "actorId": "mai",
  "tenantId": "north",
  "action": "document:export",
  "selection": ["N-101", "N-102"]
}
```

Worker đang có DB credential đọc mọi document. Một admin đã thu hồi role editor của Mai sau khi message được enqueue nhưng trước lúc worker thực thi.

### Yêu cầu phân tích

1. **Gateway chứng minh điều gì và không chứng minh điều gì?** Giải thích vì sao scope `documents:write` không đủ để sửa N-102.
2. **Caller service identity khác user authority thế nào?** Vì sao kiểm `serviceAuthenticated` rồi cho qua mọi update là confused deputy?
3. **Phân quyền theo tenant:** Mai có được sửa N-101, N-102, N-103, S-201 không, nếu status/role được xét trước khi quyền bị thu hồi?
4. **Trusted context:** Thiết kế bằng chứng actor, principal, tenant, action, audience, TTL khi Project Service gọi Document Service. Những claim nào cần issuer/cryptographic verification hoặc authoritative lookup?
5. **Service PEP:** Viết chữ ký `DocumentService.updateTitle(ctx, documentId, title)` và policy function + object + tenant + status. Phải chặn cả GraphQL và internal RPC.
6. **SQL:** Viết conditional update cho document ID canonical, tenant, owner/ACL, `draft`, version; giải thích cách nó giảm TOCTOU.
7. **Mass assignment:** Vì sao patch chứa `ownerId`, `tenantId`, `approvedBy` hoặc `status` phải bị loại khỏi use case sửa title?
8. **Export Worker:** Ở chính sách current-authority, cần xử lý message thế nào khi Mai mất role? Nếu dùng bounded grant, cần thêm proof/revoke/expiry gì?
9. **Dữ liệu trong export:** Worker có được xuất cả N-101 và N-102 không? Quyền `document:read` và `document:export` khác nhau ra sao?
10. **Cache và audit:** Thiết kế key phân biệt Mai/north/south/document/action, ghi actor/caller/decision/commit và kiểm tra revoke.
11. **Kiểm thử đường bypass:** Đề xuất ít nhất 12 ca test, gồm direct gRPC, GraphQL, cross-tenant, owner khác, locked, token sai audience, service principal rộng, PIP timeout, stale role, job replay, DB connection pool và một ca thành công.
12. **Kiến trúc quyền tối thiểu:** Giới hạn credential của gateway, Project Service, Document Service, Export Worker và DB như thế nào để một lỗi không mở toàn bộ dữ liệu?

### Gợi ý hướng giải

Ở north, **N-101** có thể Permit cập nhật nếu Mai còn quyền `document:update`, còn owner và draft; **N-102** phải Deny vì thiếu owner/ACL; **N-103** phải Deny vì locked; **S-201** không thể dùng quyền editor của north khi Mai chỉ viewer tại south. Một `Permit` lúc gateway vào **không tự cho phép** bất kỳ thao tác nào trong Document Service.

Với export, một queue payload có `actorId` và `selection` **không tự chứng minh quyền**. Worker cần intent được server cấp và quyền/grant hợp lệ tại execution theo policy; N-102 không được xuất nếu Mai thiếu object permission dù job được yêu cầu trong north. Nếu role của Mai bị thu hồi trước lúc chạy và hệ thống dùng current-authority, worker phải Deny mà không tạo file. Audit cần phân biệt `request accepted`, `execution denied` và `file created`.

## 25. Checklist triển khai và ghi nhớ

Trước khi đưa một microservice hoặc API mới vào production, xác nhận:

1. **Không đồng nhất gateway Permit với service Permit.** Gateway kiểm authn/coarse scope, còn service sở hữu dữ liệu kiểm action/resource/context.
2. **Mọi entry point có PEP:** HTTP REST, GraphQL, gRPC, queue, webhook, scheduler, CLI, admin tool và background job đều không bypass use case.
3. **Actor và service identity tách biệt:** xác thực caller workload và subject/principal nguồn; không mượn service credential làm quyền user.
4. **Context có xuất xứ đáng tin:** issuer, audience, signature/lookup, expiry, tenant và actor binding; loại spoofed headers và không tin role/owner trong body.
5. **RBAC/ABAC đúng scope:** permission theo tenant, action canonical, owner/ACL, classification, trạng thái, assurance và purpose đều được đánh giá.
6. **Không có quyền mặc định theo mạng:** internal mTLS, service mesh hay broker ACL không tự thay object/field authorization.
7. **Không kiểm một object rồi dùng object khác:** canonical resource ID, tenant và version được giữ xuyên service và tới DB.
8. **Create/update/approve/export/delete có action riêng:** không dùng một `reports:write` rộng để cho phép workflow/owner/grant thay đổi.
9. **Field-level và data projection:** list, search, SSR, JSON, nested GraphQL, file export và analytics không trả row/field ngoài quyền.
10. **Conditional read/write và DB defense:** tenant predicates, ACL, trạng thái, optimistic version, RLS/DB role với connection pooling được cấu hình đúng.
11. **Consistency/revocation được định nghĩa:** cached Permit, entitlement revision, grant TTL và trạng thái object không vượt cam kết về độ mới.
12. **Async job có quyền lúc thực thi:** user/grant/system principal và tenant/job scope được chứng minh tại worker, không dựa vào payload tự khai.
13. **No privilege escalation qua admin:** role grantability, tenant scope, delegation/impersonation và break-glass có policy/approval/audit riêng.
14. **Fail closed khi không đủ dữ kiện:** PDP/PIP unavailable, token sai audience, permission thiếu, policy error không biến thành Permit.
15. **Obligations được thực thi:** audit bắt buộc, masking, row limits và step-up không bị bỏ qua sau effect Permit.
16. **Audit đúng kết quả:** giữ actor, caller service, principal/grant khi có, action, resource, tenant, policy decision, outcome DB/job/file; không ghi secrets.
17. **Bảo vệ đường tắt:** hạn chế DB credentials, repository unsafe, admin RPC, direct broker publish và internal endpoint không có policy.
18. **Kiểm thử cả đường thuận và trái quyền:** một user/tenant/resource được phép, một owner khác cùng tenant, tenant khác và mọi entry point.
19. **Test race và sự cố:** owner/ACL đổi khi commit, token hết hạn, role revoked, cached Permit cũ, duplicate job, PDP timeout, connection pool reuse.
20. **Review khi thêm service/action mới:** route mapping, downstream audience, caller scope, PIP data, policy version và negative tests được cập nhật đồng bộ.

### Tự kiểm tra bằng ba câu hỏi

Trước khi kết luận một request an toàn, hỏi:

1. **Ai thật sự thực hiện, nhân danh ai và chứng cứ nào ràng buộc họ?**
2. **Service cuối cùng sẽ động tới tài nguyên nào và có kiểm quyền trên đúng tài nguyên/tenant/action đó không?**
3. **Nếu gateway bị bỏ qua, token/role thay đổi, hoặc request đến từ worker, cơ chế nào vẫn chặn thao tác trái quyền?**

Nếu một trong ba câu hỏi chưa có câu trả lời kiểm chứng được, thiết kế **chưa thể coi là đã enforce authorization đầy đủ**, dù gateway đã cấu hình JWT validation và route scopes.

**Ghi nhớ:** **Gateway là lớp kiểm tra quan trọng ở biên, không phải giấy thông hành để mọi microservice tin tưởng và thực thi vô điều kiện.** Service sở hữu nghiệp vụ/dữ liệu phải enforce **subject – action – resource – context** với quyền theo tenant, object, field và trạng thái; caller service identity không thay user authority. Kết hợp service PEP, PDP/PIP đáng tin, quyền least privilege, conditional DB operations, cache/revocation nhất quán, audit và kiểm thử bypass giúp microservices tránh BFLA, BOLA, confused deputy và rò rỉ dữ liệu xuyên tenant.
