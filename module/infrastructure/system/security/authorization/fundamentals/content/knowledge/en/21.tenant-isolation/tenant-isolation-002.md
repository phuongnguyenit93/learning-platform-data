# Tenant context: xác định và duy trì ngữ cảnh tenant đáng tin cậy

Một nhân viên tên Lan có tài khoản đăng nhập chung cho hai tổ chức: ở tenant A, Lan là `editor`; ở tenant B, Lan chỉ có quyền `viewer`. Khi Lan gọi API sửa tài liệu thuộc tenant B, backend không được lấy role `editor` ở tenant A để cấp quyền. Nếu ứng dụng chỉ nhìn vào trường `tenantId` do trình duyệt gửi rồi coi đó là tenant đã được xác thực, kẻ tấn công có thể thay giá trị này để thăm dò hoặc thao tác dữ liệu của tổ chức khác.

**Tenant context** là tập thông tin đã được kiểm chứng mô tả **request đang được xử lý thay mặt principal nào, trong phạm vi tenant nào, để thực hiện action gì trên resource nào**. Nó khác một biến `tenantId` tự do trong header hoặc URL. Tenant context đáng tin cần được tạo ở ranh giới server, ràng buộc với identity và membership hiện hành, rồi được truyền nhất quán qua mọi điểm kiểm tra quyền và truy cập dữ liệu.

Bài thuộc chương **Tenant isolation** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung sử dụng nền tảng **subject – action – resource – context**, phân biệt authentication với authorization, kết hợp RBAC/ABAC và quyền object, thực thi tại server, quản lý policy, audit và kiểm thử lỗ hổng truy cập chéo tenant.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **requested tenant**, **authenticated identity**, **tenant principal**, **effective tenant**, **resource tenant** và **trusted tenant context**.
- Giải thích vì sao tenant ở URL, subdomain, header, token claim hoặc session **không tự động chứng minh quyền truy cập**.
- Thiết kế quy trình xác định tenant context từ identity đã xác thực, membership active và chính sách chọn tenant.
- Biểu diễn tenant context trong code như một đối tượng đã validate, bất biến trong request thay vì một chuỗi dễ bị ghi đè.
- Kiểm tra đồng thời **subject/action/resource/context**, không dùng “tenant đúng” thay thế permission và ACL trên từng object.
- Truyền tenant context đúng qua REST, GraphQL, RPC, message/queue, job nền, PostgreSQL/RLS, cache, search, object storage và audit.
- Phát hiện và xử lý tenant confusion, cross-tenant BOLA/IDOR, confused deputy, context leakage, stale membership, TOCTOU và lỗi fail-open.
- Thiết kế kiểm thử âm tính, thuộc tính bất biến, quan sát vận hành và quy trình rà soát tenant isolation.

## 2. Các khái niệm dễ bị nhầm

| Khái niệm | Ví dụ | Điều nó chứng minh hoặc biểu thị |
| --- | --- | --- |
| **Identity đã xác thực** | `issuer-1/sub-17` | Ai đang sử dụng credential đã được xác minh |
| **Account nội bộ** | `account-17` | Bản ghi user được ánh xạ từ identity |
| **Requested tenant** | `tenant-B` trong URL | Client muốn thao tác trong tenant B |
| **Tenant principal** | `tp-B-17` | Tư cách của account-17 trong tenant B, kèm membership/role/grants |
| **Effective tenant** | `tenant-B` sau validation | Phạm vi tenant server đã chấp nhận cho request này |
| **Resource tenant** | `document.tenant_id=tenant-B` từ DB | Tổ chức sở hữu object cụ thể |
| **Tenant context** | `{actor, principal, tenant, provenance, version}` | Ngữ cảnh đã được server xác minh để dùng downstream |
| **Authorization decision** | `PERMIT` cho `document:read` trên D42 | Kết quả policy cho đúng subject, action và resource |

Ví dụ Lan cùng một account nhưng có hai tenant principals:

```text
account: account-17 (Lan)
identity: issuer-idp-1 / subject-17

tenant-A:
  tenantPrincipal = tp-A-17
  membership = ACTIVE
  roles = [editor]

tenant-B:
  tenantPrincipal = tp-B-17
  membership = ACTIVE
  roles = [viewer]
```

Khi request vào B, chỉ các role và grant phù hợp với **`tp-B-17`** được xem xét. Không tạo một tập `roles=["editor","viewer"]` chung cho account rồi dùng ở mọi tenant.

### Tenant context không phải authorization decision

Một context đúng có thể nói “Lan là member active của tenant B”. Nhưng Lan vẫn có thể **không được** xóa `doc-B-9` vì role `viewer` không có `document:delete`. Hai câu hỏi tách biệt:

1. **Tenant resolution:** Ai đang hành động, trong tenant được phép nào?
2. **Action/object authorization:** Principal đó có quyền thực hiện action trên object cụ thể, trong điều kiện hiện hành không?

## 3. Tenant context trong mô hình subject – action – resource – context

```text
subject:
  actorId = account-17
  tenantPrincipalId = tp-B-17
  membership = ACTIVE
  tenantScopedRoles = [viewer]

action:
  document:read

resource:
  id = doc-B-9
  type = document
  tenantId = tenant-B
  ownerPrincipalId = tp-B-24
  classification = INTERNAL

context:
  effectiveTenantId = tenant-B
  authenticationStrength = password+mfa
  policyVersion = tenant-policy-v12
  requestId = req-731
```

Một policy minh họa:

```text
PERMIT document:read chỉ khi:
  actor identity được xác thực;
  tenant principal active trong tenant-B;
  effectiveTenantId == resource.tenantId;
  principal có permission document:read ở B;
  principal có quan hệ owner/ACL/visibility hợp lệ trên doc-B-9;
  classification và context đều thỏa;
  không có blocking deny/obligation chưa thực hiện.
```

**Bình đẳng tenant là điều kiện cần trong mô hình cách ly thông thường, không phải điều kiện đủ.** Việc một tài liệu nằm cùng tenant không tự khiến mọi member được đọc tài liệu private.

## 4. Những nơi client có thể đề nghị tenant

Nhiều ứng dụng nhận tenant ở nhiều vị trí:

| Vị trí | Ví dụ | Cách xử lý đúng |
| --- | --- | --- |
| URL path | `/tenants/tenant-B/documents` | Chỉ là **requested tenant**, phải kiểm membership |
| Subdomain | `tenant-b.example.test` | Tra domain–tenant mapping được quản trị, rồi kiểm principal |
| Header | `X-Tenant-ID: tenant-B` | Không tin header do client tự viết |
| Request body | `{"tenantId":"tenant-B"}` | Dùng như tham số nghiệp vụ nếu được phép, không làm bằng chứng quyền |
| Session tenant selection | `activeTenant=tenant-B` | Phải kiểm membership khi chọn/chuyển và theo SLA trên request sau |
| Access token claim | `tenant_id=tenant-B` | Xác minh chữ ký, issuer/audience, scope, freshness, semantics và quyền liên quan |
| Internal service metadata | `tenant-context: ...` | Chỉ chấp nhận qua kênh caller được xác thực và có quyền chuyển tiếp |
| Resource record | `doc.tenant_id=tenant-B` | Nguồn có thẩm quyền cho tenant của object; không do caller chọn |

Đặc biệt, một JWT có chữ ký hợp lệ có thể chứa `tenant_id`, nhưng claim đó **không tự chứng minh membership vẫn active** hoặc actor có quyền trên object. Một số hệ thống coi token là snapshot quyền trong hạn sử dụng; nếu vậy cần quy định rõ thời gian hiệu lực thu hồi và cơ chế hạn chế token cũ.

### Xung đột tenant giữa các nguồn

```http
GET /api/tenants/tenant-B/documents/doc-B-9
Authorization: Bearer <signed-token-associated-with-tenant-A>
X-Tenant-ID: tenant-C
```

