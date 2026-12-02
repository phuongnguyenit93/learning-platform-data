# Không dựa vào ID ngẫu nhiên — Phải kiểm tra quyền trên server cho từng tài nguyên

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, người học cần hiểu quyết định phân quyền phụ thuộc **principal, action, resource và context**; kết hợp RBAC, ABAC, quyền ở cấp đối tượng và tenant, đồng thời thực thi ở server. Bài **Không dựa vào ID ngẫu nhiên**, thuộc chương **Server-side enforcement**, giải thích vì sao một URL chứa UUID, ULID, chuỗi token dài hoặc ID khó đoán **không thể thay thế kiểm tra authorization**.

Sau khi học, bạn có thể:

1. Phân biệt **định danh tài nguyên**, **khả năng đoán được ID** và **quyền truy cập hợp lệ**.
2. Giải thích các lỗ hổng **IDOR (Insecure Direct Object Reference)** và **BOLA (Broken Object Level Authorization)**, kể cả khi ID là UUID ngẫu nhiên.
3. Viết luồng server-side authorization theo **chủ thể–hành động–tài nguyên–tenant/context**, không tin ID, owner hay tenant do client tự khai.
4. Áp dụng kiểm tra cho GET, PUT/PATCH, DELETE, endpoint lồng nhau, danh sách, batch, GraphQL, tìm kiếm, export và file downloads.
5. Phân biệt **opaque resource identifier** với **bearer capability/signed URL** được thiết kế đặc biệt, có scope, expiry và kiểm soát riêng.
6. Thiết kế thử nghiệm ID tampering, cross-tenant access, race, stale authorization cache và audit để chứng minh việc chặn truy cập không dựa vào tính bí mật của ID.

## 1. ID ngẫu nhiên giải quyết việc gì — và không giải quyết việc gì?

Một hệ thống có endpoint:

~~~http
GET /api/documents/4bb4715a-9cb8-4700-a3e8-d8f5e08fd3aa
Authorization: Bearer <verified-user-token>
~~~

ID có thể là UUID phiên bản 4, khó đoán bằng thử ngẫu nhiên nếu được sinh đúng. Nhưng nếu server chỉ thực hiện:

~~~sql
SELECT *
FROM documents
WHERE id = $1;
~~~

rồi trả bản ghi, bất kỳ người nào **biết ID** có thể đọc tài liệu, dù không có quyền.

**ID trả lời “đối tượng nào?”; authorization trả lời “ai được làm gì trên đối tượng ấy, trong điều kiện nào?”.** Hai câu hỏi độc lập.

Một kẻ tấn công không nhất thiết phải *đoán* ID. Họ có thể biết ID qua:

- Link hoặc file được chia sẻ, lịch sử chat, ticket hỗ trợ, email hay ảnh chụp màn hình.
- Dữ liệu trả từ API danh sách, search, autocomplete, notification hoặc activity feed.
- Log, telemetry, analytics, referrer, lỗi debug hoặc file export.
- Quan hệ giữa các đối tượng, ID cha/con, kết quả API GraphQL, event hoặc webhook.
- Tài khoản của chính họ, liên kết nội bộ và các workflow nhiều tenant.
- Một lỗ hổng khác làm lộ ID nhưng **chưa cấp permission**.

Vì vậy, **độ khó đoán không đồng nghĩa bằng chứng được cấp quyền**.

### 1.1. So sánh ba mô hình

| Thiết kế | Cách hệ thống quyết định | Kết quả |
| --- | --- | --- |
| **Chỉ biết ID** | Có bản ghi matching ID thì trả dữ liệu | Không an toàn cho tài nguyên bảo vệ |
| **ID + đăng nhập** | Có token xác thực và ID tồn tại thì trả | Vẫn thiếu kiểm tra đúng object/scope |
| **ID + authorization** | Xác thực principal, resolve resource thật, kiểm tra action, tenant, owner/grant, context | Hướng thiết kế đúng |
| **Capability được thiết kế riêng** | Chứng minh sở hữu bearer credential có scope/expiry và chính sách sử dụng | Mô hình khác, cần bảo vệ credential và khả năng thu hồi |

**Đã đăng nhập** không có nghĩa được truy cập tài nguyên của người khác. Xác thực và phân quyền là hai bước khác nhau.

### 1.2. UUIDv4, UUIDv7, ULID và ID tuần tự

| Dạng ID | Đặc tính thường gặp | Ý nghĩa bảo mật |
| --- | --- | --- |
| **ID tăng dần** | 101, 102, 103 | Dễ dò nhiều tài nguyên, nhưng vẫn an toàn nếu authorization đúng |
| **UUIDv4** | Phần lớn bit ngẫu nhiên, khó đoán nếu sinh đúng | Giảm tính dễ dò; **không cấp quyền** |
| **UUIDv7** | Phần đầu mang thông tin thời gian, thuận sắp xếp | Không nên coi toàn bộ chuỗi là bí mật ngẫu nhiên; vẫn cần authorization |
| **ULID** | Có cấu phần thời gian và ngẫu nhiên, thường có tính sắp thứ tự | Không phải authorization; có thể tiết lộ thời điểm |
| **Slug / external ID** | Ví dụ invoice-2026-814 | Có thể đoán/thu thập; không phải căn cứ cho PERMIT |
| **Opaque ID server-generated** | Không chứa ngữ nghĩa rõ ràng đối với client | Tốt cho encapsulation nhưng không chứng minh quyền |
| **Signed token/capability** | Có bằng chứng toàn vẹn cùng scope/expiry được kiểm tra | Có thể là credential có chủ đích, không còn là “ID thuần” |

Không nên hiểu rằng UUIDv7 hoặc ULID **luôn có thể dự đoán đầy đủ**. Mức khó đoán phụ thuộc biến thể và cách sinh. Điểm đúng ở mọi trường hợp là **khả năng đoán ID không được dùng làm rào chắn authorization**.

### 1.3. Random ID vẫn có ích

ID khó đoán có thể giúp:

- Giảm việc **dò quét quy mô lớn** từ các ID tuần tự.
- Tránh tiết lộ số lượng bản ghi hoặc thứ tự tạo thông qua ID tăng dần.
- Hạn chế va chạm và giảm một số thông tin nghiệp vụ nhúng trong identifier.
- Làm locator ít mang ý nghĩa nội bộ.

Nhưng nếu người gọi đã biết ID, tất cả những lợi ích đó **không bảo vệ được resource thiếu kiểm tra quyền**.

## 2. IDOR và BOLA: lỗi nằm ở quyết định quyền

**IDOR** xảy ra khi ứng dụng dùng tham chiếu object do người dùng kiểm soát mà không kiểm tra đầy đủ người gọi có quyền trên object đó.

**BOLA** nhấn mạnh lỗi kiểm tra quyền **ở cấp đối tượng** trong API. Một request có thể xác thực thành công và có quyền gọi endpoint, nhưng vẫn không có quyền truy cập **object cụ thể**.

Ví dụ ứng dụng quản lý dự án:

~~~text
Tenant north:
  user An  -> được đọc document doc-A
  user Bình -> được đọc document doc-B

Tenant south:
  user Chi -> được đọc document doc-C

GET /api/documents/doc-A    với token An -> có thể PERMIT
GET /api/documents/doc-B    với token An -> DENY nếu không có grant
GET /api/documents/doc-C    với token An -> DENY do khác tenant
~~~

Nếu server chỉ có middleware **requireAuthenticatedUser** và **documentId có dạng UUID hợp lệ**, thì việc đổi ID trong URL có thể dẫn tới đọc chéo object.

### 2.1. Phân biệt endpoint-level và object-level

Một user có permission **document.read** tại một workspace cụ thể không mặc nhiên có quyền **mọi document.read** trên toàn hệ thống.

~~~text
Endpoint-level:
  principal được gọi API GET /documents/:id ?

Object-level:
  principal được đọc document có ID này,
  thuộc tenant/project này, với owner/grant/context này ?
~~~

Cả hai đều cần thiết. Với **document.update**, phải xét action khác **document.read**; một kết quả PERMIT đọc không thể tái dùng để sửa hoặc xóa.

### 2.2. Resource ID là input chưa được tin

Client được phép chọn **đối tượng muốn truy cập**, nhưng không được tự định nghĩa:

~~~json
{
  "documentId": "doc-C",
  "tenantId": "north",
  "ownerUserId": "usr-an",
  "isAuthorized": true
}
~~~

