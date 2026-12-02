# Tenant principal: danh tính có phạm vi tenant

Trong ứng dụng nhiều tổ chức (**multi-tenant**), cùng một người có thể là quản trị viên của tổ chức A, thành viên chỉ đọc của tổ chức B và hoàn toàn không thuộc tổ chức C. Một dịch vụ nền cũng có thể được cấp quyền xử lý dữ liệu của một tenant mà không được mặc nhiên truy cập tenant khác. Nếu hệ thống chỉ lưu `userId` và một `role` toàn cục, các trường hợp này rất dễ bị xử lý sai.

**Tenant principal** là cách biểu diễn một chủ thể được hệ thống phân quyền nhận diện **trong phạm vi của một tenant cụ thể**. Nó giúp hệ thống trả lời: *“Danh tính đã xác thực này đang hành động với tư cách nào trong tenant nào, và tư cách đó có những quyền gì?”*

Bài thuộc chương **Subject và principal** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung tập trung vào quan hệ giữa subject, principal, tenant, vai trò và quyền truy cập ở cấp đối tượng; từ đó kết nối authentication với quyết định authorization trong API, chính sách RBAC/ABAC, dữ liệu và kiểm toán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **identity**, **subject**, **principal**, **tenant** và **tenant principal** mà không nhầm tenant ID với bằng chứng cấp quyền.
- Giải thích vì sao một danh tính có thể có nhiều tenant principal với vai trò, trạng thái và quyền khác nhau.
- Tạo ngữ cảnh ủy quyền đáng tin cậy từ danh tính đã xác thực và tư cách thành viên được kiểm chứng ở server.
- Áp dụng **tenant isolation**, RBAC, ABAC và kiểm tra quyền trên đúng object trong vòng đời request.
- Thiết kế lược đồ dữ liệu, API và nhật ký kiểm toán có gắn phạm vi tenant và principal.
- Nhận diện, kiểm thử các lỗi như IDOR/BOLA, vượt tenant, nhầm lẫn danh tính service, quyền cũ và **confused deputy**.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Identity** (danh tính) | Hồ sơ danh tính được nhận diện bởi hệ thống xác thực; trong hệ thống liên kết cần cả **issuer** và định danh của issuer | `(issuer=login.example, sub=user-17)` |
| **Subject** (chủ thể) | Thực thể gửi yêu cầu hoặc được xem xét trong một quyết định cấp quyền | Người dùng đã đăng nhập, workload, API client |
| **Principal** | Biểu diễn của một actor mà hệ thống bảo mật đã nhận diện để gán quyền và thực thi chính sách | Principal của `user-17` hoặc `service-exporter` |
| **Tenant** | Ranh giới tổ chức/khách hàng cho dữ liệu, thành viên và chính sách | `tenant-A`, `tenant-B` |
| **Tenant principal** | Biểu diễn của principal **trong một tenant cụ thể**, thường gắn với membership, role và trạng thái | `(tenant-A, principal-A-17)` |
| **Resource** | Đối tượng được truy cập | `document-50` thuộc `tenant-A` |
| **Context** | Thuộc tính được kiểm chứng dùng trong quyết định | Tenant hiện hành, trạng thái membership, nhãn tài liệu, thời hạn quyền |

**Lưu ý thuật ngữ:** `tenant principal` không phải tên một cấu trúc dữ liệu chuẩn áp dụng giống hệt trong mọi nền tảng. Tùy kiến trúc, nó có thể là bản ghi membership, principal được provision trong tenant, hoặc một identity gắn với security context của tenant. Chẳng hạn, một số nền tảng IAM đám mây có đối tượng `service principal` được tạo trong tenant để đại diện cho ứng dụng. Bài này dùng nghĩa **khái quát về mô hình phân quyền đa tenant** và luôn chỉ rõ cách dữ liệu được xác minh.

### Tenant ID không phải tenant principal

Giả sử client gọi:

```http
GET /api/tenants/tenant-B/documents/document-50
Authorization: Bearer <token>
```

Giá trị `tenant-B` trong URL chỉ là **tenant mà client yêu cầu truy cập**. Nó chưa chứng minh người gọi được quyền hành động trong tenant B. Server phải xác thực token, tìm mối liên hệ hợp lệ giữa chủ thể và tenant B, rồi kiểm tra quyền đối với `document-50`. Nếu không tồn tại tenant principal hợp lệ, request phải bị từ chối.