Không được lấy tenant tùy ý theo thứ tự “header ưu tiên hơn token” mà không có contract. Server phải định nghĩa rõ **nguồn nào là requested tenant**, các nguồn nào chỉ mô tả identity/scope, trường hợp nào được tenant switching và khi nào phải từ chối vì mâu thuẫn.

## 5. Tenant resolution: quy trình hình thành context tin cậy

```mermaid
flowchart TD
    A["HTTP/RPC request"] --> B["Authentication: kiểm credential, issuer, audience"]
    B --> C["Ánh xạ identity thành account/actor"]
    C --> D["Parse requested tenant theo route/domain contract"]
    D --> E["Tra tenant active từ authoritative store"]
    E --> F["Tra tenant principal + membership hiện hành"]
    F --> G{"Actor thuộc tenant được yêu cầu?"}
    G -- "Không" --> X["Deny/NotFound, không side effect"]
    G -- "Có" --> H["Tạo TrustedTenantContext bất biến"]
    H --> I["Load resource đúng tenant"]
    I --> J["PEP/PDP: action + object + context"]
    J --> K{"Permit hợp lệ?"}
    K -- "Không/lỗi" --> X
    K -- "Có" --> L["Thực thi có điều kiện + audit"]
```

Trình tự có thể thay đổi nếu route chỉ mang object ID và phải tra tenant của object từ locator an toàn. Nhưng hệ thống vẫn phải **chứng minh actor có quyền trong tenant đó trước khi phát dữ liệu** và không dùng một giá trị tenant do client giả làm dữ kiện đáng tin.

### Các bước với một request thông thường

1. **Authentication:** xác minh credential/session/token đúng issuer, audience, thời hạn và trạng thái theo hợp đồng.
2. **Identity mapping:** liên kết `(issuer, subject)` đã kiểm chứng với account/principal nội bộ; không dùng email chưa kiểm tra như khóa định danh duy nhất.
3. **Tenant intent:** parse tenant do client yêu cầu theo route/domain hoặc context được thiết kế.
4. **Tenant lookup:** xác nhận tenant tồn tại, trạng thái phù hợp; không trả metadata ngoài quyền.
5. **Membership/tenant principal:** tìm principal active của actor trong tenant; kiểm quyền chọn tenant, trạng thái account và membership.
6. **Context construction:** tạo object context chỉ server có thể sinh sau các bước trên.
7. **Resource authorization:** tải object tenant-scoped, hỏi PDP/PEP đúng action/resource/context.
8. **Enforcement:** kiểm các điều kiện state/version, obligation và side effect tại server.

### Chọn tenant mặc định: không suy từ role cao nhất

Nếu actor thuộc nhiều tenant, ứng dụng có thể nhớ tenant đang được chọn trong session; hoặc yêu cầu caller chỉ định tenant trong URL. **Không được tự chọn tenant “gần nhất” theo cache nếu request có tenant khác**, và không lấy tenant có role admin để dùng cho mọi endpoint. Nếu tenant không rõ và không có contract tenant mặc định đáng tin, hãy yêu cầu chọn tenant hoặc từ chối request; không fallback vào tenant toàn hệ thống.

## 6. Thiết kế đối tượng TenantContext đáng tin

Một cách giảm lỗi lập trình là **tách requested tenant string khỏi trusted context**, chỉ constructor/tenant resolver được phép tạo context đã validate.

```ts
// TypeScript minh họa: brand giúp phát hiện nhầm kiểu khi compile,
// nhưng không phải cơ chế bảo mật runtime.
declare const trustedContextBrand: unique symbol;

type TrustedTenantContext = Readonly<{
  actorId: string;
  tenantId: string;
  tenantPrincipalId: string;
  membershipVersion: number;
  identityIssuer: string;
  authnSessionId: string;
  requestId: string;
  [trustedContextBrand]: true;
}>;

type RequestedTenant = {
  requestedTenantId: string;
};

// Chỉ gọi sau khi authentication và membership đã được xác minh.
async function resolveTrustedTenantContext(
  actor: VerifiedActor,
  requested: RequestedTenant,
  requestId: string
): Promise<TrustedTenantContext> {
  const tenantId = parseTenantId(requested.requestedTenantId);
  const membership = await membershipStore.findActiveForActor({
    actorId: actor.id,
    tenantId
  });
  if (!membership) throw new ForbiddenError();

  return Object.freeze({
    actorId: actor.id,
    tenantId,
    tenantPrincipalId: membership.principalId,
    membershipVersion: membership.version,
    identityIssuer: actor.issuer,
    authnSessionId: actor.sessionId,
    requestId,
    [trustedContextBrand]: true as const
  });
}
```

**Cần hiểu giới hạn:** `unique symbol` và `Object.freeze` là công cụ tránh nhầm lẫn trong code, **không bảo vệ trước code độc hại cùng process**. Bảo mật dựa vào việc actor được xác thực, store có thẩm quyền, policy đúng, và ranh giới chỉ các thành phần đáng tin được tạo/sử dụng context. Hệ thống phân tán cần context được bảo vệ trên đường truyền, không chỉ TypeScript brand.

### Chỉ mang những gì cần thiết

Không nhất thiết copy toàn bộ role, ACL, PII, email và JWT vào context. Có thể chỉ lưu principal/tenant cùng version và tải quyền hiện hành khi cần. Càng nhiều quyền snapshot được nhúng vào context, càng cần chiến lược freshness và thu hồi.

## 7. Phân biệt actor, tenant principal và effective subject

Một request có thể do nhiều danh tính tham gia:

| Khái niệm | Ví dụ | Tại sao quan trọng |
| --- | --- | --- |
| **Actor** | User Lan `account-17` | Ai thực sự khởi xướng |
| **Tenant principal** | `tp-B-17` | Tư cách của Lan trong tenant B |
| **Executor** | `export-worker` | Service identity đang thực thi job |
| **Initiator** | Lan yêu cầu export | Ai được hưởng/khởi xướng hành động |
| **Effective subject** | Quyền được ủy quyền có scope cụ thể | Quyền nào được dùng trong quyết định |
| **Delegation evidence** | Grant có thời hạn/binding | Vì sao executor được hành động thay initiator |

Trong request đồng bộ thông thường, actor và tenant principal có quan hệ trực tiếp. Với background job hoặc impersonation, chúng có thể khác. **Không tự thay user bằng service admin** chỉ vì thao tác chuyển sang worker.

### Confused deputy điển hình

Worker có DB credential xem mọi tenant để chạy job nội bộ. Một client gửi:

```json
{
  "jobType": "export",
  "tenantId": "tenant-B",
  "requestedBy": "admin"
}
```

Nếu worker tin payload và xuất tenant B, nó dùng quyền service thay quyền người gọi. Cần tạo job từ API đã xác thực, lưu initiator/effective tenant/scope đã duyệt, bảo vệ message integrity, rồi worker kiểm lại điều kiện hiện hành theo policy.

## 8. Tenant switching: một account, nhiều tổ chức

Người dùng có thể chọn “Chuyển sang tổ chức B” trên UI. Hành động đó **không phải nâng quyền**, mà là yêu cầu server đổi **ngữ cảnh làm việc**.

```text
Lan đã đăng nhập bằng account-17.

Ở tenant A:
  principal = tp-A-17
  roles = [editor]

Chọn tenant B:
  server xác minh active membership B
  principal = tp-B-17
  roles = [viewer]
```

Lỗi nguy hiểm:

```ts
// SAI: giữ nguyên roles của A khi đổi tenant.
session.activeTenantId = req.body.tenantId;
// session.roles vẫn là ["editor"] từ tenant A.
```

Hướng đúng: resolve **principal/roles/grants của tenant B**, cập nhật context đã xác minh, làm mới các cache có phạm vi tenant, và không tái sử dụng `PERMIT` hay UI state của tenant A.

