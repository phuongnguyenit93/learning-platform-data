# Relationship change — Thay đổi quan hệ trong phân quyền dựa trên quan hệ

> **Chương:** Relationship-based  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Chủ đề:** Quản lý an toàn việc **tạo, sửa, thu hồi và hết hạn các quan hệ quyền** trong ReBAC, từ chính sách quyết định ai được thay đổi một cạnh cho đến tính nhất quán sau khi thay đổi.

Trong hệ thống cộng tác, `u17` sở hữu tài liệu `doc42` và chia sẻ tài liệu đó cho `u18`. Hệ thống tạo một quan hệ:

~~~text
document:doc42#viewer@user:u18
~~~

Nhờ quan hệ đó, bộ máy **Relationship-Based Access Control (ReBAC)** có thể quyết định `u18` được đọc tài liệu. Nhưng nếu một API cho phép người gọi tự gửi và lưu bất kỳ quan hệ nào, `u18` có thể tự tạo:

~~~text
document:doc42#owner@user:u18
~~~

Khi ấy một cơ chế kiểm tra quyền đọc có thể vẫn hoạt động **đúng theo dữ liệu**, trong khi dữ liệu quyền đã bị **thay đổi trái phép**. Vì thế, bảo vệ ReBAC không chỉ là hỏi “ai đang có quan hệ gì?” mà còn là hỏi **“ai được phép tạo, xóa hoặc thay thế quan hệ nào, trên đối tượng nào, trong tenant nào?”**

**Relationship change** là việc thay đổi các cạnh trong đồ thị quan hệ mà PDP dùng để suy quyền. Những thao tác này là **sensitive operations** và phải qua xác thực chủ thể, xác định action, resolve resource, áp policy, thực thi tại server, kiểm soát tính nhất quán và ghi audit. Bài học kết nối mô hình **subject – action – resource – context**, RBAC, ABAC, quyền cấp đối tượng, tenant isolation và các lỗi BFLA/BOLA.

Sau bài học, bạn có thể:

- Phân biệt **permission check** với **relationship mutation**.
- Mô hình hóa quan hệ user, group, project, document bằng tuple/graph.
- Thiết kế chính sách **ai được add/revoke relation nào** và chống self-grant.
- Xử lý quyền kế thừa, group membership, parent change, ownership transfer và cross-tenant sharing.
- Thiết kế transaction, revision, consistency, cache invalidation, idempotency và audit.
- Viết ví dụ TypeScript, SQL và kiểm thử tình huống grant/revoke thực tế.

## 1. Relation và relationship change là gì?

Một *relation* mô tả mối liên hệ giữa các thực thể:

~~~text
document:doc42#owner@user:u17
document:doc42#viewer@user:u18
group:g7#member@user:u19
project:p1#viewer@group:g7#member
document:doc42#parent@project:p1
~~~

Đây là cú pháp tuple **minh họa**: loại/ID tài nguyên, tên relation, loại/ID chủ thể. Các engine như Zanzibar-like, graph-policy service hoặc ứng dụng tự triển khai có schema và semantics riêng.

Trong một policy cụ thể, quyền có thể được suy từ các quan hệ:

~~~text
document.readContent =
  owner
  OR direct viewer
  OR viewer của parent project

document.updateContent =
  owner OR editor
  VÀ document.status = draft
  VÀ document.locked = false
~~~

Một **relationship change** có thể làm tập quyền hiệu lực đổi ngay cả khi không sửa role hoặc permission code:

| Loại thay đổi | Ví dụ | Hệ quả |
|---|---|---|
| Add/grant | Thêm viewer@u20 cho doc42 | Mở đường đọc |
| Remove/revoke | Xóa viewer@u18 khỏi doc42 | Thu hồi một đường quyền |
| Promote/demote | Viewer thành editor | Thay mức quyền |
| Group membership | Thêm u20 vào g7 | Kế thừa quyền của cả nhóm |
| Parent change | Di chuyển doc42 từ p1 sang p2 | Đổi tập quyền thừa kế |
| Ownership transfer | Chuyển owner từ u17 sang u20 | Chuyển quyền quản trị |
| Expiration | Share viewer hết hạn | Không còn quyền theo thời gian |
| Delegation | Ủy quyền share có giới hạn | Mở khả năng cấp quyền cho người khác |

**Relation là một dữ kiện chính sách**, không phải giấy phép tuyệt đối. `viewer` có thể đóng góp quyền đọc, nhưng tenant, tình trạng tài khoản, classification và các điều kiện khác vẫn được đánh giá khi request thật đến.

## 2. Check permission và mutate relation là hai action khác nhau

Đọc tài liệu:

~~~text
CHECK:
  subject = u18
  action = document.readContent
  resource = doc42

PDP dùng graph quan hệ hiện hành để PERMIT/DENY.
~~~

Chia sẻ tài liệu:

~~~text
MUTATE:
  actor = u17
  action = document.shareViewer
  resource = doc42
  operation = add
  relation = viewer
  target = u20

PDP kiểm actor có quyền tạo cạnh; PEP chỉ ghi nếu PERMIT.
~~~

Cần **permission riêng**:

~~~text
document.readContent
document.shareViewer
document.grantEditor
document.revokeShare
document.transferOwnership
group.manageMembers
project.manageRelations
~~~

Người có `document.readContent` **không tự có** `document.shareViewer`. Người có `document.shareViewer` **không tự được thêm owner**. Người có quyền xóa một direct share cũng **không tự được sửa membership của group**.

Nếu API chỉ kiểm đăng nhập rồi cho thêm relation, đây là lỗi **Broken Function Level Authorization (BFLA)**. Nếu mutation nhắm tài liệu khác không thuộc quyền quản lý, nó còn có thể là **Broken Object Level Authorization (BOLA/IDOR)**.

## 3. Relation tuple gồm những thành phần nào?

Một tuple điển hình:

~~~text
<objectType>:<objectId>#<relation>@<subjectType>:<subjectId>
~~~

Một số hệ thống hỗ trợ subject tập hợp, như `group:g7#member`, và điều kiện theo thời gian. Lưu metadata tùy mô hình:

