# Kiểm tra mọi entry point: thực thi phân quyền ở tất cả đường vào của hệ thống

Một hệ thống quản lý tài liệu có thể chặn người dùng thường gọi `DELETE /api/documents/D42` bằng middleware RBAC. Nhưng cùng thao tác xóa lại được triển khai qua GraphQL mutation, gRPC nội bộ, worker xử lý queue, một endpoint bulk import hoặc công cụ support. Nếu **một trong các đường đó** không kiểm authorization trên đúng tài nguyên, người dùng hoặc một service bị lợi dụng vẫn có thể xóa D42 bằng cách đi vòng qua endpoint đã được bảo vệ.

**Kiểm tra mọi entry point** là nguyên tắc thiết kế và kiểm thử **server-side authorization trên mọi con đường có thể đọc dữ liệu được bảo vệ, thay đổi trạng thái, tạo side effect hoặc kích hoạt tác vụ có đặc quyền**. Một frontend ẩn nút, một API gateway kiểm token hay một middleware gắn trên REST router không tự bảo vệ các consumer queue, GraphQL resolver, WebSocket message, scheduled job hoặc đường quản trị nội bộ.

Bài thuộc chương **Server-side enforcement** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học áp dụng mô hình **subject – action – resource – context**, phân biệt authentication với quyết định cấp quyền, thực hành RBAC/ABAC, quyền theo object/tenant, thực thi ở server, quản lý policy, audit và kiểm thử lỗ hổng vượt quyền trên các đường vào.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa **entry point**, **trust boundary**, **protected operation**, **PEP/PDP/PIP/PAP** và **complete mediation**.
- Liệt kê các entry point **đồng bộ, bất đồng bộ, nội bộ, quản trị và dữ liệu** có thể tiếp cận tài nguyên nhạy cảm.
- Phân biệt authentication ở gateway với **authorization ở đúng action/resource**, kể cả với service principal.
- Thiết kế action catalog và mapping từ route, operation, RPC, event/job sang permission chuẩn, tránh các alias hoặc đường vòng không kiểm.
- Xây context đã xác minh gồm **actor, tenant principal, action, canonical resource và điều kiện request**.
- Tổ chức enforcement ở boundary và tầng domain/repository sao cho các entry point sử dụng cùng invariant, không phụ thuộc một middleware đơn lẻ.
- Bảo vệ REST, GraphQL, gRPC, WebSocket/SSE, webhook, queue, cron, CLI, upload/download, search, export và admin tooling.
- Giải quyết **BOLA/IDOR**, **BFLA**, cross-tenant, mass assignment, confused deputy, stale cache, policy gap, TOCTOU và bypass qua background job.
- Thiết kế negative tests, permission matrix, fault injection, audit và giám sát để chứng minh **không có side effect sau Deny**.

## 2. Entry point là gì?

**Entry point** là ranh giới cho phép một actor, service, sự kiện hoặc tiến trình kích hoạt mã có thể tạo ra kết quả bảo mật quan trọng. Nó không nhất thiết là endpoint HTTP được public.

| Loại entry point | Ví dụ | Tác động cần bảo vệ |
| --- | --- | --- |
| REST/HTTP | `GET /documents/D42`, `PATCH /documents/D42` | Đọc/ghi object |
| GraphQL | `document(id)`, `updateDocument`, nested resolver | Đọc field, sửa dữ liệu, introspection nếu cần |
| gRPC/internal RPC | `DocumentService.Delete` | Gọi chức năng qua service |
| WebSocket | `subscribe:project`, `document:update` | Đăng ký luồng, nhận/sửa dữ liệu realtime |
| SSE/event stream | `GET /events` | Nhận dữ liệu liên tục theo phạm vi |
| Webhook inbound | `POST /hooks/provider` | Đổi trạng thái theo event ngoài hệ thống |
| Queue consumer | `ApprovePaymentRequested` | Worker thực thi hành động sau khi request kết thúc |
| Cron/scheduler | `nightly-export` | Tạo report, dọn/xóa dữ liệu |
| Admin/support UI/API | `/admin/users/:id/roles` | Đổi role, impersonation, sửa policy |
| CLI/maintenance script | `batch-reassign-owner` | Thao tác dữ liệu đặc quyền ngoài API |
| File/storage endpoint | `download/attachment`, signed URL | Phát file hoặc quyền truy cập blob |
| Search/reporting | `GET /search`, `COUNT`, `export` | Tiết lộ danh sách, count, facet, row/field |
| Database function / direct job | Stored procedure, trigger, ETL | Side effect có thể bỏ qua lớp API |

**Điểm cốt lõi:** Một protected operation có thể có **nhiều entry point**. Kiểm ở một đường không đảm bảo tất cả đường khác cùng thực thi chính sách.

### Ví dụ: xóa tài liệu D42

```text
DELETE /api/documents/D42
GraphQL mutation deleteDocument(id: "D42")
gRPC DocumentService.Delete(document_id: "D42")
Queue DeleteDocumentJob { documentId: "D42" }
Admin CLI delete-document D42
Retention worker cleanup
```

Các đường trên không nhất thiết có cùng **actor và quyền**: cron retention có thể là system principal được ủy quyền, trong khi request của user dựa trên role/ACL. Nhưng mỗi đường phải có **policy có chủ đích**, evidence và enforcement, không đường nào được “cho phép vì chỉ chạy nội bộ”.

## 3. Complete mediation: luôn kiểm trước khi sử dụng

Nguyên tắc **complete mediation** yêu cầu mọi lần thực hiện thao tác có bảo vệ đều phải đi qua một quyết định quyền hợp lệ, với độ mới phù hợp. Đừng hiểu thành “một lần login thì các request sau khỏi kiểm”.

```text
Request / Job / Event
  -> Authenticate actor/executor
  -> Resolve verified tenant principal/delegation
  -> Map exact business action
  -> Resolve canonical resource + attributes
  -> Evaluate policy + contextual conditions
  -> Enforce deny/obligations
  -> Execute guarded operation
  -> Audit outcome
```

Việc check có thể được triển khai ở nhiều nơi: gateway, controller, domain service, PDP và repository. **Nhiều lớp là defense in depth**, nhưng phải định nghĩa nơi nào chịu trách nhiệm cuối cùng và bảo đảm mọi đường gọi tới protected operation đều đi qua đó.

### Authentication không thay authorization

JWT có chữ ký hợp lệ chứng minh một credential được phát bởi issuer được tin và đáp ứng contract xác minh; nó **không tự chứng minh** holder có `document:delete` trên D42. Tương tự, service có mTLS certificate hợp lệ vẫn cần quyền gọi `role:assign` đúng tenant/scope.

### Authorization không phải thứ chỉ dùng khi hiển thị UI

Ẩn nút “Delete” giúp UX nhưng không chặn request do người dùng tự tạo. Frontend có thể dự đoán quyền để điều khiển giao diện; **server phải là nơi quyết định và thực thi**.

## 4. Threat model: kẻ tấn công đi vòng qua cửa nào?

Một attacker có thể:

1. Thay HTTP method, route, query parameter hoặc object ID.
2. Gọi GraphQL mutation bị ẩn trên UI nhưng vẫn bật trên schema.
3. Tạo WebSocket frame thủ công thay vì thao tác bằng nút.
4. Đưa payload vào webhook/event nếu xác thực nguồn yếu.
5. Gửi message vào queue qua một API ít quyền hơn, để worker có quyền rộng thực thi.
6. Sử dụng gRPC/internal endpoint lộ ra ngoài hoặc qua SSRF/confused deputy.
7. Dùng chức năng batch để thao tác object ngoài tenant hoặc khác ACL.
8. Tải file bằng signed URL cấp trước khi quyền bị thu hồi.
9. Gọi endpoint admin/debug được deploy nhầm vào production.
10. Lợi dụng cache/token/authorization snapshot cũ.

**Không cần giả định attacker truy cập được network nội bộ** để tồn tại confused deputy: chỉ cần một API public nhận job/payload thiếu validation rồi chuyển sang một worker có quyền cao.

### Attack graph minh họa

```mermaid
flowchart TD
    U["User thiếu quyền delete"] --> REST["REST DELETE /D42"]
    U --> GQL["GraphQL deleteDocument"]
    U --> WS["WebSocket deleteDocument"]
    U --> API["POST /jobs"]
    REST --> PEP["Authz PEP"]
    GQL --> DOMAIN["Shared delete use case"]
    WS --> DOMAIN
    API --> QUEUE["Queue"]
    QUEUE --> W["Worker với service identity"]
    W --> DOMAIN
    PEP --> DOMAIN
    DOMAIN --> DB["Documents DB"]
```

Nếu `DOMAIN` không có ranh giới authorization đáng tin và từng caller tự quyết định có check hay không, GraphQL/WS/Worker có thể bỏ qua `PEP` của REST. Thiết kế tốt phải đưa security invariant vào **entry point adapter và protected use case** hoặc một cơ chế thống nhất có thể chứng minh không bypass.

## 5. Lập bản đồ mọi entry point

Trước khi thêm một middleware, hãy tạo **inventory** của các điểm vào và operations. Danh sách tối thiểu cần:

| Cột inventory | Ý nghĩa |
| --- | --- |
| Entry point ID | Tên route/RPC/resolver/event handler/CLI/job |
| Exposed to | Public user, tenant admin, partner, internal service, scheduler |
| Authentication mode | User session, service token, webhook signature, workload identity |
| Principal context | Actor, tenant principal, delegated initiator, executor |
| Business action | `document:read`, `document:delete`, `role:assign` ... |
| Canonical resource | Loại, ID, tenant, owner, project, state, classification |
| PEP owner | Component chịu trách nhiệm từ chối/kiểm obligation |
| Policy source | PDP/policy version, object ACL, ABAC/tenant conditions |
| Side effects | DB, queue, storage, email, third-party API, audit |
| Freshness/SLA | Token, revocation, policy/ACL consistency |
| Tests/evidence | Permission tests, negative cases, logs, traces |

Không chỉ liệt kê route được frontend dùng. Cần xem **API schema, handler registration, internal RPC methods, async consumers, infrastructure triggers, admin endpoints và runbook scripts** trong quá trình kiểm kê do đội kỹ thuật được phép thực hiện.

### Khi nào inventory cần cập nhật?

- Thêm/sửa route, GraphQL field, resolver hoặc gRPC method.
- Thêm event type, queue, cron/worker hoặc webhook.
- Thay action mapping, role-permission matrix hoặc resource schema.
- Tách monolith thành service, chuyển DB/storage, triển khai search index.
- Thêm support/admin tooling, break-glass, impersonation.
- Thay đổi quyền upload/export/download hoặc signed URL behavior.

