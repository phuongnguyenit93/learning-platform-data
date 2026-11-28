# Resource ownership — Quyền sở hữu tài nguyên trong authorization

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **resource ownership** và phân biệt chủ sở hữu với người tạo, người đang thao tác, người quản trị và tenant chứa tài nguyên.
2. Mô hình hóa quan hệ sở hữu ở cấp đối tượng và hiểu tại sao **owner** không mặc nhiên được làm mọi hành động.
3. Kết hợp ownership với **subject, action, resource, context**, RBAC, ABAC, chia sẻ tài nguyên và phạm vi tenant để ra quyết định cấp quyền tại server.
4. Thiết kế API tạo, đọc, cập nhật, chuyển chủ sở hữu và xóa tài nguyên mà không tin các thuộc tính do client tự khai.
5. Kiểm thử truy cập ngang đối tượng, truy cập chéo tenant, chiếm quyền sở hữu và các lỗi xảy ra khi trạng thái quyền thay đổi đồng thời.

## 1. Resource ownership là gì?

Trong hệ thống authorization, **resource ownership** là quan hệ xác định **chủ thể nào được coi là chủ sở hữu của một tài nguyên cụ thể**, theo quy tắc nghiệp vụ của ứng dụng. Quan hệ này thường được biểu diễn bằng thuộc tính như `ownerId`, quan hệ trong bảng cấp quyền, hoặc cấu trúc sở hữu theo nhóm/tổ chức.

Ví dụ ở ứng dụng quản lý tài liệu nhiều doanh nghiệp:

- Minh là thành viên đang hoạt động của tenant `T-A`.
- Minh tạo tài liệu `D-101` và hệ thống ghi `D-101.ownerId = user-minh`.
- Lan cũng là thành viên `T-A`, có role `editor`, nhưng không phải owner của `D-101`.
- Hoa là thành viên `T-B`, không thuộc `T-A`.

Nếu chính sách nêu rõ *editor chỉ được sửa tài liệu do mình sở hữu khi tài liệu đang ở trạng thái draft*, Minh có thể được cấp quyền sửa `D-101`, còn Lan và Hoa không được phép theo chính sách này. Việc cả Minh và Lan cùng là `editor` không làm quan hệ owner biến mất.

Một quyết định quyền cụ thể có thể được diễn đạt:

~~~text
authorize(
  subject = Minh,
  action = document.update,
  resource = D-101,
  context = {tenant: T-A, status: draft}
) -> Permit
~~~

**Ownership là một thuộc tính phục vụ quyết định authorization, không phải bằng chứng xác thực.** Biết `ownerId` của tài liệu không chứng minh người gửi request là owner; server phải xác thực chủ thể và đối chiếu với quan hệ sở hữu thực.

### “Sở hữu” trong ứng dụng khác với sở hữu pháp lý

`ownerId` thường thể hiện **quyền quản lý nghiệp vụ** hoặc một quan hệ phụ trách trong phần mềm. Nó không nhất thiết là bằng chứng quyền sở hữu trí tuệ hay quyền tài sản theo pháp luật. Chẳng hạn nhân viên tạo báo cáo của công ty có thể là `ownerId` phục vụ phân quyền trong ứng dụng, còn dữ liệu vẫn thuộc tổ chức theo hợp đồng và quy định. Tránh suy diễn quyền pháp lý từ một cột database.

## 2. Phân biệt owner với những vai trò liên quan

Các trường dưới đây có thể trùng giá trị nhưng mang ý nghĩa khác nhau:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Owner** | Hiện ai có quan hệ sở hữu đối tượng theo nghiệp vụ? | `D-101.ownerId = Minh` |
| **Creator / createdBy** | Ai thực sự tạo đối tượng ban đầu? | `D-101.createdBy = Lan` |
| **Actor / authenticated principal** | Ai đang gửi yêu cầu này? | Lan gọi API đọc `D-101` |
| **Tenant / organization** | Tài nguyên nằm trong ranh giới tổ chức nào? | `D-101.tenantId = T-A` |
| **Role** | Chủ thể được gán nhóm quyền chức năng nào, trong phạm vi nào? | Minh là `editor` tại `T-A` |
| **Assignee / custodian** | Ai được giao xử lý hoặc chăm sóc đối tượng? | Lan phụ trách rà soát tài liệu |
| **Shared user / collaborator** | Ai được cấp quyền cụ thể trên đối tượng? | Bình được chia sẻ `document.read` |
| **Parent owner** | Ai sở hữu tài nguyên cha? | Project chứa `D-101` có owner khác Minh |