| Thuộc tính | Ví dụ | Bảo vệ |
|---|---|---|
| Object type/ID | document/doc42 | Phải resolve resource thật |
| Relation | viewer/editor/owner | Allowlist theo action |
| Subject type/ID | user/u20 hoặc group/g7 | Validate đúng loại và định danh |
| Tenant/scope | t1, p1 | Không tự lấy làm bằng chứng từ client |
| Condition | expiresAt, caveat | Dữ liệu tin cậy và semantics rõ |
| Policy schema version | document-policy-v4 | Check tương thích khi thay policy |
| Writer/creator | actor u17 | Audit, quản trị grant |
| Relation revision | 12 | Consistency và concurrency |

**Không tin một chuỗi tuple do client tạo ra đã hợp lệ chỉ vì parse được.** Schema phải kiểm object type, relation, target type và ranh giới tenant. Ví dụ relation `parent` có thể chỉ nhận subject là project; `owner` có thể chỉ nhận user, và việc thay chúng phải qua action riêng.

## 4. Tình huống xuyên suốt: hai tenant và một tài liệu

Giả sử:

~~~text
Tenant t1 / Project p1:
  u17: thành viên dự án, owner doc42
  u18: thành viên dự án, viewer trực tiếp doc42
  u19: project manager
  u20: thành viên dự án, chưa được share

Tenant t2 / Project p1:
  u17: viewer, không phải manager
  u30: project manager

Documents:
  doc42: t1/p1, owner=u17, draft, unlocked
  doc43: t1/p1, owner=u20, draft, unlocked
  doc44: t2/p1, owner=u30, draft, unlocked
  doc45: t1/p1, owner=u17, archived, locked

Direct tuple:
  doc42#viewer@u18
~~~

**Policy quản trị share minh họa:**

- Actor phải được xác thực, còn hoạt động và là thành viên tenant thật của resource.
- Owner được thêm hoặc thu hồi **viewer** trên tài liệu của mình khi tài liệu chưa bị khóa/archived.
- Project manager được thêm hoặc thu hồi **viewer/editor** trên tài liệu thuộc đúng project mà mình quản lý.
- Target khi được cấp mới phải là user active của **cùng tenant**.
- Không cho tạo/xóa `owner` qua API share.
- Các quan hệ group, project parent và cross-tenant share có các action riêng.
- Không có PERMIT đáng tin thì **không ghi**.

| Yêu cầu | Kết quả | Giải thích |
|---|---|---|
| u17 thêm viewer@u20 trên doc42 | PERMIT | Owner, đúng tenant |
| u17 thêm editor@u20 trên doc42 | DENY | Owner chỉ quản lý viewer |
| u19 thêm editor@u20 trên doc42 | PERMIT | Manager tại t1/p1 |
| u17 thêm viewer@u20 trên doc43 | DENY | Không phải owner/manager doc43 |
| u18 thêm viewer@u20 trên doc42 | DENY | Được đọc không đồng nghĩa được share |
| u17 thêm owner@u20 trên doc42 | DENY | Owner transfer phải qua action riêng |
| u17 thêm viewer@u20 trên doc44 | DENY | Resource thuộc t2 |
| u17 thêm viewer@u30 trên doc42 | DENY | Target không thuộc t1 |
| u19 thêm viewer@u20 trên doc45 | DENY | Tài liệu archived/locked |
| u19 revoke viewer@u18 khỏi doc42 | PERMIT | Manager đúng project có quyền revoke |

Khi target sử dụng quyền sau đó, PDP vẫn phải check action, object và context. Một relation mới không tự cấp quyền với tài liệu khác hoặc tenant khác.

## 5. Quan hệ có thể cấp quyền gián tiếp

Ví dụ:

~~~mermaid
flowchart TD
  U18["user:u18"] -->|"member"| G7["group:g7"]
  G7 -->|"viewer"| P1["project:p1"]
  P1 -->|"parent"| D42["document:doc42"]
  U17["user:u17"] -->|"owner"| D42
  U20["user:u20"] -->|"direct viewer"| D42
~~~

Nếu policy cho người thuộc nhóm viewer của project đọc tài liệu con, **một thao tác thêm `u21` vào g7 có thể mở quyền trên hàng trăm tài liệu**.

Vì vậy, người thiết kế phải kiểm cả:

- **Cạnh trực tiếp** nào được tạo/xóa?
- **Đường suy quyền** nào sẽ xuất hiện hoặc biến mất?
- **Fan-out**: thay đổi ảnh hưởng bao nhiêu resource?
- Có quyền kế thừa qua nhiều group/parent không?
- Có chu trình hoặc graph quá sâu không?
- Có vượt tenant hoặc classification không?

Trước các thay đổi lớn, công cụ quản trị có thể hiển thị **dự kiến tăng/giảm quyền hiệu lực**. Đây là bước review hữu ích, nhưng không thay quyết định policy khi commit.

## 6. Actor có được thay đổi quan hệ đó không?

Một API không nên nhận tùy ý:

~~~http
POST /relations
Content-Type: application/json

{
  "object": "document:doc42",
  "relation": "owner",
  "subject": "user:u18"
}
~~~

mà không kiểm actor/action.

Policy tổng quát:

~~~text
authorizeRelationChange(
  actor,
  operation,        // add hoặc remove
  resource,
  relation,
  target,
  context
)
~~~

Cần xác minh:

1. Actor xác thực hợp lệ và không bị đình chỉ.
2. Operation và relation **được registry hỗ trợ**.
3. Resource được resolve ở server theo đúng tenant/project/parent.
4. Actor có quyền **quản lý chính relation đó** trên resource.
5. Target type/ID và membership đủ điều kiện.
6. Tài nguyên/status/classification cho phép thay đổi.
7. Điều kiện tenant, SoD, approval, MFA nếu policy yêu cầu.
8. Không có rule chặn; PIP/PDP lỗi không fail-open.
9. Ghi graph qua PEP và transaction bảo vệ trạng thái lúc commit.

**Grant và revoke không nhất thiết cùng quyền.** Owner có thể cấp viewer nhưng không được xóa quyền truy cập bắt buộc của auditor; project manager có thể revoke editor nhưng không được chuyển owner. Các loại relation cần được mô hình hóa rõ.

## 7. Self-grant và đường nâng quyền gián tiếp

