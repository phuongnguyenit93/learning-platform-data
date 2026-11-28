# Explicit allow — Chỉ cấp quyền khi có quy tắc cho phép tường minh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **explicit allow** trong nguyên tắc **deny by default**: chỉ cấp quyền khi có căn cứ cho phép rõ ràng, áp dụng được và đã đánh giá thành công.
2. Phân biệt “không tìm thấy lý do từ chối” với “đã có quyết định Permit”; phân biệt **Permit**, **Deny**, **NotApplicable** và **Indeterminate**.
3. Viết quy tắc cho phép tường minh theo **subject, action, resource, context**; kết hợp RBAC, ABAC, quyền cấp đối tượng và tenant.
4. Áp dụng explicit allow tại server trên API chi tiết, danh sách, thao tác ghi, tệp và tác vụ nền; bảo vệ cả trường hợp chính sách, dữ liệu hoặc dịch vụ đánh giá bị lỗi.
5. Xây dựng audit và bộ kiểm thử để chứng minh chỉ những trường hợp nằm trong phạm vi được cấp quyền mới được thực thi.

## 1. Explicit allow là gì?

**Explicit allow** là nguyên tắc cấp quyền: một hành động chỉ được phép khi có **quy tắc cho phép xác định rõ** áp dụng cho yêu cầu cụ thể, mọi điều kiện bắt buộc đều được thỏa mãn, và hệ thống đã nhận được **quyết định Permit cuối cùng đáng tin cậy**. Nếu không có căn cứ cho phép, kết quả an toàn là **không thực thi**.

Xét ứng dụng quản lý tài liệu của nhiều doanh nghiệp:

- **Subject:** Minh đã xác thực, có membership `active` với vai trò `editor` tại tenant `T-A`.
- **Action:** `document.update`.
- **Resource:** tài liệu `D-42` thuộc `T-A`, `ownerId` là Minh.
- **Context:** tài liệu ở trạng thái `draft`, phiên đáp ứng xác thực bổ sung nếu quy trình yêu cầu.

Một quy tắc explicit allow có thể phát biểu:

> **Cho phép** `document.update` **nếu và chỉ nếu** chủ thể là editor active của tenant chứa tài liệu, đồng thời là owner hiện tại và tài liệu đang ở trạng thái draft.

Nếu Minh thỏa mãn toàn bộ điều kiện trên, PDP có thể trả `Permit`. Nếu thiếu role, khác tenant, không phải owner hoặc tài liệu đã được duyệt thì **không có Permit theo quy tắc này**. Server không được cho qua chỉ vì Minh đăng nhập thành công.

### Explicit allow không có nghĩa là liệt kê từng user

“Tường minh” nói tới **quy tắc cấp quyền có thể xác định và kiểm chứng**, không bắt buộc phải ghi danh sách từng người dùng. Các dạng sau đều có thể là explicit allow:

| Cách thể hiện | Quy tắc cho phép tường minh |
| --- | --- |
| **RBAC** | Người có role `invoice_approver` tại tenant tương ứng được thực hiện `invoice.approve` theo các điều kiện nghiệp vụ |
| **ABAC** | Người đủ quyền chỉ sửa tài liệu khi `status = draft` và `classification` cho phép |
| **Quyền cấp đối tượng** | Subject có quan hệ `owner` hoặc quan hệ chia sẻ `editor` đối với chính resource |
| **Tenant isolation** | Subject phải có membership active trong **tenant thực của resource** |
| **ReBAC** | Người thuộc nhóm có quan hệ `project_editor` với project chứa tài liệu được sửa tài liệu theo policy |
| **Capability có kiểm soát** | Bearer sở hữu capability token hợp lệ, có scope, audience và thời hạn rõ ràng, được policy chấp nhận cho một hành động cụ thể |

Điểm chung là **căn cứ cho phép phải được kiểm tra bằng nguồn tin cậy**. Một role name, tenant ID hoặc `ownerId` do client tự khai không phải bằng chứng quyền.

## 2. Vì sao explicit allow đi cùng deny by default?

Không phải mọi hành động hợp lệ đều được thiết kế sẵn từ đầu. Khi thêm endpoint, loại tài nguyên, action hoặc tenant mới, hệ thống có thể chưa có chính sách tương ứng. Nếu mặc định cho phép khi không tìm thấy lệnh cấm, chức năng mới vô tình mở quyền rộng.

Hai cách tư duy:

~~~text
Không an toàn:
    Nếu KHÔNG tìm thấy rule Deny => Allow.
    => Endpoint chưa có policy cũng được truy cập.