### Quy trình chuyển tenant hợp lý

1. Actor được xác thực.
2. Server kiểm membership B active.
3. Nếu session có active tenant, chọn B bằng thao tác server-controlled có bảo vệ CSRF khi dùng cookie.
4. Refresh tenant principal và entitlement version của B.
5. Vô hiệu hóa request-scoped cache và query state của tenant A.
6. Các request mới gửi tenant B được **xác minh theo contract**, không chỉ dựa vào cờ client.
7. Mỗi resource/API vẫn phải kiểm action và object-level policy.

Một token đã được ràng buộc chỉ tenant A có thể **không được dùng ở B** dù account có membership B. Khi đó cần token/session mới với audience/scope thích hợp hoặc một cơ chế chọn tenant đã được thiết kế trước; không tự ghi sửa claim JWT trên frontend.

## 9. Nguồn tin cậy cho tenant context

| Dữ liệu | Nguồn có thẩm quyền | Không nên tin |
| --- | --- | --- |
| Identity subject | IdP/session đã xác minh | `userId` trong body |
| Mapping identity → account | Bảng liên kết identity nội bộ | Email trùng tên hoặc chưa xác thực |
| Membership trong tenant | Membership service/DB có version | Role tên giống nhau ở tenant khác |
| Role/permission tenant | Role assignment đúng principal/tenant | `roles=["admin"]` tự khai |
| Tenant thuộc resource | Resource DB/canonical registry | `tenantId` client viết cho object |
| Parent tenant của child object | Quan hệ DB đã ràng buộc | `projectId` giả trong JSON |
| Trạng thái tenant | Tenant registry đã kiểm chứng | Flag `tenantActive=true` từ client |
| Phạm vi delegation | Grant đã ký/kiểm chứng hoặc DB đáng tin | Header `X-On-Behalf-Of` tùy ý |

Khi cần nhận trusted context từ **một gateway nội bộ**, downstream phải xác thực gateway/service identity và thỏa thuận rằng gateway đã xóa header spoof từ client. Có thể dùng token audience-bound, mTLS và hop-level metadata được bảo vệ. **Không coi việc một request đến từ mạng nội bộ là bằng chứng tenant context đáng tin.**

## 10. Context propagation: giữ đúng tenant qua các tầng

```mermaid
flowchart TD
    U["User / OAuth session"] --> G["Gateway xác thực"]
    G --> API["API: resolve trusted tenant principal"]
    API --> PEP["PEP/PDP: action + object + tenant"]
    PEP --> DB["DB: tenant-scoped query / RLS"]
    PEP --> CACHE["Cache: tenant + principal + scope key"]
    PEP --> SEARCH["Search index: tenant + object predicates"]
    API --> OUTBOX["Outbox: actor/tenant/scope đã kiểm"]
    OUTBOX --> QUEUE["Queue"]
    QUEUE --> WORKER["Worker: xác thực message + re-authorize"]
    WORKER --> STORE["Private artifact storage"]
    STORE --> DOWNLOAD["Download PEP: kiểm đúng tenant/user"]
    API --> AUDIT["Audit: actor, tenant, action, outcome"]
```

**Nguyên tắc:** tenant context phải được truyền qua các lời gọi có **căn cứ tin cậy**, không “đoán lại” từ một tham số tùy ý tại mỗi tầng. Mỗi thành phần downstream cần nhận đúng mức dữ liệu tối thiểu và thực hiện enforcement theo trách nhiệm của nó.

### Request-scoped context thay vì global mutable state

Không an toàn:

```ts
// SAI trong ứng dụng server xử lý nhiều request song song.
let currentTenantId: string;
app.use((req, res, next) => {
  currentTenantId = req.params.tenantId;
  next();
});
```

Hai request đồng thời từ tenant A và B có thể ghi đè biến global; truy vấn của A chạy sau có thể đọc tenant B. Sử dụng parameter **explicit** hoặc request-local context từ framework có bảo đảm cách ly. Nếu dùng AsyncLocalStorage, vẫn phải hiểu propagation boundary, background tasks và không để dữ liệu request sống ngoài vòng đời.

## 11. SQL schema để bảo vệ ranh giới tenant

Một mô hình PostgreSQL rút gọn:

```sql
CREATE TABLE tenants (
  id UUID PRIMARY KEY,
  status TEXT NOT NULL CHECK
    (status IN ('ACTIVE', 'SUSPENDED', 'CLOSED'))
);

CREATE TABLE accounts (
  id UUID PRIMARY KEY,
  status TEXT NOT NULL CHECK
    (status IN ('ACTIVE', 'DISABLED'))
);

CREATE TABLE tenant_principals (
  tenant_id UUID NOT NULL REFERENCES tenants(id),
  principal_id UUID NOT NULL,
  account_id UUID NOT NULL REFERENCES accounts(id),
  status TEXT NOT NULL CHECK
    (status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
  entitlement_version BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, principal_id),
  UNIQUE (tenant_id, account_id)
);

CREATE TABLE projects (
  tenant_id UUID NOT NULL REFERENCES tenants(id),
  id UUID NOT NULL,
  name TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  project_id UUID NOT NULL,
  owner_principal_id UUID NOT NULL,
  state TEXT NOT NULL,
  title TEXT NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects (tenant_id, id),
  FOREIGN KEY (tenant_id, owner_principal_id)
    REFERENCES tenant_principals (tenant_id, principal_id)
);
```

**Điểm cốt lõi là composite key theo tenant.** Foreign key `(tenant_id, project_id)` không cho một tài liệu tenant A trỏ vào project của tenant B. Tương tự, owner principal phải thuộc cùng tenant. Đây là **defense in depth tại dữ liệu**, không thay thế việc kiểm actor có quyền sửa/đọc document.

Schema chưa gồm identity links, role assignments, ACL, audit, lifecycle và index đầy đủ. Nếu hệ thống hỗ trợ external/cross-tenant sharing, nên mô hình hóa **guest principal hoặc grant được phê duyệt**, không đơn giản bỏ composite constraint để cho ID trỏ tùy ý.

### Truy vấn không được để tenant tùy chọn

Không an toàn:

```sql
-- SAI: thiếu tenant predicate; ID có thể trùng giữa tenant.
SELECT * FROM documents WHERE id = :document_id;

-- SAI: NULL tenant có thể biến thành truy vấn toàn hệ thống.
SELECT * FROM documents
WHERE (:tenant_id IS NULL OR tenant_id = :tenant_id);
```

Hướng đúng:

```sql
SELECT id, title, state, owner_principal_id, version
FROM documents
WHERE tenant_id = :effective_tenant_id
  AND id = :document_id;
```

`:effective_tenant_id` phải đến từ **trusted tenant context**, không phải query string hoặc một giá trị global chưa được kiểm tra.

## 12. Object authorization trong tenant đã xác định

Khi PEP đã có context tenant A, nó vẫn phải kiểm **quyền trên đúng object**.

```http
PATCH /api/tenants/tenant-A/documents/doc-A-42
Authorization: Bearer <token>
```

Flow:

1. Xác thực actor → `account-17`.
2. Resolve context → `tenant=A`, `principal=tp-A-17`.
3. Tải `doc-A-42` bằng `(tenant A, document ID)` từ DB.
4. PEP hỏi PDP cho `subject=tp-A-17`, `action=document:update`, `resource=doc-A-42` và context.
5. PDP kết hợp role `editor` ở A, owner/ACL, state, classification, điều kiện request.
6. Chỉ khi Permit hợp lệ và obligations thực hiện được thì server cập nhật với tenant/version/state predicate.

Nếu user tự thay `documentId` thành một tài liệu private của principal khác **trong cùng tenant**, kiểm tenant vẫn có thể pass, nhưng object-level authorization phải Deny. Đây là lỗi **BOLA/IDOR nội tenant**, khác với lỗi truy cập chéo tenant.