Đặc biệt, **`createdBy` không tương đương `ownerId`**. Một service account có thể tạo tài liệu thay người dùng; người tạo ban đầu không nhất thiết là chủ hiện tại. Sau khi tài liệu được chuyển quyền sở hữu, `createdBy` nên giữ nguyên để phục vụ truy vết, còn `ownerId` có thể đổi theo nghiệp vụ.

### Owner có thể là người, nhóm hoặc tổ chức

Một số hệ thống quy định owner là **một user**; hệ thống khác quy định owner là **team, project hoặc organization**, hoặc có nhiều đồng sở hữu. Cần định nghĩa rõ:

- **Đơn chủ sở hữu:** mỗi tài nguyên có đúng một owner; ví dụ `owner_user_id`.
- **Chủ sở hữu theo nhóm:** quyền phát sinh từ tư cách thành viên nhóm; ví dụ `owner_team_id`.
- **Đồng sở hữu:** có nhiều quan hệ được quản lý riêng với hiệu lực và phạm vi được định nghĩa.
- **Chủ sở hữu gián tiếp:** owner được suy ra qua quan hệ tài nguyên cha, ví dụ `document -> project -> workspace`.

Không nên vừa cho phép `owner_user_id` vừa cho phép `owner_team_id` mà không xác định **quy tắc ưu tiên**: trường nào thắng nếu cả hai có giá trị, ai được chuyển ownership, và quyền của thành viên nhóm bị thu hồi sẽ thay đổi thế nào.

## 3. Owner không đồng nghĩa toàn quyền

Một nguyên tắc quan trọng: **“is owner” chỉ là một điều kiện có thể cần, không mặc nhiên là điều kiện đủ**.

| Action | Chính sách minh họa | Owner có mặc định được phép không? |
| --- | --- | --- |
| `document.read` | Thành viên active cùng tenant đọc tài liệu thường; tài liệu restricted chỉ owner hoặc người được chia sẻ rõ ràng được đọc | Phải kiểm tra tenant, trạng thái và chính sách đọc |
| `document.update` | Editor active, là owner, tài liệu `draft` | Không nếu role/status không phù hợp |
| `document.delete` | Editor active, là owner, draft và không có ràng buộc lưu trữ | Không nếu có legal hold hoặc policy cấm xóa |
| `document.share` | Owner có quyền chia sẻ trong phạm vi tenant theo rule riêng | Không thể tự chia sẻ ra tenant khác nếu policy cấm |
| `document.transferOwnership` | Owner active, đủ quyền transfer, người nhận hợp lệ, thỏa quy trình phê duyệt | Không được đổi `ownerId` tùy ý |
| `document.approve` | Chỉ reviewer được phân công, không phải người soạn nếu có quy tắc tách nhiệm vụ | Owner có thể **không** được duyệt |
| `attachment.download` | Có quyền download tệp sau khi xét quan hệ với document | Ownership trên document chưa chắc cho phép tải mọi tệp |

Các quy tắc này mang tính **minh họa**. Khi thiết kế thực tế, nghiệp vụ phải trả lời từng hành động: owner được đọc hay sửa đến đâu, có thể xóa lúc nào, ai được chuyển ownership, và có ngoại lệ cho quản trị viên hay không.

Sự khác biệt giữa authorization theo role và theo owner:

- **RBAC:** “Minh có role editor tại tenant `T-A` không?”
- **Quan hệ cấp đối tượng:** “Minh có thực sự là owner của `D-101` không?”
- **ABAC:** “Tài liệu có đang ở trạng thái `draft` và không bị khóa không?”
- **Tenant isolation:** “Minh có membership active tại tenant chứa `D-101` không?”

Permit chỉ được đưa ra khi **tất cả điều kiện bắt buộc cho action** cùng thỏa mãn.

## 4. Xác định owner từ dữ liệu tin cậy

Client được quyền gửi `documentId` để nói tài liệu nào đang được yêu cầu, nhưng không được tự khẳng định:

~~~json
{
  "documentId": "D-101",
  "ownerId": "user-minh",
  "tenantId": "T-A",
  "role": "editor"
}
~~~

Các thuộc tính `ownerId`, `tenantId` và `role` trong payload trên **không phải chứng cứ cấp quyền**. Nếu server dùng trực tiếp chúng để xác định quyền, kẻ tấn công có thể thay `ownerId` thành chính họ hoặc thay tenant để truy cập đối tượng khác.