**Không có kiểm kê = rất khó khẳng định “mọi entry point đã được bảo vệ”.**

## 6. Một action catalog nhất quán

Một endpoint tên `/export` không nhất thiết chỉ cần `document:read`. Hãy định nghĩa action nghiệp vụ rõ:

| Entry point | Action chuẩn | Tài nguyên mục tiêu |
| --- | --- | --- |
| `GET /documents/:id` | `document:read` | Document cụ thể |
| `PATCH /documents/:id` | `document:update` | Document cụ thể |
| `DELETE /documents/:id` | `document:delete` | Document cụ thể |
| GraphQL `document(id)` | `document:read` | Document cụ thể |
| GraphQL `deleteDocument` | `document:delete` | Document cụ thể |
| gRPC `Document.Delete` | `document:delete` | Document cụ thể |
| WS `document.update` | `document:update` | Document cụ thể |
| `GET /documents` | `document:list` + object visibility | Container/collection + items |
| `POST /exports` | `document:export` | Tập document/field và destination |
| `POST /roles/assign` | `role:assign` | Role assignment, target principal |
| `POST /delegations/revoke` | `delegation:revoke` | Grant cụ thể |
| `POST /impersonations` | `impersonation:begin` | Target + tenant + scope |

Tất cả entry point thực hiện **cùng business operation** nên dùng một action contract nhất quán. Nhưng chính sách có thể thay đổi theo ngữ cảnh **actor loại người dùng vs service**, operation mode, scope và side effect. Không dùng route name như nguồn quyền nếu route đó có thể thay đổi hoặc bị alias.

### Tránh action quá rộng

Một permission `document:manage` bao gồm read, export, share, delete, approve thường dễ dẫn đến cấp quá quyền. Nếu action cần những ràng buộc khác nhau, tách `document:read`, `document:export`, `document:share`, `document:delete` và kiểm riêng ở từng entry point.

### BFLA khác BOLA

**Broken Function Level Authorization (BFLA)**: actor không được phép gọi chức năng `document:delete` nhưng handler vẫn thực thi. **Broken Object Level Authorization (BOLA/IDOR)**: actor được gọi `document:read` nói chung nhưng truy cập document D99 mà họ không có quyền. Một entry point có thể mắc **cả hai** nếu chỉ check login.

## 7. Actor, tenant principal, executor và initiator

Trong request đồng bộ:

```text
actor = account-17
tenantPrincipal = tp-A-17
effectiveTenant = tenant-A
action = document:delete
resource = doc-A-42
```

Trong worker:

```text
executor = document-worker-service
initiator = account-17
initiatorTenantPrincipal = tp-A-17
effectiveTenant = tenant-A
requestedAction = document:export
jobId = job-812
```

Worker không được nói “tôi có DB admin credential, vậy user được phép”. **Executor identity** chứng minh service được chạy loại công việc; **initiator identity/authorization** chứng minh yêu cầu của user có thẩm quyền. Một scheduled system task có thể không có human initiator, nhưng phải có **system principal/action** được cấp riêng và audit.

### Đừng tin context tự khai

```http
X-User-Id: admin
X-Tenant-ID: tenant-B
X-Role: super_admin
X-On-Behalf-Of: owner
```

Header trên là **untrusted input** nếu client hoặc caller chưa được xác thực có thể gửi. Gateway phải xóa header spoof khi sử dụng mô hình trusted proxy; downstream phải xác thực nguồn caller và scope của context được truyền. **Internal network không phải proof of authorization.**

## 8. Resolve resource theo ID chuẩn, không tin owner/tenant từ body

Một user gửi:

```http
PATCH /api/tenants/tenant-A/documents/doc-A-42
Authorization: Bearer <valid-token>
Content-Type: application/json

{
  "title": "Nội dung mới",
  "tenantId": "tenant-A",
  "ownerPrincipalId": "tp-A-attacker",
  "classification": "PUBLIC"
}
```

Server phải **load document hiện hành từ DB/PIP tin cậy** bằng `tenant + document ID`, rồi kiểm action, owner/ACL/ABAC/state. Không tin `ownerPrincipalId` và `classification` trong body để làm bằng chứng quyền hoặc cho thay đổi nếu action không cho phép.

### Resource lookup và không lộ metadata

Nếu object thuộc tenant khác hoặc user không được xem, có thể trả `404` thay vì `403` để giảm enumeration theo contract. Nhưng **không được phát title, owner, count, classification hoặc existence hint** trong response/log công khai trước khi check. Audit nội bộ có thể ghi reason code có kiểm soát.

### ID trùng giữa tenant

Nếu ID cục bộ `42` tồn tại ở tenant A và B, `SELECT WHERE id=42` có thể nạp nhầm object. Dùng composite key hoặc canonical locator có tenant binding, và kiểm resource tenant từ source of truth, không chỉ dựa vào requested tenant.

## 9. Kiểm cả hành động và quyền trên object

Một final decision minh họa:

```text
CanDelete(principal, document, request) =
  Authenticated(principal)
  AND ActiveTenantPrincipal(principal, document.tenantId)
  AND HasActionPermission(principal, "document:delete")
  AND ObjectPolicyAllows(principal, document, "delete")
  AND ClassificationAndStateAllowed(document)
  AND ContextRequirementsSatisfied(request)
  AND AllMandatoryObligationsCanBeEnforced
  AND NoApplicableBlockingPolicy
```

**Tenant đúng + permission action đúng vẫn chưa đủ.** Object D42 có thể thuộc người khác, bị legal hold hoặc đã publish; policy có thể cấm xóa. RBAC xác định điều kiện theo role, ABAC kiểm thuộc tính, ACL/ReBAC kiểm quan hệ cụ thể và context xác định tenant, MFA, risk, thời gian hoặc trạng thái quy trình.

### Kiểm người gọi nhiều tenant

Lan có role `editor` ở tenant A và `viewer` ở B. Request tài liệu B **không được** dùng role `editor` của A. Mọi entry point cần resolve **tenant principal tương ứng**; không gộp role toàn account rồi sử dụng ở mọi tenant.

## 10. Phân biệt PEP, PDP, PIP và PAP

| Thành phần | Trách nhiệm |
| --- | --- |
| **PEP – Policy Enforcement Point** | Chặn/cho thực thi action, xử lý nghĩa vụ, không phát dữ liệu trước khi hợp lệ |
| **PDP – Policy Decision Point** | Đánh giá request và policy để đưa ra Permit/Deny/NotApplicable/Indeterminate theo contract |
| **PIP – Policy Information Point** | Cung cấp thuộc tính đáng tin: owner, tenant, membership, classification, state |
| **PAP – Policy Administration Point** | Quản lý phiên bản, review, phê duyệt và triển khai policy |

**Đặt PEP ở đâu?** Không có đáp án “chỉ một middleware” cho mọi hệ thống. Một cách thực tế:

1. **Entry point adapter:** xác thực transport/caller, parse input và ánh xạ business action.
2. **Application/domain use case:** thực hiện authorization invariant trên subject, action và canonical resource.
3. **Repository/DB/storage guard:** query/update theo tenant, version, scope và điều kiện tại commit.
4. **External side-effect adapter:** queue/export/download/third-party call chỉ chạy sau Permit và obligations hợp lệ.

Tầng khác nhau không nên gọi nhiều PDP với chính sách mâu thuẫn mà không có quy tắc kết hợp. Tách rõ ai là **owner của final decision**, ai thực thi và cách audit.

## 11. “Kiểm mọi entry point” không nghĩa kiểm bừa cùng một role

Một API đọc tài liệu và một job retention xóa tài liệu có thể dùng **hai principal/action policy**:

```text
GET /documents/D42:
  user actor + document:read + object ACL + tenant

RetentionWorker.delete(D42):
  workload principal + retention:delete_expired
  + document retention state + tenant + approval/legal hold
```

Không ép cron phải “đăng nhập giả làm admin user” để reuse một route, cũng không cho worker bypass mọi kiểm tra chỉ vì nó là service nội bộ. **System privilege phải explicit, least privilege và audit**.

### Cảnh báo về service-to-service delegation

Nếu service B thực thi “thay user” do service A gọi, B cần xác minh **identity của service A** lẫn **initiator/scope được ủy quyền**. Một token/cookie chỉ dành cho service A không tự chứng minh user được làm action trên object tại B.

## 12. REST API: kiểm theo HTTP method và resource

Ví dụ controller:

```ts
async function deleteDocument(req: Request, res: Response) {
  const actor = await authn.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const principal = await identity.resolveActiveTenantPrincipal({
    actorId: actor.id, tenantId
  });
  if (!principal) throw new ForbiddenError();

  const document = await documents.findOne({ tenantId, documentId });
  if (!document) throw new NotFoundError();

  const decision = await authorization.evaluateVerified({
    actor, principal,
    action: "document:delete",
    resource: document,
    context: verifiedRequestContext(req)
  });
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  await obligations.enforce(decision.obligations);
  const deleted = await documents.deleteIfStillAuthorized({
    tenantId,
    documentId,
    expectedVersion: document.version,
    principalId: principal.id,
    policyEvidence: decision
  });
  if (!deleted) throw new ConflictError();
  return res.status(204).end();
}
```

**Pseudocode TypeScript:** `authorization.evaluateVerified`, `deleteIfStillAuthorized` và các repository là interface minh họa; chúng phải validate PDP response và xử lý transaction/recheck thực sự. Chỉ truyền `policyEvidence` không tự bảo đảm rằng DB đã kiểm permission/tenant/state tại commit.

### Đừng check chỉ ở GET

Một developer có thể bảo vệ `GET /documents/:id`, nhưng quên `PATCH`, `POST /documents/:id/share`, `DELETE` hoặc `POST /documents/:id/restore`. Mỗi method có action riêng; một `GET` có thể gây side effect (download/token issuance) nên mapping phải dựa trên **ngữ nghĩa nghiệp vụ**, không chỉ tên method.

### HTTP method override và route alias

Nếu framework hỗ trợ `X-HTTP-Method-Override`, route aliases, versioned APIs hoặc compatibility endpoints, kiểm bảo mật phải dựa trên **operation được router thực thi thật**. Một request có thể tới delete handler qua một alias tưởng như chỉ là POST.

## 13. GraphQL: query, mutation và nested resolver đều là entry point

GraphQL thường expose nhiều operation qua **một** HTTP endpoint `POST /graphql`. Nếu middleware chỉ kiểm `POST /graphql` được phép, nó không biết query là đọc profile, xóa tài liệu hay phân quyền admin.

```graphql
query ViewDocument {
  document(id: "doc-A-42") {
    id
    title
    owner {
      id
      email
    }
    restrictedNotes
  }
}
```

