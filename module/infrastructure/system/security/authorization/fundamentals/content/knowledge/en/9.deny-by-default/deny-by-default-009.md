# Deny cho action mới — Mặc định từ chối khi bổ sung thao tác

> **Chương:** Deny by default  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Khi một tính năng mới xuất hiện, mọi **action mới** phải bị từ chối theo mặc định. Chỉ cấp quyền bằng chính sách tường minh, trong đúng phạm vi subject, resource, tenant và context.

Ứng dụng quản lý tài liệu vốn đã cho phép biên tập viên sửa bản nháp qua action `document.updateDraft`. Một phiên bản sản phẩm bổ sung chức năng **Xuất bản tài liệu**. Nếu endpoint mới kiểm tra lại quyền sửa bản nháp, mọi biên tập viên có thể được xuất bản tài liệu chính thức dù tổ chức chưa từng giao trách nhiệm đó.

**Deny by default cho action mới** là nguyên tắc bảo đảm rằng việc thêm chức năng **không tự tăng đặc quyền** của các role, user, dịch vụ hay token đã tồn tại. Mỗi action mới chỉ được phép khi có quy tắc cấp quyền rõ ràng, áp dụng cho hành động và đối tượng cụ thể, với dữ liệu tin cậy và điều kiện bắt buộc đã được thỏa mãn.

Bài học kết nối mô hình **subject – action – resource – context**, RBAC, ABAC, phân quyền theo đối tượng, cô lập tenant, thực thi tại server, kiểm toán và kiểm thử lỗ hổng truy cập.

Sau bài học, bạn có thể:

- Giải thích vì sao đăng nhập, vai trò quản trị hoặc quyền thực hiện action cũ không tự cấp action mới.
- Phân biệt action **chưa nhận diện**, action **đã đăng ký nhưng chưa cấp quyền**, và action **được cấp nhưng không đủ điều kiện**.
- Tổ chức ma trận role–action để tính năng mới được mở một cách có chủ đích.
- Thiết kế PEP/PDP và mã phía server bảo đảm action lạ, policy thiếu hoặc lỗi đánh giá không dẫn đến ALLOW.
- Kiểm tra mọi đường thực thi, migration, wildcard, cache, data layer và job nền khi phát hành một action mới.
- Viết bài kiểm thử xác nhận những quyền cũ vẫn bị từ chối đối với action mới.

## 1. Nguyên tắc mặc định từ chối áp dụng như thế nào?

Xét tập quyền hiện tại của ứng dụng:

~~~text
document.read
document.updateDraft
~~~

Sau khi bổ sung thao tác:

~~~text
document.publish
~~~

Trạng thái ban đầu của hệ thống phải là:

~~~text
document.publish:
  reader        -> DENY
  editor        -> DENY
  reviewer      -> DENY
  tenant_admin  -> DENY
  legacy_job    -> DENY
~~~

Sau khi chủ sở hữu nghiệp vụ phê duyệt, một chính sách mới có thể cấp quyền `document.publish` cho **reviewer được phân công**, trên tài liệu ở trạng thái phù hợp trong tenant hợp lệ.

> **Mặc định DENY không có nghĩa tính năng sẽ không bao giờ dùng được.** Nó yêu cầu mọi sự mở rộng quyền phải được khai báo, rà soát, kiểm thử và triển khai có chủ đích.

Điều này khác với việc **authentication** xác định người gọi. Người dùng có token hợp lệ vẫn phải qua **authorization** cho đúng action mới.

| Tình huống | Có thể tự cho phép publish không? | Lý do |
|---|:---:|---|
| Người dùng đã đăng nhập | Không | Authentication chưa cấp quyền hành động |
| Editor được sửa bản nháp | Không | `updateDraft` khác `publish` |
| Admin quản lý thành viên trong tenant | Không | Quản trị membership khác xuất bản nội dung |
| Reviewer có role hợp lệ nhưng policy publish chưa được cấp | Không | Không có quy tắc ALLOW rõ ràng |
| Service account có quyền đọc/ghi để đồng bộ | Không | Quyền cũ không suy ra quyền publish |
| Reviewer có policy publish, đúng tài liệu và ngữ cảnh | Có điều kiện | Phải thỏa mọi điều kiện policy |

## 2. Action mới có thể gây rủi ro gì?

Một action thường biểu đạt **ý nghĩa nghiệp vụ** khác với các thao tác đã tồn tại. Ví dụ:

