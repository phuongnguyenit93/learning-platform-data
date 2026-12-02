# Group principal

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **group principal** là gì và phân biệt **người thực hiện yêu cầu (subject/actor)** với **nhóm được gán quyền (group principal)**.
- Mô tả cách quyền đi từ **principal → membership → group → grant/role → resource/action**; phân biệt group với role, ACL và thuộc tính ABAC.
- Kiểm soát membership, nhóm lồng nhau, nhóm động và ranh giới **tenant** mà không tin dữ liệu do client tự khai.
- Xây dựng bước đánh giá quyền tại **server** với mặc định từ chối, xử lý xung đột rõ ràng, kiểm toán và thu hồi quyền.
- Thiết kế các ca kiểm thử phát hiện **IDOR/BOLA**, truy cập xuyên tenant và nâng quyền bằng cách thao túng membership.

## 1. Group principal là gì?

Trong authorization, **subject** là thực thể gửi yêu cầu thực hiện hành động, chẳng hạn người dùng đang gọi API hoặc một dịch vụ đang chạy tác vụ. **Principal** là danh tính bảo mật mà hệ thống dùng để xác định và gán quyền: một người dùng, một service account hoặc một **group** có định danh riêng. Trong nhiều mô hình, nhóm chính là **group principal** vì nó có thể xuất hiện trực tiếp như **đối tượng nhận quyền (grantee)** trong ACL hoặc phép gán vai trò.

Ví dụ hệ thống tài liệu có nhóm `finance-reviewers`. Thay vì cấp quyền đọc tài liệu `report-2026` riêng cho 20 nhân viên, quản trị viên cấp quyền **`document:read` cho group principal `finance-reviewers`**. Ai có membership hợp lệ trong nhóm và thuộc phạm vi tenant được phép thì có thể thừa hưởng quyền đọc theo chính sách.

**Điểm dễ nhầm:** Khi một thành viên của nhóm nhấn nút “Xem báo cáo”, người thực sự gửi yêu cầu vẫn là **người dùng đó**. Nhóm là nguồn quyền áp dụng cho người dùng; việc thuộc nhóm không làm cho người dùng “đăng nhập dưới danh tính của nhóm” hay cho phép che giấu actor trong nhật ký.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **User/service principal** | Ai thực sự tạo yêu cầu, được xác thực ra sao? | `user:lan`, `service:export-job` |
| **Group principal** | Tập hợp principal nào có thể cùng nhận một grant? | `group:finance-reviewers` |
| **Group membership** | Principal này có thuộc nhóm đó, trong phạm vi và thời điểm này không? | Lan là thành viên hoạt động của `finance-reviewers` trong tenant A |
| **Role** | Tập quyền chức năng tương ứng trách nhiệm gì? | `viewer`, `editor`, `approver` |
| **Grant/ACL entry** | Quyền nào được cấp cho principal trên tài nguyên nào? | `group:finance-reviewers` được `document:read` với `report-2026` |
| **Policy** | Tổ hợp vai trò, nhóm, thuộc tính và ngữ cảnh có cho phép thao tác cụ thể không? | Được đọc nếu thuộc đúng tenant, group có grant và tài liệu chưa bị hạn chế |

Group có thể gồm người dùng, service principal hoặc các group con tùy thiết kế; không nên mặc định mọi loại thành viên đều được hỗ trợ. Mỗi loại principal cần có **ID ổn định, kiểu rõ ràng và phạm vi cụ thể** để tránh trùng tên hoặc nhầm danh tính.

## 2. Vì sao cấp quyền cho group?

Giả sử tổ chức có 500 nhân viên và 30 dự án. Nếu cấp quyền cho từng người, mỗi lần nhân viên chuyển dự án phải cập nhật nhiều ACL riêng lẻ. Với group principal, hệ thống có thể:

1. Tạo group `project-blue-readers` cho nhóm cần đọc tài liệu dự án Blue.
2. Cấp quyền `document:read` trên các tài nguyên được chọn cho group đó.
3. Thêm hoặc loại bỏ thành viên khỏi group qua quy trình quản lý membership.
4. Để PDP tính quyền **có hiệu lực** từ membership đang hoạt động và grant áp dụng.

