# Owner versus administrator — Phân biệt chủ sở hữu và quản trị viên

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyền truy cập phải được quyết định theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Việc một người đã đăng nhập, có vai trò quản trị hoặc đứng tên một tài liệu **chưa đủ** để kết luận người đó được thực hiện mọi thao tác. Bài **Owner versus administrator** thuộc chương **Ownership** làm rõ hai nguồn thẩm quyền thường bị đánh đồng: **quan hệ sở hữu một đối tượng** và **quyền quản trị một phạm vi hệ thống**.

Ví dụ, Alice sở hữu tài liệu `doc_42` của `org_a`; Minh có vai trò `tenant_admin@org_a`. Theo một chính sách minh họa, Alice được sửa nội dung tài liệu, trong khi Minh được xử lý thành viên và chuyển người phụ trách khi chủ sở hữu rời tổ chức nhưng **không được mặc nhiên đọc nội dung riêng tư** của Alice. Ngược lại, Alice không thể thay role của những người trong tenant chỉ vì cô ấy sở hữu tài liệu.

> **Nguyên tắc:** **Owner** là một *quan hệ với tài nguyên cụ thể*; **administrator** là một *role/permission được gán theo phạm vi*. Chỉ chính sách của từng action mới quyết định hai nguồn thẩm quyền này mang lại quyền gì. Không suy diễn “owner = toàn quyền” hoặc “admin = mọi quyền trên mọi tenant”.

## 1. Định nghĩa chính xác

### Owner: chủ thể gắn với một đối tượng

**Owner** là subject được liên kết với resource bằng một quan hệ như `document:doc_42#owner@user:alice`. Trong một sản phẩm, quan hệ owner có thể cho phép đọc, sửa, chia sẻ hoặc đề xuất chuyển quyền sở hữu. Trong sản phẩm khác, owner chỉ là người chịu trách nhiệm nghiệp vụ mà **không** có quyền xóa hoặc thay nhãn bảo mật.

Các thông tin cần phân biệt:

- `ownerId`: người hoặc principal đang sở hữu theo quan hệ **được server xác minh**.
- `createdBy`: người tạo tài nguyên ban đầu. Đây là **dấu vết lịch sử**, không nhất thiết là owner hiện tại.
- `lastModifiedBy`: người chỉnh sửa gần nhất, **không** suy ra quyền sở hữu.
- `assigneeId`: người được giao xử lý công việc, có thể khác owner.
- `tenantId`: phạm vi tổ chức chứa resource; không đồng nghĩa với ID của owner.
- **Business owner** và **technical custodian**: có thể là hai vai trò khác nhau cần được mô hình hóa riêng.

Ví dụ sau khi Alice bàn giao tài liệu cho Lan, `createdBy=alice` vẫn giữ nguyên để kiểm toán, còn `ownerId=lan`. Kiểm tra quyền dựa trên `createdBy` thay vì `ownerId` có thể cho Alice tiếp tục sửa tài liệu không còn thuộc cô ấy.

### Administrator: principal có đặc quyền theo phạm vi

**Administrator** là role hoặc tập quyền được giao để thực hiện các **chức năng quản trị được phép**. Cần nói rõ đó là:

- **Project admin:** quản trị một dự án và các resource nằm trong phạm vi dự án theo policy.
- **Tenant admin:** quản trị thành viên, cấu hình, vòng đời tài nguyên của **một tenant**.
- **Platform admin/operator:** vận hành hạ tầng hoặc tenant lifecycle theo phạm vi cấp quyền rõ ràng; không nhất thiết có quyền đọc nội dung khách hàng.
- **Security/policy admin:** quản lý rule, grant hoặc cơ chế phê duyệt trong phạm vi được ủy quyền.
- **Delegated admin:** được cấp một số thao tác như mời member hoặc khôi phục tài liệu, có giới hạn và thời hạn.

Tên role `admin` **không biểu đạt đầy đủ scope**. Một người `tenant_admin@org_a` không tự là `tenant_admin@org_b`, và một service account quản lý cấu hình cũng không tự có quyền đọc dữ liệu riêng tư.

## 2. Sở hữu, vai trò và phân quyền là các khái niệm khác nhau

Một hệ thống có thể biểu diễn:

```text
SUBJECT:
  user:alice
  tenant membership = member@org_a

RESOURCE:
  document:doc_42
  tenant = org_a
  owner = user:alice
  classification = internal

ACTION:
  document:update-content

CONTEXT:
  serverTime, sessionAssurance, tenantPolicyVersion, ...

RELATION:
  document:doc_42#owner@user:alice

DECISION:
  Permit khi owner relation + policy của update-content
  + trạng thái resource/tenant + context đều hợp lệ.
```

Thay subject bằng `user:minh` có `tenant_admin@org_a` không tự làm quyết định thành Permit. Chính sách có thể cho Minh `document:read-metadata` và `document:transfer-owner`, nhưng không cho `document:update-content` nếu Minh không đồng thời là owner hoặc được cấp quyền nội dung rõ ràng.

### Đặt cạnh RBAC, ABAC, ACL và ReBAC

| Cơ chế | Dữ liệu quyết định | Ví dụ |
| --- | --- | --- |
| **RBAC** | Role được gán theo phạm vi | `tenant_admin@org_a` được xử lý yêu cầu khôi phục tài liệu của org_a |
| **ReBAC** | Quan hệ giữa subject–resource | `user:alice` là owner của `doc_42` |
| **ACL/object grant** | Allow/deny trên đối tượng hoặc action | Lan được `document:read-content` trên `doc_42` |
| **ABAC** | Thuộc tính người dùng, tài nguyên, môi trường | Document `restricted` yêu cầu clearance và MFA tương ứng |
| **Tenant isolation** | Ranh giới tổ chức và membership | Role admin ở A không cấp quyền trên resource của B |

Các cơ chế **kết hợp** theo policy; đừng để một cờ `isOwner` hoặc `isAdmin` ở client tự thay thế tất cả bước xác minh khác.

## 3. So sánh owner và administrator theo hành động

Để có một ví dụ thống nhất, giả sử hệ thống quản lý tài liệu áp dụng chính sách sau. Đây là **chính sách minh họa**, không phải chuẩn bắt buộc cho mọi ứng dụng.

| Action | Owner của document | Tenant admin cùng tenant nhưng không là owner | Điều kiện riêng |
| --- | --- | --- | --- |
| `document:read-metadata` | Được phép | Được phép | Phải có membership đúng tenant |
| `document:read-content` | Được phép theo classification | **Không mặc định** | ACL hoặc quan hệ owner; clearance với restricted |
| `document:update-content` | Được phép theo classification | **Không mặc định** | ACL update hoặc owner, trạng thái active |
| `document:share` | Có thể cho phép với tài liệu internal | **Không mặc định** | Người nhận, action chia sẻ, scope phải hợp lệ |
| `document:archive` | Có thể cho phép | Không mặc định | Guard trạng thái, retention/workflow |
| `document:restore` | Không mặc định | Có thể cho phép | Tài liệu archived, có record phục hồi |
| `document:transfer-owner` | Không tự chuyển đơn phương | Có thể cho phép trong phạm vi tenant | Người nhận hợp lệ, transaction, audit |
| `document:delete-permanent` | Không mặc định | Không mặc định | Workflow riêng, retention/legal hold, phê duyệt |
| `member:grant-role` | Không do ownership quyết định | Có thể theo scope và trần role | Action quản trị thành viên riêng |
| `authorization-policy:update` | Không | Không mặc định | Security/policy admin có quyền tương ứng |

