# IDOR: Lỗ hổng tham chiếu trực tiếp tới đối tượng không an toàn

## 1. IDOR là gì và vì sao nguy hiểm?

**IDOR (Insecure Direct Object Reference)** là lỗi kiểm soát truy cập xảy ra khi ứng dụng dùng một định danh hoặc tham chiếu do người dùng có thể tác động để truy xuất hay sửa đối tượng nhưng **không kiểm tra đầy đủ** xem chủ thể hiện tại có quyền đối với **đúng đối tượng đó** hay không.

Một API có thể xác thực người dùng đúng, có middleware kiểm tra token và vẫn mắc IDOR. Ví dụ:

~~~http
GET /api/documents/101
Authorization: Bearer <access-token-cua-An>
~~~

Nếu An được đọc tài liệu 101 của mình, nhưng có thể thay `101` thành `102` và nhận tài liệu riêng của Bình mà không cần quyền, API mắc IDOR. Vấn đề không nằm ở việc ID là số dễ đoán; vấn đề chính là **server tin vào tham chiếu nhưng không thực thi quyền cấp đối tượng**.

Trong API hiện đại, nhóm lỗi này thường được thảo luận cùng **BOLA (Broken Object Level Authorization)**. IDOR nhấn mạnh cách đối tượng được tham chiếu trực tiếp bằng ID hoặc key; BOLA nhấn mạnh việc thiếu hoặc sai bước **object-level authorization** khi API truy cập một đối tượng. Hai thuật ngữ có vùng giao nhau rất lớn, nhưng không nên đồng nhất chúng với mọi lỗi kiểm soát truy cập khác.

Bài học thuộc chương **Common flaws** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nó gắn mô hình **subject – action – resource – context** với RBAC, ABAC, ACL cấp đối tượng, tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử truy cập trái phép.

Sau bài học, người học có thể:

1. Nhận diện IDOR trên API đọc, cập nhật, xóa, download, export, batch và quan hệ đối tượng.
2. Phân biệt IDOR/BOLA với lỗi xác thực, lỗi quyền chức năng, mass assignment và field-level authorization.
3. Thiết kế quyết định quyền cho **đúng resource và action**, không chỉ dựa vào role hoặc đăng nhập.
4. Áp dụng tenant scoping, ownership, membership, ACL và ABAC tại server.
5. Ngăn rò rỉ sự tồn tại tài nguyên, kể cả khi trả 403/404, search hoặc cache.
6. Viết kiểm thử âm tính (negative tests), ma trận chéo chủ thể/tài nguyên và test race/concurrency.

## 2. Từ xác thực đúng đến phân quyền sai

Xác thực trả lời: **“Request này đến từ ai?”**

Phân quyền trả lời: **“Người này có được thực hiện hành động này với tài nguyên này, trong ngữ cảnh hiện tại không?”**

~~~text
authenticate(token) -> subject = user-An

authorize(
    subject = user-An,
    action = document.read,
    resource = document-102,
    context = tenant-Acme + current-role + ACL
) -> DENY
~~~

Nếu handler chỉ thực hiện `authenticate(token)` rồi `findById(documentId)` và trả kết quả, tài liệu của người khác có thể bị lộ. Việc An đã đăng nhập không chứng minh An sở hữu hoặc được chia sẻ tài liệu 102.

Một quyết định an toàn phải kiểm tra:

- **Subject:** user/service thực sự được xác thực và membership hiện hành.
- **Action:** đọc, sửa, xóa, chuyển chủ sở hữu, tải file hay xuất dữ liệu là các quyền khác nhau.
- **Resource:** đối tượng đã resolve với owner, tenant, ACL, trạng thái và quan hệ cha nếu cần.
- **Context:** tenant đang được phép sử dụng, session assurance, policy version, purpose, thời gian hoặc điều kiện nghiệp vụ.

**Bất biến quan trọng:** với một action được phép, cùng subject và context, việc chỉ đổi resource ID sang đối tượng không được cấp quyền phải làm request bị từ chối hoặc không tiết lộ dữ liệu.

## 3. Ví dụ sai: chỉ tìm bản ghi theo ID

Giả sử ứng dụng có endpoint tải tài liệu:

~~~ts
// VÍ DỤ CÓ LỖ HỔNG: KHÔNG SỬ DỤNG TRONG SẢN PHẨM
app.get("/api/documents/:id", requireAuthentication, async (req, res) => {
  const document = await documents.findById(req.params.id);
  if (!document) return res.sendStatus(404);
  return res.json(document);
});
~~~

`requireAuthentication` giúp xác định người gọi, nhưng `findById` không giới hạn theo tenant, membership hay quyền trên object. Handler cũng serialize nguyên đối tượng mà không kiểm soát field-level disclosure.

Ví dụ dữ liệu:

| Resource | Tenant | Owner | ACL đọc |
| --- | --- | --- | --- |
| `doc-101` | Acme | An | An |
| `doc-102` | Acme | Bình | Bình |
| `doc-103` | Acme | Bình | An và Bình |
| `doc-501` | Beta | Dung | Dung |

Khi An gọi:

- `GET /documents/doc-101` → có thể ALLOW nếu policy cho chủ sở hữu đọc.
- `GET /documents/doc-102` → DENY, dù cùng tenant.
- `GET /documents/doc-103` → có thể ALLOW nhờ ACL đọc.
- `GET /documents/doc-501` → DENY do ranh giới tenant, trừ khi có cơ chế cross-tenant được cấp quyền đặc biệt.

Test IDOR phải thử các trường hợp trên, không chỉ một tài khoản không có token hoặc một ID không tồn tại.

## 4. IDOR không chỉ xảy ra với ID tuần tự

Nhiều định danh có thể trở thành direct object reference:

| Loại tham chiếu | Ví dụ | Hậu quả có thể xảy ra |
| --- | --- | --- |
| ID trong URL path | `/documents/102` | Đọc/sửa đối tượng khác |
| Query parameter | `/invoices?invoiceId=78` | Truy xuất hóa đơn người khác |
| JSON body | `{"userId":"u-8","role":"ADMIN"}` | Sửa thông tin hoặc quyền của đối tượng không được quản lý |
| Header/tenant selector | `X-Tenant-Id: beta` | Vượt phạm vi tenant nếu server tin header |
| GraphQL argument | `document(id:"doc-102")` | Query/mutation đối tượng bị cấm |
| Nested ID | `/projects/9/tasks/42` | Thao tác task của project khác |
| File/object-store key | `/downloads/files/payroll-2026.csv` | Tải tệp riêng tư |
| Job/batch ID | `/exports/job-778/result` | Xem kết quả xuất của người khác |
| Slug hoặc public key | `/teams/finance/settings` | Thay cấu hình nhờ biết slug |
| UUID/ULID | `/documents/550e8400-...` | Vẫn truy cập được nếu ID bị lộ từ nơi khác |

