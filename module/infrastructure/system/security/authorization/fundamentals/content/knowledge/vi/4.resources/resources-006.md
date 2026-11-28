# Resource state: trạng thái tài nguyên trong quyết định phân quyền

Một người dùng có quyền `document:update` chưa chắc được sửa **mọi lúc**. Họ có thể sửa tài liệu khi còn là bản nháp, nhưng không được sửa trực tiếp khi tài liệu đã phê duyệt hoặc xuất bản. Tương tự, một người có quyền `invoice:approve` chỉ được duyệt hóa đơn đang chờ phê duyệt, không được duyệt lại hóa đơn đã thanh toán. Sự khác biệt nằm ở **resource state** – trạng thái hiện tại của chính tài nguyên tại thời điểm hệ thống quyết định và thực thi quyền.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, authorization trả lời câu hỏi: **chủ thể (subject) nào được thực hiện hành động (action) nào trên tài nguyên (resource) nào trong ngữ cảnh (context) nào?** Trạng thái tài nguyên là một thuộc tính quan trọng trong mô hình này. Nó kết hợp với RBAC, ABAC, quyền cấp đối tượng và ranh giới tenant để quyết định **đúng người, đúng hành động, đúng đối tượng, đúng thời điểm**.

Bài thuộc chương **Resource (bổ sung 2)**, tập trung vào cách mô hình hóa trạng thái, dùng trạng thái để ra quyết định, kiểm soát các chuyển trạng thái và tránh lỗ hổng khi trạng thái bị thay đổi giữa bước kiểm tra và bước ghi dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **resource state** với danh tính, role, action, trạng thái HTTP request và các thông tin do client tự khai báo.
- Giải thích vì sao cùng một subject và action có thể nhận quyết định `ALLOW` hoặc `DENY` khi tài nguyên ở những trạng thái khác nhau.
- Xây dựng **state machine** và bảng quyền chuyển trạng thái gắn với vai trò, owner, tenant và điều kiện ABAC.
- Thiết kế kiểm tra authorization tại server cho các hành động đọc, sửa, phê duyệt, xuất bản, lưu trữ và xóa mềm.
- Chống lỗi **TOCTOU** (kiểm tra một thời điểm, sử dụng thời điểm khác) bằng transaction, khóa, điều kiện cập nhật và version.
- Kiểm thử cả quyết định quyền lẫn trạng thái cuối cùng của dữ liệu, audit và tác vụ phát sinh.

## 2. Resource state là gì?

**Resource state** là tập giá trị mô tả **tình trạng hiện tại của một đối tượng nghiệp vụ** mà hệ thống dùng để xác định các hành động nào còn hợp lệ hoặc được cấp quyền. Trong các ứng dụng theo quy trình, trạng thái thường là một tập hữu hạn:

```text
Document.state ∈ {
  DRAFT,       // Bản nháp
  IN_REVIEW,   // Đang chờ duyệt
  APPROVED,    // Đã duyệt
  PUBLISHED,   // Đã xuất bản
  ARCHIVED     // Đã lưu trữ
}
```

Ở một hệ thống khác, trạng thái có thể gồm nhiều thuộc tính: `status=ACTIVE`, `classification=CONFIDENTIAL`, `locked=true`, `legalHold=true`, `version=8`. Không phải mọi thuộc tính đều thuộc cùng một state machine; cần mô hình hóa chúng đúng theo nghiệp vụ để chính sách diễn đạt rõ ràng.

| Thuộc tính | Ví dụ | Vai trò khi phân quyền |
| --- | --- | --- |
| **Workflow state** | `DRAFT`, `IN_REVIEW`, `APPROVED` | Quy định hành động và chuyển tiếp được phép |
| **Lifecycle state** | `ACTIVE`, `ARCHIVED`, `SOFT_DELETED` | Giới hạn đọc, sửa, phục hồi, xóa |
| **Classification** | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` | Kiểm soát ai được xem, xuất hoặc chia sẻ dữ liệu |
| **Lock / hold flag** | `locked=true`, `legalHold=true` | Chặn thao tác dù role có quyền thông thường |
| **Owner và quan hệ** | `ownerId`, `projectId` | Xác định quyền trên đúng đối tượng |
| **Version** | `version=8`, ETag | Nhận diện thay đổi đồng thời để cập nhật có điều kiện |
| **Tenant scope** | `tenantId=tenant-A` | Ranh giới bảo mật của dữ liệu và chính sách |

Trong ngữ cảnh authorization, nhiều thuộc tính trong bảng là **resource attributes** được đưa vào đánh giá ABAC. Trạng thái workflow là một dạng đặc biệt vì nó còn ràng buộc **đường chuyển tiếp hợp lệ** và tác động nghiệp vụ sau mỗi quyết định.

### Resource state khác gì với các loại state khác?

- **Authentication state:** phiên đăng nhập còn hiệu lực, MFA đã hoàn thành hay chưa. Đây là thông tin về *chủ thể/phiên*, không phải trạng thái của tài liệu.
- **Request state:** request đang được xử lý, bị hủy hoặc timeout. Đây là trạng thái vòng đời *request*, không phải `document.state`.
- **UI state:** nút đang disabled hoặc tab đang mở. Frontend có thể hiển thị theo trạng thái tài nguyên nhưng không phải nguồn sự thật để ra quyết định.
- **Authorization decision:** `PERMIT` hoặc `DENY` là *kết quả đánh giá chính sách*, không phải một trạng thái nghiệp vụ của tài nguyên.
- **Resource state:** trạng thái được server duy trì và kiểm chứng từ nguồn dữ liệu có thẩm quyền, ví dụ `DRAFT` hay `APPROVED`.

Trạng thái do client gửi (`"state": "DRAFT"` trong body) **không chứng minh đối tượng hiện là bản nháp**. Server phải đọc trạng thái hiện hành và chỉ chấp nhận thao tác chuyển trạng thái mà chính sách cho phép.

## 3. Trạng thái tham gia quyết định authorization

Một chính sách có thể biểu diễn khái quát:

```text
Decision = Authorize(subject, action, resource, context)

