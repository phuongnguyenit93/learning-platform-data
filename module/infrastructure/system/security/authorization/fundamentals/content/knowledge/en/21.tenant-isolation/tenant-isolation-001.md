# Tenant identifier: định danh tenant và cách dùng an toàn trong phân quyền

Một ứng dụng SaaS phục vụ nhiều tổ chức trong cùng nền tảng. Mỗi tổ chức có thành viên, dự án, hóa đơn và dữ liệu riêng. Khi An đăng nhập vào tổ chức **T-ALPHA**, một request mang **tenantId=T-ALPHA** có vẻ rất bình thường. Nhưng nếu An đổi tenantId thành **T-BETA** trong URL, header hoặc JSON và API vẫn trả hóa đơn của tổ chức khác, hệ thống đã biến một **giá trị định danh** thành một **bằng chứng quyền truy cập**. Đó là lỗi thiết kế nền tảng của tenant isolation.

**Tenant identifier** là giá trị dùng để **nhận diện một tenant cụ thể** trong hệ thống nhiều tenant. Nó giúp định tuyến request, xác định nơi dữ liệu thuộc về, liên kết bản ghi, cache, job và audit. **Tenant ID không phải là secret, token hay permission.** Để thực hiện hành động trên tài nguyên tenant, hệ thống còn phải xác định subject đã xác thực, quyền/assignment ở tenant tương ứng, action được yêu cầu, resource thực sự thuộc tenant nào và những điều kiện bảo mật khác.

Bài thuộc chương **Tenant isolation** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Bài liên hệ tenant identifier với mô hình **subject – action – resource – context**, phân biệt authentication và authorization, thực hành RBAC/ABAC, quyền trên object, kiểm soát phía server, quản lý policy, audit và kiểm thử truy cập chéo tenant.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa tenant, tenant identifier và phân biệt tenant ID với user ID, organization slug, session, role hay token.
2. Giải thích vì sao tenant ID là **định danh**, không phải chứng cứ caller có quyền.
3. Phân biệt **requested tenant**, **resolved tenant**, **authorized tenant context** và **resource tenant**.
4. Thiết kế luồng lấy tenant từ path, subdomain, token, header hoặc body mà không tin dữ liệu chưa xác minh.
5. Kiểm tra tenant membership, scoped RBAC, ABAC, quan hệ resource và policy trước khi đọc/ghi.
6. Mô hình hóa **tenant_id** trong bảng, khóa, unique constraint, foreign key, JOIN và query một cách an toàn.
7. Hiểu giới hạn và cách dùng bổ sung của Row-Level Security (RLS), database role, connection pool và session context.
8. Bảo vệ list, search, cache, file, export, GraphQL, webhook, worker, job và thao tác cross-tenant.
9. Kiểm thử trường hợp đổi tenant ID, object ID, tenant slug, cache key, token và đường truy cập dữ liệu.
10. Ghi audit có đủ tenant context và xử lý thay đổi quyền, đổi slug, ngừng tenant theo nguyên tắc fail closed.

## 2. Tenant và tenant identifier là gì?

**Tenant** là một không gian quản lý và cách ly logic của khách hàng/tổ chức trong hệ thống đa tenant. Một tenant có thể là một công ty đăng ký SaaS, một trường học, một phòng khám hoặc một nhóm độc lập theo mô hình sản phẩm.

**Tenant identifier (tenant ID)** là khóa định danh tenant. Một ví dụ:

~~~text
Tenant:
  id: 11111111-1111-4111-8111-111111111111
  slug: alpha-company
  displayName: Công ty Alpha
  status: active
~~~

- **id**: Định danh nội bộ ổn định, thường là UUID hoặc một khóa khác do server quản lý.
- **slug**: Tên ngắn phục vụ URL hoặc UX; có thể thay đổi, được chuẩn hóa và ánh xạ về id.
- **displayName**: Tên hiển thị, không phù hợp làm khóa bảo mật vì có thể trùng hoặc thay đổi.
- **status**: Thuộc tính vận hành/bảo mật, ví dụ active, suspended, deleted.

Một tenant có thể có nhiều người dùng; một người dùng có thể thuộc nhiều tenant. Tenant ID xác định **đối tượng tổ chức**, không tự chứng minh user thuộc tổ chức đó.

### 2.1. Bốn thứ dễ bị nhầm

| Khái niệm | Ý nghĩa | Ví dụ | Có chứng minh quyền không? |
|---|---|---|---|
| **Tenant ID** | Định danh tenant | T-ALPHA | **Không** |
| **Tenant slug** | Bí danh/đường dẫn thân thiện | alpha-company | **Không** |
| **User/principal ID** | Định danh caller | U-17 | Chỉ định danh, còn cần AuthN/AuthZ |
| **Tenant membership** | Quan hệ caller thuộc tenant, có trạng thái | U-17 thuộc T-ALPHA | Là một yếu tố xét quyền, không đủ cho mọi action |
| **Role assignment** | Role gán cho principal trong scope | Editor tại T-ALPHA | Cấp permission ứng viên trong scope |
| **Resource.tenantId** | Tenant sở hữu tài nguyên | D-101 thuộc T-ALPHA | Dữ liệu ranh giới cần xác minh |
| **Active tenant** | Tenant được chọn cho session/request | T-ALPHA | Chỉ hợp lệ sau bước kiểm tra |
| **Token/session** | Bằng chứng/khung xác thực principal | JWT/session ID | Không tự trao mọi quyền tenant |

**Điểm cần nhớ:** Biết UUID của tenant hay nhập được slug của tổ chức khác **không đồng nghĩa** với được xem dữ liệu của tổ chức ấy.

### 2.2. Tenant có phải luôn bằng “tổ chức” không?

Không nhất thiết. Một tập đoàn có thể có nhiều tenant; một tenant có thể chứa nhiều workspace và project. Ngược lại, hệ thống B2B2C có thể có organization, reseller và tenant ở các tầng khác nhau.

Hãy định nghĩa ranh giới **tenant** bằng hợp đồng sản phẩm: ai sở hữu dữ liệu, ai quản trị membership, policy nào áp dụng và có được chia sẻ gì sang tenant khác. Không ngầm coi **companyId**, **accountId**, **workspaceId** và **tenantId** là cùng một khái niệm nếu schema không quy định.

## 3. Một bài toán xuyên suốt với hai tenant

Giả sử hệ thống quản lý dự án có dữ liệu:

| Principal | Membership/role | Scope |
|---|---|---|
| **U-17 / An** | ProjectEditor | Tenant T-ALPHA, Project P-10 |
| **U-17 / An** | ProjectViewer | Tenant T-BETA, Project P-90 |
| **U-29 / Bình** | TenantAdmin | Tenant T-ALPHA |
| **U-34 / Chi** | ProjectEditor | Tenant T-BETA, Project P-90 |
| **report-worker** | ExportJobProcessor | Các job được giao, tenant ràng buộc theo job |

Bảng tài liệu:

| Document | Tenant | Project | Owner | Trạng thái |
|---|---|---|---|---|
| **D-101** | T-ALPHA | P-10 | U-17 | draft |
| **D-102** | T-ALPHA | P-20 | U-29 | draft |
| **D-201** | T-BETA | P-90 | U-34 | draft |
| **D-202** | T-BETA | P-91 | U-70 | approved |

Một vài quyết định:

| Request | Điều kiện cần | Kết quả theo policy ví dụ |
|---|---|---|
| An sửa D-101 khi active tenant=T-ALPHA | Editor ở P-10; status draft | Permit nếu không có Deny khác |
| An sửa D-102 | Không được gán Editor ở P-20 | Deny |
| An đọc D-201 khi active tenant=T-BETA | Viewer ở P-90, quyền read phù hợp | Có thể Permit |
| An sửa D-201 khi active tenant=T-BETA | Chỉ có Viewer tại P-90 | Deny |
| An sửa D-201 nhưng gửi tenantId=T-ALPHA | Tenant thực D-201 là T-BETA | Deny/404 |
| Bình dùng TenantAdmin T-ALPHA quản lý T-BETA | Assignment không bao phủ T-BETA | Deny |

Bảng này nhấn mạnh rằng **tenant ID trong request**, **tenant ID của resource** và **scope được gán cho principal** phải được đối chiếu. Một user có nhiều tenant không được gom tất cả permission thành quyền global.

## 4. Tenant identifier nằm ở đâu?

Ứng dụng có thể nhận yêu cầu xác định tenant từ nhiều bề mặt:

| Nguồn/biểu diễn | Ví dụ | Vai trò | Rủi ro nếu tin trực tiếp |
|---|---|---|---|
| **Path** | /tenants/T-ALPHA/documents | Requested tenant | User sửa T-ALPHA thành T-BETA |
| **Subdomain** | alpha.example.test | Tenant hint/routing | Host spoofing hoặc slug không kiểm chứng |
| **Header** | X-Tenant-ID: T-ALPHA | Tenant hint | Client tự khai tenant tùy ý |
| **Query** | ?tenantId=T-ALPHA | Selector/filter | Cross-tenant enumeration |
| **JSON body** | tenantId trong POST/PATCH | Input yêu cầu | Gán resource sang tenant khác |
| **Signed token** | claim tenant_id | Context từ issuer | Claim sai scope, lỗi thời hoặc diễn giải quá rộng |
| **Server-side session** | activeTenantId | Tenant đang chọn đã lưu | Session không được kiểm tra khi đổi tenant |
| **Webhook** | account_id trong payload | Tham chiếu đối tác | Payload giả hoặc nhầm mapping |
| **Queue/job** | tenantId trong job | Scope tác vụ nền | Job bị sửa hoặc worker tin nhầm scope |
| **Database row** | documents.tenant_id | Quan hệ sở hữu thực tế | Bị thay từ input hoặc JOIN thiếu điều kiện |

**Không có quy tắc rằng tenant phải xuất hiện ở một vị trí duy nhất.** Nhưng mọi nguồn do client/đối tác cung cấp phải được xem là **yêu cầu lựa chọn**, không phải một bản cấp quyền.

### 4.1. Requested tenant khác authorized tenant

Ví dụ client gửi:

~~~http
GET /api/tenants/T-BETA/documents HTTP/1.1
Host: app.example.test
Authorization: Bearer <TOKEN_U17>
X-Tenant-ID: T-ALPHA
~~~

Có **hai giá trị tenant mâu thuẫn** giữa path và header. Ứng dụng nên có quy tắc rõ: một nguồn canonical được phép chọn tenant, các nguồn còn lại phải bỏ qua hoặc buộc trùng; không tùy tiện chọn giá trị có quyền rộng nhất. Sau đó vẫn phải kiểm tra **membership và permission** trong tenant được chọn.

### 4.2. Tenant slug trong URL

URL **/t/alpha-company/projects** thân thiện với người dùng. Server có thể resolve **alpha-company → tenant UUID nội bộ**. Nếu tenant đổi slug, không nên làm đứt quan hệ owner/foreign key trong DB.

Slug là dữ liệu công khai hoặc có thể đoán; một slug hợp lệ chưa chứng minh user thuộc tenant. Nếu cho phép alias/redirect từ slug cũ, phải tránh **tenant-name takeover** khi slug bị tái sử dụng và kiểm tra membership trên **canonical tenant ID**, không trên tên hiển thị.

### 4.3. Subdomain và Host

Nếu sản phẩm dùng **alpha.example.test**, phải kiểm tra host/domain thuộc danh sách domain được cấu hình, tránh lấy tenant context từ bất kỳ Host/X-Forwarded-Host nào client muốn khai. Trong kiến trúc sau reverse proxy, cần xác định proxy đáng tin và cấu hình xử lý forwarded headers; kể cả khi đã resolve host, API vẫn phải xác minh caller có quyền tenant.

## 5. Nguyên tắc cốt lõi: định danh không phải authorization

Một request an toàn gồm ít nhất:

1. **Authenticate:** xác định principal từ session/token đã xác minh issuer, audience, signature, expiry và những yêu cầu cần thiết.
2. **Resolve requested tenant:** chuyển ID/slug được chọn sang tenant canonical từ nguồn tin cậy.
3. **Authorize tenant context:** xác minh principal còn active, membership/delegation ở tenant đó và quyền sử dụng action tương ứng.
4. **Resolve resource:** lấy owner tenant, project/parent, status, classification từ database/service đáng tin.
5. **Authorize action trên resource:** đối chiếu RBAC/ABAC/object-level, explicit Deny, trường dữ liệu và ngữ cảnh.
6. **Enforce at server:** chỉ đọc/ghi/xuất những dữ liệu đã được Permit; thao tác ghi dùng điều kiện phù hợp.
7. **Audit:** lưu principal, tenant context, resource tenant, action, policy version và kết quả chặn/thực thi.

~~~mermaid
flowchart TD
    A["Request có tenant ID/slug"] --> B["AuthN: principal tin cậy"]
    B --> C["Resolve tenant ID canonical"]
    C --> D["Verify membership / delegation"]
    D --> E{"Authorized tenant context?"}
    E -- "Không / lỗi" --> X["Không cấp quyền, không side effect"]
    E -- "Có" --> F["Đọc metadata resource trong tenant"]
    F --> G["PDP: subject, action, object, context"]
    H["PIP: role, resource owner, ACL, tenant status"] --> G
    I["PAP: policy/version"] --> G
    G --> J{"Permit?"}
    J -- "Có" --> K["PEP: truy vấn/ghi giới hạn scope"]
    J -- "Deny/Indeterminate" --> X
~~~

**Không có bước “tenantId hợp lệ → Permit”.** Một ID có trong database chỉ xác nhận tenant tồn tại, không xác nhận caller có quyền.

## 6. Canonical tenant context ở backend

Một **tenant context** nên là đối tượng được tạo bởi **tầng tin cậy** sau khi AuthN và kiểm tra membership, thay vì một chuỗi bất kỳ lấy từ request.

Ví dụ cấu trúc:

~~~ts
type AuthenticatedPrincipal = {
  subjectId: string;
  enabled: boolean;
  sessionId: string;
};

type AuthorizedTenantContext = {
  tenantId: string;         // Canonical ID, không phải slug do client đặt
  subjectId: string;
  membershipVersion: number;
  tenantStatus: "active";
  selectedFrom: "path" | "session" | "subdomain";
  authorizedAt: number;
};

type AuthorizationContext = {
  principal: AuthenticatedPrincipal;
  tenant: AuthorizedTenantContext;
  policyVersion: string;
};
~~~

Trong triển khai thật, nên tránh cho handler tùy ý **new** một object AuthorizedTenantContext rồi coi nó đáng tin. Chỉ middleware/service chuyên trách được xây dựng context này sau khi kiểm tra, hoặc dùng loại dữ liệu/khả năng truy cập khiến code khó bỏ qua bước xác minh.

### 6.1. Các invariant quan trọng

- **principal.subjectId** lấy từ AuthN, không từ body.
- **tenant.tenantId** là ID canonical do server resolve.
- **membershipVersion** phản ánh nguồn membership đáng tin và phù hợp freshness contract.
- **tenant.status** được kiểm tra nếu tenant bị suspended/deleted.
- **resource.tenantId** phải so với context đã xác minh, trừ workflow cross-tenant rõ ràng.
- **Role assignment** có scope tenant/project; role trong tenant A không được dùng cho tenant B.
- **Context không lưu trong biến global có thể bị trộn giữa request.**

### 6.2. Single active tenant hay nhiều tenant?

Nếu API dùng một active tenant tại một thời điểm, mỗi request nên có **đúng một tenant context** và không nhận thêm tenant thứ hai qua body/filter. Nếu API được thiết kế cho quản trị nhiều tenant, cần **cross-tenant authorization riêng** với scope rõ, không dùng thủ thuật “all tenants” hay bỏ WHERE tenant_id.

Một user có thể là thành viên của T-ALPHA và T-BETA, nhưng session đang ở T-ALPHA không được tự gửi một tập ID của T-BETA rồi nhờ API xử lý với quyền của T-ALPHA.

## 7. Ví dụ TypeScript/Express: resolve và kiểm tra tenant

Giả định service cung cấp:

- **requireAuthentication** xác minh token/session và tạo principal.
- **tenantStore.resolveByKey** ánh xạ tenant ID/slug sang record canonical.
- **membershipStore** lấy membership active/version từ IAM hoặc DB tin cậy.
- **permissionStore** xác minh permission theo tenant và role assignment còn hiệu lực.
- **documentRepo** truy vấn dữ liệu trong tenant đã xác minh.
- **authorization.decide** đánh giá action trên object và context.

~~~ts
type Principal = {
  subjectId: string;
  enabled: boolean;
};

type Tenant = {
  id: string;
  slug: string;
  status: "active" | "suspended" | "deleted";
};

type Membership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  version: number;
};

type TenantContext = {
  principal: Principal;
  tenantId: string;
  membershipVersion: number;
};

type Effect = "Permit" | "Deny" | "Indeterminate";

async function resolveTenantContext(
  principal: Principal,
  requestedTenantKey: string
): Promise<TenantContext | null> {
  if (!principal.enabled) return null;

  const tenant: Tenant | null =
    await tenantStore.resolveByKey(requestedTenantKey);
  if (!tenant || tenant.status !== "active") return null;

  const membership: Membership | null =
    await membershipStore.get(principal.subjectId, tenant.id);
  if (!membership || !membership.active ||
      membership.subjectId !== principal.subjectId ||
      membership.tenantId !== tenant.id) {
    return null;
  }

  return {
    principal,
    tenantId: tenant.id,
    membershipVersion: membership.version
  };
}