Tương tự, một JWT có claim `tenant_id` hoặc một header `X-Tenant-Id` chỉ có ý nghĩa theo **hợp đồng tin cậy** của hệ thống. Định danh tenant từ client là đầu vào cần đối chiếu; claim từ issuer đáng tin cậy vẫn cần được đánh giá đúng audience, phạm vi, thời hạn và quy tắc thu hồi quyền.

## 3. Một identity có nhiều tenant principal

Ví dụ người dùng Lan đăng nhập qua nhà cung cấp danh tính và có quyền tại hai tenant:

| Danh tính xác thực | Tenant | Tenant principal | Role trong tenant | Trạng thái |
| --- | --- | --- | --- | --- |
| `(idp-1, lan-17)` | `tenant-A` | `tp-A-17` | `admin` | Active |
| `(idp-1, lan-17)` | `tenant-B` | `tp-B-31` | `viewer` | Active |
| `(idp-1, lan-17)` | `tenant-C` | Không tồn tại | Không có | Không được truy cập |

Lan vẫn có **một danh tính đăng nhập** trong ví dụ này, nhưng có **hai tư cách phân quyền** riêng biệt. `admin` tại A không biến Lan thành `admin` tại B. Việc đổi tenant trong UI phải dẫn tới một ngữ cảnh authorization khác được server xác minh.

```mermaid
flowchart TD
    I["Identity: issuer=idp-1, subject=lan-17"]
    I --> A["Tenant principal tp-A-17"]
    I --> B["Tenant principal tp-B-31"]
    A --> TA["Tenant A: admin, active"]
    B --> TB["Tenant B: viewer, active"]
    TA --> RA["Tài nguyên tenant A"]
    TB --> RB["Tài nguyên tenant B"]
    TC["Tenant C"] -. "Không có membership/ủy quyền" .-> I
```

Mô hình này có ba lợi ích:

1. **Cô lập quyền:** quyền được gắn với tenant cụ thể, không vô tình lan sang tổ chức khác.
2. **Vòng đời riêng:** một tổ chức có thể đình chỉ, thu hồi hoặc thay đổi role của thành viên mà không cần xóa tài khoản đăng nhập toàn cục.
3. **Truy vết:** hoạt động được ghi lại theo cả danh tính actor và tư cách tenant được dùng tại thời điểm thực thi.

### Định danh nên ổn định, có phạm vi và tránh va chạm

Nếu hai nhà cung cấp danh tính đều phát hành `sub=user-17`, đây **không nhất thiết là cùng một người**. Khi liên kết danh tính từ IdP bên ngoài, dùng khóa duy nhất như `(issuer, subject)` trong phạm vi hệ thống và có quy trình account linking được xác nhận. Email, tên hiển thị và số điện thoại có thể thay đổi hoặc trùng; không phù hợp làm định danh cấp quyền duy nhất.

`principalId` chỉ có ý nghĩa toàn cục nếu hệ thống **quy định và bảo đảm** tính duy nhất toàn cục. Nếu principal ID được đánh số trong từng tenant, khóa đúng là **`(tenantId, principalId)`**. Bảng quyền, cache, log và API nội bộ phải tuân thủ cùng quy tắc.

## 4. Tenant principal trong vòng đời request

Một luồng đọc tài liệu điển hình gồm:

```mermaid
flowchart TD
    R["Request: tenantId + documentId"] --> AUTH{"Xác thực session/token?"}
    AUTH -- "Sai hoặc thiếu" --> U["401 Unauthorized"]
    AUTH -- "Hợp lệ" --> ID["Actor identity đáng tin: issuer, subject, loại principal"]
    ID --> T["Chọn tenant đích từ request / ngữ cảnh đã thiết lập"]
    T --> M{"Có tenant principal active trong tenant đích?"}
    M -- "Không" --> F["403 Forbidden"]
    M -- "Có" --> P["Tải vai trò, quyền, thuộc tính từ nguồn tin cậy"]
    P --> Q{"Có quyền thực hiện action?"}
    Q -- "Không" --> F
    Q -- "Có" --> D["Truy vấn resource với điều kiện tenantId"]
    D --> E{"Resource trong tenant tồn tại?"}
    E -- "Không" --> N["404 Not Found"]
    E -- "Có" --> O{"Policy cấp object/ABAC cho phép?"}
    O -- "Không" --> N
    O -- "Có" --> X["Thực hiện, giới hạn trường trả về, audit"]
    X --> OK["200 / response phù hợp"]
```