Lợi ích là quản trị tập trung, ít grant lặp lại và dễ kiểm toán “ai có thể truy cập tài nguyên này?”. Tuy nhiên, group càng rộng thì **sức ảnh hưởng của một thao tác thêm thành viên** càng lớn. Thêm sai một người vào nhóm được đọc dữ liệu nhạy cảm có thể tương đương cấp hàng trăm quyền gián tiếp.

Ví dụ quan hệ:

```mermaid
flowchart LR
    U[Lan / user principal] -->|membership tại tenant A| G[group: finance-reviewers]
    G -->|ACL: document:read| R[Tài liệu report-2026]
    G -->|gán vai trò có phạm vi| V[role: finance-viewer]
    V -->|chứa permission| P[document:read]
    S[Server / PEP] -->|kiểm tra tenant, resource, context| D{PDP}
    U -. yêu cầu .-> S
    D -->|PERMIT hoặc DENY| S
```

Hai đường cấp quyền trong sơ đồ là **hai cơ chế có thể có**, không bắt buộc hệ thống phải dùng cả hai cùng lúc:

- **ACL theo group:** group được gán trực tiếp một hành động trên một đối tượng cụ thể, ví dụ `report-2026`.
- **RBAC qua group:** group nhận vai trò `finance-viewer` trong tenant hoặc dự án, rồi vai trò chứa permission; chính sách vẫn có thể giới hạn quyền ở cấp đối tượng.

## 3. Group, role và tenant không thay thế cho nhau

**Group** thường biểu diễn một **tập principal**: “nhân viên phòng kế toán”, “thành viên dự án Blue”. **Role** biểu diễn một **tập quyền hoặc trách nhiệm**: “người xem”, “người duyệt”, “quản trị viên dự án”. Một nhóm có thể nhận một hoặc nhiều vai trò; cùng một người có thể thuộc nhiều nhóm và được cấp quyền trực tiếp. Group membership **không phải** bằng chứng rằng mọi thao tác của thành viên đều được phép.

| Tình huống | Kết luận đúng |
| --- | --- |
| Lan thuộc group `project-blue` | Biết Lan thuộc một tập principal; phải kiểm tra group có grant/role phù hợp không |
| Group `project-blue` nhận role `editor` tại tenant A | Lan có thể thừa hưởng permission của role trong **phạm vi A**, còn phụ thuộc policy của tài nguyên |
| Lan là `admin` tại tenant A, `viewer` tại tenant B | Không được dùng quyền admin A khi truy cập tài nguyên B |
| Group có cùng tên `finance` ở hai tenant | Hai group phải được phân biệt bằng ID và tenant; không ghép quyền theo tên hiển thị |
| Tài liệu chỉ chia sẻ cho group `auditors` của A | Thành viên group của B không tự có quyền dù tên group giống nhau |

Trong hệ thống **multi-tenant**, lựa chọn mặc định an toàn là group thuộc một tenant cụ thể, ví dụ `(tenantId, groupId)`. Đánh giá quyền cần đảm bảo đồng thời:

1. Chủ thể có tư cách thành viên tenant đang hoạt động.
2. Group membership được chứng thực và hợp lệ **trong tenant đó**.
3. Group được gán grant/role có phạm vi đúng tenant.
4. Tài nguyên thuộc tenant mà yêu cầu đang nhắm tới, hoặc có quy tắc chia sẻ liên tenant riêng được phê duyệt.

Nếu muốn dùng một nhóm toàn tổ chức hoặc chia sẻ xuyên tenant, cần mô hình **global group/organization group** và quan hệ ủy quyền **được thiết kế tường minh**. Không nên tự mở rộng quyền bằng cách bỏ lọc `tenantId`.

### Ví dụ quyền hiệu lực

| Chủ thể | Group trong tenant A | Grant trên `doc-A1` | Yêu cầu | Kết quả |
| --- | --- | --- | --- | --- |
| Lan | `g-auditors` | Group được `read` | Đọc `doc-A1` | `PERMIT` nếu không có rule từ chối |
| Minh | `g-engineers` | Không grant đọc cho group này | Đọc `doc-A1` | `DENY` |
| Lan | `g-auditors` | Chỉ có `read` | Cập nhật `doc-A1` | `DENY` |
| Hương | `g-auditors` tại tenant B | ACL của `doc-A1` chỉ cấp cho group ở A | Đọc `doc-A1` | `DENY` |
| Lan | `g-auditors` tại A nhưng membership đã thu hồi | Grant của group vẫn còn | Đọc `doc-A1` | `DENY` sau khi thu hồi có hiệu lực |