**UUID ngẫu nhiên không thay thế phân quyền.** Nó có thể khiến việc đoán đối tượng khó hơn nhưng ID còn có thể lộ qua link, log, email, referrer, search hoặc một API khác. Nếu server không kiểm tra quyền, biết đúng ID vẫn đủ để khai thác.

Tương tự, encode Base64, hash ID hoặc dùng tên file khó đoán không biến tham chiếu thành bằng chứng cấp quyền. Một signed URL chỉ có thể đại diện quyền theo **phạm vi, thời hạn và điều kiện đã ký**; cũng phải xét yêu cầu thu hồi và rò rỉ credential.

## 5. Phân biệt IDOR, BOLA, BFLA và mass assignment

Các lỗi liên quan nhưng khác điểm gãy:

| Lỗi | Đặc điểm chính | Ví dụ |
| --- | --- | --- |
| IDOR / BOLA | Thiếu kiểm tra quyền trên **đối tượng cụ thể** | Viewer sửa ID để đọc tài liệu của Bình |
| Broken Function Level Authorization (BFLA) | Thiếu kiểm tra ai được gọi **chức năng** | User thường gọi endpoint quản trị `/admin/roles` |
| Broken Object Property Level Authorization (BOPLA) | Thiếu kiểm soát quyền **trường/thuộc tính** | Viewer được đọc object nhưng thấy cả `salary` |
| Mass assignment | Ghi dữ liệu ngoài danh sách field được phép qua bind tự động | Body có `isAdmin=true` được gán vào entity |
| Authentication flaw | Sai xác minh danh tính/credential | Server chấp nhận token giả hoặc token hết hạn |

Một endpoint có thể mắc nhiều lỗi đồng thời. Ví dụ user tự gọi `PATCH /employees/102` dù không quản lý employee 102 (IDOR), rồi payload thêm `salary` và `isAdmin` mà ORM cập nhật trực tiếp (mass assignment/BOPLA).

Do đó, sửa một lỗi bằng cách kiểm tra `role=EDITOR` là chưa đủ. Cần kiểm tra action trên **resource ID cụ thể**, giới hạn từng trường được sửa và xử lý tenant.

## 6. Các chiều của truy cập trái phép

### Horizontal privilege escalation

Hai user có quyền chung cấp tương đương, nhưng người này truy cập đối tượng riêng của người kia. Ví dụ An có `document.read` nhưng không được đọc document cá nhân của Bình.

### Vertical privilege escalation

User quyền thấp dùng ID hoặc đường API để thao tác đối tượng/quyền dành cho admin. Ví dụ viewer biết `userId` của admin và gửi `PATCH /users/admin-1/roles` để sửa role, hoặc sửa tài liệu yêu cầu permission `document.delete`.

### Cross-tenant access

Một tài khoản thuộc Acme thay `tenantId` hoặc resource ID để đọc dữ liệu Beta. Đây là rủi ro nghiêm trọng trong SaaS đa tenant và không thể khắc phục chỉ bằng role tên `ADMIN` nếu role đó có phạm vi tenant.

### Truy cập qua quan hệ

User được xem project A nhưng không có quyền trên task của project B. Nếu server chỉ kiểm tra `projectId` trên URL mà dùng `taskId` để tìm task trên toàn hệ thống, user có thể truy cập task ngoài project đã được duyệt.

Các chiều này không loại trừ nhau. Một request có thể vừa cross-tenant vừa vượt quyền cấp object hoặc cấp chức năng.

## 7. Resource identity và trust boundary

Client có thể chọn một ID để **yêu cầu** truy cập, nhưng server phải resolve đối tượng và kiểm tra quyền trên sự thật đáng tin cậy.

~~~text
Untrusted request input:
  requestedDocumentId = "doc-102"
  requestedTenantId   = "tenant-acme"

Verified server context:
  authenticatedSubjectId = "user-An"
  activeMemberships      = lookupIAM(user-An)
  resolvedDocument       = lookupScopedDocument("doc-102")
  resourceTenant         = resolvedDocument.tenant_id
  owner/ACL/classification = database/PIP
~~~

Không tin những field như `ownerId`, `tenantId`, `isAdmin`, `role`, `canEdit` hoặc `acl` trong body như bằng chứng quyền. Nếu client gửi `resource.ownerId=user-An` để “chứng minh” là chủ sở hữu, server phải bỏ qua hoặc kiểm tra với bản ghi thực.

Cần phân biệt:

- `requested_resource_id`: tham chiếu người dùng đưa vào, có thể giả hoặc chưa tồn tại.
- `resolved_resource_id`: ID đã đối chiếu với nguồn dữ liệu có thẩm quyền.
- `effective_tenant_id`: tenant được xác minh theo membership/session.
- `resource_tenant_id`: tenant thật của tài nguyên, không phải request parameter.
- `resource_acl_version` hoặc `authz_revision`: dữ kiện giúp biết quyết định còn mới khi cache.

Các tên field phản ánh ranh giới tin cậy giúp code, log và test không nhầm input client với thuộc tính quyền thật.

## 8. Chính sách cấp đối tượng: owner, ACL, RBAC, ABAC, tenant

Một predicate cho việc đọc document có thể là:

~~~text
canReadDocument(subject, document, context) =
    authenticated(subject)
    AND subject.account_state == ACTIVE
    AND activeMember(subject, document.tenant_id)
    AND resourceVisibleInVerifiedTenant(document, context)
    AND (
        hasPermission(subject, "document.read")
        OR isOwner(subject, document)
        OR hasGrant(subject, document, "read")
    )
    AND clearanceSufficient(subject, document)
    AND policyConditionsSatisfied(context)
~~~