An toàn:
    Chỉ khi có Permit cuối cùng hợp lệ => Cho phép thực thi.
    Mọi trường hợp còn lại => Không thực thi.
~~~

Ví dụ role `editor` được phép sửa `document`. Nhóm phát triển bổ sung `POST /documents/:id/transfer-ownership` nhưng chưa định nghĩa `document.transferOwnership`. Nếu hệ thống chỉ kiểm tra “không bị cấm”, editor có thể chiếm quyền sở hữu tài liệu. Với explicit allow, action mới chưa có policy sẽ **không được phép** cho tới khi người quản trị chính sách định nghĩa quyền rõ ràng.

**Không có Deny tường minh không đồng nghĩa có Allow tường minh.** Đây là khác biệt quan trọng nhất của bài học.

### Quyết định chính sách và hành vi tại điểm thực thi

Một số policy engine hỗ trợ bốn effect:

| Kết quả của PDP | Ý nghĩa | Cách PEP xử lý |
| --- | --- | --- |
| **Permit** | Quy tắc áp dụng cho phép và quyết định cuối cùng đã được xác định | Có thể thực thi sau khi đáp ứng nghĩa vụ bắt buộc |
| **Deny** | Policy áp dụng từ chối yêu cầu | Không thực thi |
| **NotApplicable** | Không có chính sách nào áp dụng cho yêu cầu ở phạm vi đang xét | Không thực thi nếu không có Permit cuối cùng từ bước kết hợp chính sách |
| **Indeterminate** | Không thể đánh giá đáng tin cậy vì lỗi, thiếu thuộc tính bắt buộc hoặc sự cố dependency | Fail closed: không thực thi và ghi nhận lỗi |

Không phải hệ thống nào cũng dùng đủ bốn tên trên. Một ứng dụng đơn giản có thể trả `true/false`; miễn là **`true` chỉ xuất hiện khi toàn bộ điều kiện của policy cho phép được xác minh** và mọi trường hợp còn lại đều bị chặn.

Lưu ý: `NotApplicable` từ **một rule** không phải lúc nào cũng là quyết định cuối. Nếu nhiều policy được kết hợp, PDP cần xử lý thuật toán kết hợp rồi gửi **effect cuối cùng** cho PEP. PEP không được “thấy một rule Permit là chạy ngay” khi các ràng buộc khác còn phải xét.

## 3. Từ mô hình yêu cầu đến quy tắc cho phép

Để viết explicit allow đúng, hãy trả lời bốn nhóm câu hỏi.

| Thành phần | Điều cần làm rõ | Dữ liệu đáng tin cậy |
| --- | --- | --- |
| **Subject** | Người gọi là ai? Role/membership/ủy quyền nào hiện còn hiệu lực? | Danh tính từ authentication, cơ sở dữ liệu membership, quan hệ delegation đã xác minh |
| **Action** | Chính xác là đọc, sửa, chia sẻ, xóa hay chuyển quyền? | Mã action do server ánh xạ từ command/route |
| **Resource** | ID, owner, tenant, project cha và classification của đối tượng đích là gì? | Bản ghi và quan hệ được resolve từ database |
| **Context** | Trạng thái, thời hạn, hạn mức, step-up hoặc điều kiện kinh doanh nào áp dụng? | Thuộc tính xác minh tại server, đồng hồ/hạn mức/quy trình có thẩm quyền |

Một policy được viết rõ còn cần mô tả:

1. **Phạm vi áp dụng:** đúng loại resource và action; tránh một rule wildcard vô tình mở quá rộng.
2. **Điều kiện Permit:** tổ hợp role, quan hệ, tenant, thuộc tính và trạng thái phải đúng.
3. **Quy tắc cấm ưu tiên:** các lệnh cấm do nghiệp vụ đặt ra, ví dụ tài liệu thuộc tenant khác hoặc đã khóa.
4. **Nghĩa vụ bắt buộc (obligations):** che trường nhạy cảm, ghi audit bắt buộc hoặc thực hiện xác thực bổ sung trước khi trả dữ liệu.
5. **Mặc định khi thiếu rule/dữ liệu:** không cho phép và ghi lại lý do phù hợp.
6. **Trách nhiệm thực thi:** nơi PEP phải đánh giá và chặn action, gồm cả các đường truy cập phụ.

### Mã action phải phản ánh nghiệp vụ

HTTP method không thay thế tên action:

| Endpoint | Action đúng | Rủi ro nếu dùng quyền chung |
| --- | --- | --- |
| `GET /documents/:id` | `document.read` | Người được xem metadata có thể đọc toàn bộ nội dung |
| `PATCH /documents/:id` | `document.update` | Người được sửa ghi chú có thể sửa owner/status |
| `POST /documents/:id/share` | `document.share` | Người được sửa nội dung có thể cấp quyền cho người khác |
| `POST /documents/:id/transfer` | `document.transferOwnership` | Editor tự chuyển owner cho chính mình |
| `GET /documents/:id/attachments/:fileId` | `attachment.download` | Quyền đọc tài liệu bị hiểu là quyền tải mọi tệp |
| `POST /reports/export` | `report.export` | Quyền xem trang danh sách bị dùng để tải toàn bộ dữ liệu |

Không suy ra rằng mọi `PATCH` đều cần chung một permission. Khi action tạo thêm quyền hoặc thay đổi trạng thái nhạy cảm, phải có quy tắc allow riêng.

## 4. Explicit allow trong hệ thống nhiều tenant

Giả sử app có `T-A` và `T-B`. Minh là editor tại `T-A`, Hoa là editor tại `T-B`. Tài liệu `D-A` thuộc Minh trong `T-A`; `D-B` thuộc Hoa trong `T-B`.

Quy tắc `document.update` có thể là:

~~~text
PERMIT nếu:
  subject đã xác thực
  AND membership(subject, resource.tenantId) active
  AND role tại tenant đó = editor
  AND subject.id = resource.ownerId
  AND resource.status = draft
  AND action = document.update

MỌI TRƯỜNG HỢP KHÁC: không có Permit.
~~~

Nếu Minh đổi URL từ `/documents/D-A` sang `/documents/D-B`, role editor ở tenant `T-A` không được dùng để sửa `D-B`. Server phải lấy `D-B.tenantId` từ resource thật, tra membership của Minh **tại tenant `T-B`**, kiểm tra owner và trạng thái. Không tin `tenantId` trong URL hoặc body là bằng chứng của tenant được phép.

### Phân biệt role, owner và tenant

- **RBAC:** `editor` chỉ cho phép loại hành động nào.
- **Quyền cấp đối tượng:** với action đó, người dùng được phép tác động lên **tài liệu cụ thể nào**.
- **ABAC:** trạng thái `draft`, phân loại `restricted` hoặc điều kiện xác thực bổ sung có cho phép hành động tại thời điểm này không.
- **Tenant isolation:** resource và membership có cùng biên tổ chức hợp lệ không.

Một **Permit hợp lệ** cho `document.read` chưa tạo Permit cho `document.update`; Permit trên `D-A` cũng không cấp quyền trên `D-B`. Các chiều này phải được kiểm tra cùng nhau.

## 5. Explicit allow, explicit deny và cách kết hợp policy

Một số hệ thống có cả **allow rule** và **deny rule**. Ví dụ:

- `R1`: editor active được cập nhật tài liệu thuộc tenant.
- `R2`: người dùng không được sửa tài liệu đã `approved`.
- `R3`: không được truy cập tài liệu khác tenant.

Với request sửa tài liệu đã approved, `R1` có thể cho Permit theo role trong khi `R2` trả Deny. Quyết định cuối cùng phụ thuộc **policy combining algorithm**:

| Thuật toán phổ biến | Ý nghĩa giản lược | Điều cần kiểm soát |
| --- | --- | --- |
| **Deny-overrides** | Deny áp dụng có ưu tiên trước Permit áp dụng (theo ngữ nghĩa engine) | Rule cấm tenant/trạng thái có thể ngăn allow quá rộng |
| **Permit-overrides** | Một Permit áp dụng có thể ưu tiên trước Deny | Nguy hiểm nếu allow rộng vô tình vượt rule bảo vệ |
| **First-applicable** | Rule phù hợp đầu tiên quyết định | Thứ tự policy trở thành một phần của bảo mật |
| **Only-one-applicable** | Chỉ một policy được áp dụng, nếu nhiều policy cùng áp dụng có thể thành lỗi | Cần phạm vi rule không chồng lấn ngoài dự kiến |

Các engine có quy tắc riêng về `Indeterminate` và kết hợp policy. Vì vậy, phải hiểu chính xác ngữ nghĩa của engine đang dùng; không suy diễn rằng mọi engine xử lý lỗi giống nhau.

Một thiết kế dễ kiểm tra cho policy nhỏ là **một quy tắc allow duy nhất với tất cả điều kiện bắt buộc**, rồi mặc định từ chối. Khi cần tách nhiều policy, phải xác định rõ cách kết hợp và kiểm thử những trường hợp có rule vừa Permit vừa Deny.