Các field **tenantId**, **ownerUserId**, **isAuthorized** do client gửi **không phải bằng chứng quyền**. Server phải resolve metadata thật từ nguồn có thẩm quyền.

Không chỉ sửa URL; attacker có thể thay ID trong:

- JSON body, form data, multipart field.
- GraphQL arguments và nested mutations.
- Headers như X-Project-Id hoặc X-Tenant-Id.
- Path chứa parent ID, query string, pagination cursor.
- Webhook payload và sự kiện queue nếu nguồn chưa được xác thực.

## 3. Mô hình kiểm tra server-side cho một đối tượng

Một quyết định chuẩn:

~~~text
decision = authorize({
  principal: verifiedSessionPrincipal,
  action: canonicalServerAction,
  resource: resourceLoadedByServer,
  context: trustedContext
})
~~~

Điều kiện ví dụ:

~~~text
PERMIT document.read ONLY IF
  principal.active
  AND resource.active
  AND principal có tenant membership/ủy quyền hợp lệ
  AND resource.tenantId == effective authorized tenant
  AND principal có grant/role/relationship đúng scope object
  AND các điều kiện ABAC (classification, time, MFA...) thỏa
  AND không có explicit DENY hoặc policy bắt buộc ngăn truy cập
~~~

Nếu một điều kiện cần thiết **không xác minh được**, không được trả PERMIT.

### 3.1. Luồng PEP–PDP–PIP–PAP

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant R as Resource store / PIP
    participant P as PDP
    participant D as Database
    participant A as Audit

    C->>E: GET /documents/{id}
    E->>E: Verify principal + resolve action
    E->>R: Load resource tenant, owner, state
    R-->>E: Trusted resource metadata
    E->>P: Check principal/action/resource/context
    P->>R: Load grants, roles, relationships, policy attrs
    R-->>P: Trusted authorization evidence
    P-->>E: PERMIT / DENY / NOT_APPLICABLE / INDETERMINATE
    alt Valid PERMIT
        E->>D: Read authorized projection
        D-->>E: Scoped data
        E-->>C: Permitted response
    else Any other decision
        E->>E: Deny, no protected data
        E-->>C: Controlled error response
    end
    E->>A: Decision + enforcement outcome
~~~

| Vai trò | Nhiệm vụ |
| --- | --- |
| **PEP** | Đặt chốt kiểm tra tại server, chặn nếu không có PERMIT |
| **PDP** | Quyết định theo role, grant, ACL, ABAC, ReBAC, deny rules |
| **PIP** | Cung cấp metadata resource/tenant/owner, membership và điều kiện từ nguồn tin cậy |
| **PAP** | Quản lý chính sách, permission/action catalog, cấp grant và version |
| **Resource store** | Bảo vệ scope và data consistency trong truy vấn thực tế |
| **Audit** | Phân biệt được quyết định cấp quyền và dữ liệu đã thực thi/trả |

Không bắt buộc mọi thành phần nằm ở một process riêng. Điều quan trọng là **nguồn dữ liệu và ranh giới thực thi có thẩm quyền**.

### 3.2. Hợp đồng tối thiểu của API

1. **Authentication:** principal từ token/session đã kiểm tra issuer, audience, expiry, chữ ký hoặc chứng cứ tương ứng.
2. **Action:** server ánh xạ route/method thành permission cụ thể, không dùng action client tự khai.
3. **Resource:** server tải đúng ID và metadata tenant/project/owner/current state.
4. **Authorization:** PDP xét cả principal, action, object và context; DENY/unknown không biến thành ALLOW.
5. **Enforcement:** PEP chặn trước protected read/write, thực thi obligations và field projection.
6. **Consistency:** với mutation, xử lý race khi resource/role/owner thay đổi giữa check và commit.
7. **Audit:** record principal, action, resource ID/type, tenant, policy version, decision và execution outcome.

## 4. Multi-tenant: phải tin tenant của resource thật

Giả sử client gửi:

~~~http
GET /api/tenants/north/documents/doc-south-99
Authorization: Bearer <north-user-token>
X-Tenant-Id: north
~~~

Nhưng database ghi **doc-south-99.tenantId = south**. Server không được lấy tenant trong URL/header làm bằng chứng doc thuộc north.

Phải kiểm tra:

- Principal có membership hoặc delegation hợp lệ tại tenant nào?
- Resource thực sự thuộc tenant nào trong nguồn dữ liệu?
- Permission đó có bao phủ **resource** cụ thể, không chỉ một tenant chung?
- Nếu resource được chia sẻ xuyên tenant, có **policy và relationship tường minh** cho việc chia sẻ hay không?
- Tenant scope có được đưa vào mọi đường query/write/cache/search/export không?

**UUID của document có khó đoán đến đâu cũng không đổi quyền ở tenant south.**

### 4.1. Không dùng global uniqueness thay cho tenant isolation

Ngay cả khi document ID là unique trên toàn hệ thống, query **SELECT WHERE id = ?** không tự kiểm tra permission. Một index toàn cục chỉ giúp database tìm đúng row, không chứng minh actor được xem row đó.

Nếu ID chỉ unique bên trong tenant, dùng cùng ID trong hai tenant càng cần scope tenant đúng. Không được resolve bằng tenant do attacker tự khai rồi giả định user được phép.

### 4.2. Sự khác biệt giữa tenant-level và object-level grant

Một số policy cho **tenant_document_reader** xem tất cả documents trong tenant; policy khác chỉ cho **project_member** xem documents thuộc project có grant; policy thứ ba dùng ACL ở từng document.

Vì vậy một phép **tenant match** có thể là **điều kiện cần**, không luôn là **điều kiện đủ**. Cần áp dụng đúng rule cho resource type/action.

## 5. Đừng “bảo vệ bằng giao diện” hoặc tên ID

Một số anti-pattern:

~~~typescript
// SAI: client đã ẩn nút Edit nên API ghi không có authz.
await db.documents.update({ id: req.params.id }, req.body);

// SAI: UUID hợp lệ được hiểu là có quyền.
if (isValidUuid(req.params.id)) {
  return db.documents.findUnique({ id: req.params.id });
}

// SAI: user đã đăng nhập được đọc mọi document tìm thấy.
if (req.user) {
  return db.documents.findUnique({ id: req.params.id });
}

// SAI: tin ownerId do client tự khai.
if (req.body.ownerId === req.user.id) {
  return deleteDocument(req.body.documentId);
}
~~~

Những kiểm tra ở client như **disabled button**, **route guard**, **hidden menu** chỉ giúp UX. Người dùng có thể gọi API bằng công cụ khác, thay URL, sửa JavaScript hoặc tạo request thủ công.

**Enforcement phải ở backend nơi dữ liệu được đọc/ghi hoặc tại một PEP không thể bypass bởi các đường xử lý khác.**

## 6. Cần phân quyền theo action, không chỉ theo ID

Cùng một document có thể được cấp những quyền khác nhau:

| Action | Ai có thể được PERMIT | Điều kiện cần |
| --- | --- | --- |
| document.read_summary | Viewer/editor/owner theo policy | Scope + projection |
| document.read_sensitive | Người có grant dữ liệu nhạy cảm | Field-level permission + ABAC |
| document.update | Editor/owner phù hợp | Không bị lock, đúng version |
| document.delete | Owner/admin có thẩm quyền | Retention/legal hold và approval |
| document.share | Người được quản trị chia sẻ | Subject nhận quyền, tenant, share policy |
| document.export | Người được xuất dữ liệu | Action riêng, field/record scope |
| document.move | Người có quyền tại nguồn và đích | Quan hệ parent/scope thay đổi |
| document.search | Người có quyền discover/search | Tránh leaks qua snippet/count |
| document.audit.read | Người kiểm toán hợp lệ | Không mặc định cho document viewer |

**PERMIT read không đồng nghĩa PERMIT update, delete, export hay share.** ID không quyết định loại action; server phải ánh xạ endpoint hoặc workflow thực tế sang action chuẩn.

### 6.1. Nested resources phải kiểm tra parent lẫn child

Ví dụ:

~~~http
GET /api/projects/project-A/documents/doc-B
~~~

Một lỗi phổ biến: kiểm tra user được đọc **project-A**, nhưng sau đó tải **doc-B** theo ID mà không xác minh **doc-B thuộc project-A** hoặc user có quyền trên doc-B.

~~~text
Authorized project-A + arbitrary doc-B
  != authorized doc-B
