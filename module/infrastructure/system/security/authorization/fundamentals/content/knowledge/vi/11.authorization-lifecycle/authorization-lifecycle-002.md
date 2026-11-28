# Định nghĩa policy — Thiết kế quy tắc phân quyền trong authorization lifecycle

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **policy phân quyền** là gì, khác gì với role, permission, bản ghi cấp quyền và đoạn code kiểm tra quyền.
2. Chuyển yêu cầu nghiệp vụ thành policy có phạm vi **subject – action – resource – context**, kết hợp RBAC, ABAC, ownership và tenant isolation.
3. Xác định điều kiện **Permit**, các trường hợp phải **Deny**, quy tắc kết hợp policy và cách xử lý dữ liệu thiếu hoặc lỗi đánh giá.
4. Viết đặc tả policy có thể đọc, review, phiên bản hóa, kiểm thử và thực thi tại server thông qua PEP/PDP.
5. Hiểu vị trí của bước định nghĩa policy trong toàn bộ vòng đời: thiết kế → phê duyệt → triển khai → kiểm thử → theo dõi → thay đổi/thu hồi.

## 1. Policy là gì và nằm ở đâu trong vòng đời?

**Authorization policy** là tập quy tắc xác định **chủ thể nào được thực hiện hành động nào trên tài nguyên nào, trong những điều kiện nào**. Policy là cách mô tả quyết định quyền có thể kiểm tra và thực thi một cách nhất quán, thay vì rải rác những câu điều kiện tùy ý ở nhiều màn hình hoặc API.

Ví dụ yêu cầu nghiệp vụ:

> Một nhân viên có vai trò editor được sửa tài liệu mà chính họ sở hữu, thuộc doanh nghiệp họ đang tham gia, khi tài liệu còn ở trạng thái draft.

Từ yêu cầu này, hệ thống có thể định nghĩa policy:

~~~text
PERMIT document.update
  WHEN authenticated(subject)
   AND activeMembership(subject, resource.tenantId)
   AND role(subject, resource.tenantId) == editor
   AND resource.ownerId == subject.id
   AND resource.status == draft

OTHERWISE: DENY
~~~

Đây là **quy tắc cấp quyền**, không phải bằng chứng rằng người gọi thật sự là editor hoặc owner. Danh tính, membership, owner và trạng thái phải được lấy từ **nguồn tin cậy** khi đánh giá yêu cầu.

### Phân biệt những khái niệm gần nhau

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đang kết nối? | Người gọi được xác thực là Minh |
| **Role assignment** | Người đó được gán vai trò gì, trong phạm vi nào? | Minh là `editor` của tenant `T-A` |
| **Permission/action** | Hệ thống phân biệt những thao tác nào? | `document.read`, `document.update` |
| **Ownership/relationship** | Người đó có quan hệ gì với đối tượng cụ thể? | Minh là owner của `D-101` |
| **Policy definition** | Cần thỏa điều kiện nào để action được phép? | Editor active chỉ sửa tài liệu draft do mình sở hữu |
| **Policy evaluation** | Với dữ liệu hiện tại, policy cho kết quả gì? | `Permit` hoặc `Deny` |
| **Policy enforcement** | Có chặn yêu cầu không được phép ngay tại điểm thực thi không? | Server không chạy câu SQL cập nhật nếu không có Permit |

Role `editor` không tự nó định nghĩa đủ quyền trên mọi tài liệu. Tương tự, thêm một bản ghi membership cho Minh là **cấp thuộc tính/quyền cho subject**, không phải thay đổi chính sách áp dụng cho mọi editor.

### Vòng đời nhìn từ policy

~~~mermaid
flowchart TD
    A["Thu thập yêu cầu và tài nguyên cần bảo vệ"] --> B["Định nghĩa policy và bất biến bảo mật"]
    B --> C["Review và phê duyệt"]
    C --> D["Phiên bản hóa và kiểm thử"]
    D --> E["Triển khai policy tới PDP/PEP"]
    E --> F["Đánh giá quyền theo request thật"]
    F --> G["Audit, metric, phát hiện bất thường"]
    G --> H["Thay đổi, thu hồi hoặc loại bỏ policy"]
    H --> B
~~~

**Định nghĩa policy** là bước biến mong muốn nghiệp vụ thành các điều kiện kỹ thuật có thể đánh giá. Nó phải diễn ra trước hoặc đồng thời với xây dựng API; nếu chờ tới khi endpoint được viết xong mới “thêm if kiểm tra role”, các trường hợp owner, tenant, trạng thái và tác dụng phụ thường bị bỏ sót.

## 2. Bắt đầu từ yêu cầu nghiệp vụ, không bắt đầu từ tên role

Giả sử một ứng dụng quản lý tài liệu dạng SaaS có nhiều doanh nghiệp (*tenant*):

- `T-A` và `T-B` lưu tài liệu tách biệt.
- Minh là `editor` đang hoạt động tại `T-A`.
- Lan là `viewer` đang hoạt động tại `T-A`.
- Hoa là `editor` đang hoạt động tại `T-B`.
- Tài liệu có owner, trạng thái `draft/approved/archived` và mức phân loại `normal/restricted`.

Yêu cầu nghiệp vụ có thể được viết thành:

1. Thành viên active của tenant được **đọc** tài liệu `normal` trong tenant đó.
2. Tài liệu `restricted` chỉ owner active thuộc đúng tenant được đọc, trừ khi có policy chia sẻ riêng.
3. Chỉ `editor` active là owner được **sửa** tài liệu `draft`; sửa tài liệu `restricted` cần xác thực bổ sung.
4. Không được sửa tài liệu đã `approved` hoặc `archived` qua `document.update`.
5. Không được chuyển owner hoặc chia sẻ chỉ vì có quyền sửa; các action đó cần policy khác.
6. Nếu thiếu bằng chứng quyền hoặc không đánh giá được, không thực hiện hành động.

Đây là nền móng cho policy. Nếu chỉ ghi “editor có quyền quản lý tài liệu”, khái niệm **quản lý** quá rộng để kiểm thử: nó có bao gồm xóa, chia sẻ ra ngoài tenant, chuyển quyền sở hữu hoặc phê duyệt không?

### Làm rõ danh mục action

| Action nghiệp vụ | Đối tượng | Điều kiện điển hình |
| --- | --- | --- |
| `document.read` | Tài liệu cụ thể | Membership active, cùng tenant, phù hợp classification/owner |
| `document.update` | Nội dung tài liệu | Editor, owner, draft, step-up nếu restricted |
| `document.create` | Tenant/project đích | Có quyền tạo trên resource cha và tenant được xác minh |
| `document.delete` | Tài liệu cụ thể | Quy tắc xóa riêng, xét retention/legal hold nếu có |
| `document.share` | Tài liệu và người nhận | Quyền chia sẻ và phạm vi quyền được cấp |
| `document.transferOwnership` | Tài liệu và owner mới | Quyền chuyển giao, người nhận hợp lệ, quy trình phê duyệt |
| `attachment.download` | Tệp đính kèm | Quyền tải tệp, quan hệ với tài liệu cha |
| `report.export` | Tập tài nguyên | Scope dữ liệu, quyền xuất và điều kiện xử lý job |

Tên HTTP method không phải tên action. Hai endpoint `POST` có thể lần lượt là `document.share` và `document.transferOwnership`, với hậu quả và chính sách khác nhau.

**Bài học cốt lõi:** định nghĩa policy theo **ý nghĩa nghiệp vụ của action**, không theo nút giao diện hay CRUD tổng quát một cách máy móc.

## 3. Một policy đầy đủ cần trả lời những gì?

Một mẫu đặc tả thực tế nên có các mục:

| Trường đặc tả | Nội dung cần định nghĩa |
| --- | --- |
| **Policy ID** | Tên ổn định, ví dụ `document.update-owned-draft` |
| **Phiên bản** | Bản quy tắc đang được áp dụng, ví dụ `v1` |
| **Mục đích** | Bảo vệ tài liệu khỏi sửa trái quyền hoặc sai trạng thái |
| **Đối tượng áp dụng** | Loại resource và tập action mà policy kiểm soát |
| **Subject requirements** | Xác thực, role, membership hoặc delegation hợp lệ |
| **Resource relationships** | Owner, tenant, project cha, quan hệ chia sẻ |
| **Context requirements** | Trạng thái, classification, thời hạn, step-up, hạn mức |
| **Permit condition** | Biểu thức **đủ và cần theo chính sách** để cho phép |
| **Deny/default** | Không có Permit rõ ràng → không thực thi |
| **Combining/priority** | Quy tắc phối hợp với policy khác, đặc biệt với các Deny bắt buộc |
| **Obligations/advice** | Công việc bắt buộc khi cho phép, ví dụ mask dữ liệu hoặc audit |
| **Nguồn thuộc tính** | Hệ thống nào cung cấp role, owner, tenant, trạng thái |
| **Owner của policy** | Nhóm nghiệp vụ/kỹ thuật chịu trách nhiệm phê duyệt thay đổi |
| **Kiểm thử** | Ca Permit, Deny, cross-tenant, missing attributes và lỗi PDP/PIP |

Mẫu mô tả tự chứa, **không phải cú pháp của một policy engine cụ thể**:

~~~yaml
policyId: document.update-owned-draft
version: 1
appliesTo:
  actions: [document.update]
  resourceTypes: [document]
effect: Permit
when:
  all:
    - subject.authenticated == true
    - membership.tenantId == resource.tenantId
    - membership.status == active
    - membership.role == editor
    - resource.ownerId == subject.id
    - resource.status == draft
    - resource.classification != restricted OR context.stepUpSatisfied == true
defaultEffect: Deny
attributeSources:
  subject: verified_authentication
  membership: trusted_membership_store
  resource: trusted_document_repository
  context: server_verified_request_context
~~~

Đoạn YAML minh họa **nội dung đặc tả**, không thể copy vào mọi PDP và mong tự chạy. Khi chuyển sang Rego, Cedar, ngôn ngữ chính sách khác hoặc code TypeScript, cần bảo toàn ngữ nghĩa biểu thức và kiểm thử trên bộ dữ liệu chuẩn.

### Một policy là “hợp đồng” giữa nghiệp vụ và kỹ thuật

Không đủ nếu rule chỉ đúng về mặt cú pháp. Nó phải trả lời được:

- “Chủ sở hữu bị khóa tài khoản có được sửa tài liệu không?” → Không, vì membership phải active.
- “Editor của tenant khác biết ID tài liệu có được sửa không?” → Không, vì membership phải đúng tenant của resource.
- “Creator cũ sau khi chuyển owner có còn quyền sửa không?” → Không nếu policy dùng owner hiện tại, không dùng `createdBy`.
- “Admin có tự động vượt qua role/owner không?” → Không, trừ khi đặc tả có **rule admin riêng** được kiểm soát.
- “Nếu thiếu trạng thái tài liệu thì sao?” → Không suy đoán `draft`; thiếu dữ liệu cần thiết phải chặn hoặc báo lỗi đánh giá.

Những câu hỏi này nên xuất hiện trong review của policy **trước khi triển khai**.

## 4. Định nghĩa thuộc tính và ranh giới tin cậy

Policy chỉ đúng nếu các thuộc tính đầu vào phản ánh dữ liệu mà hệ thống có thẩm quyền xác nhận.

| Thuộc tính | Nguồn phù hợp | Không nên tin vào |
| --- | --- | --- |
| `subject.id` | Session/token đã xác minh chữ ký, audience, thời hạn hoặc cơ chế tương đương | `userId` tự khai trong body |
| `membership.role` | Kho membership/role ở tenant tương ứng | `role=admin` gửi từ browser |
| `membership.status` | Nguồn quản lý membership hiện hành | Cache không có quy tắc thu hồi |
| `resource.ownerId` | Resource đã tải từ database | `ownerId` của client |
| `resource.tenantId` | Bản ghi resource/quan hệ cha xác minh tại server | Tenant tùy chọn trong URL |
| `resource.status` | Trạng thái nghiệp vụ thật | `status=draft` giả định từ giao diện |
| `context.stepUpSatisfied` | Bằng chứng xác thực bổ sung được server xác minh | Checkbox “đã xác thực” do client tự gửi |
| `context.now` | Đồng hồ và ngữ cảnh được server chấp nhận | Timestamp của browser dùng để kéo dài quyền |

Đặc biệt, **tenant** là ranh giới an ninh chứ không phải chỉ một bộ lọc giao diện. Nếu quyền của Minh được gán tại `T-A` thì không được áp dụng cho tài liệu `T-B` vì Minh có cùng tên role ở nơi khác hoặc vì client sửa `tenantId` trong request.

### Quyền cấp đối tượng và quan hệ cha–con

Tài liệu có thể thuộc một project, project thuộc workspace, workspace thuộc tenant. Policy phải xác định quyền phát sinh từ **owner của tài liệu**, **thành viên project** hay **người được chia sẻ**. Quyền trên project không tự động lan tới attachment restricted nếu chưa có rule thừa kế phù hợp.

Nếu dùng ReBAC hoặc quan hệ `owner/editor/viewer`, cũng phải xác định nguồn gốc và quyền **ghi quan hệ**; nếu client tùy ý thêm quan hệ `owner` thì policy tốt đến đâu cũng không giúp được.

### Tạo tài nguyên mới là trường hợp khác

Với `document.create`, đối tượng mới chưa có `ownerId`, nên không thể dùng trực tiếp điều kiện “user là owner của document chưa tồn tại”. Policy tạo mới cần xét **tenant/project đích** và quyền tạo trên resource cha; sau khi Permit, server đặt owner và tenant ban đầu theo quy tắc nghiệp vụ.

Với `document.transferOwnership`, một lần thay `ownerId` là thay đổi căn cứ cấp quyền; cần action riêng, người nhận có membership hợp lệ, ràng buộc trạng thái và audit.

## 5. Định nghĩa rõ kết quả và điều kiện mặc định

Một số policy engine hỗ trợ:

| Effect | Ý nghĩa | PEP phải xử lý |
| --- | --- | --- |
| **Permit** | Rule/policy cuối cùng xác nhận yêu cầu được phép | Chỉ tiếp tục khi quyết định đáng tin và obligations bắt buộc được đáp ứng |
| **Deny** | Policy chủ động từ chối | Không thực thi |
| **NotApplicable** | Không có policy phù hợp trong phạm vi đánh giá | Không thực thi khi không có Permit cuối cùng |
| **Indeterminate** | Không đủ khả năng đánh giá do lỗi, thiếu thuộc tính hoặc dependency không sẵn sàng | Fail closed; ghi sự cố thay vì cấp quyền |

Nếu hệ thống chỉ trả `Allow/Deny`, hãy định nghĩa rõ rằng **Allow chỉ xuất hiện khi đủ căn cứ tường minh**. Đừng viết:

~~~ts
// Không an toàn: không thấy rule cấm thì mặc định cho qua.
return !matchedDenyRule;
~~~

Thay vào đó:

~~~text
Final Permit = có rule cho phép áp dụng được
               AND mọi điều kiện bắt buộc đúng
               AND các quy tắc kết hợp không chặn
               AND kết quả còn hợp lệ cho request hiện tại

Các trường hợp còn lại: KHÔNG thực thi.
~~~

### Combining: nhiều policy cùng áp dụng

Ví dụ:

- Rule RBAC: editor có thể yêu cầu sửa tài liệu → Permit ở lớp vai trò.
- Rule isolation: tài liệu thuộc tenant khác → Deny.
- Rule trạng thái: tài liệu đã approved → Deny.

Nếu policy engine dùng **deny-overrides**, một Deny áp dụng có thể ưu tiên trên Permit theo ngữ nghĩa cụ thể của engine. Với **permit-overrides**, một Permit áp dụng có thể che Deny — nguy hiểm nếu các lệnh cấm tenant và ownership chỉ là policy riêng bị kết hợp sai. Với **first-applicable**, thứ tự policy là một phần của bảo mật.