### Explicit allow không hợp thức hóa việc bỏ qua Deny

Không nên viết:

~~~ts
// Sai: policy cấp role đã Permit nên bỏ qua chính sách tenant/owner.
if (rbacDecision.effect === "Permit") {
  return updateAnyDocument(documentId);
}
~~~

Với mô hình kết hợp nhiều lớp, phải đợi **quyết định cuối cùng** và kiểm tra đủ tất cả điều kiện cần thiết. `Permit` riêng của RBAC chỉ chứng minh một phần điều kiện.

## 6. Cài đặt server-side với TypeScript

Chúng ta dùng ứng dụng tài liệu với ba hành động:

- `document.read`: thành viên active được đọc tài liệu `normal` thuộc tenant của mình; tài liệu `restricted` chỉ owner được đọc.
- `document.update`: editor active được sửa tài liệu **do chính mình sở hữu** khi `draft`.
- `document.share`: editor active là owner được chia sẻ tài liệu `draft` **sau khi đáp ứng step-up**; người nhận và mức quyền còn phải được kiểm tra bởi policy chia sẻ riêng tại lúc thực thi.

Không định nghĩa các hành động khác trong bài mẫu. Vì vậy, chúng **không được Permit**.

### Hàm quyết định: chỉ allow trên nhánh tường minh

~~~ts
type Action = "document.read" | "document.update" | "document.share";

type Subject = {
  id: string;
  authenticated: boolean;
};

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
  classification: "normal" | "restricted";
  status: "draft" | "approved" | "archived";
};

type Context = {
  stepUpSatisfied: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reason: string };

type RequestForDecision = {
  subject: Subject;
  action: string; // Chuỗi chưa biết từ input phải được validate.
  resource: Document;
  membership: Membership | null;
  context: Context;
};

function decide(input: RequestForDecision): Decision {
  const { subject, action, resource, membership, context } = input;
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== subject.id ||
      membership.status !== "active" ||
      membership.tenantId !== resource.tenantId) {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  // Allow rule 1: read thường trong tenant, restricted chỉ owner.
  if (action === "document.read") {
    if (resource.classification === "normal" ||
        resource.ownerId === subject.id) {
      return { effect: "Permit", ruleId: "document.read.v1" };
    }
    return deny("READ_NOT_ALLOWED");
  }

  // Allow rule 2: editor sửa tài liệu draft do mình sở hữu.
  if (action === "document.update" &&
      membership.role === "editor" &&
      resource.ownerId === subject.id &&
      resource.status === "draft") {
    return { effect: "Permit", ruleId: "document.update.v1" };
  }

  // Allow rule 3: editor/owner chia sẻ draft với step-up hợp lệ.
  if (action === "document.share" &&
      membership.role === "editor" &&
      resource.ownerId === subject.id &&
      resource.status === "draft" &&
      context.stepUpSatisfied) {
    return { effect: "Permit", ruleId: "document.share.v1" };
  }

  // Không có allow rule thỏa => Deny.
  return deny("NO_EXPLICIT_ALLOW");
}
~~~

Trong mã mẫu, `admin` **không tự động** vượt mọi điều kiện: nếu nghiệp vụ muốn admin thực hiện một action, phải thêm rule rõ ràng có giới hạn tenant/action/resource và kiểm thử. Đây là lợi ích của explicit allow khi thay đổi vai trò hay chức năng.

**Ranh giới của ví dụ:** hàm chỉ mô tả policy trên các action đã đặt ra. Đối với `document.share`, quyền của người nhận (membership/tenant) và scope chia sẻ phải được xác minh bằng policy và handler riêng; không được hiểu một Permit chia sẻ là quyền cấp mọi role cho bất kỳ ai. Các kiểu trong TypeScript không ngăn dữ liệu runtime sai kiểu: thuộc tính nạp từ cơ sở dữ liệu hay request phải được validate.

### Điểm thực thi tại API

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // Các hàm requireAuthenticatedSubject, repository và response là minh họa.
  const actor = await requireAuthenticatedSubject(request);
  const document = await repository.findDocumentById(documentId);
  if (!document) return notFound();

  // Tra theo tenant của resource thật, không lấy tenantId từ body.
  const membership = await repository.findMembership(
    actor.id, document.tenantId
  );

  const decision = decide({
    subject: { id: actor.id, authenticated: true },
    action: "document.update", // Server ánh xạ action chuẩn.
    resource: document,
    membership,
    context: { stepUpSatisfied: false }
  });

  await auditDecision({
    actorId: actor.id,
    tenantId: document.tenantId,
    resourceId: document.id,
    action: "document.update",
    effect: decision.effect
  });
  if (decision.effect !== "Permit") return forbidden();

  // Allowlist trường, tránh client gán ownerId/tenantId/status.
  const changes = validateEditableFields(request);
  const result = await repository.updateOwnedDraftConditionally({
    documentId: document.id,
    verifiedTenantId: document.tenantId,
    expectedOwnerId: actor.id,
    expectedVersion: document.version,
    changes
  });

  if (!result) return conflictOrNotFound();
  return ok(toAuthorizedDocumentView(result));
}
~~~