~~~

Server cần xác minh quan hệ cha–con thật và chính sách kế thừa. Nếu doc-B thuộc project-C, không được cho phép chỉ vì attacker chọn project-A mà họ có quyền.

### 6.2. Parent mutation có thể mở quyền gián tiếp

Một endpoint cho phép đổi **projectId** hoặc **folderId** của document có thể làm tài liệu chuyển vào nơi attacker có quyền. Phải kiểm tra action **document.move**, quyền trên nguồn và đích, cross-tenant rules, inheritance và transaction. Không coi projectId chỉ là một thuộc tính chỉnh sửa thông thường.

## 7. Chọn mã trả về và bảo vệ thông tin tồn tại

Một server có thể trả:

- **401 Unauthorized:** chưa có authentication hợp lệ.
- **403 Forbidden:** đã xác định không được phép.
- **404 Not Found:** tài nguyên không tồn tại, hoặc **cố tình che giấu sự tồn tại** của tài nguyên ngoài scope theo contract.
- **409 Conflict:** trạng thái/version hiện hành không còn phù hợp cho mutation.
- **503 Service Unavailable:** hệ thống policy/PIP không thể phục vụ, nhưng **không thực thi protected action**.

Không có quy tắc bắt buộc mọi BOLA phải trả 404; lựa chọn tùy API contract và yêu cầu che giấu tồn tại. Quan trọng là **không trả dữ liệu hoặc side effect trái quyền**.

### 7.1. Tránh side channels từ response

Nếu người dùng không có quyền biết resource tồn tại, response khác nhau giữa “không tồn tại” và “tồn tại nhưng không có quyền” có thể gây **enumeration**. Phải cân nhắc thống nhất thông báo/response shape, thời gian xử lý khi khả thi, rate limit và nội dung audit.

Không cần khẳng định mọi endpoint đạt constant-time; cần giảm tín hiệu lộ thông tin **theo mức rủi ro**, đặc biệt với object ID tuần tự hoặc tính năng tìm kiếm.

## 8. Ví dụ TypeScript: đọc một document với kiểm tra object-level

Giả sử API **GET /api/documents/:documentId** chỉ trả thông tin tóm tắt khi principal thật sự có quyền đọc đối tượng. ID có thể là UUID hoặc mã tuần tự; **cùng một policy phải hoạt động với cả hai**.

### 8.1. Kiểu dữ liệu và trust boundary

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type DocumentMetadata = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerUserId: string;
  deleted: boolean;
  classification: "internal" | "restricted";
  version: number;
};

type DocumentView = {
  id: string;
  title: string;
  updatedAt: string;
};

interface TrustedDocumentRepository {
  // Chỉ lấy metadata cần cho authorization.
  loadMetadataById(id: string): Promise<DocumentMetadata | null>;

  // Ràng buộc document ID, tenant và version đã xác minh.
  // Chỉ chọn field của read_summary projection.
  loadReadProjection(
    id: string, tenantId: string, expectedVersion: number
  ): Promise<DocumentView | null>;
}

interface TrustedAuthorization {
  check(
    principal: VerifiedPrincipal,
    action: "document.read_summary",
    resource: DocumentMetadata
  ): Promise<Decision>;
}
~~~

Chữ **Verified/Trusted** trong tên kiểu là hợp đồng lập trình, không tự bảo đảm dữ liệu runtime an toàn. Identity adapter và repository phải kiểm tra nguồn, trạng thái principal/tenant, resource metadata, policy version và grants đáng tin.

### 8.2. PEP cho đường đọc

~~~typescript
async function getDocumentSummary(
  principal: VerifiedPrincipal,
  requestedId: string,
  repo: TrustedDocumentRepository,
  authz: TrustedAuthorization
): Promise<DocumentView | null> {
  if (!principal.active) return null;

  // Chỉ là kiểm tra cú pháp/độ dài; KHÔNG phải authorization.
  if (!/^[A-Za-z0-9_-]{1,128}$/.test(requestedId)) return null;

  const doc = await repo.loadMetadataById(requestedId);
  if (doc === null || doc.deleted) return null;

  // Tenant thật đến từ metadata của database.
  if (doc.tenantId !== principal.activeTenantId) return null;

  const decision = await authz.check(
    principal, "document.read_summary", doc
  );
  if (decision !== "PERMIT") return null;

  return repo.loadReadProjection(
    doc.id, doc.tenantId, doc.version
  );
}
~~~

**Điểm bảo vệ:**

1. Client chỉ chọn **requestedId**; không gửi principal, owner, action hoặc tenant như bằng chứng cấp quyền.
2. Regex không chứng minh quyền: nó chỉ hạn chế định dạng ID mà endpoint chấp nhận.
3. Server tải **tenant và metadata thật** từ nguồn có thẩm quyền.
4. **Document.read_summary** phải được PDP đánh giá trên đúng resource. DENY, NOT_APPLICABLE và INDETERMINATE đều không trả dữ liệu.
5. Repository chỉ trả **DocumentView** thay vì raw ORM entity.
6. Việc dùng expectedVersion giúp phát hiện một số resource races; không tự giải quyết thay đổi ACL/role ở hệ thống khác.

**Production còn cần:** identity/session verification, PDP kiểm tra tenant membership và role/ACL/ABAC/ReBAC, xử lý exception fail closed, audit, response 403/404 phù hợp, data classification và cache freshness. Nếu audit là obligation bắt buộc, phải đảm bảo nghĩa vụ này qua một cơ chế bền vững trước khi coi request là hoàn tất.

### 8.3. Ví dụ sai cần tránh

~~~typescript
// SAI: UUID hợp lệ không chứng minh người gọi được đọc row.
async function getDocumentUnsafe(id: string) {
  if (!looksLikeUuid(id)) throw new Error("bad_id");
  return database.document.findUnique({ where: { id } });
}
~~~

Quy trình đúng:

~~~text
Authenticate principal
  -> server-resolved action
  -> load resource real tenant/owner/project/status
  -> PDP decision on principal/action/resource/context
  -> PERMIT only
  -> authorized read projection + audit
~~~

## 9. Ví dụ TypeScript: mutation phải phân quyền và chống race

Endpoint **PATCH /api/documents/:documentId** cũng có thể bị BOLA nếu UPDATE theo ID mà không xét người gọi có được sửa chính document ấy hay không.

### 9.1. Schema và service cho action riêng

~~~typescript
type TitlePatch = { title: string };

interface TrustedMutationRepository {
  loadMetadataById(id: string): Promise<DocumentMetadata | null>;

  // Transaction / conditional UPDATE thực sự, không chỉ so ở app.
  updateTitleIfVersion(
    id: string,
    tenantId: string,
    expectedVersion: number,
    newTitle: string
  ): Promise<"committed" | "conflict">;
}

interface TrustedMutationAuthorization {
  check(
    principal: VerifiedPrincipal,
    action: "document.update_title",
    resource: DocumentMetadata
  ): Promise<Decision>;
}

function parseTitlePatch(input: unknown): TitlePatch {
  if (
    input === null ||
    typeof input !== "object" ||
    Array.isArray(input)
  ) throw new Error("invalid_payload");

  const obj = input as Record<string, unknown>;

  if (
    Object.keys(obj).length !== 1 ||
    !Object.prototype.hasOwnProperty.call(obj, "title")
  ) throw new Error("unknown_or_forbidden_field");

  if (
    typeof obj.title !== "string" ||
    obj.title.trim().length < 1 ||
    obj.title.length > 200
  ) throw new Error("invalid_title");

  return { title: obj.title.trim() };
}

async function updateDocumentTitle(
  principal: VerifiedPrincipal,
  requestedId: string,
  rawBody: unknown,
  repo: TrustedMutationRepository,
  authz: TrustedMutationAuthorization
): Promise<"committed" | "denied" | "conflict"> {
  if (!principal.active) return "denied";

  const patch = parseTitlePatch(rawBody);
  const doc = await repo.loadMetadataById(requestedId);

  if (doc === null || doc.deleted) return "denied";
  if (doc.tenantId !== principal.activeTenantId) return "denied";

  const decision = await authz.check(
    principal, "document.update_title", doc
  );
  if (decision !== "PERMIT") return "denied";

  return repo.updateTitleIfVersion(
    doc.id, doc.tenantId, doc.version, patch.title
  );
}
~~~

**Vì sao chưa thể copy thẳng vào production?**

