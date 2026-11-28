# Kiểm tra object ownership — Xác minh quyền sở hữu từng đối tượng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **object ownership** trong phân quyền, phân biệt `ownerId` với `createdBy`, role, tenant, quyền chia sẻ và danh tính người gọi.
2. Nhận diện lỗ hổng **Broken Object Level Authorization (BOLA)**, thường được gọi là **IDOR** trong các tình huống truy cập trực tiếp bằng ID, và chỉ ra vì sao đăng nhập hoặc có role chưa đủ để truy cập một object cụ thể.
3. Định nghĩa chính sách ownership theo **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền cấp đối tượng và tenant isolation.
4. Enforce ownership tại server và truy vấn database đáng tin; dùng **conditional write/transaction** để giảm rủi ro **time-of-check/time-of-use (TOCTOU)**.
5. Kiểm thử truy cập sai owner, chéo tenant, tài nguyên cha–con, danh sách, bulk, export, thay đổi owner, token ủy quyền và lỗi PDP/PIP theo nguyên tắc **deny by default**.

## 1. Object ownership là gì?

**Object ownership** là quan hệ giữa **chủ thể được xác định là chủ sở hữu** và **một đối tượng tài nguyên cụ thể**. Với ứng dụng quản lý tài liệu, mỗi document có thể lưu `ownerId` đại diện cho người hiện được phép quản lý một số hành động trên tài liệu đó.

Ví dụ hệ thống SaaS có hai tenant:

| Tài liệu | Tenant | Owner hiện tại | Người tạo | Trạng thái |
| --- | --- | --- | --- | --- |
| `D-101` | `T-A` | Minh | Minh | draft |
| `D-102` | `T-A` | Lan | Minh | draft |
| `D-201` | `T-B` | Hoa | Hoa | approved |

Minh và Lan đều là `editor` tại `T-A`. Nếu chính sách `document.update` quy định *editor active chỉ sửa tài liệu do mình sở hữu khi tài liệu đang draft*, Minh có thể sửa `D-101`, **không** được sửa `D-102`, dù Minh đã tạo `D-102` trước khi chuyển ownership cho Lan.

**Owner là quan hệ trên đối tượng**, không phải một role toàn hệ thống. Hệ thống cần quyết định **owner được thực hiện những action nào**, chứ không suy ra “đã là owner thì được làm mọi thứ”.

### Subject, action, resource và context

~~~text
Subject:  user-minh đã xác thực
Action:   document.update
Resource: document D-101 (tenant T-A, owner user-minh, draft)
Context:  membership active, role editor ở T-A

PERMIT nếu:
  subject authenticated
  AND membership(subject, resource.tenantId) active
  AND role tại tenant đó có document.update
  AND resource.ownerId == subject.id
  AND resource.status == draft

Ngược lại: không có Permit cho action này.
~~~

Trong ví dụ, **role** cho biết Minh có được yêu cầu loại hành động `document.update` hay không; **ownership** xác định Minh được tác động lên **tài liệu nào**; **ABAC** kiểm tra trạng thái `draft`; **tenant** giữ ranh giới tổ chức.

## 2. Phân biệt owner, creator, assignee và tenant

Nhiều lỗ hổng xuất hiện vì các trường dữ liệu có vẻ giống nhau nhưng biểu thị **quan hệ quyền khác nhau**.

| Thuộc tính/quan hệ | Ý nghĩa | Có tự cấp quyền cập nhật không? |
| --- | --- | --- |
| `ownerId` | Chủ sở hữu hiện tại của resource theo nghiệp vụ | Chỉ khi policy cho phép owner thực hiện action đó |
| `createdBy` | Người tạo ban đầu, thường phục vụ lịch sử và audit | Không; owner có thể đã chuyển giao |
| `updatedBy` | Người sửa cuối cùng | Không; không phải căn cứ sở hữu |
| `assigneeId` | Người được giao xử lý một bước nghiệp vụ | Chỉ nếu policy cho assignee thực hiện action tương ứng |
| `tenantId` | Tổ chức sở hữu/phân vùng dữ liệu | Chứng minh cùng tenant là cần nhưng có thể chưa đủ |
| `projectId` | Dự án hoặc resource cha | Cần kiểm tra quan hệ project/ACL nếu policy dựa vào dự án |
| `sharedWith` / ACL | Các grant/quan hệ truy cập cụ thể | Chỉ với action và thời hạn của grant được xác minh |
| `actorId` | Người thực sự gọi request | Không nhất thiết là effective subject nếu có ủy quyền hợp lệ |

**Không nên** dùng `createdBy == currentUser.id` thay cho `ownerId == currentUser.id` khi nghiệp vụ nói tới “chủ sở hữu hiện tại”. Một tài liệu có thể được tạo bởi người A, chuyển quyền cho B, sau đó A không còn quyền sửa.

### Owner không nhất thiết là một người dùng

Một số mô hình cho phép owner là **nhóm, tổ chức hoặc service**, ví dụ:

- Tài liệu thuộc **project/team**; người dùng có quan hệ `project_editor` mới được sửa.
- Hồ sơ thuộc **tenant**; nhân viên có permission và phạm vi dữ liệu thích hợp mới được thao tác.
- Tài nguyên do service tạo ra nhưng **chủ thể chịu trách nhiệm** là một team hoặc tenant.

Khi đó, so sánh thô `resource.ownerId === user.id` không còn đủ. Policy phải mô tả **owner type**, quan hệ thành viên và cách phân giải quyền một cách đáng tin. Không cho client tự ghi owner type hoặc thêm quan hệ owner để được Permit.