## 4. Mô hình dữ liệu cho group principal

Để tránh nhập nhằng, mỗi quan hệ cần lưu đủ ID, loại principal, tenant, trạng thái và các thuộc tính thời hạn thích hợp.

| Thành phần dữ liệu | Trường tiêu biểu | Vai trò |
| --- | --- | --- |
| `principals` | `id`, `kind=user/service`, `active` | Danh tính và trạng thái của chủ thể |
| `tenant_memberships` | `tenant_id`, `principal_id`, `active` | Chứng minh chủ thể thuộc tenant |
| `groups` | `id`, `tenant_id`, `name`, `active` | Group principal có định danh duy nhất |
| `group_memberships` | `group_id`, `member_kind`, `member_id`, `active`, `expires_at` | Liên kết một principal vào group |
| `resource_grants` | `tenant_id`, `resource_id`, `grantee_kind`, `grantee_id`, `action`, `effect` | Cấp/từ chối quyền trên đối tượng |
| `role_bindings` (nếu dùng RBAC) | `tenant_id`, `role_id`, `grantee_kind`, `grantee_id` | Gán vai trò cho user/service/group |

Ví dụ dữ liệu logic:

```text
Tenant: A
  user:lan              -> active member of A
  group:g-auditors      -> tenant A, active
  group_membership      -> (user:lan, group:g-auditors, active)
  document:doc-A1       -> tenant A, status active
  resource_grant        -> (group:g-auditors, doc-A1, document:read, PERMIT)

Tenant: B
  group:g-auditors-B    -> tenant B, group khác dù tên hiển thị tương tự
```

Các ràng buộc nên có ở tầng lưu trữ hoặc service:

- Kiểm tra khóa ngoại và tenant của cả group, membership, grant và tài nguyên. Không tạo membership nối group A với user không có quyền tham gia A nếu chính sách không cho phép.
- Dùng ID ổn định để cấp quyền; **không dùng tên hiển thị, địa chỉ email, chuỗi group do client nhập** làm khóa quyền.
- Nếu có ngày hết hạn, membership chỉ hiệu lực khi còn trong khoảng cho phép; các quyền tạm thời cần được thu hồi đúng lúc.
- Những thuộc tính an ninh như `active`, `tenantId`, `granteeKind` và quyền quản trị nhóm chỉ được thay qua API có kiểm tra quyền riêng.
- Xác định rõ khi xóa/khóa group có còn ACL/role binding tồn đọng không; trạng thái group không hoạt động phải làm quyền gián tiếp mất hiệu lực.

Việc quản lý membership nên **độc lập về quyền thao tác** với việc sử dụng tài nguyên. Quyền “đọc báo cáo” không mặc nhiên cho phép thêm thành viên vào group có quyền đọc báo cáo.

## 5. Server tính tập principal và quyết định quyền như thế nào?

Với một request đọc tài liệu, server có thể tính:

```text
authenticatedActor = user:lan
tenant             = A
effectivePrincipals = {
  user:lan,
  group:g-auditors,
  group:g-project-blue
}
action             = document:read
resource           = document:doc-A1 (tenant A)
context            = membership còn hiệu lực, tài liệu đang hoạt động
```

**Tập principal hiệu lực** là những định danh mà hệ thống đã xác minh có thể mang quyền của actor, gồm actor trực tiếp và các group có membership hợp lệ. Tập này có thể chứa các role binding trong thiết kế khác, nhưng group và role cần được mô hình hóa riêng.

Luồng đánh giá thông thường:

```mermaid
sequenceDiagram
    actor C as Client
    participant PEP as API / PEP
    participant PIP as Identity + DB / PIP
    participant PDP as Policy / PDP
    C->>PEP: GET /tenants/A/documents/doc-A1
    PEP->>PEP: Xác thực actor user:lan
    PEP->>PIP: Kiểm tra tenant và nạp doc-A1
    PIP-->>PEP: Tenant, resource, trạng thái đáng tin
    PEP->>PIP: Tính active groups và grants theo tenant A
    PIP-->>PEP: Effective principals, grants, attributes
    PEP->>PDP: subject, action, resource, context
    PDP-->>PEP: PERMIT/DENY + reason
    alt PERMIT
        PEP-->>C: Tài nguyên được phép đọc
    else DENY
        PEP-->>C: 403 hoặc 404 theo chính sách
    end
```