**Ví dụ quan trọng:** một tenant admin được phép **quản lý vòng đời đối tượng** nhưng không có quyền xem nội dung bí mật. Việc quản trị có thể diễn ra thông qua metadata, workflow được phê duyệt và thao tác không đòi hỏi công bố nội dung.

### Owner có được bỏ qua role không?

Tùy policy. Một ứng dụng có thể định nghĩa owner như **nhánh allow riêng** cho `document:update-content`, nên một member có role `viewer` nhưng đang là owner vẫn được cập nhật tài liệu của mình. Ứng dụng khác có thể quy định cả owner cũng cần role `editor`. Không có câu trả lời mặc định.

Trong ví dụ của bài, **owner là một nhánh allow riêng** cho một số action nội dung, nhưng vẫn phải có membership active, cùng tenant, không bị explicit deny và đáp ứng ABAC. Thiết kế này cần được tài liệu hóa, không xuất hiện ngẫu nhiên do viết `if (ownerId == userId) return true`.

### Admin có được bỏ qua owner không?

Tương tự, chỉ khi policy **cho phép tường minh**. Tenant admin có thể cần khôi phục tài liệu thuộc nhân viên đã rời công ty, nhưng không tự được đọc hoặc chia sẻ tài liệu ấy. Vai trò admin không phải “quyền kế thừa” của owner.

## 4. Phân biệt nhiều loại ownership

Trong thiết kế thực tế, từ “owner” có thể chỉ nhiều quan hệ:

| Kiểu quan hệ | Ý nghĩa | Có thể gắn với permission nào |
| --- | --- | --- |
| **Object owner** | Principal trực tiếp phụ trách đối tượng | Đọc/sửa/chia sẻ theo policy của object |
| **Project owner** | Quản lý một project | Có thể quản lý thành viên/project, không tự đọc mọi document con |
| **Tenant owner** | Chủ tài khoản đăng ký hoặc người chịu trách nhiệm tenant | Chức năng billing/tenant lifecycle, không nhất thiết quyền dữ liệu |
| **Billing owner** | Người quản lý thanh toán | Chỉ quyền invoice/subscription cần thiết |
| **Data steward** | Người phụ trách chất lượng/phân loại dữ liệu | Quyền classification/review theo policy |
| **Custodian/operator** | Người vận hành hệ thống lưu trữ | Có thể backup/restore, không mặc định giải mã nội dung |
| **Resource creator** | Principal tạo đối tượng ban đầu | Dấu vết audit, không tự giữ quyền mãi mãi |

**Đừng đặt tất cả vào một trường `ownerId` rồi dùng chung mọi nghiệp vụ.** Nếu một người “sở hữu tenant” vì là người thanh toán, đó không tự là quyền xem hồ sơ nhân sự, dữ liệu khám bệnh hoặc tài liệu hạn chế của tenant.

### Ownership theo nhóm hoặc nhiều người

Một tài nguyên có thể có:

- **Một owner duy nhất**: `ownerId` trỏ vào một principal, có quy trình chuyển owner.
- **Nhiều co-owner**: quan hệ `owner@user:A` và `owner@user:B`, quyền chuyển/loại owner cần rule đặc biệt.
- **Owner là nhóm**: `owner@group:team`; phải tính group membership, tenant, thời hạn và revocation.
- **Owner là tổ chức**: tenant là chủ tài sản, còn user chỉ là steward được ủy quyền.

Ví dụ code bên dưới **chủ ý dùng một owner là user** để minh họa rõ. Khi hệ thống có co-owner/group owner, không thể chỉ áp dụng phép so sánh một `ownerId`; phải dùng relation engine/schema với các rule nhất quán.

## 5. Những giả định sai thường dẫn đến lỗ hổng

| Giả định sai | Rủi ro | Điều cần kiểm tra |
| --- | --- | --- |
| “Creator vẫn là owner” | Người tạo vẫn sửa sau bàn giao | Owner relation hiện tại và phiên bản |
| “Tenant admin xem được hết” | Lộ dữ liệu restricted/private | Action riêng, ACL và classification |
| “Owner có thể tự xóa mọi thứ” | Mất dữ liệu đang retention/legal hold | Policy archive/delete riêng |
| “Admin A có quyền trên B” | Cross-tenant BOLA | Membership đúng tenant của object |
| “isOwner ở request body là đủ” | Caller tự nhận owner | Owner từ repository/relationship store |
| “isAdmin trong token luôn hiện hành” | Quyền thu hồi nhưng token vẫn cho phép | Token validity, policy version, membership freshness |
| “Cùng org thì có quyền nội dung” | Xem/sửa object của đồng nghiệp | Object permission, field permission |
| “Có quyền đọc thì được share” | Leo thang và lan truyền dữ liệu | `document:share` riêng |
| “Tự chuyển ownerId giống sửa title” | Chiếm quyền sở hữu hoặc lộ quyền | Workflow transfer + guard |
| “Platform admin là superuser” | Vượt ranh giới khách hàng | Điều kiện support/break-glass rõ ràng |

### Authentication không phải ownership

Access token chứng minh principal sau khi đã xác thực; nó **không** chứng minh `document.ownerId` còn khớp actor ở thời điểm hiện tại. Đặc biệt với token sống lâu, owner, membership, group và grant có thể thay đổi trước khi token hết hạn.

## 6. Policy kết hợp: role, owner, tenant, ACL và ABAC

Một mô hình minh họa cho `document:read-content`:

```text
Permit iff
  subject authenticated AND subject.active
  AND subject has active membership at resource.tenantId
  AND resource is active
  AND no applicable explicit deny
  AND classification/clearance/context requirements are satisfied
  AND (
       resource.ownerId == subject.id
       OR direct ACL grants read-content to subject
      )

Tenant admin role by itself is NOT in the OR expression.
```

Với `document:transfer-owner`:

```text
Permit iff
  subject active
  AND tenant_admin at document's REAL tenant
  AND document active
  AND no applicable explicit deny
  AND destination owner has eligible membership in same tenant
  AND destination principal is allowed by transfer policy
  AND required approval/retention guards are met

The owner alone is NOT granted unilateral transfer by this policy.
```

Hai rule có thể cùng áp dụng trên một tài liệu mà vẫn cho kết quả khác nhau. **Không sử dụng một `isAdmin || isOwner` tổng quát cho mọi action**.