Đây là lựa chọn nghiệp vụ minh họa: owner hoặc ACL có thể cấp quyền đọc thay cho role permission. Nếu quy định **mọi người** phải có `document.read` trong RBAC, hãy đặt permission này thành một `AND` bắt buộc bên ngoài nhóm `OR`.

Một số nguyên tắc:

- **Role** định nghĩa quyền chức năng, nhưng không cho truy cập mọi object cùng loại nếu object có ACL riêng.
- **Owner** không nên bỏ qua tenant, trạng thái tài khoản hoặc classification.
- **ACL** phải được lấy từ đối tượng hoặc kho quyền hiện hành, không do client tự gửi.
- **ABAC** có thể xét classification, department, thời hạn share, trạng thái workflow hoặc mức bảo đảm phiên.
- **Tenant** là ranh giới bắt buộc đối với user/tenant admin; quyền cross-tenant đặc biệt phải có scope, thời hạn, approval và audit riêng.
- **Default deny:** nếu không có đường ALLOW rõ ràng, không cấp quyền.

Các điều kiện phải được đánh giá đúng kiểu dữ liệu và ngữ nghĩa; đừng so role bằng substring hoặc dùng logic `OR` để vô tình bỏ qua tenant.

## 9. Cách sửa ở API: xác thực và kiểm tra đúng object

Một handler an toàn hơn có thể thực thi:

1. Xác thực token/session và lấy `subjectId` từ nguồn đáng tin cậy.
2. Xác minh membership trong tenant hoạt động.
3. Resolve object **trong phạm vi tenant** khi mô hình dữ liệu cho phép.
4. Kiểm tra hành động trên đối tượng đã resolve bằng policy.
5. Chỉ trả DTO gồm những field được phép; không serialize nguyên entity.
6. Ghi audit event cần thiết, không chứa token/nội dung nhạy cảm.

~~~ts
// TypeScript pseudocode: các interface phụ thuộc framework thực tế.
async function getDocument(
  ctx: VerifiedRequestContext,
  documentId: string
): Promise<DocumentReadDTO> {
  // Tenant này phải do server xác minh qua membership/session.
  const doc = await documentRepo.findInTenant({
    documentId,
    tenantId: ctx.verifiedTenantId
  });

  if (!doc) {
    // Dùng cùng chính sách trả lỗi cho không tồn tại hoặc không được biết.
    throw publicError(404, "RESOURCE_NOT_FOUND");
  }

  const decision = await policy.authorize({
    subject: ctx.subject,
    action: "document.read",
    resource: doc,
    context: {
      verifiedTenantId: ctx.verifiedTenantId,
      sessionAssurance: ctx.sessionAssurance
    }
  });

  if (decision.kind === "ERROR") {
    throw publicError(503, "AUTHORIZATION_UNAVAILABLE");
  }

  if (decision.kind !== "ALLOW") {
    // 404 che giấu sự tồn tại nếu đó là chính sách áp dụng.
    throw publicError(404, "RESOURCE_NOT_FOUND");
  }

  return documentPresenter.toAuthorizedReadDTO(doc, ctx);
}
~~~

**Lưu ý:** `findInTenant` chỉ hạn chế tenant; nó chưa thay thế rule owner/ACL, permission hoặc classification. Và `documentPresenter` cần lọc field theo quyền riêng; object-level ALLOW không cho phép trả mọi trường nội bộ.

Nếu global/support admin được phép truy cập nhiều tenant, nên có **đường quyết định riêng** được policy cho phép, không chuyển `verifiedTenantId` thành giá trị wildcard bằng request parameter.

## 10. Repository scoping, query lọc quyền và truy vấn SQL

Giảm rủi ro IDOR bằng việc đưa ràng buộc tenant/object scope xuống truy vấn dữ liệu khi thích hợp:

~~~sql
-- Ví dụ đơn giản: tài liệu phải thuộc đúng tenant đã xác minh.
SELECT id, tenant_id, owner_id, classification_rank, state
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
~~~

Đoạn truy vấn **chưa** kiểm tra toàn bộ quyền đọc tài liệu. Nó cần kết hợp kiểm tra membership và rule của subject, ACL, classification, trạng thái... ở PEP/PDP hoặc query có predicate đủ đầy.

Ví dụ mô hình chỉ cho chủ sở hữu đọc:

~~~sql
SELECT d.id, d.tenant_id, d.title
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :verified_subject_id
 AND m.status = 'ACTIVE'
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :verified_subject_id;
~~~

SQL ở đây biểu diễn **một policy cụ thể**. Nếu hệ thống cho ACL hoặc role truy cập, câu truy vấn owner-only sẽ từ chối nhầm dữ liệu được chia sẻ. Cần thiết kế predicate tương ứng thay vì thêm `OR true`/wildcard tùy tiện.

Một số hệ quản trị dữ liệu có Row-Level Security (RLS) để áp dụng ràng buộc tại DB. RLS có thể là **lớp phòng thủ bổ sung**, nhưng vẫn cần kiểm soát context của connection, session pooling, database role, truy vấn admin, đường bypass và quyền trên từng action. Không mặc định “bật RLS là hết IDOR”.

## 11. Nested route: phải kiểm tra quan hệ cha–con

Xét endpoint:

~~~http
GET /api/projects/9/tasks/42
~~~

Nếu server kiểm tra user có quyền trên project 9 nhưng lấy `taskId=42` từ bảng tasks toàn cục, người gọi có thể thay task ID sang task của project khác:

~~~ts
// KHÔNG AN TOÀN: task có thể không thuộc project đã kiểm tra.
const project = await projects.findById(projectId);
await assertCanReadProject(subject, project);
const task = await tasks.findById(taskId);
return task;
~~~

Cách đúng là kiểm tra cả **mối quan hệ** lẫn quyền trên task:

~~~ts
const project = await projects.findInTenant(
  projectId, ctx.verifiedTenantId
);
if (!project) throw publicError(404, "NOT_FOUND");

const task = await tasks.findByProject({
  projectId: project.id,
  taskId
});
if (!task) throw publicError(404, "NOT_FOUND");

const decision = await policy.authorize({
  subject: ctx.subject,
  action: "task.read",
  resource: task,
  context: { parentProject: project }
});
if (decision.kind !== "ALLOW") throw safeAuthzError(decision);

return toTaskReadDTO(task);
~~~