**Bước 1 — Authentication.** Server xác minh chữ ký, issuer, audience và thời hạn token hoặc hiệu lực session; gắn actor đã xác thực vào ngữ cảnh server. Nếu chưa có danh tính hợp lệ khi API yêu cầu đăng nhập, trả `401`.

**Bước 2 — Xác định tenant đích.** Tenant có thể đến từ URL, subdomain, workspace đang chọn hoặc claim đã xác minh. Dù nguồn là gì, server phải phân biệt **tenant do request chỉ định** với **tenant mà actor có quyền dùng**.

**Bước 3 — Resolve tenant principal.** Tra cứu membership/principal trong tenant đã chọn. Kiểm tra trạng thái `active`, loại principal, thời hạn hiệu lực và những ràng buộc liên quan. Đây là bước tạo ra tư cách làm việc được phép trong tenant. Khi không có quyền trong tenant, không được mặc định dùng role toàn cục hoặc tenant đã truy cập trước đó.

**Bước 4 — Authorization chức năng.** Kiểm tra action như `document:read`, `document:update` hoặc `member:invite` dựa trên RBAC và chính sách. Vai trò `viewer` của tenant B không được tự động mang quyền quản trị tenant A.

**Bước 5 — Authorization đối tượng.** Tải tài nguyên **trong phạm vi tenant**; sau đó xét owner, ACL, phân loại, trạng thái, quan hệ cha/con và điều kiện ABAC. Có vai trò `editor` chưa chắc được sửa mọi bản ghi.

**Bước 6 — Thực thi và kiểm toán.** Server chỉ đọc/ghi dữ liệu được phép; ràng buộc tenant ở câu truy vấn và thao tác ghi. Log có thể ghi cả identity, tenant principal, tenant, action, resource, quyết định và correlation ID.

Các bước có thể được tối ưu hoặc kết hợp khi triển khai, nhưng **mọi đường dẫn tới dữ liệu/tác dụng phụ phải giữ được các bất biến cấp quyền**.

## 5. Cấu trúc dữ liệu tham khảo

Một cách biểu diễn quan hệ:

```text
identities
  identity_id
  issuer
  subject
  ...

tenants
  tenant_id
  ...

tenant_principals
  principal_id
  tenant_id
  identity_id
  principal_kind  // human | service
  role
  status          // active | suspended | revoked

documents
  document_id
  tenant_id
  owner_principal_id
  visibility

document_grants
  tenant_id
  document_id
  principal_id
  permission
```

Sơ đồ này là mô hình tham khảo. Một hệ thống thực tế có thể tách **membership**, **role assignment**, **group**, **service principal** và **ACL** thành các bảng riêng; principal cũng có thể là một thực thể được provision trực tiếp trong tenant thay vì liên kết `identity_id`. Điều cần giữ nhất quán là **khóa định danh, giới hạn tenant và quan hệ giữa quyền với tài nguyên**.

### Ví dụ ràng buộc bằng SQL

```sql
CREATE TABLE tenant_principals (
    principal_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    identity_issuer TEXT NOT NULL,
    identity_subject TEXT NOT NULL,
    principal_kind TEXT NOT NULL
        CHECK (principal_kind IN ('human', 'service')),
    role TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('active', 'suspended', 'revoked')),
    UNIQUE (tenant_id, identity_issuer, identity_subject, principal_kind),
    UNIQUE (tenant_id, principal_id)
);

CREATE TABLE documents (
    document_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_principal_id UUID NOT NULL,
    visibility TEXT NOT NULL
        CHECK (visibility IN ('tenant', 'private')),
    title TEXT NOT NULL,
    FOREIGN KEY (tenant_id, owner_principal_id)
        REFERENCES tenant_principals (tenant_id, principal_id)
);
```