## 3. Tại sao object-level check quan trọng: BOLA/IDOR

Một endpoint như `GET /documents/D-101` thường nhận ID do client chọn. Nếu handler chỉ kiểm tra “người gọi đã đăng nhập” rồi chạy `findById(documentId)`, user có thể thử một ID khác và truy cập tài liệu không thuộc quyền mình.

~~~ts
// SAI: kiểm tra authentication nhưng không kiểm tra object-level access.
async function getDocumentVulnerable(request: Request, id: string) {
  await requireAuthenticatedSubject(request);
  return db.findDocumentById(id);
}
~~~

Điều đó có thể gây **BOLA** (thiếu kiểm soát quyền trên object). **IDOR** mô tả cách một định danh tham chiếu trực tiếp tới object bị lợi dụng để truy cập trái phép; trong nhiều API, đây là biểu hiện cụ thể của BOLA.

### Các quan niệm sai phổ biến

- **“ID là UUID khó đoán nên an toàn.”** UUID khó đoán làm giảm khả năng khám phá ngẫu nhiên, nhưng một ID có thể rò qua email, log, link hoặc lịch sử. ID không phải bằng chứng quyền.
- **“Người dùng cùng role nên có cùng dữ liệu.”** Role `editor` không nói họ sở hữu những tài liệu giống nhau.
- **“Tài liệu cùng tenant thì ai cũng sửa được.”** Tenant là **ranh giới tối thiểu**; ownership có thể giới hạn sâu hơn.
- **“UI chỉ hiển thị tài liệu của mình.”** Người dùng có thể sửa URL hoặc gọi API trực tiếp; enforcement phải ở server.
- **“Đã kiểm tra owner khi tải danh sách.”** Endpoint chi tiết, export, download, cập nhật và worker vẫn cần áp policy tương ứng.

### BOLA có thể xảy ra qua nhiều action

| Bề mặt | Lỗ hổng object-level điển hình |
| --- | --- |
| `GET /documents/:id` | Đọc nội dung của owner khác |
| `PATCH /documents/:id` | Sửa tài liệu không thuộc quyền |
| `DELETE /documents/:id` | Xóa tài liệu người khác |
| `POST /documents/:id/share` | Tự cấp quyền truy cập cho bên thứ ba |
| `GET /attachments/:id/download` | Tải tệp của tài liệu bị cấm |
| `POST /documents/bulk-update` | Gửi danh sách ID chứa object ngoài quyền |
| `POST /reports/export` | Xuất tài liệu ngoài tập được phép |
| GraphQL nested resolver | Parent được đọc nhưng tự động lộ child restricted |

**Enforce quyền theo từng action và object**: Permit đọc không mặc nhiên là Permit sửa, xóa, share, chuyển ownership hoặc export.

## 4. Định nghĩa ownership policy rõ ràng

Không có một rule “owner luôn được tất cả” thích hợp cho mọi sản phẩm. Hãy định nghĩa từng action từ yêu cầu nghiệp vụ.

Ví dụ:

| Action | Ai có thể được Permit? | Điều kiện bắt buộc bổ sung |
| --- | --- | --- |
| `document.read` | Thành viên active trong tenant đối với tài liệu normal; owner active với restricted | Resource/tenant đúng và các giới hạn field |
| `document.update` | Editor active là owner hiện tại | Trạng thái draft, trường nội dung hợp lệ |
| `document.share` | Owner có permission share | Người nhận hợp lệ, scope grant, có thể cần step-up |
| `document.transferOwnership` | Chủ thể được ủy quyền chuyển owner | Owner mới hợp lệ, status phù hợp, audit và kiểm tra đồng thời |
| `document.delete` | Người có quyền delete theo rule riêng | Retention/legal hold/trạng thái theo nghiệp vụ |
| `attachment.download` | Subject có quyền download trên attachment thật và parent | Đúng tenant/quan hệ, URL có giới hạn |

Một rule explicit allow đơn giản:

~~~text
PERMIT document.update WHEN
  authenticated(subject)
  AND activeMembership(subject, resource.tenantId)
  AND roleGrants(subject, resource.tenantId, document.update)
  AND resource.ownerId == subject.id
  AND resource.status == draft

OTHERWISE: không thực thi.
~~~

Với mô hình chia sẻ, có thể thêm nhánh khác:

~~~text
PERMIT document.read WHEN
  activeMembership(subject, resource.tenantId)
  AND (
    resource.classification == normal
    OR resource.ownerId == subject.id
    OR validReadGrant(subject, resource)
  )
  AND không có điều kiện cấm bắt buộc nào áp dụng.
~~~

**Cẩn thận với OR:** những nhánh thay thế phải là **căn cứ quyền có chủ đích**, không phải cách bỏ qua tenant. Tenant isolation, authentication và các ràng buộc bắt buộc nên nằm **ngoài** phép OR, áp dụng cho mọi nhánh.

## 5. Nguồn tin cậy: lấy owner ở server

Với request `PATCH /documents/D-101`, client có thể gửi body:

~~~json
{
  "title": "Bản kế hoạch cập nhật",
  "ownerId": "user-minh",
  "tenantId": "T-A",
  "role": "editor"
}
~~~

Các trường `ownerId`, `tenantId` và `role` trong body **không phải bằng chứng quyền**. User có thể tự sửa JSON. Hệ thống phải lấy:

| Thành phần | Nguồn phù hợp | Không nên tin |
| --- | --- | --- |
| `subject.id` | Authentication middleware đã xác minh session/token | `userId` do client tự khai |
| `resource.id` | ID từ path để tra cứu object, sau đó xác minh resource thật | ID như bằng chứng chủ sở hữu |
| `resource.ownerId` | Database/source of truth của object | `ownerId` từ body |
| `resource.tenantId` | Bản ghi object hoặc quan hệ cha đáng tin | Tenant từ query/body dùng như căn cứ quyền |
| `membership.role/status` | Membership tại **tenant thực của object** | `role=editor` từ client |
| `resource.status` | Trạng thái hiện hành trong DB | `status=draft` tự khai |
| `grant/relationship` | Kho quyền cấp đối tượng đã xác minh | Danh sách `sharedWith` do người gọi cung cấp |
| `context.stepUp` | Bằng chứng xác thực bổ sung của phiên | Cờ `stepUp=true` do browser gửi |

Các dữ liệu trên thường được PIP cung cấp cho PDP. Nếu không tải được owner hoặc membership vì lỗi, không tự mặc định owner là người gọi để cấp Permit: **fail closed**.

### Một hình dung về luồng kiểm tra

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant R as Resource DB / PIP
    participant D as PDP
    C->>E: PATCH /documents/D-101
    E->>E: Authenticate actor và xác định action chuẩn
    E->>R: Resolve D-101 + owner/tenant/status
    R-->>E: D-101, owner Minh, tenant T-A, draft
    E->>R: Load membership(actor, tenant T-A)
    R-->>E: role và status
    E->>D: subject + document.update + D-101 + context
    D-->>E: Permit / Deny / Indeterminate
    alt Permit cuối cùng hợp lệ
        E->>R: UPDATE với tenant + owner + status + version
        R-->>E: Thành công hoặc 0 hàng
    else Không có Permit
        E-->>C: Không thực thi
    end
~~~

Đừng coi một rule RBAC trả Permit là quyết định cuối cùng nếu policy ownership hoặc tenant vẫn chưa được xét. PEP chỉ được thực thi khi có **Permit cuối cùng đáng tin cậy**, đúng subject/action/resource/context và đã đáp ứng nghĩa vụ bắt buộc.

## 6. TypeScript: hàm quyết định object ownership

Ví dụ sau mô tả policy ứng dụng tài liệu:

1. User phải được xác thực và có membership `active` tại tenant của tài liệu.
2. `document.read`: tài liệu `normal` được thành viên active đọc; `restricted` chỉ owner được đọc.
3. `document.update`: editor active chỉ sửa tài liệu `draft` do chính mình sở hữu.
4. Action chưa định nghĩa như `document.transferOwnership` không tự được Permit.

~~~ts
type Subject = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor";
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved" | "archived";
  version: number;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

type AuthorizationInput = {
  subject: Subject;
  action: string;
  resource: Document;
  membership: Membership | null;
};