Các nguyên tắc bắt buộc:

1. **Xác thực actor trước:** Token hợp lệ chỉ xác định principal; không chứng minh quyền trên `doc-A1`.
2. **Kiểm tra tenant trước khi áp grant:** Việc gửi `tenantId=A` là lựa chọn ngữ cảnh từ client, phải đối chiếu membership và tài nguyên.
3. **Nạp membership từ nguồn tin cậy:** Không tin `groups: ["admin"]` trong request body; claim nhóm trong token phải có nguồn phát hành đáng tin và thời gian hiệu lực phù hợp.
4. **Đánh giá quyền theo action và đối tượng:** Group có `read` không có `update`; một grant trên `doc-A1` không tự áp dụng lên `doc-A2`.
5. **Giải quyết xung đột rõ ràng:** Trong ví dụ dưới đây, quy tắc **explicit deny thắng permit**; không có rule cho phép thì `DENY`.
6. **Thực thi tại server:** Ẩn nút trên UI chỉ giúp trải nghiệm; API, service, batch job, export và đường truy cập dữ liệu đều phải cưỡng chế quyền.

Các API nên trả `401` khi thiếu xác thực hợp lệ, `403` khi không đủ quyền. Với đối tượng không được phép biết tồn tại, có thể dùng `404` nhất quán để hạn chế tiết lộ dữ liệu.

## 6. Ví dụ TypeScript: ACL cho user và group

Đoạn mã sau triển khai **policy minh họa** cho tài liệu của một tenant. Nó hỗ trợ membership **trực tiếp** giữa user/service principal với group; chưa hỗ trợ group lồng nhau. Cơ chế kết hợp là **deny-overrides**: một grant `DENY` áp dụng sẽ ưu tiên hơn mọi grant `PERMIT`. Tài liệu bị khóa cấm cập nhật, nhưng có thể đọc nếu có quyền.

Đầu vào `groups`, `groupMembers`, `grants`, `actor` và `document` trong ví dụ phải được **server lấy từ dữ liệu đáng tin đã lọc theo tenant và tài nguyên**, chứ không từ JSON tùy ý do client gửi.

```ts
type ActorKind = "user" | "service";
type GrantPrincipalKind = ActorKind | "group";
type Action = "document:read" | "document:update";
type Effect = "PERMIT" | "DENY";

type Actor = {
  id: string;
  kind: ActorKind;
  active: boolean;
  tenantMemberships: Record<string, boolean | undefined>;
};

type Group = {
  id: string;
  tenantId: string;
  active: boolean;
};

type GroupMember = {
  tenantId: string;
  groupId: string;
  memberKind: ActorKind;
  memberId: string;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  status: "active" | "locked";
};

type Grant = {
  tenantId: string;
  resourceId: string;
  granteeKind: GrantPrincipalKind;
  granteeId: string;
  action: Action;
  effect: Effect;
  active: boolean;
};

type AuthzRequest = {
  actor: Actor | null;
  activeTenantId: string;
  action: Action;
  document: Document;
  groups: Group[];
  groupMembers: GroupMember[];
  grants: Grant[];
};

type Decision = {
  allowed: boolean;
  reason: string;
  matchedGrant?: string;
};

const permit = (grant: Grant): Decision => ({
  allowed: true,
  reason: "ACL_PERMIT",
  matchedGrant: grant.granteeKind + ":" + grant.granteeId,
});

const deny = (reason: string, grant?: Grant): Decision => ({
  allowed: false,
  reason,
  matchedGrant: grant
    ? grant.granteeKind + ":" + grant.granteeId
    : undefined,
});

function authorizeDocument(req: AuthzRequest): Decision {
  const { actor, activeTenantId, document, action } = req;
  if (!actor || !actor.active) return deny("NO_ACTIVE_ACTOR");
  if (actor.tenantMemberships[activeTenantId] !== true) {
    return deny("NO_TENANT_MEMBERSHIP");
  }
  if (document.tenantId !== activeTenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (action === "document:update" && document.status === "locked") {
    return deny("DOCUMENT_LOCKED");
  }

  const activeGroupIds = new Set(
    req.groups
      .filter(g => g.active && g.tenantId === activeTenantId)
      .map(g => g.id)
  );

  const effectiveGroupIds = new Set(
    req.groupMembers
      .filter(m =>
        m.active &&
        m.tenantId === activeTenantId &&
        m.memberKind === actor.kind &&
        m.memberId === actor.id &&
        activeGroupIds.has(m.groupId)
      )
      .map(m => m.groupId)
  );

  const applicableGrants = req.grants.filter(g => {
    if (!g.active || g.tenantId !== activeTenantId ||
        g.resourceId !== document.id || g.action !== action) {
      return false;
    }
    const direct =
      g.granteeKind === actor.kind && g.granteeId === actor.id;
    const viaGroup =
      g.granteeKind === "group" && effectiveGroupIds.has(g.granteeId);
    return direct || viaGroup;
  });

  // Policy minh họa: explicit deny ưu tiên hơn mọi permit.
  const denied = applicableGrants.find(g => g.effect === "DENY");
  if (denied) return deny("ACL_EXPLICIT_DENY", denied);

  const allowed = applicableGrants.find(g => g.effect === "PERMIT");
  if (allowed) return permit(allowed);

  return deny("NO_APPLICABLE_PERMIT"); // Deny by default.
}
```