| Action | Hệ quả nghiệp vụ | Điều kiện cấp quyền có thể cần |
|---|---|---|
| `document.read` | Xem dữ liệu | Membership, mức độ chia sẻ, field scope |
| `document.updateDraft` | Sửa bản nháp | Owner, draft, chưa khóa |
| `document.publish` | Công bố một tài liệu chính thức | Reviewer được giao, đã review, chống tự duyệt |
| `document.sharePublic` | Cho người bên ngoài truy cập | Quyền chia sẻ công khai, mức phân loại dữ liệu |
| `document.exportBulk` | Tải nhiều tài liệu | Grant export, giới hạn bản ghi/trường, audit |
| `document.delete` | Xóa tài nguyên | Quyền xóa riêng, trạng thái và quy trình bảo vệ |

Một middleware chỉ kiểm tra “có quyền write” thường không biểu đạt được các hậu quả này. Khi tính năng được bổ sung, lỗi **Broken Function Level Authorization** có thể khiến người gọi thực hiện chức năng vượt quyền. Khi action dùng đúng tên nhưng truy cập sai tài liệu hoặc tenant, hệ thống còn có thể mắc **BOLA/IDOR**.

Định nghĩa action theo mục đích nghiệp vụ. HTTP method `POST`, `PATCH` hay `DELETE` không đủ để mô tả quyền, vì một method có thể được dùng cho nhiều thao tác khác nhau.

## 3. Phân biệt ba loại yêu cầu liên quan đến action mới

| Trường hợp | Ví dụ | Xử lý |
|---|---|---|
| Action **không nhận diện** | `document.publishEverything` không tồn tại trong registry | Không cho phép; báo lỗi phù hợp |
| Action **hợp lệ nhưng chưa có grant/policy** | `document.publish` đã có trong code, role chưa được cấp | `DENY` |
| Action **được cấp nhưng điều kiện sai** | Reviewer muốn publish tài liệu chưa được review | `DENY` |
| Action hợp lệ, có policy, đủ điều kiện | Reviewer publish tài liệu được giao, đã review | Có thể `ALLOW` |
| Policy engine thiếu dữ liệu hoặc lỗi | Không lấy được membership/assignment | Không cấp quyền, xử lý lỗi an toàn |

Một policy engine có thể dùng `NOT_APPLICABLE` khi quy tắc không phù hợp, hoặc `INDETERMINATE` khi không đủ dữ liệu. Đây là trạng thái đánh giá trung gian; PEP chỉ nên thực thi khi nhận **quyết định ALLOW/PERMIT cuối cùng và đáng tin cậy**.

Không đánh đồng mọi từ chối với HTTP `403`. `401` thường chỉ thiếu xác thực; `403` chỉ thiếu quyền; `404` có thể che sự tồn tại của tài nguyên; lỗi hệ thống có thể dùng mã `5xx`. Mã phản hồi khác nhau không làm thay đổi nguyên tắc **không thực hiện hành động khi không đủ căn cứ cấp quyền**.

## 4. Cách các mẫu policy cũ vô tình cấp action mới

### 4.1. Kiểm tra bằng phủ định

~~~ts
// SAI: bất kỳ action mới nào khác delete cũng được mở.
function canUnsafe(role: string, action: string): boolean {
  return role === "editor" && action !== "document.delete";
}
~~~

Với action `document.publish`, hàm trên trả true. Chúng ta muốn liệt kê chính xác những action được phép.

~~~ts
type LegacyAction = "document.read" | "document.updateDraft";
type Action = LegacyAction | "document.publish";

function editorHasRoleGrant(action: Action): boolean {
  switch (action) {
    case "document.read":
    case "document.updateDraft":
      return true;
    case "document.publish":
      return false;
    default:
      return false;
  }
}
~~~

Kết quả của hàm này chỉ là **quyền tiềm năng theo role**, chưa phải kết quả cuối cùng về owner/tenant/trạng thái.

### 4.2. Wildcard tự mở rộng

~~~text
role editor:
  document.*
~~~

Nếu `document.*` có nghĩa “mọi action có tiền tố document”, thêm `document.publish` làm editor nhận thêm quyền **mà không cần sửa role**. Wildcard là một đặc quyền mạnh, cần review cẩn thận mỗi khi registry mở rộng. Với role thông thường, nên lưu tập action cụ thể hoặc dùng các nhóm quyền được rà soát khi thêm thành viên mới.

### 4.3. “Không có deny” thành allow

~~~ts
// SAI: không thấy quy tắc DENY không có nghĩa đã được ALLOW.
const blocked = denyPolicies.some(p => p.matches(request));
return blocked ? "DENY" : "ALLOW";
~~~

Cần chứng minh rằng **có quy tắc ALLOW hợp lệ**, đồng thời không vi phạm điều kiện chặn bắt buộc. Không có quy tắc phù hợp thì **DENY**.