Vì vậy, tài liệu định nghĩa cần ghi **chính xác thuật toán combining**, thứ tự hoặc ưu tiên, và cách xử lý `Indeterminate` theo engine đang dùng. Với bộ rule nhỏ, dễ kiểm tra hơn khi viết **một điều kiện Permit là phép giao của tất cả ràng buộc bắt buộc**, thay vì lấy hợp quyền role, owner và tenant.

### Obligations và advice

Một Permit có thể đi kèm nghĩa vụ bắt buộc như `mask_sensitive_fields`, `require_fresh_step_up` hoặc `audit_access`. Phải xác định **PEP nào thực hiện**, xử lý gì nếu thất bại, và có được chạy action trước khi obligation hoàn tất hay không.

*Advice* là hướng dẫn không bắt buộc theo hợp đồng tương ứng; không được tráo nghĩa vụ bắt buộc thành lời khuyên để bỏ qua kiểm soát. Một reason code giải thích Permit/Deny cũng **không thay thế obligation**.

## 6. Ví dụ TypeScript: hiện thực một policy rõ ràng

Ví dụ dưới đây có hai action được hỗ trợ: `document.read` và `document.update`. Điều kiện:

1. Người gọi phải được xác thực và có membership active tại tenant của resource.
2. Với `document.read`, tài liệu `normal` được đọc bởi thành viên active; `restricted` chỉ owner được đọc.
3. Với `document.update`, cần role `editor`, là owner, tài liệu `draft`; nếu `restricted` thì phải có step-up hợp lệ.
4. Mọi action khác đều **không có explicit allow**.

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
  classification: "normal" | "restricted";
  status: "draft" | "approved" | "archived";
  version: number;
};

type Context = { stepUpSatisfied: boolean };

type Decision =
  | { effect: "Permit"; policyId: string; ruleId: string }
  | { effect: "Deny"; policyId: string; reason: string };

type EvaluationInput = {
  subject: Subject;
  action: string;
  document: Document;
  membership: Membership | null;
  context: Context;
};

function evaluateDocumentPolicy(input: EvaluationInput): Decision {
  const { subject, action, document, membership, context } = input;
  const policyId = "document.access.v1";
  const deny = (reason: string): Decision => ({
    effect: "Deny", policyId, reason
  });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== subject.id ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active") {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  if (action === "document.read") {
    if (document.classification === "normal" ||
        document.ownerId === subject.id) {
      return {
        effect: "Permit",
        policyId,
        ruleId: "read-normal-or-owned-restricted"
      };
    }
    return deny("READ_NOT_ALLOWED");
  }

  if (action === "document.update") {
    if (membership.role !== "editor") {
      return deny("EDITOR_ROLE_REQUIRED");
    }
    if (document.ownerId !== subject.id) {
      return deny("NOT_RESOURCE_OWNER");
    }
    if (document.status !== "draft") {
      return deny("NOT_EDITABLE_STATUS");
    }
    if (document.classification === "restricted" &&
        !context.stepUpSatisfied) {
      return deny("STEP_UP_REQUIRED");
    }
    return {
      effect: "Permit",
      policyId,
      ruleId: "update-owned-draft"
    };
  }

  // Có thể thêm action sau khi định nghĩa, review và kiểm thử rule.
  return deny("NO_EXPLICIT_ALLOW_FOR_ACTION");
}
~~~

**Đây là policy minh họa, không phải permission framework hoàn chỉnh.** Role `admin` không được tự động vượt owner nếu không có rule admin riêng. `context.stepUpSatisfied` phải do server xác minh, không dựa vào cờ do client truyền. Các kiểu TypeScript không tự xác thực dữ liệu runtime; lớp nạp dữ liệu và adapter cần validate schema.

Hàm thuần túy giúp review và unit test dễ dàng, nhưng **không tự chặn được API** nếu endpoint bỏ qua kết quả hoặc gọi repository trực tiếp.

### Một policy được gọi từ đâu?

Trong kiến trúc phân quyền:

- **PAP:** nơi policy được soạn, phê duyệt, phiên bản hóa và phát hành.
- **PIP:** nơi cung cấp thuộc tính tin cậy về subject, resource và context.
- **PDP:** nơi đánh giá rule (trong ví dụ là `evaluateDocumentPolicy`).
- **PEP:** nơi thực thi quyết định ở API/service, trước khi dữ liệu được đọc hoặc thay đổi.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Server API / PEP
    participant I as PIP / Database
    participant D as PDP
    C->>E: PATCH /documents/D-101
    E->>E: Xác thực subject + xác định action
    E->>I: Load document và membership theo tenant thực
    I-->>E: Owner, tenant, role, status
    E->>D: evaluate(subject, action, document, context)
    D-->>E: Permit hoặc Deny, policyId, reason
    alt Permit và điều kiện ghi còn đúng
        E->>I: UPDATE có điều kiện và transaction
        I-->>E: Thay đổi/phiên bản mới
        E-->>C: Kết quả thành công
    else Không đủ điều kiện
        E-->>C: 403/404/409/503 phù hợp
    end
~~~

## 7. Đưa policy vào server: không tin dữ liệu từ client