GraphQL có **field-level** authorization: user có thể được xem `title` nhưng không được xem `restrictedNotes` hoặc `owner.email`. Bảo vệ mỗi top-level `document` chưa chắc bảo vệ nested resolver dùng data loader khác.

### Mutation alias và batch

```graphql
mutation BatchDelete {
  a: deleteDocument(id: "doc-A-42") { id }
  b: deleteDocument(id: "doc-B-9") { id }
}
```

Nếu chỉ check action ở request HTTP một lần, mutation `b` có thể vượt tenant/object scope. Mỗi mutation invocation phải resolve resource và kiểm đúng tenant/action. Nếu cho nhiều operation trong một request, mỗi operation/field có chính sách và nghĩa vụ phù hợp.

### Bảo vệ GraphQL theo nhiều tầng

1. Xác thực actor/caller trên transport.
2. Bind trusted context vào execution context; không tin `userId` từ GraphQL variables.
3. Đánh giá quyền trên top-level operation **và các field nhạy cảm**.
4. DataLoader/cache phải có tenant/principal/permission projection thích hợp, không dùng cache toàn process theo object ID.
5. Danh sách/filter/pagination/count phải giới hạn theo authorized set.
6. Mutations phải dùng protected use case, không gọi ORM write trực tiếp bỏ PEP.
7. Subscriptions kiểm cả lúc subscribe và khi phát event nếu quyền có thể thay đổi.
8. Kiểm introspection/schema exposure, depth/complexity/rate limit theo threat model; **ẩn schema không thay thế authorization**.

### Pseudocode resolver

```ts
const resolvers = {
  Mutation: {
    deleteDocument: async (
      _parent: unknown,
      args: { id: string },
      ctx: GraphQLContext
    ) => {
      const verified = await ctx.requireTrustedActorTenant();
      return documentUseCases.deleteDocument({
        context: verified,
        documentId: parseDocumentId(args.id)
      });
    }
  },
  Document: {
    restrictedNotes: async (
      parent: Document,
      _args: unknown,
      ctx: GraphQLContext
    ) => {
      const verified = await ctx.requireTrustedActorTenant();
      return documentUseCases.readRestrictedNotes({
        context: verified,
        documentId: parent.id
      });
    }
  }
};
```

**Minh họa, không phải GraphQL schema/framework hoàn chỉnh.** `readRestrictedNotes` phải tự check field/resource scope và classification; `parent.id` từ resolver cấp trên không phải chứng cứ user có quyền với field. Đặc biệt, server không nên chọn data loader dựa trên role string do client đưa.

## 14. gRPC và internal RPC: service identity không đồng nghĩa quyền dữ liệu

Một service gọi:

```text
DocumentService.Delete(
  tenant_id = "tenant-A",
  document_id = "doc-A-42",
  requested_by = "account-17"
)
```

`requested_by` là field do caller gửi. Nếu receiver chỉ tin field đó, một service khác có thể khai `requested_by=admin`. Receiver cần:

- Xác thực **service caller** qua mTLS hoặc token audience-bound.
- Kiểm service có quyền gọi phương thức `DocumentService.Delete` theo mục đích.
- Nếu action làm **thay user**, xác minh delegation/initiator context có nguồn và scope đáng tin.
- Resolve canonical tenant/resource và đánh giá action/object-level policy.
- Không để một internal RPC method “maintenance” bypass mọi quy tắc.
- Áp deadline/fail closed và log quyết định kèm executor/initiator.

### Interceptor có ích nhưng không đủ

gRPC interceptor có thể check service authentication và **method-level allowlist**. Nhưng interceptor thường chưa tải document từ DB để biết owner, legal hold hoặc tenant; vì vậy protected use case/PDP vẫn cần object-level decision.

### Protobuf fields không phải authentication

Một `PrincipalContext` trong protobuf chỉ là **dữ liệu**, không phải credential. Muốn tin, cần xác minh ai tạo, audience, integrity, expiry, scope, token exchange hoặc tra job canonical. Internal network và protobuf schema không ngăn caller tự điền `role="admin"`.

## 15. WebSocket: handshake chỉ mở kết nối, không cấp mọi action

Một WebSocket connection có thể sống hàng giờ:

```text
t1: User đăng nhập, socket CONNECT thành công.
t2: User mất quyền update D42.
t3: Socket gửi {"type":"document.update","id":"D42",...}.
```

Nếu server chỉ check credential ở `CONNECT`, nó có thể tiếp tục dùng role/grant cũ ở t3. Cần authorization trên **mỗi protected message/command**, hoặc một cơ chế session revision/recheck đáp ứng revocation contract.

### Subscription authorization

```json
{
  "type": "subscribe",
  "channel": "tenant-A/project-A1/documents",
  "resourceId": "project-A1"
}
```

Để cho subscribe:

1. Actor/session và tenant principal được xác thực.
2. Server resolve project A1, quyền `project:subscribe` hoặc `document:discover` theo policy.
3. Filter từng event/object và field theo quyền **của subscriber**.
4. Khi membership/ACL/tenant state đổi, subscription phải được re-evaluate, ngừng phát hoặc invalidate phù hợp.
5. Không broadcast toàn tenant rồi để client tự lọc.

### WebSocket handler minh họa

```ts
async function onDocumentUpdate(
  connection: VerifiedSocketConnection,
  payload: unknown
) {
  const input = validateDocumentUpdateFrame(payload);
  const context = await socketAuthz.resolveCurrentContext(connection);
  await documentUseCases.update({
    context,
    documentId: input.documentId,
    editableFields: input.editableFields
  });
}
```

`VerifiedSocketConnection` phải là identity/session đã được kiểm, không chỉ ID do client tự đặt. `documentUseCases.update` phải enforce action/object/state cùng với REST/GraphQL, và có version/commit guards.

## 16. SSE và các luồng dữ liệu liên tục

Server-Sent Events (SSE) thường chỉ mở một HTTP `GET /events`, sau đó **server gửi nhiều event**. Nếu quyền thay đổi giữa các sự kiện, kiểm lúc mở stream có thể không còn đủ.

```text
GET /tenants/A/projects/A1/events
  -> verify actor and subscription permission
  -> stream event-1
  -> role/membership revoked
  -> event-2 should not leak protected data
```

Cần thiết kế **revalidation/invalidation** theo TTL/revision và filter ở nguồn emit. Một “event ID” không tự cấp quyền replay các sự kiện cũ. Khi reconnect với `Last-Event-ID`, phải kiểm lại scope của từng event; không dùng cursor cũ từ tenant A để xem tenant B.

## 17. Webhook inbound: chữ ký nguồn chỉ là bước đầu

Webhook đến từ payment provider hoặc hệ thống đối tác có thể làm thay đổi trạng thái invoice/order:

```http
POST /integrations/provider-A/events
X-Webhook-Signature: <signature>
Content-Type: application/json

{
  "eventType": "payment.completed",
  "tenantId": "tenant-A",
  "paymentId": "P42"
}
```

Chữ ký hợp lệ (cùng kiểm timestamp/replay theo contract provider) giúp xác thực **nguồn event** và tính toàn vẹn payload. Nhưng **không chứng minh** provider được thay đổi **bất kỳ** payment/tenant nào. Backend còn phải:

- Map integration identity tới **tenant/merchant/account** đã cấu hình ở server.
- Validate event type được phép kích hoạt action nào và state transition nào.
- Load canonical payment/tenant; không tin `tenantId` do payload tự khai.
- Kiểm event có thực thuộc merchant/account đã liên kết; đối chiếu object IDs và amounts khi cần.
- Chống replay/duplicate bằng event ID + producer scope.
- Không để webhook thực thi action có giá trị khác như `role:assign` do một field `eventType` giả.
- Audit integration principal, event ID, target object và enforcement outcome.

### Webhook không phải request user thông thường

Một webhook có thể hợp lệ mà không có human user. Hãy dùng **integration/service principal** và policy cho phép đúng transition, thay vì giả `actor=system_admin` rồi bỏ authorization. Chức năng quản lý kết nối integration/secret cũng cần action và tenant scope riêng.

## 18. Queue và worker: entry point được thực thi ở thời điểm khác

Một API public chỉ cần trả `202 Accepted` sau khi enqueue; nhưng side effect quan trọng xảy ra **lúc worker chạy**:

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant Q as Queue
    participant W as Worker
    participant D as Database
    U->>A: POST /documents/D42/export
    A->>A: Authenticate + authorize requested job
    A->>Q: Protected job, initiator/tenant/scope
    Q-->>W: Job event
    W->>W: Verify producer/job + executor identity
    W->>W: Re-evaluate initiator + scope by policy
    W->>D: Tenant-scoped authorized rows
    D-->>W: Rows
    W->>W: Filter fields + write private artifact
```

Một worker có database credential rộng có thể xử lý nhiều tenant; **đó là một capability kỹ thuật**, không phải bằng chứng người khởi xướng được export mọi tài liệu.

### Phân biệt hai lần authorization

**Khi tạo job:** kiểm actor có `document:export` trên scope, validate requested filters/destination, lưu initiator và policy evidence trong job canonical, không enqueue trước khi quyết định hợp lệ.

**Khi worker chạy:** xác thực workload và nguồn job, load initiator/scope từ store tin cậy, kiểm lại quyền/tài nguyên theo freshness và revocation SLA, thực thi query/field filter đúng tenant, bảo vệ artifact và download PEP.

### Không cho queue payload tự quyết định

```json
{
  "jobType": "export",
  "tenantId": "tenant-B",
  "requestedBy": "admin",
  "resourceIds": ["doc-B-secret"]
}
```

Đây là **input không đáng tin** nếu API cho client gửi thẳng vào queue hoặc worker chấp nhận từ producer không xác thực. Cần job ID tham chiếu record đã authorize, producer identity, integrity và scope binding, cùng idempotency.

### Retry và dead-letter

Một job được cho phép ở t1, ACL bị revoke ở t2, worker retry ở t3. **Không dùng cached Permit t1 vô thời hạn.** Dead-letter replayer/ops tool phải dùng permission quản trị có phạm vi; không được tự đổi `tenantId`/`initiator` trong payload để chạy lại bằng quyền cao hơn.

## 19. Scheduled job và cron: không có user vẫn phải có principal

Cron dọn dữ liệu có thể chạy theo lịch mà không có user request:

```text
Job: expire_old_documents
Principal: retention-service
Action: retention:archive_expired
Tenant scope: eligible tenants via trusted registry
Resource filter: expired + eligible + no legal_hold
```

Authorization của scheduled job dựa trên **workload identity, job definition và policy**, chứ không cố lấy JWT của một admin lâu dài. Nếu một cron chạy across tenants, phải có explicit system-level scope, review và audit; không dùng `tenantId=null` để bypass mọi query trong application code.

### Cron owner và policy cần quản trị

- Ai có quyền tạo/sửa job schedule?
- Ai có quyền chọn tenant/target scope cho job?
- Job có thể thay state, xóa file hay phát dữ liệu ra ngoài không?
- Lệnh nào được rerun/replay hoặc chạy on-demand?
- Ai có quyền disable, approve và rollback?
- Khi policy/retention rules đổi, job dùng version nào?

**Lệnh chạy theo lịch là entry point có privileged actions**, cần được inventory và kiểm thử như HTTP API.

## 20. Batch, import, bulk update: phải kiểm từng item

```http
POST /api/tenants/tenant-A/documents/bulk-delete
Content-Type: application/json