### Sơ đồ đánh giá

```mermaid
flowchart TD
    A["Request actor + action + document ID"] --> B{"Xác thực actor?"}
    B -->|Không| U["401 / dừng"]
    B -->|Có| C["Repository/PIP tải document, tenant, owner thật"]
    C --> D{"Dữ liệu tin cậy, membership đúng tenant?"}
    D -->|Không hoặc lỗi| X["Deny/Indeterminate, không thực thi"]
    D -->|Có| E{"Explicit deny hay ABAC chặn?"}
    E -->|Có| X
    E -->|Không| F{"Action yêu cầu?"}
    F -->|read-content / update| G{"Owner hoặc ACL phù hợp?"}
    F -->|transfer-owner / restore| H{"Tenant admin + workflow?"}
    F -->|grant-role / policy-update| K["Policy chức năng riêng"]
    G -->|Có| P["Permit với guard"]
    G -->|Không| X
    H -->|Có| P
    H -->|Không| X
    K --> L{"Policy riêng Permit?"}
    L -->|Có| P
    L -->|Không| X
    P --> M["PEP thực thi có transaction/audit"]
```

**PIP** cung cấp owner, tenant, membership, ACL và thuộc tính tài nguyên; **PDP** ra quyết định theo action; **PEP** enforce tại server. Các thông tin như owner name hay tenant ID trên giao diện không có thẩm quyền thay cho dữ liệu backend.

## 7. Chính sách deny, dữ liệu restricted và quyền override

**Explicit deny** có thể áp dụng trên một principal hoặc cả nhóm, action và resource. Trong chính sách minh họa này, deny hiệu lực sẽ **thắng** allow của owner hoặc admin.

Ví dụ:

```text
user:alice là owner doc_42
ACL: deny document:read-content to user:alice
=> Deny (theo deny-overrides của bài)

user:minh là tenant_admin@org_a
ACL: deny document:transfer-owner to user:minh on doc_42
=> Deny
```

Không phải mọi authorization engine đều có explicit deny hoặc áp dụng cùng thuật toán gộp rule. Nếu engine chỉ hỗ trợ allow relations, cần biểu diễn cấm truy cập bằng policy/condition phù hợp và **không tuyên bố deny-overrides tự hoạt động**.

### Classification và clearance

Tài liệu `restricted` có thể yêu cầu clearance đã được phê duyệt ngay cả đối với owner. `tenant_admin` không tự vượt qua rule này. Ví dụ:

| Principal | Document classification | Clearance của principal | Action `read-content` |
| --- | --- | --- | --- |
| Alice owner | internal | internal | Có thể Permit |
| Alice owner | restricted | internal | Deny |
| Alice owner | restricted | restricted | Có thể Permit nếu không bị deny |
| Minh tenant admin, không có ACL | internal | restricted | **Deny** đối với content |
| Minh tenant admin, được cấp ACL read | restricted | restricted | Có thể Permit theo ACL |

Clearance là thuộc tính từ hệ thống định danh/quy trình được xác minh; không nhận `clearance="restricted"` từ body. Bảng không hàm ý rằng chỉ kiểm tra clearance là đủ: tài nguyên, role/owner, ACL, trạng thái và context vẫn phải hợp lệ.

### Break-glass có thể tồn tại nhưng phải riêng biệt

Một số sản phẩm cần cơ chế **truy cập khẩn cấp** cho hỗ trợ sự cố hoặc yêu cầu pháp lý. Không nên cài `if (isPlatformAdmin) return true`. Thay vào đó, xây **action/capability tường minh**, có lý do, phạm vi resource/tenant, thời hạn, xác thực tăng cường, phê duyệt theo mức rủi ro, cảnh báo và audit không thể tự xóa.

“Break-glass” chỉ áp dụng khi điều kiện đặc biệt được xác minh. Nó không mặc nhiên thay thế luật, hợp đồng, điều khoản riêng tư hay quy trình tuân thủ của sản phẩm.

## 8. Quyền quản trị phải có phạm vi rõ ràng

Một principal có thể đồng thời có nhiều assignment:

```text
user:minh
  role = tenant_admin@org_a
  role = viewer@org_b
  role = project_owner@org_a/project_7
```

Khi xử lý `doc_b1` của `org_b`, server phải chọn **membership của org_b** chứ không chọn role cao nhất từ danh sách. `tenant_admin@org_a` không được chuyển owner tài liệu org_b.

### Những câu hỏi phải trả lời cho mỗi admin role

1. Admin cấp **tenant, project, department, resource** hay global platform?
2. Hành động nào được phép: manage members, restore, billing, share, export, audit, policy update?
3. Có giới hạn loại object, classification hoặc trạng thái không?
4. Admin được thay đổi role tới mức nào? Có được tự nâng quyền không?
5. Có yêu cầu MFA, phê duyệt hai người hoặc căn cứ support ticket không?
6. Quyền quản trị hết hạn/được thu hồi bằng cách nào; cache ra sao?
7. Dữ liệu nào được phép đọc khi điều hành chức năng mà **không cần đọc content**?

Một role `tenant_admin` trong bảng nhân sự không tự trả lời hết các câu hỏi đó.

## 9. Ownership không tự có hiệu lực ngoài tenant

Giả sử Alice từng là owner của tài liệu trong org_a. Tài khoản Alice rời tenant, nhưng `ownerId` trên bản ghi chưa được cập nhật.

**Theo policy minh họa, Alice không còn quyền đọc/sửa** vì membership active trong tenant là điều kiện bắt buộc, dù owner relation cũ còn đó.

```text
resource.tenantId = org_a
resource.ownerId  = alice
membership(alice, org_a).active = false

isOwner = true
tenantMembershipActive = false
=> Deny
```

Nếu sản phẩm thật sự cho người ngoài tổ chức đọc dữ liệu qua chia sẻ, cần **grant cross-tenant riêng** có audience, expiry, action và revoke. Không làm ngoại lệ bằng cách bỏ điều kiện tenant cho tất cả owner.

### Platform operator không đồng nghĩa “owner của mọi tenant”

Một operator có thể có quyền `tenant:suspend` hoặc `tenant:restore-backup` nhưng không có `document:read-content`. Lưu trữ dữ liệu khách hàng và vận hành storage không có nghĩa operator có quyền đọc plain text của mọi tài liệu.

Để đáp ứng yêu cầu hỗ trợ cần quyền dữ liệu, thiết kế một **luồng hỗ trợ đã được phê duyệt**, tách biệt với quyền vận hành thông thường và không kéo quyền sang mọi tenant.

## 10. Ví dụ TypeScript: policy owner khác admin

Đây là **chính sách giả định dành cho bài học**, không phải mô hình có thể áp dụng nguyên xi cho mọi sản phẩm. Hệ thống:

- Lấy document, owner, tenant và state từ repository server.
- Tải membership của actor **trong tenant thật của document**; thiếu membership khác với lỗi PIP.
- Dùng danh sách grant trực tiếp đầy đủ, bao gồm explicit deny; owner là quan hệ từ `document.ownerId`.
- Dùng clearance `internal/restricted` với `read-content` và `update-content`.
- Chỉ cho tenant admin `read-metadata`, `restore` và `transfer-owner` theo điều kiện state; admin **không tự có quyền content**.
- Owner có thể read/update/archive với tài liệu active nếu ABAC thỏa; share chỉ với tài liệu internal.
- `delete-permanent` cần workflow riêng, không Permit tại hàm này.

### Kiểu dữ liệu

```ts
type Action =
  | "document:read-metadata"
  | "document:read-content"
  | "document:update-content"
  | "document:share"
  | "document:archive"
  | "document:restore"
  | "document:transfer-owner"
  | "document:delete-permanent";

type Role = "viewer" | "editor" | "tenant_admin";
type Clearance = "internal" | "restricted";

type Actor = {
  id: string;
  active: boolean;
};

type Membership = {
  principalId: string;
  tenantId: string;
  role: Role;
  clearance: Clearance;
  active: boolean;
  authzVersion: number;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string | null;
  state: "active" | "archived";
  classification: Clearance;
  authzVersion: number;
};

type ObjectGrant = {
  resourceId: string;
  tenantId: string;
  granteeId: string;
  action: Action;
  effect: "allow" | "deny";
  revoked: boolean;
  expiresAtMs: number | null;
};

type Lookup<T> =
  | { kind: "found"; value: T }
  | { kind: "not_found" }
  | { kind: "unavailable" };

type GrantSnapshot =
  | { kind: "complete"; entries: readonly ObjectGrant[]; version: string }
  | { kind: "unavailable" };

type Decision =
  | { effect: "Permit"; reason: "OWNER" | "OBJECT_GRANT" | "TENANT_ADMIN" }
  | { effect: "Deny"; reason:
      "INACTIVE_OR_WRONG_TENANT" | "RESTRICTED_OR_STATE" |
      "EXPLICIT_DENY" | "NOT_AUTHORIZED" | "WORKFLOW_REQUIRED" }
  | { effect: "Indeterminate"; reason: "AUTHZ_FACTS_UNAVAILABLE" };
```

**Giả định về trust boundary:** các kiểu TypeScript **không validate runtime**. `Actor` phải được xác thực ở server, `Membership` đến từ membership service, `Document` từ repository và `GrantSnapshot.kind="complete"` chỉ có ý nghĩa nếu PIP thực sự tải **tất cả grant liên quan** theo scope và version nhất quán. Không tạo các object này từ `request.body`.

### Hàm quyết định

```ts
function decideDocumentAction(
  actor: Actor,
  action: Action,
  doc: Document,
  membership: Lookup<Membership>,
  grants: GrantSnapshot,
  nowMs: number
): Decision {
  if (!actor.active || !actor.id || !doc.id || !doc.tenantId) {
    return { effect: "Deny", reason: "INACTIVE_OR_WRONG_TENANT" };
  }
  if (membership.kind === "unavailable" || grants.kind === "unavailable") {
    return { effect: "Indeterminate", reason: "AUTHZ_FACTS_UNAVAILABLE" };
  }
  if (membership.kind === "not_found") {
    return { effect: "Deny", reason: "INACTIVE_OR_WRONG_TENANT" };
  }

  const m = membership.value;
  if (!m.active || m.principalId !== actor.id ||
      m.tenantId !== doc.tenantId) {
    return { effect: "Deny", reason: "INACTIVE_OR_WRONG_TENANT" };
  }
  // Phát hiện snapshot ACL trộn resource hoặc tenant.
  if (grants.entries.some(g =>
    g.tenantId !== doc.tenantId || g.resourceId !== doc.id
  )) {
    return { effect: "Indeterminate", reason: "AUTHZ_FACTS_UNAVAILABLE" };
  }

  const applicable = grants.entries.filter(g =>
    g.granteeId === actor.id &&
    g.action === action &&
    !g.revoked &&
    (g.expiresAtMs === null || nowMs < g.expiresAtMs)
  );
  if (applicable.some(g => g.effect === "deny")) {
    return { effect: "Deny", reason: "EXPLICIT_DENY" };
  }

  const isOwner = doc.ownerId !== null && doc.ownerId === actor.id;
  const isTenantAdmin = m.role === "tenant_admin";
  const hasDirectAllow = applicable.some(g => g.effect === "allow");
  const canUseRestricted =
    doc.classification !== "restricted" || m.clearance === "restricted";

  // Chức năng này phải đi qua workflow riêng, không suy từ owner/admin.
  if (action === "document:delete-permanent") {
    return { effect: "Deny", reason: "WORKFLOW_REQUIRED" };
  }

  if (action === "document:read-metadata") {
    if (isOwner) return { effect: "Permit", reason: "OWNER" };
    if (isTenantAdmin) return { effect: "Permit", reason: "TENANT_ADMIN" };
    if (hasDirectAllow) return { effect: "Permit", reason: "OBJECT_GRANT" };
    return { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  if (action === "document:restore") {
    if (doc.state !== "archived") {
      return { effect: "Deny", reason: "RESTRICTED_OR_STATE" };
    }
    return isTenantAdmin
      ? { effect: "Permit", reason: "TENANT_ADMIN" }
      : { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  // Các thao tác sau chỉ hợp lệ với tài liệu active.
  if (doc.state !== "active") {
    return { effect: "Deny", reason: "RESTRICTED_OR_STATE" };
  }

  if (action === "document:transfer-owner") {
    // Chưa bao gồm target-owner/workflow; PEP phải kiểm tra thêm.
    return isTenantAdmin
      ? { effect: "Permit", reason: "TENANT_ADMIN" }
      : { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  if (action === "document:read-content" ||
      action === "document:update-content") {
    if (!canUseRestricted) {
      return { effect: "Deny", reason: "RESTRICTED_OR_STATE" };
    }
    if (isOwner) return { effect: "Permit", reason: "OWNER" };
    if (hasDirectAllow &&
        (action === "document:read-content" ||
         m.role === "editor" || m.role === "tenant_admin")) {
      return { effect: "Permit", reason: "OBJECT_GRANT" };
    }
    return { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  if (action === "document:share") {
    if (doc.classification !== "internal") {
      return { effect: "Deny", reason: "RESTRICTED_OR_STATE" };
    }
    return isOwner
      ? { effect: "Permit", reason: "OWNER" }
      : { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  if (action === "document:archive") {
    return isOwner
      ? { effect: "Permit", reason: "OWNER" }
      : { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  // Không có nhánh mặc định Permit cho action mới.
  return { effect: "Deny", reason: "NOT_AUTHORIZED" };
}
```

### Đọc kết quả từ ví dụ