ALLOW khi đồng thời:
  subject được xác thực và có tenant principal hợp lệ;
  subject có quyền thực hiện action theo RBAC/grant;
  resource thuộc tenant và phạm vi đối tượng được phép;
  resource.state phù hợp với action;
  các điều kiện ABAC khác cũng hợp lệ.
Nếu không chứng minh được các điều kiện cần thiết: DENY.
```

Ví dụ: Lan có vai trò `editor` tại tenant A, là owner của `doc-7` và có `document:update`. Khi `doc-7.state = DRAFT`, policy cho phép sửa nội dung. Nếu tài liệu chuyển thành `IN_REVIEW`, yêu cầu sửa tương tự phải bị từ chối hoặc yêu cầu thu hồi về `DRAFT` theo quy trình.

| Subject | Action | Resource | Trạng thái | Kết quả theo policy ví dụ |
| --- | --- | --- | --- | --- |
| Lan, editor, owner tại A | `document:update` | `doc-7` thuộc A | `DRAFT` | `ALLOW` |
| Lan, editor, owner tại A | `document:update` | `doc-7` thuộc A | `IN_REVIEW` | `DENY` |
| Minh, approver tại A | `document:approve` | `doc-7` thuộc A | `IN_REVIEW` | `ALLOW` nếu không phải người tạo và đủ điều kiện |
| Minh, approver tại A | `document:approve` | `doc-7` thuộc A | `APPROVED` | `DENY` cho hành động duyệt lại |
| Lan, admin tại A | `document:read` | Tài liệu tenant B | Bất kỳ | `DENY` do khác tenant |
| Dịch vụ không có quyền | `document:publish` | `doc-7` thuộc A | `APPROVED` | `DENY` do thiếu quyền, dù state hợp lệ |

**Trạng thái là một điều kiện cần, không tự động là đủ.** Tài liệu ở `DRAFT` không có nghĩa bất cứ user nào cũng được sửa. Ngược lại, vai trò `admin` cũng không mặc nhiên được bỏ qua trạng thái, ranh giới tenant, yêu cầu kiểm toán hoặc nguyên tắc tách biệt nhiệm vụ.

## 4. State machine và các chuyển trạng thái hợp lệ

Tài liệu có thể đi qua vòng đời:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create
    DRAFT --> IN_REVIEW: Submit
    IN_REVIEW --> DRAFT: Request changes
    IN_REVIEW --> APPROVED: Approve
    APPROVED --> PUBLISHED: Publish
    APPROVED --> DRAFT: Reopen (nếu policy cho phép)
    PUBLISHED --> ARCHIVED: Archive
    ARCHIVED --> PUBLISHED: Restore (nếu được phép)
```

Mỗi mũi tên là một **transition** cần được định nghĩa rõ. Ví dụ:

| Action | State nguồn | State đích | Quyền và ràng buộc minh họa |
| --- | --- | --- | --- |
| `document:create` | Chưa tồn tại | `DRAFT` | Member được tạo trong tenant; server khởi tạo state |
| `document:update` | `DRAFT` | `DRAFT` | `editor`; owner hoặc được cấp `edit` |
| `document:submit` | `DRAFT` | `IN_REVIEW` | `editor`; owner; nội dung đủ điều kiện |
| `document:request_changes` | `IN_REVIEW` | `DRAFT` | `reviewer`; có lý do trả lại |
| `document:approve` | `IN_REVIEW` | `APPROVED` | `approver`; không phải người tạo; chưa bị khóa |
| `document:publish` | `APPROVED` | `PUBLISHED` | `publisher`; đáp ứng yêu cầu phát hành |
| `document:archive` | `PUBLISHED` | `ARCHIVED` | `admin` hoặc quyền `archive`; không có legal hold |
| `document:restore` | `ARCHIVED` | `PUBLISHED` | Quyền `restore` và điều kiện phục hồi |