Trong ứng dụng thật, cần bảo đảm việc tải resource/membership và đánh giá quyền xử lý lỗi theo hướng **fail closed**: exception hay timeout không được tự động trả Permit. Nếu bước audit là nghĩa vụ bắt buộc, phải có cơ chế ghi audit phù hợp và không tiếp tục action nhạy cảm khi nghĩa vụ không thực hiện được.

### Kiểm tra khi ghi để chống TOCTOU

Một quyết định Permit ở thời điểm kiểm tra có thể trở nên không hợp lệ trước khi cập nhật do owner, trạng thái hoặc membership thay đổi. Vì vậy, ngoài policy, lệnh ghi cần **điều kiện bảo vệ**:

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

Đây là ví dụ SQL cho chính sách `document.update`; bảng/cột thực tế phụ thuộc dự án. Nếu có 0 hàng được cập nhật, thao tác không hoàn tất và **không** được trả thành công. Để xử lý thu hồi membership đồng thời hoặc các điều kiện nằm ngoài database, cần thiết kế isolation/transaction/version hoặc cơ chế đồng bộ phù hợp. `UPDATE ... WHERE` không tự giải quyết mọi race condition của hệ phân tán.

## 7. Áp dụng explicit allow cho từng loại luồng

### 7.1. Đọc một đối tượng

Đối với `GET /documents/:id`, không kiểm tra mỗi “đã đăng nhập”. Server phải tra tài liệu và áp policy `document.read` cho chính đối tượng đó. Nếu policy không cho đọc, trả phản hồi an toàn (có thể `403` hoặc `404` theo yêu cầu chống lộ sự tồn tại) và **không gửi nội dung tài liệu**.

### 7.2. Danh sách, tìm kiếm và thống kê

Một danh sách là một **tập resource**. Chỉ được trả các phần tử phù hợp explicit allow cho hành động đọc. Không lấy toàn bộ rồi lọc ở trình duyệt hoặc sau phân trang, vì có thể lộ nội dung, số lượng hay chỉ mục.

Ví dụ phiên bản đơn giản của rule đọc:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_subject_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND (d.classification = 'normal'
       OR d.owner_id = :authenticated_subject_id)
ORDER BY d.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

Truy vấn này minh họa chính sách **đọc** cho resource đơn giản; khi thêm chia sẻ, trường nhạy cảm, project scope hoặc quy tắc khác, cần cập nhật điều kiện để tương đương policy cuối cùng. Đếm/tổng hợp phải áp dụng cùng phạm vi lọc trước khi tính toán. Nếu SQL không thể biểu diễn policy đầy đủ, cần kiến trúc truy vấn được cấp quyền khác; không bỏ bớt điều kiện để “truy vấn cho nhanh”.

### 7.3. Tạo tài nguyên mới

Khi thực hiện `document.create`, chưa có bản ghi để kiểm tra `ownerId`, nên cần **allow rule cho hành động tạo** trên tài nguyên cha/tenant:

~~~text
PERMIT document.create nếu:
  subject xác thực
  AND membership active tại tenant được chọn và đã xác minh
  AND role = editor
  AND project đích thuộc tenant đó
  AND subject có quyền tạo document trong project
~~~

Sau Permit, server gán `tenantId` và `ownerId` theo quy tắc nghiệp vụ, không tin một `ownerId` tùy ý client gửi. Cho phép tạo tài liệu không đương nhiên cho phép tạo thay người khác hoặc gán owner ở tenant khác.

### 7.4. Tệp đính kèm, export, bulk action và job nền

Quyền `document.read` không đồng nghĩa `attachment.download` hoặc `report.export`. Trước khi phát hành signed URL, phải xác minh quyền trên tệp thật, tài liệu cha và tenant. Với export, phải giới hạn **tập dữ liệu** được phép tại lúc tạo job và áp dụng chính sách phù hợp khi tải kết quả.