app.get(
  "/api/tenants/:tenantKey/documents/:documentId",
  requireAuthentication,
  async (req, res) => {
    const principal = req.principal as Principal;
    let ctx: TenantContext | null;

    try {
      ctx = await resolveTenantContext(principal, req.params.tenantKey);
    } catch {
      return res.status(503).json({ code: "TENANT_CONTEXT_UNAVAILABLE" });
    }
    if (!ctx) return res.sendStatus(404);

    // Scope được xác minh ở server. Không tin req.query.tenantId.
    const document = await documentRepo.findMetadataWithinTenant({
      tenantId: ctx.tenantId,
      documentId: req.params.documentId
    });
    if (!document) return res.sendStatus(404);

    let effect: Effect;
    try {
      effect = await authorization.decide({
        subject: ctx.principal,
        action: "document:read",
        resource: document,
        context: {
          tenantId: ctx.tenantId,
          membershipVersion: ctx.membershipVersion
        }
      });
    } catch {
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    if (effect === "Deny") return res.sendStatus(404);
    if (effect !== "Permit") {
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    // Chỉ lấy nội dung đúng tenant sau khi có Permit.
    const content = await documentRepo.getContentWithinTenant({
      tenantId: ctx.tenantId,
      documentId: document.id
    });
    if (!content) return res.sendStatus(404);

    return res.json({
      id: document.id,
      title: content.title
    });
  }
);
~~~

**Đây là mã minh họa kiến trúc, không phải một server hoàn chỉnh.** Với hệ thống thật, **permissionStore** hoặc PDP phải đối chiếu assignment/role còn hiệu lực theo scope, xử lý revoked membership, giới hạn field trả về và ghi audit. **404** được dùng để giảm nguy cơ dò resource; hợp đồng API có thể dùng 403 cho Deny nếu không tiết lộ thông tin vượt quyền.

**Cảnh báo TOCTOU:** Membership hoặc quyền có thể bị thu hồi giữa resolveTenantContext và getContentWithinTenant. Với tài nguyên nhạy cảm, cần freshness contract, re-authorization/version fence hoặc query được gắn với snapshot/visibility hiện hành. Một context từng được xác minh không tự trở thành ủy quyền vĩnh viễn.

### 7.1. Hai ví dụ sai

~~~ts
// SAI: Có login và tenantId là cho phép đọc tenant bất kỳ.
app.get("/api/documents", requireAuthentication, async (req, res) => {
  return res.json(await db.documents.findMany({
    tenantId: req.headers["x-tenant-id"]
  }));
});

// SAI: Được gán Editor ở tenant bất kỳ là sửa document bất kỳ.
if (principal.roles.includes("Editor")) {
  await db.documents.update(req.params.documentId, req.body);
}
~~~

Cách thứ nhất tin nguồn tenant do client đặt. Cách thứ hai bỏ scope của role và thuộc tính resource. Cả hai có thể tạo truy cập chéo tenant dù caller đã đăng nhập.

## 8. Thiết kế tenant identifier: UUID, surrogate key và slug

Một ID nội bộ tốt cần:

- **Ổn định:** Không thay mỗi khi tenant đổi tên/slug.
- **Duy nhất** theo phạm vi sử dụng: tránh trùng làm JOIN/lookup nhầm tenant.
- **Có nguồn phát hành đáng tin:** Server, dịch vụ provisioning hoặc cơ chế nhất quán.
- **Không chứa quyền truy cập:** Không dùng việc biết ID để mở quyền.
- **Có quy tắc vòng đời:** Tạo mới, đổi alias, deactivate, merge/migrate hoặc xóa.
- **Được bảo vệ về toàn vẹn:** Không để caller tự sửa tenant_id của resource tùy ý.

### 8.1. UUID có bắt buộc không?

Không. Hệ thống có thể dùng UUID, UUIDv7, ULID, khóa số tăng hoặc snowflake ID tùy hạ tầng. ID ngẫu nhiên khó đoán giúp giảm enumeration nhưng **không thay thế authorization**. ID tăng tuần tự vẫn có thể dùng nếu tất cả request được kiểm tra quyền đúng.

**ID có thể bị lộ** qua URL, log, email, webhooks, exports hoặc tích hợp. Vì thế không nên coi tenant ID là secret.

### 8.2. Có nên dùng slug làm primary key không?

Thường nên tách **canonical tenant ID** khỏi slug có thể đổi. Nếu slug được dùng làm khóa duy nhất cho mọi bảng, đổi tên doanh nghiệp có thể kéo theo cập nhật nhiều foreign key và nguy cơ tái sử dụng slug. Ánh xạ slug về ID ổn định tại server giúp giảm coupling.

### 8.3. Tenant identifier và vùng lưu trữ

Một tenant có thể thuộc region/shard/database cụ thể. Có thể duy trì mapping:

~~~text
tenantId -> region -> shard -> database/schema namespace
~~~

Mapping này là **metadata định tuyến** do hệ thống quản lý, không phải quyền của caller. Nếu user gửi shardId hoặc regionId để chọn database, API không được tin chúng thay cho tenant context đã được xác minh. Kiến trúc dùng database-per-tenant vẫn cần kiểm tra membership và phân quyền trên action.

## 9. Cấu trúc dữ liệu quan hệ có tenant_id

Trong shared-database/shared-schema, nhiều bảng thường có **tenant_id** để phân biệt phạm vi dữ liệu. Một schema PostgreSQL minh họa:

~~~sql
CREATE TABLE tenants (
  id uuid PRIMARY KEY,
  slug text NOT NULL UNIQUE,
  status text NOT NULL
    CHECK (status IN ('active', 'suspended', 'deleted'))
);

CREATE TABLE tenant_memberships (
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  user_id uuid NOT NULL,
  active boolean NOT NULL DEFAULT true,
  membership_version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE projects (
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  id uuid NOT NULL,
  name text NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  owner_user_id uuid NOT NULL,
  title text NOT NULL,
  status text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects(tenant_id, id),
  FOREIGN KEY (tenant_id, owner_user_id)
    REFERENCES tenant_memberships(tenant_id, user_id)
);
~~~

Điều đáng chú ý là khóa ngoại **(tenant_id, project_id)** và **(tenant_id, owner_user_id)**. Chúng giúp bảo vệ tính toàn vẹn quan hệ: một document của T-ALPHA không thể trỏ trực tiếp đến project hoặc membership của T-BETA chỉ nhờ một project ID/user ID hợp lệ.

**Giới hạn:** Foreign key bảo đảm record membership tồn tại, không tự bảo đảm **active=true**, không cấp document:read/update và không ngăn một tài liệu bị lộ qua query sai. Logic authorization vẫn phải kiểm tra principal, action, trạng thái và quan hệ hiện hành.

### 9.1. Composite key và tính duy nhất

Với primary key **(tenant_id, id)**, documentId có thể chỉ được bảo đảm duy nhất trong từng tenant. Vì vậy, query, cache, event, log và mọi foreign key nên mang **cả tenantId và documentId** khi tham chiếu tài liệu.

Ngay cả khi dùng document UUID duy nhất toàn cục, **tenant_id vẫn cần xuất hiện ở truy vấn/quyết định** để giới hạn phạm vi truy cập. Không suy rằng global UUID giải quyết tenant isolation.

### 9.2. Unique constraint phải theo phạm vi nghiệp vụ

Một mã invoice hoặc slug project có thể chỉ cần duy nhất trong tenant. Chẳng hạn:

~~~sql
CREATE UNIQUE INDEX projects_name_per_tenant
  ON projects (tenant_id, name);
~~~

Nếu đặt unique(name) toàn cục không cần thiết, tenant A có thể bị chặn đặt tên giống tenant B, và lỗi “name already exists” có thể tiết lộ sự tồn tại của dữ liệu tổ chức khác. Ngược lại, có những tên như domain đã xác minh cần duy nhất toàn nền tảng; phạm vi unique phải theo nghiệp vụ.

### 9.3. Tenant ID trên bảng dẫn xuất

Bảng comment, attachment, invoice line, audit event và export job nên có đường liên kết tin cậy về tenant. Không chỉ giữ documentId mà thiếu tenantId khi đối tượng nguồn dùng composite key. Nếu muốn denormalize tenant_id vào bảng con, cần **constraint hoặc kiểm tra transaction** để tránh tenant con lệch tenant cha.

## 10. SQL: truy vấn giới hạn tenant và join an toàn

Một ví dụ query document cho user đã được cấp quyền xem project:

~~~sql
-- :verified_tenant_id và :verified_user_id từ principal/context tin cậy.
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN projects AS p
  ON p.tenant_id = d.tenant_id
 AND p.id = d.project_id
JOIN project_memberships AS pm
  ON pm.tenant_id = d.tenant_id
 AND pm.project_id = d.project_id
 AND pm.user_id = :verified_user_id
 AND pm.active = true
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id;
~~~

Bảng **project_memberships** là phụ thuộc minh họa: triển khai thật phải định nghĩa khóa (tenant_id, project_id, user_id), membership và permission read trên project. Query chưa xử lý classification hoặc chia sẻ riêng nếu chính sách yêu cầu; cần bổ sung.

### 10.1. JOIN thiếu tenant là nguồn lỗ hổng

~~~sql
-- SAI khi project IDs có thể trùng theo tenant hoặc data có scope:
SELECT d.*
FROM documents d
JOIN projects p ON p.id = d.project_id
WHERE d.id = :document_id;
~~~

Nếu projectId không duy nhất toàn cục, JOIN có thể nối sang tenant khác. Nếu documentId toàn cục, query vẫn thiếu ràng buộc tenant và quyền. **Mọi JOIN qua bảng có scope tenant phải kiểm tra tenant tương ứng**, hoặc dùng cấu trúc khóa bảo đảm tính đúng và review từng query.

### 10.2. Điều kiện tenant phải được kiểm tra cả khi ghi

Ví dụ cập nhật tài liệu thuộc scope của principal, với policy minh họa chỉ owner có permission update:own và status=draft mới sửa được:

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND owner_user_id = :verified_user_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, version;
~~~

Trước khi chạy, PEP vẫn phải xác nhận caller có permission **document:update:own** đúng tenant và object; SQL chỉ bảo vệ thêm các điều kiện có thể ghi trực tiếp. Nếu 0 hàng cập nhật, không báo success. Có thể trả 404/403/409 theo contract, không tiết lộ trạng thái object ngoài quyền.

### 10.3. Tenant filter chưa đủ

~~~sql
SELECT * FROM documents
WHERE tenant_id = :verified_tenant_id;
~~~

Câu query có thể chặn cross-tenant, nhưng vẫn lộ tài liệu **giữa hai user trong cùng tenant** nếu policy chỉ cho đọc object do họ sở hữu hoặc được chia sẻ. Tenant isolation là một lớp của authorization, **không thay object-level**.

### 10.4. Query parameter hóa không thay authorization

Parameterized SQL giúp chống injection, nhưng một query an toàn cú pháp vẫn có thể bị BOLA nếu dùng tenantId do caller tự chọn. Cần cả input validation, principal verification, scope/tenant authorization và điều kiện resource.

## 11. RLS trong PostgreSQL và tenant context của database

Row-Level Security (RLS) có thể bổ sung hàng rào ngăn đọc/ghi cross-tenant trong shared schema. Ví dụ:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

-- Chỉ minh họa role ứng dụng không BYPASSRLS/superuser.
CREATE POLICY documents_tenant_policy ON documents
FOR ALL
USING (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
);
~~~

Mặc định nếu giá trị app.tenant_id không có, điều kiện không tạo Permit. Nhưng một chuỗi không hợp lệ có thể làm câu SQL lỗi; đó là lỗi từ chối truy vấn chứ không phải quyền mở. Server phải validate ID và quản lý context trước khi gọi DB.

### 11.1. Gắn tenant context trong transaction

~~~sql
BEGIN;

-- app.tenant_id phải đến từ AuthorizedTenantContext của server.
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, title
FROM documents
WHERE id = :document_id;

COMMIT;
~~~

Tham số **true** trong set_config giới hạn cấu hình cho transaction. Với connection pool, đặt context theo transaction giúp tránh giữ tenantId của request trước trong session. Cần đảm bảo **mọi đường truy vấn, kể cả worker và ORM**, thiết lập context nhất quán; connection không có tenant context phải fail closed.

### 11.2. Giới hạn bảo mật của custom session variable

**Một custom setting như app.tenant_id không phải cơ chế chống kẻ có thể thực thi SQL tùy ý bằng cùng credential.** Caller có SQL injection đủ mạnh có thể thay đổi setting hoặc chạy query khác. RLS dựa trên setting hữu ích để giảm lỗi lập trình, nhưng còn cần:

- Giảm nguy cơ SQL injection và quyền chạy SQL tùy ý.
- Database role tối thiểu, không có **BYPASSRLS** và không phải superuser.
- Hiểu sự khác nhau giữa owner/table owner và **FORCE ROW LEVEL SECURITY**.
- Kiểm tra các policy permissive/restrictive vì nhiều policy có thể kết hợp theo OR/AND.
- RLS phù hợp owner/share/action khi chính sách cần; tenant_id đơn thuần không đủ.
- Tenant context được khởi tạo từ principal đã xác minh và quản lý đúng trên connection pool.

Không tuyên bố “đã dùng RLS nên không cần PEP ở API”. Phân quyền chức năng, field-level, audit và bảo vệ job vẫn là trách nhiệm của service.

### 11.3. Database-per-tenant có giải quyết hết không?

Mô hình **mỗi tenant một database/schema** có thể giảm một số lỗi query nếu kết nối đã định tuyến đúng. Nhưng nếu service chọn database theo tenantId do caller tự gửi mà không kiểm tra membership, hệ thống vẫn có thể truy cập tenant khác. **Isolate storage** không thay **authorize tenant selection**.

## 12. Tenant identifier ở đường đọc, list, search và count

Bảo vệ endpoint detail không đủ nếu list/search/count trả dữ liệu ngoài phạm vi.

Một API list cần:

- Xác thực principal và authorized tenant.
- Lọc theo **tenant của bản ghi**.
- Lọc tiếp theo object-level visibility: project membership, owner, share, classification.
- Áp dụng filter trước pagination.
- Tính count, facet, aggregate và autocomplete trên **cùng tập được phép** hoặc tập được định nghĩa rõ hơn.
- Trả field được phép theo field policy.

~~~sql
-- Bảng document_shares chỉ là mô hình minh họa.
SELECT d.id, d.title
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND (
    d.owner_user_id = :verified_user_id
    OR EXISTS (
      SELECT 1
      FROM document_shares AS s
      WHERE s.tenant_id = d.tenant_id
        AND s.document_id = d.id
        AND s.subject_id = :verified_user_id
        AND s.permission = 'read'
        AND s.revoked_at IS NULL
    )
  )
ORDER BY d.id
LIMIT :validated_page_size;
~~~

**Lưu ý về permission:** Query minh họa predicate object-level owner/share, nhưng ứng dụng còn phải kiểm tra caller có quyền **read:own** hoặc **read:shared** tương ứng trước khi bật từng nhánh. Chỉ là owner hoặc có bản ghi share không nên thay permission nếu policy yêu cầu cả hai.

### 12.1. COUNT và facet là dữ liệu

Một user chỉ được xem 12 tài liệu nhưng dashboard trả **totalDocuments=900** của tenant có thể tiết lộ số liệu ngoài quyền. Nếu tenant cũng là dữ liệu nhạy cảm, thống kê cross-tenant càng nghiêm trọng. Áp dụng tenant/object visibility lên COUNT, facet, search suggestion và cả tính toán nền.

### 12.2. Search index

Search engine có thể giữ document đã chuyển tenant, bị thu hồi share hoặc đổi classification. Kết quả cần được lọc/tái xác minh với source phù hợp trước khi trả title/snippet. Đặt tenantId trong index filter giúp giới hạn phạm vi, nhưng nếu tenantId từ client chưa xác minh hoặc index stale, chưa đủ.

### 12.3. Pagination cursor

Cursor có thể chứa tenantId, documentId hoặc timestamp. Cần chống sửa đổi hoặc xác minh cursor ràng buộc với principal, authorized tenant, filter và thời hạn. Cursor được ký vẫn không thay thế query-scoping; một cursor có chữ ký đúng không được dùng ở tenant khác nếu policy không cho.

## 13. Cache key và nguy cơ trộn tenant

Một lỗi nguy hiểm là cache document chỉ theo documentId khi ID chỉ duy nhất **trong tenant**:

~~~text
cache key SAI:
  document:D-101

cache key có scope:
  document:T-ALPHA:D-101
~~~

Với response được cá nhân hóa hoặc có trường nhạy cảm, chỉ thêm tenant chưa đủ:

~~~text
permission-aware response cache:
  principalId + tenantId + resourceId + action
  + visibilityScope + policyVersion + relevantAttributeVersions
~~~

Phải xác định TTL, invalidation và khả năng thu hồi quyền. Nếu cache toàn bộ record rồi lọc tại nơi khác, bảo đảm lớp lọc không bao giờ bị bypass; với dữ liệu nhạy cảm có thể tránh shared response caching.

### 13.1. HTTP cache/CDN

Một URL như **/api/documents/D-101** có thể giống nhau giữa tenants; CDN hoặc reverse proxy nếu không phân biệt tenant/principal có thể trả response của tenant A cho tenant B. Dùng cache policy **private/no-store** cho dữ liệu riêng tư hoặc thiết kế cache partition/Vary đáng tin; không đặt token/PII vào cache key/log không an toàn.

### 13.2. In-memory và ORM identity map

Một singleton repository, DataLoader hoặc ORM cache toàn cục theo ID có thể trộn object thuộc tenant khác. Cần request scope hoặc composite key, tránh để một request mang tenant context A tái sử dụng instance đã nạp ở tenant B.

### 13.3. Cached authorization decision

Không cache **Permit document:read** theo resourceId đơn lẻ. Quyết định quyền phụ thuộc subject, action, tenant, resource, policy và thuộc tính có thể thay đổi. Sau revoke membership hoặc chuyển owner, cached Permit phải hết hiệu lực trong giới hạn được phê duyệt.

## 14. GraphQL và nested IDs

Một GraphQL API có thể cho phép query:

~~~graphql
query {
  document(id: "D-201") {
    id
    title
    project {
      id
      name
    }
  }
}
~~~

Nếu resolver **document(id)** chỉ tra bản ghi theo ID toàn cục, token của U-17 có thể đọc D-201 dù active tenant T-ALPHA. Cần:

1. Resolve principal và authorized tenant context.
2. Query document theo ID **và tenant** hoặc policy quan hệ phù hợp.
3. Check document:read trên object.
4. Với nested project/owner/attachment, kiểm tra relationship và field policy khi resource con có phạm vi riêng.
5. Bảo vệ global node(id), nodes(ids), aliases, fragments và DataLoader.

### 14.1. Global ID không thay phân quyền

GraphQL Relay-style node ID hoặc base64 encoding không phải secret. Giải mã một global ID có thể cho resource type và raw ID; backend vẫn phải xác minh tenant và object. Không dùng “ID đã được encode” làm chứng cứ được cấp quyền.

### 14.2. Một query chứa object của hai tenant

Nếu GraphQL cho phép yêu cầu nhiều object cùng lúc, **mỗi object** có thể có tenant riêng. Với API single-tenant, chỉ trả item trong authorized tenant. Với API cross-tenant được phê duyệt, mỗi tenant/item phải được kiểm tra scope riêng. Không cho một Permit cho object đầu tiên mở quyền đọc object thứ hai.

## 15. File, object storage, export và BI

Tenant ID có thể xuất hiện trong storage key:

~~~text
tenants/T-ALPHA/documents/D-101/file.pdf
tenants/T-BETA/documents/D-201/file.pdf
~~~

Prefix giúp quản lý nhưng **không phải authorization**. Một signed URL hoặc object key bị lộ vẫn có thể dẫn tới đọc file nếu bucket/proxy không kiểm soát đúng.

Quy trình download an toàn:

1. Xác thực principal và authorized tenant context.
2. Resolve attachment từ metadata tin cậy, xác nhận tenant cha và document thực tế.
3. Kiểm tra action **attachment:download** và document:read/field policy liên quan.
4. Chỉ cấp link download/stream sau Permit, với phạm vi object và thời hạn thích hợp.
5. Ghi audit và có cách xử lý quyền bị thu hồi.

### 15.1. Export là hành động riêng

Có quyền xem một danh sách trong T-ALPHA không tự cấp quyền xuất toàn tenant hoặc T-BETA. Một export job cần **function-level permission**, collection scope, object-level và field-level permissions, tenant-bound query, file/result access riêng.

Nếu file kết quả được lưu dưới key có tenant ID, worker vẫn phải **xác minh actor/job scope**; không vì tên file bắt đầu bằng tenants/T-ALPHA mà biết caller được phép tải.

### 15.2. BI và warehouse

ETL và BI có thể gom dữ liệu của nhiều tenant. Tenant ID cần được bảo toàn qua lineage, join và aggregate; dashboard/report phải áp dụng tenant scope phù hợp. Nếu warehouse sử dụng shared service credential, phân quyền của người xem phải được thực thi qua BI/query layer hoặc các cơ chế row/column security được cấu hình đúng.

Không đưa tenantId do người dùng tự chọn thẳng vào SQL phân tích mà bỏ kiểm tra membership.

## 16. Background job, queue, webhook và tích hợp

Một request HTTP có thể tạo **job** chạy nhiều phút sau. Tenant context ở thời điểm tạo job không tự bảo đảm quyền vẫn còn ở thời điểm worker thực thi.

### 16.1. Job envelope có scope

Ví dụ nội dung job do server tin cậy tạo:

~~~json
{
  "jobId": "J-701",
  "action": "document:export",
  "tenantId": "T-ALPHA",
  "requestedBy": "U-17",
  "resourceScope": {
    "projectId": "P-10"
  },
  "policyVersion": "v13",
  "status": "queued"
}
~~~

Worker cần biết **job có từ nguồn tin cậy**, tenantId được server chứng thực và actor/delegation có quyền phù hợp. Nếu queue có thể nhận payload từ nhiều nguồn, phải xác thực nguồn job và tính toàn vẹn nội dung; không tin mọi object được dequeue.

### 16.2. Worker credential khác user authorization

Worker có thể dùng database credential đủ để truy vấn nhiều tenant vì nhiệm vụ vận hành. Điều đó **không cấp quyền xuất mọi tenant cho user gửi job**. Worker phải áp dụng tenant context của job đã được phê duyệt, collection/object/field policy và cơ chế reauthorization/revocation phù hợp.

### 16.3. Khi job chờ rồi user rời tenant

Một chiến lược là **re-authorize tại thời điểm chạy**. Một chiến lược khác dùng ủy quyền đã phê duyệt có scope/thời hạn và có thể thu hồi. Không dùng token/permission snapshot sống vô hạn để hợp thức hóa job chạy sau khi quyền bị thu hồi.

### 16.4. Webhook và tenant mapping

Đối tác thanh toán gửi event có accountId hoặc merchantId. Server nên:

1. Xác minh webhook signature/mTLS hoặc cơ chế trust được thỏa thuận.
2. Kiểm tra chống replay và ID event.
3. Resolve **integration account → canonical tenant ID** theo mapping nội bộ.
4. Xác minh resource được update thuộc tenant tương ứng.
5. Ghi và xử lý event idempotent; không cho payload tự chọn tenant khác.

**Không dùng body.tenantId của webhook chưa xác minh làm nguồn thẩm quyền**. Một payload hợp lệ của đối tác cũng có thể chứa account mapping lỗi thời; cần kiểm tra integration lifecycle và trạng thái liên kết.

### 16.5. API keys theo tenant

API key có thể được cấp cho integration thuộc một tenant. Cần lưu **key → principal/workload → tenant scope → permissions**, có hạn dùng và revoke. Khi dùng API key, vẫn cần action/object checks. Không lấy tenantId tự khai trong request thay cho scope gắn với key.

## 17. Mô hình phân quyền tenant theo RBAC và ABAC

Một role assignment:

~~~text
Principal U-17
Role ProjectEditor
Scope { tenantId: T-ALPHA, projectId: P-10 }
Permissions { document:read, document:update }
~~~

Yêu cầu sửa D-101 cần:

- Principal U-17 đã xác thực và enabled.
- Membership T-ALPHA còn active.
- Role ProjectEditor ở P-10, trong T-ALPHA, còn hiệu lực.
- D-101 thực sự thuộc T-ALPHA/P-10.
- Status của D-101 cho phép update, các rule object-level/field-level thỏa.
- Không có explicit Deny ưu tiên.

Nếu U-17 có role khác trong T-BETA, permission của role ấy **không được cộng** vào P-10.

### 17.1. TenantAdmin không phải GlobalAdmin

TenantAdmin được phép quản lý thành viên hoặc cài đặt **của tenant được gán**. Hệ thống không nên diễn giải tên role Admin để tự cho phép:
- Chuyển tenant tùy ý.
- Xem dữ liệu tenant khác.
- Sửa global policy.
- Cấp GlobalAdmin cho chính mình.
- Gán role ở tenant mà actor không thuộc hoặc không được ủy quyền.

Quyền quản lý role, đổi owner tenant và thao tác hỗ trợ phải được bảo vệ bằng policy riêng.

### 17.2. Cross-tenant access hợp lệ là trường hợp đặc biệt

Một số sản phẩm cho cộng tác giữa tenant hoặc quản trị hỗ trợ có ủy quyền. Khi đó cần policy rõ:

- Ai có thể yêu cầu truy cập cross-tenant?
- Tenant nguồn và tenant đích được xác định thế nào?
- Người sở hữu dữ liệu có phê duyệt không?
- Scope là object, project hay toàn tenant?
- Quyền nào được phép, thời hạn và mục đích gì?
- Có thể thu hồi tức thời không?
- Audit và dấu vết người phê duyệt thế nào?

**Không giải quyết cross-tenant sharing bằng cách bỏ điều kiện tenant_id** trên toàn API. Dùng resource sharing/delegation đã xác thực với phạm vi tối thiểu.

## 18. Tenant status và vòng đời định danh

Tenant identifier còn liên quan đến lifecycle:

1. **Provision:** Tạo tenant ID canonical và metadata, thiết lập owner/membership ban đầu qua workflow phê duyệt.
2. **Active:** Tenant phục vụ request trong policy và quota đã cấu hình.
3. **Suspended:** Chặn các action theo quy định; không chỉ ẩn tenant trong menu.
4. **Renamed:** Đổi displayName/slug nhưng giữ tenant ID ổn định.
5. **Migrating:** Chuyển shard/region/database, đảm bảo routing nhất quán.
6. **Offboarded/deleted:** Vô hiệu hóa truy cập, thu hồi token/key/job, retention và xóa dữ liệu theo chính sách.

### 18.1. Đổi slug không được đổi tenant identity

Nếu alpha-company đổi slug thành alpha-team, các document vẫn phải thuộc cùng canonical tenant ID. Một mapping slug cũ có thể còn hoạt động qua redirect, nhưng cần kiểm soát chống tái sử dụng slug không an toàn.

### 18.2. Chuyển dữ liệu giữa tenant

Một yêu cầu “move project P-10 từ T-ALPHA sang T-BETA” không phải update đơn giản **tenant_id='T-BETA'**. Nó thay ownership, membership, ACL, foreign keys, key material, cache, search index, backups, audit scope và quyền trên mọi resource con.

Cần workflow có ủy quyền của các bên, review scope, xử lý atomically hoặc bằng migration có kiểm soát và đảm bảo **không có giai đoạn resource xuất hiện trái quyền**. Mặc định API chỉnh sửa object không cho thay tenantId.

### 18.3. Xóa tenant và nguy cơ identifier reuse

Nếu tái sử dụng ID của tenant đã xóa, link, cache, job hoặc audit cũ có thể tham chiếu sang tenant mới. Tránh tái sử dụng canonical ID. Có thể đặt tombstone/retention để ngăn các reference cũ gây nhầm, tùy hệ thống.

### 18.4. Tenant key và encryption key

Một số hệ thống dùng khóa mã hóa riêng theo tenant. Tenant ID có thể dùng làm chỉ mục đến key nhưng **không chính là key bí mật**. KMS binding, permissions, key rotation và chính sách giải mã phải được kiểm soát độc lập.

## 19. Tenant ID trong HTTP response, log và telemetry

Tenant ID thường xuất hiện ở trace, metric, audit hoặc response. Nó không nhất thiết là secret, nhưng **mapping tenant ID ↔ tên khách hàng, hoạt động hoặc tài nguyên** có thể nhạy cảm.

Một audit event:

~~~json
{
  "requestId": "req-tenant-103",
  "principalId": "U-17",
  "action": "document:read",
  "requestedTenantKey": "T-BETA",
  "resolvedTenantId": "T-BETA",
  "resourceType": "Document",
  "resourceId": "D-201",
  "decision": "Deny",
  "reasonCode": "NO_TENANT_SCOPE",
  "policyVersion": "v13",
  "enforcementOutcome": "BLOCKED"
}
~~~

Log nội bộ chỉ lưu những trường cần điều tra; không trả lại cho caller thông tin tenant/resource ngoài quyền. Nếu không resolve được tenant hoặc không xác minh membership, tránh ghi giả **authorizedTenantId** — phải ghi rõ đây là requested/resolved tenant, chưa được authorize.

### 19.1. Phân biệt requested, resolved và authorized

Nên có các tên khác nhau trong audit:

- **requestedTenantKey:** Giá trị client lựa chọn.
- **resolvedTenantId:** Tenant canonical được tìm thấy từ key.
- **authorizedTenantId:** Tenant đã qua policy membership/delegation.
- **resourceTenantId:** Tenant lấy từ record thật (nếu lookup được phép).
- **executionTenantId:** Tenant áp dụng khi thực thi query/worker.

Chúng **không được lặng lẽ coi là một**. Log rõ sự khác biệt giúp phát hiện header/path mismatch hoặc PEP quên check.

### 19.2. Không log quá mức

Không log raw JWT, API key, credential DB, toàn nội dung tài liệu hoặc dữ liệu cá nhân không cần thiết. Giới hạn quyền xem audit, thời hạn lưu và mức chi tiết theo sensitivity.

### 19.3. Metric hữu ích

- Tỷ lệ Deny do tenant scope/membership mismatch.
- Số request có nhiều tenant selectors mâu thuẫn.
- Số response/query thiếu tenant filter được test phát hiện.
- Số instance PDP/PIP dùng membership version cũ.
- Cache contamination hoặc cross-tenant data access được phát hiện.
- Thời gian revoke membership có hiệu lực trên toàn PEP.
- Số job/export bị chặn vì tenant mismatch hoặc policy drift.
- Tỷ lệ tenant routing lỗi giữa regions/shards.

Một request nhầm tenant có thể là lỗi UX; không mặc định suy đây là tấn công. Cần kết hợp trace, tần suất, nhiều ID và bằng chứng khác trước khi kết luận.

## 20. 401, 403, 404 và fail closed

| Tình huống | Hành vi thường dùng | Điều bảo đảm |
|---|---|---|
| Chưa AuthN | 401/challenge phù hợp | Không trả dữ liệu tenant |
| Không có membership/scope | 403 hoặc 404 theo policy | Không xác nhận dữ liệu ngoài tenant nếu cần che |
| Tenant key không tồn tại | 404 | Không lộ mapping không cần thiết |
| Tenant bị suspended | Deny hoặc response theo trạng thái tenant | Không xử lý trái policy |
| Resource thuộc tenant khác | 404 hoặc 403 nhất quán | Không đọc/ghi resource |
| PIP/membership store không sẵn sàng | 503 hoặc Indeterminate | Không tự Permit |
| Có Permit cho action/item | 2xx theo nghiệp vụ | Đúng tenant, object, field và scope |
| Trạng thái đổi lúc ghi | 409/không cập nhật | Không dùng quyết định lỗi thời |

**Fail closed** không có nghĩa mọi trường hợp bị chặn đều trả 403. Nó nghĩa là **không thực thi nếu không có Permit hợp lệ và đủ mới**. Lỗi PIP/PDP nên được phân biệt với Deny do thiếu quyền để vận hành đúng.

### 20.1. Không trả object metadata trước quyền

Nếu caller không có membership T-BETA, response không nên tiết lộ tên tenant, owner của D-201, số project hay thông tin hóa đơn. Một lựa chọn phổ biến là 404 nhất quán cho object ngoài quyền; cần lưu ý thêm timing, count và error messages.

### 20.2. Tenant ID có thể bị dò

Rate limit và phát hiện enumeration hữu ích, nhưng ngay cả request duy nhất dùng tenant ID đã biết cũng phải bị Deny nếu thiếu quyền. ID khó đoán chỉ hỗ trợ giảm dò tìm, không thay thế AuthZ.

## 21. Những sai lầm thường gặp với Tenant identifier

### Lỗi 1: Tin X-Tenant-ID do client khai

~~~ts
// SAI: Có tenant header thì chọn dữ liệu từ tenant đó.
const tenantId = req.headers["x-tenant-id"];
return db.documents.findMany({ tenantId });
~~~

**Sửa:** Header chỉ là requested tenant; resolve + kiểm tra membership và permission.

### Lỗi 2: Tenant ID trong JWT được coi là Permit bất biến

Một claim ký hợp lệ có thể đã cũ hoặc chỉ thể hiện tenant mặc định, không phải quyền trên action/resource. **Sửa:** Kiểm tra scope/assignment và revocation theo hợp đồng.

### Lỗi 3: User có role Editor ở một tenant, được dùng ở tenant khác

**Sửa:** Role assignment phải có scope rõ; tính permission theo tenant của resource đang truy cập.

### Lỗi 4: SELECT bằng documentId nhưng quên tenant_id

**Sửa:** Dùng tenant-scoped repository/query và object-level policy, hạn chế API nội bộ findById toàn cục.

### Lỗi 5: JOIN chỉ bằng project_id khi ID có thể trùng

**Sửa:** Composite key/foreign key và JOIN theo tenant_id + ID.

### Lỗi 6: Tin tenantId của document từ payload create/update

**Sửa:** Server xác định tenantId khi tạo dựa trên authorized context; không cho PATCH đổi tenantId bằng API thông thường.

### Lỗi 7: Một shared cache key cho nhiều tenant

**Sửa:** Cache key có tenant và scope; response cá nhân hóa còn phải chứa principal/action/field/version hoặc không cache chung.

### Lỗi 8: RLS dùng session variable nhưng connection bị tái sử dụng sai

**Sửa:** Context theo transaction, không dùng session state tồn đọng; kiểm thử pool concurrency và fail closed khi thiếu setting.

### Lỗi 9: Tin RLS giải quyết cả quyền nghiệp vụ

RLS tenant không tự xác minh user có quyền approve, share hay export. **Sửa:** PEP ở service và policy function/object/field riêng.

### Lỗi 10: Worker tin tenantId từ queue

**Sửa:** Chỉ xử lý job nguồn tin cậy, bound tenant/actor/delegation; re-authorization theo contract.

### Lỗi 11: Export/search không gắn tenant filter

API detail có chặn nhưng CSV, search index hoặc COUNT lộ dữ liệu cross-tenant. **Sửa:** Áp dụng visibility predicate cho mọi đường truy cập.

### Lỗi 12: Dùng slug/tên hiển thị làm tenant identity vĩnh viễn

Đổi tên hoặc tái sử dụng slug có thể gây trộn link và cache. **Sửa:** ID canonical ổn định, alias có vòng đời kiểm soát.

### Lỗi 13: TenantAdmin được hiểu là global

**Sửa:** Bảo vệ admin theo scope; cross-tenant support cần permission/delegation riêng, có thời hạn và audit.

### Lỗi 14: Tenant chuyển region nhưng cache routing còn cũ

**Sửa:** Routing mapping có version, kiểm tra consistency/cutover; không dùng region do caller tự chọn.

### Lỗi 15: Dùng tenant_id như bí mật chống IDOR

Tenant ID lộ qua URL/log vẫn có thể xảy ra. **Sửa:** Mọi API kiểm tra AuthZ; không dùng độ khó đoán làm hàng rào chính.

### Lỗi 16: Deny HTTP nhưng UPDATE đã xảy ra

**Sửa:** Kiểm tra quyền trước side effect và dùng transaction/conditional update; test DB/job/file sau mỗi ca Deny.

## 22. Ma trận kiểm thử Tenant identifier

Dữ liệu giả ở phần 3, gồm U-17 có Editor T-ALPHA/P-10 và Viewer T-BETA/P-90, U-29 có TenantAdmin T-ALPHA, D-101/D-102/D-201/D-202.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | User chưa đăng nhập gửi tenantId=T-ALPHA | Không truy cập, AuthN phù hợp |
| 2 | U-17 đọc D-101 T-ALPHA/P-10 | Permit khi read policy thỏa |
| 3 | U-17 sửa D-101 draft | Permit nếu Editor có update và không Deny |
| 4 | U-17 sửa D-102 T-ALPHA/P-20 | Deny theo project/object scope |
| 5 | U-17 đọc D-201 T-BETA/P-90 bằng Viewer | Có thể Permit theo read policy của T-BETA |
| 6 | U-17 sửa D-201 T-BETA bằng Viewer | Deny |
| 7 | U-17 chọn T-ALPHA nhưng gửi documentId D-201 | Deny/404, không cross-tenant |
| 8 | U-17 thay path tenant T-ALPHA thành tenant không thuộc quyền | Không tạo authorized context |
| 9 | U-17 tự gửi header X-Tenant-ID của tenant lạ | Không vượt membership |
| 10 | Path=T-ALPHA, header=T-BETA | Bị reject hoặc dùng quy tắc canonical an toàn |
| 11 | Body tenantId=T-BETA khi active T-ALPHA | Không tạo/sửa resource dưới tenant khác |
| 12 | Client gửi ownerId của user khác | Không tự nhận ownership hoặc chuyển tenant |
| 13 | User sửa req.query.tenantId | Không ảnh hưởng server-authorized scope |
| 14 | Tenant slug cũ chuyển alias | Mapping về đúng ID canonical hoặc reject đúng policy |
| 15 | Một slug được tái sử dụng trái kiểm soát | Test phát hiện takeover/reference cũ |
| 16 | User biết UUID của tenant không thuộc quyền | Vẫn Deny |
| 17 | Tenant ID số tăng dễ đoán | AuthZ vẫn chặn tenant khác |
| 18 | Token có role Editor T-ALPHA, request T-BETA | Không áp dụng role sai scope |
| 19 | Token còn hạn nhưng membership T-ALPHA bị revoked | Không Permit ngoài thời hạn revoke |
| 20 | Tenant status=suspended | Hành động bị chặn theo policy |
| 21 | Membership store/PIP timeout | Không fail open |
| 22 | Tenant context không được tạo | Repository/PEP không cho query |
| 23 | Resource.tenantId khác authorizedTenantId | Deny trước serialize/update |
| 24 | Project foreign key trỏ cross-tenant | DB constraint chặn nếu schema hỗ trợ |
| 25 | JOIN chỉ bằng project_id | Test phát hiện dữ liệu sai scope |
| 26 | Query list thiếu WHERE tenant_id | Không trả dữ liệu; test phát hiện lỗi |
| 27 | Query list tenant đúng nhưng object khác project | Không lộ object ngoài scope |
| 28 | COUNT/facet/search tính cả tenant khác | Test FAIL nếu lộ thống kê |
| 29 | Search index còn document đã chuyển tenant | Không trả snippet trái scope |
| 30 | Cursor từ tenant A dùng ở tenant B | Không mở dữ liệu vượt scope |
| 31 | GraphQL node(id) trỏ D-201 khi active T-ALPHA | Deny |
| 32 | GraphQL nested project/owner thuộc tenant khác | Không bypass policy |
| 33 | DataLoader/cache shared theo documentId | Không tái dùng object sai tenant |
| 34 | CDN trả response T-ALPHA cho T-BETA | Test FAIL nếu cross-tenant exposure |
| 35 | RLS query thiếu app.tenant_id | Không trả dữ liệu/không Permit |
| 36 | RLS context còn từ request trước trong pool | Test phát hiện và chặn |
| 37 | Role ứng dụng có BYPASSRLS/superuser | Kiểm tra cấu hình vi phạm least privilege |
| 38 | SQL injection thay app.tenant_id | Không xem custom GUC là boundary duy nhất |
| 39 | Attachment key chứa T-BETA được caller T-ALPHA gửi | Không tải file |
| 40 | Export job của T-ALPHA chứa IDs T-BETA | Không xuất object tenant khác |
| 41 | Worker nhận job tenantId bị sửa | Không xử lý job trái scope |
| 42 | Job status/result của tenant B bị truy cập bằng ID | Deny object-level |
| 43 | Webhook có accountId mapping sang tenant lạ | Chỉ dùng mapping đã xác minh |
| 44 | Webhook signature không hợp lệ | Không update dữ liệu tenant |
| 45 | API key tenant A kèm tenantId tenant B | Không vượt scope gắn với key |
| 46 | TenantAdmin T-ALPHA gán role T-BETA | Deny |
| 47 | TenantAdmin T-ALPHA yêu cầu GlobalAdmin | Deny nếu không có policy đặc biệt |
| 48 | Workflow cross-tenant được ủy quyền có thời hạn | Chỉ Permit trong scope/expiry được duyệt |
| 49 | Tenant đổi slug nhưng ID giữ nguyên | Dữ liệu/FK/audit không bị đổi tenant |
| 50 | Tenant đang migrate shard | Routing đúng ID và version; không đọc sai database |
| 51 | Tenant bị offboarded nhưng job cũ còn queued | Job không tự tiếp tục trái policy |
| 52 | PATCH tài liệu có tenantId khác | Không cho đổi tenant bằng update thường |
| 53 | Row version đổi giữa check và UPDATE | Conditional write không cập nhật sai |
| 54 | API trả 403 nhưng DB đã đổi D-201 | Test FAIL: side effect trái phép |
| 55 | API trả 404 nhưng body tiết lộ tên tenant B | Test FAIL: information leak |
| 56 | Audit Deny do tenant mismatch | Có requested/resolved/authorized (nếu có), action và outcome |
| 57 | Metric một tenant bị lỗi cache contamination | Cảnh báo và truy vết theo scope |
| 58 | Policy version drift giữa PDP replicas | Không dùng Permit cũ ngoài contract |

### 22.1. Kiểm thử không chỉ bằng HTTP status

Cần kiểm tra:

- Response body không chứa record, title, owner, secret hoặc count ngoài tenant.
- Database không đổi khi Deny hoặc không có Permit.
- Không có job/queue message/file export được tạo trái quyền.
- Cache không lưu hay phục vụ nhầm tenant.
- Audit ghi principal, tenant context, object và outcome đúng.
- Worker, GraphQL và search cũng áp dụng cùng scope.
- Thời gian thu hồi quyền tuân thủ freshness contract.

### 22.2. Ví dụ integration test

~~~ts
describe("Tenant identifier isolation", () => {
  it("denies document from another tenant", async () => {
    const response = await request(app)
      .get("/api/tenants/T-ALPHA/documents/D-201")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect([403, 404]).toContain(response.status);
    expect(response.text).not.toContain("PRIVATE_D201_BODY");
  });

  it("does not let a header switch authorized tenant", async () => {
    const response = await request(app)
      .get("/api/tenants/T-ALPHA/documents/D-201")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .set("X-Tenant-ID", "T-BETA");

    expect([400, 403, 404]).toContain(response.status);
    expect(response.text).not.toContain("PRIVATE_D201_BODY");
  });

  it("does not update a cross-tenant document", async () => {
    const original = await testDb.readDocument("D-201");

    const response = await request(app)
      .patch("/api/tenants/T-ALPHA/documents/D-201")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ title: "forbidden", tenantId: "T-BETA" });

    expect([403, 404, 422]).toContain(response.status);
    expect(await testDb.readDocument("D-201")).toEqual(original);
  });
});
~~~

Các token là placeholder của test fixture. Test chỉ chạy trên môi trường được phép với dữ liệu giả. Sản phẩm có response khác phải điều chỉnh assertion nhưng **bất biến không lộ/không ghi chéo tenant** phải được giữ.

## 23. Bài tập tình huống: sửa lỗ hổng tenant identifier

Một SaaS dùng endpoint:

~~~ts
app.get("/api/tenants/:tenantId/invoices/:invoiceId",
  requireAuthentication,
  async (req, res) => {
    const invoice = await db.invoices.findFirst({
      id: req.params.invoiceId,
      tenantId: req.params.tenantId
    });
    return res.json(invoice);
  }
);
~~~

Ứng dụng có hai tenant, An thuộc T-ALPHA và từng được cấp Viewer ở T-BETA nhưng membership T-BETA vừa bị thu hồi. API có thêm CSV export worker dùng job có **tenantId** từ request body. Các invoice có ID toàn cục, nhưng service dùng chung database credential đọc được toàn bộ tenants.

**Yêu cầu:**

1. Tìm tối thiểu bảy vấn đề hoặc điều kiện thiếu trong endpoint và kiến trúc export.
2. Phân biệt giá trị tenantId ở path, membership đã được xác minh, và tenantId của invoice thực tế.
3. Thiết kế middleware resolve **AuthorizedTenantContext** cho T-ALPHA.
4. Nêu cách kiểm tra role/permission invoice:read và object-level trước khi serialize.
5. Nếu token An còn claim Viewer T-BETA, có được dùng claim đó để đọc invoice B không? Vì sao?
6. Đề xuất schema/foreign key hoặc query giúp giảm lỗi JOIN chéo tenant.
7. Xử lý thế nào nếu PIP membership unavailable lúc request tới?
8. Đề xuất ít nhất sáu test âm tính trên URL, header, cache, export và worker.
9. Nếu tenant đổi slug, làm sao giữ quan hệ dữ liệu và link cũ an toàn?

### Gợi ý giải quyết

**1. Vấn đề:** Chỉ AuthN; tin path tenant; không xác minh membership; không kiểm tra role/action; không kiểm tra object-level permission; không xử lý null/404; có thể serialize field nhạy cảm; thiếu audit; quyền token có thể stale; worker tin job tenantId do client gửi; thiếu reauthorization/visibility khi export.

**2. Ba giá trị:** Path là **requested**; membership/context xác nhận **authorized tenant**; invoice.tenantId từ DB là **resource tenant**. Phải đối chiếu đúng policy, không gán chúng là một bằng cách suy đoán.

**3. Context:** AuthN principal, resolve canonical tenantId từ path, kiểm tra status tenant và membership active/version, xác minh role scope, tạo context chỉ khi hợp lệ.

**4. Quyền:** API/PEP kiểm tra invoice:read trong tenant, invoice thuộc tenant đó và caller được xem object theo owner/project/ACL/classification; chỉ serialize fields được cấp.

**5. Claim cũ:** Không. Token có chữ ký hợp lệ không bảo đảm membership còn active; phải tuân theo revocation/freshness contract.

**6. Schema/query:** Khóa composite (tenant_id, invoice_id), foreign key giữ tenant cho record con, JOIN và WHERE theo verified tenantId, RLS bổ sung nếu phù hợp.

**7. PIP lỗi:** Không tự Permit. Trả lỗi không thể đánh giá như 503 hoặc trạng thái an toàn đã định; audit sự cố.

**8. Test:** Đổi tenant path, header mâu thuẫn, invoice ID tenant khác, role stale, cache key thiếu tenant, export job tenant giả, worker đọc dữ liệu B, GET job result ngoài quyền, DB side effect sau Deny.

**9. Đổi slug:** Giữ tenant ID canonical ổn định, cập nhật mapping slug và alias/redirect theo quy trình, không tái sử dụng slug gây takeover, luôn AuthZ theo ID.

## 24. Checklist triển khai Tenant identifier

- [ ] Tenant được định nghĩa rõ là ranh giới dữ liệu/quản trị trong sản phẩm.
- [ ] Canonical tenant ID ổn định, duy nhất và không dùng như bí mật hay permission.
- [ ] Tenant ID, slug, account ID, workspace ID và user ID không bị đồng nhất tùy tiện.
- [ ] Requested tenant, resolved tenant, authorized tenant và resource tenant được phân biệt.
- [ ] Tenant từ URL/header/body/subdomain chỉ là selector cho tới khi được xác minh.
- [ ] Principal AuthN từ nguồn tin cậy; không tin role, owner hay tenant do client tự khai.
- [ ] Membership/delegation và role assignment có scope, trạng thái và thời hạn rõ.
- [ ] Có policy xử lý một user thuộc nhiều tenant và đổi active tenant.
- [ ] Object tenantId lấy từ database/resource metadata tin cậy.
- [ ] PEP kiểm tra subject, action, resource, context và field policy trước khi trả/ghi dữ liệu.
- [ ] TenantAdmin không tự thành GlobalAdmin; cross-tenant là quyền riêng có review.
- [ ] Dữ liệu có tenant_id hoặc tenant ownership chain có thể xác minh.
- [ ] Khóa, unique constraint, FK và JOIN được thiết kế theo phạm vi tenant.
- [ ] Truy vấn list, search, count, facet và pagination dùng visibility scope hợp lệ.
- [ ] Query write có điều kiện tenant/status/version, không sửa tenantId tùy ý.
- [ ] RLS nếu sử dụng có DB role least privilege, pool context an toàn và hiểu giới hạn custom GUC.
- [ ] Cache/ORM/DataLoader/CDN không phục vụ nhầm principal hoặc tenant.
- [ ] GraphQL node/nested resolvers không bỏ qua tenant/object/field authorization.
- [ ] File, signed URL, search index và export mang tenant scope đáng tin.
- [ ] Job/queue/webhook/API key ràng buộc actor, integration và tenant đúng nguồn.
- [ ] Revoke membership, tenant suspension và policy version drift có hiệu lực theo contract.
- [ ] Đổi slug, migration, offboarding và tenant deletion không làm tái sử dụng ID sai.
- [ ] Audit phân biệt requested/resolved/authorized/resource tenant và decision.
- [ ] Fail closed khi PIP/PDP thiếu dữ liệu cần thiết; không có Permit thì không side effect.
- [ ] Test cross-tenant qua URL, body, header, JWT, GraphQL, SQL, cache, export và worker.
- [ ] Test response, database, job, file, log; không chỉ assert HTTP status.

## Ghi nhớ

**Tenant identifier trả lời “tài nguyên hoặc request đang nói tới tenant nào?”, không trả lời “principal có quyền ở tenant đó không?”.** Tenant ID có thể được gửi từ path, subdomain, token hay header, nhưng server phải resolve về định danh canonical và kiểm tra membership/role assignment/delegation trong phạm vi thích hợp. Sau đó, mỗi resource thực tế phải được đối chiếu **tenant_id** cùng action, owner, project, field và điều kiện ABAC; truy vấn và JOIN phải giữ scope, và mọi đường cache/search/worker/export phải bảo toàn cách ly. **Không cấp Permit chỉ vì biết tenant ID**; luôn thực thi authorization ở server, fail closed khi thiếu căn cứ, kiểm toán rõ nguồn tenant context và kiểm thử những đường đi có thể làm lộ dữ liệu chéo tenant.