**Giới hạn có chủ đích của ví dụ:** Mã chỉ đánh giá grant trực tiếp theo user/service và group membership trực tiếp. Nó chưa hiện thực RBAC, nested group, ngày hết hạn membership, cờ ngữ cảnh động hoặc bộ máy policy tổng quát. Trong hệ thống thực, phải kiểm tra tính hợp lệ schema tại biên server, bảo vệ truy vấn tenant, định nghĩa rõ quyền của service principal và quản lý nguồn dữ liệu role/ACL.

Ví dụ luồng API (pseudocode):

```ts
async function readDocumentHandler(request) {
  const actor = await verifiedActorFromSession(request);
  if (!actor) return http(401);

  // Giá trị tenant từ route phải được xác minh qua membership của actor.
  const tenantId = request.params.tenantId;
  const doc = await db.documents.findFirst({
    where: { id: request.params.documentId, tenantId },
  });
  if (!doc) return http(404);

  // Các hàm này phải lấy dữ liệu tin cậy, theo tenant, resource.
  const groups = await loadGroupsForTenant(tenantId);
  const groupMembers = await loadMembershipsForActor(actor, tenantId);
  const grants = await loadGrantsForDocument(doc.id, tenantId);

  const decision = authorizeDocument({
    actor,
    activeTenantId: tenantId,
    action: "document:read",
    document: doc,
    groups,
    groupMembers,
    grants,
  });
  auditDecision({ actorId: actor.id, tenantId, docId: doc.id, decision });
  if (!decision.allowed) return http(403);

  return permittedDocumentResponse(doc);
}
```

Đây là pseudocode để minh họa kiến trúc; các hàm xác thực, truy vấn, audit và trả kết quả cần được triển khai trong ứng dụng. **Không gọi `authorizeDocument` bằng danh sách group/ACL do client gửi**. Với thao tác ghi, phải giữ điều kiện quyền và trạng thái còn đúng tại thời điểm commit, dùng transaction/conditional update hoặc tái kiểm tra khi cần để tránh **TOCTOU** (quyền đã thay đổi sau lúc kiểm tra).

## 7. Nested group, nhóm động và quyền gián tiếp

### Group lồng nhau (nested group)

Một hệ thống có thể cho phép `g-team-blue` là **group con** của `g-project-readers`. Nếu chính sách quy định thành viên nhóm con kế thừa quyền nhóm cha, một user thuộc `g-team-blue` có thể thừa hưởng grant của `g-project-readers` mà không được gán trực tiếp.

```text
user:lan
  -> member of g-team-blue
  -> g-team-blue is member of g-project-readers
  -> g-project-readers has document:read on doc-A1
```

Khi hỗ trợ lồng nhóm, phải định nghĩa **hướng kế thừa** và dùng thuật toán duyệt đồ thị có tập `visited` để không lặp vô hạn khi có chu trình `A → B → A`. Cần giới hạn chiều sâu/số nút, loại các group không hoạt động, ngăn lồng xuyên tenant trái chính sách và kiểm thử transitive membership. Nếu sản phẩm **không hỗ trợ nested group**, request chỉ dựa vào quan hệ gián tiếp phải bị từ chối; không suy diễn kế thừa.

Ví dụ ý tưởng (pseudocode):