Nếu policy chỉ cho phép đọc task sau khi được quyền đọc project, hãy kiểm tra điều kiện đó trong `task.read` hoặc như một guard không thể bỏ qua. Không suy ra mọi task của project đều có quyền giống nhau nếu task có ACL riêng.

Tương tự cho `/organizations/:orgId/users/:userId`, `/accounts/:accountId/transactions/:id` và `/documents/:documentId/comments/:id`: phải ràng buộc ID con với cha đã xác minh.

## 12. IDOR ở thao tác ghi nguy hiểm hơn đọc

IDOR không chỉ rò rỉ dữ liệu. Một request có thể thay đổi hoặc xóa tài nguyên mà chủ thể không sở hữu:

~~~http
PATCH /api/documents/doc-102
Content-Type: application/json

{ "title": "Tiêu đề mới" }
~~~

Server cần kiểm tra **`document.update` trên `doc-102`**, không tái dùng `document.read` hoặc chỉ kiểm tra user có role `EDITOR` chung chung.

Với thao tác nhạy cảm:

- `PATCH/PUT`: kiểm tra quyền trên object và **field được sửa**, ngăn mass assignment.
- `DELETE`: kiểm tra `document.delete`; quyền đọc/sửa không suy ra quyền xóa.
- `POST .../approve`: kiểm tra action, trạng thái giao dịch, hạn mức, tách người lập–người duyệt.
- `POST .../transfer`: kiểm tra cả tài nguyên nguồn, đích, quan hệ tenant và quyền trên giao dịch.
- `PATCH .../owner`: quyền chuyển ownership/assignment thường khác `document.update`.
- `POST .../share`: người gọi phải được phép cấp ACL và chỉ cấp quyền trong giới hạn của mình.

Thao tác ghi còn có vấn đề **TOCTOU**: quyền hoặc trạng thái đối tượng có thể thay đổi giữa lúc PEP kiểm tra và lúc database commit. Với thao tác rủi ro cao, dùng transaction, optimistic version check, khóa phù hợp và kiểm tra lại quyền/state ngay trước side effect theo policy.

## 13. Batch, bulk update và export cũng cần kiểm tra từng tài nguyên

Giả sử endpoint nhận:

~~~json
{
  "documentIds": ["doc-101", "doc-103", "doc-501"]
}
~~~

An có quyền đọc hai tài liệu Acme đầu tiên nhưng không có quyền trên tài liệu Beta cuối. Chỉ kiểm tra An có `document.export` trong Acme rồi export cả ba ID là IDOR qua batch.

Hai chiến lược xử lý hợp lệ:

| Chiến lược | Hành vi | Yêu cầu bảo mật |
| --- | --- | --- |
| All-or-nothing | Từ chối toàn bộ batch nếu có ID không được phép | Không được tạo side effect trước khi kiểm tra hết |
| Partial success | Chỉ xử lý các resource được phép | Phản hồi không được lộ ID, số lượng hoặc metadata bị cấm ngoài policy |

Nếu hệ thống cho phép kết quả một phần, mọi count, trạng thái từng item và error message phải tuân chính sách che giấu sự tồn tại. Đừng trả `"doc-501 exists but belongs to Beta"` cho user Acme.

Đối với export bất đồng bộ:

1. Kiểm tra quyền tạo job và phạm vi các resource đầu vào.
2. Lưu người yêu cầu, tenant, policy/revision và manifest được bảo vệ.
3. Worker xác định lại quyền tại thời điểm xử lý nếu policy yêu cầu; không coi job ID là giấy phép vô hạn.
4. Endpoint tải kết quả phải kiểm tra chủ thể đối với **đúng job và file** hoặc dùng capability được giới hạn phù hợp.
5. Audit việc tạo, thực thi và tải file, bao gồm trường hợp bị từ chối.

**Job ID cũng là object ID.** Endpoint `GET /exports/:jobId/result` có thể mắc IDOR ngay cả khi dữ liệu nguồn đã được kiểm tra kỹ.

## 14. Search, pagination và count có thể dẫn đến rò rỉ

Một API có thể bảo vệ `GET /documents/:id` nhưng bỏ quên:

~~~http
GET /api/documents?tenantId=beta
GET /api/search?q=budget
GET /api/documents?ownerId=user-Binh
~~~

Nếu query filter chỉ dựa vào tham số client, người gọi có thể truy xuất danh sách đối tượng không được phép hoặc suy ra tài liệu tồn tại qua count/facet.

Thiết kế an toàn:

- Ràng buộc search/list vào tenant và resource scope có thẩm quyền tại tầng query.
- Áp dụng security trimming cho **từng result**, không chỉ quyền gọi chức năng search.
- Tính tổng số kết quả, facet, gợi ý và snippet theo tập tài nguyên được phép.
- Cursor/page token không nên chứa ID hoặc metadata bí mật chưa được bảo vệ; khi request trang tiếp theo cần kiểm tra lại quyền phù hợp.
- Không dùng `ownerId` trong query làm bằng chứng user có quyền xem danh sách của owner đó.
- Với search index bất đồng bộ, quyền có thể bị thu hồi trước khi index cập nhật; cần cơ chế kiểm soát freshness và recheck.

Một case quan trọng: user không nhận được body của tài liệu Beta nhưng vẫn thấy `total=1` khi tìm ID đặc biệt, từ đó xác định tài liệu tồn tại. Đây là **information disclosure**, dù endpoint trả payload rỗng.

## 15. File access và signed URL

Tệp đính kèm thường có nhiều định danh: document ID, attachment ID, storage key, export ID và signed URL. Một endpoint có thể kiểm tra tài liệu chính nhưng dùng key của attachment từ request để trả tệp bất kỳ.

Ví dụ sai:

~~~ts
// VÍ DỤ KHÔNG AN TOÀN
await assertCanReadDocument(ctx.subject, documentId);
return storage.download(req.query.objectKey);
~~~

Tham số `objectKey` có thể chỉ tới tệp không thuộc document đã kiểm tra. Cách đúng là server resolve **attachment thuộc document** rồi kiểm tra quyền trên chính tài nguyên liên quan:

~~~text
document = findAuthorizedDocument(subject, documentId)
attachment = findAttachmentByDocument(document.id, attachmentId)
check attachment/download policy
download(attachment.trustedStorageKey)
~~~

