# Owner relationship: quan hệ sở hữu trong phân quyền dựa trên quan hệ

Lan tạo tài liệu D-17 trong dự án P-10 của tenant A. Lan được phép sửa bản nháp và xem nội dung tài liệu. Bình cùng dự án có role `editor`, nhưng **không phải chủ sở hữu D-17**. Nếu nghiệp vụ quy định chỉ chủ sở hữu mới được chia sẻ hoặc chuyển quyền sở hữu, Bình không thể thực hiện hai thao tác đó chỉ vì mang role editor.

Một ngày sau, Lan chuyển D-17 cho Mai phụ trách. Nếu API chỉ nhận `ownerId` từ JSON rồi cập nhật database mà không kiểm tra người chuyển, người nhận, tenant, điều kiện phê duyệt và tính nhất quán, một người dùng có thể **tự gán mình làm owner** để chiếm quyền điều khiển tài liệu.

**Owner relationship** là quan hệ thể hiện **chủ thể nào được ghi nhận là người sở hữu hoặc chịu trách nhiệm đối với một tài nguyên cụ thể**. Quan hệ này thường là một đầu vào quan trọng của **Relationship-Based Access Control (ReBAC)**, nhưng **quan hệ sở hữu không tự động đồng nghĩa mọi permission**.

Mục tiêu bài học: hiểu cách mô hình hóa, xác minh, sử dụng, thay đổi và thu hồi quan hệ owner một cách an toàn khi quyết định quyền theo **subject–action–resource–context**, kết hợp RBAC, ABAC, quyền cấp đối tượng, tenant isolation và thực thi tại server.

## 1. Quan hệ owner trong authorization là gì?

Trong mô hình ReBAC, chính sách dựa vào **đường quan hệ giữa chủ thể và tài nguyên**. Một quan hệ đơn giản có dạng:

```text
user:Lan --[owner]--> document:D-17
```

Hoặc biểu diễn dạng bộ ba/bộ bốn quan hệ:

```text
(document:D-17, owner, user:Lan)
(document:D-17, editor, user:Binh)
(project:P-10, member, user:Lan)
(project:P-10, member, user:Binh)
```

Ý nghĩa:

- **Subject:** `user:Lan` là chủ thể được xác thực và tra cứu từ nguồn có thẩm quyền.
- **Resource:** `document:D-17` là đối tượng cụ thể, không chỉ một loại tài liệu chung.
- **Relation:** `owner` cho biết Lan đang có quan hệ sở hữu D-17.
- **Action:** `document.read`, `document.update`, `document.share` và `document.transfer_owner` cần **quy tắc cho phép riêng**.
- **Context:** tenant, dự án, trạng thái tài liệu, phân loại nhạy cảm, thời điểm, phê duyệt và MFA có thể tiếp tục giới hạn hiệu lực quyền.

Một chính sách minh họa có thể quy định:

```text
document.read:
  owner OR editor OR người có quyền đọc theo dự án/ACL
  AND tenant/resource/context hợp lệ

document.update:
  (owner OR editor được cấp rõ)
  AND document.state == draft
  AND tenant/resource/context hợp lệ

document.share:
  owner
  AND document.classification != restricted
  AND người nhận hợp lệ
  AND các nghĩa vụ chia sẻ đã được thực hiện

document.transfer_owner:
  owner hoặc quản trị viên có thẩm quyền chuyển độc lập
  AND người nhận thuộc phạm vi được chấp nhận
  AND phê duyệt/MFA/kiểm toán theo policy
```

Các quy tắc trên là **ví dụ**, không phải đặc tính bắt buộc của mọi sản phẩm ReBAC. Một số sản phẩm cho editor chia sẻ; sản phẩm khác cho owner chỉ đọc nhưng không được xuất hoặc xóa. Cần xác định **owner trao cho những permission nào** thay vì dựa trên cách hiểu cảm tính của từ “sở hữu”.

## 2. Owner khác role, creator và tenant admin

Một lỗi thiết kế phổ biến là coi các khái niệm sau giống nhau:

| Khái niệm | Câu hỏi mà nó trả lời | Ví dụ |
| --- | --- | --- |
| **Creator / createdBy** | Ai đã tạo bản ghi ban đầu? | Lan tạo D-17 ngày 12/11 |
| **Owner relationship** | Hiện tại ai được ghi nhận là owner theo chính sách? | Mai sở hữu D-17 sau khi nhận bàn giao |
| **RBAC role** | Người dùng mang vai trò nào trong một phạm vi? | Bình là editor ở P-10 |
| **ACL / direct grant** | Ai được cấp action cụ thể trên resource? | Bình có quyền `document.read` trên D-17 |
| **Tenant membership** | Ai là thành viên tenant, đang có trạng thái gì? | Lan thuộc A, không thuộc B |
| **Tenant administrator** | Ai quản lý những chức năng được policy cho phép ở tenant? | Hạnh được quản lý membership của A |
| **Business owner / data steward** | Ai chịu trách nhiệm dữ liệu/quy trình ở góc nghiệp vụ? | Bộ phận Legal chịu trách nhiệm hợp đồng |
| **Storage owner / service account** | Tài khoản hạ tầng sở hữu file hoặc tiến trình? | `document-service` sở hữu object trong storage |

**`createdBy` không tự là `owner` hiện tại.** Sau chuyển giao, `createdBy` vẫn có thể là Lan trong lịch sử, nhưng quan hệ `owner` trở thành Mai. Nếu policy luôn dùng `createdBy` để cấp quyền, Lan có thể tiếp tục sửa tài liệu sau khi quyền đã được chuyển.

Tương tự, **owner của D-17 không phải tenant admin**. Được sở hữu một tài liệu không trao quyền cấp role toàn tenant, sửa policy, xem tài liệu của người khác hoặc truy cập tenant B.

### Ownership là dữ liệu nghiệp vụ hay quyền bảo mật?

Quan hệ owner vừa có thể là **một sự thật nghiệp vụ** (người chịu trách nhiệm duy trì tài liệu), vừa có thể là **căn cứ phân quyền**. Hãy tách rõ:

1. **Quan hệ lưu trữ:** hiện có cạnh `D-17#owner@Lan` hay `D-17#owner@Mai`?
2. **Định nghĩa permission:** quan hệ `owner` cho phép hành động nào?
3. **Điều kiện bổ sung:** action đó có bị hạn chế bởi tenant, classification, state, SoD hoặc policy khẩn cấp không?

Đặt `ownerId` trong database nhưng không dùng nó khi ra quyết định thì chưa tạo một chính sách owner-based. Ngược lại, cho mọi user tự sửa `ownerId` khiến dữ liệu quan hệ trở thành đường nâng quyền.

## 3. Owner trực tiếp, owner theo nhóm và quyền dẫn xuất

Không phải ứng dụng nào cũng có đúng một người owner cho mỗi tài nguyên.

