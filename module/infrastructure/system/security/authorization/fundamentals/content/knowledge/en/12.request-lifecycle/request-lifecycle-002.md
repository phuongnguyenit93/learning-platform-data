# Xác định principal trong vòng đời request

Khi một request gọi `PATCH /tenants/tenant-A/documents/doc-42`, câu hỏi đầu tiên không phải là “có được sửa tài liệu không?”, mà là: **ai hoặc hệ thống nào đang thực sự yêu cầu thao tác này, dưới tư cách nào, trong tenant nào?** Nếu server xác định sai danh tính chủ thể, ngay cả một chính sách RBAC/ABAC được viết đúng cũng có thể đưa ra quyết định sai.

**Xác định principal** (*principal resolution*) là bước chuyển thông tin nhận diện đã được xác thực từ request thành một **chủ thể bảo mật đáng tin cậy** để hệ thống đánh giá quyền. Trong ứng dụng đa tenant, bước này thường còn gồm ánh xạ tài khoản hoặc workload identity sang **tenant principal** đang hoạt động. Đó là đầu vào nền tảng cho mô hình **subject – action – resource – context**.

Bài thuộc chương **Request lifecycle** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung kết nối việc xác thực với phân quyền ở server, RBAC, ABAC, quyền cấp đối tượng, ranh giới tenant, quản trị chính sách, audit và kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **identity**, **authenticated actor**, **principal**, **tenant principal**, **subject của policy** và **effective principal** trong tình huống ủy quyền.
- Giải thích luồng **xác thực credential → chuẩn hóa danh tính → resolve principal → xác định tenant → đánh giá quyền**.
- Không tin mù các trường `userId`, `role`, `tenantId` hoặc header do client tự gửi.
- Ánh xạ user hoặc service identity thành principal từ nguồn có thẩm quyền, tránh nhầm tài khoản giữa IdP và tenant.
- Thiết kế resolver có **deny by default**, quản lý tài khoản vô hiệu hóa, membership bị thu hồi, token cũ và lỗi phụ thuộc.
- Triển khai TypeScript và SQL minh họa để xác định tenant principal và truyền nó cho PEP/PDP.
- Kiểm thử impersonation, confused deputy, cross-tenant, account linking, cache contamination và background job.

## 2. Principal là gì?

Trong bảo mật ứng dụng, **principal** là thực thể danh tính mà hệ thống có thể gắn quyền, vai trò, quan hệ và hành vi. Principal có thể đại diện cho:

- Một **người dùng** đã xác thực, ví dụ nhân viên `u-17`.
- Một **service/workload** đã xác thực, ví dụ dịch vụ `billing-worker`.
- Một **tenant-scoped principal** đại diện cho sự hiện diện của người dùng hoặc service trong tổ chức cụ thể.
- Một **danh tính được ủy quyền** dùng trong thao tác *on behalf of* hoặc impersonation có kiểm soát.

Thuật ngữ có thể thay đổi theo framework: ở một số nơi `principal` là đối tượng đại diện cho identity đã đăng nhập; ở nơi khác, đó là đối tượng membership trong tenant. **Hợp đồng của hệ thống phải định nghĩa chính xác principal ID thuộc phạm vi nào và mang các quyền nào.**

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Credential** | Bằng chứng để xác thực, không phải quyền nghiệp vụ | Access token, session cookie, chứng thư mTLS |
| **Identity** | Danh tính đã được cơ quan xác thực nhận diện | Cặp `(issuer, subject)` |
| **Actor** | Thực thể trực tiếp gây ra request | `user-17` hoặc `export-worker` |
| **Principal** | Đại diện danh tính bảo mật được hệ thống quản lý | `principal-global-17` |
| **Tenant principal** | Tư cách của identity trong một tenant | `tp-A-17` có role `editor` tại A |
| **Policy subject** | Cấu trúc đưa cho PDP để đánh giá | Principal ID, roles, tenant, thuộc tính |
| **Effective principal** | Principal được dùng để thực hiện action có ủy quyền | `tp-A-delegated-1` theo quy tắc delegation |
| **Resource** | Đối tượng bị truy cập | `document-42` thuộc tenant A |

**Principal không đồng nghĩa với “role”.** Role `editor` mô tả nhóm quyền có thể được gán; principal là thực thể *mang* role đó trong phạm vi được xác định. Một user có thể có nhiều tenant principal với role khác nhau.

### Principal khác authentication như thế nào?

Authentication trả lời: **credential có chứng minh được danh tính này hay không?** Principal resolution trả lời: **danh tính đã xác thực tương ứng với tài khoản, membership hoặc workload identity nào mà ứng dụng có thể dùng cho quyết định quyền?**

Ví dụ access token hợp lệ có `sub="abc123"` không chứng minh user có `document:update`. Server phải biết token đến từ issuer nào, dành cho API nào, còn hiệu lực không; sau đó mới ánh xạ đến account và principal phù hợp.

### Principal khác authorization như thế nào?

Xác định `tp-A-17` đang hoạt động **chưa có nghĩa** principal được sửa mọi tài liệu trong tenant A. Authorization cần thêm:

```text
Authorize(
  subject  = tenantPrincipal(tp-A-17),
  action   = document:update,
  resource = document(doc-42),
  context  = request + resource state + policy environment
)
```

Sau khi có principal hợp lệ, PEP/PDP mới kiểm tra role, object ACL, owner, state, classification, thời điểm và các thuộc tính liên quan. Không được coi việc tìm thấy principal là một quyết định `PERMIT`.

## 3. Principal resolution trong request lifecycle