```text
effectiveGroups(actor, tenant):
    queue = các group trực tiếp hợp lệ của actor trong tenant
    visited = {}
    while queue chưa rỗng:
        group = queue.pop()
        if group không hợp lệ hoặc đã nằm trong visited: tiếp tục
        visited.add(group)
        for parent in các group cha hợp lệ cùng tenant:
            queue.push(parent)
    return visited
```

### Nhóm động (dynamic group)

Nhóm động có membership được tính từ thuộc tính, ví dụ: “nhân viên phòng kiểm toán còn làm việc tại tenant A”. Đây là sự kết hợp group với **ABAC**: nhóm là đối tượng có thể nhận grant, còn tư cách thành viên phải được tính từ dữ liệu thuộc tính tin cậy. Thay đổi phòng ban hoặc trạng thái nhân sự cần làm quyền hiệu lực thay đổi theo quy định; không dựa vào một claim cũ vô thời hạn.

### Group hệ thống hoặc nhóm quá rộng

Các group như `all-users`, `all-authenticated-users` hay “mọi nhân viên” có thể chứa nhiều principal hơn dự kiến. Khi cấp quyền lên tài nguyên nhạy cảm, cần kiểm tra phạm vi thật, cách nhóm được tính và liệu service principals cũng có thể thuộc nhóm đó. Quy tắc wildcard/mọi thành viên phải được thiết kế riêng, tránh lấy “đã đăng nhập” làm điều kiện đủ để đọc dữ liệu.

## 8. Quản lý membership cũng là một hành động cần phân quyền

Group principal giúp quản trị quyền, nhưng cũng tạo một **đường nâng quyền gián tiếp**:

```mermaid
flowchart LR
    A[Attacker có quyền sửa membership] --> B[Thêm chính mình vào group quyền cao]
    B --> C[Kế thừa role hoặc ACL nhạy cảm]
    C --> D[Đọc/sửa tài nguyên ngoài phạm vi ban đầu]
```

Do đó, API `POST /groups/{id}/members`, `DELETE /groups/{id}/members/{userId}`, thao tác gán role cho group, chỉnh group cha và thay thuộc tính nhóm động phải có **policy riêng**. Chẳng hạn:

- **group:member:add**: chỉ group administrator hoặc người được ủy quyền tại đúng tenant được thêm thành viên; có thể cần phê duyệt đối với nhóm nhạy cảm.
- **group:member:remove**: cũng phải kiểm tra quyền, tránh xóa thành viên của tenant khác.
- **group:grant:update**: chỉ người quản lý quyền tài nguyên/tenant mới có thể cấp hoặc thu hồi ACL/role binding.
- **group:nesting:update**: phải bảo vệ việc gắn nhóm con vào nhóm cha quyền cao, kiểm tra chu trình và ranh giới tenant.

Không nên coi **người tạo group** mặc nhiên là người có quyền cấp bất kỳ permission nào cho group. Quyền quản lý membership và quyền quản lý grant cần được phân tách; một người có thể được phép mời thành viên vào nhóm dự án thông thường nhưng **không thể** gán nhóm đó quyền xem bảng lương.

Với nhóm nhạy cảm, hữu ích khi có phê duyệt hai người, thời hạn membership, nhật ký actor/target, rà soát định kỳ và cảnh báo các thay đổi đột biến. Các bước trên là biện pháp quản trị tùy mức rủi ro; policy cốt lõi vẫn phải được server thực thi.

## 9. Thu hồi quyền, cache và kiểm toán

Một grant ở cấp group chỉ có hiệu lực khi **các mắt xích đều còn hợp lệ**: actor hoạt động, membership tenant hoạt động, membership group hợp lệ, group hoạt động, grant còn hiệu lực và resource thuộc phạm vi được cấp. Khi xóa thành viên khỏi group, quyền kế thừa **phải mất hiệu lực** theo hợp đồng thu hồi của hệ thống, kể cả nếu bản thân ACL trên tài nguyên chưa đổi.

Những tình huống cần thiết kế:

- **Token/claim cũ:** Token có chữ ký hợp lệ nhưng vẫn chứa group của người vừa bị xóa khỏi nhóm. Quy định thời gian sống, refresh và tra cứu quyền đủ mới cho nghiệp vụ nhạy cảm.
- **Cache group membership:** Cache giúp giảm tải nhưng có thể cấp quyền cũ. Cần TTL/invalidation và chỉ dùng cache theo mức độ rủi ro cho phép; cache key nên gồm principal và tenant.
- **Cache permission/ACL:** Grant bị thu hồi hoặc tài nguyên đổi tenant/trạng thái phải làm quyết định mới phản ánh thay đổi.
- **Thay đổi trong lúc ghi:** Nếu membership bị thu hồi giữa lúc PDP cho phép và DB commit, cần xác định yêu cầu hiệu lực thu hồi và dùng khóa/transaction/kiểm tra lại phù hợp.
- **Lỗi PIP/PDP:** Nếu không lấy được group hoặc không đánh giá được quyền, mặc định từ chối thao tác được bảo vệ và ghi lỗi để vận hành xử lý.

Một sự kiện kiểm toán có thể lưu:

| Thuộc tính | Ví dụ | Tác dụng |
| --- | --- | --- |
| `requestId`, `timestamp` | Mã tương quan và thời gian | Tái dựng yêu cầu |
| `actorId`, `actorKind`, `tenantId` | `user:lan`, `user`, `A` | Biết **ai** gọi API trong tenant nào |
| `action`, `resourceType`, `resourceId` | `document:read`, `document`, `doc-A1` | Định vị thao tác và đối tượng |
| `effect`, `reason` | `PERMIT`, `ACL_PERMIT` | Phân biệt cho phép và từ chối |
| `matchedPrincipal`, `matchedGrant` | `group:g-auditors` và grant tương ứng | Giải thích **quyền kế thừa từ đâu** |
| `policyVersion`, `executionOutcome` | `v3`, `returned`/`blocked`/`failed` | Liên hệ quyết định với chính sách và kết quả thực thi |

Ngoài log quyết định, hãy ghi **thao tác quản trị group**: ai đã thêm/xóa thành viên, gán/thu hồi quyền cho group, thời điểm và lý do phê duyệt. Chỉ lưu thông tin cần thiết, tránh access token, mật khẩu hay dữ liệu nhạy cảm trong log; giới hạn ai được xem và sửa log. Client không cần nhận toàn bộ mã lý do nội bộ nếu điều đó tiết lộ danh sách nhóm hoặc sự tồn tại của tài nguyên bị cấm.

## 10. Kiểm thử Group principal có hệ thống

Tạo fixture minh họa: tenant A và B độc lập; `doc-A1` thuộc A, đang `active`; `g-readers` là group hoạt động của A, có `PERMIT document:read` trên `doc-A1`. Lan là thành viên hoạt động của A và `g-readers`. Các tình huống dưới đây giả định **policy deny-overrides**, không có rule khác cho phép trừ khi mô tả.

| Ca | Dữ kiện thay đổi | Action | Kỳ vọng |
| --- | --- | --- | --- |
| 1 | Lan còn membership hợp lệ của `g-readers` | `read doc-A1` | `PERMIT` |
| 2 | Minh thuộc A nhưng không thuộc `g-readers`, không có grant trực tiếp | `read doc-A1` | `DENY` |
| 3 | Lan thuộc group chỉ có `read` | `update doc-A1` | `DENY` |
| 4 | Thu hồi membership `g-readers` của Lan | `read doc-A1` | `DENY` sau thời điểm thu hồi hiệu lực |
| 5 | Vô hiệu hóa `g-readers`, grant cũ vẫn tồn tại | `read doc-A1` | `DENY` |
| 6 | Lan có direct `DENY read`, group `PERMIT read` | `read doc-A1` | `DENY` theo deny-overrides |
| 7 | Lan được cấp direct `PERMIT read`, group có `DENY read` | `read doc-A1` | `DENY` theo deny-overrides |
| 8 | Request chọn tenant A nhưng truyền ID tài liệu của B | `read doc-B1` | `DENY`/API có thể trả `404` |
| 9 | Group cùng tên ở tenant B; Lan chỉ là thành viên group của A | `read doc-B1` | `DENY` nếu không có grant hợp lệ tại B |
| 10 | `doc-A1` bị khóa, group có `PERMIT update` | `update doc-A1` | `DENY` do trạng thái khóa |
| 11 | Group con kế thừa group cha, nhưng engine hiện tại **chỉ hỗ trợ membership trực tiếp** | `read` dựa trên membership gián tiếp | `DENY` cho đến khi chính sách/cách tính hỗ trợ rõ ràng |
| 12 | Claim `groups=["g-readers"]` do client tự sửa, không có membership ở DB | `read doc-A1` | `DENY` |
| 13 | Người không có `group:member:add` gọi API thêm chính mình vào `g-readers` | `add member` | `DENY`, không thay membership |
| 14 | Dịch vụ policy không truy xuất được membership | `read doc-A1` | Không được trả dữ liệu (`DENY`/fail closed) |