Bảng là **chính sách minh họa**, không phải quy định mặc định cho mọi ứng dụng. Nhiều tổ chức yêu cầu hai người phê duyệt hoặc bắt buộc `PUBLISHED -> DRAFT` tạo **phiên bản mới**, không sửa bản đã xuất bản. Điều quan trọng là không để state machine thành một chuỗi `if/else` rời rạc khó kiểm toán.

### Trạng thái hợp lệ và quyền thao tác là hai câu hỏi riêng

Khi nhận request duyệt:

1. **Transition có hợp lệ về nghiệp vụ?** `IN_REVIEW -> APPROVED` có được mô hình cho phép không?
2. **Actor có quyền thực hiện transition này trên đúng object không?** Actor có role `approver` trong tenant của tài liệu, không phải author, không bị thu hồi quyền?

Nếu thiếu một trong hai, server không thực hiện transition. Có thể trả `403` khi actor không đủ quyền và `409` khi trạng thái đối tượng xung đột với yêu cầu, nhưng cần cân nhắc **khả năng tiết lộ trạng thái**: người chưa được quyền xem tài liệu không được nhận thông báo “tài liệu đang ở APPROVED”.

### Không đồng nhất trạng thái với mức hiển thị

`PUBLISHED` thường mô tả trạng thái **đã phát hành** trong một quy trình; nó không tự động có nghĩa **mọi người trên Internet được đọc**. Một tài liệu đã xuất bản vẫn có thể có `visibility=TENANT_ONLY` hoặc `classification=CONFIDENTIAL`. Quyết định đọc cần xét **cả state và chính sách truy cập**, không suy rằng `state === "PUBLISHED"` nghĩa là public.

## 5. Đánh giá resource state theo RBAC, ABAC và object-level

Trong cùng một request, mỗi lớp kiểm soát trả lời câu hỏi khác nhau:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication | Ai đang thực hiện? | Identity đã xác minh trong session/token |
| Tenant authorization | Actor có tư cách đang hoạt động trong tenant đó không? | `membership.tenantId === document.tenantId` |
| RBAC | Role trong tenant có quyền với action không? | `approver` được gọi `document:approve` |
| Object-level | Đối tượng cụ thể này có nằm trong phạm vi quyền không? | Chỉ được xem tài liệu của project được phân công |
| ABAC / resource state | Thuộc tính hiện hành của object có thỏa policy không? | `state=IN_REVIEW`, `locked=false` |
| Transition validation | Chuyển từ state nguồn sang state đích có được phép không? | Chỉ `IN_REVIEW -> APPROVED` |
| Enforcement | Thao tác thực tế có giữ những điều kiện này không? | `UPDATE` kiểm tra `tenantId`, `state`, `version` |

Đối với tài liệu nhạy cảm, có thể thêm **separation of duties (SoD)**: người tạo tài liệu **không được tự phê duyệt**, dù họ có role `approver`. Điều này phụ thuộc một thuộc tính resource như `createdByPrincipalId`. Chính sách tương ứng:

```text
ALLOW document:approve khi:
  subject.tenantId == document.tenantId
  subject.membershipStatus == active
  subject.roles chứa approver
  document.state == IN_REVIEW
  document.createdByPrincipalId != subject.principalId
  document.locked == false
  document.legalHold == false (nếu policy yêu cầu)
Ngược lại: DENY
```

Với những mô hình có yêu cầu nhiều vòng duyệt, `approvals` có thể là quan hệ riêng. Trạng thái `APPROVED` chỉ được đạt khi đủ số lượt duyệt hợp lệ, các lượt duyệt không trùng người và đáp ứng quy tắc tổ chức. Đừng cho client tự gửi `approved=true` thay cho xác nhận của server.

## 6. Tách trường trạng thái khỏi API cập nhật nội dung

Giả sử API cho phép editor sửa tiêu đề:

```http
PATCH /api/tenants/tenant-A/documents/doc-7
Content-Type: application/json

{
  "title": "Quy trình kiểm soát truy cập",
  "state": "APPROVED",
  "tenantId": "tenant-B"
}
```

Nếu code nhận toàn bộ body rồi ghi trực tiếp vào entity (mass assignment), editor có thể tự nâng trạng thái lên `APPROVED` hoặc chuyển đối tượng sang tenant khác. Cách thiết kế an toàn:

- **Update nội dung** chỉ nhận allowlist các trường có thể sửa như `title`, `body`; kiểm tra state hiện tại và quyền trước khi ghi.
- **Transition nghiệp vụ** sử dụng action riêng như `POST /documents/:id/submit` hoặc `POST /documents/:id/approve`; server quyết định state đích theo policy.
- **Tenant và owner** là các thuộc tính được quản lý riêng; không cho phép đổi qua API cập nhật chung nếu thiếu hành động và chính sách chuyên biệt.
- **State đích** không được lấy một cách vô điều kiện từ client; mọi giá trị chuyển tiếp phải được đối chiếu với state nguồn và action đã xác thực.