```mermaid
flowchart TD
    A["Client gửi HTTP request"] --> B["Xác thực session/token hoặc service credential"]
    B --> C{"Credential hợp lệ?"}
    C -- "Không" --> N401["401 / lỗi authentication"]
    C -- "Có" --> D["Chuẩn hóa identity: kind, issuer, subject"]
    D --> E["Ánh xạ sang account / workload identity"]
    E --> F{"Account còn hoạt động?"}
    F -- "Không" --> N403["Chặn; không tạo principal tin cậy"]
    F -- "Có" --> G["Xác định tenant đích từ route/ngữ cảnh đã validate"]
    G --> H["Tìm tenant principal và membership active"]
    H --> I{"Tư cách tenant hợp lệ?"}
    I -- "Không" --> N403
    I -- "Có" --> J["Tạo authorization context tin cậy"]
    J --> K["Load resource theo tenant, action đã chuẩn hóa"]
    K --> L["PEP hỏi PDP: subject, action, resource, context"]
    L --> M{"PERMIT hợp lệ và obligations thỏa?"}
    M -- "Không" --> N403
    M -- "Có" --> O["Thực thi tại server, giới hạn object/state/version"]
    O --> P["Response và audit"]
```

Sơ đồ có thứ tự khái quát; đôi khi hệ thống phải đọc resource để biết tenant đích, ví dụ một URL chỉ chứa document ID. Khi đó việc **tìm tenant** và **load resource** phải được thực hiện an toàn, không để lộ metadata trước khi có quyền. Quan trọng là các bước chọn tenant, resolve principal và kiểm tra quyền đều có nguồn dữ liệu tin cậy.

### Ở mỗi bước, server đang tin ai?

| Bước | Dữ liệu đầu vào | Nguyên tắc tin cậy |
| --- | --- | --- |
| Nhận request | Path, query, body, header, cookie | **Chưa đáng tin**; chỉ là yêu cầu |
| Authentication | Credential, issuer, audience, signature, session | Chỉ tin sau khi thành phần authentication kiểm chứng |
| Identity mapping | `(issuer, sub)` hoặc workload identity | Tra cứu mapping có thẩm quyền, không dựa vào email/client ID tùy ý |
| Tenant selection | Tenant trong route/host hoặc ngữ cảnh | Là **tenant được yêu cầu**, không phải bằng chứng membership |
| Principal lookup | Account/workload và tenant | Query từ kho principal/membership, kiểm tra trạng thái |
| Authorization | Principal, action, resource, context | PDP/PEP kiểm tra policy RBAC/ABAC và quyền object |
| Enforcement | Kết quả Permit, dữ liệu hiện hành | Ghi/đọc đúng phạm vi và kiểm tra lại điều kiện dễ thay đổi |

Nguyên tắc cốt lõi: **đầu vào của client có thể chọn đối tượng để yêu cầu, nhưng không tự chứng minh ai là principal hoặc họ có quyền gì**.

## 4. Xác thực danh tính trước khi xác định principal

### Access token dạng JWT

Nếu API nhận JWT, tầng authentication có trách nhiệm kiểm tra theo hợp đồng issuer và phương thức cấp token:

- **Chữ ký và thuật toán:** xác thực signature bằng khóa đáng tin; áp dụng allowlist thuật toán, không tin mù trường `alg` hoặc `kid` do token quyết định.
- **Issuer (`iss`):** chỉ chấp nhận issuer được cấu hình cho ứng dụng/tenant theo hợp đồng.
- **Audience (`aud`):** token phải dành cho **API hiện tại**, không nhận token của dịch vụ khác.
- **Thời gian:** kiểm `exp`, `nbf` và thời gian hợp lệ với khoảng lệch đồng hồ đã quy định.
- **Loại token và token profile:** phân biệt access token với ID token hoặc token dùng cho mục đích khác theo chuẩn của hệ thống; không chấp nhận ID token làm access token nếu không có thiết kế đúng.
- **Revocation/session:** áp dụng chính sách vô hiệu hóa cần thiết; chữ ký đúng không chứng minh user hoặc membership còn hoạt động.
- **Scope/claim:** chỉ diễn giải claim phù hợp nguồn tin cậy và hợp đồng; role trong token có thể cũ hoặc thuộc tenant khác.

Ví dụ **đã qua bước xác thực**, thư viện authentication trả về cấu trúc chuẩn hóa:

```ts
type AuthenticatedIdentity = {
  kind: "human" | "service";
  issuer: string;        // Issuer đáng tin, đã kiểm tra.
  subject: string;       // Subject có nghĩa trong issuer.
  authnMethod: "session" | "jwt" | "mtls";
  sessionId?: string;
  authenticatedAt?: Date;
};
```

Phần này **không lấy `issuer`/`subject` từ body**. Với session cookie, server tra session store hoặc kiểm chứng session ticket trước khi tạo identity. Với service, identity có thể đến từ chứng thư mTLS hoặc workload federation token đã được kiểm tra.

### Email và tên hiển thị không phải khóa principal an toàn

Không nên xác định principal chỉ bằng email:

```text
Sai:
  principal = users.findByEmail(request.body.email)

Đúng về hướng tiếp cận:
  identity = authenticate(request)
  principal = identityMappings.findByIssuerAndSubject(
    identity.issuer, identity.subject
  )
```

Email có thể thay đổi, được tái sử dụng, chưa được xác minh hoặc trùng trong dữ liệu nhập. Cặp `(issuer, subject)` giúp tránh nhầm hai user có cùng chuỗi `sub` từ hai Identity Provider khác nhau. Với service, sử dụng định danh workload và trust domain tương ứng, không giả lập email của con người.