| Mô hình | Biểu diễn | Khi nào phù hợp | Cảnh báo |
| --- | --- | --- | --- |
| **Single direct owner** | D-17 có một owner là Lan | Tài liệu cá nhân, bản nháp riêng | Chuyển giao phải nguyên tử, tránh không có owner trái ý định |
| **Multiple owners** | Lan và Mai cùng là owner | Đồng sở hữu theo nghiệp vụ | Cần xác định ai được chuyển/xóa owner khác |
| **Group owner** | Nhóm Legal sở hữu hợp đồng | Công việc theo phòng ban | Membership nhóm phải được xác minh và thu hồi |
| **Inherited owner relation** | Project owner có quyền quản trị document con theo policy | Quản trị kho tài liệu theo dự án | Không mặc định quyền cha áp dụng lên mọi con |
| **Delegated permission** | Owner cấp quyền đọc cho Bình | Chia sẻ hạn chế action, thời gian | Người được chia sẻ **không trở thành owner** |
| **Organization-level stewardship** | Data steward được xem xét chính sách dữ liệu | Quản trị tuân thủ | Trách nhiệm nghiệp vụ không mặc nhiên cấp mọi quyền dữ liệu |

Ví dụ một sơ đồ ReBAC:

```mermaid
flowchart TD
    T["Tenant A"] --> P["Project P-10"]
    P --> D["Document D-17"]
    L["User Lan"] -- "owner" --> D
    B["User Bình"] -- "editor" --> D
    G["Group Legal"] -- "project member" --> P
    M["User Mai"] -- "group member" --> G
    P -. "parent; chỉ kế thừa nếu policy định nghĩa" .-> D
```

Một đường quan hệ như `Mai → Group Legal → Project P-10 → Document D-17` chỉ tạo quyền nếu **policy cho phép phép dẫn xuất tương ứng**. Sự tồn tại của một đường trên đồ thị không đồng nghĩa đã có Permit.

### Cú pháp quan hệ và permission dẫn xuất

Một số mô hình policy theo đồ thị biểu diễn cạnh như:

```text
document:D-17#owner@user:Lan
document:D-17#editor@user:Binh
project:P-10#member@user:Mai
document:D-17#parent@project:P-10
```

Và định nghĩa minh họa:

```text
permission read  = owner OR editor OR (parent.member nếu visibility=project)
permission edit  = owner OR editor
permission share = owner
```

Đây là **ký pháp minh họa về quan hệ**, không có nghĩa công cụ ReBAC nào cũng chấp nhận cú pháp này hoặc kết hợp điều kiện ABAC theo cách giống nhau. Khi sử dụng một engine cụ thể, phải xác minh semantics của quan hệ, kế thừa, điều kiện, xóa cạnh và tính nhất quán dữ liệu.

## 4. Tenant boundary và quyền trên đối tượng luôn phải được kiểm tra

Lan là owner D-17 ở tenant A. Lan không tự trở thành owner một D-17 khác ở tenant B, dù hai tenant tình cờ dùng cùng chuỗi ID hiển thị.

Một quyết định an toàn cần xác minh:

1. Subject đã được xác thực, tài khoản/membership còn hợp lệ.
2. Document thực thuộc tenant và project nào **theo database**.
3. Quan hệ owner liên kết với **đúng document và tenant**.
4. Actor còn được sử dụng quan hệ đó theo policy hiện tại.
5. Action yêu cầu nằm trong tập permission được owner cấp.
6. Classification, trạng thái, thời điểm và nghĩa vụ bắt buộc đáp ứng yêu cầu.

Không nhận các trường sau từ client làm bằng chứng:

```json
{
  "documentId": "D-17",
  "tenantId": "tenant-A",
  "ownerId": "user-lan",
  "isOwner": true,
  "canTransfer": true
}
```

Client có thể sửa JSON tùy ý. `ownerId` trong payload chỉ có thể là **dữ liệu yêu cầu** trong một API chuyên biệt, chẳng hạn “muốn chuyển owner cho ai”; không được tự biến thành **quan hệ đã được xác minh**.

### Owner trên cha không tự có mọi quyền trên con

```text
Tenant A → Project P-10 → Folder F-7 → Document D-17 → Attachment A-3
```

Owner của P-10 có thể được phép quản lý danh sách thành viên dự án nhưng **không** tự có quyền đọc attachment A-3 mang nhãn `restricted`. Owner của document có thể được sửa nội dung document nhưng không được tải file đính kèm đã bị khóa pháp lý.

Nếu policy quy định kế thừa quyền, cần xác định **relation nào được kế thừa, action nào, bao nhiêu cấp, điều kiện chặn kế thừa, tenant boundary và tác động khi di chuyển tài nguyên**.

Một link cũ tới D-17 không chứng minh quan hệ owner vẫn đúng sau khi D-17 được chuyển sang project khác hoặc sau khi ownership bị thu hồi.

## 5. Tạo resource: xác định owner từ server

Khi người dùng tạo tài liệu:

```http
POST /tenants/A/projects/P-10/documents
Content-Type: application/json

{
  "title": "Kế hoạch quý IV",
  "ownerUserId": "user-admin",
  "tenantId": "tenant-B"
}
```

Nếu API tự động lưu mọi field vào database, người dùng có thể giả mạo ownership hoặc tenant ngay lúc tạo.

Quy trình mẫu:

1. Xác thực principal, xác minh membership trong tenant và project.
2. Kiểm tra action `document.create` và điều kiện dự án.
3. Validate nội dung có thể tạo; **không chấp nhận** `ownerUserId`, `tenantId`, `createdBy` từ body ở endpoint thông thường.
4. Tạo document trong tenant/project đã xác minh.
5. Tạo cạnh owner cho principal đã xác thực **hoặc người nhận được policy tạo hộ cho phép**, trong cùng transaction.
6. Ghi sự kiện audit và outbox bắt buộc; commit xong mới trả ID.
7. Với hệ thống đồng bộ quan hệ ngoài database, xác định trạng thái hiệu lực rõ ràng, không báo sai quyền đã được cấp.

```ts
const documentDraft = {
  tenantId: verifiedProject.tenantId,
  projectId: verifiedProject.id,
  title: validatedTitle,
  createdByUserId: authenticatedPrincipal.id,
};

const ownerRelation = {
  documentId: newDocument.id,
  tenantId: verifiedProject.tenantId,
  subjectId: authenticatedPrincipal.id,
  relation: "owner" as const,
};
```

Một nghiệp vụ “trợ lý tạo tài liệu thay quản lý” cần thêm action `document.create_for_other` hoặc policy delegation cụ thể. Không mặc định cho phép đổi người sở hữu chỉ vì client có thể truyền `ownerId`.

## 6. Chính sách owner cần được kết hợp với RBAC/ABAC như thế nào?

Giả định hệ thống tài liệu nhiều tenant:

- User phải là **thành viên active của tenant A và project của tài liệu**.
- Có quan hệ `owner` trực tiếp, `editor` trực tiếp, hoặc quyền đọc qua membership dự án khi document có visibility `project`.
- Owner được `document.read`, `document.update` khi document ở `draft` và `document.share` khi classification không phải `restricted`.
- Editor được `document.read` và `document.update` khi `draft`.
- Project viewer được `document.read` nếu tài liệu có visibility `project`.
- `document.transfer_owner` yêu cầu owner, target hợp lệ cùng tenant/project, phê duyệt chuyển và MFA mới theo mức rủi ro ví dụ.
- Mọi action đều phải tuân classification/clearance và tenant isolation.
- Dữ liệu quan hệ, membership, approval, bằng chứng MFA đến từ **server hoặc dịch vụ tin cậy**, không từ body.

| User và quan hệ | Action | Trạng thái/ngữ cảnh | Kết quả |
| --- | --- | --- | --- |
| Lan là owner D-17 | `document.read` | Đúng tenant, clearance đủ | ALLOW |
| Lan là owner D-17 | `document.update` | D-17 đang draft | ALLOW |
| Lan là owner D-17 | `document.update` | D-17 đã locked | **DENY** |
| Bình là editor D-17 | `document.update` | D-17 đang draft | ALLOW theo policy |
| Bình chỉ là project viewer | `document.update` | D-17 visibility project | **DENY** |
| Mai là project viewer | `document.read` | D-17 visibility project | ALLOW nếu clearance đủ |
| Mai là project viewer | `document.read` | D-17 visibility private | **DENY** nếu không có quan hệ riêng |
| Lan là owner D-17 | `document.share` | D-17 restricted | **DENY** theo policy |
| Lan là owner D-17 | `document.transfer_owner` | Chưa có approval/MFA hợp lệ | **Không thực hiện chuyển** |
| Lan owner ở A | Bất kỳ action trên D-20 thuộc B | Cross-tenant | **DENY** |

**Owner relationship** là một điều kiện cấp quyền có ý nghĩa, không phải tấm vé bỏ qua mọi điều kiện của ABAC. Nếu tài liệu bị khóa theo chính sách pháp lý, owner cũng có thể bị chặn `update` hoặc `delete`.

### Separation of Duties và owner

Người tạo yêu cầu thanh toán có thể đồng thời là owner của bản ghi nhưng **không được tự phê duyệt yêu cầu đó**. Đối với hành động `approve`, policy maker–checker cần ưu tiên:

```text
owner(invoice) không suy ra invoice.approve

ALLOW invoice.approve khi:
  subject có approver role và scope
  AND invoice.state == submitted
  AND subject.id != invoice.submittedBy
  AND các điều kiện hạn mức/approval khác hợp lệ
```

Không nên thiết kế “owner được mọi action”, vì nó có thể vô hiệu hóa phân tách trách nhiệm hoặc cơ chế phê duyệt độc lập.

## 7. PDP và PEP: tra quan hệ thật trước khi thực thi

**Policy Decision Point (PDP)** đánh giá owner và các quan hệ khác. **Policy Enforcement Point (PEP)** bảo đảm handler không thực hiện action trước khi có quyết định cho phép hợp lệ.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as API / PEP
    participant DB as Resource + relationships
    participant PDP as Policy decision
    U->>API: PATCH /documents/D-17
    API->>API: Xác thực principal và action
    API->>DB: Nạp document thật, tenant, membership, owner/editor
    DB-->>API: Dữ liệu đã xác minh
    API->>PDP: subject + document.update + document + relations + context
    alt Không có quyền hoặc lỗi đánh giá
        PDP-->>API: DENY / INDETERMINATE
        API-->>U: Không sửa; 403/404/lỗi phù hợp
    else PERMIT
        PDP-->>API: PERMIT với nghĩa vụ nếu có
        API->>DB: Transaction, kiểm tra version và quyền cần thiết
        alt Commit thành công
            DB-->>API: Đã cập nhật
            API-->>U: Kết quả chỉ chứa field được phép
        else Conflict/lỗi
            DB-->>API: Rollback
            API-->>U: Lỗi/conflict, không báo thành công
        end
    end
```

Cần xác định **PDP được dùng ở mọi đường có thể thực hiện action**: REST, GraphQL, RPC, WebSocket, file download, bulk export, job nền và truy vấn danh sách. Chỉ ẩn nút “Share” trên frontend không ngăn người dùng gọi API trực tiếp.

## 8. TypeScript: quyết định quyền bằng owner relationship

Phần này xây dựng **pseudocode TypeScript độc lập framework**. Một ứng dụng thật cần kiểm tra dữ liệu từ HTTP, database và policy service tại runtime.

### 8.1. Kiểu dữ liệu và nguồn quan hệ

```ts
type Action =
  | "document.read"
  | "document.update"
  | "document.share"
  | "document.transfer_owner";

type Role = "viewer" | "editor" | "manager";
type Clearance = "internal" | "restricted";

type Membership = {
  userId: string;
  tenantId: string;
  projectId: string;
  role: Role;
  clearance: Clearance;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  visibility: "private" | "project";
  classification: Clearance;
  state: "draft" | "locked";
  version: number;
};

type VerifiedRelation = {
  documentId: string;
  tenantId: string;
  subjectId: string;
  relation: "owner" | "editor";
  status: "active" | "revoked";
  version: number;
};

type VerifiedTransferTarget = {
  userId: string;
  tenantId: string;
  projectId: string;
  active: boolean;
};