- **parseTitlePatch** minh họa chống mass assignment cho một trường, chặn payload chứa **tenantId, ownerUserId, projectId, role**. Mỗi thuộc tính nhạy cảm cần action/permission và workflow riêng.
- **updateTitleIfVersion** phải thực thi ràng buộc ID + tenant + expectedVersion tại DB; trả **committed** chỉ khi transaction thực sự commit.
- **authz.check** phải xác minh action update trên đúng object và grant còn hiệu lực, không tái dùng permission document.read_summary.
- Một version document có thể không đổi khi membership hoặc ACL trong service khác bị revoke. Cần cơ chế freshness/revision phù hợp với cam kết quyền tại commit.
- Phải audit decision và commit outcome; exception từ PDP không được catch rồi cho phép.
- Chữ ký hàm không bảo đảm input principal đáng tin. PEP phải nhận principal từ identity adapter đã xác minh, action cố định theo endpoint.
- Validation cần giới hạn request size và schema runtime đầy đủ.
- Phần mềm phải kiểm tra cả các đường update khác, kể cả GraphQL mutation, batch và admin tooling.

### 9.2. TOCTOU không biến mất nhờ UUID

~~~text
t0  An là editor của doc-81.
t1  PDP trả PERMIT document.update_title.
t2  Owner gỡ An khỏi ACL editor.
t3  API vẫn UPDATE theo kết quả PERMIT t1.
~~~

Nếu ACL nằm trong dịch vụ khác, document.version không tự phản ánh thay đổi quyền. Cần xác định SLA thu hồi quyền và thiết kế transaction/authorization epoch/recheck có bảo đảm nhất quán tương ứng.

**Gọi PDP thêm một lần không tự loại bỏ race** nếu permission vẫn có thể đổi sau lần check cuối và trước commit. Đừng tuyên bố revoke tức thời khi hệ thống chỉ bảo đảm eventual consistency.

## 10. PostgreSQL: truy vấn phải giới hạn theo quyền, không chỉ ID

### 10.1. Truy vấn không an toàn nếu đứng một mình

~~~sql
-- SAI cho endpoint cần bảo vệ object:
SELECT id, tenant_id, title, private_note
FROM documents
WHERE id = $1;
~~~

### 10.2. Ví dụ owner/direct ACL cho action đọc tóm tắt

Giả sử ứng dụng có:

~~~text
documents(id, tenant_id, project_id, owner_user_id,
          title, updated_at, deleted_at, version)
tenant_memberships(tenant_id, user_id, active)
document_grants(tenant_id, document_id, principal_id,
                action, active, expires_at)
~~~

Một truy vấn ví dụ:

~~~sql
-- $1 = document ID client yêu cầu
-- $2 = verified user ID từ session server
-- $3 = verified tenant ID của session/request
SELECT d.id, d.title, d.updated_at
FROM documents AS d
WHERE d.id = $1
  AND d.tenant_id = $3
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS tm
    WHERE tm.tenant_id = d.tenant_id
      AND tm.user_id = $2
      AND tm.active = TRUE
  )
  AND (
    d.owner_user_id = $2
    OR EXISTS (
      SELECT 1 FROM document_grants AS g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.principal_id = $2
        AND g.action = 'document.read_summary'
        AND g.active = TRUE
        AND (
          g.expires_at IS NULL
          OR g.expires_at > CURRENT_TIMESTAMP
        )
    )
  );
~~~

Giải thích:

1. ID chỉ **chọn object**, còn tenant membership và owner/ACL là căn cứ quyền trong **mô hình ví dụ**.
2. Điều kiện tenant lấy theo **row thật**, không suy từ chuỗi ID.
3. Chỉ trả các trường tóm tắt; không lấy **private_note**.
4. Principal không có grant hợp lệ dù biết ID sẽ không nhận row.

**Giới hạn:** SQL không diễn tả hết role hierarchy, group, ReBAC, DENY, ABAC classification, suspended account, nested scope hoặc cross-tenant sharing. Việc owner có thể đọc tài liệu cũng là lựa chọn policy riêng. Không dùng trực tiếp làm authorization engine tổng quát.

### 10.3. Conditional update

~~~sql
-- $1 = document ID
-- $2 = verified tenant ID
-- $3 = expected document version
-- $4 = validated title
-- PEP/PDP PHẢI cấp PERMIT document.update_title trên object thật.

UPDATE documents AS d
SET title = $4,
    version = d.version + 1
WHERE d.id = $1
  AND d.tenant_id = $2
  AND d.deleted_at IS NULL
  AND d.version = $3
RETURNING d.id, d.tenant_id, d.version;
~~~

Phải xác minh **UPDATE trả đúng một row**, dùng transaction và audit đúng outcome. Điều kiện tenant/version **không tự xác minh editor grant**. Nếu mô hình đơn giản và quyền cùng database, có thể đưa predicate grant vào UPDATE với locking/transaction phù hợp. Nếu quyền ở dịch vụ khác, cần xử lý TOCTOU tương ứng.

### 10.4. Row-Level Security (RLS) là defense in depth

RLS có thể giúp giới hạn row ở database, nhưng nếu mọi API request dùng cùng một **database service principal** mà không xác minh danh tính ứng dụng một cách đáng tin, RLS không tự biết user thực.

Cần kiểm tra trusted tenant/user context, transaction boundaries, database roles bypass RLS, quyền table owner, hiệu lực của policy và cơ chế field-level projection. **RLS bổ trợ application authorization, không thay thế một cách mù quáng các kiểm tra nghiệp vụ ở server.**

## 11. Ba lớp phòng vệ không thể thay thế nhau

| Biện pháp | Giá trị chính | Không thay thế |
| --- | --- | --- |
| ID khó đoán | Giảm khả năng quét và tiết lộ thứ tự ID | Per-object permission |
| Authentication | Biết actor là ai | Authorization trên từng object |
| Authorization | Xác định actor có làm action trên resource không | Input validation, rate limit, data integrity |
| Input validation | Bảo vệ parser, kiểu dữ liệu, độ dài | Tenant/ACL/RBAC check |
| Tenant scope/RLS | Giảm cross-tenant reach | Project/object permission nếu policy yêu cầu |
| Rate limiting | Giảm brute-force, enumeration, DoS | DENY với ID đã bị lộ |
| Data minimization | Tránh trả field ngoài nhu cầu/quyền | Chứng minh quyền trên row |
| Audit/monitoring | Phát hiện và điều tra | Ngăn side effect trái quyền |

Một ứng dụng có UUIDv4 ngẫu nhiên, JWT hợp lệ, rate limiting và WAF **vẫn có thể bị BOLA** nếu route trả object theo ID mà không kiểm tra quyền trên chính object đó.

## 12. Resource ID khác bearer capability và signed URL

Có một trường hợp cần phân biệt: một hệ thống **cố ý phát hành bearer capability** để cho phép người nhận truy cập tài nguyên theo một scope xác định mà không dùng đăng nhập thông thường.

Ví dụ:

~~~text
https://files.example/download?token=<opaque-capability>
~~~

Điều này **không chứng minh “ID ngẫu nhiên là authorization”**. Capability là **credential được phát hành có thẩm quyền**, có ngữ nghĩa cấp quyền rõ. Nó chỉ có hiệu lực sau khi server xác minh credential đúng scope và policy.

### 12.1. So sánh hai loại

| Thuộc tính | Resource ID thuần | Bearer capability có thiết kế |
| --- | --- | --- |
| Mục đích | Chỉ ra object nào | Bằng chứng một quyền đã được cấp |
| Xuất hiện trong URL/log | Thường là locator, không nên coi bí mật | Bí mật có thể bị lợi dụng nếu lộ |
| Có action scope | Không mặc định | Phải chỉ rõ action được phép |
| Có expiry/revocation | Không mặc định | Nên hỗ trợ theo rủi ro |
| Có recipient/session binding | Không mặc định | Có thể bind khi cần |
| Cấp phát theo policy | Không bắt buộc | Phải kiểm tra người tạo link có quyền |
| Kiểm tra khi sử dụng | Object permission | Validity/scope/expiry và các ràng buộc của capability |
| Biết một object ID khác | Không tạo PERMIT | Không có credential tương ứng thì DENY |

**UUID của primary key không nên ngầm trở thành public bearer capability chỉ vì nó khó đoán.**

### 12.2. Ví dụ capability được quản lý