| Actor và trạng thái | Action | Kết quả dự kiến |
| --- | --- | --- |
| Alice owner `doc_42` internal, member active A | `read-content` | `Permit: OWNER` nếu không deny |
| Minh admin A, không owner/ACL `doc_42` | `read-metadata` | `Permit: TENANT_ADMIN` |
| Minh admin A, không owner/ACL `doc_42` | `read-content` | `Deny` |
| Minh admin A, có grant read-content đúng doc | `read-content` | `Permit: OBJECT_GRANT` nếu clearance đủ |
| Alice owner doc restricted, clearance internal | `read-content` | `Deny` do clearance |
| Alice owner active, member A bị disable | `update-content` | `Deny` |
| Admin org_a, doc ở org_b | `transfer-owner` | `Deny` |
| Minh admin A, tài liệu A archived | `restore` | `Permit` nếu không deny |
| Alice owner, tài liệu A archived | `restore` | `Deny` theo policy |
| Alice owner, tài liệu A internal | `delete-permanent` | `Deny: WORKFLOW_REQUIRED` |
| Minh admin A, tài liệu A internal | `delete-permanent` | `Deny: WORKFLOW_REQUIRED` |
| Alice owner nhưng explicit deny read-content | `read-content` | `Deny` theo deny-overrides |
| PIP lỗi khi tải membership hoặc grant | Bất kỳ action | `Indeterminate`, PEP không thực thi |

**Những giới hạn cần nói rõ:** hàm chỉ xử lý **grant trực tiếp cho user**, không xử lý grant theo group/parent folder, co-owner, delegation hoặc cross-tenant share. Nếu sản phẩm dùng các quan hệ này, PIP/PDP phải đánh giá đầy đủ; không dùng mô hình giản lược và tuyên bố nó đã bao phủ ReBAC. Hàm cũng không tự xử lý legal hold, MFA, expiration của phiên, approval workflow hay việc owner thực sự là một service. Những điều kiện này phải được bổ sung bằng policy/guard thích hợp.

**Độ tươi:** `grants.kind="complete"` và `membership.kind="found"` không có nghĩa chúng mới nhất mãi mãi. Cần revision, expiry và consistency model phù hợp; việc thay đổi owner/role có thể làm quyết định khác đi ngay sau khi đánh giá.

## 11. Thực thi tại PEP: không dùng `isOwner || isAdmin` chung

Giả sử API có:

```text
GET  /documents/:id/content         -> document:read-content
GET  /documents/:id/metadata        -> document:read-metadata
PATCH /documents/:id/content        -> document:update-content
POST /documents/:id/transfer-owner  -> document:transfer-owner
POST /documents/:id/restore         -> document:restore
```

Mỗi route phải map **action cố định tại server**, không nhận `action` từ request body. PEP tải object thật, tenant, owner và các bằng chứng trước khi thực thi:

```ts
// Giả mã; Request, Reply, repositories và PDP do ứng dụng định nghĩa.
async function readDocumentContent(req: Request, reply: Reply) {
  const requestId = newTrustedRequestId();
  const principal = await authenticateRequest(req);
  if (!principal) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }

  const docId = parseDocumentId(req.params.id);
  if (!docId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Ví dụ giả định ID tài liệu duy nhất toàn cục.
  // Với ID chỉ duy nhất trong tenant, phải dùng khóa (tenantId, docId).
  let doc: Document | null;
  let m: Lookup<Membership>;
  let acl: GrantSnapshot;
  try {
    doc = await documents.loadTrustedById(docId);
    if (!doc) {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }
    m = await memberships.forPrincipalAndTenant(principal.id, doc.tenantId);
    acl = await grants.loadCompleteForObject(doc.tenantId, doc.id);
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const decision = decideDocumentAction(
    principal, "document:read-content", doc, m, acl, Date.now()
  );
  await auditAuthorization({
    requestId, principalId: principal.id,
    action: "document:read-content",
    tenantId: doc.tenantId, resourceId: doc.id,
    effect: decision.effect, reason: decision.reason
  });

  if (decision.effect === "Indeterminate") {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }
  if (decision.effect !== "Permit") {
    // Che giấu object private khi policy yêu cầu.
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  reply.header("Cache-Control", "no-store");
  return reply.status(200).send({
    data: await documents.loadAuthorizedContent(doc.id, doc.tenantId),
    requestId
  });
}
```

Đây là **giả mã kiến trúc**, không phải code chạy độc lập. Một route production phải đảm bảo kết quả `documents.loadAuthorizedContent` vẫn là **đúng document và tenant**, xử lý lỗi audit/DB an toàn, và không trả field vượt quyền. Nếu cần tính nhất quán tức thời với revoke, việc load nội dung nên gắn với snapshot/guard hoặc tái xác minh ngay trước khi trả.

**Không làm thế này:**

```ts
// SAI: cùng một check được dùng cho mọi action!
if (document.ownerId === actor.id || actor.isAdmin) {
  return purgeOrShareOrRead(document);
}
```

Với chức năng `document:delete-permanent`, policy ở mục 10 không cấp quyền cho owner hoặc tenant admin đơn thuần. Gọi hàm đọc hoặc check `isAdmin` thay cho action-specific decision sẽ tạo **Broken Function Level Authorization (BFLA)**.

## 12. Chuyển owner: workflow phải có quyền nguồn và đích

**Transfer ownership** là một thao tác có tác động lớn: một người mất quyền owner, người khác được thêm quyền owner, có thể thay khả năng đọc/sửa/share và các quyết định cache.

Ví dụ Minh là tenant admin org_a, muốn chuyển `doc_42` từ Alice sang Lan khi Alice nghỉ việc:

```text
POST /documents/doc_42/transfer-owner
{
  "newOwnerId": "user_lan"
}
```

`newOwnerId` chỉ là **tham số đề xuất**, không phải bằng chứng Lan đủ điều kiện. Server phải kiểm tra:

1. Actor được xác thực, có quyền `document:transfer-owner` trên **doc_42 tại tenant thật**.
2. Document, current owner và tenant từ nguồn tin cậy; không tin `oldOwnerId` trong body.
3. New owner là principal hợp lệ, active, có membership/điều kiện phù hợp tại **cùng tenant**, hoặc luồng chuyển tenant riêng nếu sản phẩm hỗ trợ.
4. Tài liệu không bị khóa bởi retention/legal hold/workflow; việc chuyển owner không phá quy tắc classification hoặc separation of duties.
5. Có xác nhận/chấp nhận của new owner hoặc phê duyệt khi chính sách yêu cầu.
6. Thao tác ghi phải dùng transaction/version/lock phù hợp; kiểm tra lại quyền và owner hiện hành trước commit.
7. Update relation/grant, audit, outbox và cache invalidation nhất quán; không để owner cũ có quyền từ cache quá cam kết thu hồi.
8. Phản hồi không tiết lộ thông tin của tenant khác cho actor chưa có quyền.

### Không cho mọi owner tự chọn người kế nhiệm