Thay vào đó, server:

1. Xác thực request để xác định **subject thực**.
2. Tra resource theo ID, đọc **owner và tenant thực** từ database.
3. Đọc membership/role của subject tại **tenant thực của resource** từ nguồn đáng tin.
4. Xác định action chuẩn ở server, đọc thêm context như trạng thái tài liệu, phân loại và chính sách khóa.
5. Đánh giá policy; chỉ **Permit rõ ràng** mới được thực thi.
6. Đảm bảo kết quả truy vấn/ghi vẫn nằm trong ranh giới cho phép và lưu audit.

~~~mermaid
flowchart TD
    A["Request: subject + action + resourceId"] --> B["Xác thực subject"]
    B --> C["Tra resource từ server"]
    C --> D["Đọc owner, tenant, status, quan hệ cha"]
    D --> E["Đọc role/membership và policy"]
    E --> F{"Tất cả điều kiện action thỏa?"}
    F -->|Không| G["Deny và audit"]
    F -->|Có| H["Permit: thực thi trong phạm vi ràng buộc"]
    H --> I["Lọc kết quả, audit"]
~~~

### Quan hệ cha–con không tự động trao mọi quyền

Giả sử `Attachment F-9` thuộc `Document D-101`, tài liệu thuộc `Project P-4`, project thuộc `T-A`. Khi tải tệp, phải kiểm tra `F-9.documentId = D-101`, `D-101.projectId = P-4` và tenant thực của quan hệ, **không chỉ so ID xuất hiện trên URL**.

Quyền làm owner của project chỉ mở rộng tới document/attachment nếu có **chính sách thừa kế tường minh**. Ví dụ owner project có thể xem danh sách tài liệu nhưng không được đọc tệp chứa thông tin lương. Mỗi điểm truy cập như tải tệp, tìm kiếm, xuất CSV và job nền cần kiểm tra ở độ chi tiết phù hợp.

## 5. Mô hình dữ liệu cho ownership

Với ứng dụng tài liệu có một owner là user, mô hình đơn giản:

~~~sql
CREATE TABLE documents (
    id           UUID PRIMARY KEY,
    tenant_id    UUID NOT NULL,
    owner_id     UUID NOT NULL,
    created_by   UUID NOT NULL,
    title        TEXT NOT NULL,
    status       TEXT NOT NULL,
    version      BIGINT NOT NULL DEFAULT 1,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Khóa ngoại và ràng buộc miền giá trị cần được bổ sung theo schema thực tế.
-- Membership quyết định user có thuộc đúng tenant và đang active không.
~~~

Các quyết định quan trọng cho schema:

- **`tenant_id`:** xác định biên cô lập dữ liệu; không nên thay đổi vô tình chỉ vì đổi owner.
- **`owner_id`:** thể hiện quyền sở hữu hiện hành; bắt buộc trỏ đến chủ thể hợp lệ theo quy tắc nghiệp vụ.
- **`created_by`:** lưu tác nhân tạo ban đầu, dùng cho truy vết; không sửa mỗi khi owner thay đổi.
- **`version`:** hỗ trợ phát hiện ghi đè hoặc chuyển ownership đồng thời.
- **`status`:** ảnh hưởng quyền theo trạng thái; ví dụ đã duyệt không được sửa.

Nếu ràng buộc “owner phải là thành viên của tenant” là bất biến dữ liệu, nên bảo vệ bằng kiến trúc quan hệ phù hợp (khóa ngoại kết hợp tới membership khi schema cho phép), transaction và kiểm tra ứng dụng. Riêng **membership active** thường thay đổi theo thời gian; cần quy định thế nào nếu owner bị vô hiệu hóa: tài nguyên tồn tại nhưng bị đóng băng, chuyển cho người quản lý hay dùng quy trình thu hồi/chuyển giao.

### Ownership theo quan hệ thay vì một cột

Khi hệ thống cho phép nhiều owner hoặc các loại chủ thể khác nhau, có thể dùng bảng quan hệ:

~~~text
resources(id, tenant_id, type, ...)
resource_relations(resource_id, subject_type, subject_id, relation, ...)

Ví dụ:
  (D-101, user, Minh, owner)
  (D-101, user, Lan, editor)
  (D-101, team, Platform, viewer)
~~~

Đó là nền tảng của **Relationship-Based Access Control (ReBAC)**. Hệ thống có thể suy ra quyền từ cạnh quan hệ như `owner`, `editor`, `member`, nhưng vẫn cần kiểm tra role, tenant, action và ngữ cảnh. Khi dùng mô hình quan hệ, phải ngăn client tự ghi quan hệ `owner` hay `admin` nếu chưa qua policy cấp quyền.

## 6. Kiểm tra ownership tại server

Xét một policy minh họa cho `document.update`:

> Một user được sửa document khi user đã xác thực, membership active tại tenant chứa document, role `editor`, user là owner hiện tại và document vẫn ở trạng thái `draft`.

### Hàm policy rõ đầu vào

~~~ts
type Subject = { id: string; authenticated: boolean };

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor" | "admin";
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  status: "draft" | "approved" | "archived";
  version: number;
};