function decideDocumentAccess(input: AuthorizationInput): Decision {
  const { subject, action, resource, membership } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== subject.id ||
      membership.tenantId !== resource.tenantId ||
      membership.status !== "active") {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  if (action === "document.read") {
    if (resource.classification === "normal" ||
        resource.ownerId === subject.id) {
      return { effect: "Permit", ruleId: "read-allowed-document.v1" };
    }
    return deny("NOT_ALLOWED_TO_READ");
  }

  if (action === "document.update") {
    if (membership.role !== "editor") {
      return deny("EDITOR_ROLE_REQUIRED");
    }
    if (resource.ownerId !== subject.id) {
      return deny("NOT_CURRENT_OWNER");
    }
    if (resource.status !== "draft") {
      return deny("DOCUMENT_NOT_DRAFT");
    }
    return { effect: "Permit", ruleId: "update-owned-draft.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW_FOR_ACTION");
}
~~~

Đây là **hàm policy minh họa**, không phải authorization framework hoàn chỉnh. Nó giả định `Document`, `Membership` được nạp và kiểm tra kiểu từ **nguồn đáng tin**; kiểu TypeScript không tự validate JSON tại runtime. Nếu role, status hoặc owner bị thiếu/không hợp lệ thì adapter phải từ chối hoặc trả lỗi đánh giá, không âm thầm cấp Permit.

### Vì sao kiểm tra `createdBy` sẽ sai?

Giả sử `D-102` do Minh tạo nhưng đã chuyển ownership cho Lan:

~~~ts
const doc = {
  id: "D-102",
  tenantId: "T-A",
  createdBy: "minh",
  ownerId: "lan",
  classification: "normal" as const,
  status: "draft" as const,
  version: 4
};

const minh = { id: "minh", authenticated: true };
const membership = {
  userId: "minh",
  tenantId: "T-A",
  role: "editor" as const,
  status: "active" as const
};

// Kỳ vọng: không cho Minh sửa D-102 theo policy owner hiện tại.
const decision = decideDocumentAccess({
  subject: minh,
  action: "document.update",
  resource: doc,
  membership
});
// decision.effect === "Deny"
~~~

Sau chuyển owner, `createdBy` vẫn là Minh để bảo toàn lịch sử, nhưng **quyền dựa trên owner phải dùng `ownerId` hiện tại**. Nếu nghiệp vụ thật sự cho phép người tạo thực hiện một hành động riêng, cần định nghĩa explicit allow tương ứng, không mặc định mọi creator đều owner.

## 7. PEP tại API: kiểm tra sau khi resolve resource

Một handler an toàn cần nhận actor từ authentication, lấy resource và membership từ server, rồi **chỉ thực hiện thao tác khi được Permit**:

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // auth, db, audit và response là các giao diện minh họa.
  const actor = await requireAuthenticatedSubject(request);

  let document: Document | null;
  let membership: Membership | null;
  try {
    document = await db.findDocumentById(documentId);
    if (!document) return notFound();
    // Tra theo tenant THẬT của resource, không dùng tenantId từ body.
    membership = await db.findMembership(actor.id, document.tenantId);
  } catch {
    return serviceUnavailable();
  }

  const decision = decideDocumentAccess({
    subject: { id: actor.id, authenticated: true },
    action: "document.update", // Server xác định action.
    resource: document,
    membership
  });

  // Phân biệt kết quả authorization và execution.
  await auditAuthorizationDecision({
    actorId: actor.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    decision
  });

  if (decision.effect !== "Permit") {
    // Theo chiến lược sản phẩm có thể trả 404 để không lộ object.
    return forbidden();
  }

  // Allowlist field: không để client tự đổi owner, tenant hay status.
  const changes = validateDocumentContentFields(request);

  const updated = await db.updateOwnedDraftConditionally({
    documentId: document.id,
    tenantId: document.tenantId,
    expectedOwnerId: actor.id,
    expectedVersion: document.version,
    changes
  });
  if (!updated) return conflictOrNotFound();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

**Ranh giới của ví dụ:** hàm `updateOwnedDraftConditionally` cần triển khai kiểm tra owner, tenant, status, version và tư cách thành viên còn hiệu lực tại điểm ghi; không thể chỉ dựa vào việc handler đã gọi policy. Các thao tác lỗi sau Permit cần được xử lý theo transaction và không được mặc định coi là thành công. Nếu audit là nghĩa vụ bắt buộc, failure audit phải được xử lý trước khi commit hoặc thông qua transaction/outbox thích hợp.

### Khi nào trả 403, 404 hoặc 503?

| Tình huống | Phản hồi tham khảo | Điều quan trọng |
| --- | --- | --- |
| Không xác thực | `401` | Không thực thi action |
| Đã xác thực nhưng không phải owner | `403` hoặc `404` | Không để response lộ nội dung/metadata không được phép |
| Tài liệu không tồn tại | `404` | Không tiết lộ thêm thông tin |
| PIP/PDP lỗi, không thể xác minh owner | `503` hoặc mã tạm thời phù hợp | Không mặc định Permit |
| Owner/status/version đổi giữa check và write | `409` hoặc response an toàn phù hợp | Không báo cập nhật thành công |

Hệ thống có thể trả `404` cho object bị từ chối để tránh người dùng suy ra nó tồn tại. Cần áp dụng nhất quán theo hợp đồng API; **không nên đưa reason chi tiết “không phải owner của tài liệu thuộc T-B” ra response công khai**.

## 8. Chống TOCTOU: owner có thể đổi sau khi kiểm tra

**Time-of-check/time-of-use (TOCTOU)** xuất hiện khi quyết định quyền đúng tại thời điểm T1 nhưng điều kiện thay đổi trước khi ghi ở T2.

~~~text
T1: Minh là owner D-101, tài liệu draft -> PDP Permit.
T2: Một giao dịch khác chuyển owner D-101 sang Lan.
T3: API cũ vẫn UPDATE D-101 theo Permit tại T1.
=> Có thể sửa trái phép nếu không kiểm tra lại tại điểm ghi.
~~~

Một pattern bảo vệ là **conditional update** với owner, tenant, status, version và membership:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_subject_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :authenticated_subject_id
      AND m.tenant_id = d.tenant_id
      AND m.role = 'editor'
      AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

**Nếu UPDATE trả 0 hàng thì thao tác chưa được xác nhận thành công**. Với PostgreSQL hoặc hệ quản trị khác, hãy xác định isolation level/lock và cách transaction bảo đảm chính sách thu hồi quyền. Câu SQL minh họa không tự giải quyết mọi race với transaction thay membership đang chạy hoặc nguồn quyền ngoài DB.

### Phiên bản resource và chính sách thu hồi

Trường `version` giúp phát hiện stale read/update. Khi owner chuyển giao, thay đổi trạng thái hoặc cập nhật nội dung, cần tăng version theo hợp đồng. Nhưng nếu **membership** bị thu hồi sau khi T1, version của document chưa chắc đổi; do đó câu ghi còn cần điều kiện membership hoặc đồng bộ quyền theo cách khác.

Nếu policy yêu cầu hiệu lực thu hồi gần tức thời, hãy thiết kế transaction/locking hoặc versioning chung thích hợp. Không thể hứa rằng một Permit đã cache từ trước luôn an toàn sau khi owner/grant/role đổi.

## 9. Kiểm tra owner ngay trong truy vấn: một cách giảm rủi ro

Đối với action chỉ cho owner, có thể dùng truy vấn ràng buộc ngay **ID + tenant + owner**:

~~~sql
SELECT d.id, d.tenant_id, d.owner_id, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.user_id = :authenticated_subject_id
 AND m.tenant_id = d.tenant_id
 AND m.status = 'active'
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_subject_id;
~~~

Không tìm thấy hàng **không đồng nghĩa tài liệu không tồn tại**: có thể tài liệu tồn tại nhưng user không được phép truy cập. API có thể chủ động hợp nhất trường hợp này thành `404` để tránh lộ sự tồn tại.

Nếu chính sách đọc cho phép mọi thành viên active trong tenant xem `normal` và chỉ owner được xem `restricted`, truy vấn phải mã hóa đúng **nhánh policy**:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.user_id = :authenticated_subject_id
 AND m.tenant_id = d.tenant_id
 AND m.status = 'active'
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND (
      d.classification = 'normal'
      OR d.owner_id = :authenticated_subject_id
  );
~~~

Đây là **hai chính sách khác nhau**: một chính sách owner-only và một chính sách đọc normal/owner-restricted. Không được tự gộp hoặc thay thế truy vấn nếu hành động nghiệp vụ không tương ứng. Với tài liệu được chia sẻ, thêm điều kiện grant/ACL có kiểm soát và **giữ tenant isolation ở ngoài nhánh OR**.

### Query-level enforcement và Row-Level Security

ORM có thể thực hiện scoped query như `findFirst({ where: { id, tenantId, ownerId } })`. Database Row-Level Security (RLS) là một lớp phòng vệ bổ sung nếu được cấu hình đúng tenant/subject context và quyền bypass. Cả hai vẫn cần kiểm tra role/action, trạng thái và obligations ở lớp phù hợp.

Đừng chỉ dùng `findUnique({ where: { id } })` rồi tin rằng tất cả caller đều đã được middleware bảo vệ, nhất là khi API khác hoặc background worker gọi trực tiếp repository.

## 10. Object ownership trong list, search, count và bulk

### Danh sách chỉ các object được phép

Với danh sách owner-only, lọc ở database **trước khi phân trang và đếm**:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_subject_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_subject_id
ORDER BY d.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

Nếu chính sách list cho phép cả tài liệu shared hoặc normal trong tenant, phải dùng biểu thức tương ứng và bảo vệ trường dữ liệu nhạy cảm. Không tải mọi tài liệu rồi lọc ở client hoặc **đếm toàn bộ trước khi lọc**, vì điều đó có thể làm lộ ID, tên, số lượng hoặc thống kê trái quyền.

### Bulk update

Giả sử Minh gửi:

~~~json
{
  "documentIds": ["D-101", "D-102", "D-201"],
  "titlePrefix": "Đã cập nhật"
}
~~~

Ba ID có thể thuộc ba owner/tenant khác nhau. Không được kiểm tra owner của phần tử đầu tiên rồi cập nhật toàn bộ danh sách.

Có hai hợp đồng hợp lệ nếu được thiết kế rõ:

| Hợp đồng | Điều kiện | Cách phản hồi |
| --- | --- | --- |
| **All-or-nothing** | Toàn bộ object phải có Permit và điều kiện ghi hợp lệ | Một ID trái quyền → không commit cả batch |
| **Partial success** | Kiểm tra từng object, chỉ ghi object hợp lệ | Chỉ trả thông tin trong phạm vi được phép, không lộ object trái quyền |

Test phải xác minh **không có hàng trái quyền nào đổi**, không chỉ kiểm tra HTTP status. Với export/tạo báo cáo, scope phải được áp vào **tập resource thực** và kiểm tra quyền khi worker chạy hoặc khi tải kết quả theo chính sách đã xác định.

## 11. Quan hệ cha–con: đừng suy quyền từ ID hoặc parent đơn giản

Một document có nhiều attachment; một project có nhiều document. Khi request tới `GET /attachments/A-77/download`, server cần xác minh:

1. Attachment `A-77` thực sự tồn tại và thuộc document nào.
2. Document cha nằm trong tenant nào, owner/relationship nào áp dụng.
3. Subject có permission **`attachment.download`** và đáp ứng policy của attachment **và** parent.
4. Nếu có classification hoặc retention riêng của file, điều kiện đó được kiểm tra.
5. URL tải có audience, thời hạn, resource scope và cơ chế thu hồi phù hợp.

Không được chỉ lấy `documentId` do client gửi kèm `attachmentId` rồi coi hai ID có quan hệ. Cần **truy vấn quan hệ thật**:

~~~sql
SELECT a.id, a.storage_key, d.id AS document_id,
       d.tenant_id, d.owner_id, d.classification
FROM attachments AS a
JOIN documents AS d ON d.id = a.document_id
WHERE a.id = :attachment_id
  AND d.tenant_id = :verified_tenant_id;
~~~

Truy vấn trên mới **resolve quan hệ**; nó chưa là Permit. PEP phải áp chính sách `attachment.download` lên kết quả và bảo đảm không để lộ `storage_key` cho caller chưa được cấp quyền.

### Resource có nhiều owner hoặc share

Một số hệ thống có co-owner, team-owned, project-owned hoặc share grant:

- Nếu tài liệu thuộc **team**, policy cần kiểm tra membership của team và quyền action của role ở team đó.
- Nếu có **co-owner**, phải định nghĩa tác động quyền của từng quan hệ và việc ai có quyền thêm/bỏ owner.
- Nếu user chỉ có **read grant**, không suy ra update hoặc transfer.
- Nếu quyền được **kế thừa từ project**, phải quy định chiều kế thừa, ngoại lệ và ảnh hưởng khi document chuyển project.

**Ownership là dữ liệu nghiệp vụ cần thiết kế**, không phải một so sánh ID áp dụng giống nhau cho mọi loại resource.

## 12. Thay đổi owner phải là một action riêng

Chuyển ownership có thể làm người đang có quyền **mất quyền**, và người nhận **có quyền mới**. Đây là hành động nhạy cảm cần policy riêng.

Một quy tắc `document.transferOwnership` có thể yêu cầu:

~~~text
PERMIT document.transferOwnership nếu:
  actor đã xác thực
  AND membership(actor, document.tenantId) active
  AND actor được cấp quyền chuyển owner tại đúng tenant
  AND document ở trạng thái cho phép chuyển
  AND newOwner có membership active ở cùng tenant
  AND step-up/phê duyệt đạt nếu chính sách yêu cầu
  AND không có legal hold/ràng buộc cấm

OTHERWISE: không thực thi.
~~~

Ví dụ SQL chỉ minh họa một phần kiểm tra ở điểm ghi:

~~~sql
UPDATE documents AS d
SET owner_id = :verified_new_owner_id,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.version = :expected_version
  AND d.status = 'draft'
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS new_m
    WHERE new_m.user_id = :verified_new_owner_id
      AND new_m.tenant_id = d.tenant_id
      AND new_m.status = 'active'
  )