Đối với bulk update, hoặc **toàn bộ resource** đều thỏa policy (all-or-nothing), hoặc hệ thống có quy tắc thành công một phần được thiết kế rõ, kiểm tra **từng phần tử** và không rò dữ liệu về đối tượng bị từ chối. Không suy quyền từ ID đầu tiên rồi cập nhật cả tập.

Worker chạy bằng service account có quyền database rộng vẫn cần lưu actor yêu cầu, scope của job và quy tắc tái đánh giá khi quyền bị thu hồi. Không coi quyền kỹ thuật của worker là explicit allow của người dùng.

## 8. Trường hợp ngoại lệ phải có Allow tường minh

### Quản trị viên và break-glass

Hệ thống có thể cần quản trị viên xử lý sự cố, nhưng **`admin` không mặc nhiên có mọi quyền trên mọi tenant**. Nếu có cơ chế truy cập khẩn cấp (*break-glass*), nó phải là policy riêng:

- Chỉ định role/người được phép kích hoạt và phạm vi tenant/resource.
- Có lý do rõ ràng, xác thực bổ sung và phê duyệt theo rủi ro.
- Giới hạn action và thời hạn; phiên phải có khả năng bị thu hồi.
- Ghi audit actor thực, lý do, đối tượng, kết quả và người phê duyệt.
- Cấm hoặc kiểm soát riêng những hành động cực kỳ nhạy cảm, như cấp thêm đặc quyền.

**Break-glass hợp lệ là một explicit allow được kiểm soát**, không phải nhánh ngoại lệ “nếu PDP lỗi thì cho phép admin” hay “mọi người có token đều được truy cập”.

### Tài nguyên công khai

Một tài liệu `public` có thể được đọc không cần người dùng đăng nhập nếu hệ thống **có rule rõ ràng** cho hành động đọc trên tài nguyên được xác định công khai. Không suy ra rằng mọi tài liệu đều public khi membership hoặc PDP không khả dụng.

Ví dụ policy `anonymous document.read` chỉ cho phép với `visibility = public` được lấy từ nguồn tin cậy, không dùng giá trị client tự gửi. Action cập nhật/xóa tài liệu public vẫn cần quyền riêng.

## 9. Khi policy hoặc dữ liệu gặp sự cố

**Deny by default phải được áp dụng cả khi hệ thống không thể đánh giá quyền.** Các lỗi phổ biến:

| Sự cố | Sai lầm thường gặp | Hành vi an toàn |
| --- | --- | --- |
| PDP timeout hoặc không kết nối | “Cho qua tạm để giữ uptime” | Không thực thi; ghi lỗi và có thể trả `503` |
| PIP không trả owner/membership | Coi thuộc tính thiếu là không có lệnh cấm | Không cấp Permit, fail closed |
| Không có policy cho action mới | Để default route là allow | Từ chối cho tới khi định nghĩa policy |
| Policy trả NotApplicable | Coi NotApplicable tương đương Permit | Không thực thi nếu không có Permit cuối cùng |
| Policy expression lỗi | Bỏ qua rule lỗi rồi cấp quyền từ rule khác bất kỳ | Áp dụng ngữ nghĩa kết hợp policy được định nghĩa và từ chối khi không đáng tin |
| Kết quả Permit đã hết hạn | Dùng lại cache cho tới khi mạng phục hồi | Chỉ dùng theo hợp đồng freshness/revocation rõ ràng; nếu không, từ chối |
| PDP trả Permit cho request khác | Dùng vì effect = Permit | Xác minh subject, action, resource, tenant, thời hạn và nguồn kết quả |
| Permit có nghĩa vụ chưa thực hiện | Trả dữ liệu trước rồi mới che | Không thực thi khi obligation bắt buộc không được đáp ứng |

Không có lý do nào cho phép logic:

~~~ts
// Sai: lỗi mặc định trả allow.
async function isAllowed(): Promise<boolean> {
  try {
    return await queryPdp();
  } catch {
    return true;
  }
}

// Nguyên tắc đúng: chỉ true nếu có Permit cuối cùng đáng tin.
async function isAllowedSafely(): Promise<boolean> {
  try {
    const decision = await queryPdp();
    return isTrustedFinalPermit(decision) &&
      await fulfillRequiredObligations(decision);
  } catch {
    return false;
  }
}
~~~

`queryPdp` và các hàm xác minh trong đoạn code là minh họa. Nếu một nghĩa vụ phải được thực hiện trong transaction cùng action, không được tách theo cách gây tác dụng phụ trước khi chắc chắn thành công. **Fail closed không bắt buộc biểu diễn mọi lỗi thành HTTP 403**: một lỗi PDP có thể trả `503` và ghi telemetry khác với Deny thực sự, nhưng đều không được tạo quyền ngoài chính sách.