type Decision =
  | { effect: "Permit"; policyId: string }
  | { effect: "Deny"; reason: string };

function canUpdateOwnedDocument(
  subject: Subject,
  membership: Membership | null,
  document: Document
): Decision {
  if (!subject.authenticated) {
    return { effect: "Deny", reason: "UNAUTHENTICATED" };
  }
  if (!membership ||
      membership.userId !== subject.id ||
      membership.status !== "active" ||
      membership.tenantId !== document.tenantId) {
    return { effect: "Deny", reason: "INVALID_TENANT_MEMBERSHIP" };
  }
  if (membership.role !== "editor") {
    return { effect: "Deny", reason: "ROLE_NOT_ALLOWED" };
  }
  if (document.ownerId !== subject.id) {
    return { effect: "Deny", reason: "NOT_OWNER" };
  }
  if (document.status !== "draft") {
    return { effect: "Deny", reason: "DOCUMENT_LOCKED" };
  }
  return { effect: "Permit", policyId: "document.update-owned-draft.v1" };
}
~~~

Điểm then chốt: `subject.id` được lấy từ danh tính đã xác thực, `document.ownerId` và `document.tenantId` từ bản ghi do server tra, còn membership được nạp từ hệ thống quản lý tenant. Hàm này chỉ xét **một hành động**; đọc, xóa, duyệt và chuyển owner cần policy riêng.

### Handler bảo vệ cả trước và khi ghi

~~~ts
async function patchDocument(request: Request, documentId: string) {
  // Các hàm repository/response/validation là ví dụ minh họa.
  const subject = await requireAuthenticatedSubject(request);
  const document = await repository.getDocument(documentId);
  if (!document) return notFound();

  const membership = await repository.getMembership(
    subject.id,
    document.tenantId
  );
  const decision = canUpdateOwnedDocument(
    { id: subject.id, authenticated: true },
    membership,
    document
  );

  await auditDecision({
    actorId: subject.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    decision: decision.effect
  });
  if (decision.effect !== "Permit") return forbidden();

  // Không cho PATCH thông thường cập nhật ownerId, tenantId, createdBy.
  const changes = validateEditableFields(request);

  const result = await repository.updateOwnedDraft({
    documentId: document.id,
    expectedTenantId: document.tenantId,
    expectedOwnerId: subject.id,
    expectedVersion: document.version,
    changes
  });
  if (!result) return conflictOrNotFound();
  return ok(toAuthorizedDocumentView(result));
}
~~~

`validateEditableFields` phải dùng danh sách trường cho phép (allowlist), chẳng hạn `title` và `body`, không spread toàn bộ request body vào câu lệnh cập nhật. Nếu client gửi `ownerId`, `tenantId`, `createdBy` hoặc `role` qua PATCH, các trường đó **không được tác động đến trạng thái bảo vệ**.

### Tăng độ an toàn bằng điều kiện ngay trên SQL

Kiểm tra ownership trước lệnh update vẫn có nguy cơ **time-of-check/time-of-use (TOCTOU)**: tài liệu có thể đổi owner, status hoặc version giữa hai bước. Ví dụ truy vấn cập nhật có ràng buộc:

~~~sql
UPDATE documents AS d
SET title   = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_user_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS m
      WHERE m.user_id = :authenticated_user_id
        AND m.tenant_id = d.tenant_id
        AND m.role = 'editor'
        AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