Một ứng dụng có thể cho owner chuyển tài liệu theo cơ chế được phê duyệt. Nhưng đó là **quyền transfer** được định nghĩa riêng; không suy tự động từ `document:update-content`. Tương tự, tenant admin được chuyển owner không nhất thiết được tự cấp quyền đọc nội dung hoặc sửa ACL tùy ý.

### Sơ đồ giao dịch

```mermaid
sequenceDiagram
    participant A as Tenant admin
    participant E as PEP / Service
    participant T as Transaction DB
    participant P as PDP / PIP
    participant O as Audit / Outbox
    A->>E: POST transfer-owner doc_42 -> Lan
    E->>E: Authenticate actor, validate IDs
    E->>T: Read/lock document, tenant, current owner
    E->>P: Check actor action + target owner eligibility
    P-->>E: Permit / Deny / Indeterminate
    alt Permit và guard còn đúng
      E->>T: Update owner relation/version
      E->>O: Record audit + invalidate in same commit pattern
      T-->>E: Commit
      E-->>A: Success
    else Không Permit hoặc conflict
      E-->>A: Không thực thi, lỗi an toàn
    end
```

Audit/outbox cần được ghi hoặc đảm bảo phát bền theo thiết kế transaction của hệ thống; không nên phát event “owner đã đổi” rồi database rollback.

## 13. SQL và TOCTOU trong cập nhật owner

Một query **minh họa** để ràng buộc phiên bản và tenant:

```sql
UPDATE documents
SET owner_id = :verified_new_owner_id,
    authz_version = authz_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id IS NOT DISTINCT FROM :expected_old_owner_id
  AND authz_version = :expected_version
  AND state = 'active'
RETURNING id, tenant_id, owner_id, authz_version;
```

Truy vấn này **chưa đủ để tự cấp quyền**. Phải có policy kiểm tra tenant admin, membership của người nhận, trạng thái và các nghĩa vụ workflow. `verified_tenant_id` và `verified_new_owner_id` phải đến từ bước server đã xác minh, không lấy trực tiếp làm quyền từ client.

**TOCTOU:** nếu role admin bị thu hồi sau `Permit` hoặc người nhận rời tenant trước commit, chỉ so `documents.authz_version` không phát hiện được. Các phương án có thể là:

- Transaction/locking với snapshot nhất quán cho document và những quan hệ quyền liên quan.
- Version/consistency token cho membership/ACL/owner và guard ở điểm commit.
- Tái đánh giá ngay trước commit kết hợp với cơ chế cô lập DB đủ mạnh.
- Giới hạn thời gian hiệu lực của quyết định/capability và cách thu hồi đã định.

Đối với ứng dụng có nhiều service bất đồng bộ, cần định nghĩa **mức nhất quán và độ trễ thu hồi được chấp nhận**, thay vì hứa “recheck” chung chung nhưng vẫn có cửa sổ sai quyền.

## 14. Chia sẻ, ủy quyền và ownership

**Share** không nhất thiết là **chuyển owner**:

```text
document:doc_42
  owner = alice

Grant:
  grantee = lan
  action = document:read-content
  scope = doc_42
  expiresAt = thời điểm có kiểm soát

Sau share:
  owner vẫn là alice
  Lan được read-content trong giới hạn grant
  Lan không tự được update/share/transfer-owner
```

Grant share phải có issuer đủ thẩm quyền, grantee, action, resource, tenant, expiry và khả năng thu hồi. Không mặc định “đã được share read” thành “được tạo share mới” hoặc “có quyền chủ sở hữu”.

### Delegated administrator

Tenant admin có thể ủy quyền `member:invite` cho nhân viên nhân sự trong bảy ngày. Đây là **grant action với scope và thời hạn**, không biến nhân viên đó thành owner của dữ liệu hay toàn quyền admin. Khi ủy quyền đặc quyền, cần ngăn tự nâng quyền, lan truyền grant vô hạn và cấp quyền vượt trần người ủy quyền.

### Cross-tenant sharing

Nếu Alice ở org_a được chia sẻ một document org_b, **đừng biến ngoại lệ này thành membership admin hoặc owner toàn org_b**. Kiểm tra grant đúng action/object, và phân biệt quyền đọc nội dung với quyền đổi owner hoặc di chuyển tài nguyên sang tenant khác.

## 15. Khi owner vắng mặt, bị vô hiệu hóa hoặc tài nguyên “mồ côi”

Tài liệu có thể:

- Chưa có owner (`ownerId=null`) do tạo bằng service hoặc chưa được gán.
- Có owner đã disable/xóa/rời tenant.
- Có owner là service account được thay thế.
- Có co-owner với quy tắc điều hành chưa rõ.
- Có owner ID không tồn tại do hỏng dữ liệu.

**Không được** biến `ownerId=null` thành “mọi tenant admin là owner” hoặc “mọi user đều có quyền đọc”. Xử lý thông qua **quy trình tái gán owner**, có phân quyền, người nhận đủ điều kiện và audit.

### Một quy trình xử lý orphaned object minh họa

1. Service phát hiện owner không còn hợp lệ và **đánh dấu để review**.
2. Tenant admin có `document:transfer-owner` hoặc nhóm stewardship đủ quyền nhận thông báo.
3. Server xác minh object tenant, workflow/legal hold, candidate owner và quyền actor.
4. Thay owner relation qua transaction có version guard.
5. Vô hiệu cache, cập nhật index/ACL quan hệ nếu thiết kế yêu cầu.
6. Audit người đề xuất, người phê duyệt, owner cũ/mới và kết quả commit.

Với dữ liệu được mã hóa theo khóa của owner, transfer có thể yêu cầu **tái cấp key hoặc quy trình khôi phục riêng**. Chuyển trường `ownerId` không tự làm người nhận đọc được dữ liệu mã hóa, và admin cũng không mặc nhiên có khóa giải mã.

## 16. Admin là actor đặc quyền: kiểm toán và quyền riêng tư

Đặc quyền quản trị cần được quản trị như một **rủi ro riêng**, đặc biệt với chức năng như:

- Chuyển owner của tài liệu nhạy cảm.
- Cấp role quản trị, thay policy hoặc hạ yêu cầu MFA.
- Khôi phục/xóa tài liệu theo thời hạn retention.
- Chạy export hàng loạt hoặc mở khóa dữ liệu.
- Dùng cơ chế hỗ trợ/break-glass.

Một audit event minh họa:

```json
{
  "requestId": "req_1027",
  "actorId": "user_minh",
  "actorRoleScope": "tenant_admin@org_a",
  "action": "document:transfer-owner",
  "resourceId": "doc_42",
  "resourceTenantId": "org_a",
  "oldOwnerId": "user_alice",
  "newOwnerId": "user_lan",
  "policyVersion": "ownership-v3",
  "decisionEffect": "Permit",
  "enforcementOutcome": "COMMITTED",
  "reasonCode": "APPROVED_TRANSFER"
}
```