Việc chia endpoint không phải điều kiện bắt buộc của REST, nhưng **phân tách quyền theo action và allowlist trường** là yêu cầu thiết kế cốt lõi. Nếu API dùng `PATCH` cho cả chuyển trạng thái, hệ thống vẫn phải xác định transition, kiểm tra quyền và bảo vệ cập nhật đồng thời tương đương.

## 7. Ví dụ triển khai phía server: phê duyệt tài liệu

Xét API:

```http
POST /api/tenants/tenant-A/documents/doc-7/approve
Authorization: Bearer <valid-token>
If-Match: "8"
```

Mục tiêu: chỉ principal có role `approver` **đang hoạt động trong đúng tenant**, không phải người tạo tài liệu, mới được chuyển `IN_REVIEW -> APPROVED`. Request cần làm việc với phiên bản tài liệu mà client dự kiến. Mã TypeScript dưới đây mang tính minh họa về giao dịch và điểm thực thi chính sách; API transaction, repository và exception sẽ tùy framework.

```ts
type DocumentState =
  | "DRAFT" | "IN_REVIEW" | "APPROVED" | "PUBLISHED" | "ARCHIVED";

type Principal = {
  id: string;
  tenantId: string;
  role: "viewer" | "editor" | "approver" | "publisher" | "admin";
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  state: DocumentState;
  version: number;
  createdByPrincipalId: string;
  locked: boolean;
};

function canApprove(p: Principal, d: Document): boolean {
  return p.active &&
    p.tenantId === d.tenantId &&
    p.role === "approver" &&
    d.createdByPrincipalId !== p.id &&
    !d.locked &&
    d.state === "IN_REVIEW";
}

async function approveDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req); // 401 nếu chưa xác thực
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const expectedVersion = parseRequiredIfMatch(req.headers["if-match"]);

  const result = await database.transaction(async tx => {
    // Đọc và khóa membership / resource theo thứ tự ổn định.
    // Thông tin role không lấy từ body hoặc header do client gửi.
    const principal = await tx.principals.findActiveForUpdate({
      tenantId, actorId: actor.id
    });
    if (!principal || principal.role !== "approver") {
      throw new ForbiddenError();
    }

    // Truy vấn đúng object và giới hạn tenant trong cùng câu truy vấn.
    const doc = await tx.documents.findByIdForUpdate({
      id: documentId, tenantId
    });
    if (!doc) throw new NotFoundError();

    // Tránh tiết lộ chi tiết object cho người không có quyền.
    if (doc.createdByPrincipalId === principal.id) {
      throw new ForbiddenError();
    }
    if (doc.version !== expectedVersion) {
      throw new PreconditionFailedError(); // 412, theo hợp đồng If-Match
    }
    if (!canApprove(principal, doc)) {
      throw new ConflictError(); // 409, sau khi đã kiểm soát quyền
    }

    // CAS: bắt buộc DB vẫn thấy đúng state/version/tenant.
    const updated = await tx.documents.updateIfCurrent({
      id: documentId,
      tenantId,
      expectedVersion,
      fromState: "IN_REVIEW",
      toState: "APPROVED",
      approvedByPrincipalId: principal.id
    });
    if (!updated) throw new ConflictError();

    // Ghi event/outbox bền vững trong cùng transaction.
    await tx.outbox.insert({
      tenantId,
      resourceId: documentId,
      actorId: actor.id,
      action: "document:approve",
      fromState: "IN_REVIEW",
      toState: "APPROVED",
      newVersion: updated.version
    });

    return { id: updated.id, state: updated.state, version: updated.version };
  });

  // Chỉ trả thành công sau khi transaction đã commit.
  return res.status(200).json(result);
}
```

Điểm chính của ví dụ:

1. **Authentication** xác định `actor`; server tự tra principal/role trong tenant, không tin `role` từ client.
2. **Tenant-bound lookup** ngăn dùng `documentId` của tenant khác.
3. **Object-level/ABAC** kiểm tra tác giả, trạng thái, khóa và quyền chức năng.
4. **Pessimistic locking** hoặc cơ chế tương đương giúp ổn định dữ liệu đọc trong transaction. Cách khóa và mức cô lập phải phù hợp database, cả với việc thu hồi membership đồng thời.
5. **CAS (compare-and-swap)** qua state/version tránh ghi dựa trên dữ liệu cũ; cập nhật thành công phải tăng version.
6. **Outbox trong cùng transaction** bảo đảm event cần xử lý được lưu bền vững cùng thay đổi state, tránh “đã duyệt nhưng không có sự kiện tương ứng”.

Hàm `findActiveForUpdate`, `findByIdForUpdate` và `updateIfCurrent` là **hợp đồng minh họa**, không phải API mặc định của ORM. Khi áp dụng vào thực tế, kiểm tra rằng chúng thực sự khóa/điều kiện hóa các hàng đúng cách và rằng transaction cùng dùng một kết nối cơ sở dữ liệu.