### Header do gateway đính kèm

Một số kiến trúc đặt authentication ở API gateway rồi chuyển `X-Authenticated-User` cho backend. Điều này chỉ đáng tin nếu:

1. Backend **không nhận trực tiếp** header giả từ Internet hoặc các service không đáng tin.
2. Gateway xóa/ghi đè header client trước khi gắn identity đã kiểm chứng.
3. Kết nối gateway–backend được xác thực, ràng buộc service identity và chống giả mạo.
4. Backend có hợp đồng rõ với gateway về issuer, subject, tenant và thời hạn xác thực.

Nếu thiếu các điều kiện này, header không phải bằng chứng xác thực. Mặc định tốt là server ứng dụng trực tiếp kiểm tra session/token hoặc chỉ tin một proxy identity đã được ràng buộc bằng cơ chế bảo vệ end-to-end.

## 5. Ánh xạ identity sang principal nội bộ

Giả sử tổ chức sử dụng hai IdP:

```text
Identity 1: (iss="https://idp-a.example", sub="109")
Identity 2: (iss="https://idp-b.example", sub="109")
```

Hai identity **khác nhau**, dù `sub` bằng nhau. Server nên tra bảng ánh xạ danh tính có khóa logic theo issuer và subject, sau đó kiểm tra account còn hoạt động.

| Trạng thái mapping | Hành vi an toàn |
| --- | --- |
| Tìm đúng một account active | Tiếp tục xác định tenant principal |
| Không tìm thấy account | Từ chối hoặc thực hiện onboarding được thiết kế riêng; không tự cấp quyền |
| Account bị disabled/suspended | Không tạo principal có quyền cho request hiện tại |
| Có nhiều kết quả cho cùng identity | Lỗi toàn vẹn dữ liệu; fail closed và điều tra |
| Mapping bị thay đổi đồng thời | Kiểm tra phiên bản/nguồn hiện hành theo yêu cầu nhất quán |
| Đổi issuer hoặc liên kết tài khoản | Chỉ qua workflow xác minh sở hữu và authorization riêng |

**Account linking** có rủi ro cao: không tự nối hai tài khoản chỉ vì email trùng hoặc client tự gửi `existingUserId`. Việc liên kết phải được xác nhận bằng bằng chứng mạnh phù hợp và có audit; nếu làm sai có thể trở thành chiếm đoạt tài khoản.

### Principal định danh toàn cục và principal theo tenant

Ví dụ user `account-17` hoạt động ở hai công ty:

```text
Account: account-17
  Identity: (issuer-X, subject-789)

Tenant A:
  tenantPrincipal: tp-A-17
  status: ACTIVE
  roles: [editor]
  project grants: [project-A1:write]

Tenant B:
  tenantPrincipal: tp-B-17
  status: ACTIVE
  roles: [viewer]
  project grants: [project-B2:read]
```

Không lấy role cao nhất của user ở mọi tenant làm role cho request. Khi gọi tenant B, **principal hiệu lực trong B là `tp-B-17` với quyền của B**. Role `editor` tại A không tự chuyển sang B.

## 6. Tenant selection không phải tenant authorization

Request:

```http
GET /api/tenants/tenant-B/documents/doc-B-9
Authorization: Bearer <valid-token-of-user-17>
```

`tenant-B` trong URL chỉ là **tenant mà client muốn thao tác**. Server phải kiểm:

1. Actor có danh tính đã xác thực hợp lệ.
2. Account/workload tương ứng có tenant principal đang hoạt động trong B.
3. Resource `doc-B-9` thực sự thuộc tenant B.
4. Action `document:read` được policy cho phép trên **chính object** đó.

Không tin `tenant_id` trong query/body/header làm bằng chứng membership. Một token có claim danh sách tenant cũng có thể bị lỗi thời; nếu ứng dụng yêu cầu thu hồi membership nhanh, hãy kiểm tra membership hiện hành hoặc cơ chế invalidation tương đương.

### Tenant principal là quan hệ bảo mật

Một model thông dụng:

```text
TenantPrincipal = (principalId, accountOrWorkloadId, tenantId,
                   membershipStatus, roles, grants, version)
```

**Version** có thể dùng để quản lý cache/invalidation. Nhưng nếu version trong token không được đối chiếu với nguồn hiện hành hoặc bị thiếu tenant binding, nó không tự giải quyết thu hồi quyền.

### Tenant từ custom domain hoặc token

Ứng dụng có thể chọn tenant từ hostname (`company.example.com`), URL, cookie lựa chọn workspace hoặc token. Dù nguồn nào, phải:

- Chuẩn hóa và validate tenant identifier.
- Kiểm tra hostname/route có thuộc allowlist/trust boundary hợp lệ.
- Xác minh membership theo identity đã xác thực.
- Không cho actor tự đổi tenant bằng cách thay Host/Header rồi mặc nhiên hưởng role.
- Giữ tenant binding nhất quán trong query, cache, queue, storage, audit và PDP context.

## 7. Mô hình dữ liệu xác định principal

Một mô hình PostgreSQL minh họa:

```sql
CREATE TABLE accounts (
  id UUID PRIMARY KEY,
  status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'SUSPENDED', 'DISABLED'))
);

CREATE TABLE identity_links (
  issuer TEXT NOT NULL,
  subject TEXT NOT NULL,
  account_id UUID NOT NULL REFERENCES accounts(id),
  status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED')),
  PRIMARY KEY (issuer, subject)
);

CREATE TABLE tenant_principals (
  id UUID PRIMARY KEY,
  account_id UUID NOT NULL REFERENCES accounts(id),
  tenant_id UUID NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
  entitlement_version BIGINT NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, account_id),
  UNIQUE (tenant_id, id)
);

CREATE TABLE tenant_principal_roles (
  tenant_id UUID NOT NULL,
  principal_id UUID NOT NULL,
  role_code TEXT NOT NULL,
  PRIMARY KEY (tenant_id, principal_id, role_code),
  FOREIGN KEY (tenant_id, principal_id)
    REFERENCES tenant_principals (tenant_id, id)
);
```

**Đây là schema minh họa**, chủ yếu cho human account. Một hệ thống hoàn chỉnh cần quản lý bảng `tenants`, workloads/service principals, nhiều kiểu credential, lịch sử membership, idempotent provisioning và quản lý grant theo project/object. Composite foreign key hạn chế role assignment thuộc tenant khác với principal.

### Truy vấn principal của request

Sau khi xác thực `(issuer, subject)` và tenant trong route, có thể xác định membership:

```sql
SELECT
  tp.id AS tenant_principal_id,
  tp.tenant_id,
  tp.entitlement_version
FROM identity_links AS il
JOIN accounts AS a
  ON a.id = il.account_id
JOIN tenant_principals AS tp
  ON tp.account_id = a.id
WHERE il.issuer = :verified_issuer
  AND il.subject = :verified_subject
  AND il.status = 'ACTIVE'
  AND a.status = 'ACTIVE'
  AND tp.tenant_id = :requested_tenant_id
  AND tp.status = 'ACTIVE';
```

Role và grant được tải bằng `(tenant_id, tenant_principal_id)`, không chỉ `principal_id` nếu hệ thống có định danh không toàn cục. Query trả không có dòng nghĩa là **không có principal phù hợp cho tenant/request**; không tự tạo principal có role mặc định mạnh.

### Tách service identity khỏi human account

Nếu workload được xác thực bằng mTLS hoặc service token, nên có bảng/nguồn mapping dành cho service với khóa định danh workload đáng tin, như trust domain và service subject. Không nhét tất cả workload vào bảng user bằng email giả rồi cấp `admin` để tiện tích hợp. Quyền của service cần giới hạn action, tenant, audience và dữ liệu được phép thao tác.

## 8. Mã TypeScript: resolver tin cậy phía server

Ví dụ mô hình dữ liệu:

```ts
type VerifiedIdentity = {
  kind: "user" | "service";
  issuer: string;
  subject: string;
  authenticatedAt: Date;
};

type PrincipalContext = {
  actor: {
    kind: "user" | "service";
    accountOrWorkloadId: string;
    issuer: string;
    subject: string;
  };
  tenantPrincipal: {
    id: string;
    tenantId: string;
    entitlementVersion: number;
    roles: readonly string[];
  };
  request: {
    tenantId: string;
  };
};

async function resolvePrincipal(
  req: Request,
  requestedTenantId: string
): Promise<PrincipalContext> {
  // Hàm authentication phải thật sự kiểm session/token/mTLS,
  // không nhận thông tin identity từ body/header không đáng tin.
  const identity: VerifiedIdentity =
    await authentication.requireVerifiedIdentity(req);

  // Có thể là accountId của user hoặc workloadId của service.
  const actor = await identityRepository.findActive({
    kind: identity.kind,
    issuer: identity.issuer,
    subject: identity.subject
  });
  if (!actor) throw new ForbiddenError();

  // Tenant client chọn chỉ là requested scope; không chứng minh membership.
  const member = await tenantPrincipals.findActive({
    tenantId: requestedTenantId,
    actorId: actor.id,
    actorKind: identity.kind
  });
  if (!member) throw new ForbiddenError();

  const roles = await tenantRoles.findActiveForPrincipal({
    tenantId: requestedTenantId,
    tenantPrincipalId: member.id
  });

  return {
    actor: {
      kind: identity.kind,
      accountOrWorkloadId: actor.id,
      issuer: identity.issuer,
      subject: identity.subject
    },
    tenantPrincipal: {
      id: member.id,
      tenantId: requestedTenantId,
      entitlementVersion: member.entitlementVersion,
      roles
    },
    request: { tenantId: requestedTenantId }
  };
}
```

Các hàm `requireVerifiedIdentity`, `findActive` và `findActiveForPrincipal` là **hợp đồng minh họa**, không phải method có sẵn của TypeScript. Trong triển khai, phải kiểm soát transaction/consistency của account, membership và role nếu chúng có thể thay đổi đồng thời.

### Sử dụng resolver trong PEP