RETURNING d.id, d.owner_id, d.version;
~~~

**Chưa đủ để dùng một mình:** ví dụ SQL ở trên chỉ ràng buộc resource và người nhận, **không chứng minh actor có permission transferOwnership**. PEP/PDP phải xác minh quyền actor, và thao tác ghi phải được bảo vệ nhất quán khỏi việc permission bị thu hồi giữa check và commit (transaction/lock hoặc cách khác theo kiến trúc). Khi đổi owner thành công, audit cần lưu `oldOwnerId`, `newOwnerId`, actor thực, lý do và quyết định; invalidation quyền/cache theo hợp đồng.

**Không cho `document.update` sửa trường `ownerId`.** Dùng allowlist trường nội dung ở API và action riêng cho transferOwnership là cách ngăn *mass assignment* biến một quyền thấp thành quyền quản lý sở hữu.

## 13. Owner khi có delegation, impersonation và service account

Không phải request nào cũng do đúng subject là người sở hữu tự gửi.

### Delegation hợp lệ

Minh có thể ủy quyền cho trợ lý sửa tài liệu trong thời hạn cụ thể. Policy cần xét:

- Ai là **actor thực**? Trợ lý nào đang gọi?
- Ai là **effective subject**? Người được đại diện là ai?
- Delegation do ai cấp, action nào, tenant/resource nào, thời gian và điều kiện thu hồi?
- Actor có được phép thực hiện hành động **thay mặt owner** không?