{"documentIds":["doc-A-1","doc-A-2","doc-B-9"]}
```

Không được dùng `document:delete` trên **một** document rồi xóa tất cả IDs khác, hay chỉ kiểm tenant của request đầu tiên. Mỗi item cần:

1. Resolve resource canonical theo đúng tenant.
2. Kiểm action, owner/ACL/ABAC/state.
3. Áp requirement cho delete (retention/legal hold, approval).
4. Ghi decision và outcome theo từng object hoặc transaction batch theo contract.
5. Không tạo side effect cho item bị Deny.

### Atomic hay partial success?

Hệ thống có thể chọn:

- **All-or-nothing:** nếu bất kỳ item không hợp lệ/không được phép, rollback toàn bộ.
- **Per-item result:** chỉ xử lý item hợp lệ và báo lỗi từng item, không tiết lộ metadata ngoài quyền.

**Phải công bố semantics**, không để một nửa danh sách bị xóa rồi API trả `403` như thể không thao tác gì. Với partial success, audit/reporting phải phản ánh object nào đã commit; với atomic, transaction/locking phải thực sự bảo vệ tất cả item.

## 21. Admin, support, debug và maintenance tooling

Những route hay bị quên:

```text
/admin/tenants/:id/users/:id/role-assignments
/support/impersonate/:accountId
/debug/force-refresh-permission-cache
/internal/reindex?tenant=...
/maintenance/batch-reset
CLI: reassign-document-owner --tenant=...
```

Không gọi chúng “trusted” chỉ vì URL chứa `/internal` hoặc deploy sau VPN. VPN/SSO bảo vệ một lớp authentication nhưng không quyết định **operator nào có quyền với tenant/resource nào**.

### Privileged operation phải explicit

- `role:assign` phải kiểm grantable roles, target tenant principal, SoD và approval.
- `impersonation:begin` phải kiểm actor thật, target, scope, TTL, ticket và audit.
- `policy:publish` phải có review/change-control và kiểm outcome.
- `debug:read_sensitive` không được triển khai như đường tắt của `document:read`.
- `maintenance:delete` cần request scope, dry run, approval và audit theo mức rủi ro.

Nếu có break-glass, hãy thiết kế **action, thời hạn, approval, scope và audit riêng**, không dùng cờ `isEmergency=true` từ client hoặc `if (isSuperAdmin) allowAll` để bỏ mọi ranh giới.

## 22. Upload, download và object storage là entry point

### Upload

`POST /documents/D42/attachments` không chỉ là “ghi file”. Cần kiểm actor có quyền `attachment:create` hoặc `document:edit` trên đúng D42, tenant, loại file, quota, classification và đích lưu. Không để client tùy ý chọn storage key khác tenant, owner hoặc ACL của file.

### Download

`GET /attachments/A99/download` cần:

1. Xác thực actor/session.
2. Resolve attachment theo `tenant + attachmentId` từ metadata DB.
3. Kiểm `attachment:download`, object relation, classification, status và context.
4. Server lấy **storage key đáng tin**, không lấy raw key do client gửi.
5. Phát response hoặc signed URL scope/TTL phù hợp, audit nếu bắt buộc.

Không an toàn:

```ts
// SAI: client chọn trực tiếp key của bất kỳ tenant.
const signedUrl = await storage.signGetUrl(req.query.objectKey);
return res.json({ signedUrl });
```

### Signed URL và revocation

Một signed URL đã cấp có thể tiếp tục hoạt động tới expiry theo cơ chế storage, dù role hoặc ACL thay đổi. Nếu cần revoke nghiêm ngặt, dùng download proxy kiểm mỗi request, TTL ngắn hoặc cơ chế invalidation/key rotation được hỗ trợ. **Phát URL là một side effect bảo mật**, không được thực hiện trước check quyền.

## 23. Collection, search, COUNT, facet và export

Một user có quyền `document:list` có thể chỉ được xem tập con tài liệu. Query phải lọc theo:

```text
tenant scope
  ∩ action permission
  ∩ owner/ACL/group/ReBAC allowed objects
  ∩ classification/state/ABAC
  ∩ business filters
  -> authorized set
  -> sort/pagination/count/facets
```

Không an toàn:

```ts
// SAI: phân trang trên toàn tenant trước, rồi mới lọc quyền.
const page = await repo.findMany({ tenantId, limit: 20 });
const visible = page.filter(x => x.ownerPrincipalId === currentPrincipalId);
return {
  items: visible,
  totalCount: await repo.count({ tenantId })
};
```

Cách này làm lộ `totalCount`, tạo trang giả rỗng và không tuân authorized set. Với search index, quyền/tenant filters phải được áp **trước khi** trả title/snippet/highlight, ranking hoặc facets chứa dữ liệu ngoài quyền.

### RAG cũng là một đường phát dữ liệu

Khi AI search/RAG lấy document chunks đưa vào prompt mô hình, nếu chunk ngoài quyền đã được nạp vào prompt rồi mới lọc response, đã có **data exposure tại retrieval boundary**. Cần tenant/object/field authorization trước khi context được đưa vào model, cùng xử lý ACL/index stale theo consistency SLA.

### Export lớn là action riêng

`document:read` cho một item không tự cấp `document:export` toàn project. Worker phải lọc từng row/field, đích xuất, retention và download rights theo policy. Không để một endpoint báo cáo có `select all columns` làm lộ PII vì đã xác thực user.

## 24. Công cụ CLI, migration, ETL và DB direct access

Một script bảo trì có thể gọi DB trực tiếp, bỏ toàn bộ API. Cần phân biệt:

- **Trusted migration thuộc deployment:** có quyền/schema cụ thể, pipeline được kiểm soát, không nhận tham số user trực tiếp.
- **Operator CLI:** người chạy có identity, tenant scope, approval, audited invocation.
- **ETL/reporting connector:** có service identity, truy vấn giới hạn dữ liệu và residency/scope.
- **DB admin/console:** quyền đặc biệt được quản trị/giám sát ngoài application, không được coi là lối đi dữ liệu người dùng thường.

Không thể buộc mọi DB admin action đi qua đúng HTTP PEP, nhưng phải có **đường kiểm soát tương đương phù hợp threat model**: least privilege, policy runbook, approval, change management, audit, và DB/RLS/row/column controls khi cần.

### “Bypass có chủ đích” cũng phải được kiểm

Một migration được phép bỏ một số constraints trong maintenance window **không đồng nghĩa** mọi maintenance script có quyền xem/xóa dữ liệu bất kỳ. Đưa chúng vào inventory và xác định principal, scope, thời gian, kiểm thử, rollback, và người chịu trách nhiệm.

## 25. Kiến trúc thực thi: adapter, protected use case và repository

Một cách giảm tình trạng mỗi endpoint tự viết authorization khác nhau là **định nghĩa protected use case có contract rõ**, các entry point adapter chỉ cung cấp context đã được xác minh:

```mermaid
flowchart TD
    REST["REST adapter"] --> USECASE["ProtectedDocumentUseCase"]
    GQL["GraphQL resolver"] --> USECASE
    RPC["gRPC method"] --> USECASE
    WS["WebSocket command"] --> USECASE
    JOB["Worker / queue consumer"] --> USECASE
    CLI["Authorized admin CLI"] --> USECASE
    USECASE --> PDP["PDP + PIP: verified action/resource"]
    USECASE --> TX["Repository: tenant/version guard"]
    USECASE --> AUDIT["Audit + outbox"]
    TX --> DB["Resource DB"]
```

**Điều kiện quan trọng:** không phải chỉ cần mọi đường “gọi cùng class” là an toàn. Class đó phải yêu cầu **security context không thể giả bằng input untrusted**, enforce đúng action/object, xử lý nghĩa vụ và side effect. Ngoài ra, không đường caller nào được tùy tiện gọi repository write trực tiếp và bỏ lớp bảo vệ.

### Hai loại authorization cần phân biệt

1. **Transport/caller authorization:** ví dụ service A được phép gọi gRPC Document.Delete, browser user được phép gọi API loại này.
2. **Business/resource authorization:** principal có được xóa **D42 thuộc tenant A** trong state hiện tại không?

Một lời gọi cần cả hai khi relevant. Chỉ kiểm service-to-service caller không đủ để quyết định quyền dữ liệu của human initiator.

### Không truyền Boolean `isAuthorized=true`

Một interface nguy hiểm:

```ts
// SAI: caller tự quyết định rằng đã kiểm quyền.
await documentRepository.delete({
  tenantId,
  documentId,
  isAuthorized: true
});
```

Nếu caller là GraphQL, worker hoặc test tool có thể tự đặt `true`, “security boundary” đã biến thành convention không enforce. Cần một **protected entry/use case**, proof/evidence server-generated và constraints ở repository/DB; ngay cả proof cũng phải có scope/version và được verify ở nơi nhận.

## 26. TypeScript: TrustedExecutionContext và protected operation

Một ví dụ kiểu dữ liệu:

```ts
type VerifiedUserPrincipal = Readonly<{
  kind: "USER";
  actorAccountId: string;
  tenantId: string;
  tenantPrincipalId: string;
  authSessionId: string;
  entitlementVersion: number;
}>;

type VerifiedWorkloadPrincipal = Readonly<{
  kind: "WORKLOAD";
  serviceId: string;
  audience: string;
  tenantId: string;
  grantedSystemActions: readonly string[];
}>;

type TrustedExecutionContext = Readonly<{
  principal: VerifiedUserPrincipal | VerifiedWorkloadPrincipal;
  requestId: string;
  entryPoint: string;
  initiator?: {
    actorAccountId: string;
    tenantPrincipalId: string;
    approvedDelegationId?: string;
  };
  policyContextVersion: string;
}>;