Ràng buộc **foreign key ghép** ngăn một tài liệu `tenant-A` trỏ đến owner principal thuộc `tenant-B`, ngay cả khi code ứng dụng vô tình gửi sai ID. Bảng minh họa chưa bao gồm `FOREIGN KEY` của tenant, cách quản lý role tập trung, lịch sử thay đổi quyền hay index truy vấn; các yếu tố này cần bổ sung theo hệ thống thực tế.

Nếu hệ thống cho phép actor thuộc nhiều loại identity hoặc một principal có nhiều role, nên chuẩn hóa thành các bảng liên kết và quy tắc hợp nhất quyền. Không nên dùng một cột `role` để biểu diễn mọi chính sách khi nghiệp vụ đã có nhiều vai trò độc lập hoặc thuộc tính ABAC.

### Khi xóa hoặc thu hồi thành viên

Xóa cứng tenant principal có thể làm mất liên kết owner, audit và lịch sử trách nhiệm. Một lựa chọn thường dùng là **vô hiệu hóa** principal, thu hồi role/grant và giữ khóa định danh phục vụ kiểm toán theo chính sách lưu trữ. Quyền sở hữu tài nguyên có thể được chuyển giao bằng tác vụ được phân quyền riêng. Không nên xóa dấu vết cũ rồi gán một người mới vào cùng ID.

## 6. Cách hiện thực authorization ở server

Ví dụ API `GET /api/tenants/:tenantId/documents/:documentId`. Giả định authentication middleware đã xác minh danh tính và gắn actor tin cậy vào request. Repository có khả năng lọc chính xác theo tenant.

```ts
type Actor = {
  issuer: string;        // Được xác minh từ session/token
  subject: string;       // Định danh do issuer phát hành
  kind: "human" | "service";
};

type Role = "viewer" | "editor" | "admin" | "service_reader";

type TenantPrincipal = {
  id: string;
  tenantId: string;
  kind: Actor["kind"];
  role: Role;
  status: "active" | "suspended" | "revoked";
};

type Document = {
  id: string;
  tenantId: string;
  ownerPrincipalId: string;
  visibility: "tenant" | "private";
  title: string;
  body: string;
};

function mayReadDocument(principal: TenantPrincipal, document: Document) {
  if (principal.status !== "active") return false;
  if (principal.tenantId !== document.tenantId) return false;

  // Policy ví dụ: mọi vai trò được liệt kê đều đọc được tài liệu
  // dùng chung trong tenant, nhưng service_reader không xem private.
  const canReadTenantDocument: Role[] = [
    "viewer", "editor", "admin", "service_reader"
  ];
  if (!canReadTenantDocument.includes(principal.role)) return false;
  if (document.visibility === "tenant") return true;

  return principal.kind === "human" &&
    (document.ownerPrincipalId === principal.id ||
     principal.role === "admin");
}

async function getDocument(req: Request, res: Response) {
  // Chỉ dùng actor do middleware xác thực cung cấp.
  const actor: Actor = requireAuthenticatedActor(req); // nếu thiếu: 401
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  // Không lấy role/principalId từ body hoặc header do client tự đặt.
  const principal: TenantPrincipal | null =
    await principalRepository.findActiveByIdentityAndTenant({
      tenantId,
      issuer: actor.issuer,
      subject: actor.subject,
      kind: actor.kind
    });

  // Tư cách trong tenant là điều kiện bắt buộc.
  if (!principal || principal.status !== "active") {
    throw new ForbiddenError();
  }

  // Chỉ tìm tài liệu thuộc tenant đã được kiểm chứng.
  const document: Document | null = await documentRepository.findOne({
    id: documentId,
    tenantId
  });
  if (!document) throw new NotFoundError();

  if (!mayReadDocument(principal, document)) {
    // Chính sách ví dụ ẩn sự tồn tại của tài liệu riêng tư.
    throw new NotFoundError();
  }

  await audit.record({
    actorIssuer: actor.issuer,
    actorSubject: actor.subject,
    tenantId,
    tenantPrincipalId: principal.id,
    action: "document:read",
    resourceId: document.id,
    decision: "PERMIT"
  });

  // Tạo response theo allowlist trường, không serialize toàn bộ entity.
  return res.json({
    id: document.id,
    title: document.title,
    body: document.body
  });
}
```