## 10. Giải thích quyết định và audit

Explicit allow giúp giải thích **vì sao một action được thực hiện**, nhưng không đồng nghĩa mọi giải thích đều được công bố cho client.

Một sự kiện audit có thể chứa:

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-88d",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-42",
  "tenantId": "T-A",
  "effect": "Permit",
  "matchedRule": "document.update.v1",
  "policyVersion": "1",
  "reasonCode": "ACTIVE_EDITOR_OWNS_DRAFT",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Các ID và thời điểm trên chỉ là ví dụ. Khi thực thi hành động, có thể cần ghi thêm `executionOutcome` để phân biệt **Permit nhưng cập nhật Conflict** với **Permit và thao tác thành công**. Nếu là impersonation/delegation, cần lưu cả actor thực và effective subject.

Khi bị từ chối, internal reason có thể là `NO_EXPLICIT_ALLOW`, `CROSS_TENANT`, `ROLE_INSUFFICIENT` hoặc `POLICY_EVALUATION_ERROR`. Các mã này hữu ích cho audit và test, nhưng response công khai không nên tiết lộ owner, tenant hoặc sự tồn tại resource mà caller không có quyền biết.

Ví dụ API có thể dùng `403 Forbidden` khi biết resource nhưng thiếu quyền, hoặc `404 Not Found` để tránh lộ sự tồn tại. Khi PDP lỗi, phản hồi `503` có thể phù hợp hơn. Dù chọn mã nào, **decision effect** và **execution outcome** phải được lưu tách biệt và chính xác.

## 11. Bài tập tình huống

Giả sử hệ thống tài liệu có chính sách:

1. User có membership `active` trong tenant mới được đọc tài liệu `normal` của tenant đó.
2. Tài liệu `restricted` chỉ owner active thuộc tenant được đọc.
3. `document.update` chỉ Permit cho `editor` active là owner tài liệu `draft`.
4. `document.share` chỉ Permit cho `editor` active là owner tài liệu `draft` và đã step-up; người nhận vẫn cần được kiểm tra theo policy chia sẻ.
5. `document.delete` **chưa có** allow rule trong phiên bản policy hiện tại.

**Dữ liệu:**

| Document | Tenant | Owner | Classification | Status |
| --- | --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | normal | draft |
| `D-2` | `T-A` | Lan | restricted | draft |
| `D-3` | `T-A` | Minh | normal | approved |
| `D-4` | `T-B` | Hoa | normal | draft |

Minh là `editor` active tại `T-A`, Lan là `viewer` active tại `T-A`, Bình là `editor` active tại `T-A`, Hoa là `editor` active tại `T-B`. Minh đã step-up; các membership khác không cho quyền tại tenant ngoài phạm vi đã nêu.

| Yêu cầu | Kết quả mong đợi | Rule/điều kiện |
| --- | --- | --- |
| Minh đọc `D-1` | **Permit** | Active cùng tenant, normal |
| Lan đọc `D-1` | **Permit** | Active cùng tenant, normal |
| Minh đọc `D-2` | **Deny** | Restricted, Minh không phải owner |
| Lan đọc `D-2` | **Permit** | Lan là owner active của restricted |
| Minh sửa `D-1` | **Permit** | Editor, owner, draft |
| Bình sửa `D-1` | **Deny** | Editor cùng tenant nhưng không phải owner |
| Minh sửa `D-3` | **Deny** | Đã approved |
| Hoa đọc `D-1` | **Deny** | Không có membership ở `T-A` |
| Minh chia sẻ `D-1` khi step-up còn hợp lệ | **Permit ở bước xét action**, rồi kiểm tra người nhận | Quy tắc `document.share` áp dụng |
| Minh chia sẻ `D-1` khi step-up hết hiệu lực | **Deny** | Thiếu context bắt buộc |
| Minh xóa `D-1` | **Deny** | Không có explicit allow cho `document.delete` |
| Minh sửa `D-1` sau khi membership bị suspended | **Deny** | Không còn membership active |
| PDP không đọc được owner của `D-1` | **Không thực thi** | Không thể chứng minh quyền sở hữu |

### Câu hỏi kiểm tra