~~~json
{
  "capabilityId": "share-928",
  "resourceType": "document",
  "resourceId": "doc-81",
  "allowedAction": "document.download",
  "tenantId": "north",
  "issuedByPrincipalId": "usr-an",
  "recipientScope": "approved-external-recipient",
  "expiresAt": "2026-11-28T12:00:00Z",
  "maxUses": 1,
  "status": "active",
  "policyVersion": "share-v5"
}
~~~

Đây là **bản ghi thuộc phía server**, không phải token JSON do client được sửa. Nếu token được ký, phải xác minh integrity, issuer, audience và expiry; nếu token là chuỗi ngẫu nhiên, phải sinh bằng CSPRNG và bảo vệ như secret.

Điều kiện sử dụng:

1. Actor phát hành có permission **document.share** với đúng object/tenant, không chỉ document.read.
2. Token có **action/resource/expiry/use-count** và ràng buộc context được định nghĩa.
3. Người sở hữu một **bearer token hợp lệ** có thể dùng quyền trong phạm vi nó cho phép, trừ khi hệ thống yêu cầu thêm recipient/session binding.
4. Một link one-time phải **check và consume atomically**, tránh hai request cùng dùng.
5. Có cách revoke và TTL/revalidation/cache management rõ.
6. Không đưa token vào logs, referrer, telemetry, chat hoặc URL analytics không phù hợp.
7. Revoke link **không thể thu hồi dữ liệu đã được tải/copy**.
8. Nếu CDN/cache đang lưu file, phải xét thời hạn và policy truy cập của bản cache.

### 12.3. “Anyone with the link” là một quyết định policy

Một ứng dụng có thể cho phép **anyone with link** tải tài liệu. Khi đó việc **sở hữu một capability được cấp rõ** là phương thức authorization mà sản phẩm chủ ý thiết kế.

Khác biệt:

~~~text
Không an toàn:
  client biết documentId -> server mặc định PERMIT.

Thiết kế có chủ đích:
  actor có document.share -> tạo capability cho document.download
  -> server kiểm tra token, expiry, action, resource và revoke
  -> trả projection/file theo scope được cấp.
~~~

Không nên tái sử dụng ID chính làm secret cấp quyền nếu ứng dụng cần xoay/thu hồi link mà không đổi identity của resource.

## 13. GraphQL, REST nested endpoint và DataLoader

GraphQL cho phép tham chiếu object qua ID, sau đó truy cập các quan hệ lồng nhau:

~~~graphql
query ShowDocuments {
  document(id: "doc-81") {
    id
    title
    owner {
      id
      privateEmail
    }
    project {
      id
      documents {
        id
        title
      }
    }
  }
}
~~~

Bảo vệ tại resolver **document** chưa đủ nếu resolver **owner.privateEmail** hoặc **project.documents** dùng ID để đọc resource liên quan mà không xét permission trên object đích.

### 13.1. Nested path là bước authorization mới

Ví dụ:

~~~text
user được đọc document doc-81.
doc-81.owner là usr-binh.
user không có quyền đọc privateEmail của usr-binh.

document.title -> có thể PERMIT
owner.privateEmail -> DENY/omit theo field policy
~~~

Owner ID và relation không tự cấp quyền xem toàn bộ profile của owner. Khi resolver đi sang document khác, phải xét lại object/tenant/action thích hợp.

### 13.2. Alias, fragment và DataLoader

GraphQL alias/fragment có thể đưa cùng field vào nhiều đường đọc; guard phải gắn đúng **principal, action, resource** chứ không phụ thuộc alias hiển thị.

DataLoader nên có scope phù hợp với request/actor, hoặc cache có policy-aware isolation. Shared DataLoader trả raw entity được load bởi user đặc quyền có thể làm lộ private fields cho một request khác.

### 13.3. Nested mutation

~~~graphql
mutation {
  moveDocument(
    documentId: "doc-81",
    destinationProjectId: "project-7"
  ) {
    id
  }
}
~~~

Phải kiểm tra document thật, project nguồn, project đích, **document.move** permission, tenant, quan hệ cha–con và trạng thái hiện hành. Chỉ kiểm tra destinationProjectId có dạng UUID hoặc actor được xem project đích là không đủ.

## 14. List, search, pagination và filtering

Các API dưới đây đều nhận ID hoặc context từ client:

~~~http
GET /api/documents?projectId=project-7
GET /api/documents?ownerId=usr-binh
GET /api/documents?sortBy=createdAt
GET /api/documents?cursor=<opaque-value>
~~~

Rủi ro:

- Đổi projectId sang project khác.
- Đổi ownerId rồi xem tài liệu không thuộc quyền.
- Query trả row ngoài tenant nhưng UI chỉ ẩn nút Open.
- Search snippet/title chứa nội dung không được phép xem.
- Count/facets/aggregates làm lộ sự tồn tại hoặc phân loại dữ liệu.
- Dùng pagination cursor của user khác; server lầm tưởng cursor là permission.

**Cursor chỉ là trạng thái phân trang, không tự cấp quyền trên các row tiếp theo**. Ngay cả cursor được ký để chống sửa vẫn không thay kiểm tra object và field permission.

### 14.1. Luồng tìm kiếm an toàn

~~~text
Verify principal/action
  -> apply tenant and allowed project/object constraints
  -> query authorized candidate set
  -> reauthorize per object when required
  -> apply permitted field projection
  -> compute safe pagination/count/facets
  -> return results
~~~

Nếu search index không thể thực thi đầy đủ ACL/ABAC, có thể prefilter theo tenant rồi **reauthorize candidates**. Cẩn thận: totalHits, facets hoặc pagination metadata vẫn có thể lộ thông tin trước bước lọc.

### 14.2. Export và batch

~~~http
POST /api/documents/export
Content-Type: application/json

{
  "documentIds": [
    "doc-81",
    "doc-82",
    "doc-south-99"
  ]
}
~~~

Không kiểm tra document đầu rồi cho cả mảng. Cần:

1. Quyền **document.export** phù hợp, khác read.
2. Tenant, owner/grant và policy **cho từng document thật**.
3. Field/projection được phép đưa vào file.
4. Destination, người nhận, TTL, signed download URL và audit.
5. Semantics atomic hoặc partial theo API contract.
6. Quyền tại thời điểm worker xử lý hoặc scoped delegation hợp lệ.

**PERMIT cho doc-81 không tự áp dụng cho doc-82 hay doc-south-99.**

## 15. Job bất đồng bộ và service principal có quyền rộng

Một lỗi BOLA có thể diễn ra muộn hơn request gốc:

~~~text
t0  User An đưa document IDs vào một yêu cầu export.
t1  API chỉ xác thực An rồi enqueue job.
t2  Worker svc-report có quyền DB rộng nhận ID list.
t3  Job chạy sau 20 phút và xuất mọi resource ID.
~~~

Nếu worker dùng quyền kỹ thuật của mình thay cho quyền nghiệp vụ của An, nó trở thành **confused deputy**: service có đặc quyền bị dùng để thực hiện một yêu cầu mà user không được phép.

Dữ liệu công việc cần lưu có thẩm quyền, không chỉ các ID:

~~~text
actorPrincipalId = usr-an
serviceActor = svc-report
requestedAction = document.export
verifiedTenant = north
requestedResourceIds = [doc-81, doc-82, ...]
delegatedScope = specific actions/resources/time
authorizationPolicyVersion = known revision
~~~

Tại thời điểm xử lý, worker phải tuân theo một trong những hợp đồng được định nghĩa:

- **Reauthorize at execution:** kiểm lại quyền actor hiện hành cho action/resource thật.
- **Scoped delegation:** dùng ủy quyền được cấp trước có integrity, scope, thời hạn và quy tắc revoke rõ.
- **System-purpose workflow:** dùng quyền hệ thống riêng cho tác vụ hệ thống thực, không trả kết quả cho người dùng ngoài quyền.

Không được tin bất kỳ ID nào trong queue chỉ vì “API đã enqueue rồi”; cần xác minh message provenance/integrity, scope và freshness ở điểm thực thi.

### 15.1. Tác vụ download file

Một file được lưu trong object storage có thể dùng object key dài, khó đoán. Nhưng nếu API tải file chỉ nhận key và gọi storage với credential service:

~~~text
GET /api/files/<opaque-storage-key>
  -> server uses global storage credential
  -> streams object without checking user/resource/tenant
~~~

thì đó vẫn là BOLA. Server phải ánh xạ storage key tới record/tenant có thẩm quyền và kiểm tra **file.read** trên resource, hoặc có capability download được phát đúng policy. Không được coi storage key là proof-of-access.