### Không tin tenant thuộc object từ body

```json
{
  "title": "Bản nháp mới",
  "tenantId": "tenant-A",
  "ownerPrincipalId": "tp-A-17",
  "state": "DRAFT"
}
```

Body trên không chứng minh object thực sự thuộc A hay có owner Lan. Với `document:update` thông thường, chỉ nhận các field được phép (ví dụ `title`); không để client thay tenant/owner/state/ACL nếu không có action riêng. Server tải metadata hiện hành từ DB/PIP trước khi đánh giá.

## 13. Tenant context và quyền theo role/permission

RBAC trong SaaS thường nên dùng **tenant-scoped role assignments**:

```text
RoleAssignment(tenant, tenantPrincipal, role)

(tenant-A, tp-A-17, editor)
(tenant-B, tp-B-17, viewer)
```

Một query role cần gắn đúng:

```sql
SELECT DISTINCT rp.permission_code
FROM tenant_principals AS tp
JOIN role_assignments AS ra
  ON ra.tenant_id = tp.tenant_id
 AND ra.principal_id = tp.principal_id
JOIN tenant_roles AS r
  ON r.tenant_id = ra.tenant_id
 AND r.id = ra.role_id
JOIN role_permissions AS rp
  ON rp.tenant_id = r.tenant_id
 AND rp.role_id = r.id
WHERE tp.tenant_id = :effective_tenant_id
  AND tp.principal_id = :tenant_principal_id
  AND tp.status = 'ACTIVE'
  AND ra.status = 'ACTIVE'
  AND r.status = 'ACTIVE';
```

Tên bảng `role_assignments`, `tenant_roles` và `role_permissions` là mô hình minh họa; cần định nghĩa schema thực tương ứng. Kết quả chỉ là **candidate permissions**. Một permission `document:read` chưa chứng minh quyền đọc mọi document cùng tenant: vẫn cần owner/ACL, classification và các điều kiện ABAC.

### Cùng role code, không cùng hiệu lực

Tenant A có thể định nghĩa `editor` chứa `document:export`, tenant B định nghĩa `editor` chỉ chứa `document:update`. Không so sánh quyền chỉ bằng chuỗi role code từ token/session. Cần biết **định danh role, định nghĩa permission và phạm vi tenant**; đặc biệt nếu có role template global và override từng tenant.

## 14. Tenant context trong API TypeScript

Một controller mẫu với explicit context:

```ts
async function updateDocument(req: Request, res: Response) {
  const actor = authentication.requireVerifiedActor(req);
  const context = await resolveTrustedTenantContext(
    actor,
    { requestedTenantId: req.params.tenantId },
    req.id
  );

  const documentId = parseDocumentId(req.params.documentId);
  const input = validateEditableDocumentFields(req.body);

  const resource = await documents.findOne({
    tenantId: context.tenantId,
    documentId
  });
  if (!resource) throw new NotFoundError();

  // PEP/PDP phải kiểm đủ action, object, ABAC và tenant.
  const rawDecision: unknown = await authorization.evaluate({
    subject: {
      accountId: context.actorId,
      tenantPrincipalId: context.tenantPrincipalId,
      tenantId: context.tenantId
    },
    action: "document:update",
    resource: {
      type: "document",
      id: resource.id,
      tenantId: resource.tenantId,
      ownerPrincipalId: resource.ownerPrincipalId,
      state: resource.state,
      version: resource.version
    },
    context: {
      requestId: context.requestId,
      membershipVersion: context.membershipVersion
    }
  });
  const decision = parseValidatedDecision(rawDecision);
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  await obligations.ensureSupported(decision.obligations);
  const updated = await documents.updateIfCurrent({
    tenantId: context.tenantId,
    documentId,
    expectedVersion: resource.version,
    expectedState: "DRAFT",
    principalId: context.tenantPrincipalId,
    fields: input
  });
  if (!updated) throw new ConflictError();

  // Nếu audit là obligation bắt buộc: ghi atomically/outbox trong giao dịch.
  return res.status(200).json({ id: updated.id, version: updated.version });
}
```

**Đây là mã minh họa**, không phải một framework hoàn chỉnh. Production phải bảo đảm `authorization.evaluate` fail closed cả khi timeout/malformed response; `decision.obligations` không bị bỏ qua; `updateIfCurrent` ràng buộc đúng tenant và các điều kiện tại commit. Nếu quyền thay đổi ở bảng membership/ACL khác, `expectedVersion` của document **không đủ** bảo đảm quyền vẫn còn, cần transaction/version fencing hoặc đánh giá lại theo cam kết nhất quán.

### Không “cập nhật” context thành tenant khác ở sâu trong service

Một service cấp dưới nên nhận `TrustedTenantContext` hoặc một đối tượng authorization context có scope cụ thể, thay vì có API `setCurrentTenant(id)` tùy tiện. Nếu use case cần chuyển tenant thực sự (ví dụ migration giữa tổ chức), đó là **action đặc biệt** phải có policy, audit và quy trình rõ ràng; không chỉ thay thuộc tính `tenantId` rồi chạy tiếp.
## 15. PostgreSQL Row-Level Security và tenant context

**Row-Level Security (RLS)** cho phép PostgreSQL áp điều kiện quyền trên các dòng của bảng. Nó hữu ích như **defense in depth**: ngay cả khi một truy vấn thiếu `WHERE tenant_id`, RLS có thể ngăn truy cập sai tenant nếu cấu hình và DB role đúng.

### Mẫu policy cách ly theo tenant

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_isolation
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

Chính sách trên là **ví dụ giới hạn ở tenant**. Nó chưa cho biết principal có role `document:read`, có ACL trên object, hay được sửa state/field nào. `USING` giới hạn những dòng được thấy/được thao tác theo policy; `WITH CHECK` bảo vệ dữ liệu mới sau INSERT/UPDATE phù hợp tenant. Có thể cần policy riêng theo operation và role ứng dụng trong một hệ thống thật.

### Đặt context theo transaction

```sql
BEGIN;

-- Chỉ sau khi backend đã xác thực actor và membership tenant.
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, title
FROM documents
WHERE id = :document_id;

COMMIT;
```

Tham số `true` trong `set_config` nghĩa là giá trị được đặt **trong phạm vi transaction**. Nếu sử dụng connection pool, nên đặt tenant context trong **cùng transaction** với những truy vấn được bảo vệ, thay vì đặt biến session tùy tiện rồi để connection được tái sử dụng cho request khác.

### Điều RLS không tự giải quyết

- `current_setting` là một biến cấu hình được ứng dụng thiết lập, **không tự xác minh actor có membership tenant đó**. Nếu code hoặc SQL injection cho phép đặt tenant tùy ý, chỉ dùng GUC cho RLS chưa phải biên cách ly toàn diện.
- Superuser, role có `BYPASSRLS` và các tình huống owner/execution context đặc biệt có thể vượt policy. `FORCE ROW LEVEL SECURITY` không làm superuser hay BYPASSRLS chịu policy.
- Một service `app_runtime` không nên dùng DB credential có quyền bypass chỉ để “dễ debug”.
- Các bảng như `role_assignments`, `document_acl`, event store hoặc search index cũng cần được bảo vệ, không chỉ `documents`.
- Function/view có đặc quyền đặc biệt, `SECURITY DEFINER`, background maintenance và truy vấn analytics cần review riêng.
- RLS theo tenant **chưa thay thế object-level authorization** đối với tài liệu private trong cùng tenant.

**Không coi RLS là giấy phép bỏ kiểm PEP/PDP**, và không coi application-level filter là lý do bỏ các ràng buộc DB có thể thực thi.

## 16. Connection pooling và rò ngữ cảnh tenant

Một connection pool có thể tái sử dụng cùng connection:

```text
Request A:
  connection #7
  SET app.tenant_id = 'A'
  SELECT ...
  release connection

Request B:
  connection #7
  quên cập nhật app.tenant_id
  SELECT ...
  vô tình thấy context A
```

Nếu sử dụng session-level `SET` mà không reset đúng, đây là lỗi **tenant context leakage**. Một hướng tốt hơn là transaction-local configuration, cộng với:

1. Mỗi protected operation bắt đầu bằng **trusted tenant resolution**.
2. Transaction gắn tenant context một lần từ value đã validate.
3. Query thực thi trên **cùng connection/transaction**.
4. Connection được trả về pool sau commit/rollback; không giữ tenant ở trạng thái global.
5. Truy vấn không có context phải thất bại an toàn, không fallback tenant mặc định.
6. Test nhiều request A/B xen kẽ trên pool có kích thước nhỏ để phát hiện dữ liệu rò.

### ORM cũng có thể làm mất context

Một ORM có thể khởi tạo lazy query ở ngoài transaction đã set tenant; hoặc relation loader chạy bằng connection khác. Hãy kiểm tra transaction propagation, connection pinning, raw SQL escape hatch và repository method dùng chung. Nếu chọn cách gắn tenant predicate trong ORM middleware, middleware cũng phải xử lý nested relations, aggregate, raw queries, updateMany và các trường hợp bỏ lọc theo ID.

**Không dựa vào một global variable “currentTenant”** khi server xử lý nhiều request song song. Dùng argument explicit hoặc request-scoped context có bảo đảm của framework.

## 17. Cache và context key

Một response danh sách của tenant A có thể được cache. Nếu key chỉ dựa trên `userId` hoặc `path`, tenant B có nguy cơ nhận kết quả của A:

```text
Sai:
  cache["documents:page1"] = itemsFromTenantA
  cache["account-17:canExport"] = true

Tốt hơn về mặt phạm vi:
  account + tenantPrincipal + tenant + action
  + resource/query/filter + policyVersion + entitlementVersion
```

Thiết kế key cụ thể phụ thuộc dữ liệu. Cần:

- **Tenant namespace** cho object cache, collection cache, rate-limiter state khi có ý nghĩa và session entitlement.
- **Principal/action/object scope** cho cached authorization; không cache `PERMIT` tenant-wide rồi áp cho document private.
- **Policy/role/ACL versions** hoặc cơ chế invalidation khi permission thay đổi.
- **Field-level projection** đúng cho user: không tái sử dụng response đã có trường nhạy cảm cho user khác.
- **TTL và revocation SLA** tương thích, đặc biệt sau xóa membership hoặc hạ role.
- **CDN/HTTP caching**: response chứa dữ liệu riêng theo user/tenant không được mặc định public/shared cache.

### Cache không phải nguồn quyền có thẩm quyền

Một `PERMIT` ở thời điểm trước không phải bằng chứng role/membership vẫn active. Khi cache bị lỗi, expired hoặc không đủ key, **đánh giá lại** theo nguồn tin cậy; tuyệt đối không fallback thành “allow all”.

## 18. Search, collection, count và analytics theo tenant

Một API `GET /tenants/A/documents` phải lọc **tenant trước**, nhưng thường còn phải lọc owner/ACL/classification:

```sql
SELECT d.id, d.title, d.state, d.created_at
FROM documents AS d
WHERE d.tenant_id = :effective_tenant_id
  AND d.deleted_at IS NULL
  AND d.classification_rank <= :verified_clearance
  AND (
    d.owner_principal_id = :tenant_principal_id
    OR EXISTS (
      SELECT 1
      FROM document_acl AS a
      WHERE a.tenant_id = d.tenant_id
        AND a.document_id = d.id
        AND a.principal_id = :tenant_principal_id
        AND a.permission_code = 'document:read'
        AND a.status = 'ACTIVE'
    )
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
```

**Đây là một predicate minh họa**: chưa gồm role tenant-wide, grant expiry, deny rules, trạng thái membership hoặc điều kiện ABAC phức tạp. Trước truy vấn phải kiểm action `document:list`; chính sách object/field cần được áp dụng đầy đủ khi chạy thật.

### Lọc quyền phải trước pagination và aggregate

Không an toàn:

```text
1. Tải 50 object đầu tiên trong tenant.
2. Trả totalCount của toàn tenant.
3. Lọc bớt những object user không được xem.
```

Tập kết quả đã bị phân trang **trước khi lọc quyền**, có thể làm thiếu object hợp lệ, leak count/facet và gợi ý search. Đúng hơn:

```text
tenant scope
  ∩ business filters
  ∩ authorized-object predicate
  → sorted authorized set
  → pagination / COUNT / facets / exports
```

Ngay cả dashboard chỉ trả `totalCount` hoặc gợi ý autocomplete cũng có thể làm lộ metadata tenant khác. Tất cả luồng list/search/analytics phải có chính sách tenant và object-level phù hợp.

### Search index và RAG

Khi dữ liệu được đưa vào search index hoặc vector store, mỗi document/chunk cần có **tenant identity và security metadata** đáng tin. Retrieval phải lọc tenant và quyền trước khi text/snippet/chunk đi vào response hoặc prompt mô hình. Lọc kết quả **sau khi dữ liệu đã được đưa vào prompt** là quá muộn. Cần xử lý index stale sau share/revoke hoặc đổi classification theo SLA.

## 19. Object storage, file path và signed URL

Không chỉ DB mới cần tenant context. Export artifact, bản đính kèm, backup và signed URL cũng là tài nguyên cần cách ly.

Ví dụ namespace:

```text
private-storage/
  tenants/tenant-A/documents/doc-A-42/attachment-v2.pdf
  tenants/tenant-B/documents/doc-B-9/attachment-v1.pdf
```

**Đường dẫn có tenant prefix giúp tổ chức dữ liệu nhưng không tự tạo authorization.** Nếu caller có thể ký URL cho một object key tùy ý, họ có thể đưa `tenants/tenant-B/...` để truy cập tenant khác.

Luồng tải an toàn:

1. Xác thực actor và resolve trusted tenant context.
2. Load metadata attachment bằng `tenantId + attachmentId` từ store tin cậy.
3. Kiểm `document:download` hoặc permission tương ứng trên object và field/classification.
4. Server tạo signed URL **cho đúng key đã resolve**, với TTL ngắn, mục đích và ràng buộc phù hợp.
5. Không trả raw storage key hoặc danh sách bucket ngoài quyền.
6. Khi revocation có yêu cầu mạnh, xem xét bản chất không thu hồi tức thời được của một URL đã ký; có thể dùng download proxy hoặc cơ chế invalidate/object key rotation tương thích.

### Object key injection

Không an toàn:

```ts
// SAI: client chọn trực tiếp key để ký.
return storage.signDownloadUrl(req.query.key);
```

Đúng hướng: `req.query.attachmentId` được tra trong tenant hiện hành, kiểm resource permission, rồi server tự lấy `storageKey` từ metadata bảo vệ. Với upload cũng cần kiểm tenant, quota, MIME/content validation, classification và quyền gắn file vào object.

## 20. Message, queue và background job mang tenant context thế nào?

Đường bất đồng bộ **không có request HTTP ban đầu** để dựa vào, nên cần lưu provenance và scope ngay lúc tạo job.

```json
{
  "eventType": "DocumentExportRequested",
  "jobId": "job-812",
  "initiatorActorId": "account-17",
  "tenantId": "tenant-A",
  "tenantPrincipalId": "tp-A-17",
  "action": "document:export",
  "resourceScope": "project-A1",
  "entitlementVersion": 12,
  "policyVersion": "export-policy-v9",
  "requestId": "req-731"
}
```

Đây là **payload minh họa**. Đừng giả định một JSON tự chứa trở nên đáng tin vì nó nằm trong queue. Nguồn phát phải được bảo vệ, message integrity và producer identity phải được kiểm; worker phải tra job canonical từ DB/queue contract thay vì tin toàn bộ field do caller đặt.