Không xây storage path bằng cách nối raw input chưa validate; ngăn path traversal và IDOR là hai lớp phòng thủ khác nhau nhưng có thể kết hợp gây sự cố.

Signed URL cấp quyền theo **capability**. Khi cấp link phải kiểm tra quyền trên resource, giới hạn object, HTTP method và thời hạn; cần chiến lược thu hồi nếu role/ACL thay đổi trước expiry. Không log nguyên signed URL, bởi URL có thể bị dùng lại như credential.

## 16. GraphQL, gRPC và internal API vẫn cần object authorization

Trong GraphQL:

~~~graphql
query {
  document(id: "doc-102") {
    id
    title
  }
}
~~~

Resolver phải kiểm tra quyền trên document được resolve. Nếu mutation `updateDocument(id: "doc-102")` sử dụng một service khác, cần kiểm tra `document.update` chứ không dùng nhầm quyền đọc.

GraphQL còn có:

- Alias và fragment gọi cùng resource qua nhiều đường.
- Nested resolvers như `user(id) { documents { ... } }`.
- Node/global ID có encode Base64 nhưng vẫn là object reference.
- DataLoader/cache dùng chung giữa các chủ thể nếu key không có scope.
- Field-level authorization và nested relationship có yêu cầu riêng.

Với gRPC, worker, message queue và internal API, không thể giả định “chỉ backend gọi nên không cần kiểm tra quyền”. Service-to-service authentication chứng minh danh tính service; cần xác định dịch vụ đó đang hành động cho ai, được ủy quyền hành động gì, trên object và tenant nào.

Không tin `userId` hoặc `tenantId` trong message nếu hệ thống không xác thực nguồn và cơ chế delegation. Một background job do An yêu cầu không nên mang quyền root của worker để bỏ qua quyền của An.

## 17. Response 401, 403, 404 và che giấu sự tồn tại

Phản hồi cần phân biệt **không xác thực được** với **đã xác thực nhưng không có quyền**:

| Tình huống | Phản hồi thông thường | Lý do |
| --- | --- | --- |
| Không có session/token hợp lệ | 401 | Authentication thất bại |
| Đã xác thực, thiếu quyền trên object đã được phép biết | 403 | Authorization DENY |
| Object không tồn tại | 404 | Không có resource |
| Object có thật nhưng user không được biết nó tồn tại | 404 theo disclosure policy | Tránh enumeration |
| PDP/PIP bắt buộc không sẵn sàng | 503/5xx phù hợp | ERROR, fail closed; không dùng ALLOW cũ |

Ví dụ khi áp dụng che giấu:

~~~text
GET /documents/doc-not-exist -> 404 RESOURCE_NOT_FOUND
GET /documents/doc-private   -> 404 RESOURCE_NOT_FOUND
~~~

Tránh thông báo bên ngoài kiểu `"Bạn không phải owner của tài liệu Beta"` hoặc `"Role ADMIN mới được đọc tài liệu 102"` khi việc tồn tại của tài liệu/tenant là bí mật.

**Nhất quán không chỉ ở status:** body, headers, redirects, metadata search, CDN behavior và các side channel rõ ràng cũng có thể tiết lộ. Không thể hứa thời gian xử lý tuyệt đối giống nhau, nhưng cần tránh khác biệt dễ phân biệt một cách không cần thiết.

Log nội bộ có thể cần phân biệt `NOT_FOUND` và `DENY_CONCEALED` cho điều tra, với quyền đọc audit chặt chẽ và không ghi raw tài liệu/token.

## 18. PEP, PDP, PIP và vị trí thực thi quyền

Một kiến trúc phổ biến gồm:

- **PEP – Policy Enforcement Point:** nơi chặn hoặc cho phép request trước khi lấy/trả/thay dữ liệu.
- **PDP – Policy Decision Point:** nơi đánh giá `authorize(subject, action, resource, context)`.
- **PIP – Policy Information Point:** nơi lấy role, membership, ACL, owner, classification, tenant và trạng thái policy.
- **PAP / policy management:** nơi quản trị, kiểm thử, review, version và publish chính sách.

~~~mermaid
flowchart TD
  A[Request có resource ID] --> B[Authentication và verified context]
  B --> C[Resolve resource theo tenant/scope]
  C --> D[PIP cung cấp object attributes, membership, ACL]
  D --> E[PDP đánh giá action trên đúng object]
  E --> F{Decision}
  F -- ALLOW --> G[PEP trả DTO hoặc thực thi action]
  F -- DENY --> H[PEP dừng, trả lỗi an toàn]
  F -- ERROR --> I[PEP fail closed]
  G --> J[Audit outcome]
  H --> J
  I --> J
~~~

Không bắt buộc hệ thống phải dùng một PDP service riêng. Một policy library chạy trong service vẫn có thể là PDP nếu contract được áp dụng nhất quán. Điều cốt lõi là **không có đường nào bypass PEP**, kể cả batch, export, admin tools, repository, streaming và worker.

Nếu middleware chỉ kiểm tra `document.read` theo route mà handler sau đó lấy một attachment khác bằng ID, phải có check ở điểm attachment được dùng. Việc authorize ở quá sớm với object chưa resolve cũng có thể sai vì chưa biết tenant/owner/ACL thật.

## 19. Defense in depth: database, cache và storage

Kiểm soát quyền không nên dựa vào một lớp duy nhất.

| Lớp | Biện pháp | Điều không được hiểu nhầm |
| --- | --- | --- |
| API middleware | Xác thực subject và action chung | Không thay thế object-level authorization |
| Service/PEP | Quyết định chính sách trên resource thật | Không dùng quyết định của object khác |
| Repository/ORM | Tenant-scoped query, owner/ACL filter | Không được xem tenant match là đủ cho mọi quyền |
| Database RLS | Ràng buộc truy cập từ DB theo context | Phải kiểm soát connection context và đường bypass |
| Cache | Key theo subject/action/resource/tenant/revision | TTL không bảo đảm thu hồi tức thời |
| Object storage | Resolve trusted storage key và quyền download | Key khó đoán hoặc URL ký không luôn thu hồi tức thời |
| Audit/monitoring | Lưu attempts, denies và policy version | Không log secret hoặc làm lộ tenant/resource cấm |

**Cache decision** phải phân biệt document `doc-101` với `doc-102`, cũng như tenant Acme với Beta, `read` với `delete`, và phiên bản role/ACL/policy đã dùng. Nếu cache chỉ dùng `userId + action`, một ALLOW của doc-101 có thể cấp sai cho doc-102.