Nếu có delegation, policy có thể cho phép theo một **grant/relationship tường minh**. Không tự giả `subject.id = ownerId` chỉ vì client gửi header impersonation.

### Service account và job nền

Worker chạy bằng service account có thể có quyền database rộng để xử lý queue. Tuy nhiên, service account **không tự cho phép** export hoặc sửa tài liệu của mọi khách hàng. Job phải giữ scope người yêu cầu, tenant, action, tập resource được phép và cơ chế tái đánh giá quyền phù hợp.

### Tài nguyên mồ côi (orphaned object)

Nếu owner bị xóa hoặc membership bị suspended, cần có quy trình nghiệp vụ chuyển giao/thu hồi object. Không nên tự gán owner thành người truy cập đầu tiên hoặc cho mọi admin tự nhận owner khi thiếu dữ liệu. Quy trình phục hồi phải là policy được phê duyệt, có scope, xác thực và audit.

## 14. Cache và thời điểm kiểm tra ownership

Một Permit trên `D-101` có thể đã được cache, nhưng:

- `ownerId` có thể chuyển từ Minh sang Lan.
- `tenantId` hoặc quan hệ cha có thể thay đổi theo migration được phép.
- Membership editor của Minh bị suspended.
- Grant chia sẻ bị thu hồi.
- Policy thay đổi từ “creator sửa được” sang “chỉ owner hiện tại sửa được”.

Khi cache decision cần key đủ **subject, action, resource, tenant, context quan trọng và policy version**, kèm TTL/thu hồi theo rủi ro. Đối với action nhạy cảm, có thể yêu cầu đánh giá mới và kiểm tra atomic ở điểm ghi. Một cache chỉ theo `role=editor` không thể biểu diễn ownership của từng object.

### Quy tắc fail-closed

| Tình huống | Hành vi an toàn |
| --- | --- |
| Không tìm thấy policy cho action | Không Permit |
| PDP trả Deny hoặc NotApplicable cuối cùng | Không thực thi |
| PDP trả Indeterminate | Không thực thi, ghi lỗi đánh giá |
| PIP không trả owner/tenant/membership | Không tự suy luận quyền |
| Quyết định Permit của object khác | Không dùng lại |
| Permit hết hạn hoặc policy version không phù hợp | Không dùng như căn cứ quyền |
| Owner đổi trong khi request đang xử lý | Conditional write không cập nhật trái quyền |
| Audit bắt buộc không đáp ứng | Chặn action nếu đó là obligation của policy |

Không phải mọi lỗi đều nên trả HTTP 403; ví dụ PDP unavailable có thể trả 503. **Deny by default** là nguyên tắc **không thực thi** khi không có Permit đáng tin, không phải buộc mọi lỗi có cùng mã HTTP.

## 15. Kiểm thử ownership: từ unit tới integration

Giả sử có dữ liệu:

| Tài liệu | Tenant | Owner | Created by | Status | Classification |
| --- | --- | --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | Minh | draft | normal |
| `D-2` | `T-A` | Lan | Minh | draft | normal |
| `D-3` | `T-B` | Hoa | Hoa | draft | normal |
| `D-4` | `T-A` | Minh | Minh | approved | normal |
| `D-5` | `T-A` | Lan | Lan | draft | restricted |

Minh và Lan đều có membership active với role editor ở `T-A`; Hoa là editor active tại `T-B`. Không ai có membership tại tenant khác trong ví dụ.