type ProtectedOperation = Readonly<{
  action: "document:read" | "document:update" |
          "document:delete" | "document:export";
  resourceType: "document";
  tenantId: string;
  documentId: string;
}>;
```

**TypeScript types chỉ hỗ trợ developer tránh lỗi**, không phải cơ chế xác minh runtime. `TrustedExecutionContext` phải được tạo bởi adapter được tin sau authentication, tenant/delegation verification và không xuất hiện như giá trị có thể deserialize từ client JSON. Các trường `entryPoint` và `requestId` phục vụ audit, **không tự là permission**.

### Protected use case

```ts
class DocumentUseCases {
  constructor(
    private readonly repo: DocumentRepository,
    private readonly policy: AuthorizationService,
    private readonly audit: AuditService
  ) {}

  async deleteDocument(input: {
    context: TrustedExecutionContext;
    documentId: string;
  }): Promise<void> {
    const tenantId = input.context.principal.tenantId;
    const documentId = parseDocumentId(input.documentId);

    const document = await this.repo.findCanonical({
      tenantId, documentId
    });
    if (!document) throw new NotFoundError();

    const raw: unknown = await this.policy.evaluate({
      subject: input.context.principal,
      initiator: input.context.initiator,
      action: "document:delete",
      resource: {
        id: document.id,
        tenantId: document.tenantId,
        ownerPrincipalId: document.ownerPrincipalId,
        classification: document.classification,
        state: document.state,
        legalHold: document.legalHold,
        version: document.version
      },
      context: {
        requestId: input.context.requestId,
        entryPoint: input.context.entryPoint,
        policyContextVersion: input.context.policyContextVersion
      }
    });
    const decision = parseValidatedPolicyDecision(raw);

    if (decision.effect !== "PERMIT") {
      await this.audit.recordDeniedAttempt({
        context: input.context,
        action: "document:delete",
        tenantId,
        documentId,
        reasonCode: decision.reasonCode
      });
      throw new ForbiddenError();
    }

    const obligations = validateRequiredObligations(
      decision.obligations
    );
    await enforcePreconditions(obligations, input.context);

    const committed = await this.repo.deleteWithPolicyFence({
      tenantId,
      documentId,
      expectedVersion: document.version,
      securityContext: input.context,
      expectedPolicyEvidence: decision,
      obligations
    });
    if (!committed) throw new ConflictError();
  }
}
```

Đây là **pseudocode kiến trúc**: các service/repository chưa được định nghĩa đầy đủ và **không thể dùng trực tiếp như code production**. `deleteWithPolicyFence` phải revalidate condition tại commit hoặc theo consistency protocol có thể chứng minh; `expectedPolicyEvidence` không tự làm kết quả PDP mới hơn. Nếu audit thành công là obligation bắt buộc, việc ghi mutation và event phải được atomic hoặc được bảo đảm phù hợp; nếu PDP lỗi/timeout, không chạy repository write.

### Cẩn thận với việc giả trusted context trong code

Một developer bất kỳ cùng codebase có thể cast `as TrustedExecutionContext`; type system không phải biên chống insider hoặc code lỗi. Cần security review, module encapsulation, permissioned service APIs, tests ở boundary, repository guard/DB RLS và kiểm soát đường raw SQL. Nếu một process có DB admin credential có thể bỏ mọi guard, phải xem đó là **privileged execution path** trong threat model.

## 27. Adapter cho REST, GraphQL, RPC và worker

Cùng một use case có thể được gọi với **trusted context khác nhau** nhưng action giống nhau:

```ts
// REST adapter
async function deleteRest(req: Request, res: Response) {
  const ctx = await contexts.fromAuthenticatedHttpRequest(req);
  await documentUseCases.deleteDocument({
    context: ctx,
    documentId: req.params.documentId
  });
  res.status(204).end();
}

// GraphQL adapter
async function deleteGraphql(
  _parent: unknown,
  args: { id: string },
  gqlCtx: GraphQLContext
) {
  const ctx = await contexts.fromGraphqlExecution(gqlCtx);
  await documentUseCases.deleteDocument({
    context: ctx,
    documentId: args.id
  });
  return { id: args.id, deleted: true };
}

// gRPC adapter
async function deleteGrpc(
  call: VerifiedGrpcCall,
  request: DeleteDocumentRequest
) {
  const ctx = await contexts.fromVerifiedGrpcCall(call);
  await documentUseCases.deleteDocument({
    context: ctx,
    documentId: request.documentId
  });
  return { completed: true };
}

// Queue worker adapter
async function deleteFromJob(message: VerifiedJobMessage) {
  const ctx = await contexts.fromCanonicalAuthorizedJob(message);
  await documentUseCases.deleteDocument({
    context: ctx,
    documentId: message.documentId
  });
}
```

**Điểm bắt buộc:** các hàm `contexts.from...` phải thực sự kiểm caller và gắn initiator/executor, tenant, resource scope. `VerifiedJobMessage` không thể chỉ là type alias của JSON queue. Một worker có thể cần action `retention:delete_expired` **khác** `document:delete`; trong trường hợp đó adapter/use case nên dùng operation riêng có policy rõ, không giả người dùng admin để reuse endpoint.

### Cấm bypass bằng đường “shortcut”

Không an toàn:

```ts
if (isInternalCaller(req)) {
  await repo.deleteRaw(documentId); // bypass policy
}
```

Nếu có đường privileged thực sự, nó phải là **use case được đặt tên, được phân quyền, được audit** như `RetentionDeleteExpired`, kiểm scope/retention/legal hold và service identity. `isInternalCaller` không phải thẻ phép bỏ authorization object-level.

## 28. SQL: tenant-bound query và defense in depth

Với document private, truy vấn cần ràng buộc tenant/object từ context tin cậy:

```sql
SELECT d.id, d.owner_principal_id, d.state,
       d.classification_rank, d.version
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id;
```

Điều kiện này **chỉ chọn đúng object**, chưa là Permit. Một chủ thể có thể được phép gọi `document:read` nhưng không được đọc object private trong cùng tenant; PDP cần kiểm owner/ACL/group grants, state và classification.

### Composite foreign key

```sql
CREATE TABLE documents (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    project_id UUID NOT NULL,
    owner_principal_id UUID NOT NULL,
    state TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id)
      REFERENCES projects (tenant_id, id),
    FOREIGN KEY (tenant_id, owner_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id)
);
```

Các bảng `projects` và `tenant_principals` phải có unique/composite keys tương ứng; đoạn này là **phần schema minh họa**, không phải DDL hoàn chỉnh tự chạy. Composite FK giảm khả năng document A trỏ owner/project B, nhưng không cho biết user có quyền update/delete.

## 29. Row-Level Security và ranh giới của RLS

PostgreSQL RLS có thể là lớp bảo vệ phụ để một raw query quên tenant filter không trả dòng ngoài scope:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_guard
ON documents
FOR ALL
TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

**Cảnh báo:** `app.tenant_id` là application-provided setting, không tự xác minh actor/membership. Nếu SQL injection hoặc một caller có thể tùy tiện đặt GUC tenant, policy này không phải biên an toàn độc lập. RLS theo tenant **chưa** phân biệt owner/ACL và permission action trong tenant. Database superuser, role `BYPASSRLS`, một số execution contexts và `SECURITY DEFINER` cần review riêng.

### Connection pooling

```sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);
SELECT id, state FROM documents
WHERE id = :document_id;
COMMIT;
```

Tham số `true` đặt setting **theo transaction**; cần bảo đảm mọi query liên quan sử dụng cùng connection/transaction, tránh session variable của tenant A bị giữ khi connection được dùng cho B. Nếu ORM chạy lazy load/raw query ngoài transaction, tenant context có thể bị mất hoặc không bảo vệ được.

### RLS và quyền service

Một worker được phép bảo trì nhiều tenant có thể cần DB role hoặc security function riêng; phải có policy, scope, audit và không cho user-facing API dùng credential `BYPASSRLS` chỉ để tiện phát triển. Dù RLS bật, PEP vẫn cần action/field/object/obligation.

## 30. TOCTOU: kiểm đúng nhưng commit sai

Một lỗi xuất hiện khi dữ liệu thay đổi sau check:

```text
t1: Lan là editor D42 (version 8).
t2: PEP/PDP Permit document:update.
t3: Admin revoke editor / chuyển D42 sang PUBLISHED.
t4: UPDATE documents SET ... WHERE id='D42'.
```

Nếu `t4` bỏ tenant/version/state hoặc không recheck role/ACL, side effect có thể xảy ra sau khi quyền đã mất.

### Guard trong database

```sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND version = :expected_version
  AND state = 'DRAFT'
RETURNING id, version;
```

Đây là **guard theo resource version/state/tenant**, chưa tự bảo vệ nếu role/ACL nằm ở bảng/service khác đã đổi mà document version không đổi. Với action nhạy cảm, cần transaction/recheck theo cùng miền dữ liệu, entitlement version, consistency token, lock/fencing hoặc protocol phù hợp giữa PDP và DB.

### Không retry bằng cách bỏ điều kiện

Khi `UPDATE ... RETURNING` không trả dòng, code phải đánh giá lại/return conflict. Không retry bằng `UPDATE WHERE id=:id` để “đỡ lỗi concurrent”. Một transaction đã được kiểm tại t1 không được tự động coi Permit có hiệu lực mãi.

### External side effects và transaction

Gửi email, enqueue job hoặc gọi API thanh toán **trước khi** biết DB transaction commit có thể gây tác dụng ngoài ý muốn dù response trả lỗi. Dùng transactional outbox/idempotent consumer khi cần, và bảo đảm chỉ phát event sau khi final authorization thỏa. Với external action không rollback được, kiểm permission gần điểm thực thi và thiết kế compensating process nếu nghiệp vụ yêu cầu.

## 31. Obligations và field-level enforcement

Một PDP có thể trả `PERMIT` kèm nghĩa vụ:

```json
{
  "effect": "PERMIT",
  "obligations": [
    {"type": "MFA_STEP_UP"},
    {"type": "AUDIT_REQUIRED"},
    {"type": "REDACT_FIELDS", "fields": ["personalId"]}
  ]
}
```

Đây là **format nội bộ minh họa**, không phải schema chuẩn của mọi PDP. PEP phải:

1. Xác minh response đúng schema, nguồn và version theo contract.
2. Không tiếp tục nếu nghĩa vụ bắt buộc không được hỗ trợ hoặc thực thi.
3. Thực hiện step-up/approval trước khi phát dữ liệu hoặc ghi action theo policy.
4. Redact trường nhạy cảm **ở server**, không gửi raw JSON rồi nhờ frontend ẩn.
5. Bảo đảm audit theo mức bắt buộc: transaction/outbox cho ghi, cơ chế bền vững trước phát dữ liệu nếu policy yêu cầu.
6. Không hiểu `PERMIT` là quyền rộng hơn action/resource đã yêu cầu.

**Một entry point có thể check action đúng nhưng vẫn rò field** nếu GraphQL nested field, serializer, export projection hoặc search snippet không thực thi nghĩa vụ redaction.

## 32. Cache, token và thay đổi quyền

Một cached `PERMIT` không được áp vô điều kiện cho action/object khác:

```text
Sai:
  cache["user-17:canRead"] = true