### Job creation

- PEP kiểm actor có `document:export` trên đúng tenant/project và dữ liệu được xuất.
- Lưu initiator và tenant context **đã xác minh** cùng scope, không nhận `requestedBy=admin` trong body.
- Ghi job/outbox trong transaction phù hợp.
- Không tự tạo file trước khi quyền và các nghĩa vụ được xác minh.

### Worker execution

- Worker xác thực **workload identity** của chính mình.
- Tra job thuộc tenant và nguồn tin cậy, xác minh message/job version và phạm vi action.
- Kiểm lại membership, grant và object/field policy theo yêu cầu thời điểm thực thi.
- Chỉ truy vấn data với **tenant context của job đã xác minh**, không dùng tenant gần nhất của worker.
- Ghi kết quả, audit và bảo vệ artifact khi hoàn tất.

### Retry và dead-letter queue

Khi retry, tenant context không được bị mất hoặc tự biến thành “global”. Dead-letter consumer/replay tool cũng cần authorization quản trị, không được sửa `tenantId` để chuyển job qua tenant khác. Một event có thể được gửi nhiều lần; dùng idempotency key có namespace tenant/operation để tránh ghi chéo hoặc tạo duplicate.

## 21. Service-to-service RPC và deputy confusion

Một service nhận:

```http
POST /internal/documents/export
X-Actor-Id: account-17
X-Tenant-ID: tenant-A
```

Header trên chỉ đáng tin nếu kết nối thật sự đến từ **caller đã xác thực và được ủy quyền để phát biểu ngữ cảnh đó**, và server kiểm contract. Gateway phải xóa header giả do client gửi trước khi tự thêm, nếu mô hình tin cậy dựa trên gateway.

Một cách tiếp cận:

1. Xác thực service A (mTLS hoặc token audience-bound).
2. Xác minh service A có quyền gọi function tương ứng.
3. Kiểm actor/tenant/delegation context bằng token có scope hoặc dữ liệu job đã được bảo vệ.
4. Resolve resource theo tenant ở service B; không dùng role global của service A để cấp quyền dữ liệu user.
5. Khi service B gọi service C, truyền **context có provenance mới hoặc đã xác minh** với audience/scope phù hợp.

### Phân biệt quyền của service và quyền thay user

Một scheduled job bảo trì thuộc hệ thống có thể có principal riêng được phép thao tác nhiều tenant **theo quy trình quản trị có kiểm soát**. Nhưng một RPC thực hiện yêu cầu của user không được lấy đặc quyền đó để bỏ qua quyền của user. Hãy định nghĩa explicit **system action**, **delegation scope**, **audit actor/executor** và ngăn lạm dụng confused deputy.

## 22. Cross-tenant workflows: ngoại lệ phải được thiết kế

Một số nghiệp vụ thật sự cần tương tác qua nhiều tenant:

- Chia sẻ tài liệu với khách mời từ tổ chức khác.
- Hệ thống kế toán tổng hợp số liệu từ các công ty con.
- Migrating dữ liệu từ tenant cũ sang tenant mới.
- Support hoặc break-glass truy cập theo quy trình được phê duyệt.

Không nên giải quyết bằng cách bỏ kiểm `resource.tenant_id == context.tenant_id` ở khắp nơi.

### Mô hình external sharing

```text
document in tenant-A
externalGuestPrincipal in tenant-A
  -> linked to verified external identity
  -> granted can_view(doc-A-42)
  -> expiresAt/approval/audit
```

Nhờ vậy, object vẫn có tenant owner A; guest có tư cách và grant cụ thể **trong phạm vi mà tenant A kiểm soát**. Nếu sử dụng quan hệ xuyên tenant trực tiếp, policy và storage phải đảm bảo same protections cho tenant owner, consent, recipient và revocation.

### Multi-tenant administration

Một admin hệ thống có thể được giao xử lý nhiều tenant, nhưng quyền đó phải được biểu diễn bằng **system principal/action riêng**, authorization của việc chọn target tenant, step-up/approval nếu cần và audit đầy đủ. Không làm mọi endpoint chấp nhận `tenantId="*"` hoặc `tenantId=null` để chạy toàn bộ tenant.

## 23. Migration, shard routing và data residency

Tenant context còn có thể quyết định **database/shard**, vùng lưu trữ, encryption key namespace hoặc backup scope. Đây là biên quan trọng:

```text
TrustedTenantContext(tenant-A)
  -> tenant registry
  -> shard-03 / region-VN
  -> database connection / storage namespace
```

Thông tin shard/region cần đến từ **tenant registry đáng tin**, không từ tham số `region` do caller điều khiển. Nếu client có thể yêu cầu server kết nối shard của tenant khác, tenant isolation đã bị vượt ngay cả trước khi SQL chạy.

### Khi chuyển tenant giữa shard

- Dùng transaction/workflow migration có owner, approval và audit.
- Tạm thời có thể tồn tại data ở nguồn và đích; phải định nghĩa nguồn canonical và trạng thái `MIGRATING`.
- Không để request định tuyến ngẫu nhiên giữa hai shard với quyền hoặc resource version khác nhau.
- Xử lý backfill, retry, cutover, cache/index invalidation và token/session mapping.
- Backup/restore phải kiểm **tenant scope** và quyền quản trị, không vô tình restore dữ liệu A vào B.

Ranh giới tenant không nhất thiết bằng ranh giới database vật lý. **Shared database vẫn có thể cách ly logic**, nhưng cần nhiều lớp enforcement và kiểm thử mạnh; database-per-tenant cũng không tự bảo vệ các layer API, cache, storage hay worker.

## 24. Tenant context trong audit và observability

Một event có thể ghi:

```json
{
  "eventType": "tenant_scoped_authorization_evaluated",
  "requestId": "req-731",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-B-17",
  "requestedTenantId": "tenant-B",
  "effectiveTenantId": "tenant-B",
  "resourceType": "document",
  "resourceId": "doc-B-9",
  "resourceTenantId": "tenant-B",
  "action": "document:update",
  "policyVersion": "tenant-policy-v12",
  "membershipVersion": 9,
  "decision": "DENY",
  "reasonCode": "ACTION_PERMISSION_MISSING",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

**Đây là định dạng log nội bộ minh họa**, không phải một chuẩn bắt buộc. Audit nên phân biệt requested vs effective vs resource tenant để phát hiện tenant confusion, nhưng không được phơi raw JWT, cookie, secret, dữ liệu document hoặc ACL đầy đủ. Ngay cả resource ID hoặc reason code có thể nhạy cảm và cần quyền xem log.

### Chỉ số vận hành

| Chỉ số | Ý nghĩa |
| --- | --- |
| Tenant resolution failures | Request chọn tenant ngoài membership hoặc tenant disabled |
| Cross-tenant resource mismatch | Dấu hiệu tấn công, bug hoặc nhầm định tuyến |
| RLS rejections/errors | Truy vấn thiếu context, sai DB role hoặc tenant |
| Cache context mismatch | Nguy cơ tái sử dụng dữ liệu khác tenant |
| PDP/PIP availability | Khả năng đánh giá quyền đúng tenant |
| Membership revocation lag | Khoảng trễ thu hồi quyền trong các layer |
| Worker/job context validation failures | Message giả, stale hoặc tenant sai |
| Unauthorized side effects | Phải bằng 0 sau Deny/error |
| Data leakage regression tests | Số ca cross-tenant/BOLA thất bại |

Để tránh cardinality cao và lộ dữ liệu, không dùng tenant ID, user ID hay object ID làm metric label tùy tiện ở quy mô lớn; dùng trace/log có quyền hạn cho điều tra cụ thể.

## 25. Hành vi với context lỗi và deny by default

| Tình huống | Hành vi đúng hướng |
| --- | --- |
| Không có credential trên endpoint private | `401` theo hợp đồng authentication |
| Credential hợp lệ nhưng chưa chọn tenant cần thiết | Lỗi yêu cầu chọn tenant hoặc từ chối; không tự chọn tenant admin |
| Actor không có active membership tenant yêu cầu | `403` hoặc `404` để tránh lộ tenant |
| Tenant bị suspended | Từ chối action thông thường theo policy |
| Resource thuộc tenant khác | `403/404`; không phát metadata |
| JWT tenant claim khác route ngoài contract | Reject hoặc yêu cầu token/scope thích hợp |
| Membership store/PDP không sẵn sàng | Fail closed; `5xx` phù hợp với lỗi hạ tầng |
| Tenant context bị thiếu trong DB query | Không chạy truy vấn toàn hệ thống |
| Context trong cache bị mismatch | Không tái sử dụng; kiểm lại |
| Role/grant vừa bị revoke | Tôn trọng freshness/revocation SLA |
| Chức năng cross-tenant đặc biệt | Đòi explicit permission, approval/delegation và audit |

Không phải lúc nào server cũng cần trả cùng HTTP status; điều quan trọng là **không Permit, không gây side effect và không tiết lộ dữ liệu vượt quyền**. Một request bị Deny nhưng đã ghi DB/đưa job vào queue trước khi trả lỗi vẫn là lỗi.

### Tenant không tồn tại và tenant không được phép

Để tránh enumeration, một số endpoint trả cùng `404` cho “không tồn tại” và “không có quyền”. Điều này không được biến thành cam kết che giấu tuyệt đối nếu timing/error body khác nhau; giảm metadata trong response và audit lý do nội bộ có kiểm soát.

## 26. Những lỗi phổ biến về tenant context

**1. Dùng `tenantId` từ body như chứng cứ phân quyền.** Caller tự chọn tenant B mà không có membership.

**2. Gộp role của account qua nhiều tenant.** Editor tenant A được dùng để sửa dữ liệu tenant B.

**3. Không phân biệt requested và effective tenant.** Một giá trị do client đề nghị bị coi là context đã validate.

**4. Tin header `X-Tenant-ID` từ Internet.** Client spoof metadata của gateway.

**5. Chỉ kiểm tenant mà không kiểm object ACL.** Member A đọc tài liệu private của user khác trong A.

**6. Query chỉ theo document ID.** Bỏ tenant predicate hoặc ID bị trùng ở nhiều tenant.

**7. Tự động fallback tenant khi thiếu dữ liệu.** Null/empty tenant dẫn tới truy vấn toàn hệ thống hoặc default admin.

**8. Global mutable currentTenant.** Hai request song song ghi đè context.

**9. Connection pool giữ RLS session variable cũ.** Request B đọc DB với context A.

**10. Dùng DB owner/BYPASSRLS để chạy ứng dụng.** RLS không bảo vệ như kỳ vọng.

**11. ORM raw query bỏ tenant filter.** Repository có bảo vệ nhưng đường custom SQL/aggregate vẫn lộ.

**12. Cache theo account mà không theo tenant principal.** Kết quả/Permit tenant A dùng ở B.

**13. Search/RAG lọc sau retrieval.** Chunk từ tenant khác đã vào prompt hoặc log.

**14. Storage key lấy từ client.** Signed URL được phát cho file tenant B.

**15. Worker tin `tenantId` trong queue payload.** Service có quyền rộng trở thành confused deputy.

**16. Không recheck sau quyền bị thu hồi.** Export job tạo ở A tiếp tục dù principal đã rời tenant.

**17. Cross-tenant sharing bằng cách bỏ toàn bộ tenant check.** Một ngoại lệ được áp thành lỗ hổng phổ quát.

**18. Admin support impersonation không có phê duyệt.** Action đặc quyền được ẩn dưới cờ tenant.

**19. Log/trace không có effective tenant.** Khó phát hiện tenant confusion; nhưng thêm quá nhiều ID vào metric lại rò dữ liệu.

**20. Tenant context thiếu ở một service phụ trợ.** GraphQL resolver, event consumer, analytics hoặc backup chạy bằng scope global.

## 27. Ma trận kiểm thử Tenant context

Thiết lập:

- Lan có `account-17`, principal `tp-A-17` (role `editor`) ở tenant A và `tp-B-17` (role `viewer`) ở tenant B.
- Minh là member A nhưng không có quyền đọc tài liệu private `doc-A-private` của Lan.
- Tenant B có `doc-B-1`, `doc-B-private`; `doc-A-1` thuộc A. Có thể tạo hai document có ID giống nhau ở A/B để kiểm composite identity.
- Có PostgreSQL connection pool, cache, GraphQL, queue worker và storage artifact riêng.
- Test có thể giả lập token sai audience, membership revoked, tenant suspended, PDP timeout, cache stale và hai request đồng thời.

| Ca | Input/tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan đọc object A hợp lệ, chọn tenant A | Permit nếu object/ACL/context thỏa |
| 2 | Lan gọi update B nhưng chỉ viewer tại B | Deny, không dùng role editor A |
| 3 | Lan gọi update A với role editor A và object riêng đúng state | Thành công khi mọi policy hợp lệ |
| 4 | Lan gửi `tenantId=B` trong body khi URL A | Không thay effective tenant bằng body |
| 5 | Lan gửi header `X-Tenant-ID=B` ngoài contract | Không bị header giả chi phối |
| 6 | User không có membership B chọn B trong URL | Deny, không tiết lộ metadata B |
| 7 | Account bị disabled nhưng token vẫn còn hạn | Không nhận principal có quyền |
| 8 | Tenant suspended | Không cho thao tác trái policy |
| 9 | Membership A bị revoked | Không dùng role/cache A sau SLA thu hồi |
| 10 | Tenant principal B có cùng role code A nhưng permission khác | Dùng permission của B |
| 11 | JWT issuer/audience không phù hợp | Authentication thất bại, không tạo context |
| 12 | Token tenant-bound A dùng truy cập B | Bị chặn hoặc yêu cầu token đúng contract |
| 13 | Session chuyển A→B | Role/cache/cursor đổi đúng principal B |
| 14 | Hai tab đồng thời hoạt động ở A và B | Request-scoped context không lẫn |
| 15 | Client không chọn tenant khi API yêu cầu | Không fallback global/administrator |
| 16 | Document ID trùng giữa A và B | Trả đúng object theo tenant và ACL |
| 17 | Document B được gọi qua route A | Không nạp/trả dữ liệu B |
| 18 | Member A đọc `doc-A-private` của Minh | Deny dù tenant trùng |
| 19 | Owner/classification do client khai | Bỏ qua; dùng DB/PIP tin cậy |
| 20 | POST role:assign với target principal B từ admin A | Không tạo assignment chéo tenant |
| 21 | Composite foreign key | Cố ghi document A trỏ project B | Database từ chối |
| 22 | Query thiếu tenant predicate khi RLS bật đúng | Không trả dòng ngoài tenant |
| 23 | Query chạy bằng role BYPASSRLS | Test phát hiện sai kiến trúc, không cho deploy |
| 24 | RLS context bị thiếu | Không vô tình truy vấn toàn hệ thống |
| 25 | Connection pool dùng A rồi B cùng connection | Không lộ context A sang B |
| 26 | Concurrent query A/B | Không có global variable race |
| 27 | ORM raw SQL bỏ tenant | Test phát hiện và chặn truy cập sai |
| 28 | Cache role A dùng ở B | Không tái sử dụng Permit/response |
| 29 | Cache list khác principal trong cùng tenant | Không lộ object private |
| 30 | Cursor list A dùng tại B | Không cho xem dữ liệu A/B trái scope |
| 31 | COUNT/facet có hidden object | Không lộ thống kê ngoài authorized set |
| 32 | Search index chứa dữ liệu tenant B | Truy vấn A không trả title/snippet B |
| 33 | RAG retrieval | Chunk B không vào prompt của A |
| 34 | User sửa storage key trong query | Không nhận signed URL object B |
| 35 | Download artifact sau quyền bị revoke | Policy tải artifact áp trạng thái hiện hành |
| 36 | Worker nhận job có `tenantId` giả | Không dùng tenant do caller không tin cậy khai |
| 37 | Queue retry | Tenant/scope/initiator không mất hoặc tự thành global |
| 38 | Job A bị revoke trước khi worker xuất file | Worker re-evaluate, không phát file trái quyền |
| 39 | Service RPC header giả `X-Actor-Id` | Downstream xác thực nguồn và delegation |
| 40 | Service có quyền hệ thống thực thi yêu cầu viewer | Không dùng privilege service để bypass |
| 41 | External guest có grant được duyệt | Chỉ xem đúng object, đúng expiry |
| 42 | Guest không có grant | Deny, không bỏ tenant isolation |
| 43 | Support tự bật cross-tenant impersonation | Deny nếu thiếu action/approval/audit |
| 44 | Tenant migration giữa shard | Routing không lẫn dữ liệu, source-of-truth rõ |
| 45 | PDP/membership store timeout | Fail closed, không gây side effect |
| 46 | Malformed/missing tenant context downstream | Không chạy query bảo vệ |
| 47 | Tenant mismatch trong audit event | Phát hiện được requested/effective/resource tenant |
| 48 | GraphQL nested documents/owner.email | Resolver giữ đúng tenant và field permissions |
| 49 | Batch update gồm ID tenant A và B | Không ghi item B trái quyền |
| 50 | Policy deny nhưng job đã enqueue | Test phát hiện side effect trái phép, không chấp nhận |

### Bất biến dùng cho property-based testing

```text
Invariant 1:
  EffectiveTenant được tạo từ VerifiedActor + ActiveMembership;
  ClientRequestedTenant một mình không thể trở thành TrustedContext.