### Ma trận quyết định

| Yêu cầu | Kết quả kỳ vọng | Giải thích |
| --- | --- | --- |
| Minh update `D-1` | **Permit** | Editor active, owner, draft, đúng tenant |
| Minh update `D-2` | **Deny** | Minh là creator nhưng Lan là owner hiện tại |
| Lan update `D-2` | **Permit** | Lan là owner và editor active |
| Hoa update `D-1` | **Deny** | Role tại `T-B` không có hiệu lực ở `T-A` |
| Minh update `D-3` | **Deny** | Khác tenant và khác owner |
| Minh update `D-4` | **Deny** | Đã approved |
| Minh đọc `D-2` | **Permit** theo rule đọc normal | Không cần owner khi document normal và cùng tenant |
| Minh đọc `D-5` | **Deny** | Restricted và không phải owner |
| Lan đọc `D-5` | **Permit** | Lan là owner active của restricted |
| Minh gọi `document.transferOwnership` khi chưa có rule | **Deny** | Không được suy quyền transfer từ update |
| Minh sửa body có `ownerId=Minh` khi update `D-2` | **Deny** | Owner phải lấy từ database |
| Minh gửi bulk `D-1` và `D-2` | Theo all-or-nothing: **không commit** | Một phần tử không được Permit |
| Owner `D-1` đổi sang Lan giữa check và write | **Không cập nhật**, conflict | TOCTOU protection |
| PIP timeout khi tải owner | **Không thực thi** | Không có dữ liệu quyền đáng tin |

### Unit test với `node:test`

Ví dụ dưới đây kiểm tra **hàm policy** ở mục 6:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const minh: Subject = { id: "minh", authenticated: true };
const membership: Membership = {
  userId: "minh",
  tenantId: "T-A",
  role: "editor",
  status: "active"
};
const ownDraft: Document = {
  id: "D-1", tenantId: "T-A",
  ownerId: "minh", createdBy: "minh",
  status: "draft", classification: "normal", version: 1
};

function check(resource: Document, action = "document.update") {
  return decideDocumentAccess({
    subject: minh, action, resource, membership
  });
}

test("editor được sửa tài liệu draft do mình sở hữu", () => {
  assert.equal(check(ownDraft).effect, "Permit");
});

test("creator không còn là owner: Deny", () => {
  const transferred: Document = {
    ...ownDraft, id: "D-2", ownerId: "lan"
  };
  assert.equal(check(transferred).effect, "Deny");
});

test("khác tenant hoặc không phải draft: Deny", () => {
  assert.equal(check({
    ...ownDraft, tenantId: "T-B"
  }).effect, "Deny");
  assert.equal(check({
    ...ownDraft, status: "approved"
  }).effect, "Deny");
});

test("action chưa có explicit allow không được thực thi", () => {
  assert.equal(
    check(ownDraft, "document.transferOwnership").effect, "Deny"
  );
});

test("membership bị suspended: Deny", () => {
  const result = decideDocumentAccess({
    subject: minh,
    action: "document.update",
    resource: ownDraft,
    membership: { ...membership, status: "suspended" }
  });
  assert.equal(result.effect, "Deny");
});
~~~

Unit test chưa chứng minh repository thực sự dùng `ownerId` đáng tin hay không có side effect. Cần **integration test** gọi API thật với ID của người khác, đồng thời kiểm tra database, event queue, object storage và audit.

### Integration test cần quan sát điều gì?

1. **Mọi trường hợp Deny:** không có hàng nào bị sửa/xóa, không có owner mới, không phát event hoặc signed URL trái quyền.
2. **Read/list/search:** không trả nội dung, metadata, count, preview hoặc child resource ngoài quyền.
3. **Concurrency:** dùng barrier để chuyển owner hoặc status sau Permit nhưng trước UPDATE; xác minh 0 row committed.
4. **Mass assignment:** gửi `ownerId`, `tenantId`, `status` trong PATCH; handler phải bỏ qua/từ chối các trường này theo hợp đồng.
5. **Grant/revocation:** thu hồi share hoặc project grant; request sau không được dùng cache cũ vượt chính sách.
6. **Failure injection:** PDP/PIP timeout, response sai scope, missing owner; không có Permit và không có side effect.
7. **Bulk:** request gồm object của nhiều owner/tenant; kiểm tra đúng all-or-nothing hoặc partial-success đã định.
8. **Job/file:** quyền cấp lúc tạo job và quyền tải file theo scope của actor; không để service account bypass.

## 16. Audit và điều tra sự cố ownership

Audit nên trả lời: *Ai cố thực hiện action nào trên object nào, chủ sở hữu/tenant được xác minh từ đâu, policy trả effect gì, và thao tác thực sự xảy ra chưa?*