Nếu không có hàng nào được cập nhật, server không được coi đó là thành công; cần trả kết quả từ chối/xung đột phù hợp mà không làm lộ thông tin về tài nguyên thuộc người khác. Với hệ thống có thu hồi membership đồng thời, thời điểm nhất quán của việc đọc membership và ghi dữ liệu còn phụ thuộc isolation level/transaction; có thể cần khóa, version hoặc cơ chế đồng bộ theo mô hình dữ liệu cụ thể.

**Defense in depth:** PostgreSQL Row-Level Security (RLS) hoặc các cơ chế lọc cấp database có thể tăng thêm lớp bảo vệ, nhưng phải cấu hình tenant/user context bằng dữ liệu tin cậy trên kết nối, xem xét quyền bypass của service account và không coi RLS là lý do bỏ qua policy nghiệp vụ.

## 7. Tạo mới: ai được đặt owner ban đầu?

Trong các request tạo resource, `ownerId` chưa tồn tại trong database. Vì vậy phải định nghĩa **quy tắc gán chủ sở hữu ban đầu**, thay vì nhận mọi giá trị từ client.

Ví dụ khi một editor tạo tài liệu cho chính mình:

~~~ts
async function createDocument(request: Request) {
  const actor = await requireAuthenticatedSubject(request);
  const tenant = await requireActiveTenantForActor(actor);
  await requirePermission(actor, "document.create", tenant);

  const input = validateCreateDocumentFields(request);
  const document = await repository.createDocument({
    tenantId: tenant.id,        // Tenant đã được server xác minh.
    ownerId: actor.id,          // Theo policy: người tạo là owner ban đầu.
    createdBy: actor.id,        // Chủ thể thực sự tạo.
    title: input.title,
    status: "draft"
  });
  return created(document);
}
~~~

Nếu nghiệp vụ cho phép admin tạo tài liệu **thay người khác**, cần action riêng như `document.createForUser` và kiểm tra target có membership hợp lệ ở đúng tenant, actor có quyền gán owner, và có đáp ứng quy trình phê duyệt hay không. Không nên cho phép mọi người chọn `ownerId` tùy ý chỉ vì họ được gọi `document.create`.

Với job nền chạy dưới service account, phân biệt **actor kỹ thuật** đã tạo bản ghi, **người yêu cầu nghiệp vụ** và **owner dự kiến**. Không tự coi service account có toàn quyền gán ownership cho bất kỳ user/tenant nào.

## 8. Chuyển quyền sở hữu (ownership transfer)

Đổi `ownerId` là một **thao tác cấp quyền nhạy cảm**: người nhận có thể có thêm khả năng xem, sửa, chia sẻ hoặc xóa tài nguyên. Vì vậy, nên dùng endpoint và policy riêng, ví dụ `POST /documents/:id/transfer-ownership`.

### Các điều kiện cần được định nghĩa

Một quy trình chuyển owner an toàn thường xác minh:

1. **Actor được phép yêu cầu chuyển:** owner hiện tại hoặc quản trị viên đúng phạm vi có quyền `document.transferOwnership`.
2. **Target hợp lệ:** tài khoản/người nhận tồn tại, membership active tại tenant của tài liệu, có loại chủ thể phù hợp với mô hình owner.
3. **Phạm vi không bị đổi lén:** việc chuyển owner trong cùng tenant không đồng nghĩa với di chuyển tài liệu sang tenant khác.
4. **Trạng thái cho phép:** tài liệu có thể phải ở `draft`, không bị khóa, không có legal hold, hoặc phải đi qua phê duyệt.
5. **Yêu cầu xác thực và xác nhận:** chuyển giao nhạy cảm có thể đòi step-up authentication, người nhận chấp thuận hoặc quy trình duyệt.
6. **Tính nguyên tử:** kiểm tra điều kiện và đổi owner trong một transaction; ghi audit và phát sự kiện phù hợp khi chuyển thành công.

Ví dụ sơ đồ:

~~~mermaid
sequenceDiagram
    participant A as Actor
    participant S as Server
    participant DB as Database
    A->>S: POST transfer(ownerTargetId)
    S->>S: Xác thực actor và resolve tài liệu
    S->>DB: Kiểm tra owner/tenant/membership/status
    DB-->>S: Thuộc tính tin cậy
    S->>S: Đánh giá policy transfer
    alt Deny hoặc thiếu điều kiện
        S-->>A: 403/404 hoặc lỗi hợp lệ
    else Permit
        S->>DB: Transaction: cập nhật owner có điều kiện
        DB-->>S: Số hàng và trạng thái mới
        S->>S: Audit actor, oldOwner, newOwner, resource
        S-->>A: Trạng thái chuyển giao
    end