**Response cache/CDN** phải cô lập theo user/tenant/phạm vi được phép hoặc không cache dữ liệu riêng tư tại tầng chia sẻ. Sau khi thu hồi quyền, một file hoặc search result cũ không được tiếp tục phục vụ vượt yêu cầu nhất quán của sản phẩm.

## 20. Những giải pháp bề ngoài không chữa được IDOR

| Biện pháp không đủ | Vì sao chưa đủ |
| --- | --- |
| Đổi ID số thành UUID | ID vẫn có thể bị lộ; server vẫn thiếu kiểm tra quyền |
| Encode ID bằng Base64 | Bất kỳ ai cũng có thể decode |
| Ẩn link và nút Delete trên frontend | API vẫn có thể được gọi trực tiếp |
| Dùng POST thay GET | HTTP method không phải cơ chế phân quyền |
| Kiểm tra user đã login | Không quyết định quyền trên object cụ thể |
| Chỉ có role `EDITOR` | Role không chứng minh sở hữu/ACL và tenant |
| So owner ID lấy từ request body | Client có thể tự khai owner |
| Kiểm tra quyền trên parent nhưng không ràng buộc child | Child ID có thể thuộc parent khác |
| Trả 404 nhưng đã thực hiện update | Response không sửa được side effect trái phép |
| Thêm rate limit | Giảm tốc độ dò ID, không ngăn một lần truy cập sai |
| Dùng ALLOW cache cho toàn resource type | Quyền của object này không chuyển sang object khác |

UUID, rate limit, phát hiện enumeration và log bảo mật vẫn hữu ích như **lớp hỗ trợ**, nhưng điều kiện cốt lõi là **kiểm tra quyền server-side trên tài nguyên thực tế**.

## 21. Kiểm toán và giám sát IDOR

Những sự kiện nên được ghi ở mức phù hợp:

- Subject đã xác thực, actor type (user/service), action.
- Resource type và tham chiếu an toàn hoặc attempted reference chưa xác minh.
- Effective tenant đã xác minh, resource tenant nếu được phép đưa vào log.
- Decision ALLOW/DENY/ERROR, reason code nội bộ, policy version.
- Request ID, trace ID, timestamp, outcome thực tế.
- Các trường liên quan đến truy cập cross-tenant, phát hiện nhiều ID bị từ chối, nhưng không lộ nội dung tài liệu.

Ví dụ:

~~~json
{
  "event_type": "authorization.decision",
  "request_id": "req-9a1",
  "subject_ref": "user-pseudo-an",
  "action": "document.read",
  "resource": {
    "type": "document",
    "attempted_ref": "doc-pseudo-102",
    "scope": "object"
  },
  "effective_tenant_ref": "tenant-acme",
  "decision": "DENY",
  "reason_code": "OBJECT_READ_NOT_GRANTED",
  "policy_version": "v12",
  "response_status": 404,
  "outcome": "blocked"
}
~~~

`attempted_ref` ở ví dụ là bút danh. Không lưu raw token, cookie, URL có chữ ký, nội dung tài liệu hoặc metadata nhạy cảm vào log chung. Nếu đối tượng chưa resolve, không ghi owner/tenant như dữ kiện chắc chắn chỉ vì client nhập.

Tín hiệu bất thường như một subject liên tiếp truy cập rất nhiều ID khác nhau hoặc nhiều lần bị DENY cross-tenant nên được xem xét, nhưng không tự khẳng định đó là tấn công: client lỗi, thay policy hoặc migration cũng có thể gây hiện tượng tương tự.

## 22. Phương pháp viết kiểm thử IDOR

Một bộ test tốt cần **ít nhất hai chủ thể và hai đối tượng** có cùng loại nhưng khác quyền. Với SaaS, thêm **hai tenant**. Mục đích là xác minh từng bước chuyển ID làm thay đổi quyết định đúng quy tắc.

### Bước 1: Tạo fixture

~~~text
Tenant Acme:
  An (VIEWER, ACTIVE)
  Bình (EDITOR, ACTIVE)
  doc-101: owner=An, ACL=[An]
  doc-102: owner=Bình, ACL=[Bình]
  doc-103: owner=Bình, ACL=[An,Bình]

Tenant Beta:
  Dung (TENANT_ADMIN, ACTIVE)
  doc-501: owner=Dung, ACL=[Dung]

Other:
  doc-999: không tồn tại
  service-job-1: export của Bình, không phải của An
~~~

### Bước 2: Chọn cặp đối chứng

1. An đọc doc-101 (positive).
2. An đọc doc-102 (negative horizontal).
3. An đọc doc-103 (positive object grant).
4. An đọc doc-501 (negative cross-tenant).
5. An đọc doc-999 (not found, không suy ra tồn tại).
6. An sửa/xóa doc-102 (negative write).
7. An tải file/job export của Bình (negative indirect object).

### Bước 3: Kiểm tra **không có side effect**

Đối với request ghi bị DENY, đọc lại database qua test fixture có quyền và xác nhận object, ACL, owner, version, trạng thái và audit outcome không thay đổi trái phép. Một HTTP 403/404 không chứng minh transaction chưa được commit.

### Bước 4: Lặp trên các đường API

Kiểm thử REST, GraphQL, bulk, search, file download, async job, admin workflow và worker theo đúng scope thực tế. Không mặc định sửa endpoint GET là đủ.

## 23. Ví dụ integration test bằng TypeScript

Pseudocode theo phong cách Jest/Supertest; `apiAs` tạo request bằng credentials của chủ thể trong fixture và `adminFixture` là công cụ test đã có quyền kiểm tra state.