### 15.2. Retry không bỏ qua kiểm tra quyền

Một job từng có PERMIT ở lần đầu có thể retry sau khi user bị revoke hoặc file chuyển tenant. Retry phải tuân theo chính sách quyền tại thời điểm thực thi hoặc delegation còn hiệu lực; không tự dùng success từ attempt cũ làm giấy phép vô hạn.

## 16. Cache, CDN và authorization freshness

Một cache key quá rộng:

~~~text
cache["doc-81"] = {title, private_note, owner_id}
~~~

có thể khiến response giàu quyền của owner bị trả cho viewer hoặc tenant khác. Ngay cả khi **doc-81** là ID rất khó đoán, việc cache key chỉ chứa ID vẫn bỏ qua actor/permission.

Các yếu tố cần cân nhắc để ràng buộc cache hoặc revalidate:

~~~text
principalId, effectivePrincipalId, action,
tenantId, resourceId, fieldProjection,
resourceVersion, policyVersion,
grantRevision, membershipEpoch, relevantABACContext
~~~

Không phải mọi yếu tố phải được nối thành một key literal, nhưng **mọi đầu vào ảnh hưởng đến PERMIT** phải được bảo vệ trước tái sử dụng kết quả.

### 16.1. CDN và HTTP cache

Với dữ liệu cá nhân hóa, cần chọn **private/no-store** khi phù hợp; nếu cache công khai, phải có chính sách authorization cho chính nội dung đó. Không đẩy response private lên CDN public chỉ vì URL là UUID.

Cần kiểm tra Vary semantics, cookie/authentication partitioning, cache-control, TTL và các đường signed URL. CDN hoặc reverse proxy không được làm mất tenant/subject context.

### 16.2. Revocation và stale PERMIT

Sau khi user mất group membership, owner chuyển, document bị khóa hoặc classification đổi, PERMIT cũ có thể còn trong PDP/PEP cache.

Có thể dùng:

- TTL phù hợp mức rủi ro.
- Event invalidation có outbox/retry.
- Authz/tenant/grant revision hoặc epoch.
- Online PDP check cho action nhạy cảm.
- Reconciliation và giám sát propagation lag.

**Cache key đúng không đồng nghĩa thu hồi quyền tức thì.** Phải mô tả và đo được SLA thực tế, đặc biệt với mutation, export và hành động tài chính.

## 17. Rate limiting chống enumeration nhưng không sửa BOLA

Nếu attacker có thể đoán ID tuần tự, họ có thể gửi nhiều request. Rate limiting, query complexity limit, IP/session throttling, chống scraping và error consistency là các biện pháp hỗ trợ.

Tuy nhiên, nếu attacker **đã biết một ID hợp lệ của người khác**, một request duy nhất có thể làm lộ dữ liệu nếu thiếu object authorization. Vì vậy:

~~~text
Unpredictable ID + rate limiting + authentication
  ≠ authorization

Verified actor + action + object + scope + context + DENY rules
  -> authorization decision
~~~

**Không đặt ngưỡng request thấp rồi coi đó là giải pháp cho IDOR.** Test phải chứng minh request trái quyền bị chặn **ngay khi ID đã biết chính xác**.

### 17.1. Chặn resource enumeration và side-channel

Khi yêu cầu bảo vệ sự tồn tại của resource:

- Không trả lỗi khác nhau tiết lộ “ID này tồn tại” cho user ngoài quyền khi không cần thiết.
- Hạn chế lộ totalHits, facets, preview, file metadata và thumbnail.
- Cân nhắc thời gian xử lý/response shape nhất quán theo mức rủi ro.
- Không ghi raw secrets hay dữ liệu ngoài quyền vào error/log để tiện debug.
- Theo dõi nhiều denied object IDs liên tiếp hoặc cross-tenant IDs bất thường.

Không cần tuyên bố xử lý mọi trường hợp trong thời gian hằng số; điều quan trọng là giảm kênh suy diễn có rủi ro, đồng thời **không thay enforcement bằng che giấu**.

## 18. Những biến thể của IDOR thường bị bỏ sót

| Đường truy cập | Tham chiếu do caller kiểm soát | Sai sót dễ gặp | Phải kiểm tra |
| --- | --- | --- | --- |
| **GET detail** | documentId | Chỉ xác thực user và lấy row | document.read đúng object |
| **PATCH update** | documentId | Chỉ check role editor chung | document.update + scope/status |
| **DELETE** | fileId | Xóa khi user biết ID | file.delete + retention |
| **Nested URL** | projectId/documentId | Check projectId nhưng đọc doc bất kỳ | Quan hệ parent thực và child authz |
| **GraphQL field** | objectId, ownerId | Nested resolver thiếu guard | Permission trên từng resource/field |
| **Batch** | array ID | Check item đầu hoặc count | Mỗi object + action |
| **Search** | projectId, ownerId, cursor | Trả raw hit/counter | Discover/filter/projection |
| **Export** | selected IDs | Worker dùng service credential | Export action, mỗi row/field, delegation |
| **File storage** | storageKey | Key dài được coi secret | File mapping và authorization/capability |
| **Webhook** | resourceId trong event | Tin event không được xác minh | Producer provenance và effective authorization |
| **Admin tooling** | arbitrary userId/objectId | Superuser endpoint thiếu giới hạn | Permission admin đúng tenant/resource |
| **Owner transfer** | ownerUserId/newOwnerId | Client tự đổi owner bằng PUT | Quyền transfer + target eligibility |
| **Move/reparent** | folderId/projectId | Gắn vào parent mình có quyền | Quyền nguồn/đích và invariant |
| **Shared cache** | ID-only key | Response của admin trả cho viewer | Authz-aware caching |
| **Async retry** | IDs từ queue | Reuse PERMIT đã hết hiệu lực | Freshness/delegated scope |

### 18.1. Một ID mới sinh cũng phải được kiểm soát

Không chỉ các ID đã tồn tại mới đáng chú ý. Với **POST /projects/:projectId/documents**, caller có thể chọn một project ID thuộc người khác làm parent cho tài liệu mới. Server phải kiểm tra **document.create** trong project đích, tenant và quota/policy, không chỉ xem projectId là UUID hợp lệ.

Một upload file có thể tạo object mới với **ownerId** hoặc **tenantId** do client gửi. Phải gán metadata chủ sở hữu từ **server-side verified context** và xác minh quyền tạo trong scope, không lấy owner/tenant từ body làm sự thật.

### 18.2. ID dạng slug và ID object tương đương

Một đối tượng đôi khi có cả **internal UUID**, **externalReference**, **slug**, **legacy numeric ID** và **storage key**. Tất cả các đường resolve phải ràng buộc cùng resource/policy.

Không chỉ bảo vệ endpoint mới sử dụng UUID trong khi endpoint legacy còn truy cập bằng numeric ID mà thiếu guard. **Đổi cách biểu diễn ID không tự sửa lỗ hổng** nếu mọi alias vẫn có thể dẫn tới cùng object.

## 19. Audit: phát hiện truy cập bằng ID trái quyền

Audit phục vụ kiểm toán và điều tra BOLA mà không tạo thêm kênh tiết lộ dữ liệu.

Một record minh họa:

~~~json
{
  "eventId": "audit-obj-813",
  "requestId": "req-0271",
  "actorPrincipalId": "usr-an",
  "action": "document.read_summary",
  "resourceType": "document",
  "resourceId": "4bb4715a-9cb8-4700-a3e8-d8f5e08fd3aa",
  "resourceTenantId": "south",
  "actorTenantId": "north",
  "policyVersion": "authz-v19",
  "authorizationDecision": "DENY",
  "decisionReason": "tenant_scope_mismatch",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

Đây là ví dụ schema nội bộ. Không bắt buộc phải ghi đầy đủ ID nếu metadata resource quá nhạy cảm với mọi nhân viên; có thể băm/giới hạn trường theo mục đích kiểm toán và quyền truy cập log.

### 19.1. Decision khác enforcement và execution

~~~text
PDP decision = DENY
PEP enforcement = blocked
Business outcome = not_started
~~~

khác với:

~~~text
PDP decision = PERMIT
PEP enforcement = allowed
Business outcome = committed / not_found / conflict / rolled_back
~~~

Nếu **DENY** nhưng database vẫn update, đó là dấu hiệu **PEP bypass hoặc sai sót audit**. Nếu PDP PERMIT nhưng transaction fail, không báo business outcome thành công.

### 19.2. Audit không nên tiết lộ dữ liệu bị chặn

Không nên log toàn bộ document, private note, token hoặc row chỉ để giải thích vì sao user bị từ chối. Có thể ghi **reason code, scope ID, policy version, principal/action/resource type và outcome**.

Audit cần được bảo vệ theo tenant và role. Một support agent không được xem mọi denied resourceId/owner metadata toàn hệ thống nếu không có quyền audit.

### 19.3. Metrics và cảnh báo

| Tín hiệu | Mục đích |
| --- | --- |
| **authz_object_denied_total** | Số request bị chặn cấp object |
| **authz_cross_tenant_denied_total** | Nhiều request vượt tenant |
| **authz_pdp_indeterminate_total** | PIP/PDP lỗi hoặc dữ liệu thiếu |
| **authz_enforcement_mismatch_total** | DENY nhưng side effect thành công |
| **authz_batch_partial_denied_total** | Batch có item không có permission |
| **authz_cache_stale_total** | Cached ALLOW thiếu freshness |
| **authz_unscoped_query_alert_total** | Truy vấn dữ liệu không có scope cần thiết |
| **authz_unknown_action_total** | Action API chưa được khai báo policy |
| **authz_signed_capability_abuse_total** | Capability replay/expiry/recipient sai |
| **authz_suspicious_id_probe_total** | Nhiều object IDs khác nhau bị từ chối |
| **authz_export_scope_denied_total** | Export định tải object ngoài quyền |

Tránh dùng từng **resourceId, userId hoặc raw token** làm metric label cardinality cao. Những dữ liệu đó thuộc audit có truy cập hạn chế.

## 20. Ma trận kiểm thử “không dựa vào ID ngẫu nhiên”

Thiết lập:

- Tenant **north** và **south**.
- User **An** có quyền đọc document **doc-A** thuộc north/project-alpha.
- User **Bình** có quyền đọc/sửa **doc-B** thuộc north/project-beta, An không có grant trên doc-B.
- User **Chi** có quyền đọc **doc-C** ở south.
- Tài liệu có cả ID UUIDv4, UUIDv7, ULID hoặc numeric legacy để test tính độc lập của quyền khỏi định dạng.
- Endpoint GET/PATCH/DELETE, nested project URL, GraphQL, batch/export, search, file download, CDN/cache và async worker.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| An GET doc-A của mình, có read grant | Có thể PERMIT |
| An GET doc-B cùng tenant nhưng không có object grant | DENY/404 theo contract |
| An GET doc-C của south bằng ID chính xác | DENY/404 |
| An biết UUIDv4 doc-C do link bị chia sẻ | Vẫn DENY |
| An biết ULID hoặc UUIDv7 doc-C từ notification | Vẫn DENY |
| An đoán numeric ID legacy của doc-B | Vẫn DENY |
| An tự đổi một ký tự UUID trong URL | Không cấp quyền chỉ vì format hợp lệ |
| An gửi ID sai định dạng | Reject input, không truy cập raw object |
| An là viewer của doc-A thử PATCH doc-A | DENY nếu chỉ có read |
| Bình có editor doc-B thử DELETE doc-B | DENY nếu không có delete permission |
| An có read doc-A thử export doc-A không có export grant | DENY export |
| An đổi ownerUserId trong JSON thành chính mình | Không tạo owner grant |
| An đổi tenantId trong body/header thành north cho doc-C | Server dùng tenant thật, DENY |
| An truyền project-alpha rồi doc-B ở project-beta vào nested URL | Phải xác minh child thật thuộc parent và quyền tương ứng |
| An chuyển doc-B sang project-alpha qua PATCH parentId | Không bypass document.move |
| Actor có tenant reader role nhưng project ACL giới hạn | Phải thực thi đúng chính sách object/project |
| User bị disable nhưng JWT chưa hết hạn | Không cho phép vượt SLA revoke |
| Membership north bị revoke | Không ALLOW chỉ vì ID doc-A còn được biết |
| Document restricted yêu cầu MFA nhưng session không có MFA | DENY |
| Document legal hold, user thử delete | DENY theo policy ngay cả khi owner |
| Document bị soft-delete | Không trả dữ liệu như tài liệu active |
| Bản ghi PIP thiếu classification | Không tự cho PERMIT |
| PDP timeout | INDETERMINATE/fail closed |
| Unknown action ở API mới | Default DENY |
| Client gửi action=read trong body của route export | Route vẫn enforce export action |
| GraphQL resolver document có guard, owner.privateEmail không có | Test phải phát hiện lộ field liên quan |
| GraphQL fragment/alias truy cập cùng field nhạy cảm | Không bypass quyền |
| GraphQL nested documents từ project khác | Check từng object |
| GraphQL mutation đổi projectId | Kiểm tra move/tenant và transaction |
| Batch chứa doc-A, doc-B, doc-C | Kiểm từng item; không xuất object trái quyền |
| Batch chỉ check item đầu | Integration test phải phát hiện lỗi |
| Search query projectId của người khác | Không trả hit/metadata ngoài quyền |
| TotalHits/facets tính trên tài liệu ẩn | Không lộ thông tin nhạy cảm |
| Cursor của Bình dùng trong session của An | Không cấp quyền từ cursor |
| Signed pagination cursor hợp lệ nhưng quyền bị revoke | Không bypass authz |
| File storage key khó đoán được lộ | Không đọc nếu thiếu quyền/capability |
| User có document.read nhưng không có document.share | Không tự tạo public share capability |
| Signed download URL quá hạn | DENY |
| Signed capability đúng token nhưng sai action/resource | DENY |
| Bearer capability one-time bị dùng đồng thời hai request | Không vượt maxUses nếu policy yêu cầu |
| Capability bị revoke trước thời điểm dùng | DENY theo consistency contract |
| CDN cache owner rich response được dùng cho viewer | Không lộ field ngoài quyền |
| Cache tenant south dùng cho north | Không cross-tenant reuse |
| Cached PERMIT sau revoke ACL | Không dùng vượt freshness SLA |
| User đổi role giữa PDP check và PATCH commit | Xử lý race theo mô hình nhất quán |
| UPDATE không có expectedVersion | Test cạnh tranh phát hiện ghi trên snapshot cũ |
| Async export worker có global DB credential | Không dùng service permission để vượt user authorization |
| Export job chạy sau khi user mất grant | Reauthorize/delegation theo policy |
| Queue message bị giả ID/tenant | Worker không tin message không xác thực |
| REST endpoint mới có guard nhưng legacy ID endpoint không có | Test phát hiện BOLA ở đường legacy |
| 401/403/404 khác nhau tiết lộ resource existence | Cân nhắc contract chống enumeration |
| Audit ghi DENY nhưng row vẫn bị sửa | Phát hiện PEP bypass |
| Audit ghi toàn bộ private document khi DENY | Test phát hiện rò dữ liệu trong log |
| Tài liệu mới thêm field secret, serializer cũ trả raw entity | Test schema evolution phát hiện |
| User truyền mảng IDs quá lớn | Giới hạn input/complexity, không làm hỏng authz |
| Rate limit chặn scanning nhưng một ID known vẫn bị đọc trái quyền | Test chỉ ra rate limit không sửa BOLA |

**Một negative test tốt sử dụng ID hoàn toàn chính xác và hợp lệ của người khác.** Nếu kết quả vẫn DENY, ta mới kiểm tra được ranh giới authorization; thử toàn UUID ngẫu nhiên không tồn tại chỉ kiểm tra chức năng not-found.

### 20.1. Kiểm thử “đổi một biến” theo principal–action–resource–context

Để tách nguyên nhân:

1. Giữ principal An và action **document.read**, thay doc-A bằng doc-B: kiểm object permission.
2. Giữ doc-A, thay principal An bằng user không có grant: kiểm principal scope.
3. Giữ An/doc-A, thay **read** bằng **update**: kiểm action mapping.
4. Giữ An/doc-A/read, đổi tenant membership hoặc classification: kiểm context và ABAC.
5. Giữ mọi thứ, đổi định dạng document ID từ UUID sang legacy numeric trong test fixture: quyết định phải vẫn dựa trên policy.
6. Giữ PERMIT nhưng revoke permission giữa kiểm tra và commit: kiểm consistency.
7. Giữ object ID chính xác, gọi bằng GraphQL/batch/storage API: kiểm các PEP khác nhau.

### 20.2. Bất biến không phụ thuộc tính ngẫu nhiên của ID

~~~text
For every protected operation:
  resourceId is a locator only;
  principal must be verified;
  server action must be canonical;
  resource metadata must be trusted;
  tenant/object scope must be checked;
  DENY/unknown must not execute;
  field projection must be authorized;
  mutations must respect transaction/consistency rules.
~~~

Một bất biến hữu ích: **nếu thay ID bằng một ID hợp lệ khác mà principal không có quyền, kết quả phải không cấp truy cập** bất kể ID có đoán được hay không.

## 21. Bài tập tình huống: UUID không ngăn được lộ hóa đơn

**Bối cảnh:** Nền tảng SaaS có tenant **atlas** và **nova**. Hóa đơn được gán UUIDv4 ngẫu nhiên do server tạo.

- An thuộc atlas, có quyền xem hóa đơn **INV-A** của project-alpha.
- Bình thuộc atlas, có quyền xem hóa đơn **INV-B** của project-beta. An không có quyền xem INV-B.
- Chi thuộc nova, quản lý hóa đơn **INV-C**.
- API **GET /invoices/{invoiceId}** yêu cầu đăng nhập nhưng trả row theo ID.
- API **PATCH /invoices/{invoiceId}** có middleware role invoice_editor ở cấp tenant, không kiểm tra project/object ACL.
- UI chỉ hiển thị hóa đơn An được xem và ẩn nút Edit nếu user là viewer.
- An nhận được UUID của INV-B trong notification gửi nhầm.
- An có thể biết ID của INV-C qua một file export không đúng scope.
- Có endpoint **POST /invoices/export** nhận mảng UUID; worker có quyền DB toàn cục.
- Có share link sinh token dài được lưu trong bảng riêng, expiry 24 giờ.
- Một endpoint GraphQL nested **project.documents** có DataLoader dùng chung giữa requests.
- API dùng cache key chỉ chứa invoice ID.
- Admin thu hồi quyền của An nhưng PDP cache còn PERMIT cũ.

**Câu hỏi:**

1. Vì sao UUIDv4 không bảo vệ INV-B nếu An đã biết ID?
2. Middleware yêu cầu đăng nhập đã giải quyết authorization chưa?
3. An có quyền ở atlas nhưng không ở project-beta; cần kiểm tra scope nào khi GET INV-B?
4. Vì sao UI ẩn Edit không ngăn PATCH trực tiếp?
5. Middleware invoice_editor ở tenant đã đủ chưa nếu policy hạn chế theo project/object?
6. Đổi URL tenant thành atlas cho INV-C thuộc nova có giúp An được đọc không?
7. Khi query nested project.documents, cần kiểm tra những quyền và quan hệ nào?
8. Shared DataLoader/cache key invoice ID có thể tạo lỗi gì?
9. Export worker có thể dùng quyền DB của mình để xuất mọi UUID client yêu cầu không?
10. Share token khác invoice UUID ở điểm nào và cần ràng buộc gì?
11. Nếu share link đã hết hạn nhưng CDN vẫn giữ file, có rủi ro gì?
12. Khi quyền An bị thu hồi, PERMIT cache cũ cần được xử lý thế nào?
13. Một audit record BOLA bị chặn nên ghi gì, không nên ghi gì?
14. Nên viết test nào để chứng minh hệ thống bảo vệ cả ID đã bị lộ, không chỉ ID không tồn tại?
15. Cần sửa đường GET, PATCH và export theo những nguyên tắc gì?

**Gợi ý lời giải:**

1. UUID là locator. Khi ID đã lộ, chỉ kiểm tra ID tồn tại sẽ trả INV-B trái quyền.
2. **Chưa.** Authentication chứng minh An là ai, không chứng minh An được đọc INV-B.
3. Kiểm tra tenant thật và project/object grant cụ thể, theo policy của loại invoice.
4. Người dùng gọi API trực tiếp được; PEP phải chặn tại server.
5. Chưa đủ nếu policy buộc giới hạn project/object; phải xét action **invoice.update** trên đúng hóa đơn và context.
6. **Không.** Tenant thật của INV-C là nova, client không được tự định nghĩa tenant của resource.
7. Permission project/discover, quan hệ parent thật và permission trên từng document/field đích theo policy.
8. Response hoặc cached entity của user đặc quyền có thể bị dùng cho user khác; phải isolation/projection/revalidation.
9. **Không.** Quyền kỹ thuật service không phải delegation tự động; cần action export, từng invoice và actor scope.
10. Share token là capability được cấp với action/resource/expiry/revoke, không chỉ là ID chính.
11. Nội dung có thể vẫn được tải ngoài thời hạn token nếu CDN cấu hình thiếu kiểm soát.
12. Invalidation, TTL/epoch hoặc online recheck để đáp ứng SLA; không coi cache ID-only là authority.
13. Principal, action, resource/type, tenant thật, policy version, decision/outcome và requestId; không log nội dung hóa đơn hoặc token bí mật.
14. Dùng **UUID chính xác của INV-B và INV-C** với token An, kỳ vọng DENY; test cả read, update, export và GraphQL.
15. GET kiểm tra object/tenant rồi trả projection; PATCH check update permission và conditional mutation; export kiểm tra từng object/field ở worker hoặc delegated scope đáng tin.

## 22. Checklist triển khai

- [ ] Mọi resource ID được coi là **locator**, không phải bằng chứng PERMIT.
- [ ] Authentication và authorization được phân biệt ở server.
- [ ] UUIDv4/UUIDv7/ULID/numeric ID không làm thay đổi yêu cầu object-level authorization.
- [ ] Mỗi endpoint ánh xạ đúng action theo business semantics.
- [ ] PEP xác minh principal, action, resource thật, tenant và context trước protected read/write.
- [ ] Tenant được xác minh từ session và resource store, không tin body/header/path tùy ý.
- [ ] Object ACL, RBAC, ABAC, ReBAC và mandatory DENY được kết hợp đúng policy.
- [ ] Parent–child relation được xác minh trong nested routes và move/reparent.
- [ ] Không dùng regex UUID, disabled UI hoặc rate limit để thay permission.
- [ ] DENY, NOT_APPLICABLE hoặc INDETERMINATE không được biến thành ALLOW.
- [ ] Data projection loại bỏ field ngoài quyền; không serialize raw ORM entity.
- [ ] PUT/PATCH/JSON Patch kiểm tra action và field write, chống mass assignment.
- [ ] Mutation ràng buộc ID/tenant/version, bảo vệ ACL/grant freshness theo SLA.
- [ ] List/search/filter/count/cursor không tiết lộ object ngoài scope.
- [ ] GraphQL nested resolvers, aliases, DataLoader và batch đều được bảo vệ.
- [ ] Export kiểm tra từng resource/action/field, không chỉ một item đầu tiên.
- [ ] Storage keys, signed URLs, share capabilities và tải file được kiểm soát riêng.
- [ ] Capability được phát hành bởi actor có share permission, có scope/expiry/revoke thích hợp.
- [ ] Async worker không dùng service privilege vượt actor/delegation.
- [ ] Cache và CDN không chia sẻ trái quyền giữa user, tenant, action, projection.
- [ ] Audit phân biệt decision, enforcement và business execution outcome, không rò dữ liệu.
- [ ] Negative tests dùng ID hợp lệ của người khác, không chỉ ID random không tồn tại.
- [ ] Test các đường legacy, admin tools, GraphQL, batch, worker, file storage và cache.
- [ ] Có giám sát enumeration và rate limiting như lớp phụ, không thay authorization.

## Ghi nhớ

**Một ID ngẫu nhiên, kể cả UUIDv4 khó đoán, không phải cơ chế phân quyền.** ID xác định tài nguyên, còn **authorization** phải chứng minh principal được phép thực hiện **action cụ thể trên resource thật trong tenant/context hiện hành**. Khi attacker đã biết một ID hợp lệ, server vẫn phải **DENY** nếu không có grant đúng scope. Vì vậy, cần **PEP tại backend, PDP/PIP đáng tin, tenant/object checks, field projection, conditional mutation, cache/revocation và negative tests** cho GET, PATCH, GraphQL, search, export, worker và file downloads. **Capability/signed URL** chỉ là ngoại lệ có chủ đích khi được phát hành như một credential có scope/expiry và policy riêng, không phải quyền phát sinh tự nhiên từ một resource ID khó đoán.