### 4.4. Dùng quyền của endpoint cũ

Nếu `POST /documents/:id/publish` dùng middleware `requirePermission("document.updateDraft")`, cả editor có quyền sửa nháp cũng được publish. Endpoint mới phải yêu cầu đúng `document.publish`; cần rà soát các endpoint cũ có thể tạo hiệu ứng tương tự, chẳng hạn `PATCH /documents/:id` cho phép tự đặt `status=published`.

## 5. Định nghĩa hợp đồng action trước khi cấp quyền

Một action mới cần có ngữ nghĩa rõ ràng:

~~~yaml
action: document.publish
resourceType: document
scope: tenant_and_document
requiredConditions:
  - authenticated_subject_active
  - tenant_membership_active
  - reviewer_role
  - reviewer_assigned_to_resource
  - reviewer_is_not_author
  - document_status_reviewed
  - document_not_locked
effect:
  - transition_status_to_published
default: DENY
~~~

Đây là cấu trúc **minh họa policy**, không phải metadata bài học. Hệ thống thực tế phải thống nhất tên action, phạm vi resource, những thuộc tính policy cần và cách thực thi.

Trước khi mở action mới, trả lời:

1. **Ai** có trách nhiệm nghiệp vụ cho action này?
2. **Thao tác** có thể đọc, ghi, công khai, xuất hoặc xóa dữ liệu gì?
3. **Resource nào** bị tác động và quan hệ cha/con/tenant được xác định thế nào?
4. **Ngữ cảnh nào** là bắt buộc: trạng thái đã duyệt, assignment, MFA, thời hạn?
5. **Tác động phụ** có liên quan: gửi thông báo, tạo URL công khai, cập nhật chỉ mục?
6. **Ai phê duyệt việc cấp quyền**, và policy/grant được review, version, thu hồi ra sao?
7. **Nếu policy thiếu hoặc đánh giá lỗi**, hành động có chắc chắn không chạy không?

Nếu publish còn bao gồm chia sẻ công khai, phải định nghĩa rõ policy của action tổng hợp hoặc yêu cầu quyền `document.sharePublic` riêng. Không thêm tác động nhạy cảm rồi âm thầm tận dụng quyền `updateDraft`.

## 6. Ma trận quyền trước và sau rollout

Giả sử ứng dụng có các role theo tenant: `reader`, `editor`, `reviewer` và `tenant_admin`.

| Role | `document.read` | `document.updateDraft` | `document.publish` khi mới deploy |
|---|:---:|:---:|:---:|
| Reader | Có điều kiện | Không | **DENY** |
| Editor | Có điều kiện | Nếu owner và draft | **DENY** |
| Reviewer | Có điều kiện | Không mặc định | **DENY** |
| Tenant admin | Có điều kiện | Không mặc định | **DENY** |
| Service account cũ | Theo scope riêng | Theo scope riêng | **DENY** |

Sau khi được phê duyệt, **chỉ** reviewer hợp lệ được cấp policy publish:

| Chủ thể | Quyền `document.publish` sau duyệt | Phạm vi |
|---|---|---|
| Reader | DENY | Không được cấp |
| Editor | DENY | Không suy quyền từ update |
| Reviewer | **ALLOW có điều kiện** | Đúng tenant, được phân công, tài liệu reviewed, không khóa |
| Tenant admin | DENY | Quyền quản lý tenant không bao gồm xuất bản |
| Service account cũ | DENY | Nếu cần publish, phải thiết kế scope/service grant riêng |

Ma trận trước và sau giúp reviewer đánh giá **chênh lệch quyền** của phiên bản mới. Không nên tự động chạy migration kiểu “role nào có update thì cấp publish”.

## 7. Viết policy cấp action mới theo RBAC, ABAC và object-level

Dùng tình huống sau:

~~~text
Tenant t1:
  u17 = editor
  u18 = reviewer
  u19 = tenant_admin
  doc42 = owner u17, assignedReviewer u18, status reviewed, unlocked
  doc43 = owner u17, assignedReviewer u19, status reviewed, unlocked
  doc45 = owner u17, assignedReviewer u18, status draft, unlocked
  doc46 = owner u17, assignedReviewer u18, status reviewed, locked

Tenant t2:
  u18 = reader
  doc44 = owner u20, assignedReviewer u18, status reviewed, unlocked
~~~

Chính sách minh họa:

~~~text
ALLOW document.publish khi:
  subject.active = true
  AND membership.active = true
  AND membership.userId = subject.id
  AND membership.tenantId = resource.tenantId
  AND membership.role = reviewer
  AND resource.assignedReviewerId = subject.id
  AND resource.ownerId != subject.id
  AND resource.status = reviewed
  AND resource.locked = false