Audit cần phân biệt **quyết định PDP** với **kết quả thật**: `Permit` không có nghĩa DB đã commit. Ghi phiên bản membership/grant khi cần để giải thích kết quả; hạn chế quyền đọc log theo tenant và nhiệm vụ. Không log access token, cookie, secret, nội dung tài liệu hoặc PII không cần thiết.

### Không cho admin tự xóa lịch sử của mình

Nếu một admin có quyền chuyển owner hoặc dùng break-glass, việc người đó đồng thời có quyền xóa audit sẽ làm suy yếu truy vết. Có thể tách quyền vận hành với quyền quản lý log/retention, dùng append-only storage hoặc cơ chế tương đương theo yêu cầu tuân thủ.

## 17. Response, cache và thời điểm thay quyền

Quyền owner/admin có thể thay đổi theo thời gian:

- Alice chuyển owner cho Lan.
- Minh bị thu hồi `tenant_admin@org_a`.
- Document chuyển tenant theo workflow được phép.
- ACL deny được thêm hoặc grant read bị thu hồi.
- Policy thay đổi cách dùng ownership với `restricted`.
- Resource được archive hoặc restore.

Vì vậy **decision cache** nên xét principal, action, resource ID/type, **tenant thật**, owner/grant/role version, policy version và context/expiry. Một `Permit` cũ của owner Alice không được dùng sau transfer vượt độ trễ thu hồi đã cam kết.

### Dữ liệu response cũng có quyền riêng

- `GET /documents/:id/metadata` có thể cho tenant admin xem tên và trạng thái tối thiểu.
- `GET /documents/:id/content` cần quyền nội dung riêng.
- `GET /documents/:id/acl`, owner email, classification hoặc audit có thể yêu cầu action/field riêng.
- Search, list, counts, export, thumbnail và file download phải áp dụng quyền tương ứng; không coi quyền đọc metadata là quyền tải content.

Cache/CDN cho nội dung riêng tư phải tránh phục vụ response của owner cũ cho admin hoặc user khác. `Cache-Control: no-store` là một lựa chọn với API nhạy cảm, kết hợp key/permission guard và invalidation. Header/cache config không thay thế authorization ở server.

### Job bất đồng bộ và khả năng tiếp tục thao tác

Nếu tenant admin enqueue transfer hàng loạt rồi bị thu hồi quyền trước khi worker chạy, worker cần **quy tắc thực thi**: tái đánh giá permission hoặc capability có scope/thời hạn/revoke phù hợp. Một `202 Accepted` không phải quyền vô hạn để thay owner của mọi tài liệu.

## 18. Ma trận kiểm thử owner versus administrator

Tạo ít nhất hai tenant và các tài nguyên có owner khác nhau, document `internal`/`restricted`, một tài liệu archived và grant allow/deny. Dùng principal có role khác nhau; **đừng** chỉ test bằng admin.

| # | Tình huống | Kỳ vọng theo policy ví dụ |
| --- | --- | --- |
| 1 | Alice owner active, member A, đọc nội dung internal | Permit nếu không deny |
| 2 | Minh tenant admin A không owner/ACL, đọc metadata internal A | Permit |
| 3 | Minh tenant admin A không owner/ACL, đọc nội dung internal A | Deny |
| 4 | Minh admin A có grant read-content doc A | Có thể Permit |
| 5 | Alice owner restricted nhưng clearance internal | Deny read-content |
| 6 | Alice owner restricted có clearance restricted | Có thể Permit nếu không deny |
| 7 | Minh admin A có clearance restricted nhưng không ACL/owner | Deny read-content |
| 8 | Alice owner có explicit deny read-content | Deny |
| 9 | Minh admin A bị explicit deny transfer-owner | Deny |
| 10 | Alice là creator nhưng owner đã chuyển Lan | Alice không còn tự được quyền owner |
| 11 | Alice owner doc A, membership A inactive | Deny |
| 12 | Minh admin A gọi restore doc B | Deny do tenant mismatch |
| 13 | Minh admin A restore doc A đang archived | Có thể Permit |
| 14 | Alice owner doc A archived tự restore | Deny theo policy |
| 15 | Alice owner doc A active muốn archive | Có thể Permit |
| 16 | Minh admin A không owner muốn archive doc A | Deny theo policy |
| 17 | Alice owner dùng endpoint delete-permanent | Deny; yêu cầu workflow riêng |
| 18 | Minh admin A dùng endpoint delete-permanent | Deny; yêu cầu workflow riêng |
| 19 | Alice owner tài liệu internal share read cho Lan | Permit nếu người nhận đủ điều kiện |
| 20 | Alice owner restricted share tùy ý | Deny theo policy |
| 21 | Lan nhận share read, gọi update/share | Deny nếu grant không bao gồm action |
| 22 | Alice owner đổi `tenantId` trong PATCH thông thường | Không thay tenant |
| 23 | Minh admin A chuyển owner doc A cho principal không thuộc A | Deny, không commit |
| 24 | Minh admin A chuyển owner doc A cho Lan A hợp lệ | Có thể Permit sau workflow/guard |
| 25 | Minh admin A bị thu hồi role trước commit transfer | Không commit trái quyền |
| 26 | Alice cũ có cache Permit sau chuyển owner | Không được dùng quá hạn thu hồi |
| 27 | User tự gửi `isAdmin=true` hoặc `ownerId=me` | Không tạo quyền |
| 28 | PIP timeout khi lấy owner/membership/ACL | Indeterminate; PEP không thực thi |
| 29 | Doc có `ownerId=null` | Không mặc định public hoặc mọi admin là owner |
| 30 | Alice có owner role trên project A, doc B không thuộc project | Không suy quyền qua project A |
| 31 | Minh admin A có role viewer B, gọi update doc B | Không dùng admin A để nâng quyền B |
| 32 | Platform operator chạy export nội dung customer A | Không mặc định Permit |
| 33 | Break-glass thiếu lý do hoặc phê duyệt | Không mở truy cập theo workflow |
| 34 | API read-metadata trả luôn `content`/ACL | Test phát hiện field-level leak |
| 35 | `GET /documents` count bao gồm tài liệu private ngoài quyền | Test phát hiện metadata leak |
| 36 | Transfer owner cho user đã disable nhưng ID hợp lệ | Deny |
| 37 | Job transfer đã enqueue nhưng actor bị revoke | Worker xử lý theo rule execute/revoke |
| 38 | Audit transfer thành công ghi old/new owner và result | Có bằng chứng tối thiểu, không lộ dữ liệu |
| 39 | Server trả `403` nhưng DB owner đã thay | Test fail: side effect trái quyền |
| 40 | ACL và owner thay đổi đồng thời trước commit | Transaction/guard ngăn ghi sai |

### Test tích hợp minh họa