~~~

### Tránh hai request chuyển quyền xung đột

Giả sử Minh đang là owner `D-101`. Minh gửi lệnh chuyển cho Lan, đồng thời một quy trình khác đã chuyển tài liệu cho Bình. Nếu server chỉ đọc owner trước rồi ghi `ownerId = Lan` vô điều kiện, kết quả có thể ghi đè một thay đổi hợp lệ.

Một cách giảm rủi ro là **compare-and-swap** trên owner, version và trạng thái:

~~~sql
-- Minh họa phần cập nhật; thực tế còn cần kiểm tra quyền transfer
-- của actor và tư cách thành viên của target trong transaction.
UPDATE documents
SET owner_id = :validated_new_owner_id,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :expected_current_owner_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, owner_id, version;
~~~

Nếu trả 0 hàng, transaction phải xử lý đây là kết quả **không còn đáp ứng điều kiện**; không tự thử lại bằng cách bỏ `owner_id` hoặc `version`. Việc dùng transaction hoặc khóa phù hợp rất quan trọng nếu điều kiện xác nhận membership/phê duyệt cũng có thể thay đổi đồng thời.

**Chuyển ownership không phải chuyển tenant.** Di chuyển tài nguyên từ `T-A` sang `T-B` là một quy trình nhạy cảm khác, cần xét dữ liệu con, người được chia sẻ, khóa mã hóa, index tìm kiếm, bản sao, job export, audit, yêu cầu lưu trữ và chính sách của hai tenant. Không thực hiện bằng cách thay `tenantId` trong một PATCH thông thường.

## 9. List, search, export và các đường truy cập gián tiếp

Một endpoint đọc chi tiết có thể kiểm tra owner đúng nhưng vẫn rò dữ liệu qua danh sách và đường phụ. Cần áp policy trên **toàn bộ tập kết quả**.

### Ví dụ: chỉ owner được xem tài liệu restricted

Giả sử chính sách đọc quy định: thành viên active của tenant được xem tài liệu `normal`; tài liệu `restricted` chỉ owner hoặc người có chia sẻ đọc hợp lệ được xem. Với phiên bản tối giản **chưa có chia sẻ**, một truy vấn:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_user_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND (d.classification = 'normal'
       OR d.owner_id = :authenticated_user_id)
ORDER BY d.created_at DESC
LIMIT :limit OFFSET :offset;
~~~

Khi thêm chia sẻ tài liệu, phải mở rộng policy/truy vấn theo **quyền chia sẻ thực tế** thay vì bỏ điều kiện owner. Truy vấn count, autocomplete, search, export và GraphQL resolver cũng cần giới hạn cùng phạm vi, **trước khi** phân trang hoặc tổng hợp.

Signed URL tới object storage không được phát hành chỉ vì client biết `fileId`. Server phải kiểm tra quan hệ tệp với tài liệu thật và action `attachment.download` theo policy. Export job phải được giới hạn tập resource được phép lúc tạo job và có quy tắc kiểm tra khi tải kết quả, kể cả khi ownership đã đổi sau đó.

### Cache và quyền bị thu hồi

Nếu cache một kết quả Permit “Minh được xem `D-101`”, sau khi tài liệu chuyển owner sang Lan, cache cũ có thể vẫn cho Minh truy cập dù policy mới không còn cho phép. Cache authorization phải gắn với chủ thể, action, resource, tenant, phiên bản quyền/ownership và các thuộc tính ảnh hưởng; có cơ chế hết hạn và vô hiệu hóa khi chúng đổi. Không dùng chung cache response của hai user khác quyền chỉ vì họ gọi cùng URL.

## 10. Audit và khả năng giải trình

Mọi thay đổi owner nên có audit trail tối thiểu:

~~~json
{
  "event": "document.owner.transferred",
  "actorId": "user-minh",
  "resourceType": "document",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "oldOwnerId": "user-minh",
  "newOwnerId": "user-lan",
  "decision": "Permit",
  "policyId": "document.transfer-ownership.v1",
  "requestId": "req-83d",
  "occurredAt": "2026-11-28T10:00:00Z"
}
~~~

Các ID và thời điểm chỉ minh họa. Nếu actor là admin chuyển tài liệu thay Minh, `actorId` là admin, **không được ghi sai thành old owner**. Với trường hợp impersonation/delegation, còn phải lưu actor thực và effective subject riêng để điều tra được ai đã yêu cầu.