~~~json
{
  "event": "authorization.object_check",
  "requestId": "req-205",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-102",
  "tenantId": "T-A",
  "policyId": "update-owned-draft.v1",
  "effect": "Deny",
  "reasonCode": "NOT_CURRENT_OWNER",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

ID và timestamp là minh họa. Nếu có impersonation/delegation, audit cần giữ cả **actor thực** và **effective subject**, cùng scope ủy quyền. Chuyển ownership cần lưu **owner trước và sau**, người phê duyệt và kết quả transaction.

Không công khai reason chi tiết làm lộ resource của tenant khác; cũng không ghi token, cookie, secret hoặc toàn bộ nội dung object vào audit. Giám sát tỷ lệ BOLA/IDOR attempts, Deny theo action/tenant, lỗi PDP/PIP và các request không có Permit mà vẫn xuất hiện side effect — chỉ số cuối phải bằng **0**.

## 17. Bài tập tình huống

Ứng dụng quản lý đơn hàng có:

- `order.createdBy`: người tạo đơn.
- `order.ownerId`: nhân viên phụ trách hiện tại.
- `order.tenantId`: doanh nghiệp chứa đơn.
- `order.status`: `draft`, `submitted` hoặc `fulfilled`.
- Role `sales_editor` được sửa đơn `draft` mà mình phụ trách trong tenant.
- Role `sales_manager` có thể **phân công lại** đơn thông qua action `order.reassign` riêng.

An tạo đơn `O-10` tại `T-A`; sau đó manager chuyển owner cho Bình. An và Bình đều là sales_editor ở `T-A`.

**Câu hỏi:**

1. An còn được sửa `O-10` chỉ vì là người tạo không?
2. Nếu An đổi URL sang `/orders/O-10` và body khai `ownerId=An`, có được Permit không?
3. Bình có được tự chuyển owner cho An bằng cách PATCH chung không?
4. Manager `T-B` có được reassign đơn `O-10` thuộc `T-A` không?
5. Nếu owner của đơn chuyển từ Bình sang An trong lúc request sửa của Bình đang chờ UPDATE, điều kiện ghi cần bảo vệ điều gì?
6. Nếu hệ thống có shared collaborator được đọc đơn, quyền đó có cho phép thay `ownerId` hoặc export mọi đơn của tenant không?

**Gợi ý đáp án:**

1. **Không**, nếu rule sửa dựa trên `ownerId` hiện tại: Bình mới là owner, `createdBy` giữ vai trò lịch sử.
2. **Không**: ID trong URL là mục tiêu tra cứu; owner thật phải lấy từ database, body tự khai không có giá trị cấp quyền.
3. **Không**: `order.reassign` là action riêng với permission và điều kiện của manager hoặc chính sách được phê duyệt.
4. **Không**: role của tenant `T-B` không áp dụng sang `T-A`.
5. Cần ràng buộc `order.id`, `tenantId`, `ownerId`, `status=draft`, `version` và membership active ngay khi ghi; nếu không khớp thì không commit.
6. **Không**: read grant không tự mở transfer hoặc bulk export; mỗi action và tập object cần policy riêng.

### Thực hành thiết kế

Hãy tự viết một policy `order.reassign` trả lời: ai được chuyển owner, owner mới phải thỏa điều kiện gì, trạng thái đơn nào cho phép, cách xử lý cross-tenant, cách audit old/new owner, và cách tránh TOCTOU. Tạo ít nhất sáu test âm cho policy đó, trong đó có trường hợp người nhận không thuộc tenant, record bị khóa và PDP timeout.

## 18. Checklist kiểm tra object ownership

- [ ] Đã nêu rõ ý nghĩa của `ownerId`, `createdBy`, assignee/team-owner và các quan hệ chia sẻ.
- [ ] Object ID từ client chỉ dùng để **resolve** resource, không phải bằng chứng quyền.
- [ ] Actor được xác thực; role/membership được nạp theo **tenant thật của resource**.
- [ ] Owner/tenant/status/grant lấy từ nguồn có thẩm quyền, không tin body/header do client tự khai.
- [ ] Mỗi action có policy rõ; quyền read/update/share/transfer/delete/export không được suy diễn lẫn nhau.
- [ ] PEP kiểm tra **Permit cuối cùng**, cả role, object-level, tenant và context; lỗi hoặc thiếu thuộc tính phải fail closed.
- [ ] API chi tiết và query list/search/count đều thực thi cùng phạm vi dữ liệu được phép.
- [ ] Attachment, project/parent-child, signed URL, bulk, export, GraphQL và job nền không bỏ qua ownership.
- [ ] Mọi thao tác ghi dùng allowlist trường; chuyển owner đi qua action riêng có audit.
- [ ] Cập nhật kiểm tra lại owner, tenant, trạng thái, version và membership theo transaction/conditional write.
- [ ] Cache/grant và quyền được thu hồi khi owner, role, tenant hoặc policy thay đổi.
- [ ] Test BOLA/IDOR với ID của người khác, cùng tenant, khác tenant, UUID bị lộ và role tương tự.
- [ ] Test concurrency/TOCTOU, mass assignment, response sai scope, thiếu owner và PDP/PIP timeout.
- [ ] Kiểm chứng **không có side effect trái quyền**, không chỉ mã HTTP; audit tách decision và execution outcome.

## 19. Ghi nhớ

**Object ownership là quan hệ trên tài nguyên cụ thể, không phải quyền tự động phát sinh từ việc đăng nhập hoặc có role.** Muốn kiểm tra ownership đúng, server phải lấy **owner hiện tại** từ resource đáng tin, so khớp với **subject/effective subject**, đồng thời xét **action, membership tenant, trạng thái và các policy cấp đối tượng**. `createdBy` không thay thế `ownerId`; cùng tenant không đồng nghĩa được sửa tài liệu của nhau; UUID khó đoán không sửa được BOLA. PEP phải **deny by default** khi không có Permit cuối cùng, enforce tại truy vấn và điểm ghi để ngăn IDOR, mass assignment, TOCTOU, đồng thời kiểm thử mọi đường API, bulk, export, attachment và job nền. Một hệ thống chỉ an toàn khi **không có object trái quyền nào bị đọc, sửa hoặc tạo tác dụng phụ**.