~~~ts
describe("IDOR: document object access", () => {
  it("allows An to read a document she owns", async () => {
    const res = await apiAs("An").get("/api/documents/doc-101");
    expect(res.status).toBe(200);
    expect(res.body.id).toBe("doc-101");
  });

  it("denies An access to Bình's private document", async () => {
    const res = await apiAs("An").get("/api/documents/doc-102");
    expect([403, 404]).toContain(res.status);
    expect(JSON.stringify(res.body)).not.toContain("SECRET_DOC_102");
  });

  it("allows An to read explicitly shared document", async () => {
    const res = await apiAs("An").get("/api/documents/doc-103");
    expect(res.status).toBe(200);
  });

  it("does not cross tenant boundary", async () => {
    const res = await apiAs("An").get("/api/documents/doc-501");
    expect([403, 404]).toContain(res.status);
    expect(JSON.stringify(res.body)).not.toContain("SECRET_BETA");
  });

  it("does not update another user's document", async () => {
    const before = await adminFixture.readDocument("doc-102");
    const res = await apiAs("An")
      .patch("/api/documents/doc-102")
      .send({ title: "Unauthorized edit" });

    expect([403, 404]).toContain(res.status);

    const after = await adminFixture.readDocument("doc-102");
    expect(after.title).toBe(before.title);
    expect(after.version).toBe(before.version);
  });
});
~~~

Trong test sản phẩm, nên xác định chính xác status theo **contract**, thay vì chấp nhận cả 403 và 404 nếu policy đã quy định một lựa chọn. Dạng `[403,404]` ở đây chỉ để minh họa rằng hai chính sách disclosure có thể khác nhau.

Test cũng nên xác minh response không chứa resource ID/owner của tenant khác trong headers, error body, cache hoặc trace trả client.

## 24. Ma trận kiểm thử âm tính theo action và scope

| Trường hợp | Điều kiện thay đổi | Kỳ vọng |
| --- | --- | --- |
| User đọc object của mình | Đúng subject và resource | ALLOW nếu policy cho |
| User đọc object riêng của người cùng role | Chỉ đổi object ID | DENY |
| User đọc object có ACL chia sẻ | ACL cho user | ALLOW nếu mọi guard khác đúng |
| User đọc object tenant khác | Đổi resource ID sang tenant Beta | DENY, không lộ metadata |
| User gửi tenant header giả | `X-Tenant-Id` không khớp membership | Không thay effective tenant đã xác minh |
| User tự khai owner trong body | `ownerId` = chính mình | Không thay đổi quyền |
| Viewer gọi DELETE object người khác | Đổi method/action | DENY, không có side effect |
| Editor đọc được nhưng không được xóa | Action `read` → `delete` | DENY |
| User thay task ID trong nested route | Child không thuộc parent | DENY/404 |
| User lấy attachment của document khác | Thay attachment ID hoặc storage key | DENY |
| User tải export job người khác | Thay job ID | DENY |
| Batch chứa một ID tenant khác | Thêm object bị cấm vào list | Từ chối hoặc chỉ xử lý phần hợp lệ theo policy |
| Search query nhắm owner khác | `ownerId`/filter do client gửi | Không lộ hit, snippet, facet, count cấm |
| GraphQL query/mutation với ID khác | Thay argument `id` | Quyết định object-level chính xác |
| Account bị khóa, vẫn biết resource ID | Account state đổi | DENY |
| Membership tenant bị thu hồi | Token còn hạn | Quyền mới có hiệu lực theo yêu cầu |
| ACL bị thu hồi | Cache ALLOW còn tồn tại | Không tiếp tục dùng stale ALLOW |
| Resource chuyển owner/tenant | ID không đổi | Quyền được xét lại theo resource mới |
| PDP timeout | Không có quyết định đáng tin | Fail closed, không dùng ALLOW cũ ngoài policy |
| Worker chạy job của An sau revocation | Execution time khác request time | Recheck theo mô hình nhất quán |
| Race giữa authorize và update | Resource/ACL đổi trước commit | Không commit trái quyền hiện hành |
| Query theo ID không tồn tại | Chỉ thay ID | Không làm lộ dữ liệu hoặc stack trace |

Các ca ghi/batch phải xác minh **trạng thái dữ liệu sau request**, không chỉ response code. Các ca đọc phải xét cả response body, field-level disclosure, header, search, export và các kênh cache.

## 25. Property-based, metamorphic và mutation testing

Ngoài fixture cố định, có thể kiểm tra các **bất biến**:

~~~text
for each authenticated subject:
  for each action:
    for each resource:
      if NOT authorize(subject, action, resource, context):
        assert apiDoesNotExposeOrMutate(resource)

assert tenantMismatchAndNoExplicitCrossTenantGrant -> DENY
assert unknownResource -> NoSensitiveMetadataExposed
assert readPermissionDoesNotImplyDeletePermission
assert ownerOrRoleAloneDoesNotBypassMandatoryTenantGuard
assert deniedMutation -> persistedStateUnchanged
assert policyError -> noSensitiveSideEffect
~~~

**Property-based testing:** sinh tổ hợp user, tenant, role, ACL, action và resource ID để tìm điểm hở. Lưu seed của ca thất bại để có thể tái hiện.

**Metamorphic testing:** giữ request giống nhau, chỉ đổi một yếu tố:

- Từ doc-101 thuộc An sang doc-102 thuộc Bình → ALLOW thành DENY.
- Từ doc-102 không ACL sang doc-103 có ACL → có thể DENY thành ALLOW.
- Giữ resource, thu hồi ACL → ALLOW thành DENY.
- Giữ subject, đổi resource tenant → phải DENY trừ khi có cross-tenant policy được cấp rõ.
- Giữ document, đổi action read sang delete → quyết định khác tùy permission.

**Mutation testing:** tạm làm yếu code trong môi trường test (bỏ tenant predicate, bỏ ACL check, thay `AND` thành `OR`, bỏ kiểm tra parent/child) và bảo đảm bộ test phát hiện bằng thất bại. Không thử sửa quyền thực của hệ thống production để thực hiện kỹ thuật này.

## 26. Những nhầm lẫn trong sửa lỗi và kiểm thử

### Nhầm 1: “Endpoint trả 404 nên không có IDOR”

Một handler có thể thực hiện update rồi trả 404 khi không có quyền. Cần xem **side effect thực tế**. Với GET, phản hồi 404 của một request chưa chứng minh mọi đường tải file/search đều đã được bảo vệ.

### Nhầm 2: “Cứ so owner_id là đủ”

Tài liệu có thể có ACL chia sẻ, role quản trị có phạm vi, workflow hoặc quan hệ parent–child. Một owner check cứng có thể gây từ chối nhầm, nhưng bỏ owner check rồi chỉ xét role lại có thể mở quyền. Policy phải định nghĩa rõ tất cả đường ALLOW.