Ngược lại: DENY
~~~

- **RBAC:** role reviewer được xem xét cấp quyền.
- **ABAC:** `status=reviewed`, `locked=false`.
- **Object-level:** đúng tài liệu và reviewer đã được phân công; không tự duyệt.
- **Tenant:** membership và resource phải thuộc cùng tenant.
- **Default deny:** không đạt toàn bộ điều kiện thì không có ALLOW.

| Yêu cầu | Decision |
|---|---|
| `u18` publish `doc42` ở t1 | ALLOW nếu policy đã được cấp |
| `u17` publish `doc42` | DENY vì role editor, đồng thời là tác giả |
| `u18` publish `doc43` | DENY vì không được phân công |
| `u18` publish `doc45` | DENY vì tài liệu còn draft |
| `u18` publish `doc46` | DENY vì đã khóa |
| `u18` publish `doc44` ở t2 | DENY vì tại t2 chỉ là reader |
| `u19` publish `doc42` | DENY vì admin không mặc nhiên có quyền publish |

Một quyền theo ACL/ReBAC như `canRead(user, document)` không suy ra `canPublish(user, document)`. Nếu cần cấp publish theo từng đối tượng, quy tắc phải nhắc đến **chính action publish** và mọi ràng buộc bắt buộc.

## 8. TypeScript: chỉ ALLOW trong những nhánh đã định nghĩa

Ví dụ dưới đây nhận các thuộc tính đã được server kiểm chứng. Client chỉ gửi ID và yêu cầu thao tác; `role`, `ownerId`, `assignedReviewerId` và `status` phải lấy từ nguồn dữ liệu thẩm quyền.

~~~ts
type Action =
  | "document.read"
  | "document.updateDraft"
  | "document.publish";

type Role = "reader" | "editor" | "reviewer" | "tenant_admin";