### Cập nhật có điều kiện ngay tại database

Ví dụ câu lệnh PostgreSQL để thể hiện các bất biến chính. Hệ thống thực tế phải sử dụng tham số hóa truy vấn và có thể cần khóa membership trước khi update:

```sql
UPDATE documents AS d
SET state = 'APPROVED',
    approved_by_principal_id = :actor_principal_id,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :tenant_id
  AND d.state = 'IN_REVIEW'
  AND d.version = :expected_version
  AND d.locked = FALSE
  AND d.created_by_principal_id <> :actor_principal_id
  AND EXISTS (
    SELECT 1
    FROM tenant_principals AS p
    WHERE p.id = :actor_principal_id
      AND p.tenant_id = d.tenant_id
      AND p.status = 'active'
      AND p.role = 'approver'
  )
RETURNING d.id, d.tenant_id, d.state, d.version;
```

Câu lệnh trên thể hiện **defense in depth**: database cũng yêu cầu tenant, state, version và role/membership phù hợp ngay tại thời điểm cập nhật. Khi số hàng trả về là `0`, server phải phân biệt lỗi quyền, đối tượng không tồn tại hoặc xung đột theo thứ tự kiểm tra an toàn; **không trả trạng thái chi tiết cho actor chưa có quyền xem**. Nếu việc thu hồi quyền chạy đồng thời, thiết kế transaction cần xác định rõ tính nhất quán mong muốn, mức cô lập và khóa/hàng dữ liệu liên quan; chỉ một `EXISTS` trong câu SQL không tự bảo đảm mọi quy tắc thu hồi tức thời.

## 8. Vì sao TOCTOU đặc biệt nguy hiểm với resource state?

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi hệ thống kiểm tra ở thời điểm `t1` nhưng thực thi ở `t2` trong khi dữ liệu có thể đổi.

Ví dụ hai request:

```text
Tại t1:
  Request A đọc document.state = DRAFT.
  Policy cho phép editor cập nhật.

Tại t2:
  Request B chuyển document.state = IN_REVIEW.

Tại t3:
  Request A UPDATE documents SET body = ... WHERE id = doc-7;
  => Nội dung bản đang chờ duyệt bị sửa ngoài quy trình.
```

Khi câu lệnh UPDATE chỉ ràng buộc `id`, quyết định authorization dựa trên `state=DRAFT` đã **hết hiệu lực**. Những kỹ thuật thường dùng:

| Kỹ thuật | Cách bảo vệ | Lưu ý |
| --- | --- | --- |
| **Conditional update** | `UPDATE ... WHERE id=? AND tenant_id=? AND state='DRAFT'` | Đảm bảo trạng thái vẫn đúng khi ghi; kiểm tra số hàng tác động |
| **Optimistic locking** | `WHERE version=?` và tăng `version` | Phát hiện cập nhật đồng thời, phù hợp nhiều trường hợp API |
| **Transaction + row lock** | Khóa tài nguyên khi đọc/kiểm tra rồi ghi trong cùng transaction | Cần khóa theo thứ tự nhất quán, kiểm soát deadlock và hiệu năng |
| **Database constraint / trigger** | Giữ các bất biến cấp dữ liệu khi cần | Không thể thay thế toàn bộ chính sách actor/tenant nếu DB không có context tin cậy |
| **Idempotency key** | Ngăn retry tạo tác dụng phụ trùng | Không thay thế kiểm tra state và quyền hiện tại |

Với yêu cầu HTTP có precondition như `If-Match`, có thể trả `412 Precondition Failed` khi ETag/version client cung cấp không còn khớp. Nếu không dùng precondition và transition không còn hợp lệ, `409 Conflict` thường phù hợp. Tuy nhiên, **lỗi mã nào không quan trọng bằng việc không ghi sai và không làm lộ thông tin ngoài quyền**.

## 9. Trạng thái trong các API đọc, danh sách và xuất dữ liệu

Authorization theo state không chỉ dành cho cập nhật. Một policy đọc có thể quy định:

- **Bản nháp:** chỉ owner và nhóm biên tập được xem.
- **Đang duyệt:** owner, reviewer, approver được xem trong phạm vi tenant.
- **Đã xuất bản:** các member trong tenant được phép xem theo visibility và classification.
- **Đã lưu trữ:** có thể chỉ auditor/admin đọc, không được chỉnh sửa.
- **Đã xóa mềm:** API thông thường không được liệt kê; chỉ người có quyền phục hồi/kiểm toán phù hợp có thể xem.

Ví dụ truy vấn danh sách dành cho member được phép xem tài liệu đã xuất bản trong tenant:

```sql
SELECT id, title, published_at
FROM documents
WHERE tenant_id = :tenant_id
  AND state = 'PUBLISHED'
  AND visibility = 'TENANT'
  AND deleted_at IS NULL
ORDER BY published_at DESC
LIMIT :page_size;
```