1. Vì sao người dùng có role `editor` không được tự động gọi action `document.delete` khi chưa có policy allow?
2. Nếu một policy RBAC trả Permit nhưng policy tenant trả Deny, hệ thống dùng deny-overrides nên xử lý thế nào?
3. Nếu server chỉ kiểm tra owner cho `GET /documents/:id` nhưng API danh sách trả cả tài liệu restricted người khác, nguyên tắc nào bị vi phạm?
4. Tại sao nhận `ownerId` hoặc `role` từ request body là không đủ để đưa ra Permit?
5. Vì sao một kết quả Permit cũ có thể nguy hiểm sau khi membership hoặc ownership thay đổi?
6. Nếu một user được Permit cập nhật tài liệu nhưng lệnh SQL trả 0 hàng do trạng thái chuyển sang approved, authorization decision và execution outcome nên ghi thế nào?
7. Một service account được quyền truy cập database của tất cả tenant; có thể bỏ qua authorization cho job export của người dùng không?

**Gợi ý đối chiếu:**

1. Quyền trên `document.update` không tự mở rộng sang `document.delete`; absence of rule phải default deny.
2. Kết quả cuối cùng là **Deny** theo deny-overrides với những kết quả rule đã xác định; không thực thi.
3. Đường list/search phải áp cùng phạm vi đọc trên từng resource, lọc trước đếm và phân trang.
4. Các trường đó chưa được xác minh; phải lấy subject từ authentication, resource và membership từ nguồn tin cậy.
5. Role/owner/tenant/status có thể thay đổi; cache phải thỏa hợp đồng độ mới và thu hồi, nếu không phải từ chối.
6. **Authorization = Permit**, **Execution = Conflict/NotExecuted**; không ghi sai rằng action đã cập nhật thành công.
7. Không. Worker phải giữ actor, action, tenant và tập resource được phép; quyền kỹ thuật không thay thế policy nghiệp vụ.

## 12. Checklist kiểm thử explicit allow

Khi viết test tự động, ngoài HTTP response cần xác minh **không có thay đổi trái phép**, không có tệp xuất sai phạm vi và không có tác dụng phụ khi không tồn tại Permit.

| Nhóm | Ca cần kiểm thử | Kỳ vọng |
| --- | --- | --- |
| **Không có rule** | Action mới hoặc resource type chưa được định nghĩa | Deny / NotApplicable rồi không thực thi |
| **RBAC** | Viewer thử update, editor thử action admin | Không có Permit ngoài role hợp lệ |
| **Ownership** | Hai editor cùng tenant, khác owner | Chỉ owner thỏa điều kiện được sửa |
| **Tenant** | Đổi ID tài liệu sang tenant khác | Không đọc/sửa dữ liệu tenant khác |
| **ABAC** | draft→approved, restricted, step-up hết hạn | Effect thay đổi đúng theo context |
| **Thu hồi quyền** | Membership suspended, owner chuyển giao | Không dùng quyền cũ vượt chính sách |
| **Policy combining** | Permit từ role, Deny từ tenant/status | Quyết định cuối theo thuật toán cấu hình |
| **Policy failure** | Timeout, malformed response, thiếu thuộc tính | Fail closed; không có side effect |
| **Input tampering** | Sửa `tenantId`, `ownerId`, `role` trong body | Không làm căn cứ cấp quyền |
| **Danh sách & bulk** | Search/count/export/bulk update có phần tử ngoài quyền | Không lộ hoặc cập nhật đối tượng trái quyền |
| **Side effects** | Từ chối share/export/download; job async | Không tạo link/file/job trái quyền |
| **Audit** | Permit, Deny, NotApplicable, Indeterminate | Đúng subject/action/resource/effect/reason và kết quả thực thi |

**Một test hồi quy nên có:** tạo endpoint mới nhưng chưa khai báo policy; gọi nó bằng cả tài khoản thường và admin. Kết quả mặc định phải là **không được thực thi** cho đến khi có rule allow tương ứng. Test này ngăn lỗi “endpoint mới tự được truy cập” khi sản phẩm mở rộng.

## 13. Ghi nhớ

**Explicit allow** yêu cầu mọi quyền đều có **căn cứ cho phép rõ ràng và được xác minh**, trên đúng **subject – action – resource – context**. RBAC, ABAC, quan hệ sở hữu và tenant cung cấp điều kiện; PEP trên server chỉ thực thi khi đã có **Permit cuối cùng đáng tin cậy**, xử lý đủ nghĩa vụ bắt buộc và bảo vệ dữ liệu ngay khi ghi. **Không tìm thấy Deny không phải Permit**: thiếu rule, lỗi PDP/PIP, quyết định quá hạn hay thuộc tính không đáng tin đều phải **deny by default**. Kiểm thử phải bao phủ cả trường hợp được phép, không có policy và các đường truy cập gián tiếp để đảm bảo không mở quyền ngoài ý muốn.