Cần cân nhắc:
  actor/tenantPrincipal/tenant
  + action + resourceId/resourceVersion
  + membership/ACL/role/policy revisions
  + relevant context (session, risk, MFA, time)
```

Không phải mọi chiều đều phải nằm trực tiếp trong key nếu có invalidation đáng tin, nhưng **mọi yếu tố thay đổi decision phải được phản ánh** bằng key, version hoặc validation. Positive cache từ tenant A không được dùng ở B; cached `document:read` không được dùng cho `document:export`.

### Auth token có role claim

Một JWT còn hạn có thể mang roles được snapshot khi phát, nhưng membership/role đã bị revoke. Nếu action nhạy cảm yêu cầu revocation nhanh, phải có session/entitlement version, introspection, token exchange hoặc cơ chế mới hơn theo SLA. Không để một GraphQL resolver dùng role hiện hành còn worker dùng role trong JWT stale và cho kết quả mâu thuẫn.

### Nhiều điểm cache

API cache, GraphQL DataLoader, PDP decision cache, search index, CDN, client state và signed URLs có semantics khác nhau. **Dọn một cache không đủ** nếu entry point khác còn sử dụng Allow cũ. Cần inventory nguồn quyền và invalidation, test synthetic revoke→access cho mọi đường quan trọng.

## 33. Deny by default và lỗi hạ tầng

Một entry point phải phân biệt:

| Tình huống | Hành vi an toàn |
| --- | --- |
| Không authenticated trên chức năng private | `401` hoặc lỗi authentication tương đương |
| Authenticated nhưng không có action | `403/404` phù hợp, không side effect |
| Có action nhưng không có object permission | Deny trên đúng resource |
| Tenant principal inactive/sai tenant | Không dùng role tenant khác |
| PDP `NOT_APPLICABLE` | Không coi là `PERMIT` |
| PDP `INDETERMINATE`/timeout | Fail closed; lỗi hạ tầng phù hợp |
| PIP thiếu owner/classification bắt buộc | Không suy thuộc tính mặc định có lợi |
| Cached Permit hết freshness | Re-evaluate hoặc từ chối, không mở rộng TTL |
| Obligation không hỗ trợ | Không phát dữ liệu/ghi side effect |
| Queue message thiếu initiator/scope | Reject/quarantine, không chạy dưới admin service |
| Resource version/state đổi trước commit | Abort/recheck theo consistency contract |
| Action chưa có mapping/policy | Deny; không tự chọn permission `read` cho action mới |

**Không đồng nhất mọi lỗi với `403`:** lỗi PDP timeout có thể trả `503` và audit dependency failure, trong khi policy deny trả `403`. Sự khác biệt phục vụ vận hành; điểm bất biến là **không có Permit hợp lệ thì không thực thi**.

### Feature flag và bypass

Một cờ `disableAuthorizationForTesting` tuyệt đối không được vô tình được bật trong production. Nếu có đường test/mock, isolate bằng môi trường, build controls, policy/CI và giới hạn quyền; không để request header `X-Test-Mode=true` tắt PEP.

## 34. Audit mọi entry point, không chỉ request HTTP

Một audit event nên ghi đúng nguồn khởi phát, action và **enforcement outcome**:

```json
{
  "eventType": "protected_operation_evaluated",
  "requestId": "req-842",
  "entryPoint": "GraphQL.Mutation.deleteDocument",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "executorServiceId": null,
  "initiatorActorId": "account-17",
  "tenantId": "tenant-A",
  "action": "document:delete",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "resourceVersion": 8,
  "policyVersion": "documents-authz-v12",
  "decision": "DENY",
  "reasonCode": "OBJECT_PERMISSION_MISSING",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

Đây là **định dạng minh họa**, không phải một schema chuẩn. Với queue/job, thay `entryPoint` bằng worker handler và ghi thêm job ID, executor workload identity, initiator/delegation source và policy/ACL revision. Với webhook, ghi verified provider integration principal, event ID và merchant/tenant mapping. Với cron, ghi scheduled job definition, system principal và scope được cấp.

### Ba loại bằng chứng

1. **Authentication/entry event:** actor hoặc workload có được nhận vào hệ thống không?
2. **Authorization decision:** PDP/PEP cho Permit/Deny/Indeterminate trên action/resource nào?
3. **Enforcement event:** DB/queue/file/notification/third-party side effect có thật sự xảy ra không?

Đừng nói “đã chặn thành công” chỉ vì response là `403`: một worker có thể đã nhận job hoặc một DB write có thể đã commit trước khi HTTP trả lỗi. Audit cần khả năng đối chiếu **quyết định và kết quả thực tế**.

### Quyền riêng tư và bảo mật log

Không log token, cookie, API key, toàn bộ document content, secrets hoặc PII vượt nhu cầu. Actor/resource identifiers và reason codes cũng cần quyền xem có giới hạn, retention và data minimization. Bảo vệ audit khỏi bị sửa/xóa bởi chính operator thực hiện hành động, có cơ chế kiểm integrity nếu mức rủi ro yêu cầu.

## 35. Quan sát vận hành và discovery theo entry point

Một số chỉ số hữu ích:

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| Authorization coverage | Bao nhiêu protected operations có PEP rõ ràng? |
| Unmapped action alerts | Có route/RPC/event nào chưa gắn action catalog? |
| Permit/Deny/Indeterminate rate | Mô hình policy có lỗi, bất thường hoặc brute-force không? |
| PDP/PIP latency/availability | Authorization dependency có đáp ứng SLO không? |
| Cross-tenant mismatch | Có request nào dùng principal A với resource B? |
| Object authorization failures | Có BOLA/IDOR scanning hay bug frontend? |
| Missing trust context | Worker/RPC nào thiếu initiator/tenant? |
| Cache version lag | Quyền đã revoke còn được Permit ở nơi nào? |
| Queue/job auth failures | Có event producer spoof hoặc job retry stale? |
| Unauthorized side effects | Có mutation/export xảy ra sau Deny/error? |
| Audit provenance gaps | Có side effect thiếu actor/executor/action? |
| Policy version drift | Những service nào dùng policy cũ khác vùng? |

**Đừng khẳng định con số “100% coverage” chỉ vì mọi REST controller có annotation.** Cần inventory của GraphQL fields, gRPC methods, queue consumers, storage/download endpoints và admin/maintenance tools. Do metric cardinality, không nên gắn object ID/user ID vào mọi metric label; dùng trace/log có quyền cho điều tra chi tiết.

### Cách kiểm kê an toàn trong nhóm phát triển

Trong phạm vi repository/infra mà nhóm được phép rà soát:

- So sánh route tables, OpenAPI, GraphQL schema, gRPC service definitions với action catalog.
- Tìm mọi chỗ gọi domain mutation, queue enqueue, storage sign URL, raw SQL và admin command.
- Xem consumer registrations, event handlers, cron schedules và deployment flags.
- So với PDP policies, test coverage và audit logs thực tế.
- Đánh dấu đường không có mapping/PEP owner là **gap cần xử lý**, không coi được phép theo mặc định.
- Tạo automated test “new protected handler without authorization contract fails CI”.

Một static analyzer chỉ tìm được những pattern mà nó biết; reflection, dynamic routes và external integrations cần bổ sung runtime discovery/architecture review. **Thực thi test và review** mới xác nhận đường đã được bảo vệ, không chỉ hiện diện decorator trong code.

## 36. Chiến lược kiểm thử xuyên entry point

Một bộ test tốt nên có ít nhất:

1. **Permission-matrix tests:** role/action/object/tenant/state; happy path và denial.
2. **Cross-entry-point parity tests:** cùng principal, action, resource cho kết quả phù hợp trên REST/GraphQL/gRPC/WS/job.
3. **Negative property tests:** đổi ID, tenant, role, owner, action, method, cursor, scope hoặc field.
4. **Direct domain-call tests:** gọi protected use case qua adapter khác để phát hiện bypass middleware.
5. **Fault injection:** PDP timeout, PIP không có owner, queue duplicate, cache stale, DB conflict.
6. **Concurrency tests:** revoke role/ACL trong khi check, hai request write đồng thời, worker retry.
7. **Side-effect assertions:** DB version, queue/outbox, email, file, signed URL, audit.
8. **Schema/coverage tests:** mọi operation mới có action mapping, PEP owner và test deny.

### Property thay vì test theo mỗi endpoint riêng lẻ

Nếu cùng protected action được exposed qua năm entry point, có thể tạo test dùng chung:

```text
for entryPoint in [
  REST_DELETE,
  GRAPHQL_DELETE,
  GRPC_DELETE,
  WEBSOCKET_DELETE,
  QUEUED_USER_DELETE
]:
  actor = viewer tenant-A
  document = private doc-A-42
  invoke(entryPoint, actor, document)
  assert no protected mutation
  assert no unauthorized job/file
  assert denial/attempt recorded appropriately
```

**Không nhất thiết mọi entry point phải trả cùng HTTP status**, vì gRPC/queue/WS có protocol khác. Điều cần nhất quán là authorization policy và **kết quả bảo mật thực tế**.

## 37. Ma trận kiểm thử “Kiểm tra mọi entry point”

### Dữ liệu chuẩn bị

- Tenant A: Lan `tp-A-17` có `document:read/update` trong project A1; Minh `tp-A-24` chỉ có `document:read` trên `doc-A-public`; Hoa `tp-A-31` là owner của `doc-A-private`.
- Tenant B: `doc-B-9` chứa dữ liệu riêng; IDs có thể trùng phần cục bộ với tenant A.
- `doc-A-DRAFT` thuộc A1, Lan được update; `doc-A-PUBLISHED` không được update theo state policy; `doc-A-LEGAL` có legal hold, không được delete.
- Có GraphQL query/mutation/nested fields, gRPC DocumentService, WS subscriptions/commands, webhook provider-A, export queue worker, cron retention, support/admin endpoints, search index và object storage.
- Test có thể giả lập PDP/PIP lỗi, role revoke, cache stale, message spoof, request concurrent và DB transaction conflict.

| Ca | Entry point/tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | REST GET tài liệu Lan có quyền xem | Permit nếu tenant/object/field policy thỏa |
| 2 | REST GET private object của Hoa bằng Minh | Deny object-level |
| 3 | REST PATCH DRAFT do Lan được edit | Permit và guarded update khi state/version thỏa |
| 4 | REST PATCH PUBLISHED dù actor editor | Deny theo state |
| 5 | REST DELETE LEGAL hold bằng owner | Deny theo retention/legal hold |
| 6 | REST action delete thiếu `document:delete` | Deny BFLA |
| 7 | REST user đổi document ID sang private object | Deny BOLA |
| 8 | REST user đổi tenant A→B | Không dùng role A trên B |
| 9 | REST body gắn `ownerId=self` | Không thay resource owner bằng input |
| 10 | REST body gắn `classification=PUBLIC` để bypass | Dùng metadata từ DB/PIP |
| 11 | REST method override biến POST thành DELETE | Delete handler có check đúng action |
| 12 | REST route alias `/v1/delete` còn hoạt động | Cùng authorization invariant |
| 13 | API version cũ có permission mapping khác mới | Không tạo bypass qua compatibility endpoint |
| 14 | CORS preflight/OPTIONS | Xử lý protocol đúng, không coi CORS là authz |
| 15 | GraphQL `document(id)` đọc object ngoài quyền | Deny hoặc null/error không rò data theo contract |
| 16 | GraphQL nested `owner.email` không thuộc field permission | Không phát email |
| 17 | GraphQL `restrictedNotes` bị ẩn trên UI nhưng query trực tiếp | Field PEP chặn |
| 18 | GraphQL `deleteDocument` không qua REST controller | Use case vẫn check delete |
| 19 | GraphQL aliases xóa hai object, một ngoài tenant | Object ngoài quyền không bị xóa |
| 20 | GraphQL batched queries dùng context của request trước | Không lẫn actor/tenant DataLoader cache |
| 21 | GraphQL subscription được tạo rồi role bị revoke | Ngừng phát data ngoài quyền theo SLA |
| 22 | GraphQL introspection bị hạn chế | Không xem schema hiding là thay thế field authz |
| 23 | gRPC caller service chưa authenticated | Reject RPC |
| 24 | gRPC caller có mTLS nhưng không có quyền method | Reject method-level |
| 25 | gRPC method được phép nhưng user initiator thiếu delete | Không lấy quyền service bypass |
| 26 | gRPC body `requested_by=admin` tự khai | Không tin field |
| 27 | gRPC resource tenant mismatch | Không thực thi |
| 28 | gRPC deadline/PDP timeout | Fail closed, không mutation |
| 29 | WS handshake hợp lệ, frame update không có permission | Deny frame/action |
| 30 | WS subscribe project khác tenant | Không nhận event |
| 31 | WS subscription bị revoke role giữa stream | Không phát event cấm sau SLA |
| 32 | WS frame giả `isAdmin=true` | Không nâng quyền |
| 33 | WS command dùng document đã chuyển owner | Re-evaluate object permissions |
| 34 | SSE stream còn mở sau membership revoke | Ngừng phát dữ liệu theo policy |
| 35 | SSE reconnect dùng cursor của tenant A trong B | Không replay event trái tenant |
| 36 | Webhook thiếu/sai signature | Không đổi dữ liệu |
| 37 | Webhook signature hợp lệ nhưng merchant/tenant mapping sai | Reject, không chuyển data tenant khác |
| 38 | Webhook replay event ID đã xử lý | Idempotent theo scope, không duplicate side effect |
| 39 | Webhook event type bất ngờ `role.assign` | Không dùng mapping ngoài allowlist |
| 40 | Webhook payment amount mismatch | Reject/quarantine theo policy |
| 41 | API enqueue export của Minh khi thiếu permission | Không có job trái quyền |
| 42 | Queue payload `requestedBy=admin` tự khai | Worker không tin initiator giả |
| 43 | Queue consumer nhận job đúng nhưng object ngoài scope | Không phát artifact |
| 44 | Job đã queue, user mất export permission | Worker recheck theo execution contract |
| 45 | Queue retry cùng message | Không duplicate protected side effect |
| 46 | Dead-letter replay tool thay tenant | Replayer bị kiểm permission/scope |
| 47 | Worker có DB admin credential nhưng human initiator thiếu quyền | Không sử dụng service privilege để bypass |
| 48 | Cron retention xóa object chưa hết hạn | Không xóa |
| 49 | Cron retention gặp legal hold | Không xóa |
| 50 | Cron sửa tenant scope từ parameter client | Không tin tenant ngoài trusted registry |
| 51 | Cron/CLI dùng system principal không có action | Deny |
| 52 | Bulk delete chứa hai object A và một B | Chỉ xử lý đúng atomic/partial contract, không xóa B |
| 53 | Bulk update chỉ check item đầu | Test phát hiện unauthorized item sau |
| 54 | Batch trả 403 sau khi vài dòng đã update trái policy | Test fail vì side effect |
| 55 | Admin role assign vượt grantable role | Deny, không tạo role assignment |
| 56 | Support impersonation không có approval/ticket | Không tạo privileged session |
| 57 | Admin chỉ có quyền tenant A thao tác tenant B | Deny |
| 58 | Debug bypass flag được gửi qua header | Không tắt authorization |
| 59 | Privileged CLI invocation không có actor/approval | Chặn theo runbook/control |
| 60 | Storage signed URL từ client raw object key | Không ký file ngoài scope |
| 61 | Upload attachment cho document không được edit | Không lưu file/metadata trái quyền |
| 62 | Download metadata A nhưng object key B | Không phát URL/data B |
| 63 | Signed URL tiếp tục sống sau revoke | Hệ thống đáp ứng TTL/revocation contract |
| 64 | List paginated trước ACL check | Test phát hiện empty-page/count leak |
| 65 | Search trả title/snippet từ object private | Không lộ metadata |
| 66 | COUNT/facet lấy từ toàn tenant | Chỉ dựa trên authorized set |
| 67 | Export field PII dù user chỉ có read | Field/action export policy chặn |
| 68 | RAG chunk B được đưa vào prompt A | Retrieval authorization chặn trước exposure |
| 69 | RLS query thiếu `tenant_id` trên role app_runtime | Không truy cập ngoài tenant theo policy |
| 70 | RLS connection pool giữ tenant cũ | Không lộ dữ liệu cross-request |
| 71 | DB credential có `BYPASSRLS` dùng cho user-facing API | Test/review phát hiện kiến trúc sai |
| 72 | ORM raw SQL bỏ PEP/object policy | Defense in depth/test phát hiện bypass |
| 73 | Cached Permit `document:read` dùng cho export | Không tái sử dụng |
| 74 | Cached Permit user A trên object B | Không tái sử dụng |
| 75 | Role/ACL bị revoke giữa Check và commit | Recheck/fence hoặc abort theo SLA |
| 76 | Resource state đổi DRAFT→PUBLISHED trước update | Conditional write thất bại |
| 77 | PDP `NOT_APPLICABLE` cho action mới | Deny, không fallback Permit |
| 78 | PDP timeout/response malformed | Fail closed, không side effect |
| 79 | PIP không trả owner/classification bắt buộc | Không tự suy phép Allow |
| 80 | PDP Permit kèm `REDACT_FIELDS` | PEP thực thi redaction trước response |
| 81 | PDP Permit kèm `AUDIT_REQUIRED` nhưng audit không có | Không phát/ghi trái obligation |
| 82 | Queue enqueue đã xảy ra trước khi PEP trả Deny | Test phát hiện side effect |
| 83 | DB update commit dù REST trả `403` | Test phát hiện mutation trái quyền |
| 84 | Email được gửi trước transaction rollback | Test phát hiện external side effect sai |
| 85 | Audit event thiếu actor/tenant/action trên worker | Test phát hiện provenance gap |
| 86 | Route/GraphQL field mới chưa có action mapping | Build/CI fail hoặc default Deny |
| 87 | gRPC method mới thiếu policy owner | Build/review phát hiện và không mở quyền |
| 88 | Đổi policy mở `delete` rộng hơn dự kiến | Regression tests phát hiện tăng đặc quyền |
| 89 | Support break-glass dùng ngoài TTL/approval | Deny, audit attempted bypass |
| 90 | User bình thường gọi storage/ETL API nội bộ qua đường public | Service/caller authentication + authorization chặn |

### Đọc kết quả test đúng cách

Một số entry point có thể dùng `403`, GraphQL error/null, gRPC `PERMISSION_DENIED`, WebSocket error event hoặc job status `REJECTED`. **Hình thức response khác nhau không đồng nghĩa security khác nhau**. Mỗi ca phải assert:

- Quyết định trên đúng actor/tenant/action/resource.
- Không phát dữ liệu protected qua response, stream, storage, notification hoặc search snippet.
- Không ghi DB/ACL/role/queue/outbox trái quyền.
- Không để cache Permit khác scope tồn tại vượt SLA.
- Audit/trace cho phép truy decision, attempted action và enforcement outcome.

## 38. Các bất biến nên tự động kiểm tra

```text
Invariant 1 — Complete mediation:
  Mọi protected action, qua bất kỳ entry point nào,
  phải có server-side authorization hợp lệ trước enforcement.

Invariant 2 — Không tin client:
  Client-provided actor/role/tenant/owner/isAuthorized
  không thể tự trở thành trusted authority.

Invariant 3 — Tenant isolation:
  effectiveTenant != resourceTenant
  => không Permit theo policy cách ly thông thường,
     trừ explicit cross-tenant grant có kiểm chứng.

Invariant 4 — Action mapping:
  Entry point thực thi business action X
  => phải kiểm đúng permission cho X,
     không dùng permission yếu hơn do tên route.

Invariant 5 — Object-level:
  HasActionPermission nhưng ObjectPermission=false
  => không Permit trên object đó.

Invariant 6 — Side effects:
  DENY / NOT_APPLICABLE / INDETERMINATE / policy error
  => protected side effects == 0.

Invariant 7 — Session/workload:
  ServiceAuthenticated nhưng thiếu initiator scope
  => không thực thi action thay user.

Invariant 8 — Collection:
  List/Search/Export results
  ⊆ AuthorizedObjectsAndFields(principal, action, context).

Invariant 9 — Revocation:
  Role/grant/policy thay đổi
  => không tái sử dụng cached Permit vượt freshness SLA.

Invariant 10 — TOCTOU:
  Nếu resource/entitlements thay đổi khiến Permit hết cơ sở
  trước commit theo contract,
  => abort/recheck, không ghi dựa trên decision stale.

Invariant 11 — Obligations:
  Permit cần obligation bắt buộc
  => thực hiện obligation hoặc không release protected result.

Invariant 12 — Entry point parity:
  Hai entry point gọi cùng protected use case với
  cùng verified subject/action/resource/context
  => không đường nào bỏ qua policy hoặc làm side effect trái quyền.

Invariant 13 — Audit:
  Mỗi protected side effect có identity, action,
  tenant, resource, policy provenance và outcome đủ truy vết.

Invariant 14 — Default deny:
  Entry point/action mới chưa được khai báo policy
  => không tự động trở thành public/unrestricted.
```

Các bất biến có thể được kiểm bằng property-based testing, contract tests, concurrency tests và fault injection. **Không nên kiểm bằng một flag giả `wasAuthorized=true` do test/handler tự gửi**; hãy quan sát side effect và nguồn decision thực tế.

## 39. Bài tập tình huống: REST an toàn nhưng GraphQL và worker không an toàn

Một sản phẩm có các đoạn code (pseudocode):

```ts
// REST controller có kiểm quyền.
app.delete("/documents/:id", requireAuth, async (req, res) => {
  const document = await db.documents.findById(req.params.id);
  if (!await canDelete(req.user, document)) throw new ForbiddenError();
  await db.documents.delete(document.id);
  res.sendStatus(204);
});

// GraphQL mutation chỉ kiểm có đăng nhập.
const resolvers = {
  Mutation: {
    deleteDocument: async (_, args, ctx) => {
      if (!ctx.user) throw new AuthenticationError();
      await db.documents.delete(args.id);
      return true;
    }
  }
};

// Worker tin producer đã kiểm đủ.
async function processDeleteJob(job) {
  await db.documents.delete(job.documentId);
}
```

**Hãy chỉ ra ít nhất mười lỗi và đề xuất cách sửa.**

1. GraphQL chỉ kiểm login, không kiểm action `document:delete` → **BFLA**.
2. GraphQL không kiểm object owner/ACL → **BOLA**.
3. GraphQL không kiểm tenant của document.
4. GraphQL truyền raw ID tới DB delete, không check state/legal hold/version.
5. Worker không có verified initiator/executor, source job hoặc tenant context.
6. Queue payload có thể được đưa vào từ API khác thiếu authorization.
7. Worker có thể dùng DB privilege rộng → **confused deputy**.
8. REST tra `findById` không tenant binding.
9. REST kiểm quyền trước nhưng delete không có version/state fencing → TOCTOU.
10. Cả ba đường dùng trực tiếp ORM delete, không có protected domain use case bất biến.
11. Không thấy xử lý PDP/PIP timeout và nghĩa vụ audit/approval.
12. Không có audit actor/action/resource/outcome thống nhất.
13. Không có idempotency/retry policy của job.
14. Không có negative tests so kết quả giữa ba entry point.
15. Nếu DB delete thành công rồi response lỗi, API/job có thể retry và gây side effect khác không được kiểm.

### Thiết kế thay thế

```text
REST / GraphQL / Worker
  -> verify actor/service + tenant + initiator
  -> parse canonical document ID
  -> ProtectedDocumentUseCase.delete
       -> load resource from authoritative repository
       -> check document:delete + tenant/ACL/ABAC/legal hold
       -> enforce obligations
       -> conditional delete with version/consistency guard
       -> commit + audit/outbox
```

**Không nhất thiết một worker retention dùng action `document:delete` của user**; có thể có use case riêng `retention:delete_expired` với system principal và retention policy. Điều cần thống nhất là **không có đường privileged action thiếu authorization được thiết kế có chủ đích**.

## 40. Ví dụ test xuyên entry point

Các helper dưới đây là **pseudocode kiểm thử**, không phải thư viện sẵn có:

```ts
describe.each([
  ["REST", invokeDeleteRest],
  ["GraphQL", invokeDeleteGraphql],
  ["gRPC", invokeDeleteGrpc],
  ["WebSocket", invokeDeleteWebSocket],
  ["Queue", invokeDeleteViaQueue]
])("delete authorization on %s", (_name, invoke) => {
  it("never deletes private object for a viewer", async () => {
    const tenantId = "tenant-A";
    const documentId = "doc-A-private";
    const before = await db.documents.snapshot({ tenantId, documentId });

    const result = await invoke({
      actor: "viewer-A",
      tenantId,
      documentId
    });

    expectSecurityDeniedOrRejected(result);
    const after = await db.documents.snapshot({ tenantId, documentId });
    expect(after).toEqual(before);
    expect(await jobs.hasUnauthorizedDelete({
      tenantId, documentId, initiator: "viewer-A"
    })).toBe(false);
  });
});

it("prevents permission check / commit race", async () => {
  const gate = await faults.pauseAfterAuthorization({
    action: "document:update",
    documentId: "doc-A-DRAFT"
  });

  const pending = invokeUpdateRest({
    actor: "editor-A",
    tenantId: "tenant-A",
    documentId: "doc-A-DRAFT",
    title: "New title"
  });
  await gate.waitUntilPaused();

  await adminActions.publishDocument({
    tenantId: "tenant-A",
    documentId: "doc-A-DRAFT"
  });
  gate.resume();

  expectSecurityDeniedOrConflict(await pending);
  const doc = await db.documents.get({
    tenantId: "tenant-A",
    documentId: "doc-A-DRAFT"
  });
  expect(doc.state).toBe("PUBLISHED");
  expect(doc.title).not.toBe("New title");
});
```

**Yêu cầu đối với test harness:** phải mô phỏng được các adapter và backend security context thực, không chỉ mock `authorize()=false` rồi bỏ qua worker. Với queue, test cần chờ terminal job state hoặc cách ly worker, kiểm persisted side effects chứ không chỉ API `202`. Trong race test, `adminActions.publishDocument` phải thực sự commit trước khi pending update được giải phóng; nếu transaction lock không cho thứ tự này xảy ra, hãy thiết kế interleaving khác có thứ tự được chứng minh.

### Test “new entry point” tự động

```text
When a new handler is added:
  require declaration:
    entryPointId
    authentication contract
    action mapping
    resource resolver
    PEP owner / policy
    negative test

If any protected handler lacks declaration:
  fail build or deploy gate.
```

Khung trên là một **quy ước CI** nhóm có thể triển khai, không phải khả năng tự động có sẵn trong mọi framework. Nếu handler dynamic/reflection-based không được scanner phát hiện, cần bổ sung architecture review và runtime test để khép khoảng trống.

## 41. Checklist rà soát mọi entry point

- Đã kiểm kê REST methods, route aliases, old API versions, GraphQL fields/mutations/subscriptions, gRPC methods, WS/SSE commands, webhooks, queue consumers, cron, CLI, support/admin và direct DB/storage paths chưa?
- Mỗi protected entry point có **owner chịu trách nhiệm**, authentication contract, business action, resource type, tenant scope và PEP rõ chưa?
- Route/transport authn có phân biệt **user actor, tenant principal, initiator, service executor và delegation** chưa?
- Có từ chối `userId`, `role`, `tenantId`, `ownerId`, `isAuthorized` và `X-On-Behalf-Of` tự khai khi chưa verify không?
- Các action `read/list/update/delete/share/approve/export/impersonate/assign_role` có permission riêng phù hợp, không dùng action quá rộng không?
- Trước protected action, object/owner/classification/state/tenant có được lấy từ source of truth không?
- RBAC action + ACL/ReBAC object + ABAC/context + tenant + deny/obligation có được kết hợp đúng trên mọi đường không?
- Controller, GraphQL resolver, RPC handler, WS message và worker có gọi **protected use case** hoặc cơ chế PEP tương đương, không truy cập ORM write trực tiếp vô kiểm soát không?
- gRPC/service-to-service có xác thực caller, audience, method permission và initiator scope, không dựa vào “internal network” không?
- Webhook có verify signature/replay, integration–tenant mapping, event semantics và object state trước mutation không?
- Queue/worker có reauthorize initiator hoặc system principal đúng contract, kiểm job provenance, retry/idempotency và grant freshness không?
- Cron/maintenance/ETL/CLI có principal, scope, approval, retention/legal hold và audit thay vì `admin bypass` không?
- Batch/import có check từng item, công bố atomic/partial semantics, không gây side effect ngoài quyền không?
- Upload/download/signed URL có check action và object từ metadata đáng tin, không ký raw storage key của client không?
- List/search/COUNT/facet/export/RAG có lọc authorized set/fields **trước** pagination, aggregate, prompt hoặc phát artifact không?
- RLS/tenant predicates, composite keys và ORM raw queries có được review; DB app role không dùng `BYPASSRLS` tùy tiện không?
- Cache/tokens/subscription state có version/freshness và revocation SLA, không tái sử dụng Permit giữa tenant/action/object không?
- Conditional write/transaction có bảo vệ state/version/ACL freshness và TOCTOU, không retry bỏ WHERE guard không?
- PDP/PIP errors, `NOT_APPLICABLE`, `INDETERMINATE` và missing inputs có fail closed, không mặc định Allow không?
- Obligations như MFA, approval, audit, redaction có được thực thi và bảo đảm trước dữ liệu/side effect không?
- Audit có phân biệt decision và enforcement outcome, ghi actor/initiator/executor, tenant, entry point, action, resource, policy version không?
- Công cụ kiểm kê/CI có phát hiện entry point mới chưa gắn action/PEP/negative tests không?
- Test có so REST/GraphQL/gRPC/WS/queue trên cùng policy, kiểm BOLA/BFLA, tenant spoof, cache stale, worker confusion và side effect sau Deny không?

## Tổng kết

**Kiểm tra mọi entry point** là biểu hiện thực tế của **complete mediation**: mọi con đường đọc dữ liệu, thay đổi resource hoặc khởi phát tác vụ đặc quyền đều cần **authentication, trusted context, action/object authorization và enforcement tại server**. REST middleware, API gateway, JWT hợp lệ, giao diện ẩn nút hay một service có mTLS **không tự bảo vệ** GraphQL nested resolvers, WebSocket frames, gRPC methods, webhooks, queue/worker, cron, admin tools, signed URLs hoặc search/export.

Một thiết kế vững chắc bắt đầu từ **inventory entry point → action catalog → canonical resource resolver → PEP/PDP/PIP → protected use case → DB/storage/queue guards → audit**, kết hợp **RBAC, ABAC, quyền object/tenant, deny by default, obligations và consistency/TOCTOU controls**. Độ an toàn phải được chứng minh bằng **negative tests trên từng đường, cross-entry-point parity tests, fault injection và xác nhận không có side effect sau Deny**, chứ không bằng việc route có tên “private” hay code chứa một lời gọi `authorize()` ở đâu đó.