```ts
async function updateDocument(req: Request, res: Response) {
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input = validateDocumentUpdate(req.body); // Allowlist title/body.

  const principal = await resolvePrincipal(req, tenantId);

  // Không đọc resource bằng ID rồi "chữa" tenant ở phía sau.
  const resource = await documents.findOne({
    tenantId,
    documentId
  });
  if (!resource) throw new NotFoundError();

  const decision = await pdp.evaluate({
    subject: {
      principalId: principal.tenantPrincipal.id,
      actorId: principal.actor.accountOrWorkloadId,
      tenantId,
      roles: principal.tenantPrincipal.roles
    },
    action: "document:update",
    resource: {
      id: resource.id,
      tenantId: resource.tenantId,
      ownerPrincipalId: resource.ownerPrincipalId,
      state: resource.state,
      version: resource.version
    },
    context: {
      tenantId,
      authnKind: principal.actor.kind
    }
  });

  // PDP timeout/error hoặc response không hợp lệ: fail closed.
  // Obligations bắt buộc nếu có phải được thực thi tại server.
  if (!isVerifiedPermit(decision)) throw new ForbiddenError();

  // Giữ các bất biến lúc cập nhật để tránh state đổi sau evaluation.
  const changed = await documents.updateIfCurrent({
    tenantId,
    documentId,
    expectedVersion: resource.version,
    expectedState: "DRAFT",
    fields: input
  });
  if (!changed) throw new ConflictError();

  await audit.record({
    actorId: principal.actor.accountOrWorkloadId,
    tenantPrincipalId: principal.tenantPrincipal.id,
    tenantId,
    action: "document:update",
    resourceId: documentId,
    result: "UPDATED"
  });
  return res.status(200).json({ id: changed.id, version: changed.version });
}
```

**Giới hạn cần bổ sung ở hệ thống thật:**

- `isVerifiedPermit` phải validate quyết định và **phân biệt DENY với lỗi PDP**, không nuốt timeout thành `PERMIT`.
- Nếu quyền dựa trên owner, ACL hoặc membership hiện hành, update/transaction phải bảo vệ **các điều kiện quyền này** chứ không chỉ `state` và `version`.
- `subject` ở ví dụ là cấu trúc **policy client riêng của ứng dụng**. Nếu dùng AuthZEN Authorization API 1.0, cần chuyển thành đối tượng `subject` có `type`, `id`, thuộc tính trong `properties` theo hợp đồng; không truyền nguyên payload bất kỳ.
- Với `audit` là nghĩa vụ bắt buộc, không phát hành dữ liệu hoặc báo commit thành công khi đường audit bắt buộc chưa đáp ứng cơ chế bền vững được quy định; có thể cần transactional outbox.
- Chỉ dùng principal đã xác thực và scope tenant của chính request; không lấy `principalId` từ `req.body` để thay principal hiện tại.

## 9. Đâu là ranh giới giữa actor, initiator và effective principal?

Một request đơn giản do user thực hiện có thể dùng:

```text
initiator = actor = tenantPrincipal(u-17, tenant-A)
```

Nhưng với tác vụ nền và ủy quyền, có thể khác:

```text
initiator: user-17 muốn xuất báo cáo tenant-A
executor actor: export-worker đã xác thực bằng workload identity
effective access: phạm vi user-17 đã ủy quyền + quyền service được phép
```

Không được mặc định `export-worker` có quyền đọc mọi dữ liệu chỉ vì chạy trên mạng nội bộ. Cần ghi rõ **who initiated, who executes, on whose behalf, within which tenant and scope**.

| Kịch bản | Principal cần xác định | Điều phải bảo vệ |
| --- | --- | --- |
| Người dùng gọi API trực tiếp | Human principal của session trong tenant | Role, membership, ACL, state |
| Service gọi service | Workload principal qua mTLS/token | Audience, service grant, tenant scope |
| Job do user khởi tạo | Worker principal + initiator/effective scope được ghi lại | Không dùng đặc quyền service để vượt quyền của initiator |
| Delegated access | Identity chủ động ủy quyền và identity đang thực hiện | Delegation hợp lệ, action/resource/expiry được giới hạn |
| Support impersonation | Nhân viên hỗ trợ và account được đại diện | Approval, SoD, lý do, audit, giới hạn thời hạn |
| Anonymous endpoint | Guest/anonymous subject theo policy công khai | Chỉ action/resource public đã định nghĩa |

### Không tin `actAsUserId` từ request

Ví dụ nguy hiểm:

```http
POST /api/documents/export
Content-Type: application/json

{"actAsUserId": "admin-1", "tenantId": "tenant-A"}
```

Nếu backend dùng `actAsUserId` làm principal hiệu lực mà không kiểm tra delegation, bất kỳ actor nào cũng có thể mạo danh admin. Một thiết kế đúng phải xác thực **initiator**, xác minh một grant ủy quyền có phạm vi và thời hạn, kiểm tra quyền thực thi `act_as` riêng rồi tạo context chứa **cả actor gốc và subject được đại diện**. Hoạt động này cần audit để điều tra.

### Khác nhau giữa “service tự làm” và “service làm thay user”

- **Service-to-service:** workload thực hiện action được cấp rõ cho service; không nhất thiết có user.
- **On-behalf-of:** service thực hiện thay user; policy có thể cần giao giữa quyền của service và quyền user/delegation.
- **Impersonation:** service/người hỗ trợ nhận quyền hành động dưới danh tính người khác theo luồng kiểm soát riêng; rủi ro cao và không nên là tính năng mặc định.

Không sao chép principal context của request trước sang request sau trong biến toàn cục, job queue hoặc connection pool.

## 10. Principal của các request nền, webhook và scheduled task

### Job bất đồng bộ

Nếu user tạo export job, thông điệp queue nên lưu đủ thông tin **đã được xác minh**:

```json
{
  "jobId": "job-91",
  "tenantId": "tenant-A",
  "initiatorActorId": "account-17",
  "initiatorTenantPrincipalId": "tp-A-17",
  "requestedAction": "document:export",
  "resourceScope": "project-A1",
  "createdAt": "2026-11-28T03:00:00Z"
}
```

Đây là payload minh họa. Worker phải xác thực **nguồn message/job** hoặc lấy job từ kho được bảo vệ, thay vì tin mọi JSON đến queue. Worker tự xác thực bằng service identity, kiểm tra scope tenant, policy revocation và resource/field-level permissions theo hợp đồng tại lúc xử lý; một principal đã bị thu hồi không được giữ quyền chỉ vì job đã được enqueue.