type Subject = { id: string; suspended: boolean };
type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  assignedReviewerId: string | null;
  status: "draft" | "reviewed" | "published";
  visibility: "team" | "private";
  locked: boolean;
};
type Decision = {
  effect: "ALLOW" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "document-access-v3";

const allow = (reasonCode: string): Decision => ({
  effect: "ALLOW", reasonCode, policyVersion: POLICY_VERSION
});
const deny = (reasonCode: string): Decision => ({
  effect: "DENY", reasonCode, policyVersion: POLICY_VERSION
});

function decide(
  subject: Subject,
  membership: Membership | null,
  resource: Document,
  action: Action,
  requestedTenantId: string
): Decision {
  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!membership?.active || membership.userId !== subject.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (
    membership.tenantId !== requestedTenantId ||
    resource.tenantId !== requestedTenantId
  ) {
    return deny("TENANT_MISMATCH");
  }

  switch (action) {
    case "document.read":
      return resource.visibility === "team" ||
        resource.ownerId === subject.id ||
        (membership.role === "reviewer" &&
         resource.assignedReviewerId === subject.id)
        ? allow("READ_GRANTED") : deny("READ_NOT_GRANTED");

    case "document.updateDraft":
      return membership.role === "editor" &&
        resource.ownerId === subject.id &&
        resource.status === "draft" &&
        !resource.locked
        ? allow("OWNER_DRAFT_UPDATE") : deny("UPDATE_NOT_GRANTED");

    case "document.publish":
      return membership.role === "reviewer" &&
        resource.assignedReviewerId === subject.id &&
        resource.ownerId !== subject.id &&
        resource.status === "reviewed" &&
        !resource.locked
        ? allow("ASSIGNED_REVIEWER_PUBLISH") : deny("PUBLISH_NOT_GRANTED");

    default:
      // Runtime có thể nhận dữ liệu lạ dù type đã được khai báo.
      return deny("UNKNOWN_ACTION");
  }
}
~~~

Những bảo đảm của mẫu code:

1. Không có nhánh cấp quyền `default`. Action chưa biết bị từ chối.
2. Có kiểm tra membership và tenant trước mọi nhánh ALLOW.
3. Mỗi action có quy tắc riêng, ngăn cập nhật bản nháp tự trở thành publish.
4. `assignedReviewerId` và `ownerId` phải đúng **đối tượng thực**, không phải dữ liệu client tự khai.
5. Policy version giúp audit và kiểm thử hồi quy khi tính năng được mở.
6. TypeScript chỉ bảo vệ lúc biên dịch; dữ liệu runtime từ API, DB hoặc dịch vụ ngoài cần được kiểm tra schema.

### Kiểm thử quyết định cho action mới

~~~ts
const subject = { id: "u18", suspended: false };
const membership = {
  userId: "u18", tenantId: "t1",
  role: "reviewer" as const, active: true
};
const doc = {
  id: "doc42", tenantId: "t1", ownerId: "u17",
  assignedReviewerId: "u18",
  status: "reviewed" as const,
  visibility: "team" as const, locked: false
};

expect(decide(
  subject, membership, doc, "document.publish", "t1"
).effect).toBe("ALLOW");

expect(decide(
  subject, membership,
  { ...doc, status: "draft" },
  "document.publish", "t1"
).effect).toBe("DENY");

expect(decide(
  subject, membership,
  { ...doc, assignedReviewerId: "u19" },
  "document.publish", "t1"
).effect).toBe("DENY");
~~~

Một bộ unit test của policy **không thay thế** integration test: endpoint thực phải gọi policy, tải đúng dữ kiện và không có đường bypass.

## 9. PEP phải thực thi action mới ở server

Trong kiến trúc authorization:

- **PAP:** quản lý định nghĩa và phiên bản policy.
- **PIP:** cung cấp membership và trạng thái đối tượng tin cậy.
- **PDP:** đánh giá policy, trả ALLOW/DENY.
- **PEP:** chặn request và thực thi quyết định tại API/service/data layer.

~~~mermaid
flowchart TD
    A[Client gọi publish] --> B[Authentication nhận diện subject]
    B --> C[PEP xác định action document.publish]
    C --> D[Tải membership và document theo tenant]
    D --> E[PDP đánh giá policy mới]
    E --> F{ALLOW cuối cùng?}
    F -- Không --> G[PEP từ chối]
    F -- Có --> H[PEP cập nhật có điều kiện]
    H --> I[Audit kết quả]
    G --> I
~~~

Một endpoint publish có thể trông như sau:

~~~ts
async function publishDocument(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return response(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return response(400);

  const membership = await memberships.findForUser(
    actor.id, tenantId
  );
  const document = await documents.findByIdAndTenant(
    documentId, tenantId
  );
  if (!membership || !document) return response(404);

  const decision = decide(
    actor, membership, document,
    "document.publish", tenantId
  );
  if (decision.effect !== "ALLOW") return response(403);

  const changed = await documents.publishIfStillAuthorized({
    actorId: actor.id, tenantId, documentId
  });

  return changed ? response(204) : response(409);
}
~~~

Các hàm repository là ví dụ kiến trúc. `publishIfStillAuthorized` phải **kiểm tra lại các điều kiện có thể thay đổi tại thời điểm ghi**. Nếu membership bị thu hồi hoặc tài liệu chuyển trạng thái sau lúc PDP cho phép, DB không được tiếp tục ghi dựa trên một quyết định cũ. Đây là lỗi **TOCTOU** (time of check to time of use).

### Một lệnh cập nhật có điều kiện

~~~sql
-- $1: documentId từ route đã kiểm tra
-- $2: tenantId từ route đã kiểm tra
-- $3: actorId từ phiên xác thực
UPDATE documents AS d
SET status = 'published'
WHERE d.id = $1
  AND d.tenant_id = $2
  AND d.status = 'reviewed'
  AND d.locked = FALSE
  AND d.assigned_reviewer_id = $3
  AND d.owner_id <> $3
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $3
      AND m.tenant_id = d.tenant_id
      AND m.role = 'reviewer'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING d.id;
~~~

Câu lệnh dùng **tham số SQL** và chỉ đổi `status`; không nhận toàn bộ body để ghi `ownerId`, `role` hoặc quyền chia sẻ. Với yêu cầu thu hồi tức thời giữa các giao dịch đồng thời, cần thiết kế thêm isolation, locking hoặc cơ chế đồng bộ phù hợp; truy vấn có điều kiện không tự giải quyết mọi tình huống đua.

Nếu publish còn gửi thông báo hoặc phát hành sự kiện, tác động phụ phải gắn với **cập nhật thực sự thành công**, có thể dùng transactional outbox khi phù hợp. Không phát sự kiện “đã publish” khi kết quả cuối cùng là DENY hoặc cập nhật thất bại.

## 10. Rà soát các lối đi có thể tạo hiệu ứng publish

Một action có thể được gọi qua nhiều bề mặt:

| Bề mặt | Cách bypass thường gặp | Kiểm soát cần có |
|---|---|---|
| REST publish endpoint | Thiếu middleware/policy mới | Kiểm đúng `document.publish` |
| GraphQL mutation | Resolver không gọi kiểm quyền | Dùng PEP ở resolver/service |
| Batch publish | Kiểm quyền một tài liệu, xử lý cả danh sách | Kiểm tra từng resource và định nghĩa xử lý batch |
| API PATCH cũ | Editor tự set `status=published` | Field allowlist, action riêng và guard ở data layer |
| Admin console | Tin vào nút chỉ admin thấy | Server vẫn kiểm quyền theo nghiệp vụ |
| Background job | Dùng tài khoản dịch vụ có quyền quá lớn | Scope action/tenant/resource và ủy quyền rõ ràng |
| Event consumer | Xử lý sự kiện publish từ nguồn chưa được xác thực | Kiểm chứng nguồn và thẩm quyền |
| API nội bộ | Tin rằng gọi từ mạng nội bộ là đủ | Service identity và quyền object/tenant |
| Công cụ import | Set trạng thái hàng loạt không qua workflow | Kiểm soát chuyển trạng thái theo policy |

Đặc biệt, **bảo vệ endpoint mới là chưa đủ** nếu đường ghi cũ có thể tạo ra cùng hiệu ứng. Khi bổ sung publish, cần kiểm tra mọi nơi có thể đổi trạng thái tài liệu thành `published`.

## 11. Feature flag, policy rollout và migration

**Feature flag** có thể quyết định nhóm người dùng nào thấy hoặc dùng giao diện mới, nhưng **không tự cấp quyền** cho thao tác.

~~~text
Cho thực hiện publish khi:
  tính năng đã được bật cho phạm vi đang xét
  AND PDP trả ALLOW cho subject + action + resource + context
  AND PEP và data layer thực thi đầy đủ điều kiện
~~~

Một quy trình triển khai an toàn:

1. **Định nghĩa contract:** hành động, tác động, dữ liệu và điều kiện.
2. **Đăng ký action với mặc định DENY**, chưa cấp cho role nào.
3. **Rà soát wildcard và quyền chung:** `document.*`, `manage`, `write`.
4. **Bổ sung PEP** ở mọi đường dẫn có thể thực hiện action.
5. **Bảo vệ data layer** để không có cách đổi status trái policy.
6. **Viết test DENY cho role cũ**, test ALLOW có điều kiện cho role mới được chọn.
7. **Triển khai theo thứ tự fail-closed:** code xuất hiện trước policy cấp quyền cũng không tạo ALLOW.
8. **Cấp grant được duyệt** cho một nhóm nhỏ reviewer, trong đúng tenant/resource.
9. **Theo dõi audit và kết quả thực thi**, kiểm tra lỗi và quyền bất thường.
10. **Review mở rộng/rollback:** không để quyền tồn dư khi tính năng bị tạm dừng.

| Giai đoạn | Code hỗ trợ publish | Grant publish | Kết quả |
|---|:---:|:---:|---|
| Trước release | Không | Không | Không có chức năng |
| Đã triển khai code | Có | Không | **DENY** |
| Pilot được phê duyệt | Có | Một số reviewer được cấp | ALLOW có điều kiện |
| Mở rộng đúng quy trình | Có | Nhóm được duyệt bổ sung | ALLOW có điều kiện |
| Thu hồi/rollback | Có thể còn code | Grant thu hồi hoặc flag tắt | Không thực thi |

Migration kiểu “mọi role có `document.updateDraft` được thêm `document.publish`” là một quyết định mở rộng quyền cần thẩm định, không phải bước kỹ thuật mặc định.

## 12. Cache, phiên bản policy và action mới

Một cached ALLOW quá rộng có thể vô tình mở action mới:

~~~text
Sai: cache key = userId + resourceType
~~~

Nếu `u17` từng được ALLOW `document.updateDraft`, cache chỉ có user và loại tài nguyên có thể trả nhầm ALLOW khi user gọi `document.publish`.

Khóa/chiến lược cache phải phản ánh **subject, action, resource type, resource ID, tenant, thuộc tính ảnh hưởng quyết định và policy version**, hoặc thiết kế cơ chế phân vùng/invalidation tương đương.

~~~text
Một cache key cần phân biệt:
  userId
  action
  resourceId và resourceType
  tenantId
  policyVersion
  trạng thái/thuộc tính và hiệu lực liên quan
~~~

Đối với action nhạy cảm, có thể chọn tái kiểm tra gần thời điểm thực thi thay vì cache decision. Nếu policy mới chưa đồng bộ giữa các node, **không mặc định ALLOW** vì một service cũ không nhận biết action.

Với grant tạm thời hoặc quyền bị thu hồi, cần giới hạn TTL và kiểm tra độ mới. Một hành động được cấp ở thời điểm T không có nghĩa có thể dùng mãi khi membership, assignment hoặc trạng thái tài liệu đã đổi.

## 13. Audit action mới: quyết định và kết quả thực thi

Ví dụ bản ghi audit:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-pub-018",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.publish",
  "resourceType": "document",
  "resourceId": "doc42",
  "decision": "DENY",
  "reasonCode": "PUBLISH_NOT_GRANTED",
  "policyVersion": "document-access-v3",
  "enforcementResult": "BLOCKED"
}
~~~

Ghi lại role/action, tenant, resource, phiên bản policy, lý do tổng quát và kết quả thực thi giúp kiểm tra việc action mới có vô tình được cấp hay không.

**Decision và enforcement result là hai thông tin khác nhau.** PDP có thể trả ALLOW, nhưng DB không thay đổi vì tài liệu bị khóa trong lúc thực hiện. Audit không nên ghi thao tác thành công chỉ vì đã có quyết định ALLOW.

Tránh log token, cookie, mật khẩu, payload tài liệu hoặc trường nhạy cảm không cần thiết. Quyền truy cập audit và thời hạn lưu cũng phải được quản lý. Nếu thông báo lỗi cho client, không tiết lộ chi tiết resource của tenant khác qua lý do nội bộ.

## 14. Kiểm thử action mới phải tập trung vào DENY

Chuẩn bị nhiều người dùng, tenant, trạng thái tài liệu và đường truy cập. Một bộ test có ý nghĩa cần bao gồm:

| Ca thử | Kết quả mong đợi |
|---|---|
| Code publish đã deploy nhưng policy/grant chưa cấp | DENY mọi role |
| Editor có quyền update gọi publish | DENY |
| Tenant admin có quyền đổi role gọi publish | DENY |
| Reviewer chưa được cấp publish | DENY |
| Reviewer được cấp, đúng assignment, reviewed, không khóa | ALLOW |
| Reviewer được cấp, sai assignment | DENY |
| Reviewer được cấp, tài liệu vẫn draft | DENY |
| Reviewer được cấp, tài liệu khóa | DENY |
| Reviewer là tác giả tài liệu | DENY theo chính sách chống tự duyệt |
| Role reviewer ở tenant A publish tài liệu B | DENY |
| Client tự gửi `role=reviewer` hoặc `status=reviewed` | Không tăng quyền |
| Action chưa đăng ký `document.publishEverything` | Không ALLOW |
| Không tìm được PIP/policy hoặc engine lỗi | Không ALLOW |
| Cache ALLOW của update được dùng cho publish | Không ALLOW |
| PATCH cũ thử ghi `status=published` | DENY hoặc từ chối trường không được phép |
| GraphQL, batch, service/job gọi publish | Kiểm cùng action và resource |
| Membership/assignment/status đổi sau khi đánh giá | Không thực hiện ghi trái phép |
| Tắt flag/thu hồi grant | Không còn publish |

Ngoài unit test policy, cần **integration/API test** kiểm tra dữ liệu không thay đổi và các tác động phụ không xảy ra khi bị từ chối. Đừng chỉ kiểm mã HTTP; phải kiểm tra database, event và file được tạo.

Ví dụ kiểm thử hồi quy cho role cũ:

~~~ts
const legacyRoles = [
  "reader", "editor", "tenant_admin"
] as const;

for (const role of legacyRoles) {
  test(role + " cannot publish by default", () => {
    const user = { id: "u18", suspended: false };
    const membership = {
      userId: "u18",
      tenantId: "t1",
      role,
      active: true
    };
    const resource = {
      id: "doc42", tenantId: "t1",
      ownerId: "u17", assignedReviewerId: "u18",
      status: "reviewed" as const,
      visibility: "team" as const,
      locked: false
    };
    expect(decide(
      user, membership, resource, "document.publish", "t1"
    ).effect).toBe("DENY");
  });
}
~~~

Kiểm thử này bảo đảm rằng việc xuất hiện action mới **không thay đổi đặc quyền của role cũ**. Bổ sung các test cho mọi role và mọi entry point theo thực tế dự án.

## 15. Bài tập áp dụng: thêm quyền vào hệ thống hóa đơn

Hệ thống hóa đơn đang có:

~~~text
invoice.read
invoice.updateDraft
~~~

Role `accountant` được sửa hóa đơn nháp mình phụ trách. Phiên bản mới thêm `invoice.approve`, `invoice.exportBulk` và `invoice.shareExternal`. Hãy trả lời:

1. Sau khi deploy, accountant có tự được ba action mới không?
2. Có thể dùng `requirePermission("invoice.updateDraft")` cho endpoint approve không?
3. Nếu policy dùng `if (action !== "invoice.delete") ALLOW`, hành động mới nào bị mở sai?
4. Admin tenant A muốn export hóa đơn tenant B. Cần kiểm tra gì?
5. Request cũ `PATCH /invoices/:id` gửi `approved=true`. Server cần làm gì?
6. Policy approve yêu cầu `assignedApproverId` nhưng PIP không tải được trường đó. Có thể cho tiếp không?
7. Flag export được bật cho tenant A có tự cấp `invoice.exportBulk` cho mọi người không?
8. Job export tạo lúc user còn quyền nhưng chạy khi quyền đã bị thu hồi; cần xác định điều gì?
9. Role accountant có wildcard `invoice.*`. Thêm shareExternal có thể gây hậu quả gì?
10. PDP cho ALLOW nhưng lệnh cập nhật không thành công do hóa đơn vừa khóa. Audit nên ghi ra sao?

**Đáp án và giải thích:**

1. **Không.** DENY mặc định cho đến khi có chính sách cấp quyền.
2. **Không.** Sửa và phê duyệt là hai hành động với điều kiện khác nhau; có thể còn yêu cầu chống tự duyệt.
3. **Cả ba** và mọi action mới khác delete đều có thể bị mở nhầm.
4. Kiểm tra membership tại tenant B, policy export, tập hóa đơn được phép xem và các điều kiện cụ thể.
5. Từ chối hoặc bỏ qua field không được phép; không cho cập nhật trạng thái bằng action sửa bản nháp.
6. **Không.** Thiếu thuộc tính bắt buộc không thể cấp ALLOW.
7. **Không.** Feature flag điều khiển rollout; policy quyết định quyền.
8. Actor, tenant, phạm vi export và thời điểm cần tái kiểm tra theo chính sách thu hồi.
9. Wildcard có thể cấp quyền chia sẻ ra ngoài ngoài ý muốn; cần review giới hạn và cân nhắc quyền tường minh.
10. Ghi quyết định ALLOW và **kết quả thực thi thất bại/bị chặn** riêng biệt.

### Câu hỏi tự kiểm tra

**Không có rule DENY nghĩa là được ALLOW?** Không. Cần có quy tắc cấp quyền rõ ràng và thỏa mọi điều kiện bắt buộc.

**Action chưa nhận diện có thể được mặc định cho phép để tương thích không?** Không. Xử lý unknown action phải thất bại an toàn.

**Editor có quyền update có mặc nhiên quyền publish không?** Không. Hai action có ngữ nghĩa và policy khác nhau.

**Chỉ kiểm tra quyền ở endpoint publish mới đã đủ chưa?** Chưa. Phải bảo vệ các đường có hiệu ứng tương đương, như PATCH cũ, batch và job.

**Được ALLOW lúc kiểm tra có bảo đảm được cập nhật ngay sau đó?** Không. Cần bảo vệ điều kiện trong thao tác ghi để tránh TOCTOU.

## 16. Checklist khi phát hành một action mới

- [ ] Action mới có tên và hợp đồng nghiệp vụ rõ ràng, khác action cũ ở đúng phạm vi cần thiết.
- [ ] Registry, policy engine và PEP đều mặc định từ chối unknown action hoặc action chưa được cấp.
- [ ] Đã rà soát wildcard, `manage`, tiền tố quyền và nhánh mặc định `ALLOW`.
- [ ] Đã xây dựng ma trận quyền trước/sau và chỉ cấp grant qua quy trình phê duyệt rõ ràng.
- [ ] Policy xét đúng subject, action, resource cụ thể, tenant và context tin cậy.
- [ ] Mọi nguồn role, owner, assignment, trạng thái đều được kiểm chứng từ server.
- [ ] PEP bảo vệ REST, GraphQL, batch, job, service và các lối cập nhật legacy.
- [ ] Data layer chặn thay đổi trái phép, kể cả khi trạng thái/role thay đổi trước lúc ghi.
- [ ] Feature flag và migration không được tự mở thêm quyền cho role cũ.
- [ ] Cache phân biệt action mới và có chiến lược vô hiệu hóa khi quyền/policy thay đổi.
- [ ] Kiểm thử DENY mặc định, ALLOW có điều kiện, xuyên tenant, đổi ID, field vượt quyền và lỗi PDP/PIP.
- [ ] Audit lưu quyết định, phiên bản policy và kết quả thực thi, tránh lộ dữ liệu nhạy cảm.

**Điểm ghi nhớ:** **Thêm một action mới phải bắt đầu bằng DENY cho mọi chủ thể.** Chỉ khi có policy cấp quyền **tường minh**, được thực thi tại server trên đúng tài nguyên, tenant và ngữ cảnh thì hành động mới được phép. Quyền cũ, vai trò mạnh, token hợp lệ, feature flag hoặc việc thiếu quy tắc từ chối không được tự biến thành quyền mới.