Một user có viewer có thể thử:

~~~text
u18 -> add(doc42#owner@u18)
~~~

Hoặc:

~~~text
u18 -> add(group:g7#member@u18)
g7 có viewer ở project p1
=> u18 được đọc mọi document p1
~~~

Nếu chỉ bảo vệ API share tài liệu mà bỏ API quản lý group, user có thể vượt quyền **qua một quan hệ khác**.

Phòng vệ:

- Mọi mutation trên **quan hệ ảnh hưởng authorization** đều cần action/policy riêng.
- Không dùng quyền đọc để cấp quyền quản trị grant.
- Relation type được giới hạn; không cho chọn `owner` hoặc `admin` bất kỳ.
- Target tenant/group và project được resolve độc lập.
- Delegation có giới hạn hành động, thời hạn, scope và mức quyền có thể cấp.
- Kiểm SoD/approval khi cấp role mạnh hoặc thay chính sách.
- Audit các mutation tự cấp hoặc phát sinh từ nhiều đường gián tiếp.

**Quy tắc nền:** Một người chỉ có thể ủy quyền **đúng phạm vi được policy cho phép**, không phải toàn bộ quyền họ đang có.

## 8. Ranh giới tenant, project và object

Một mutation có thể khai:

~~~text
tenantId=t1
documentId=doc42
targetUserId=u30
relation=viewer
~~~

Nhưng server phải tự xác định:

~~~text
doc42.tenantId = t1
u30.membership(t1) = none
=> DENY theo chính sách chia sẻ nội tenant
~~~

Tương tự, `projectId=p1` có thể trùng giữa t1 và t2; không chỉ tra project ID mà quên tenant. Actor `manager@t1/p1` không trở thành manager ở `t2/p1`.

Đối với **cross-tenant collaboration**, nên có chức năng rõ như `document.inviteExternalViewer` với xác minh danh tính khách mời, hạn dùng, scope, approval và khả năng thu hồi. Không “tạm bỏ kiểm tenant” trong API share chung.

### Quan hệ cha–con

Tài liệu có thể thừa kế quyền từ project/folder. Đổi `document#parent` từ `p1` sang `p2` là **một thay đổi quyền**, không chỉ sửa metadata. Server cần kiểm cả **quyền rời nguồn**, **quyền vào đích**, tenant, classification, hiện trạng resource, các quyền kế thừa và việc chuyển có nguyên tử hay không.

## 9. Chu trình và giới hạn đồ thị quan hệ

Các group có thể lồng nhau:

~~~text
group:g1#member@group:g2
group:g2#member@group:g3
group:g3#member@group:g1
~~~

Một cấu hình có chu trình có thể khiến bộ resolver tự viết chạy đệ quy vô hạn. Một số engine có semantics và thuật toán riêng để xử lý graph; ứng dụng **không được tự suy rằng cấu hình sai sẽ luôn được xử lý an toàn**.

Khi nhận relationship mutation:

- Validate subject/object/relation type theo schema.
- Kiểm cycle đối với **quan hệ được yêu cầu là DAG hoặc cây**.
- Hạn chế depth, fan-out và tổng số cạnh nếu phù hợp.
- Tránh quan hệ đến resource đã xóa hoặc tenant khác.
- Dùng visited set và giới hạn chi phí cho graph traversal tự viết.
- Kiểm closure/cache được cập nhật theo version khi graph đổi.
- Test group tự chứa nó, nhiều đường dẫn trùng và chu trình gián tiếp.

Cycle detection bảo vệ tính đúng đắn và khả dụng, nhưng **không thay authorization**.

## 10. PEP – PDP – PIP – PAP cho thao tác thay quan hệ

~~~mermaid
flowchart TD
  A[Client yêu cầu add hoặc revoke] --> B[Authentication lấy actor]
  B --> C[PEP xác định action relation target]
  C --> D[PIP lấy resource tenant membership owner]
  E[PAP cung cấp schema policy version] --> F[PDP đánh giá mutation]
  D --> F
  F --> G{PERMIT cuối?}
  G -- Không --> H[Không ghi graph]
  G -- Có --> I[Transaction cập nhật relation và revision]
  I --> J[Outbox và cache invalidation]
  H --> K[Audit decision và outcome]
  J --> K
~~~

| Vai trò | Trách nhiệm |
|---|---|
| PEP | Chặn ở REST, GraphQL, gRPC, worker, admin API |
| PDP | Quyết định ai được thay cạnh nào trên object nào |
| PIP | Tải relation hiện hành, owner, role, group, project, tenant |
| PAP | Quản lý schema, policy phiên bản, review thay đổi |
| Relation store | Lưu cạnh và revision với transaction/integrity |
| Audit/outbox | Ghi actor, thay đổi, hiệu lực, outcome |
| Graph evaluator/cache | Đọc đúng phiên bản và invalidation |

Các vai trò có thể cùng nằm trong một backend. Quan trọng là **không có đường ghi tuple bỏ qua PEP/PDP**.

## 11. TypeScript: mô hình dữ kiện cho mutation

Đoạn mã dưới áp policy mục 4 và **chỉ hỗ trợ direct share tới user cùng tenant**. Các quan hệ group, parent và transfer owner là nghiệp vụ riêng.

~~~ts
type Relation = "viewer" | "editor";
type Operation = "add" | "remove";
type ProjectRole = "member" | "manager";

type Subject = { id: string; suspended: boolean };

type Membership = {
  userId: string;
  tenantId: string;
  active: boolean;
};

type ProjectMembership = {
  userId: string;
  tenantId: string;
  projectId: string;
  role: ProjectRole;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  status: "draft" | "published" | "archived";
  locked: boolean;
  aclRevision: number;
};

type ShareChange = {
  operation: Operation;
  relation: Relation;
  targetUserId: string;
};

type EvaluationContext = {
  requestedTenantId: string;
  actorTenant: Membership | null;
  actorProject: ProjectMembership | null;
  targetTenant: Membership | null;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "document-share-v3";

function decision(
  effect: Decision["effect"],
  reasonCode: string
): Decision {
  return { effect, reasonCode, policyVersion: POLICY_VERSION };
}

const permit = (code: string) => decision("PERMIT", code);
const deny = (code: string) => decision("DENY", code);
~~~

**Trust boundary:** `Subject` phải lấy từ authentication; `Document` và membership phải từ server/PIP có thẩm quyền. `ShareChange` là **yêu cầu** của client, không phải quyền đã cấp. Runtime vẫn cần parse và kiểm enum/ID; TypeScript type không tự ngăn dữ liệu JSON bất kỳ.

## 12. TypeScript: đánh giá add/revoke share

~~~ts
function decideShareChange(
  actor: Subject,
  document: Document,
  change: ShareChange,
  ctx: EvaluationContext
): Decision {
  if (actor.suspended) return deny("ACCOUNT_SUSPENDED");

  const actorTenant = ctx.actorTenant;
  if (
    !actorTenant?.active ||
    actorTenant.userId !== actor.id ||
    actorTenant.tenantId !== document.tenantId ||
    document.tenantId !== ctx.requestedTenantId
  ) return deny("ACTOR_TENANT_MISMATCH");

  if (change.operation !== "add" && change.operation !== "remove") {
    return deny("UNKNOWN_OPERATION");
  }
  if (change.relation !== "viewer" && change.relation !== "editor") {
    return deny("RELATION_NOT_MANAGEABLE");
  }

  if (document.locked || document.status === "archived") {
    return deny("DOCUMENT_NOT_SHAREABLE");
  }

  const project = ctx.actorProject;
  const isManager =
    project?.active === true &&
    project.userId === actor.id &&
    project.tenantId === document.tenantId &&
    project.projectId === document.projectId &&
    project.role === "manager";

  const isOwner = document.ownerId === actor.id;
  if (!isOwner && !isManager) {
    return deny("SHARE_MANAGEMENT_NOT_GRANTED");
  }

  // Owner chỉ quản lý viewer; editor cần manager.
  if (change.relation === "editor" && !isManager) {
    return deny("EDITOR_REQUIRES_MANAGER");
  }

  // Add yêu cầu target là thành viên đang active cùng tenant.
  if (change.operation === "add") {
    const target = ctx.targetTenant;
    if (
      !target?.active ||
      target.userId !== change.targetUserId ||
      target.tenantId !== document.tenantId
    ) return deny("TARGET_NOT_ELIGIBLE");
  }

  // Revoke không đòi target còn active: vẫn cần dọn grant cũ.
  return permit(change.operation === "add"
    ? "SHARE_ADD_ALLOWED" : "SHARE_REMOVE_ALLOWED");
}
~~~

Giải thích:

1. Actor và resource phải thuộc tenant đang yêu cầu.
2. Owner và project manager có mức thẩm quyền khác nhau.
3. Không cho relation `owner` hay `parent` qua API này.
4. Không cho mutation tài liệu locked/archived theo policy minh họa.
5. Target khi grant mới phải active cùng tenant.
6. Revoke vẫn có thể xóa grant cũ khi target đã rời tenant.
7. Đầu vào lỗi và relation lạ luôn DENY.

**Hạn chế:** Đây là hàm PDP học tập, không tự giải quyết sự thay đổi đồng thời của owner/membership, cũng không xử lý group share hoặc kiểm toán. Repository/transaction cần bảo vệ các điều kiện tại thời điểm commit.

### Unit test

~~~ts
const owner: Subject = { id: "u17", suspended: false };
const doc: Document = {
  id: "doc42", tenantId: "t1", projectId: "p1",
  ownerId: "u17", status: "draft", locked: false,
  aclRevision: 7
};
const ctx: EvaluationContext = {
  requestedTenantId: "t1",
  actorTenant: {
    userId: "u17", tenantId: "t1", active: true
  },
  actorProject: {
    userId: "u17", tenantId: "t1", projectId: "p1",
    role: "member", active: true
  },
  targetTenant: {
    userId: "u20", tenantId: "t1", active: true
  }
};

expect(decideShareChange(
  owner, doc,
  { operation: "add", relation: "viewer", targetUserId: "u20" },
  ctx
).effect).toBe("PERMIT");

expect(decideShareChange(
  owner, doc,
  { operation: "add", relation: "editor", targetUserId: "u20" },
  ctx
).effect).toBe("DENY");

expect(decideShareChange(
  owner, { ...doc, tenantId: "t2" },
  { operation: "add", relation: "viewer", targetUserId: "u20" },
  ctx
).effect).toBe("DENY");
~~~

Đây là unit test của chính sách, chưa chứng minh API hay relation store thực sự thực thi đúng.

## 13. Endpoint mutation: dùng command rõ, không nhận tuple tự do

Ví dụ:

~~~http
POST /tenants/t1/documents/doc42/shares
Content-Type: application/json

{"relation":"viewer","targetUserId":"u20"}
~~~

Revoke có thể dùng:

~~~http
DELETE /tenants/t1/documents/doc42/shares/u20/viewer
~~~

Server tự xác định actor và action. Không nhận `actorId`, `isManager` hoặc `ownerId` do client khai làm bằng chứng.

~~~ts
async function addShare(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  const parsed = parseSharePayload(request.body);
  if (!tenantId || !documentId || !parsed.ok) return http(400);

  const policyInputs = await loadTrustedShareContext({
    actorId: actor.id,
    tenantId,
    documentId,
    targetUserId: parsed.value.targetUserId
  });

  if (!policyInputs.document) return http(404);

  const result = decideShareChange(
    actor,
    policyInputs.document,
    {
      operation: "add",
      relation: parsed.value.relation,
      targetUserId: parsed.value.targetUserId
    },
    policyInputs.context
  );

  if (result.effect !== "PERMIT") return http(403);

  // Recheck quyền/revision và ghi atomically trong repository.
  const outcome = await relationStore.addIfAuthorized({
    actorId: actor.id,
    tenantId,
    documentId,
    relation: parsed.value.relation,
    targetUserId: parsed.value.targetUserId,
    expectedRevision: policyInputs.document.aclRevision
  });

  return outcome.applied ? http(204) : http(409);
}
~~~

Đây là **pseudocode kiến trúc**: `http`, `parse...`, repository và PIP adapter cần triển khai theo framework. Một PEP có quyết định PERMIT **không thể** tự bảo đảm mutation sau đó vẫn hợp lệ nếu dữ kiện đã đổi.

## 14. SQL: lưu direct shares và bảo vệ tính toàn vẹn

Một lược đồ minh họa:

~~~sql
CREATE TABLE document_shares (
  tenant_id       text NOT NULL,
  document_id     text NOT NULL,
  target_user_id  text NOT NULL,
  relation        text NOT NULL
      CHECK (relation IN ('viewer', 'editor')),
  created_by      text NOT NULL,
  created_at      timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
  expires_at      timestamptz NULL,
  PRIMARY KEY (
    tenant_id, document_id, target_user_id, relation
  )
);

CREATE TABLE document_acl_state (
  tenant_id       text NOT NULL,
  document_id     text NOT NULL,
  revision        bigint NOT NULL DEFAULT 0,
  PRIMARY KEY (tenant_id, document_id)
);
~~~

Production cần **foreign keys/composite tenant constraints**, indexing, quyền DB, history/audit, chính sách xóa target và cách kiểm expiry. Đây là bảng direct shares; không chứa relation `owner` để tránh đổi ownership qua API thường.

### Guarded INSERT cho viewer

~~~sql
-- $1 documentId, $2 tenantId
-- $3 targetUserId, $4 actorId đã xác thực
INSERT INTO document_shares (
  tenant_id, document_id, target_user_id, relation, created_by
)
SELECT d.tenant_id, d.id, target.user_id, 'viewer', $4
FROM documents AS d
JOIN tenant_memberships AS actor
  ON actor.user_id = $4
 AND actor.tenant_id = d.tenant_id
 AND actor.active = TRUE
JOIN users AS au
  ON au.id = $4
 AND au.suspended = FALSE
JOIN tenant_memberships AS target
  ON target.user_id = $3
 AND target.tenant_id = d.tenant_id
 AND target.active = TRUE
WHERE d.id = $1
  AND d.tenant_id = $2
  AND d.locked = FALSE
  AND d.status <> 'archived'
  AND (
    d.owner_id = $4
    OR EXISTS (
      SELECT 1
      FROM project_memberships AS pm
      WHERE pm.user_id = $4
        AND pm.tenant_id = d.tenant_id
        AND pm.project_id = d.project_id
        AND pm.role = 'manager'
        AND pm.active = TRUE
    )
  )
ON CONFLICT DO NOTHING
RETURNING tenant_id, document_id, target_user_id, relation;
~~~

**Không** thay literal `'viewer'` bằng chuỗi relation bất kỳ để tạo một API cho mọi cấp quyền. Grant editor cần guard chỉ dành manager. `ON CONFLICT DO NOTHING` ngăn duplicate row chứ không thay authorization hoặc quy tắc retry.

### Guarded DELETE

~~~sql
-- $1 documentId, $2 tenantId, $3 targetUserId
-- $4 actorId xác thực, $5 relation đã allowlist
DELETE FROM document_shares AS s
USING documents AS d,
      tenant_memberships AS m,
      users AS u
WHERE s.document_id = $1
  AND s.tenant_id = $2
  AND s.target_user_id = $3
  AND s.relation = $5
  AND d.id = s.document_id
  AND d.tenant_id = s.tenant_id
  AND d.locked = FALSE
  AND d.status <> 'archived'
  AND m.user_id = $4
  AND m.tenant_id = d.tenant_id
  AND m.active = TRUE
  AND u.id = $4
  AND u.suspended = FALSE
  AND (
    (d.owner_id = $4 AND s.relation = 'viewer')
    OR EXISTS (
      SELECT 1
      FROM project_memberships AS pm
      WHERE pm.user_id = $4
        AND pm.tenant_id = d.tenant_id
        AND pm.project_id = d.project_id
        AND pm.role = 'manager'
        AND pm.active = TRUE
    )
  )
RETURNING s.document_id, s.target_user_id, s.relation;
~~~

Query minh họa cho **revoke direct viewer/editor**, không cho xóa owner. `$5` phải qua runtime validation `viewer|editor`. Khi target đã rời tenant, revoke vẫn có thể dọn direct share; không đòi target còn active.

**Cần transaction hoặc locking thích hợp** nếu bảo đảm thu hồi quyền/chuyển owner phải có hiệu lực đồng thời; một query conditional trong isolation không phù hợp có thể chưa đủ chống mọi race với bảng khác.

## 15. Revoke một tuple không nhất thiết mất effective permission

Giả sử:

~~~text
doc42#viewer@user:u18
group:g7#member@user:u18
project:p1#viewer@group:g7#member
doc42#parent@project:p1
~~~

Xóa direct relation `doc42#viewer@u18` không tự xóa đường viewer qua group `g7` và parent project `p1`.

Cần phân biệt:

- **Revoke direct grant**: bỏ một tuple.
- **Revoke toàn quyền truy cập**: cần đánh giá *tất cả* đường grant và có thẩm quyền thay các quan hệ liên quan.

Không cho actor có quyền revoke direct share tự động xóa group membership hoặc project role của người khác để đạt mục tiêu “không còn access”; đó là action quản trị khác.

Một công cụ explain có thể trả grant path:

~~~text
u18 có read doc42 qua:
  A. doc42 direct viewer từ u17
  B. member group g7 -> project p1 viewer -> doc42
~~~

Sau khi thu hồi A, B vẫn còn. Công cụ explain cũng cần phân quyền để không lộ cấu trúc tenant/nhóm nhạy cảm.

## 16. Transfer ownership: không dùng generic share mutation

Chuyển owner từ u17 sang u20 là thao tác đặc biệt:

~~~text
document.transferOwnership(
  actor=u17,
  resource=doc42,
  target=u20
)
~~~

Nếu dùng hai thao tác rời rạc `remove owner u17` rồi `add owner u20`, có thể có lúc **không còn owner**. Đảo thứ tự có thể tạo **hai owner** tạm thời trong hệ thống chỉ cho một owner.

Một command transfer hợp lệ cần:

1. Permission chuyển ownership, actor/target đủ điều kiện.
2. Kiểm tenant/project, document state, classification, SoD.
3. MFA/acceptance/approval nếu policy yêu cầu.
4. Thay owner và các quan hệ liên quan **nguyên tử**.
5. Không vi phạm **last-owner invariant** nếu thiết kế cần đúng một owner.
6. Cập nhật revision, audit và cache.
7. Không để PATCH thường sửa `ownerId`.

Nếu hệ thống cho nhiều co-owner, định nghĩa bất biến tương ứng; không áp máy móc chính sách “đúng một owner” cho mọi sản phẩm.

## 17. TOCTOU và transaction khi quan hệ thay đổi

Ví dụ:

~~~text
T0: u17 là owner doc42, PDP -> PERMIT share.
T1: admin chuyển owner sang u20.
T2: u17 gửi INSERT dựa trên kết quả cũ.
T3: u18 có quyền mới dù u17 đã mất thẩm quyền.
~~~

Đây là **time-of-check to time-of-use (TOCTOU)**. Một transaction an toàn cần cân nhắc:

- Khóa/đọc lại document, membership, current relation theo isolation phù hợp.
- Dùng revision/expected revision để phát hiện thay đổi cạnh tranh.
- Recheck điều kiện actor, tenant, owner, status trước commit.
- Ghi relation + revision + audit/outbox trong transaction nhất quán.
- Trả conflict khi trạng thái đã đổi, không báo mutation thành công giả.
- Trong hệ thống phân tán, xác định sự nhất quán giữa authorization service và nguồn resource.

Một PERMIT tính trước **không phải token được quyền mutate vĩnh viễn**. Retry từ client phải chịu cùng chính sách và quy tắc concurrency.

### Idempotency

Unique constraint có thể ngăn add trùng. Revoke một tuple không tồn tại có thể là idempotent no-op theo API contract, nhưng cần phân biệt `APPLIED` với `ALREADY_ABSENT`. Idempotency không biến một request sai quyền thành hợp lệ.

## 18. Consistency sau grant và revoke

Trong hệ thống dùng nhiều replica/cache:

~~~text
T0: u17 revoke viewer@u18 trên doc42, transaction commit.
T1: u18 gọi GET doc42.
T2: PDP đọc snapshot cũ -> PERMIT sai mức bảo đảm.
~~~

Mức nhất quán cần được xác định theo yêu cầu bảo mật:

| Biện pháp | Lợi ích | Giới hạn |
|---|---|---|
| Revision-aware check | Check dựa trên phiên bản tối thiểu thích hợp | Engine phải thực sự hỗ trợ |
| Stronger consistency read | Giảm việc dùng graph cũ | Có thể tăng độ trễ |
| Cache invalidation | Loại quyết định cũ | Không phải lúc nào phát tán tức thì |
| Short TTL | Giới hạn thời gian stale | Không đảm bảo revoke ngay |
| Session/role revalidation | Phản ánh membership mới | Chưa đủ cho mọi relation path |
| Transaction/locking | Bảo vệ đồng thời khi ghi | Không tự xử lý replica lag |

Một số policy engine kiểu Zanzibar cung cấp **consistency token/revision**; tên gọi và đảm bảo phụ thuộc sản phẩm. Token này **không phải permission** và chỉ có ý nghĩa khi đường ghi/check thực sự tuân thủ semantics của nó.

Đối với yêu cầu “thu hồi có hiệu lực ngay với truy cập mới”, phải chọn cơ chế kiểm tra đáp ứng mục tiêu đó, không chỉ dùng cache TTL tùy ý rồi coi là an toàn.

### Grant lag khác revoke lag

Grant mới chưa được replica nhìn thấy có thể khiến user bị **DENY tạm thời**. Revoke cũ chưa cập nhật có thể khiến user tiếp tục **PERMIT trái ý định**, là rủi ro bảo mật lớn hơn. Chính sách cần định nghĩa rõ điều kiện fail-closed và khả năng đợi revision.

## 19. Cache quyền khi graph thay đổi

Một cache sai:

~~~text
permissionCache[userId + ":document.readContent"] = PERMIT
~~~

không phân biệt object và tenant. Một ALLOW trên doc42 có thể bị dùng cho doc43.

Cache decision cần xét:

~~~text
subject
action
resourceType/resourceId
tenantId
policyVersion
relevant relationship revision
relevant context và expiry
~~~

Nhưng cache key đúng chưa giải quyết **invalidation gián tiếp**:

- Thêm user vào group có thể ảnh hưởng mọi resource mà group được cấp quyền.
- Parent move thay tập người thừa kế quyền.
- Owner transfer thay thẩm quyền grant/revoke.
- Relation hết hạn khiến ALLOW cũ không còn hợp lệ.
- Policy change đổi nghĩa của viewer/editor dù tuple không đổi.

Với action nhạy cảm, có thể cần bypass cached final decision hoặc ép đọc snapshot có bảo đảm mạnh hơn.

## 20. Share có hạn, invitation và link chia sẻ

### Direct share hết hạn

~~~text
document:doc42#viewer@user:u18
expiresAt = 2026-12-01T00:00:00Z
~~~

PDP phải kiểm hạn bằng thời gian có thẩm quyền. **Cleanup job chạy trễ không thể là lý do vẫn PERMIT** sau expiry.

### Invitation

Một invitation `pending` chưa nhất thiết tạo grant. Khi target chấp nhận và danh tính/scope được xác minh, server mới tạo relation. Invitation cần hạn dùng, khả năng revoke và ràng buộc target đúng người/tenant.

### Share link

Một signed share link có thể là **bearer capability**. Ai giữ link có thể truy cập theo điều kiện của nó; vì vậy cần permission tạo link riêng, giới hạn object, TTL, classification, phương pháp thu hồi và kiểm soát lộ token. Không đồng nhất link công khai với direct user share.

### Delegation

Nếu người dùng được ủy quyền chia sẻ trong thời hạn, policy cần giới hạn họ chỉ cấp được relation/scope không vượt ủy quyền. Không để một người có thể **ủy quyền tiếp vô hạn** nếu chưa được cho phép.

## 21. Bulk mutation, worker và service account

Ví dụ API bulk:

~~~json
{
  "documentIds": ["doc42","doc43","doc44"],
  "targets": ["u18","u20"],
  "relation": "viewer"
}
~~~

Không thể check tài liệu đầu rồi cấp share cho cả batch. Mỗi cặp **(resource, relation, target)** cần được đánh giá hoặc có truy vấn lọc tương đương. Hai hợp đồng:

- **All-or-nothing:** Một tuple không hợp lệ thì không commit batch.
- **Per-item:** Xử lý từng phần hợp lệ, công bố kết quả theo cách không tiết lộ tài liệu ngoài scope.

Một worker có service account đủ quyền ghi relation không được dùng đặc quyền đó để xử lý mọi message do user ít quyền gửi. Cần xác thực service identity, actor gốc, operation đã được phép, tenant, resource, target, hạn hiệu lực và thời điểm tái kiểm tra.

Đây là nguy cơ **confused deputy**: service có đặc quyền bị điều khiển tạo quyền trái phép cho người khác.

## 22. Audit decision và mutation outcome

Một event điển hình:

~~~json
{
  "eventType": "authorization.relationship_change",
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-share-91",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.shareViewer",
  "resourceType": "document",
  "resourceId": "doc42",
  "operation": "add",
  "relation": "viewer",
  "targetType": "user",
  "targetId": "u20",
  "decision": "PERMIT",
  "reasonCode": "OWNER_CAN_SHARE_VIEWER",
  "policyVersion": "document-share-v3",
  "previousAclRevision": 7,
  "newAclRevision": 8,
  "enforcementResult": "APPLIED"
}
~~~

Nếu PDP PERMIT nhưng DB transaction conflict hoặc tuple đã tồn tại, outcome phải phản ánh `CONFLICT`/`ALREADY_PRESENT`, không ghi `APPLIED` giả.

Audit cần trả lời:

- Ai yêu cầu thay quan hệ nào trên object/tenant nào?
- Actor được quyền quản lý quan hệ vì owner, manager hay delegation nào?
- Tuple nào đã thực sự thay đổi?
- Policy version, graph revision và consistency context nào được sử dụng?
- Sau revoke, còn những grant paths nào?
- Có dấu hiệu self-grant, cấp owner/editor bất thường hoặc mass changes không?
- Cache/replica đã thỏa yêu cầu nhất quán chưa?

Không log token, cookie, secret link hay nội dung tài liệu. Quan hệ user-group cũng có thể là dữ liệu nhạy cảm, cần phân quyền audit và retention phù hợp.

## 23. Những lỗi thường gặp

| Lỗi | Tác động | Phòng vệ |
|---|---|---|
| API ghi tuple tự do | Self-grant owner/editor | Action/relation allowlist và PDP |
| Dùng quyền đọc để cấp share | Viewer tự cấp quyền | Permission share riêng |
| Tin actorId từ body | Giả owner/manager | Authentication |
| Tin tenant từ URL | Cross-tenant grant | Resolve object và target |
| Không kiểm target eligibility | Share tới user/group không hợp lệ | Membership/scope |
| Owner relation trong API viewer | Leo thang đặc quyền | Ownership transfer riêng |
| Group membership không bảo vệ | Bypass qua quyền kế thừa | group.manageMembers |
| Parent move như metadata thường | Đổi tập quyền kế thừa | Permission move/parent riêng |
| Không xử lý chu trình | Resolver lỗi/DoS | Graph schema và cycle limits |
| Revoke một tuple coi mất hết quyền | Quyền còn từ đường khác | Effective access explain |
| Cache dùng snapshot cũ | Revoke vẫn có PERMIT | Consistency/invalidation |
| Không recheck khi commit | TOCTOU | Transaction và revision |
| Retry tạo duplicate side effect | Audit/quyền không nhất quán | Unique/idempotency |
| Hết hạn phụ thuộc cleanup | Grant sống quá hạn | PDP kiểm expiry |
| Invite pending được coi là grant | Đối tượng chưa xác minh có quyền | Accept workflow |
| Bulk kiểm một resource | Grant ngoài scope | Check từng tuple |
| Worker tin queue message | Confused deputy | Verify authority/delegation |
| Audit chỉ ghi PERMIT | Không biết mutation thực tế | Decision và outcome tách biệt |

## 24. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Owner t1 add viewer@u20 trên doc42 | PERMIT, tuple được ghi |
| Owner t1 add editor@u20 | DENY |
| Manager t1/p1 add editor@u20 | PERMIT nếu scope hợp lệ |
| Viewer u18 tự add viewer@u20 | DENY |
| u17 grant trên doc43 không sở hữu | DENY |
| Actor giả danh u19 trong body | Không tăng quyền |
| Relation owner qua share API | Reject/DENY |
| Object t2 với route t1 | DENY |
| Target không là thành viên t1 | DENY |
| Document locked/archived | DENY theo policy |
| Add tuple trùng | Không ghi trùng; outcome rõ |
| Revoke tuple không tồn tại | Idempotent/no-op theo contract |
| Revoke direct viewer nhưng còn group path | User có thể vẫn đọc |
| Group membership tạo quyền gián tiếp | Chỉ qua group policy hợp lệ |
| Parent move khác project | Kiểm nguồn/đích và thừa kế quyền |
| Chu trình graph không hợp lệ | Reject |
| Ownership transfer lỗi giữa chừng | Không mất last-owner invariant |
| Owner thay đổi trước commit add | Không ghi theo authority cũ |
| Actor membership bị thu hồi | Không mutate |
| Target rời tenant trước add | Không add |
| Target rời tenant trước revoke | Có thể cleanup theo policy |
| Revoke rồi PDP đọc replica cũ | Đáp ứng yêu cầu consistency |
| Share đã hết hạn | Không PERMIT dù chưa cleanup |
| Bulk có object t2 | Không mutate trái scope |
| Worker chạy sau khi quyền đổi | Tái xét theo hợp đồng |
| PIP/PDP lỗi | Không PERMIT |
| Audit PERMIT nhưng transaction conflict | Outcome CONFLICT, không APPLIED giả |
| GraphQL/admin API thay tuple | Cùng policy PEP |

### Unit test TypeScript

~~~ts
const subject: Subject = { id: "u17", suspended: false };
const doc: Document = {
  id: "doc42", tenantId: "t1", projectId: "p1",
  ownerId: "u17", status: "draft",
  locked: false, aclRevision: 7
};
const ctx: EvaluationContext = {
  requestedTenantId: "t1",
  actorTenant: {
    userId: "u17", tenantId: "t1", active: true
  },
  actorProject: null,
  targetTenant: {
    userId: "u20", tenantId: "t1", active: true
  }
};

expect(decideShareChange(
  subject, doc,
  { operation: "add", relation: "viewer", targetUserId: "u20" },
  ctx
).effect).toBe("PERMIT");

expect(decideShareChange(
  subject, doc,
  { operation: "add", relation: "editor", targetUserId: "u20" },
  ctx
).effect).toBe("DENY");

expect(decideShareChange(
  subject, { ...doc, locked: true },
  { operation: "add", relation: "viewer", targetUserId: "u20" },
  ctx
).effect).toBe("DENY");
~~~

Unit test không đủ; integration test phải kiểm **relation store, revision, audit, cache và kết quả CHECK thực sau mutation**, nhất là sau revoke.

## 25. Bài tập thực hành

Dữ liệu:

~~~text
Tenant t1 / Project p1:
  u17: owner doc42
  u18: viewer doc42; member g7
  u19: project manager
  u20: project member
  group g7: viewer project p1

Tenant t2:
  u30: không có membership t1

Documents:
  doc42: t1/p1, draft, unlocked
  doc43: t1/p1, owner=u20
  doc44: t2/p1, owner=u30
~~~

**Hãy trả lời:**

1. u17 có được grant viewer@u20 cho doc42 không?
2. u17 có được grant editor@u20 cho doc42 không?
3. u19 có được grant editor@u20 cho doc42 không?
4. u18 đã được đọc doc42, có tự share cho u20 không?
5. u17 có grant trên doc43 hoặc doc44 không?
6. Vì sao target u30 không đủ điều kiện direct share vào doc42 theo policy?
7. Client gửi relation=owner qua endpoint share, phải làm gì?
8. Khi revoke direct viewer@u18, u18 có chắc mất quyền đọc không?
9. Thêm u21 vào g7 có thể ảnh hưởng bao nhiêu tài liệu?
10. Vì sao di chuyển parent của doc42 có thể là thao tác nhạy cảm?
11. Vì sao ownership transfer cần transaction riêng?
12. Nếu owner đổi trước commit, hệ thống xử lý ra sao?
13. Cache cũ sau revoke có rủi ro gì?
14. Grant hết hạn nhưng cleanup chưa chạy: có còn quyền không?
15. Idempotency có thể thay authorization không?
16. Batch chứa doc42 và doc44 khác tenant, nên kiểm thế nào?
17. Worker có quyền ghi tuple nhưng nhận message từ user ít quyền, rủi ro gì?
18. Audit khi PDP PERMIT nhưng DB conflict phải ghi thế nào?

**Đáp án gợi ý:**

1. **Có**, nếu account, resource và target còn hợp lệ.
2. **Không**, owner chỉ quản lý viewer trong policy ví dụ.
3. **Có** nếu manager role đúng scope và không có điều kiện chặn.
4. **Không**, quyền đọc không cho quyền share.
5. **Không**, một tài liệu không sở hữu và một tài liệu tenant khác.
6. Không có membership t1; policy chỉ cho direct share nội tenant.
7. **Reject/DENY**; chuyển owner cần action riêng.
8. **Không chắc**, vì còn đường group g7 → project p1.
9. Có thể ảnh hưởng mọi document con của p1 theo quan hệ kế thừa.
10. Vì đổi tập user được hưởng quyền từ project cha.
11. Để tránh trạng thái không có owner hoặc nhiều owner trái invariant.
12. Recheck, locking/revision và từ chối transaction stale.
13. Quyền đã revoke có thể tiếp tục PERMIT ngoài SLA.
14. **Không**, PDP phải kiểm expiresAt.
15. **Không**, idempotency chỉ ngăn lặp side effect.
16. Kiểm từng object/target, hoặc từ chối cả batch.
17. **Confused deputy**, service có thể cấp quyền trái phép nếu không kiểm actor/ủy quyền.
18. Decision PERMIT, outcome CONFLICT/NOT_APPLIED, không ghi APPLIED giả.

## 26. Checklist Relationship change

- [ ] Phân biệt CHECK quyền với MUTATE relation; permission add/revoke/transfer/move riêng.
- [ ] Actor lấy từ authentication; owner/tenant/project/target membership từ server tin cậy.
- [ ] Relation/action/target types chỉ được nhận theo registry/schema.
- [ ] Chống self-grant, nâng role qua group, delegated grant và parent change.
- [ ] Tenant object và target phải được kiểm độc lập; cross-tenant chỉ qua policy riêng.
- [ ] Owner transfer có command/transaction và invariant phù hợp.
- [ ] Các quan hệ group/parent được kiểm chu trình, depth và fan-out.
- [ ] Share có hạn/expiry được PDP đánh giá, không phụ thuộc cleanup.
- [ ] PEP/PDP áp dụng cho REST, GraphQL, worker, admin API và batch.
- [ ] Transaction recheck owner/role/status/revision trước khi ghi.
- [ ] Relation, revision, audit/outbox nhất quán theo hợp đồng.
- [ ] Cache/replica/consistency đáp ứng mục tiêu thu hồi quyền.
- [ ] Sau revoke, phân tích mọi đường grant; không suy quyền mất chỉ từ một tuple.
- [ ] Idempotency và conflict outcomes rõ ràng, không tạo tuple/event trùng.
- [ ] Audit actor, target, relation, scope, policyVersion, decision và outcome.
- [ ] Test self-grant, cross-tenant, grant owner, group fan-out, cycles, stale cache, concurrency và API phụ.
- [ ] Thay relation schema/permission inheritance cần review impact và test hồi quy.

**Điểm ghi nhớ:** **Thay đổi quan hệ là thay đổi dữ liệu nền tảng của chính sách phân quyền.** ReBAC an toàn phải kiểm **ai được tạo, xóa, chuyển hoặc ủy quyền cạnh nào, trên resource và tenant nào**, thực thi tại server với **deny by default**, đồng thời quản lý nhất quán sau grant/revoke và audit đường quyền hiệu lực.