Đây chỉ là **một phần của policy đọc**. Server trước đó phải xác minh người gọi có quyền trong tenant; truy vấn có thể cần lọc thêm classification, ACL, nhóm hoặc project. `visibility = 'TENANT'` không cho phép bỏ qua kiểm tra membership. Với pagination, count, search, export và cache, các điều kiện **tenant + state + quyền đối tượng** phải nhất quán. Nếu danh sách lọc đúng nhưng API `count` đếm cả tài liệu private/archived, thông tin vẫn có thể rò rỉ.

### Ẩn trạng thái tài nguyên khi bị từ chối

Một actor không có quyền trên `doc-7` không nên biết từ thông báo API rằng đối tượng đó “đang chờ duyệt bởi giám đốc”. Khi không được phép biết sự tồn tại, server có thể trả `404` thay vì `403` theo chính sách. Trường hợp user đã có quyền xem nhưng không được thực hiện transition, server có thể trả `403` hoặc `409` với thông tin đủ để client sửa workflow.

Thiết kế mã lỗi phải tính đến **threat model và quy tắc tiết lộ metadata**, không chỉ bảng trạng thái HTTP.

## 10. State machine không tự bảo đảm an toàn dữ liệu

Một số ví dụ dễ nhầm:

**Trạng thái tài liệu được chuyển đúng nhưng quyền sai.** Service có thể cho bất kỳ user nào gọi `POST /approve` từ `IN_REVIEW` sang `APPROVED`. State machine hợp lệ, nhưng thiếu kiểm tra role, owner và tenant: vẫn là Broken Function Level Authorization.

**Role đúng nhưng tài nguyên sai.** Reviewer có quyền trong tenant A gọi duyệt tài liệu tenant B. Nếu code lấy tài liệu bằng ID trước, bỏ qua `tenantId`, đó là Broken Object Level Authorization (BOLA/IDOR) hoặc lỗi vượt tenant.

**Đọc state từ client.** API nhận `currentState=DRAFT` từ body rồi cho sửa, trong khi DB là `PUBLISHED`. Client có thể sửa trường đầu vào; nguồn sự thật phải là dữ liệu server.

**Cấp quyền theo state cũ trong cache.** Policy cache hoặc object cache tiếp tục coi tài liệu là `DRAFT` sau khi đã duyệt; editor vẫn được sửa. Cache cần có chiến lược version/invalidation và thời hạn phù hợp rủi ro. Với thao tác nhạy cảm, tái kiểm tra state ngay lúc ghi.

**Bỏ qua state khi xử lý nền.** Worker tiêu thụ message `publish(documentId)` sau vài phút, lúc đó tài liệu đã bị thu hồi hoặc khóa. Job phải tái xác minh các điều kiện cần thiết, hoặc dùng cơ chế ủy quyền có thời hạn và state/version đã được ràng buộc chặt, tùy thiết kế.

**Sửa state bằng câu lệnh admin không kiểm soát.** Endpoint nội bộ, console hoặc migration có thể bypass mọi policy. Các thao tác ngoại lệ cần quyền riêng, lý do, audit và quy trình kiểm soát tương ứng, không coi `admin` là quyền chuyển trạng thái tùy ý.

## 11. Các tình huống trạng thái phức tạp

### Soft delete, restore và legal hold

`SOFT_DELETED` thường là một trạng thái hoặc cờ cho biết tài nguyên không còn xuất hiện trong truy cập thông thường nhưng bản ghi vẫn tồn tại. Quyền xóa và phục hồi là **hai action khác nhau**. Nếu tài nguyên bị `legalHold=true` vì yêu cầu pháp lý, policy có thể từ chối xóa ngay cả khi actor có role `admin`. Khi phục hồi, không mặc định khôi phục mọi quyền chia sẻ cũ nếu chúng đã bị thu hồi.

### Versioning và bất biến sau khi xuất bản

Với tài liệu đã phát hành, sửa trực tiếp cùng bản ghi có thể phá vỡ tính toàn vẹn hoặc audit. Thiết kế thường tạo **version mới ở DRAFT**, giữ bản `PUBLISHED` bất biến; policy cần gắn quyền và trạng thái với **đúng version**. Một tài liệu logic có nhiều phiên bản có thể có trạng thái khác nhau; không sử dụng trạng thái của version mới để cấp quyền sửa phiên bản đã xuất bản.

### Chuyển trạng thái có điều kiện thời gian

Ví dụ một chiến dịch chỉ được `activate` sau `effectiveAt`, hoặc một phiếu duyệt hết hạn sau `expiresAt`. Đây là **ABAC dựa vào context/time cùng resource state**. Phải dùng đồng hồ server hoặc nguồn thời gian tin cậy phù hợp, xem xét múi giờ, độ lệch đồng hồ và xử lý sự kiện trễ. Không tin `now` do client tự gửi.