Hệ thống cũng nên ghi **quyết định từ chối** với mã lý do thích hợp, nhưng không đưa token, mật khẩu, nội dung nhạy cảm hoặc thông tin riêng tư dư thừa vào log. Khi cần đảm bảo audit bền vững cùng thao tác ghi, có thể dùng transaction + outbox event hoặc cơ chế tương đương; tránh báo chuyển owner thành công nếu bản ghi chưa được cập nhật.

## 11. Lỗi bảo mật thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Tin `ownerId` do client gửi để cấp quyền | User đổi ID thành chính mình để xem/sửa tài liệu người khác | Lấy owner từ resource thật tại server |
| Chỉ kiểm tra “đã đăng nhập” hoặc role editor | **BOLA/IDOR**: editor sửa tài liệu không thuộc mình | Kiểm tra owner theo từng resource và action |
| So sánh owner mà bỏ tenant | Quyền có thể vượt phạm vi tổ chức | Xác minh membership của tenant chứa resource |
| Cho PATCH mọi trường, kể cả `ownerId` | **Mass assignment / broken object property authorization** gây chiếm ownership | Allowlist trường cập nhật, endpoint transfer riêng |
| Coi `createdBy` luôn là owner | Trao quyền sai sau khi chuyển ownership hoặc tạo thay | Lưu và sử dụng owner hiện hành đúng mục đích |
| Coi owner được mọi action | Owner có thể duyệt/xóa/chia sẻ khi policy cấm | Policy theo action, trạng thái và nghiệp vụ |
| Không ràng buộc trạng thái tại lệnh ghi | TOCTOU: sửa bản ghi đã khóa hoặc chuyển owner | Update có điều kiện, version/transaction |
| Chuyển owner mà không kiểm tra người nhận | Gán tài nguyên cho user bị vô hiệu hóa hoặc tenant khác | Xác minh target và phê duyệt theo phạm vi |
| Chỉ bảo vệ API chi tiết | List/search/export/attachment vẫn rò dữ liệu | Enforcement đồng nhất tại mọi đường truy cập |
| Cache Permit quá lâu | Chủ cũ vẫn đọc dữ liệu sau khi mất quyền | Vô hiệu hóa cache khi ownership/policy đổi |

Đặc biệt, **Insecure Direct Object Reference (IDOR)** thường là biểu hiện của lỗi **Broken Object Level Authorization (BOLA)**: người dùng thay `D-101` trên URL bằng ID của tài liệu khác và server không kiểm tra owner/tenant của đối tượng đích. UUID ngẫu nhiên làm khó việc đoán ID nhưng **không thay thế việc xét quyền**.

## 12. Bài tập thực hành và ma trận kiểm thử

Áp dụng chính sách ví dụ:

- Mọi user active của tenant đọc được tài liệu `normal` trong tenant.
- Tài liệu `restricted` chỉ owner đọc được (trong tình huống này chưa có chia sẻ).
- Chỉ `editor` active là owner mới sửa được tài liệu `draft`.
- Chuyển owner chỉ cho owner `editor` active, tài liệu `draft`, người nhận active **cùng tenant** và có role `editor`; API transfer được bảo vệ riêng.
- Mọi trường hợp không khớp quy tắc trên đều bị từ chối theo mặc định.

**Dữ liệu:**

| Document | Tenant | Owner | Creator | Classification | Status |
| --- | --- | --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | Minh | normal | draft |
| `D-2` | `T-A` | Lan | Minh | restricted | draft |
| `D-3` | `T-A` | Minh | Lan | normal | approved |
| `D-4` | `T-B` | Hoa | Hoa | normal | draft |

Minh và Lan là `editor` active tại `T-A`. Bình là `viewer` active tại `T-A`. Hoa là `editor` active tại `T-B`. Không ai được gán membership ở tenant khác.