Đây là handler TypeScript rút gọn minh họa cách PEP **resolve resource**, lấy membership theo tenant thật, gọi policy và áp dụng kết quả. Các hàm repository, audit và response là giao diện minh họa:

~~~ts
async function patchDocument(request: Request, documentId: string) {
  const actor = await requireAuthenticatedSubject(request);

  let document: Document | null;
  let membership: Membership | null;
  try {
    document = await repository.findDocumentById(documentId);
    if (!document) return notFound();
    membership = await repository.findMembership(
      actor.id,
      document.tenantId // Tenant lấy từ resource thật, không từ body.
    );
  } catch {
    // Thiếu dữ liệu bắt buộc vì PIP/DB lỗi => không Permit.
    return serviceUnavailable();
  }

  const context: Context = await verifiedStepUpContext(request, actor);
  const decision = evaluateDocumentPolicy({
    subject: { id: actor.id, authenticated: true },
    action: "document.update",
    document,
    membership,
    context
  });

  await recordAuthorizationAudit({
    actorId: actor.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    effect: decision.effect,
    policyId: decision.policyId
  });

  if (decision.effect !== "Permit") {
    // Có thể dùng 404 để tránh lộ sự tồn tại tài liệu.
    return forbidden();
  }

  // Chỉ những trường nội dung hợp lệ; không sửa owner/tenant/status.
  const changes = validateEditableDocumentFields(request);

  const updated = await repository.updateAuthorizedDraft({
    id: document.id,
    verifiedTenantId: document.tenantId,
    expectedOwnerId: actor.id,
    expectedVersion: document.version,
    changes
  });
  if (!updated) return conflictOrNotFound();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

Hàm `verifiedStepUpContext` cũng có thể gặp lỗi; handler production phải xử lý theo hướng **fail closed**, không gán `stepUpSatisfied=true` khi exception. Nếu ghi audit là nghĩa vụ bắt buộc theo policy, hệ thống cần bảo đảm ghi được trước khi hành động nhạy cảm đi tiếp, hoặc dùng cơ chế transaction/outbox thích hợp.

### Ràng buộc lần nữa khi ghi để chống TOCTOU

Một quyết định Permit có thể trở nên không còn phù hợp nếu owner, membership hoặc status thay đổi trước khi câu SQL thực thi. Ví dụ:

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

Truy vấn này bổ sung các ràng buộc bất biến; điều kiện step-up và classification vẫn được xét ở policy/handler và cần bảo đảm hiệu lực phù hợp đến lúc ghi. Nếu membership có thể bị thu hồi đồng thời trong một transaction khác, phải xác định isolation level/lock hoặc cơ chế đồng bộ phù hợp. **Một câu SQL riêng lẻ không giải quyết toàn bộ nhất quán phân tán**.

Nếu cập nhật trả 0 hàng, action chưa được xác nhận thành công. **Permit + Conflict** khác **Deny**; đừng ghi sai audit “đã cấp quyền và thực thi thành công”.

### Chống mass assignment

Một policy có thể chỉ cho `document.update` sửa nội dung, trong khi request body chứa:

~~~json
{
  "title": "Bản kế hoạch mới",
  "ownerId": "user-khac",
  "tenantId": "T-B",
  "status": "approved"
}
~~~

Nếu handler dùng toàn bộ body để `UPDATE`, user có thể lạm dụng quyền sửa nội dung để chuyển owner, chuyển tenant hoặc phê duyệt. **Policy phải gắn với phạm vi trường được thay đổi**, và API phải dùng allowlist như `title`/`body`; thay ownership hoặc trạng thái phê duyệt phải đi qua action chuyên biệt.

## 8. Kiểm thử policy ngay khi định nghĩa

Đừng đợi tới lúc lên production mới biết chính sách thực hiện khác với kỳ vọng. Mỗi policy cần **bộ ví dụ có kết quả mong đợi**, gồm Permit, Deny và trường hợp lỗi.

### Bộ dữ liệu mẫu

- Minh: editor active của `T-A`; đã step-up.
- Lan: viewer active của `T-A`.
- Hoa: editor active của `T-B`.
- `D-1`: tenant `T-A`, owner Minh, normal, draft.
- `D-2`: tenant `T-A`, owner Lan, restricted, draft.
- `D-3`: tenant `T-A`, owner Minh, normal, approved.
- `D-4`: tenant `T-B`, owner Hoa, normal, draft.
- `D-5`: tenant `T-A`, owner Minh, restricted, draft.

| Subject + action + resource/context | Kỳ vọng | Điều kiện chứng minh |
| --- | --- | --- |
| Minh đọc `D-1` | **Permit** | Membership active, normal cùng tenant |
| Lan đọc `D-1` | **Permit** | Viewer active được đọc normal |
| Minh đọc `D-2` | **Deny** | Restricted, Minh không phải owner |
| Lan đọc `D-2` | **Permit** | Owner active được đọc restricted |
| Minh sửa `D-1` | **Permit** | Editor, owner, draft |
| Lan sửa `D-2` | **Deny** | Thiếu role editor |
| Minh sửa `D-2` | **Deny** | Không phải owner |
| Minh sửa `D-3` | **Deny** | Approved không còn được sửa |
| Hoa đọc `D-1` | **Deny** | Không có membership tại tenant `T-A` |
| Minh sửa `D-5`, step-up hợp lệ | **Permit** | Restricted và xác thực bổ sung đạt |
| Minh sửa `D-5`, chưa step-up | **Deny** | Thiếu context bắt buộc |
| Minh gọi `document.transferOwnership` trên `D-1` | **Deny** | Action chưa có policy cho phép |
| Membership của Minh bị suspended | **Deny** | Trạng thái membership không hợp lệ |
| PIP timeout khi tải membership | **Không thực thi** | Không có quyết định đáng tin |

### Unit test cho hàm policy

Một số ca kiểm thử bằng `node:test` (đặt cạnh định nghĩa/import hàm TypeScript hợp lệ):

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const minh = { id: "minh", authenticated: true };
const editor: Membership = {
  userId: "minh", tenantId: "T-A",
  role: "editor", status: "active"
};
const draft: Document = {
  id: "D-1", tenantId: "T-A", ownerId: "minh",
  classification: "normal", status: "draft", version: 1
};

const decisionFor = (input: Partial<EvaluationInput> = {}) =>
  evaluateDocumentPolicy({
    subject: minh,
    membership: editor,
    action: "document.update",
    document: draft,
    context: { stepUpSatisfied: false },
    ...input
  });

test("editor active sửa tài liệu draft do mình sở hữu: Permit", () => {
  assert.equal(decisionFor().effect, "Permit");
});

test("khác owner hoặc tenant: Deny", () => {
  assert.equal(
    decisionFor({ document: { ...draft, ownerId: "lan" } }).effect,
    "Deny"
  );
  assert.equal(
    decisionFor({ document: { ...draft, tenantId: "T-B" } }).effect,
    "Deny"
  );
});

test("document approved hoặc membership suspended: Deny", () => {
  assert.equal(
    decisionFor({ document: { ...draft, status: "approved" } }).effect,
    "Deny"
  );
  assert.equal(
    decisionFor({ membership: { ...editor, status: "suspended" } }).effect,
    "Deny"
  );
});

test("restricted chỉ update khi có step-up hợp lệ", () => {
  const restricted = {
    ...draft, classification: "restricted" as const
  };
  assert.equal(
    decisionFor({ document: restricted }).effect, "Deny"
  );
  assert.equal(
    decisionFor({
      document: restricted,
      context: { stepUpSatisfied: true }
    }).effect,
    "Permit"
  );
});

test("action mới chưa định nghĩa: Deny", () => {
  assert.equal(
    decisionFor({ action: "document.transferOwnership" }).effect,
    "Deny"
  );
});
~~~

Unit test kiểm tra **ngữ nghĩa của policy**, nhưng chưa chứng minh API thật không bỏ qua PEP, không rò dữ liệu danh sách hoặc repository có transaction an toàn. Cần bổ sung integration test cho luồng thực thi và tính nhất quán của những thuộc tính dùng trong policy.

## 9. Review trước khi phát hành policy

### Ai cần tham gia?

Việc review policy nên có người hiểu:

- **Nghiệp vụ:** những hành động thực sự được phép, ai chịu trách nhiệm phê duyệt ngoại lệ.
- **Kỹ thuật:** điểm thực thi, dữ liệu thuộc tính, giao thức, transaction và các đường API/job.
- **An ninh:** nguyên tắc least privilege, tenant boundary, nguy cơ leo thang quyền, thiết kế fail closed.
- **Vận hành/kiểm toán:** audit, giám sát, xử lý sự cố và quy trình rollback.

Một policy dễ đọc và dễ test nên có `policyId`, phiên bản, changelog lý do thay đổi và người phê duyệt. Không để quyền chỉnh policy sản xuất cho mọi developer hoặc service account chỉ vì họ có quyền sửa repository ứng dụng.

### Review theo kịch bản tấn công

| Câu hỏi review | Lỗ hổng cần ngăn |
| --- | --- |
| Editor đổi document ID sang tài liệu của user khác thì sao? | **BOLA/IDOR**, thiếu kiểm tra owner |
| User cùng role nhưng khác tenant thì sao? | Cross-tenant access |
| Client gửi `ownerId`/`role` giả thì sao? | Tin dữ liệu không có thẩm quyền |
| Thêm action mới nhưng chưa khai báo rule thì sao? | Default allow |
| Admin có mặc nhiên vượt mọi rule không? | Privilege escalation, bypass scope |
| PIP/PDP timeout hoặc policy lỗi thì sao? | Fail-open khi lỗi |
| List/search/export áp policy giống đọc chi tiết không? | Lộ dữ liệu qua đường phụ |
| Owner hoặc trạng thái thay đổi giữa check và write thì sao? | TOCTOU |
| Request bulk chứa một resource ngoài quyền thì sao? | Thực thi trên tập vượt phạm vi |
| Job chạy bằng service account có bỏ quyền của user không? | Confused deputy |

### Trạng thái tài liệu policy

Có thể quản lý quy trình `Draft → In review → Approved → Published → Deprecated`. Đây là trạng thái quản trị **policy definition**, không phải effect Permit/Deny của từng request.

Không nên sửa trực tiếp policy production không qua review hoặc bằng một giao diện cấu hình không lưu lịch sử. Nếu có **break-glass** hoặc quyền hỗ trợ khách hàng tạm thời, định nghĩa policy riêng, giới hạn thời gian/tenant/action và audit người dùng thật; không mở rộng tùy ý một rule `admin` mặc định.

## 10. Triển khai, theo dõi và thay đổi policy

Một policy được định nghĩa đúng trên giấy vẫn có thể gây sự cố nếu PAP phân phối sai phiên bản hoặc PEP chưa thực hiện kiểm tra ở tất cả điểm vào.

### Phát hành có kiểm soát

1. **Version hóa** nguồn policy và các thay đổi có ảnh hưởng đến quyền.
2. **Kiểm thử tự động** với ma trận Permit/Deny, boundary tenant và fault injection.
3. **Kiểm tra tương thích** với dữ liệu PIP: field nào bắt buộc, field nào có thể thiếu, xử lý missing thế nào.
4. **Triển khai theo giai đoạn** hoặc thử nghiệm mô phỏng quyết định (*shadow evaluation*) khi phù hợp.
5. **Quan sát** tỷ lệ Permit/Deny/Indeterminate, độ trễ PDP, lỗi dependency và khác biệt giữa phiên bản.
6. **Có phương án rollback** về policy đã được duyệt nếu rollout lỗi; rollback không được làm mất các ràng buộc bảo mật bắt buộc.

Trong shadow evaluation, policy mới chỉ **ghi quyết định dự kiến**, không dùng kết quả đó để cho phép action thật. Dùng để so sánh với policy đang thực thi và phát hiện khả năng mở quyền quá rộng trước khi chuyển sang enforcement.

### Chính sách đổi, quyền cũ có tự mất không?

Không nhất thiết. Nếu hệ thống cache decision Permit hoặc token mang quyền trong thời gian dài, policy mới hạn chế quyền có thể không phát huy ngay. Cần xác định:

- Thời hạn cache, thành phần khóa cache (subject/action/resource/tenant/context/policy version).
- Cách vô hiệu hóa khi role, membership, owner, status hoặc policy thay đổi.
- Policy version tối thiểu được phép với PDP local/sidecar hoặc replica.
- Cách xử lý job đã tạo nhưng chưa thực thi khi quyền bị thu hồi.
- Giới hạn thời gian cho phép policy stale; action nhạy cảm có thể cấm dùng Permit cache.

**Rollback không đồng nghĩa “tạm fail-open”.** Nếu không có policy đáng tin cậy, PEP phải chặn action hoặc dùng phương án local/offline đã được chứng minh đáp ứng yêu cầu về tính toàn vẹn và độ mới.

## 11. Audit, reason và khả năng giải thích

Một quyết định policy nên có thể truy vết tới **căn cứ và phiên bản** được dùng, với dữ liệu nội bộ vừa đủ:

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-203",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "effect": "Permit",
  "policyId": "document.access.v1",
  "matchedRule": "update-owned-draft",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Các ID và thời gian là minh họa. Khi có impersonation/delegation, audit phải giữ riêng **actor thực** và **effective subject**. Khi action bị từ chối, có thể lưu internal reason `NOT_RESOURCE_OWNER`, `INVALID_TENANT_MEMBERSHIP` hoặc `STEP_UP_REQUIRED`.

**Đừng đưa reason nội bộ đầy đủ tới người gọi không có quyền.** Ví dụ phản hồi “Bạn không phải owner của tài liệu `D-101` thuộc tenant `T-B`” có thể làm lộ tài liệu tồn tại và chủ sở hữu. Response công khai có thể chỉ dùng `403` hoặc `404` kèm request ID, theo hợp đồng API.

Audit cần phân biệt:

- **Authorization effect:** Permit, Deny hoặc tình trạng không đánh giá được.
- **Execution outcome:** Succeeded, NotExecuted, Conflict hoặc Failed.

Một Permit hợp lệ nhưng câu SQL trả 0 hàng do phiên bản tài liệu thay đổi là **Permit + Conflict**, không phải Deny. Nếu có obligation audit bắt buộc, việc không lưu được audit phải được xử lý theo policy và không được cho phép side effect trái quy định.

## 12. Những lỗi hay gặp khi định nghĩa policy

| Sai lầm | Hệ quả | Cách thiết kế lại |
| --- | --- | --- |
| “User đã login thì được” | Nhầm authentication với authorization | Policy theo action/resource/context |
| “Role editor được sửa mọi tài liệu” | BOLA và cross-tenant | Thêm membership tenant và owner |
| Không có rule Deny thì cho phép | Endpoint mới tự mở quyền | Explicit allow + deny by default |
| Lấy owner/tenant từ body | Giả mạo thuộc tính, vượt tenant | Dữ liệu tin cậy từ server/PIP |
| Gộp `read/update/share/delete` thành `manage` | Mở quyền nhiều hơn nhu cầu | Action riêng theo tác động |
| Không định nghĩa trường nào được sửa | Mass assignment, đổi owner/status | Policy cấp thuộc tính và allowlist |
| Rule Permit từ RBAC lấn át tenant Deny | Bỏ qua biên tổ chức | Combining rõ ràng, kiểm thử rule xung đột |
| Thiếu định nghĩa lỗi PIP/PDP | Fail-open hoặc response không ổn định | Indeterminate/fail closed |
| Chỉ kiểm tra API đọc chi tiết | Lộ qua list, export, signed URL | Phân quyền ở mọi đường truy cập |
| Không quản lý version/rollout | Các PDP dùng policy khác nhau | PAP quản trị, version pinning, telemetry |
| Chỉ kiểm tra trước khi ghi | TOCTOU khi owner/status/role đổi | Conditional write, transaction/isolation |
| Audit chỉ ghi user hiệu lực | Không truy được actor khi impersonation | Ghi actor + effective subject |

## 13. Bài tập áp dụng: tự định nghĩa policy

Giả sử hệ thống quản lý chi phí có các vai trò `employee`, `manager` và `finance_approver` theo tenant:

- Employee được tạo yêu cầu thanh toán của chính mình trong dự án họ tham gia.
- Manager được duyệt yêu cầu `pending` của nhóm mình **trừ yêu cầu do chính họ tạo**.
- Finance approver được phê duyệt các yêu cầu ở trạng thái `manager_approved` trong hạn mức theo tiền tệ.
- Không vai trò nào được thao tác trên tenant khác.
- Nếu tài khoản/membership bị khóa hoặc dữ liệu quan trọng không lấy được thì không có Permit.

### Nhiệm vụ

1. Liệt kê action cụ thể thay cho một permission chung `expense.manage`.
2. Định nghĩa một policy `expense.managerApprove` gồm subject, action, resource, context và kết quả mặc định.
3. Xác định nguồn tin cậy của `managerId`, `createdBy`, `tenantId`, `status` và quan hệ nhóm.
4. Đề xuất ít nhất sáu test: cùng nhóm, khác nhóm, tự duyệt, khác tenant, trạng thái sai và PDP/PIP timeout.
5. Chỉ ra điều gì cần bảo vệ ở câu lệnh ghi và trong audit.

### Gợi ý lời giải

**Danh mục action** có thể gồm `expense.create`, `expense.read`, `expense.updateDraft`, `expense.submit`, `expense.managerApprove`, `expense.financeApprove`, `expense.reject` và `expense.export`.

Policy `expense.managerApprove` minh họa:

~~~text
PERMIT expense.managerApprove
  WHEN authenticated(subject)
   AND activeMembership(subject, expense.tenantId)
   AND role(subject, expense.tenantId) == manager
   AND expense.teamId thuộc tập nhóm subject đang quản lý
   AND expense.createdBy != subject.id
   AND expense.status == pending
   AND expense.tenantId == verifiedTenantForMembership

DEFAULT: DENY
~~~

| Test | Kết quả |
| --- | --- |
| Manager active, cùng tenant, quản lý nhóm, người khác tạo, pending | **Permit** |
| Manager active nhưng không quản lý nhóm yêu cầu | **Deny** |
| Manager cố duyệt yêu cầu chính mình tạo | **Deny** |
| Manager ở tenant khác | **Deny** |
| Yêu cầu đã approved/rejected | **Deny** |
| Membership bị suspended | **Deny** |
| PIP không lấy được quan hệ nhóm | **Không thực thi** |
| PDP timeout hoặc policy không có rule phù hợp | **Không thực thi** |

Khi thực thi, lệnh chuyển trạng thái phải ràng buộc `tenantId`, `status=pending`, phiên bản bản ghi và quan hệ nhóm theo cơ chế nhất quán phù hợp; audit ghi actor, resource, tenant, policy và kết quả. Cấp role manager không được tự động trao quyền financeApprove hoặc quyền phê duyệt của tenant khác.

## 14. Checklist hoàn tất bước định nghĩa policy

- [ ] Đã nêu rõ tài nguyên, action và tác động thực tế cần bảo vệ.
- [ ] Đã phân biệt authentication, assignment/grant, policy definition và enforcement.
- [ ] Mỗi action có điều kiện Permit cụ thể trên subject/resource/context.
- [ ] Role, membership, owner và tenant có nguồn dữ liệu tin cậy được ghi rõ.
- [ ] Các ranh giới object-level, multi-tenant và trạng thái nghiệp vụ được bao phủ.
- [ ] Không có rule phù hợp, lỗi PDP/PIP hoặc thiếu thuộc tính bắt buộc đều **không** mở quyền.
- [ ] Đã định nghĩa cách kết hợp policy, thứ tự/ưu tiên, obligations và exception hợp lệ.
- [ ] Có policy ID, phiên bản, chủ sở hữu, lịch sử thay đổi và quy trình phê duyệt.
- [ ] Có test Permit, Deny, NotApplicable/Indeterminate (nếu engine hỗ trợ), cross-tenant và owner.
- [ ] Có test cho create, update, share/transfer, list/export, bulk và job nền nếu ứng dụng dùng chúng.
- [ ] Có điểm thực thi server-side và điều kiện cập nhật chống TOCTOU.
- [ ] Có audit/tracing và kế hoạch rollout, rollback, thu hồi, invalidation cache.

## 15. Ghi nhớ

**Định nghĩa policy là chuyển yêu cầu quyền nghiệp vụ thành một quy tắc có thể thực thi và kiểm chứng.** Policy tốt xác định rõ **ai** (subject) được làm **gì** (action), trên **đối tượng nào** (resource), trong **điều kiện nào** (context), dựa trên RBAC, ABAC, ownership và tenant từ nguồn tin cậy. Chỉ **Permit cuối cùng hợp lệ** mới cho phép PEP thực hiện hành động; trường hợp thiếu rule hoặc lỗi đánh giá phải **deny by default / fail closed**. Policy còn phải được review, version hóa, kiểm thử, triển khai, audit và điều chỉnh theo vòng đời — không chỉ là một câu `if` trong handler.