### Ràng buộc với tài nguyên cha

Một task có `state=READY` nhưng project cha đã `ARCHIVED` thì thao tác sửa có thể vẫn bị cấm. Policy cần xem xét cả tài nguyên liên quan:

```text
ALLOW task:update khi:
  task.tenantId == project.tenantId
  task.projectId == project.id
  project.state == ACTIVE
  task.state IN {TODO, IN_PROGRESS}
  actor có quyền update task trong project
```

Khi cập nhật, cần kiểm tra quan hệ và trạng thái của project/task theo cùng yêu cầu nhất quán. Không đủ nếu client gửi một `projectId` hợp lệ nhưng task thực tế thuộc project khác.

### Phê duyệt nhiều người và tách biệt nhiệm vụ

Nếu quy định “hai người độc lập phải duyệt”, việc đếm hai request approve từ cùng principal không đáp ứng điều kiện. Cần lưu approval record gắn với actor, tenant, resource version và trạng thái phê duyệt. Ghi nhận trùng nên được chặn bằng khóa duy nhất phù hợp. Chuyển `IN_REVIEW -> APPROVED` chỉ xảy ra khi đạt ngưỡng phê duyệt đúng đối tượng và đúng phiên bản; nếu nội dung thay đổi, các approval trước đó có thể cần bị vô hiệu.

## 12. Kiểm toán thay đổi trạng thái

Mỗi transition quan trọng nên có sự kiện lưu dấu: ai thực hiện, theo tư cách nào trong tenant, action gì, đối tượng và phiên bản nào, state trước/sau là gì, kết quả và lý do tương ứng.

```json
{
  "eventType": "resource_state_transition",
  "tenantId": "tenant-A",
  "actorId": "user-17",
  "tenantPrincipalId": "principal-A-17",
  "action": "document:approve",
  "resourceType": "document",
  "resourceId": "doc-7",
  "fromState": "IN_REVIEW",
  "toState": "APPROVED",
  "previousVersion": 8,
  "newVersion": 9,
  "decision": "PERMIT",
  "correlationId": "request-523"
}
```

Audit nên được ghi theo yêu cầu tuân thủ và tính nhất quán thực tế: cùng transaction, outbox bền vững hoặc cơ chế đáng tin cậy tương đương. Với đường từ chối, có thể ghi `DENY`, reason code và điều kiện thất bại ở mức kiểm soát. Không đưa token, secret hoặc nội dung nhạy cảm vào log. **Audit chỉ giúp truy vết**, không thay thế enforcement.

### Nghĩa vụ đi kèm quyết định

Policy có thể trả `PERMIT` với obligation bắt buộc, ví dụ “ghi audit trước khi chấp nhận approve” hoặc “gắn watermark trước khi phát hành”. Nếu obligation bắt buộc thất bại, PEP phải xử lý theo hợp đồng an toàn, có thể rollback hoặc không phát tài nguyên. Không được chỉ đổi `state=PUBLISHED` rồi bỏ qua thao tác bảo vệ được yêu cầu.

## 13. Ma trận kiểm thử authorization theo trạng thái

Chuẩn bị dữ liệu minh họa:

- Tenant A có Lan (editor, owner), Minh (approver, khác owner), Hòa (publisher) và Nam (viewer).
- Tenant B có tài liệu `B-1` và principal độc lập; Lan không có membership tenant B.
- Tại tenant A có tài liệu `A-1` ban đầu ở `DRAFT`, có `version=4` và `locked=false`.

| Ca kiểm thử | Điều kiện hoặc thao tác | Kỳ vọng |
| --- | --- | --- |
| Cập nhật hợp lệ | Lan sửa `A-1` khi `DRAFT`, đúng version | Cập nhật thành công, version tăng |
| Role không đủ | Nam gọi `document:update` trên `A-1` | `DENY`; nội dung không đổi |
| Sai state | Lan sửa khi `A-1` đã `IN_REVIEW` | Không cho sửa trực tiếp |
| Submit hợp lệ | Lan submit `DRAFT -> IN_REVIEW` | Transition thành công, audit phù hợp |
| Tự phê duyệt | Lan có thêm role approver nhưng là author | `DENY` nếu chính sách SoD yêu cầu |
| Approve hợp lệ | Minh duyệt `IN_REVIEW -> APPROVED` | Chuyển đúng một lần, version tăng |
| Approve lần hai | Gọi lại approve khi đã `APPROVED` | Không tạo transition lặp hoặc side effect trùng |
| Publish sớm | Hòa publish tài liệu còn `DRAFT` | Từ chối do state không hợp lệ |
| Publish đúng | Hòa publish tài liệu `APPROVED` | `PUBLISHED`, thực hiện nghĩa vụ phát hành |
| Cross-tenant | Lan dùng ID tài liệu B với URL tenant A | Không lộ/sửa tài liệu B |
| Client giả state | Gửi body `state=DRAFT` khi DB đang `PUBLISHED` | Server dùng state DB, từ chối sửa |
| Mass assignment | PATCH gửi `state=APPROVED`, `tenantId=B` | Không thay đổi state/tenant trái phép |
| Version conflict | Hai request cùng expectedVersion | Chỉ một ghi thành công; request còn lại conflict/precondition |
| Lock/legal hold | Approver/admin thao tác khi `locked=true` hoặc `legalHold=true` | Bị chặn theo policy |
| Revoke membership | Thu hồi quyền trước thao tác ghi | Không thực thi theo yêu cầu hiệu lực quyền |
| List/export/count | Viewer truy vấn tenant A | Chỉ trả dữ liệu và số liệu ở state/phạm vi được phép |
| Cache stale | State đổi nhưng cache vẫn là DRAFT | Không dùng state cache cũ để cho phép ghi |
| Background worker | Job publish chạy sau khi resource bị archive/khóa | Tái đánh giá, không phát hành trái policy |
| Audit/outbox lỗi | Ghi state thành công một phần rồi outbox thất bại | Rollback hoặc cơ chế nhất quán theo hợp đồng |