| Yêu cầu | Expected | Lý do |
| --- | --- | --- |
| Minh đọc `D-1` | **Permit** | Cùng tenant, normal |
| Bình đọc `D-1` | **Permit** | Viewer active được đọc normal |
| Minh đọc `D-2` | **Deny** | Restricted, Minh là creator nhưng **không phải owner** |
| Lan đọc `D-2` | **Permit** | Lan là owner, active trong tenant |
| Minh sửa `D-1` | **Permit** | Editor active, owner, draft |
| Lan sửa `D-1` | **Deny** | Editor cùng tenant nhưng không phải owner |
| Minh sửa `D-3` | **Deny** | Owner nhưng document approved |
| Hoa đọc `D-1` | **Deny** | Chéo tenant |
| Bình gửi PATCH đổi `D-1.ownerId` thành Bình | **Deny** | PATCH không có quyền thay owner |
| Minh chuyển owner `D-1` cho Lan | **Permit** | Đáp ứng policy transfer |
| Minh chuyển owner `D-1` cho Hoa | **Deny** | Người nhận thuộc tenant khác |
| Minh sửa `D-1` sau khi đã chuyển cho Lan | **Deny** | Minh không còn là owner |
| Lan sửa `D-1` sau khi nhận ownership | **Permit** | Lan là owner mới, editor active, draft |
| Minh chuyển ownership của `D-3` | **Deny** | Approved không cho transfer theo policy |

### Câu hỏi tình huống

1. Tại sao việc Minh từng tạo `D-2` không đủ để cấp quyền đọc tài liệu restricted đó?
2. Nếu API `GET /documents/:id` từ chối Minh xem `D-2` nhưng `GET /documents` trả tên `D-2`, đã thiếu kiểm soát ở đâu?
3. Nếu hai request chuyển `D-1` cho Lan và Bình chạy đồng thời, điều kiện nào cần bảo đảm để không ghi đè owner vô ý?
4. Nếu API cho phép `PATCH /documents/D-1` với body `{"ownerId":"user-minh"}`, việc kiểm tra “Minh có role editor” đã đủ chưa?
5. Nếu chuyển quyền sở hữu cho Lan, những cache, export, signed URL hoặc tác vụ đang chạy nào cần xem lại chính sách?

**Gợi ý đối chiếu:** (1) Quyết định dùng owner hiện hành, không dùng creator như quyền mặc định. (2) Truy vấn danh sách chưa lọc theo quyền của từng resource. (3) Ràng buộc expected owner/version, kiểm tra target và thực thi trong transaction phù hợp. (4) Chưa đủ, vì người gọi không được sửa thuộc tính owner qua PATCH thông thường và policy phải xét đúng resource. (5) Mọi đường truy cập đã cache hoặc cấp quyền dựa vào ownership cũ cần được vô hiệu hóa/tái đánh giá theo policy, tránh quyền cũ tiếp tục tồn tại ngoài dự kiến.

### Checklist kiểm thử authorization

Kiểm thử cả **kết quả quyết định** lẫn **ảnh hưởng thực tế lên dữ liệu**:

1. **Horizontal access:** hai editor cùng tenant nhưng khác owner; chỉ đúng owner được sửa.
2. **Cross-tenant:** owner/actor/target khác tenant; từ chối đúng phạm vi.
3. **Mass assignment:** gửi `ownerId`, `tenantId` hoặc `createdBy` trong PATCH; dữ liệu bảo vệ không đổi.
4. **Creation:** cố chỉ định owner khác khi tạo; chỉ cho phép qua action và policy gán owner đã định nghĩa.
5. **Transfer:** chủ mới/chủ cũ, người nhận inactive, hai lệnh concurrent và resource không cho transfer.
6. **Status/context:** từ `draft` sang `approved`, role hoặc membership đổi trong lúc phiên còn hiệu lực.
7. **Derived data:** list/search/count, export, attachment, signed URL và kết quả job không lộ dữ liệu vượt quyền.
8. **Audit:** lưu actor thực, owner trước/sau, tài nguyên, tenant, action, kết quả và policy; không mất dấu khi chủ sở hữu thay đổi.

## 13. Ghi nhớ

**Resource ownership là một quan hệ cấp đối tượng dùng để ra quyết định phân quyền.** Hệ thống phải phân biệt owner hiện tại với creator, actor, assignee, nhóm được chia sẻ và tenant. Được coi là owner không mặc nhiên có mọi quyền: **subject + action + resource + context** cùng chính sách RBAC, ABAC, quan hệ sở hữu và tenant mới quyết định Permit hay Deny. Hãy lấy owner và tenant từ dữ liệu tin cậy trên server, bảo vệ thao tác tạo/chuyển owner bằng policy riêng, ràng buộc thay đổi trong transaction và kiểm thử cả API trực tiếp lẫn đường truy cập gián tiếp. Khi không có Permit hợp lệ, **deny by default**.