Kiểm thử ở nhiều lớp:

1. **Unit test:** thử từng quan hệ và thuật toán kết hợp grant, đặc biệt trường hợp `PERMIT` và `DENY` cùng khớp, quyền trực tiếp và quyền qua nhóm.
2. **Integration test:** gọi API với hai principal cùng role nhưng khác membership, kiểm tra DB/query và HTTP response thực sự; đổi `resourceId`, `tenantId`, `groupId` trong route/body.
3. **Kiểm thử quản trị:** người quản lý group thông thường thử gán nhóm vào role admin, tự thêm vào nhóm quyền cao, thêm người từ tenant khác, gắn nhóm con vào nhóm cha không được phép.
4. **Thu hồi và thời gian:** thay membership/group status/grant; kiểm tra ảnh hưởng của cache, token cũ và trường hợp quyền thay đổi giữa check và commit.
5. **Bất biến (property-based):** user chỉ có membership ở A không bao giờ được thừa hưởng group grant dành riêng cho B; group không hoạt động không bao giờ tạo `PERMIT`; thiếu grant cho action thì phải `DENY`.

Test UI chỉ kiểm tra nút ẩn/hiện là chưa đủ: client có thể gọi trực tiếp endpoint. Cần kiểm tra cả truy vấn danh sách, tìm kiếm, download, export và background worker. Các bài kiểm thử nên bắt đầu từ **quy định nghiệp vụ** và xác nhận trạng thái dữ liệu sau request, tránh chỉ viết test lặp lại cấu trúc hàm `authorizeDocument`.

## 11. Bài tập thực hành

Tại tenant `North`:

- Group `north-auditors` nhận `PERMIT document:read` trên `financial-01`.
- Group `north-editors` nhận `PERMIT document:update` trên `financial-01`.
- An là thành viên hoạt động của `North` và cả hai group.
- Bình là thành viên `North` nhưng chưa thuộc group nào.
- `financial-01` có trạng thái `active`.

Hãy xác định quyết định và giải thích nguyên nhân trong các trường hợp:

1. An đọc `financial-01`.
2. Bình sửa `financial-01`.
3. An sửa `financial-01` sau khi membership `north-editors` bị thu hồi và không có grant trực tiếp.
4. An đọc `financial-01` khi có thêm direct `DENY document:read` cho An.
5. An thử đọc tài liệu thuộc tenant `South` trong request đặt tenant `North`.
6. Bình tự gọi API thêm mình vào `north-auditors` nhưng không được cấp quyền quản lý membership.

**Đáp án tham khảo:**

| Câu | Kết quả | Giải thích |
| --- | --- | --- |
| 1 | `PERMIT` | Membership hợp lệ, ACL group cho `read`, không có quy tắc từ chối |
| 2 | `DENY` | Bình không có grant `update` trực tiếp hoặc qua group |
| 3 | `DENY` | Quyền từ `north-editors` mất khi membership bị thu hồi |
| 4 | `DENY` | Direct `DENY` thắng group `PERMIT` theo policy đã chọn |
| 5 | `DENY` | Bản ghi khác tenant; biết ID không đồng nghĩa được truy cập |
| 6 | `DENY` | Thêm thành viên là thao tác quản trị riêng; phải chặn trước khi thay đổi membership |

## 12. Ghi nhớ

**Group principal là một danh tính tập thể có thể nhận quyền**, giúp tổ chức ACL và RBAC hiệu quả hơn. Với mỗi yêu cầu, **actor thực** vẫn phải được xác thực và kiểm toán; server cần xác minh **membership và tenant**, tính **tập principal hiệu lực**, đánh giá đúng **action/resource/context** rồi cưỡng chế kết quả theo chính sách (thường là **mặc định từ chối**). An toàn của group-based authorization phụ thuộc đồng thời vào quyền sử dụng tài nguyên, quyền **quản lý thành viên và grant**, cách xử lý nhóm lồng nhau, thời điểm thu hồi và các bài kiểm thử truy cập cấp đối tượng/xuyên tenant.