```ts
// Giả mã test runner; không phải script chạy độc lập.
test("tenant admin cannot read content solely because admin", async () => {
  const response = await api.get("/documents/doc_42/content", {
    as: "minh_admin_org_a"
  });
  expect([403, 404]).toContain(response.status);
  expect(JSON.stringify(response.body)).not.toContain(
    "PRIVATE_CONTENT_MARKER"
  );
});

test("transfer requires admin action and eligible recipient", async () => {
  const before = await testDb.readDocumentAsFixtureAdmin("org_a", "doc_42");

  const response = await api.post(
    "/documents/doc_42/transfer-owner",
    { newOwnerId: "user_of_org_b" },
    { as: "minh_admin_org_a" }
  );

  expect([403, 404, 422]).toContain(response.status);
  const after = await testDb.readDocumentAsFixtureAdmin("org_a", "doc_42");
  expect(after.ownerId).toBe(before.ownerId);
  expect(after.authzVersion).toBe(before.authzVersion);
});
```

Phải có **positive controls**: ví dụ Alice owner đọc được tài liệu internal của mình và Minh admin đủ điều kiện thực hiện transfer hợp lệ trong fixture. Nếu mọi request đều thất bại vì API không chạy, negative tests có thể pass giả. Cần assert **không có DB mutation, job, outbox, webhook, notification** khi request không được cấp quyền.

## 19. Bài tập tình huống

**Tình huống A — Admin và tài liệu mật.** Minh là `tenant_admin@org_a`, Alice là owner tài liệu restricted trong org_a. Minh có cần đọc content để chuyển người phụ trách khi Alice nghỉ việc không?

**Đáp án:** Không mặc định. Policy có thể cho Minh chuyển owner qua metadata/workflow mà không cấp quyền content. Nếu nghiệp vụ thật cần đọc dữ liệu, phải có action/approval/clearance hoặc break-glass riêng, được kiểm toán.

**Tình huống B — Creator khác owner.** Alice tạo `doc_42`, sau đó owner được chuyển sang Lan. API `PATCH /documents/doc_42` vẫn kiểm tra `createdBy=alice`. Sai ở đâu?

**Đáp án:** `createdBy` là lịch sử tạo, không phải quan hệ owner hiện tại. Server phải kiểm tra `ownerId`/relationship snapshot hiện hành và ACL; quyền của Alice có thể đã chấm dứt.

**Tình huống C — Owner rời tenant.** Alice vẫn là owner trong DB nhưng membership tại org_a bị disable. Có thể cho Alice đọc tài liệu theo `ownerId` không?

**Đáp án:** Không theo chính sách minh họa, vì membership active cùng tenant là điều kiện bắt buộc. Nên dùng quy trình reassignment có quyền quản trị phù hợp.

**Tình huống D — Admin nhiều tenant.** Minh là admin org_a, viewer org_b. Minh muốn chuyển owner tài liệu org_b. Được không?

**Đáp án:** Không. Phải kiểm tra quyền `document:transfer-owner` **tại tenant thật của tài liệu là org_b**, không lấy role mạnh nhất của Minh ở tenant khác.

**Tình huống E — Share biến thành owner?** Lan có grant `document:read-content` trên tài liệu của Alice. Lan gọi `document:share` để mời thêm người. Có được không?

**Đáp án:** Không tự động. Quyền đọc không suy ra quyền chia sẻ, quyền update hoặc owner. Nếu muốn delegable sharing, phải có permission, trần ủy quyền, scope, expiry và audit riêng.

**Tình huống F — Cập nhật trước khi deny.** Backend chuyển `ownerId` thành Lan rồi mới gọi PDP; PDP trả Deny và API trả `403`. Test chỉ assert status. Hệ thống có an toàn không?

**Đáp án:** Không. Side effect trái quyền đã xảy ra. Phải kiểm tra trước thao tác ghi và có transaction/guard, sau đó test owner, ACL/version, outbox/job **trước–sau**, không chỉ status.

**Tình huống G — Owner muốn xóa vĩnh viễn.** Alice là owner một hợp đồng còn thời hạn lưu bắt buộc; UI cho nút delete. Có nên `Permit` vì owner không?

**Đáp án:** Không. Owner không vượt qua retention/legal hold. Delete-permanent cần action và workflow riêng; UI chỉ là hiển thị, PEP tại server mới là nơi enforce.

## 20. Checklist triển khai

- [ ] `ownerId`/owner relation được tải từ repository/graph đáng tin, không lấy từ client?
- [ ] Phân biệt `createdBy`, `assigneeId`, `tenant owner`, `data steward` và object owner?
- [ ] Quyền owner được khai báo **theo action**, không có check `isOwner` cấp mọi quyền?
- [ ] Vai trò admin luôn có scope tenant/project/platform và action cụ thể?
- [ ] Admin không mặc định được đọc content private/restricted hoặc vượt tenant?
- [ ] Có điều kiện membership active, tenant thật, object state và ABAC cho cả owner lẫn admin?
- [ ] Quy tắc explicit deny/allow, classification/clearance và ngoại lệ được tài liệu hóa?
- [ ] Transfer owner có action, scope, người nhận hợp lệ, phê duyệt khi cần và transaction?
- [ ] Chuyển tenant, đổi owner, grant/share và delete-permanent là các workflow riêng?
- [ ] Orphaned owner, owner rời tenant hoặc co-owner/group owner có cách xử lý an toàn?
- [ ] PIP/PDP timeout, missing owner, ACL thiếu dữ liệu không biến thành `Permit`?
- [ ] Revoke, role change, owner transfer invalidates/guards decision cache đúng cam kết?
- [ ] DTO read/metadata/content/audit phân biệt field-level permission?
- [ ] Break-glass/support có scope, thời hạn, xác thực mạnh, phê duyệt và audit độc lập?
- [ ] Test gồm owner, non-owner admin, multi-tenant admin, recipient sai tenant và concurrency?
- [ ] Khi Deny, kiểm chứng **không có DB mutation, job, outbox hay data leak**?

## 21. Kết luận

**Owner versus administrator** là phân biệt hai nguồn quyền **khác bản chất**: owner gắn với **một resource**, còn administrator gắn với **một chức năng và phạm vi quản trị**. Một owner có thể được quyền đọc/sửa tài liệu nhưng không được cấp role; một tenant admin có thể quản lý nhân sự, khôi phục hoặc chuyển owner nhưng không tự có quyền xem nội dung riêng tư. Ngay cả khi một người đồng thời là owner và admin, quyết định vẫn phải xét đúng **action, tenant, trạng thái, ACL, classification và context**.

Thiết kế an toàn đòi hỏi policy tường minh, nguồn owner/membership đáng tin, **PEP ở server**, workflow riêng cho chuyển sở hữu/ủy quyền, transaction bảo vệ trước TOCTOU, cache/revocation, audit và negative tests. Không coi tên role `admin`, một cờ `isOwner` hoặc một ID người tạo là giấy phép bỏ qua **least privilege**, **deny by default**, quyền cấp đối tượng và **tenant isolation**.