### Kiểm thử race condition

Một bài kiểm thử tích hợp có ý nghĩa:

1. Hai request đọc cùng tài liệu ở `DRAFT` và `version=4`.
2. Request thứ nhất thực thi `submit`, chuyển sang `IN_REVIEW` và tăng version lên `5`.
3. Request thứ hai thử `update body` với điều kiện `state=DRAFT`, `version=4`.
4. **Kỳ vọng:** request thứ hai không cập nhật thành công và dữ liệu đang chờ duyệt không bị sửa. Kiểm cả response, state và version trong DB.

Nên kiểm thử thêm việc **thu hồi membership** và **thay đổi project cha** đồng thời với thao tác ghi. Nếu quyền bị thu hồi trong lúc transaction đang chạy, hệ thống cần định nghĩa rõ ở thời điểm nào quyền được coi là hiệu lực; bài kiểm thử phải bám theo hợp đồng đó.

### Kiểm thử thuộc tính thay vì chỉ kiểm tra endpoint

Với mỗi transition, kết hợp các nhóm giá trị:

```text
subject role: editor | approver | publisher | viewer
tenant: same | different | no membership
resource state: DRAFT | IN_REVIEW | APPROVED | PUBLISHED | ARCHIVED
ownership: owner | other | delegated
flags: locked | unlocked | legalHold
version: current | stale
```

Không nhất thiết chạy toàn bộ tích Descartes nếu quá lớn; chọn những ca biên có khả năng lộ lỗ hổng và dùng property-based tests khi phù hợp. Luôn có ít nhất một ca `ALLOW` và các ca `DENY` cho từng điều kiện bắt buộc.

## 14. Checklist khi thiết kế policy dựa trên resource state

- State của resource được **server** lưu và lấy từ nguồn tin cậy nào? Client có thể tự sửa state hoặc tenant không?
- Mỗi action có danh sách **state nguồn/đích** rõ ràng không? State machine có xử lý trạng thái không xác định theo hướng từ chối không?
- Policy kết hợp đủ **subject, action, resource, context**, role trong tenant, quyền object, owner và các thuộc tính liên quan chưa?
- Quy tắc SoD, legal hold, classification, resource cha và phiên bản tài liệu đã được xét ở đúng điểm thực thi chưa?
- Endpoint cập nhật nội dung đã dùng allowlist trường và phân quyền riêng cho transition chưa?
- Câu lệnh ghi có kiểm tra **tenant + resource ID + state hiện hành + version** và các ràng buộc cần thiết khác không?
- Transaction và khóa có ngăn race condition, bao gồm thay đổi quyền và state đồng thời không?
- API list, search, count, export, cache và background worker có áp dụng policy state nhất quán không?
- Audit/outbox có lưu actor, tenant, action, state trước/sau, version và kết quả theo cam kết không?
- Bộ kiểm thử đã xác minh **không có side effect** khi từ chối, state cũ, ID sai tenant, role thiếu hoặc ghi đồng thời chưa?

## Tổng kết

**Resource state** là một thuộc tính quan trọng của tài nguyên, làm thay đổi điều kiện cấp quyền theo **thời điểm và vòng đời nghiệp vụ**. Một actor có role phù hợp có thể được phép sửa `DRAFT` nhưng không được sửa `APPROVED`; một transition có state hợp lệ vẫn phải kiểm tra role, tenant, owner và quyền trên đúng đối tượng. Muốn triển khai an toàn, hãy mô hình hóa state machine rõ ràng, quyết định quyền ở server, dùng trạng thái thực tế của database, thực thi cập nhật có điều kiện với state/version trong transaction thích hợp, rồi kiểm chứng kết quả cùng audit. Nhờ đó, các quy tắc RBAC, ABAC và object-level authorization vẫn được tôn trọng ngay cả khi tài nguyên thay đổi trong lúc nhiều request đang chạy.