type Context = {
  nowMs: number;
  sessionMfaAtMs: number | null;
  transferApproved: boolean;
  requestedTransferTargetId: string | null;
  target: VerifiedTransferTarget | null;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const CLASSIFICATION_LEVEL: Record<Clearance, number> = {
  internal: 0,
  restricted: 1,
};

const TRANSFER_MFA_MAX_AGE_MS = 5 * 60 * 1000;
const deny = (reason: string): Decision => ({
  effect: "DENY", reason,
});
```

`VerifiedRelation` mô tả cạnh **được nạp từ nguồn quan hệ có thẩm quyền**; không phải client gửi `{ relation: "owner" }`. `VerifiedTransferTarget` phải được truy vấn theo user đích và tenant/project thực. Tên `Verified...` chỉ là **hợp đồng thiết kế**, không tự tạo độ tin cậy nếu caller xây đối tượng từ JSON chưa kiểm chứng.

Ví dụ này mô hình hóa một owner trực tiếp trên mỗi document; đa chủ sở hữu hoặc group owner cần policy và invariant riêng, không nên thêm tùy tiện bằng cách sửa một trường kiểu.

### 8.2. Hàm policy theo quan hệ và action

```ts
function authorizeDocument(input: {
  actorId: string;
  membership: Membership | null;
  document: Document | null;
  relations: readonly VerifiedRelation[];
  action: Action;
  context: Context;
}): Decision {
  const {
    actorId, membership, document, relations, action, context,
  } = input;

  if (!membership || !membership.active || !document ||
      membership.userId !== actorId) {
    return deny("SUBJECT_OR_RESOURCE_INVALID");
  }

  if (membership.tenantId !== document.tenantId ||
      membership.projectId !== document.projectId) {
    return deny("TENANT_OR_PROJECT_MISMATCH");
  }

  const userLevel = CLASSIFICATION_LEVEL[membership.clearance];
  const resourceLevel = CLASSIFICATION_LEVEL[document.classification];
  if (userLevel === undefined || resourceLevel === undefined ||
      userLevel < resourceLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  // Chỉ quan hệ đang active trên đúng document/tenant/user có hiệu lực.
  const hasRelation = (relation: VerifiedRelation["relation"]) =>
    relations.some((r) =>
      r.relation === relation &&
      r.status === "active" &&
      r.documentId === document.id &&
      r.tenantId === document.tenantId &&
      r.subjectId === actorId
    );

  const isOwner = hasRelation("owner");
  const isEditor = hasRelation("editor");
  const isProjectReader = document.visibility === "project" &&
    ["viewer", "editor", "manager"].includes(membership.role);

  if (action === "document.read") {
    if (isOwner || isEditor || isProjectReader) {
      return { effect: "ALLOW", reason: "POLICY_MATCHED" };
    }
    return deny("READ_RELATION_NOT_GRANTED");
  }

  if (action === "document.update") {
    if (document.state !== "draft") {
      return deny("DOCUMENT_LOCKED");
    }
    if (isOwner || isEditor) {
      return { effect: "ALLOW", reason: "POLICY_MATCHED" };
    }
    return deny("EDIT_RELATION_NOT_GRANTED");
  }

  if (action === "document.share") {
    if (!isOwner) return deny("ONLY_OWNER_CAN_SHARE");
    if (document.classification === "restricted") {
      return deny("RESTRICTED_SHARE_FORBIDDEN");
    }
    // Quyền share còn phải kiểm tra người nhận, scope và grant cụ thể
    // ở action provisioning; không tự ghi ACL từ body client.
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  if (action === "document.transfer_owner") {
    if (!isOwner) return deny("ONLY_OWNER_CAN_TRANSFER");
    if (document.state === "locked") {
      return deny("DOCUMENT_LOCKED");
    }
    if (!context.transferApproved) {
      return deny("TRANSFER_APPROVAL_REQUIRED");
    }

    const target = context.target;
    if (!target || !target.active ||
        target.tenantId !== document.tenantId ||
        target.projectId !== document.projectId ||
        target.userId !== context.requestedTransferTargetId ||
        target.userId === actorId) {
      return deny("INVALID_TRANSFER_TARGET");
    }

    if (!Number.isSafeInteger(context.nowMs) ||
        context.nowMs <= 0 ||
        context.sessionMfaAtMs === null ||
        !Number.isSafeInteger(context.sessionMfaAtMs) ||
        context.sessionMfaAtMs > context.nowMs ||
        context.nowMs - context.sessionMfaAtMs >
          TRANSFER_MFA_MAX_AGE_MS) {
      return deny("RECENT_MFA_REQUIRED");
    }

    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Điểm mấu chốt:**

1. Quan hệ được so với **document ID và tenant ID thực**, không chỉ `actorId`.
2. Owner không tự vượt clearance, membership hoặc project scope.
3. Editor không được share hoặc transfer chỉ vì có quyền update.
4. Một `viewer` của project chỉ đọc tài liệu `visibility=project`; tài liệu private cần quan hệ riêng.
5. Được đọc không đồng nghĩa được update, được share không đồng nghĩa được cấp role admin.
6. MFA/approval và người nhận phải được **server xác minh** khi chuyển owner.
7. Action không nhận diện hoặc dữ liệu không đủ không được tự trở thành Allow.

Hàm trên chỉ đánh giá **các điều kiện cốt lõi**. Khi thực hiện `document.share`, PEP/phần provisioning phải kiểm tra cụ thể **người nhận, permission được chia sẻ, thời hạn và các nghĩa vụ cấp quyền**; chỉ dùng Permit của `document.share` rồi ghi ACL tùy ý từ client sẽ là lỗi bảo mật. Tương tự, nếu policy cấm thay owner trong trạng thái pháp lý khác, cần thêm rule chứ không dựa vào tên role.

## 9. SQL: kiểm tra quan hệ owner ở đúng tenant/document

Giả định các bảng:

```text
documents(id, tenant_id, project_id, state, classification, version)
project_memberships(user_id, tenant_id, project_id, active, role)
document_relations(id, document_id, tenant_id, relation, subject_id, status, version)
```

Một query nguy hiểm:

```sql
-- Không đủ: biết document ID mà không xác minh owner/tenant.
SELECT *
FROM documents
WHERE id = :documentId;
```

Một truy vấn kiểm tra **owner đang active của actor** trên document trong tenant/project:

```sql
SELECT
  d.id,
  d.tenant_id,
  d.project_id,
  d.state,
  d.classification,
  d.version,
  dr.id AS owner_relation_id,
  dr.version AS owner_relation_version
FROM documents AS d
JOIN document_relations AS dr
  ON dr.document_id = d.id
 AND dr.tenant_id = d.tenant_id
 AND dr.relation = 'owner'
 AND dr.status = 'active'
 AND dr.subject_id = :verifiedActorId
JOIN project_memberships AS m
  ON m.user_id = :verifiedActorId
 AND m.tenant_id = d.tenant_id
 AND m.project_id = d.project_id
 AND m.active = TRUE
WHERE d.id = :documentId
  AND d.tenant_id = :verifiedTenantId
  AND d.project_id = :verifiedProjectId;
```

Query trên xác minh đường liên kết cơ bản. **Nó chưa chứng minh ALLOW cho mọi action.** Cần tiếp tục kiểm tra `document.state`, classification/clearance, approval, MFA và rule riêng của `document.update/share/transfer_owner`.

Các khóa `:verifiedActorId`, `:verifiedTenantId` và `:verifiedProjectId` phải đến từ danh tính và phạm vi đã được server xác minh. ID resource do client chọn là **đầu vào tra cứu**, không tự cấp quyền.

### Tránh trường hợp OR làm lọt ngoài tenant

```sql
-- SAI: nhánh owner không được ràng buộc tenant rõ ràng.
WHERE d.tenant_id = :tenantId AND m.role = 'editor'
   OR dr.subject_id = :userId;
```

Do độ ưu tiên toán tử, nhánh `OR` có thể cho phép một relation không đúng phạm vi bỏ qua điều kiện tenant. Phải thiết kế các điều kiện có **scope chung**, dấu ngoặc đúng, và test trường hợp cùng ID/role ở tenant khác.

Database foreign key và unique constraint cũng quan trọng: tránh relation trỏ tới document đã bị xóa, duplicate owner trái chính sách hoặc relation tenant A gắn document tenant B. Với hệ thống nhiều tenant, một constraint tham chiếu kết hợp theo `(tenant_id, document_id)` có thể bảo vệ tính nhất quán ở tầng lưu trữ.

## 10. Chuyển owner là action riêng, không phải PATCH tùy ý

Một lỗ hổng dễ bị bỏ sót:

```http
PATCH /documents/D-17
Content-Type: application/json

{
  "title": "Kế hoạch mới",
  "ownerUserId": "user-attacker"
}
```

Nếu endpoint update chung cho phép sửa `ownerUserId`, attacker có thể tự cấp quan hệ owner. Cần **cấm mass assignment field sở hữu** và sử dụng action chuyên biệt:

```http
POST /tenants/A/projects/P-10/documents/D-17/transfer-owner
Content-Type: application/json

{ "newOwnerUserId": "user-mai", "approvalRequestId": "AR-77" }
```

**Request này chỉ thể hiện ý định**, không phải bằng chứng `AR-77` đã được duyệt hoặc Mai thuộc project. Server phải tải approval và membership đáng tin cậy.

### Vòng đời chuyển owner

```mermaid
stateDiagram-v2
    [*] --> owned_by_lan
    owned_by_lan --> transfer_requested: yêu cầu chuyển sang Mai
    transfer_requested --> rejected: không đủ điều kiện
    transfer_requested --> approved: reviewer hợp lệ phê duyệt
    approved --> owned_by_mai: transaction thay quan hệ
    approved --> failed: conflict / lưu thất bại
    failed --> approved: retry được phân quyền
    rejected --> owned_by_lan: giữ nguyên owner
```

Chuyển giao cần có thời điểm hiệu lực rõ: sau commit, owner cũ không còn quyền được **dẫn xuất từ quan hệ owner**. Owner cũ có thể vẫn giữ quyền khác nếu còn một grant `editor` độc lập; muốn thu hồi toàn bộ quyền phải kiểm tra và xử lý **những quan hệ khác**, không chỉ xóa một cạnh.

### TypeScript PEP cho transfer owner

```ts
// Pseudocode. Các helper DB/auth/approval do ứng dụng định nghĩa.
async function transferDocumentOwnerEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const targetUserId = parseUserId(request.body.newOwnerUserId);
  const approvalRequestId = parseApprovalId(
    request.body.approvalRequestId,
  );
  if (!targetUserId || !approvalRequestId) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      // Khóa document, owner relation và dữ liệu liên quan theo
      // chiến lược nhất quán đã định nghĩa.
      const document = await tx.documents.findForUpdate({
        id: request.params.documentId,
        tenantId: request.params.tenantId,
        projectId: request.params.projectId,
      });
      if (!document) return notFound();

      const membership = await tx.memberships.findActiveForUpdate({
        userId: principal.id,
        tenantId: document.tenantId,
        projectId: document.projectId,
      });

      const relations = await tx.relations.findForDocumentForUpdate({
        documentId: document.id,
        tenantId: document.tenantId,
      });

      const target = await tx.memberships.loadVerifiedTransferTarget({
        userId: targetUserId,
        tenantId: document.tenantId,
        projectId: document.projectId,
      });

      // Không tin ID approval là bằng chứng đã duyệt.
      const approved = await tx.approvals.verifyTransfer({
        requestId: approvalRequestId,
        actorId: principal.id,
        documentId: document.id,
        currentOwnerId: principal.id,
        newOwnerId: targetUserId,
        tenantId: document.tenantId,
      });

      const session = await loadTrustedSessionAssurance(principal);
      const decision = authorizeDocument({
        actorId: principal.id,
        membership,
        document,
        relations,
        action: "document.transfer_owner",
        context: {
          nowMs: Date.now(),
          sessionMfaAtMs: session.lastVerifiedMfaAtMs,
          transferApproved: approved,
          requestedTransferTargetId: targetUserId,
          target,
        },
      });
      if (decision.effect !== "ALLOW") return forbidden();

      const priorOwner = relations.find((r) =>
        r.relation === "owner" &&
        r.status === "active" &&
        r.subjectId === principal.id
      );
      if (!priorOwner) return conflict();

      // Một câu lệnh DB/transaction phải thay owner nguyên tử.
      // Ràng buộc unique/điều kiện version chống hai owner trái policy.
      const changed = await tx.relations.replaceSingleOwner({
        documentId: document.id,
        tenantId: document.tenantId,
        expectedOwnerRelationVersion: priorOwner.version,
        oldOwnerId: principal.id,
        newOwnerId: targetUserId,
      });
      if (changed !== 1) throw new Error("STALE_OWNER_RELATION");

      await tx.audit.insert({
        actorId: principal.id,
        action: "document.transfer_owner",
        documentId: document.id,
        tenantId: document.tenantId,
        oldOwnerId: principal.id,
        newOwnerId: targetUserId,
        approvalRequestId,
        result: "SUCCESS",
      });

      await tx.outbox.insert({
        type: "document.owner_transferred",
        documentId: document.id,
        tenantId: document.tenantId,
        newOwnerId: targetUserId,
      });

      return ok({ documentId: document.id });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

**Đây là pseudocode**, không phải API của ORM hay framework cụ thể. Trong production:

- `replaceSingleOwner` phải giữ invariant **chỉ một owner active** nếu sản phẩm chọn single-owner, hoặc dùng quy tắc rõ ràng cho multi-owner.
- Approval phải được ràng buộc **đúng actor, document, owner cũ, người nhận, tenant, revision và thời hạn**; không dùng một ticket “approved” cho thao tác khác.
- Nếu chính sách yêu cầu người phê duyệt độc lập, phải kiểm tra SoD bằng danh tính đáng tin và xử lý việc một người dùng nhiều tài khoản.
- Transaction cần bảo đảm membership, ownership và approval không bị đổi trái chính sách trước commit; chỉ khóa document có thể chưa đủ.
- Audit/outbox bắt buộc phải nhất quán với transfer; không ghi sự kiện “đã chuyển” nếu transaction rollback.
- Retry phải idempotent, không chuyển owner hai lần từ một phê duyệt hoặc từ bản ghi quan hệ cũ.
- Khi quyền nằm ở policy graph/service ngoài DB, cần cơ chế đồng bộ trạng thái và kiểm tra kết quả, không báo owner mới đã có hiệu lực nếu cập nhật chưa hoàn tất.

Đặc biệt, **đổi owner không phải một trường được phép PATCH** của `document.update`. Nếu muốn hỗ trợ transfer không có approval cho một số tài liệu ít nhạy cảm, đó phải là **chính sách riêng được review và kiểm thử**, không phải bỏ qua kiểm tra khi service approval lỗi.

## 11. Revocation, quan hệ cũ và tính nhất quán

Một quyền owner có thể đổi tại T2 trong khi request đã được cho phép tại T1:

```text
T1: Lan còn owner D-17, PDP trả PERMIT cho document.update.
T2: Ownership D-17 được chuyển sang Mai.
T3: Handler của request T1 vẫn UPDATE D-17 theo Permit cũ.
```

Nếu policy yêu cầu quyền còn hiệu lực ở thời điểm commit, hệ thống phải giải quyết **time-of-check to time-of-use (TOCTOU)**:

- Dùng transaction/khóa và version của relation, document và membership phù hợp.
- Xác minh lại chủ thể còn owner hoặc editor ngay trước thao tác ghi nếu contract yêu cầu.
- Câu lệnh ghi có điều kiện phải gắn với tài nguyên và trạng thái đã được kiểm tra.
- Khi conflict, rollback/retry **kèm đánh giá quyền mới**, không tiếp tục dựa trên Permit cũ.
- Với job nền, kiểm tra grant/ownership tại thời điểm worker thực thi theo chính sách.

**Cache owner relation** cũng là điểm rủi ro. Nếu Lan không còn owner nhưng cache vẫn lưu `D-17#owner@Lan`, Lan có thể tiếp tục sửa tài liệu. Cần TTL, invalidation, version/epoch hoặc cơ chế nhất quán phù hợp với rủi ro action.

### Không suy quyền vĩnh viễn từ event cũ

Một sự kiện `DOCUMENT_CREATED_BY_LAN` hay `OWNER_TRANSFERRED_TO_MAI` trong audit là bằng chứng lịch sử; nó không thay thế **quan hệ owner đang active hiện tại**. Quyền phải dựa trên nguồn dữ liệu có thẩm quyền tại thời điểm được yêu cầu, với chiến lược nhất quán rõ ràng.

### Owner bị vô hiệu hóa hoặc rời tenant

Nếu owner rời tổ chức:

1. Membership inactive phải được PEP tôn trọng ngay theo chính sách.
2. Xác định ai có quyền **reassign orphaned documents**.
3. Reassignment quản trị phải có action riêng, scope, approval/audit.
4. Tránh để service account đặc quyền cao tùy tiện chiếm ownership “để hệ thống vẫn chạy”.
5. Rà soát grant và link chia sẻ được owner cũ cấp nếu nghiệp vụ yêu cầu.

Một tài liệu không có owner có thể cần trạng thái `unassigned`, hàng chờ bàn giao hoặc người chịu trách nhiệm nhóm. **Không dùng `ownerId=null` như điều kiện tự động cho phép mọi thành viên sửa.**

## 12. List, search, bulk, field và descendant authorization

Owner relationship thường được dùng trong bộ lọc danh sách:

```sql
-- Danh sách document mà actor đang là owner trong tenant.
SELECT d.id, d.project_id, d.title
FROM documents AS d
JOIN document_relations AS r
  ON r.document_id = d.id
 AND r.tenant_id = d.tenant_id
 AND r.relation = 'owner'
 AND r.status = 'active'
WHERE r.subject_id = :verifiedActorId
  AND d.tenant_id = :verifiedTenantId
ORDER BY d.id
LIMIT :pageSize;
```

Truy vấn này chỉ xác định tập document có quan hệ owner. Nếu có điều kiện classification, membership, trạng thái hoặc tạm khóa truy cập, chúng vẫn phải được áp dụng trước khi phát dữ liệu. Với tài nguyên có quyền đọc qua viewer/editor/group, danh sách đầy đủ cần kết hợp các nguồn quyền **đúng scope**.

Các điểm dễ bị bỏ sót:

| Đường truy cập | Vì sao owner check chưa đủ? |
| --- | --- |
| `GET /documents/:id` | Owner có thể bị chặn bởi tenant/clearance hoặc tình trạng resource |
| `GET /documents` / search | Bộ lọc owner phải kết hợp membership, classification và phân trang |
| `POST /documents/bulk-export` | Một Permit trên D-17 không cho phép xuất cả lô |
| `GET /documents/:id/attachments` | Owner tài liệu không tự có quyền với file nhạy cảm nếu policy khác |
| `GET /documents/:id/versions` | Phiên bản cũ có thể chứa field bí mật hoặc owner khác |
| `PATCH /documents/:id` | Mass assignment `ownerId` và field nhạy cảm có thể vượt quyền |
| GraphQL `document.owner` | Có thể làm lộ danh tính owner khi caller không có quyền biết |
| Worker PDF/CSV | Service account có thể bỏ qua subject và owner hiện tại |
| Signed download URL | Link phát trước khi thu hồi ownership có thể còn dùng được |
| Shared cache | Payload cho owner có thể lộ sang viewer nếu cache key không đúng |

Một API chỉ bỏ trường `ownerId` khỏi response không bảo vệ được các hành động update/share/transfer. Ngược lại, hiển thị owner công khai cũng cần có chính sách riêng nếu đó là metadata nhạy cảm.

### Quyền đối với dữ liệu con

Nếu owner D-17 có quyền đọc attachment, phải bảo đảm attachment thực sự thuộc D-17, thuộc đúng tenant và có classification phù hợp. Không tin `documentId` trong URL nếu file thực thuộc document khác. Khi xóa hoặc chuyển owner của cha, cần đánh giá tác động đến các child ACL, owner cache và signed URL đã cấp.

## 13. Những lỗi bảo mật liên quan owner relationship

| Lỗi | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Tin `isOwner=true` do client gửi | User tự nhận quan hệ owner | Tra quan hệ từ server/database đáng tin |
| Dùng `createdBy` làm owner mãi mãi | Người tạo giữ quyền sau chuyển giao | Quan hệ owner active riêng, createdBy chỉ cho lịch sử |
| Cho user PATCH `ownerId` | Chiếm quyền tài liệu, nâng quyền | Action transfer chuyên biệt và field allowlist |
| Kiểm tra owner nhưng không kiểm tra tenant | Vượt ranh giới tenant | Gắn relation với document/tenant thực |
| Coi owner có mọi permission | Owner tự approve, xóa, export trái policy | Ma trận action và điều kiện ABAC/SoD |
| Coi project owner có mọi quyền child | Lộ attachment/comment restricted | Kế thừa tường minh, kiểm tra object và field |
| Group owner nhưng không kiểm tra membership | Người đã rời nhóm tiếp tục truy cập | Membership active, cache invalidation |
| Cấp share đồng nghĩa thêm owner | Người được chia sẻ chiếm quyền | Quan hệ `viewer/editor` khác `owner` |
| Transfer không kiểm tra target membership | Chuyển tài liệu sang user tenant khác | Validate user, tenant, project, trạng thái |
| Approval không gắn revision hoặc người nhận | Đổi target sau khi được duyệt | Binding approval với nội dung/phiên bản |
| Có hai owner trái invariant single-owner | Hai người cùng quản trị ngoài ý định | Transaction, unique constraint, conflict handling |
| Owner cũ còn trong cache | Tiếp tục cập nhật sau chuyển owner | TTL/invalidation/version thích hợp |
| Reparent nhưng không rà soát quan hệ | Quyền owner từ project cũ còn áp | Chính sách move và recalc quan hệ |
| Chỉ bảo vệ REST nhưng bỏ GraphQL/job | Bypass action owner check | PEP ở ranh giới thực thi |
| PDP/relationship store lỗi thì fallback public | Sự cố biến thành Permit | Deny by default/fail closed |
| Query list chỉ lọc owner, không lọc classification | Lộ metadata không được phép đọc | Policy đầy đủ trước serialize/count |
| Log ghi token hoặc nội dung tài liệu | Audit trở thành kho dữ liệu nhạy cảm | Chỉ ghi metadata, hạn chế quyền truy cập |

### 403, 404 và lỗi hệ thống

Một tài liệu sai tenant có thể trả `404` theo hợp đồng để không tiết lộ sự tồn tại; một actor đã xác thực nhưng không có quyền có thể nhận `403`. Nếu relationship store hoặc PDP lỗi, dùng phản hồi lỗi dịch vụ phù hợp (chẳng hạn `503`) và **không thực thi action**. Đừng chuyển việc không đọc được owner thành `owner = everyone` hoặc `defaultAllow = true`.

## 14. Kiểm thử owner relationship: positive, negative và fault injection

Một bộ test nên có nhiều người, nhiều document, hai tenant và một chuyển giao ownership thật.

Fixture:

```text
Tenant A / Project P-10
  Lan: member active, clearance restricted
  Bình: member active, clearance internal
  Mai: member active, clearance restricted
  An: member active, clearance internal

D-17: tenant A, P-10, private, internal, draft
  owner = Lan, editor = Bình
D-18: tenant A, P-10, project-visible, internal, draft
  owner = Mai
D-19: tenant A, P-10, private, restricted, locked
  owner = Lan

Tenant A / Project P-20
  D-20: owner = An
Tenant B / Project P-30
  D-30: owner = Người khác ở B
```

| Ca | Yêu cầu | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan đọc D-17 mình sở hữu | ALLOW |
| 2 | Lan cập nhật D-17 đang draft | ALLOW |
| 3 | Bình có quan hệ editor cập nhật D-17 draft | ALLOW |
| 4 | Bình dùng editor để chuyển owner D-17 | **DENY** |
| 5 | Mai đọc D-18 project-visible | ALLOW nếu đủ policy |
| 6 | An cùng project nhưng không có relation đọc D-17 private | **DENY** |
| 7 | Lan sửa D-19 dù là owner nhưng locked | **DENY** |
| 8 | Bình đọc D-19 restricted dù được cấp editor giả định | **DENY** nếu clearance không đủ |
| 9 | Lan truy cập D-30 tenant B | **DENY** |
| 10 | Lan dùng quan hệ owner D-17 để thao tác D-20 | **DENY** |
| 11 | Client gửi `isOwner=true` nhưng quan hệ không tồn tại | Không thành Allow |
| 12 | Client gửi `ownerId=Lan` trong body PATCH D-18 | Không thay owner |
| 13 | Lan share D-17 internal theo quyền owner | ALLOW nếu recipient và grant policy hợp lệ |
| 14 | Lan share D-19 restricted | **DENY** theo policy |
| 15 | Lan chuyển D-17 cho Mai sau approval/MFA hợp lệ | ALLOW và chỉ một owner active |
| 16 | Lan chuyển D-17 cho user tenant B | **DENY** |
| 17 | Lan chuyển D-17 cho user không thuộc P-10 | **DENY** theo policy |
| 18 | Lan chuyển D-17 nhưng approval dành cho người nhận khác | **DENY** |
| 19 | Lan chuyển D-17 khi MFA không đủ mới | **DENY** |
| 20 | Bình cố dùng quyền editor để giả mạo owner trong API transfer | **DENY** |
| 21 | Sau transfer, Lan không còn owner, không có grant độc lập | Các action chỉ dựa owner phải **DENY** |
| 22 | Sau transfer, Bình còn editor độc lập | Có thể vẫn update nếu policy cho phép |
| 23 | Hai request transfer cùng lúc từ Lan sang hai người khác | Không tạo hai owner trái invariant |
| 24 | Transaction thay owner lỗi khi ghi audit | Rollback, không báo đã chuyển |
| 25 | Retry sau commit nhưng client mất response | Không chuyển lần hai ngoài ý định |
| 26 | Relation store timeout khi xác minh owner | Fail closed, không phát hay sửa tài liệu |
| 27 | Cache còn owner cũ sau thu hồi | Không cấp Permit vượt mức nhất quán đã cam kết |
| 28 | Group owner: user đã rời group | Không được dùng quyền theo group đã hết hiệu lực |
| 29 | Document được chuyển project trước commit update | Không sử dụng scope owner cũ trái policy |
| 30 | List/search cho Lan | Không trả D-30 hoặc metadata tài liệu restricted ngoài quyền |
| 31 | GraphQL nested owner/attachment | Không làm lộ owner hoặc file ngoài quyền |
| 32 | Bulk export có D-17 và D-30 | Không xuất D-30 của tenant B |
| 33 | Worker xử lý job sau khi ownership đổi | Kiểm tra lại quan hệ/grant theo policy |
| 34 | User có role tenant admin không có `document.transfer_owner` | Không tự được transfer nếu policy không cấp |
| 35 | Soft-delete document rồi yêu cầu thao tác qua owner relation cũ | Không xử lý resource như đang active nếu policy cấm |
| 36 | Policy engine trả `NOT_APPLICABLE` hoặc `INDETERMINATE` | Không thực thi action |

Với **DENY**, không chỉ kiểm tra status: phải xác nhận document/relations **không đổi**, file không được phát, outbox không có sự kiện thành công và dữ liệu ngoài quyền không bị lộ trong response hoặc log.

### Pseudocode kiểm thử tích hợp

```ts
test("không thể tự đổi owner bằng PATCH chung", async () => {
  const response = await api.patch("/documents/D-18")
    .asUser("user-lan")
    .withBody({ title: "X", ownerUserId: "user-lan" });

  expect(response.status).not.toBe(200);
  expect(await relations.ownerOf("D-18")).toBe("user-mai");
});

test("owner D-17 không được sửa D-20", async () => {
  const response = await api.patch("/documents/D-20")
    .asUser("user-lan")
    .withBody({ title: "Không hợp lệ" });

  expect(response.status).not.toBe(200);
  expect(await documents.titleOf("D-20")).not.toBe("Không hợp lệ");
});

test("transfer owner không commit nếu audit bắt buộc lỗi",
  async () => {
    auditRepository.failNextInsert();

    const response = await api.post(
      "/documents/D-17/transfer-owner",
    ).asUser("user-lan")
     .withApprovedTransferTo("user-mai")
     .withFreshMfa();

    expect(response.status).not.toBe(200);
    expect(await relations.ownerOf("D-17")).toBe("user-lan");
    expect(await outbox.countFor("D-17", "owner_transferred"))
      .toBe(0);
  }
);
```

Đây là **pseudocode**, các API helper và fixture cần triển khai theo framework thật. Cần thêm unit test policy cho mọi action, integration test API/worker và test transaction/concurrency.

## 15. Audit quan hệ owner và quản trị chính sách

Những thay đổi owner đáng được ghi audit có cấu trúc vì chúng có thể **thay đổi tập quyền của nhiều người**.

Ví dụ event:

```json
{
  "eventType": "DOCUMENT_OWNER_TRANSFERRED",
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "resourceType": "document",
  "resourceId": "D-17",
  "oldOwnerId": "user-lan",
  "newOwnerId": "user-mai",
  "action": "document.transfer_owner",
  "approvalRequestId": "AR-77",
  "policyVersion": "document-rebac-v4",
  "relationVersion": 9,
  "result": "SUCCESS",
  "correlationId": "req-918"
}
```

Chỉ ghi sự kiện **TRANSFERRED/SUCCESS** khi giao dịch thay quan hệ đã commit theo hợp đồng. Khi nỗ lực bị Deny hoặc kiểm tra quan hệ lỗi, dùng event tương ứng như `AUTHORIZATION_DENIED` hoặc `RELATIONSHIP_EVALUATION_FAILED`; không ghi nhầm là đã chuyển thành công.

Audit nên giúp xác minh:

- **Ai** yêu cầu thay quan hệ owner? Actor trực tiếp hay service được ủy quyền?
- **Trên tài nguyên nào**, thuộc tenant/project nào?
- **Trước và sau** ai là owner?
- **Action nào** được quyết định Permit/Deny theo phiên bản policy nào?
- **Ai phê duyệt**, bằng chứng phê duyệt nào, có bị sửa sau đó không?
- **Transaction có commit không**, quyền cũ đã hết hiệu lực theo hợp đồng chưa?
- **Có bất thường** như tự nhận owner, chuyển hàng loạt hoặc chuyển cross-tenant không?

Audit log phải hạn chế quyền đọc/sửa, không chứa token, bí mật, dữ liệu tài liệu không cần thiết hoặc bằng chứng MFA thô. Nếu hệ thống ghi cả quyền chia sẻ/truy cập được dẫn xuất từ owner, cần phân biệt **event quyết định quyền** với **event thay đổi quan hệ**.

### Quản trị policy ReBAC

Khi sửa nghĩa của `owner` từ “được đọc và sửa” sang “được đọc, sửa và chia sẻ”, **mọi owner hiện có có thể được tăng quyền** dù không có cạnh quan hệ nào thay đổi. Do đó **định nghĩa permission dựa trên owner** cũng phải được quản trị phiên bản, review, kiểm thử hồi quy và audit.

Chính sách an toàn cần nêu rõ owner relation cấp action nào, có quyền trên child nào, có ngoại lệ theo classification hay state không, và cơ chế thu hồi/quyền cache hoạt động ra sao.

## 16. Bài tập tình huống

Một ứng dụng quản lý hợp đồng có cấu trúc:

```text
Tenant -> Project -> Contract -> Attachment
```

Chính sách:

1. `contract.owner` được đọc và chỉnh sửa **hợp đồng đang draft** nếu membership tenant/project còn active.
2. `contract.owner` được đề nghị chia sẻ hợp đồng nhưng **không được chia sẻ trực tiếp** nếu hợp đồng mang nhãn `restricted`.
3. Chuyển owner yêu cầu phê duyệt độc lập, người nhận là thành viên hợp lệ của project và ghi audit.
4. Owner **không được tự approve** hợp đồng do mình submit; approval là action có policy và SoD riêng.
5. Quyền trên attachment phụ thuộc quan hệ cha–con và classification; không mặc nhiên bao gồm mọi file.
6. Mọi request kiểm tra tenant, resource và quan hệ active ở server; lỗi đánh giá không thành Permit.

Dữ liệu:

| Chủ thể/tài nguyên | Trạng thái |
| --- | --- |
| Lan | Thành viên tenant A, project P-1 |
| Bình | Thành viên tenant A, P-1, role editor |
| Mai | Thành viên tenant A, P-1, approver |
| Hà | Thành viên tenant B |
| C-10 | Contract tenant A/P-1, owner Lan, `draft`, internal |
| C-20 | Contract tenant A/P-1, owner Bình, `submitted`, restricted |
| C-30 | Contract tenant B, owner Hà |
| A-7 | Attachment restricted thuộc C-10 |

**Hãy quyết định theo chính sách:**

| Yêu cầu | Đáp án gợi ý |
| --- | --- |
| Lan đọc C-10 | **ALLOW** nếu mọi điều kiện khác hợp lệ |
| Lan sửa C-10 đang draft | **ALLOW** |
| Lan sửa C-20 vì cùng project | **Không suy Allow** từ role/owner của C-10 |
| Bình tự approve C-20 đã submit | **DENY** nếu Bình là người submit, theo SoD |
| Lan chuyển owner C-10 cho Mai có approval hợp lệ | **ALLOW** nếu target/scope/audit đáp ứng |
| Lan chuyển C-10 cho Hà tenant B | **DENY** theo policy cross-tenant |
| Lan tự đổi `ownerId` trong PATCH C-20 | **DENY**, không chấp nhận mass assignment |
| Lan tải A-7 restricted khi không đủ clearance | **DENY** dù owner của contract cha |
| Lan share C-10 internal cho user hợp lệ | Có thể ALLOW nếu có quyền share/grant cụ thể |
| Bình share C-20 restricted | **DENY** theo policy |
| Sau khi chuyển C-10 cho Mai, Lan dùng quyền owner cũ để sửa | **DENY** nếu không còn grant khác cho action |
| PDP không đọc được quan hệ owner | **Không thực thi**, phân loại lỗi hệ thống phù hợp |

**Câu hỏi mở:** Mai được bổ nhiệm làm “người chịu trách nhiệm hợp đồng” trong hệ thống quản lý công việc. Có nên tự gán quan hệ `contract.owner` trong hệ thống pháp lý và cấp toàn bộ quyền hợp đồng cho Mai không?

**Gợi ý:** Không tự suy từ nhãn trách nhiệm nghiệp vụ sang quan hệ cấp quyền. Cần xác minh nguồn dữ liệu, mapping quan hệ giữa hai hệ thống, tenant/project, approval, permission được dẫn xuất và tác động tới owner cũ. Việc đồng bộ ownership phải là quy trình provisioning có kiểm soát, không phải đổi chuỗi `ownerId` tùy ý.

## Ghi nhớ

**Owner relationship** cho biết **chủ thể nào đang có quan hệ sở hữu một tài nguyên cụ thể** và là một căn cứ quan trọng của ReBAC. Nhưng **owner không đồng nghĩa creator, role admin, quyền trên mọi tài nguyên hay mọi action**. Muốn ra quyết định an toàn, server phải xác minh quan hệ active trên đúng resource/tenant, kiểm tra action, membership, object scope, ABAC, SoD và các nghĩa vụ bắt buộc. Tạo, chia sẻ, chuyển hoặc thu hồi owner đều phải theo action riêng, có transaction, bảo vệ mass assignment, xử lý cache/đồng thời và audit. Khi không có quan hệ hợp lệ hoặc không thể kiểm tra quyền, phải **deny by default và fail closed**; kết quả Permit chỉ có giá trị tại điểm thực thi đã kiểm tra đầy đủ.