### Webhook từ bên thứ ba

Không xác định principal bằng email hoặc `userId` trong webhook payload. Cần xác thực chữ ký webhook hoặc phương thức authentication tương ứng, ràng buộc nguồn gửi vào **integration principal** được cấp scope và tenant. Một webhook có thể đến trễ, lặp lại hoặc không đúng tenant; kiểm tra idempotency, timestamp/nonce khi hợp đồng yêu cầu và authorization trước khi ghi dữ liệu.

### Scheduled task không có user

Với cron job định kỳ, actor là **service principal** của tác vụ đó, không phải “admin vô danh”. Credential và role nên giới hạn đúng action và resource. Khi task có nhiều tenant, không dùng quyền hệ thống bao trùm nếu có thể xử lý an toàn theo **từng tenant principal** với phạm vi cụ thể.

## 11. Principal context và vòng đời của nó

Sau khi resolver tạo `PrincipalContext`, backend có thể chuyển nó qua middleware/service call trong cùng request. Nhưng cần xác định:

- **Tính bất biến theo request:** không cho code nghiệp vụ tùy ý sửa `tenantId`, `roles` hoặc `actorId`.
- **Thời hạn sử dụng:** context là kết quả xác định tại một thời điểm, không phải giấy phép vô hạn cho worker chạy nhiều ngày sau.
- **Request isolation:** async-local context hoặc dependency injection phải tránh rò từ request A sang B.
- **Tenant binding:** query, cache, storage key và log phải giữ đúng tenant context.
- **Delegation provenance:** khi có ủy quyền, giữ actor gốc, effective subject, grant ID và thời hạn.
- **Policy freshness:** khi quyền bị thay đổi, cache principal cần bị invalidation hoặc làm mới theo cam kết thu hồi.

Đặc biệt với connection pool: nếu hệ thống sử dụng Row Level Security và `SET LOCAL app.tenant_id` trong PostgreSQL, phải đặt giá trị **bên trong transaction phù hợp** và không để tenant session variable của request trước ảnh hưởng request sau.

### Cache principal theo key đầy đủ

Ví dụ key sai:

```text
principalCache["user-17"] = { tenantId: "tenant-A", roles: ["admin"] }
```

Nếu một request khác đến tenant B và cache này được tái dùng, user có thể được coi là admin sai tenant. Key và invalidation cần xét:

```text
(issuer, subject, actorKind, tenantId, entitlementVersion hoặc mốc đồng bộ)
```

Không có key duy nhất cho mọi ứng dụng; nếu account mapping, membership hoặc role thay đổi, cache cần chiến lược làm mới phù hợp. Với thao tác nhạy cảm, kiểm tra principal/quyền hiện hành ở điểm thực thi.

## 12. Các đường lỗi của principal resolution

| Sự cố | Bước phát hiện | Hành vi an toàn |
| --- | --- | --- |
| Không có credential cần thiết | Authentication | `401`; không tạo authenticated principal |
| Token hết hạn, sai issuer/audience/chữ ký | Authentication | `401` hoặc lỗi authn phù hợp |
| Client tự gửi `X-User-Id` | Trust boundary | Bỏ qua/từ chối header không có nguồn bảo đảm |
| Identity không được liên kết với account | Identity mapping | Từ chối hoặc onboarding có kiểm soát |
| Account disabled | Account lookup | Không cấp principal hiệu lực |
| Tenant principal không tồn tại | Tenant membership | `403` hoặc `404` tùy chính sách lộ thông tin |
| Membership bị suspended/revoked | Tenant membership | Không cấp quyền tại tenant |
| Role không đủ cho action | PDP authorization | `DENY`, thường `403` |
| Object thuộc tenant khác | Resource lookup / PEP | Không trả metadata ngoài quyền |
| PDP timeout | Authorization evaluation | Fail closed; lỗi 5xx phù hợp, không giả thành Permit |
| Kho principal/PIP lỗi | Resolution/evaluation | Không suy ra principal quyền cao; fail closed |
| Nhiều mapping cùng identity | Data integrity | Từ chối, cảnh báo vận hành |
| Delegation hết hạn | Delegation validation | Không dùng effective principal được ủy quyền |

**Chú ý mã HTTP:** `401` biểu thị thiếu hoặc sai authentication; `403` thường là request đã xác thực nhưng không được phép; `404` có thể dùng để ẩn sự tồn tại object; lỗi kho principal hoặc PDP thường là lỗi khả dụng (5xx) chứ không phải bằng chứng user thiếu role. Bất kể mã nào, **không tiếp tục action** khi chưa có principal và quyết định quyền hợp lệ.

### Anonymous principal có thể hợp lệ không?

Một số endpoint công khai không cần danh tính người dùng. Khi đó, hệ thống có thể tạo `anonymous` subject **cố định, có scope public rõ ràng** và áp dụng policy chỉ đọc những resource được công khai. Không biến trường hợp thiếu token trên endpoint riêng tư thành `anonymous_admin`, hoặc mặc định mọi action được phép nếu subject rỗng.

## 13. Các lỗ hổng thường xảy ra khi xác định principal