Đây là **mã minh họa**; `Request`, `Response`, repository và exception phụ thuộc framework. Hàm `findActiveByIdentityAndTenant` phải thực sự dùng **đồng thời** issuer, subject, kind, tenant và trạng thái từ kho tin cậy. Nếu một hệ thống cho nhiều role, principal có thể cần được nạp tập quyền và áp dụng chính sách chi tiết hơn. Không lấy role trực tiếp từ token không được kiểm chứng, và không mặc định rằng token chứa role luôn phản ánh quyền mới nhất.

### Đưa giới hạn tenant vào câu truy vấn

```sql
SELECT document_id, tenant_id, owner_principal_id, visibility, title, body
FROM documents
WHERE document_id = :document_id
  AND tenant_id = :tenant_id;
```

Truy vấn `WHERE document_id = :document_id` mà bỏ tenant là nguồn lỗi phổ biến. Với list/search/export/count, phải áp dụng cùng phạm vi tenant và quyền object trên **tập dữ liệu trả về**. Với cập nhật, nên thêm điều kiện quyền và trạng thái vào `UPDATE ... WHERE` hoặc dùng transaction phù hợp để tránh thay đổi quyền giữa lúc kiểm tra và lúc ghi.

### Tenant principal có làm thay thế object authorization không?

Không. Biết Lan là `editor` tại tenant A mới giải đáp **cấp tổ chức**; vẫn phải biết Lan có được sửa đúng tài liệu `doc-50` không. Chính sách có thể yêu cầu Lan là owner, được cấp grant `document:update`, tài liệu chưa khóa và thuộc dự án Lan quản lý.

Một kiểm tra đầy đủ có thể biểu diễn:

```text
Permit(subject, "document:update", document, context) nếu:
  1. authentication xác định actor hợp lệ;
  2. actor có tenant principal active trong document.tenantId;
  3. role hoặc grant trong tenant cho phép document:update;
  4. document nằm trong đúng tenant và phạm vi dự án;
  5. policy object/ABAC thỏa owner, trạng thái và điều kiện khác.
Ngược lại: Deny.
```

## 7. Tenant principal cho dịch vụ và workload

Một principal không nhất thiết đại diện cho con người. Hệ thống đa tenant có thể có:

- **Human principal:** nhân viên, quản trị viên, đối tác đăng nhập bằng phiên người dùng.
- **Service principal / workload identity:** ứng dụng hoặc tác vụ nền gọi API bằng danh tính máy; xác thực qua client credential, chứng chỉ, workload identity federation hoặc cơ chế tin cậy tương ứng.
- **Delegated actor:** dịch vụ hành động **thay mặt người dùng** theo một ủy quyền có giới hạn; cần biết danh tính service và người dùng ủy quyền, phạm vi, đối tượng cùng thời hạn.

Ví dụ `service-exporter` được cấp tenant principal `tp-A-export` với quyền `document:export` trong tenant A. Nó không được tự động export tenant B hoặc nhận quyền `member:invite` chỉ vì chạy trên hạ tầng nội bộ.

| Thuộc tính | Human tenant principal | Service tenant principal |
| --- | --- | --- |
| Nguồn authentication | Session, OIDC, SSO, cơ chế người dùng | Client credential, workload identity, mTLS... |
| Ranh giới quyền | Tenant membership, role, grant | Tenant binding, scope, action, resource |
| Vòng đời | Mời tham gia, đổi role, suspend, rời tổ chức | Provision, rotate/thu hồi credential, disable workload |
| Audit | Ai thao tác ở tenant nào | Workload nào, tenant nào, request/job nào |
| Rủi ro đặc trưng | Nhầm role, chuyển tenant, IDOR | Credential quá rộng, confused deputy, dùng quyền hệ thống vượt tenant |

**Không đồng nhất service principal với “super admin”.** Hệ thống nên thực hiện **least privilege**: mỗi service chỉ được cấp quyền tối thiểu cần thiết theo tenant và action. Nếu một job cần xử lý nhiều tenant, hãy yêu cầu khả năng quản trị đa tenant riêng, ghi lại tenant mục tiêu tại mỗi lần thực thi, áp dụng kiểm tra độc lập thay vì dùng kết nối database bỏ qua mọi ràng buộc.

### Delegation và impersonation

Giả sử người dùng yêu cầu dịch vụ báo cáo tạo file. Dịch vụ có thể hoạt động theo một trong hai cách:

1. **Quyền riêng của service:** service principal có quyền `report:generate` cho tenant A theo chính sách hệ thống.
2. **On behalf of user:** service hành động trong phạm vi người dùng đã ủy quyền, giới hạn action/resource và thời hạn, đồng thời duy trì actor chain.

Không nên tự đặt `userId=admin` hoặc `tenantId=B` trong request nội bộ để giả danh. Nếu hệ thống hỗ trợ impersonation phục vụ vận hành, phải có quyền chuyên biệt, lý do, giới hạn thời gian, audit actor thật và actor được đại diện, cùng cơ chế thoát khỏi phiên giả danh.

## 8. Quản lý vòng đời tenant principal

Principal trong tenant thay đổi theo các sự kiện quản trị. Mỗi thay đổi cần bảo đảm **quyền mới áp dụng đúng lúc**:

| Sự kiện | Tác động tới authorization |
| --- | --- |
| **Invite / provision** | Chỉ tạo quyền khi lời mời/chính sách tổ chức và xác minh định danh đáp ứng điều kiện; email mời chưa chứng minh quyền |
| **Activate** | Membership hoạt động sau khi hoàn tất điều kiện kích hoạt |
| **Assign role/grant** | Áp dụng trong đúng tenant, lưu ai cấp và cơ sở cấp |
| **Switch tenant** | Tạo lại ngữ cảnh tenant và tra cứu quyền tương ứng; không tái dùng role của tenant trước |
| **Suspend / revoke** | Ngăn request mới theo yêu cầu hiệu lực; vô hiệu cache/session/grant thích hợp |
| **Remove / offboard** | Thu hồi quyền, xử lý ownership, giữ audit theo chính sách lưu trữ |
| **Migrate / merge identity** | Liên kết danh tính có xác minh; không tự gán quyền chỉ vì email trùng |

### Độ mới của quyền

Role trong access token hoặc cache có thể không được cập nhật ngay khi quản trị viên thu hồi quyền. Cần có chiến lược phù hợp rủi ro: token ngắn hạn, invalidation theo version, truy vấn membership hiện hành cho tác vụ nhạy cảm, cache key gồm identity + tenant + scope, và thu hồi session khi cần. “Đăng nhập vẫn còn hiệu lực” **không đồng nghĩa** “membership trong tenant vẫn còn hiệu lực”.

### Đổi owner hoặc xóa principal

Tài liệu có thể vẫn tồn tại sau khi người tạo rời tenant. Ownership và quyền quản trị tài nguyên cần quy trình chuyển giao rõ ràng. Không đổi owner bằng cách sửa `ownerPrincipalId` từ input client nếu user không có quyền chuyên biệt; không tái sử dụng principal ID cũ cho thành viên mới.

## 9. Chính sách RBAC, ABAC và quyền cấp đối tượng

**RBAC theo tenant** là cách bắt đầu dễ hiểu:

| Role trong tenant | Quyền minh họa |
| --- | --- |
| `viewer` | `document:read` với tài liệu được chia sẻ trong tenant |
| `editor` | `document:read`, `document:create`, và `document:update` khi thỏa điều kiện đối tượng |
| `admin` | Quản lý member/grant trong tenant, theo policy quản trị; không ngầm là admin toàn hệ thống |
| `service_reader` | Quyền đọc giới hạn cho workload đã được cấp trong tenant |

**ABAC** bổ sung các thuộc tính như `resource.classification`, `resource.status`, `subject.department`, `context.time`, `context.authStrength`. Các thuộc tính dùng để cấp quyền phải lấy từ nguồn đã kiểm chứng hoặc được ràng buộc bởi chính sách, không nhận tùy ý từ body.

**Object-level authorization** bổ sung owner, ACL, quan hệ project/document, quyền chia sẻ và trạng thái bản ghi. ACL của tài liệu nên chứa **tenant scope**, không chỉ `principalId`, nếu định danh có thể lặp giữa tenant hoặc do kiến trúc yêu cầu ràng buộc quan hệ.

Ví dụ:

```text
subject = identity(issuer=idp-1, sub=lan-17)
tenantPrincipal = (tenant=tenant-B, id=tp-B-31, role=viewer)
action = document:update
resource = (tenant=tenant-B, id=doc-B-7, owner=tp-B-22)
context = (membership=active, documentStatus=draft)

Kết quả: DENY vì role viewer không được phép document:update.
Đổi role thành editor chưa bảo đảm ALLOW:
còn phải xét owner/grant và các điều kiện của chính tài liệu.
```

## 10. Các rủi ro bảo mật đặc trưng

| Lỗi thiết kế | Tình huống | Biện pháp |
| --- | --- | --- |
| **Dùng role toàn cục** | Admin tenant A sửa cấu hình tenant B | Role assignment gắn tenant; kiểm tra membership đúng tenant |
| **Tin tenant do client khai báo** | Đổi `X-Tenant-Id` để đọc tenant khác | Server đối chiếu tenant mục tiêu với tenant principal tin cậy |
| **BOLA / IDOR** | Đổi `documentId` để lấy bản ghi người khác | Giới hạn truy vấn theo tenant và kiểm tra object |
| **Nhầm định danh** | Hai IdP dùng cùng `sub` hoặc email trùng | Khóa identity theo issuer/subject; account linking có xác minh |
| **Confused deputy** | Service có quyền rộng làm thay request vượt quyền user | Phân biệt service actor và delegated actor; kiểm tra scope/tenant |
| **Stale privilege** | Bị thu hồi role nhưng token/cache vẫn cho phép | TTL, version, invalidation, xác minh hiện hành cho thao tác nhạy cảm |
| **Privilege escalation qua body** | Client tự gửi `role=admin` hoặc `ownerPrincipalId` | Không trust quyền do client khai báo; field allowlist và policy riêng |
| **Rò dữ liệu qua truy vấn phụ** | API list lọc tenant nhưng export/count bỏ lọc | Dùng cùng chính sách quyền cho search, export, aggregate |
| **Cache key thiếu tenant** | Cache tài liệu của A bị phục vụ cho B | Tenant-aware cache key, kiểm tra quyền trước trả dữ liệu cache |
| **Ủy quyền xuyên tenant thiếu kiểm soát** | Một service nội bộ gọi database bằng đặc quyền hệ thống | Quyền xuyên tenant riêng, audit, giới hạn phạm vi mỗi operation |

Trong các kiến trúc có **Row Level Security (RLS)**, database có thể bổ sung một lớp ràng buộc tenant. Nhưng RLS chỉ an toàn khi tenant context được thiết lập từ nguồn tin cậy, session database không rò context giữa connection pool, các role đặc quyền không vô tình bypass và mọi đường truy cập đều được kiểm thử.

## 11. Kiểm toán tenant principal

Sự kiện truy cập hữu ích cần trả lời được: **ai** (identity thực), **dưới tư cách nào** (tenant principal), **ở tenant nào**, **làm gì**, **với đối tượng nào**, **kết quả gì**.

```json
{
  "eventType": "authorization_decision",
  "actor": {
    "issuer": "idp-1",
    "subject": "lan-17",
    "kind": "human"
  },
  "tenantId": "tenant-B",
  "tenantPrincipalId": "tp-B-31",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-B-7",
  "decision": "DENY",
  "reasonCode": "ROLE_NOT_ALLOWED",
  "correlationId": "request-123"
}
```

Với delegated access, nên ghi thêm service actor và user được đại diện theo định dạng phù hợp. Không đưa token, cookie, mật khẩu, secret hoặc toàn bộ payload nhạy cảm vào audit. Log phải có giới hạn truy cập và chính sách lưu trữ. **Audit hỗ trợ điều tra và kiểm chứng, nhưng không thay thế kiểm tra quyền tại server**.

## 12. Kiểm thử tenant principal

Chuẩn bị dữ liệu:

- Lan có `admin` tại tenant A, `viewer` tại tenant B và không là thành viên tenant C.
- Minh có `editor` tại tenant B, sở hữu `doc-B-1`.
- Tài liệu `doc-A-1` thuộc tenant A; `doc-B-1` và `doc-B-2` thuộc tenant B; `doc-B-2` ở trạng thái private.
- Workload `exporter-A` chỉ có tenant principal trong tenant A.