Invariant 2:
  Với protected resource:
    resource.tenant != effectiveTenant
  => không Permit theo quy tắc cách ly thường.

Invariant 3:
  HasPermission(principal-A, action, tenant-A)
  không kéo theo HasPermission(principal-B, action, tenant-B).

Invariant 4:
  Tenant cùng nhau nhưng object ACL/context không hợp lệ
  => DENY.

Invariant 5:
  Missing/invalid/stale tenant context
  => không truy vấn toàn hệ thống hoặc tạo protected side effect.

Invariant 6:
  Async job/service/cache/search/storage
  không dùng lại tenant và principal từ request khác.

Invariant 7:
  PEP/PDP DENY hoặc không xác minh được decision
  => database/queue/file/response không phát protected data.
```

Kiểm thử nên assert cả **HTTP response, database, role assignments, cache, connection state, search hits, file storage, queue/outbox, signed URL và audit**. Chỉ nhìn status `403` chưa đủ nếu một bản ghi tenant B đã bị sửa trước khi controller trả lỗi.

## 28. Bài tập tình huống: sai ngữ cảnh ở nhiều tầng

Một API được viết:

```ts
let currentTenantId = "default";

async function patchDocument(req, res) {
  currentTenantId = req.headers["x-tenant-id"];
  const actor = requireAuthentication(req);

  // Gộp role của actor ở tất cả tenant.
  if (!actor.roles.includes("editor")) throw new ForbiddenError();

  // Chỉ tra document theo ID, bỏ tenant.
  const doc = await db.documents.findById(req.params.id);
  await db.documents.update(doc.id, req.body);
  return res.json(doc);
}
```

Hãy chỉ ra ít nhất tám lỗi:

1. **Global mutable tenant context:** các request A/B có thể ghi đè `currentTenantId`.
2. **Tin header tự khai:** không xác minh nguồn `X-Tenant-ID` hoặc membership.
3. **Role hợp từ mọi tenant:** editor A được dùng ở B.
4. **Không resolve tenant principal:** `actor` chưa được gắn membership đúng tenant.
5. **Query chỉ theo ID:** không ràng buộc `tenant_id`, dễ BOLA/cross-tenant.
6. **Không kiểm object ACL:** editor chưa chắc được sửa mọi document của tenant.
7. **Mass assignment:** `req.body` có thể chứa owner, tenant, classification, state.
8. **Không kiểm action và context:** thiếu PEP/PDP cho `document:update` với đúng resource.
9. **Không bảo vệ state/version:** object có thể đổi sau phép kiểm.
10. **Trả document cũ tùy ý:** có thể làm lộ trường dữ liệu ngoài quyền.
11. **Không audit và xử lý lỗi PDP:** khó phát hiện truy cập trái quyền.
12. **Không kiểm side effect khi thất bại:** DB write có thể xảy ra trước khi trả lỗi.

Hướng sửa: xây **TrustedTenantContext** từ identity và membership, tra document theo **tenant + ID**, dùng role/permission **đúng tenant principal**, kiểm object/ABAC ở server, validate field và cập nhật có điều kiện, audit và test các đường DB/cache/worker.

## 29. Checklist triển khai Tenant context

- Có phân biệt **identity, account, tenant principal, requested tenant, effective tenant và resource tenant** không?
- Tenant context có được server xây từ authentication + membership active, không tin body/header tự khai không?
- Có contract rõ cho tenant ở route, subdomain, token claim và session; giải quyết mâu thuẫn nguồn tường minh không?
- Khi user chuyển tenant, có resolve lại principal, role, grant và invalidation cache đúng tenant không?
- Tenant context có immutable/request-scoped và được truyền explicit qua service/repository không?
- Mọi query, JOIN, FK và write có tenant binding; có test ID trùng giữa tenant không?
- Có kiểm object-level ACL/owner/classification **ngoài** tenant equality không?
- RLS (nếu dùng) có transaction context an toàn, app DB role không bypass và test connection pool không?
- ORM raw query, nested relations, aggregation và batch có giữ scope tenant không?
- Cache, CDN, search index, analytics, RAG, storage key và signed URL có giữ tenant/object policy không?
- Queue/worker/webhook/RPC có producer identity, initiator, delegation và re-authorization theo SLA không?
- System admin, support/impersonation và external sharing có **explicit cross-tenant policy** và audit không?
- Migration, backup, shard/region routing có source of truth và không cho client chọn shard tùy ý không?
- PDP/PIP/membership service lỗi, context không có hoặc policy không match có **fail closed** không?
- Khi role/membership/ACL bị revoke, token/session/cache/job có đáp ứng freshness/revocation SLA không?
- Audit có ghi actor/effective principal/requested/effective/resource tenant, action, policy version và outcome không?
- Có kiểm thử BOLA/IDOR, cross-tenant, stale context, global variable race, connection pool, cache/RAG leak, queue spoof và side effect trước Deny không?

## Tổng kết

**Tenant context** không phải một `tenantId` có thể lấy tùy ý từ URL, header, body hay token. Nó là **ngữ cảnh đã được server xác minh**, ràng buộc **identity, tenant principal, membership hiện hành và tenant hiệu lực**, rồi được sử dụng nhất quán khi kiểm **subject – action – resource – context**. Trong hệ thống đa tenant, quyền ở A không tự cấp quyền ở B; đồng thời, cùng tenant cũng chưa đủ để cho phép truy cập mọi object. Tenant context phải được bảo vệ xuyên suốt **API, database/RLS, connection pool, cache, search, storage, queue, worker và audit**. Khi kết hợp **RBAC/ABAC/object-level authorization, deny by default, consistency/revocation, kiểm thử cross-tenant và enforcement tại server**, hệ thống mới duy trì được tenant isolation ngay cả qua các đường thực thi bất đồng bộ hoặc có đặc quyền nội bộ.