| Lỗ hổng | Kịch bản | Biện pháp |
| --- | --- | --- |
| **Impersonation qua body** | Client gửi `userId=admin` để server hành động như admin | Principal chỉ từ authentication, delegation có kiểm soát |
| **Header spoofing** | User tự gắn `X-Authenticated-User` | Zero-trust tới header; xác thực gateway/backend |
| **Issuer confusion** | Hai IdP có `sub` trùng nhau | Mapping theo `(issuer, subject)` |
| **Email takeover/linking** | Nhận email giống tài khoản cũ rồi tự liên kết | Account linking cần xác minh sở hữu và audit |
| **Tenant confusion** | Role admin tenant A bị dùng tại B | Membership/role theo tenant của request |
| **BOLA/IDOR** | Dùng ID document của người khác sau khi resolve principal | Kiểm tra đúng resource/object và tenant |
| **Confused deputy** | Service có quyền rộng xử lý thay user quyền thấp | Xác thực initiator, delegated scope và service authorization |
| **Stale membership** | User bị thu hồi role nhưng token/cache còn quyền cũ | Kiểm tra/invalidation theo yêu cầu hiệu lực thu hồi |
| **Session context leak** | Principal từ request A bị giữ trong biến dùng chung | Request isolation, không dùng global mutable state |
| **Anonymous fallback** | Authn thất bại, resolver tự tạo principal mặc định | Route private phải fail closed |
| **Untrusted workload identity** | Webhook giả service bằng tên trong payload | mTLS/token/webhook signature, source binding |
| **Cross-tenant audit leak** | Log/metrics trả thông tin principal tenant khác | Tenant-bound access và giảm dữ liệu log |
| **TOCTOU** | Membership bị thu hồi trước khi commit nhưng action vẫn chạy | Transaction/conditional authorization, định nghĩa hiệu lực |
| **Overprivileged service** | Worker có `global_admin` chỉ để chạy một job | Least privilege và scope từng tenant/action |

## 14. Kiểm toán principal resolution

Audit hữu ích nếu có thể chứng minh **ai thật sự khởi phát request** và **hệ thống đã ra quyết định dựa trên principal nào**. Ví dụ event:

```json
{
  "eventType": "authorization_request_evaluated",
  "requestId": "req-20261128-41",
  "actorKind": "user",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "decision": "DENY",
  "reasonCode": "RESOURCE_STATE_NOT_ALLOWED",
  "authnMethod": "jwt"
}
```

Nếu có delegation, audit cần bổ sung `initiatorActorId`, `executorServiceId`, `effectivePrincipalId` và ID grant ủy quyền. Dữ liệu ghi log nên được kiểm soát, không chứa raw token, private key, cookie, mTLS certificate đầy đủ hoặc PII không cần thiết. Việc log subject từ identity provider cũng có thể là dữ liệu cá nhân: cần retention và quyền đọc thích hợp.

**Không dùng audit làm bằng chứng duy nhất của enforcement.** Event ghi `DENY` không bảo đảm database chưa bị ghi nếu code cập nhật trước khi kiểm tra quyền. Bộ kiểm thử phải nhìn vào side effect thực tế.

## 15. Ma trận kiểm thử xác định principal

Thiết lập môi trường:

- User Lan có identity `(issuer-X, sub=17)`, account `a-17`; tenant principal `tp-A-17` có `editor` tại A và `tp-B-17` có `viewer` tại B.
- User Minh có identity `(issuer-Y, sub=17)` **khác người** với Lan dù `sub` trùng.
- Tenant A có `doc-A-1` ở `DRAFT`; tenant B có `doc-B-1`.
- Service `export-worker-A` có quyền `document:export` hạn chế ở tenant A.
- Resolver giả lập có thể trả identity mapping lỗi, membership revoked và cache stale.

| Ca kiểm thử | Tình huống | Kỳ vọng |
| --- | --- | --- |
| User hợp lệ | Lan đăng nhập issuer X, gọi tenant A | Resolve `tp-A-17`, không nhầm B |
| Chuyển tenant | Lan gọi tenant B | Resolve `tp-B-17` với `viewer`, không dùng `editor` của A |
| Issuer trùng `sub` | Minh dùng issuer Y, `sub=17` | Resolve account của Minh, không phải Lan |
| Sai chữ ký | JWT bị sửa payload | Authentication từ chối; không tạo principal |
| Sai audience | Token dành cho API khác | Từ chối, không cấp quyền |
| Token hết hạn | `exp` đã qua | Không tạo authenticated principal |
| ID token thay access token | Gửi token sai profile | Không chấp nhận khi hợp đồng API yêu cầu access token |
| Giả role | Client gửi `roles=["admin"]` | Resolver bỏ qua; role lấy từ server |
| Giả header | Client gửi `X-Authenticated-User=admin` | Không được sử dụng nếu không qua trust boundary |
| Giả tenant | Body gửi `tenantId=B` trong request URL A | Không thay principal tenant theo body |
| Không membership | Actor gọi tenant không tham gia | `DENY`, không tạo auto-admin |
| Membership suspended | Lan bị suspended ở A | Không resolve principal active |
| Account disabled | Account Lan bị vô hiệu hóa | Từ chối dù token còn hạn |
| Resource ngoài tenant | Lan gọi doc B trong URL tenant A | Không load/ghi/tiết lộ doc B |
| Principal service hợp lệ | Worker chứng minh workload identity A | Chỉ có scope action/tenant của service |
| Service giả | Webhook ghi `service=export-worker-A` trong body | Không coi là principal khi chưa xác thực webhook |
| Confused deputy | Worker dùng quyền rộng để export giúp viewer | Không vượt quyền initiator/delegation |
| Delegation hết hạn | Request on-behalf-of dùng grant expired | Từ chối |
| Impersonation qua userId | Client truyền `actAsUserId=admin` | Không đổi effective principal |
| Cache cross-tenant | Cache có admin principal A, request B | Không dùng lại principal/quyền A |
| Role bị thu hồi | Role bị xóa trước hành động | Không dùng role stale ngoài cam kết thu hồi |
| Principal store timeout | Không thể đọc identity mapping/membership | Fail closed; lỗi hạ tầng phù hợp |
| Duplicate mapping | Identity ánh xạ đến hai account bất hợp lệ | Không chọn ngẫu nhiên, báo lỗi dữ liệu |
| Anonymous public | Không token, gọi tài nguyên public theo policy | Chỉ quyền public được cấu hình |
| Anonymous private | Không token, gọi API private | `401`, không mặc định tạo principal có quyền |
| Context leak | Hai request đồng thời với user/tenant khác nhau | Không rò actor/tenant giữa requests |
| Audit | Có actor, principal, tenant, action, decision | Log có provenance đúng, không chứa secret |