| Trường hợp | Hành động | Kỳ vọng |
| --- | --- | --- |
| Xác thực thiếu | Gọi endpoint cần đăng nhập | `401` |
| Membership đúng tenant | Lan đọc tài liệu chung tenant B | Cho phép nếu policy role viewer đáp ứng |
| Quyền khác nhau giữa tenant | Lan cập nhật tài liệu tại B bằng quyền admin của A | `DENY`; không có thay đổi |
| Không có tenant principal | Lan gọi API tenant C | `DENY`; không có dữ liệu C |
| Đổi ID khác tenant | GET `/tenants/B/documents/doc-A-1` | Không tìm thấy trong phạm vi B; không trả dữ liệu A |
| Đổi object cùng tenant | Lan đọc `doc-B-2` private của người khác | `DENY` theo policy object |
| Quyền bị thu hồi | Suspend membership Lan tại B rồi gửi request | Không tiếp tục cho phép theo yêu cầu thu hồi |
| Service khác tenant | `exporter-A` gọi export tenant B | `DENY` dù service chạy nội bộ |
| User cùng `sub` nhưng khác issuer | Đăng nhập từ IdP khác chưa liên kết | Không nhận quyền Lan |
| Client tự khai role | Gửi body/header `role=admin` | Không làm thay đổi quyền |
| Endpoint tổng hợp | List, search, count, export tại B | Chỉ trả số liệu/bản ghi được phép |
| Thao tác ghi cạnh tranh | Principal bị thu hồi trước commit | Không ghi vượt điều kiện; transaction/policy xử lý phù hợp |
| Đổi tenant trong UI | A → B → A | Mỗi lần dùng đúng tenant principal; không rò cache quyền |
| Audit | Cả `ALLOW` và `DENY` quan trọng | Ghi đúng identity, tenant principal, tenant, action và outcome |

Kiểm thử phải gửi request trực tiếp tới API, không chỉ xác nhận nút thao tác bị ẩn trên UI. Với mỗi ca bị từ chối, kiểm tra **response, trạng thái database, message/job được phát đi và log**: không có thay đổi hoặc rò rỉ ngoài phạm vi quyền. Cần kiểm thêm đường xử lý background, batch, nested route và API quản trị.

Một cách kiểm thử có hệ thống là lấy tích Descartes giữa **identity × tenant × role × action × resource × trạng thái membership**, chọn các ca biên quan trọng. Cùng một identity phải được kiểm ở **ít nhất hai tenant với role khác nhau** để bắt lỗi dùng quyền toàn cục.

## 13. Checklist khi thêm chức năng đa tenant

- Danh tính được xác thực từ nguồn nào? Khóa identity có gồm **issuer + subject** khi cần không?
- `tenantId` ở request là tenant đích; server đã kiểm chứng actor có tenant principal active trong tenant đó chưa?
- Role/grant được tra cứu theo **đúng tenant** hay vô tình dùng role toàn cục?
- Mọi kiểm tra resource có giới hạn tenant và quyền object/ABAC không?
- Cache, khóa unique, ACL, quan hệ owner và truy vấn SQL có gắn tenant đúng mức không?
- Có phân biệt human principal, service principal và ủy quyền thay mặt người dùng không?
- Thu hồi membership/grant có tác dụng đúng thời điểm cần thiết, kể cả token và cache cũ không?
- Có kiểm tra đường đọc, ghi, list, search, export, batch và công việc nền không?
- Audit có lưu **actor thực + tenant principal + tenant + action + kết quả**, đồng thời bảo vệ dữ liệu nhạy cảm không?
- Có kiểm thử chéo tenant, thay ID, role lệch tenant, quyền bị thu hồi và va chạm identity không?

## Tổng kết

**Tenant principal** biểu diễn một actor trong **phạm vi tenant cụ thể**, giúp một danh tính có nhiều tư cách phân quyền độc lập mà không lẫn role hoặc grant giữa các tổ chức. Authentication xác định **actor là ai**; server cần tiếp tục xác minh **actor có tenant principal hợp lệ trong tenant đích không**, rồi áp dụng **RBAC, ABAC và kiểm tra object** trước khi thực thi hành động. Khi thiết kế khóa dữ liệu, cache, ủy quyền service, vòng đời membership và audit theo cùng ranh giới tenant, hệ thống sẽ giảm đáng kể rủi ro truy cập trái phép và bảo đảm quyết định cấp quyền phản ánh đúng **subject – action – resource – context**.