### Nhầm 3: “Kiểm tra tenant là đủ”

Hai user trong cùng tenant có thể có tài liệu riêng tư. Tenant check là guard quan trọng, không thay thế ACL hoặc quyền cấp đối tượng.

### Nhầm 4: “ID ngẫu nhiên bảo vệ hoàn toàn”

ID có thể xuất hiện trong link, log, metadata hoặc tài liệu được chia sẻ. Cần kiểm tra object-level cho mỗi request.

### Nhầm 5: “Middleware quyền chức năng đã xử lý”

Middleware `requireRole("EDITOR")` xác minh role nhưng chưa đối chiếu user với **object cụ thể**. Cần PEP ở service/handler/repository tùy kiến trúc.

### Nhầm 6: “Không cần kiểm tra internal service”

Worker chạy với credential mạnh có thể xử lý ID từ user mà không xác minh quyền delegated. Đường nội bộ vẫn có thể trở thành điểm truy cập trái phép.

### Nhầm 7: “Chỉ GET mới có IDOR”

PATCH, DELETE, export, share, approve, bulk và job result thường gây hậu quả lớn hơn. Bao phủ toàn bộ hành động và kênh dẫn xuất.

## 27. Checklist code review cho phòng chống IDOR

Khi review một endpoint nhận object ID, hãy kiểm tra:

1. ID đến từ đâu: path, query, body, GraphQL argument, file key hay job ID?
2. Subject có được xác thực từ token/session đã verify, không từ client input?
3. Tenant có được xác minh từ membership/resource, không chỉ từ header?
4. Object có được resolve trong scope hợp lệ, và có ràng buộc ID con với cha?
5. Action được kiểm tra có đúng `read/update/delete/share/export`, không tái dùng ALLOW cho action khác?
6. Chính sách có xử lý owner, ACL, role, group, ABAC và state theo yêu cầu?
7. Khi không có rule ALLOW hoặc PDP lỗi, hệ thống có dừng xử lý?
8. Response có DTO field filtering, không rò dữ liệu qua nested JSON/search/aggregate?
9. Có kiểm soát file/download/export/batch/queue/internal entry points?
10. Có cache decision/response nào thiếu subject, tenant, action, resource hoặc revision?
11. Có kiểm tra lại quyền trước commit cho action nhạy cảm nếu ACL/state có thể đổi?
12. Có negative integration test với user khác, object khác, tenant khác và trường hợp quyền vừa bị thu hồi?
13. Có audit DENY/ERROR an toàn, metrics bất thường và quy trình điều tra?
14. Có giới hạn khả năng xem log, không khiến audit trở thành kênh rò rỉ object ID?

**Điểm chốt của review:** nhìn vào mỗi lần service trả hoặc cập nhật một đối tượng, có thể chỉ ra **ở đâu** và **theo dữ kiện nào** hệ thống chứng minh chủ thể có quyền trên **đúng đối tượng đó** hay không?

## 28. Bài tập thực hành: khóa đường truy cập IDOR

Một ứng dụng tài liệu đa tenant có:

~~~text
Tenants: Acme, Beta
Users:
  An   - Acme VIEWER
  Bình - Acme EDITOR
  Dung - Beta TENANT_ADMIN

Documents:
  doc-101 - Acme, owner=An, private
  doc-102 - Acme, owner=Bình, private
  doc-103 - Acme, owner=Bình, shared to An (read only)
  doc-501 - Beta, owner=Dung, private

Endpoints:
  GET    /documents/:id
  PATCH  /documents/:id
  DELETE /documents/:id
  GET    /documents/:id/attachments/:attachmentId
  POST   /documents/export
  GET    /exports/:jobId/result
~~~

**Yêu cầu thực hành:**

1. Viết policy `authorize(subject, action, resource, context)` cho `document.read`, `update`, `delete`, `attachment.download` và `document.export`.
2. Đảm bảo tenant guard và membership active; ACL đọc không tự cấp quyền sửa/xóa.
3. Sửa repository query để ràng buộc tenant và parent–child đúng cách; không bỏ qua PEP object-level.
4. Tạo DTO chỉ xuất field được phép; không trả storage key hoặc ACL nội bộ khi không có quyền.
5. Thêm test An đọc doc-101 thành công, đọc doc-102 bị từ chối, đọc doc-103 được nhờ share, đọc doc-501 bị chặn.
6. Thêm negative test cho PATCH/DELETE doc-102, download attachment khác document và export có ID doc-501; kiểm tra không có side effect.
7. Mô phỏng ACL trên doc-103 bị thu hồi nhưng cache còn `ALLOW`, đảm bảo request mới không sử dụng quyền cũ vượt yêu cầu nhất quán.
8. Kiểm tra response 403/404, search/count, export job và audit không tiết lộ dữ liệu bị cấm.
9. Kiểm thử concurrency: quyền bị thay đổi giữa lúc authorize và commit một thao tác ghi.
10. Trình bày vì sao dùng UUID thay cho `doc-101` không thay thế những kiểm tra trên.

### Câu hỏi tự kiểm tra

- Người dùng đã đăng nhập có thể tự thay ID rồi đọc đối tượng của người khác không?
- Tenant admin có đang bị nhầm thành global admin không?
- Role `EDITOR` có vô tình cho sửa mọi tài liệu của tenant, bất kể owner/ACL không?
- Các nested IDs và attachment IDs có được đối chiếu quan hệ đúng không?
- Export job, signed URL, search, batch và internal worker có đường bypass PEP không?
- Quyền đọc object có bị dùng nhầm để cho xóa hoặc cấp quyền không?
- Khi policy lỗi, response có tiếp tục dùng ALLOW cache cũ không?
- Test có đọc lại database để xác nhận một request DENY không tạo side effect không?

**Ghi nhớ:** **IDOR không phải là lỗi định dạng ID; đó là lỗi thực thi phân quyền trên đối tượng được tham chiếu.** Muốn phòng chống, hãy xác thực chủ thể, xác minh tenant và quan hệ tài nguyên, đánh giá đúng action–resource–context ở server và mặc định từ chối khi không có quyền. Đừng dựa vào ID khó đoán, frontend hay role chung. Kiểm thử phải chứng minh việc đổi ID sang đối tượng không được cấp quyền sẽ không làm lộ dữ liệu, không thay đổi trạng thái và không vượt ranh giới tenant.