### Kiểm thử bất biến theo subject – tenant – resource

Một cách viết property test:

```text
For each request R:
  identity = AuthenticatedIdentity(R)

  Nếu identity không đáng tin:
    không có authenticated principal và không có protected side effect.

  Nếu principal.tenantId != requestedTenantId
     hoặc principal.status != ACTIVE:
    không có PERMIT dựa trên principal đó.

  Nếu resource.tenantId != principal.tenantId:
    không truy cập, ghi hoặc lộ resource ngoài quyền.

  Nếu PDP không trả PERMIT hợp lệ:
    không phát dữ liệu hoặc side effect cần bảo vệ.
```

Nên thực thi kiểm thử ở nhiều đường vào: REST, GraphQL, message consumer, scheduled task, webhook, bulk operation và export job. Khi một controller đã xác định principal đúng nhưng một worker lấy principal từ JSON chưa xác thực, **hệ thống vẫn tồn tại lỗ hổng**.

## 16. Những nhầm lẫn cần tránh

**“Đã đăng nhập = có quyền.”** Authentication xác nhận identity; resolver xác định principal; policy mới quyết định quyền.

**“Có `sub` là đủ.”** Cần issuer và các claim/credential đã xác thực; `sub` có thể trùng giữa các IdP.

**“`tenantId` trong URL/token xác định quyền tenant.”** Tenant request không chứng minh membership. Cần tenant principal có hiệu lực.

**“Role trong JWT luôn mới nhất.”** Token có thể còn hiệu lực sau khi membership thay đổi; phải có chiến lược thu hồi và cache phù hợp.

**“Admin là role toàn cục.”** Admin tại một tenant không tự là admin tại tenant khác; quyền toàn hệ thống cần thiết kế và audit riêng.

**“Service nội bộ khỏi cần principal.”** Service cũng là actor, có credential và phạm vi quyền tối thiểu.

**“Người dùng có thể chọn identity mình muốn qua tham số.”** `actAsUserId`, `userId` hoặc `X-User-Id` từ client không phải bằng chứng ủy quyền.

**“Resolve principal xong thì không cần kiểm resource.”** PEP vẫn phải kiểm action, resource, state, ACL và tenant rồi thực thi kết quả an toàn.

**“Có kết quả Allow trước đó thì dùng mãi.”** Principal, entitlement, resource và policy thay đổi theo thời gian; cache và request dài cần chiến lược nhất quán.

## 17. Checklist triển khai

- Authentication đã kiểm đúng credential/session/token profile, issuer, audience, signature và thời gian chưa?
- Có phân biệt rõ `identity`, `actor`, `tenant principal`, `effective principal` và `policy subject` không?
- Identity mapping có khóa theo issuer–subject hoặc định danh workload có trust domain không?
- Account linking có quy trình chứng minh sở hữu, không tự hợp nhất theo email không?
- Tenant từ URL/host/claim có được xem chỉ là **requested scope**, rồi kiểm membership theo actor không?
- Principal status, role và grant có được đọc từ nguồn server và xét thu hồi quyền không?
- Query principal/role có ràng buộc đúng tenant và có cơ chế tránh cache cross-tenant không?
- Principal của service, webhook và background job có được xác thực và giới hạn quyền độc lập không?
- Khi ủy quyền/on-behalf-of, có lưu cả initiator, executor, effective principal, scope, expiry và audit không?
- PEP có kiểm đúng action/resource và áp dụng RBAC, ABAC, ACL, tenant, obligations tại server không?
- Khi principal store/PDP lỗi, hệ thống có fail closed thay vì tự tạo principal mặc định không?
- Audit có ghi đúng actor, tenant principal, tenant, action và decision mà không lộ credential không?
- Tests đã bao phủ token giả, issuer collision, tenant switching, membership revoked, impersonation, cache leak và side effect chưa?

## Tổng kết

**Xác định principal** là bước bản lề của **request lifecycle**: từ thông tin xác thực đã được kiểm chứng, hệ thống ánh xạ đến actor/account đáng tin và principal hiệu lực trong **đúng tenant**, rồi mới đánh giá **subject – action – resource – context**. Principal không phải role, không phải email, không phải `userId` do client gửi và cũng không phải quyết định `PERMIT`. Khi xác định principal đúng cho human, service và delegation; duy trì tenant isolation; xử lý quyền bị thu hồi, cache, lỗi phụ thuộc và request bất đồng bộ; đồng thời thực thi chính sách tại server và kiểm thử các đường giả mạo, hệ thống có nền tảng vững chắc cho **RBAC, ABAC, object-level authorization, least privilege và deny by default**.
