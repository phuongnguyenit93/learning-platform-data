# Permit decision — Khi nào hệ thống được phép cấp quyền?

> **Chương:** Policy decision  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Xác định khi nào có đủ căn cứ trả **`PERMIT`** (cho phép), phạm vi được phép và điều kiện bắt buộc phải giữ đúng khi thực thi quyết định.

Một người dùng đăng nhập thành công muốn đọc một tài liệu của nhóm mình. Hệ thống kiểm tra danh tính, vai trò, tenant, đối tượng và chính sách rồi có thể trả **`PERMIT`**. Nhưng khi người dùng đổi sang ID tài liệu riêng tư của đồng nghiệp, kết quả có thể là **`DENY`**. Sự khác biệt nằm ở **quyết định phân quyền cho từng yêu cầu**, chứ không chỉ ở trạng thái đăng nhập.

Trong authorization, **Permit decision** là kết luận có căn cứ rằng **một chủ thể cụ thể được phép thực hiện một hành động cụ thể trên một tài nguyên cụ thể trong một ngữ cảnh nhất định**, theo chính sách đang có hiệu lực. Bài này đặt `PERMIT` vào mô hình nền tảng subject – action – resource – context, kết hợp RBAC, ABAC, quyền cấp đối tượng và tenant, đồng thời chỉ ra cách thực thi, kiểm toán và kiểm thử quyết định.

Sau bài học, bạn có thể:

- Phân biệt kết quả `PERMIT` cuối cùng với một quy tắc riêng lẻ trả kết quả cho phép.
- Viết điều kiện cấp `PERMIT` dựa trên vai trò, thuộc tính, quan hệ sở hữu, phạm vi tenant và trạng thái đối tượng.
- Xử lý nhiều quy tắc cùng áp dụng, nghĩa vụ đi kèm quyết định và tình huống thiếu dữ liệu.
- Bảo đảm API server chỉ thực thi đúng hành động, phạm vi và điều kiện được cấp quyền.
- Kiểm thử các đường cấp quyền sai dẫn tới BOLA/IDOR, leo thang quyền, lộ dữ liệu hoặc bỏ sót kiểm tra quyền.

## 1. Permit decision trả lời câu hỏi gì?

Một yêu cầu điển hình:

~~~text
Subject  : user u17, đang hoạt động
Action   : document.update
Resource : document doc42 thuộc tenant t1, owner = u17
Context  : u17 là editor trong t1, tài liệu chưa khóa
Policy   : editor được sửa tài liệu của mình trong tenant nếu chưa khóa

Decision : PERMIT
~~~

Nếu chỉ đổi `Resource` thành tài liệu của `u18`, cùng chính sách có thể trả `DENY`. Nếu giữ tài liệu nhưng `locked=true`, cũng có thể bị từ chối. Vì vậy **`PERMIT` luôn gắn với yêu cầu và ngữ cảnh cụ thể**, không phải huy hiệu “đã có quyền” cho mọi thao tác sau đó.

| Thành phần | Câu hỏi cần trả lời | Ví dụ | Nguồn thuộc tính |
|---|---|---|---|
| **Subject** | Ai đang yêu cầu? | `u17` | Danh tính từ phiên/token đã xác thực |
| **Action** | Muốn làm gì? | `document.update` | Hành động nghiệp vụ do server xác định |
| **Resource** | Tác động tới bản ghi nào? | `doc42`, `ownerId=u17`, `tenantId=t1` | Bản ghi từ nguồn dữ liệu đáng tin cậy |
| **Context** | Điều kiện nào đang có hiệu lực? | Membership còn hiệu lực, `locked=false` | Membership, trạng thái và quy tắc do server kiểm chứng |
| **Policy** | Quy tắc cấp quyền là gì? | Editor sửa tài liệu của mình | Chính sách được quản lý, rà soát và version hóa |

**Authentication** xác định ai đang gọi API; **authorization** đánh giá người đó có được thực hiện action hay không. Token hợp lệ không tự biến thành `PERMIT` để đọc, sửa hoặc xóa mọi đối tượng.

## 2. Permit, Deny và các kết quả đánh giá trung gian

Ở ranh giới thực thi, server thường cần kết luận đơn giản: **đã có `PERMIT` rõ ràng hay chưa?** Trong các policy engine, quá trình đánh giá còn có thể biểu diễn những trạng thái sau:

| Giá trị | Ý nghĩa | Hướng xử lý an toàn |
|---|---|---|
| **`PERMIT`** (tương đương `ALLOW` trong một số hệ thống) | Một chính sách cho phép yêu cầu | Chỉ tiếp tục nếu đây là **quyết định cuối cùng** và các điều kiện thực thi đều thỏa |
| **`DENY`** | Quy tắc từ chối áp dụng hoặc điều kiện bắt buộc không đạt | Chặn |
| **`NOT_APPLICABLE`** | Quy tắc đang xét không áp dụng | Có thể xét quy tắc khác; không tự suy ra được phép |
| **`INDETERMINATE`** | Thiếu thuộc tính hoặc lỗi khiến không thể đánh giá chắc chắn | Không cấp quyền; xử lý lỗi theo hợp đồng API |

`NOT_APPLICABLE` và `INDETERMINATE` là kết quả **nội bộ tùy chính sách và policy engine**, không phải mã trạng thái HTTP. PEP chỉ cho phép hành động khi nhận kết quả cuối cùng đủ điều kiện là `PERMIT`.

**Default deny:** không tìm thấy chính sách cấp quyền, thiếu dữ liệu bắt buộc, hoặc đánh giá không đáng tin cậy thì **không tự suy ra `PERMIT`**.

Ví dụ:

~~~text
Policy A: role=editor và action=document.update -> PERMIT
Policy B: resource.locked=true                  -> DENY
~~~

Editor sửa một tài liệu đã khóa có thể khớp cả A và B. Nếu hệ thống quy định trạng thái khóa là **điều kiện chặn bắt buộc**, quyết định cuối phải là `DENY`. Một quy tắc riêng lẻ trả `PERMIT` chưa đồng nghĩa toàn bộ chính sách cấp quyền.

## 3. Một Permit hợp lệ cần những điều kiện nào?

Để diễn đạt rõ, có thể tách thành bốn nhóm:

1. **Điều kiện về chủ thể:** đã xác thực; tài khoản hoạt động; quyền/membership không bị thu hồi.
2. **Điều kiện về phạm vi:** tài nguyên thuộc đúng tenant, dự án hoặc phạm vi chủ thể được phép truy cập.
3. **Điều kiện về action và resource:** vai trò hoặc quan hệ cấp quyền phù hợp; thuộc tính đối tượng thỏa yêu cầu như ownership, khóa, trạng thái phê duyệt.
4. **Điều kiện thực thi:** chỉ thực hiện action và chỉ đưa ra những trường dữ liệu được cấp; đáp ứng các nghĩa vụ bắt buộc như che trường nhạy cảm.

Ví dụ chính sách:

~~~text
PERMIT document.update nếu:
  subject.active = true
  AND membership.active = true
  AND membership.tenantId = document.tenantId
  AND document.locked = false
  AND document.archived = false
  AND (
        membership.role = admin
        OR (
             membership.role = editor
             AND document.ownerId = subject.id
           )
      )

Các trường hợp khác: DENY.
~~~

Đây là chính sách kết hợp **RBAC** (role), **ABAC** (thuộc tính và trạng thái), quyền **object-level** (owner của đúng tài liệu) và **tenant scope**. Nhánh `admin` vẫn phải qua điều kiện tenant: quản trị viên một tenant không tự động là quản trị viên của mọi tenant.

Đừng thiết kế một `PERMIT` quá rộng. `document.readSummary`, `document.readContent`, `document.update`, `document.delete` và `document.export` có thể là các action riêng với chính sách riêng. Quyền đọc không mặc nhiên cho phép xuất, và quyền cập nhật không mặc nhiên cho phép xóa.

## 4. Tình huống xuyên suốt: nền tảng tài liệu hai tenant

Giả sử:

~~~text
Tenant t1 (Acme)
  u17: editor
  u18: viewer
  u19: admin

Tenant t2 (Beta)
  u20: admin

doc42: t1, owner=u17, visibility=team,    locked=false
doc43: t1, owner=u18, visibility=private, locked=false
doc44: t2, owner=u20, visibility=team,    locked=false
doc45: t1, owner=u17, visibility=team,    locked=true
~~~

Chính sách minh họa:

- Mọi yêu cầu phải có tài khoản đang hoạt động và membership hợp lệ trong **tenant của tài liệu**.
- Với `document.read`, thành viên được đọc tài liệu `team`; tài liệu `private` chỉ owner hoặc admin của cùng tenant được đọc.
- Với `document.update`, admin được sửa tài liệu trong tenant; editor chỉ sửa tài liệu do mình sở hữu. Tài liệu `locked` hoặc `archived` không được sửa.
- Với `document.delete`, chỉ admin được xóa tài liệu chưa khóa, chưa archived trong tenant.
- Với `document.export`, chỉ admin được tạo export, và các dữ liệu bên trong export vẫn phải được lọc theo chính sách.
- Các hành động khác không được cấp quyền tường minh sẽ bị từ chối.

| Yêu cầu | Quyết định | Giải thích |
|---|---|---|
| `u18` đọc `doc42` | **`PERMIT`** | Viewer t1 đọc tài liệu team trong t1 |
| `u17` đọc `doc43` | **`DENY`** | Tài liệu private của người khác |
| `u18` đọc `doc43` | **`PERMIT`** | Owner hợp lệ |
| `u19` đọc `doc43` | **`PERMIT`** | Admin của t1 được đọc private theo chính sách |
| `u17` sửa `doc42` | **`PERMIT`** | Editor là owner, tài liệu chưa khóa |
| `u17` sửa `doc45` | **`DENY`** | Tài liệu đã khóa |
| `u17` xóa `doc42` | **`DENY`** | Editor không có quyền delete |
| `u19` đọc `doc44` | **`DENY`** | Admin t1 không có quyền đọc tài liệu t2 |
| `u20` đọc `doc44` | **`PERMIT`** | Admin trong tenant t2 |
| `u17` export toàn bộ t1 | **`DENY`** | Export chỉ cấp cho admin |
| `u19` đọc `doc42` sau khi membership bị thu hồi | **`DENY`** | Danh tính vẫn có thể hợp lệ nhưng quyền đã hết |

Từ bảng trên, có thể thấy người dùng **có quyền với một action và resource** không nhất thiết có quyền với action/resource khác. `PERMIT` phải được cấp ở **đúng độ chi tiết**.

## 5. Nguồn cấp Permit: RBAC, ABAC, ACL và quan hệ

| Mô hình | Một quy tắc Permit điển hình | Lưu ý khi đánh giá |
|---|---|---|
| **RBAC** | `admin` được `document.delete` | Role cần thuộc đúng tenant và đang hiệu lực |
| **ABAC** | Cho phép đọc nếu `visibility=team` và cùng tenant | Thuộc tính phải xuất phát từ nguồn đáng tin |
| **ACL trên đối tượng** | `u17` được cấp `read` trên `doc43` | Phải kiểm tra đúng ID/tenant và hạn hiệu lực của ACL |
| **ReBAC** | Thành viên nhóm được chia sẻ một tài liệu | Quan hệ người–nhóm–tài liệu phải đáng tin và đúng phạm vi |
| **Context-based** | Có MFA phù hợp với hành động nhạy cảm | Xác minh trạng thái và thời điểm MFA theo policy |

Một hành động có thể được cho phép bởi **nhiều quy tắc**. Tuy nhiên, không nên để bất kỳ nguồn `PERMIT` nào tùy tiện vượt qua một điều kiện chặn cứng như tài khoản bị đình chỉ hoặc truy cập ngoài tenant. Nếu sản phẩm hỗ trợ chia sẻ ngoài tenant, tính năng đó cần **policy rõ ràng, riêng biệt** về actor, resource và phạm vi thay vì bỏ kiểm tra tenant.

## 6. Nhiều policy cùng áp dụng: quyết định cuối cùng mới có hiệu lực

Giả sử ba quy tắc:

~~~text
P1: role=admin                        -> PERMIT document.update
P2: document.locked=true              -> DENY document.update
P3: membership.active=false           -> DENY mọi action
~~~

Khi một admin sửa tài liệu đã khóa, `P1` và `P2` xung đột. Nhóm thiết kế phải định nghĩa cách kết hợp:

| Thuật toán | Cách quyết định | Rủi ro hoặc điều cần nhớ |
|---|---|---|
| **Deny-overrides** | Một kết quả từ chối có hiệu lực thắng các kết quả cấp quyền cùng phạm vi | Phù hợp điều kiện chặn bắt buộc nếu được định nghĩa đúng |
| **Permit-overrides** | Một `PERMIT` có thể thắng `DENY` khác | Chỉ dùng khi đây là chủ đích nghiệp vụ, tránh phá ranh giới bảo vệ |
| **First-applicable** | Lấy kết quả của quy tắc phù hợp đầu tiên | Thứ tự policy trở thành một phần của bảo mật |
| **Only-one-applicable** | Chỉ chấp nhận trường hợp đúng một quy tắc áp dụng | Cần xử lý rõ ràng khi nhiều quy tắc cùng phù hợp |

Không có thuật toán chung đúng cho mọi engine. Trong ví dụ của bài, các điều kiện tài khoản, membership, tenant, lock và archived là **bắt buộc**; mọi nhánh cấp quyền phải tuân theo. **Quy tắc trả `PERMIT`** và **quyết định `PERMIT` cuối cùng** là hai khái niệm khác nhau.

Khi không đánh giá được một thuộc tính bắt buộc do policy service hoặc database lỗi, điểm thực thi phải xử lý theo hướng **fail closed**: không cho truy cập chỉ vì hệ thống đang gặp sự cố.

## 7. Tạo và thực thi Permit: PDP, PEP, PIP, PAP

~~~mermaid
flowchart TD
    A[Client yêu cầu action] --> B[Authentication xác định subject]
    B --> C[PEP chặn ở API hoặc service]
    C --> D[PIP cung cấp attributes tin cậy]
    E[PAP quản lý policy và phiên bản] --> F[PDP đánh giá policy]
    D --> F
    F --> G{Decision cuối cùng}
    G -- PERMIT --> H[PEP kiểm tra obligations và phạm vi]
    G -- DENY hoặc lỗi --> I[PEP từ chối]
    H --> J[Thực hiện action]
    I --> K[Audit theo chính sách]
    J --> K
~~~

- **PDP (Policy Decision Point):** trả kết quả đánh giá chính sách.
- **PEP (Policy Enforcement Point):** bảo đảm chỉ hành động được `PERMIT` mới được tiếp tục, và chỉ theo phạm vi cấp quyền.
- **PIP (Policy Information Point):** cung cấp membership, owner, tenant, khóa và các thuộc tính đáng tin cậy.
- **PAP (Policy Administration Point):** quản lý policy, thay đổi, review và version.

Đây là các vai trò **logic**. Trong ứng dụng nhỏ, chúng có thể nằm trong cùng một service; bảo đảm an toàn không đòi hỏi phải có bốn microservice.

Nếu PEP chỉ ẩn nút ở frontend, người dùng vẫn có thể gọi API trực tiếp. Server phải thực thi quyết định tại mọi đường thao tác dữ liệu: REST, GraphQL, WebSocket, export, download, batch, job nền và API nội bộ.

## 8. Ví dụ TypeScript: chỉ cấp Permit bằng nhánh tường minh

Hàm dưới đây minh họa chính sách ở mục 4. `Subject`, `Membership` và `Document` được **tải từ nguồn server tin cậy**. Client chỉ cung cấp ID/action theo giao diện API, không được tự khai `role`, `ownerId` hay `locked` để hệ thống lấy làm căn cứ.

~~~ts
type Role = "viewer" | "editor" | "admin";
type Action =
  | "document.read"
  | "document.update"
  | "document.delete"
  | "document.export";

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
  visibility: "team" | "private";
  locked: boolean;
  archived: boolean;
};
type AuthzRequest = {
  subject: Subject;
  action: Action;
  resource: Document;
  membership: Membership | null;
  requestedTenantId: string;
};
type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "documents.v1";

function permit(reasonCode: string): Decision {
  return { effect: "PERMIT", reasonCode, policyVersion: POLICY_VERSION };
}
function deny(reasonCode: string): Decision {
  return { effect: "DENY", reasonCode, policyVersion: POLICY_VERSION };
}

function decide(req: AuthzRequest): Decision {
  const { subject: user, action, resource: doc, membership: m } = req;

  // Các điều kiện bảo vệ bắt buộc đứng trước nhánh Permit.
  if (user.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!m?.active || m.userId !== user.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (m.tenantId !== req.requestedTenantId) {
    return deny("MEMBERSHIP_TENANT_MISMATCH");
  }
  if (doc.tenantId !== req.requestedTenantId) {
    return deny("RESOURCE_TENANT_MISMATCH");
  }
  if (doc.archived) return deny("RESOURCE_ARCHIVED");

  switch (action) {
    case "document.read":
      if (doc.visibility === "team") return permit("TEAM_READ");
      if (doc.ownerId === user.id) return permit("OWNER_READ");
      if (m.role === "admin") return permit("ADMIN_READ_PRIVATE");
      return deny("PRIVATE_DOCUMENT");

    case "document.update":
      if (doc.locked) return deny("LOCKED_DOCUMENT");
      if (m.role === "admin") return permit("ADMIN_UPDATE");
      if (m.role === "editor" && doc.ownerId === user.id) {
        return permit("OWNER_EDITOR_UPDATE");
      }
      return deny("UPDATE_NOT_GRANTED");

    case "document.delete":
      if (doc.locked) return deny("LOCKED_DOCUMENT");
      return m.role === "admin"
        ? permit("ADMIN_DELETE")
        : deny("DELETE_NOT_GRANTED");

    case "document.export":
      return m.role === "admin"
        ? permit("ADMIN_EXPORT")
        : deny("EXPORT_NOT_GRANTED");

    default:
      return deny("UNKNOWN_ACTION");
  }
}
~~~

Bốn điểm đáng chú ý:

1. **`PERMIT` chỉ được trả từ các nhánh cấp quyền cụ thể**; còn lại `DENY`.
2. **Tenant và membership được kiểm tra trước mọi `PERMIT`**, kể cả quyền admin và owner.
3. Mỗi action có điều kiện khác nhau: read, update, delete và export không đồng nhất.
4. `policyVersion` và `reasonCode` phục vụ kiểm toán/kiểm thử; message trả client có thể cần ít chi tiết hơn để tránh lộ thông tin.

Kiểu TypeScript chỉ giới hạn kiểu tại thời điểm biên dịch. Nếu dữ liệu runtime có thể bị sai schema hoặc role không hợp lệ, cần kiểm tra trước khi tạo `AuthzRequest`. Việc client gửi `role=admin` không được làm thay đổi membership từ database.

### Kiểm chứng một Permit và hai Deny

~~~ts
const user = { id: "u17", suspended: false };
const membership = {
  userId: "u17",
  tenantId: "t1",
  role: "editor" as const,
  active: true
};
const doc = {
  id: "doc42", tenantId: "t1", ownerId: "u17",
  visibility: "team" as const, locked: false, archived: false
};

const input = {
  subject: user,
  membership,
  requestedTenantId: "t1",
  action: "document.update" as const,
  resource: doc
};

expect(decide(input).effect).toBe("PERMIT");
expect(decide({
  ...input, resource: { ...doc, ownerId: "u18" }
}).effect).toBe("DENY");
expect(decide({
  ...input, resource: { ...doc, locked: true }
}).effect).toBe("DENY");
~~~

Hàm này minh họa kiểm tra policy thuần. **Kiểm thử API tích hợp** vẫn cần thiết để xác nhận PEP thực sự gọi policy và không bỏ qua điều kiện tại truy vấn dữ liệu.

## 9. PEP nhận Permit rồi phải làm gì?

Quy trình thông thường ở endpoint `PATCH /tenants/:tenantId/documents/:docId`:

1. **Authentication** xác lập user từ phiên hợp lệ.
2. Server kiểm tra định dạng tenant/document ID rồi tải membership và đối tượng **trong đúng tenant**.
3. **PDP** được gọi với dữ liệu đáng tin cậy và action `document.update`.
4. **PEP** chặn nếu kết quả không phải `PERMIT`.
5. PEP chỉ chấp nhận các trường body được phép sửa, rồi thực thi trong phạm vi được cấp.
6. Với thao tác ghi, data layer cần kiểm tra lại các điều kiện có thể biến động.

Ví dụ giả mã:

~~~ts
async function updateDocument(request: Request) {
  const user = request.authenticatedUser;
  if (!user) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const docId = parseDocumentId(request.params.docId);
  if (!tenantId || !docId) return http(400);

  const membership = await membershipRepo.findForUser(user.id, tenantId);
  const document = await documentRepo.findByIdAndTenant(docId, tenantId);
  if (!membership || !document) return http(404);

  const decision = decide({
    subject: user,
    membership,
    action: "document.update",
    resource: document,
    requestedTenantId: tenantId
  });
  if (decision.effect !== "PERMIT") return http(403);

  const title = validateTitle(request.body.title);
  const updated = await documentRepo.updateTitleWithGuard({
    actorId: user.id, tenantId, docId, title
  });

  return updated ? http(204) : http(409);
}
~~~

`updateTitleWithGuard` phải ràng buộc lại điều kiện khi ghi. Nếu PDP trả `PERMIT` rồi người dùng bị thu hồi membership hoặc tài liệu bị khóa trước lúc cập nhật, không được thực hiện ghi dựa trên quyết định đã lỗi thời. Đây là vấn đề **time-of-check to time-of-use (TOCTOU)**.

Ví dụ PostgreSQL để kiểm tra điều kiện ngay trong câu lệnh cập nhật (truy vấn sử dụng tham số):

~~~sql
-- $1: title mới đã validate
-- $2: document ID từ route
-- $3: tenant ID từ route
-- $4: actor ID từ phiên xác thực
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.locked = FALSE
  AND d.archived = FALSE
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $4
      AND m.tenant_id = d.tenant_id
      AND m.active = TRUE
      AND u.suspended = FALSE
      AND (
        m.role = 'admin'
        OR (m.role = 'editor' AND d.owner_id = m.user_id)
      )
  )
RETURNING d.id;
~~~

Một câu lệnh có điều kiện bảo vệ thao tác trong snapshot nhất quán theo ngữ nghĩa DB; nếu cần bảo đảm thu hồi có hiệu lực tức thì trước giao dịch đồng thời, phải thiết kế transaction isolation, khóa hoặc cơ chế đồng bộ theo yêu cầu. Không mặc định rằng một truy vấn đơn sẽ giải quyết mọi race condition giữa các giao dịch.

Đối với thao tác **đọc hoặc export**, PEP vẫn phải giới hạn tập bản ghi và các trường được phép xem; có `PERMIT` export chung không đồng nghĩa được lấy toàn bộ dữ liệu mọi tenant.

## 10. Permit với obligations: được phép trong điều kiện thực thi

Một số PDP trả `PERMIT` cùng nghĩa vụ bắt buộc (**obligations**) như che trường nhạy cảm, ghi audit hoặc giới hạn output:

~~~json
{
  "effect": "PERMIT",
  "policyVersion": "documents.v2",
  "reasonCode": "AUDITOR_READ",
  "obligations": [
    { "type": "MASK_FIELDS", "fields": ["personalId", "salary"] },
    { "type": "AUDIT_ACCESS" }
  ]
}
~~~

Kết quả này **cho phép đọc bản đã che thông tin**, không cho phép trả dữ liệu thô. Nếu PEP chưa triển khai `MASK_FIELDS`, phải từ chối hoặc thất bại an toàn; không được bỏ qua nghĩa vụ rồi trả nguyên bản.

**Obligation** là việc bắt buộc phải làm để thực thi `PERMIT` đúng nghĩa. **Advice** là gợi ý không bắt buộc; không dùng advice để áp đặt hạn chế bảo mật quan trọng.

Trong hệ thống khác, có thể thay obligation bằng quyền chi tiết `employee.readProfile` và `employee.readSalary` cùng projection dữ liệu tương ứng. Dù cách biểu diễn nào, quyết định cấp quyền phải được thực thi đầy đủ, bao gồm các giới hạn trên đầu ra.

## 11. Permit không tồn tại vĩnh viễn: cache và thu hồi

Một quyết định đúng ở thời điểm T có thể sai ở T+1:

- Membership bị thu hồi hoặc role thay đổi.
- Tài liệu bị khóa, đổi owner, đổi tenant hoặc chuyển trạng thái.
- Account bị đình chỉ.
- Policy mới được triển khai.

Do đó:

- **Không cache `PERMIT` chỉ theo user/role.** Nếu cần cache, khóa phải phản ánh subject, action, resource, tenant và các yếu tố ngữ cảnh quyết định kết quả; cần TTL và invalidation.
- **Cân nhắc độ nhạy của action:** delete, export, chuyển quyền và các cập nhật quan trọng cần tái kiểm tra đủ sát lúc thực thi.
- **Không dùng claim role trong token như bảo đảm quyền hiện hành vô thời hạn**; xác định nguồn dữ liệu có thẩm quyền và chính sách chấp nhận độ trễ thu hồi.
- **Không chuyển Permit giữa các action hoặc tài nguyên.** Permit đọc tài liệu không cho phép phát hành liên kết tải không hạn dùng.
- **Job nền chạy muộn** cần xác định actor, tenant và thời điểm tái đánh giá quyền. Quyền cấp lúc tạo job không mặc nhiên tiếp tục vô thời hạn.

Nếu server phát hành URL ký tạm thời để tải tệp sau khi kiểm tra quyền, URL ký đóng vai trò như **capability có phạm vi và thời hạn riêng**. Việc thu hồi role có thể không làm vô hiệu hóa URL đã phát hành trước khi nó hết hạn; các nghiệp vụ nhạy cảm cần thiết kế TTL, scope và cách thu hồi phù hợp.

## 12. Audit: Permit đã được cấp và thao tác có thực thi không?

Một bản ghi audit hữu ích:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-52a1",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "doc42",
  "effect": "PERMIT",
  "reasonCode": "OWNER_EDITOR_UPDATE",
  "policyVersion": "documents.v1",
  "enforcementResult": "UPDATED"
}
~~~

**Quyết định `PERMIT`** và **thực thi thành công** không đồng nhất: PDP có thể trả `PERMIT` nhưng DB không cập nhật vì điều kiện thay đổi, hoặc PEP thất bại khi thực thi một obligation. Khi cần, log cả `effect` lẫn `enforcementResult` để không suy đoán từ quyết định sang kết quả thực tế.

Quản lý quyền đọc audit log, thời hạn lưu và mức chi tiết; không ghi token, cookie, mật khẩu hay toàn bộ nội dung tài liệu nhạy cảm. `reasonCode` chi tiết thường dành cho kênh nội bộ, không nhất thiết trả về cho client.

## 13. Kiểm thử Permit: cả trường hợp cấp đúng và cấp sai

| Tình huống | Decision đúng | Điểm cần xác minh |
|---|---|---|
| Editor t1 cập nhật tài liệu mình sở hữu, chưa khóa | `PERMIT` | Chỉ cập nhật đúng bản ghi/trường |
| Editor t1 cập nhật tài liệu đồng nghiệp | `DENY` | Thay ID không vượt quyền |
| Viewer t1 đọc tài liệu team | `PERMIT` | Response đúng phạm vi, không thừa trường nhạy cảm |
| Viewer t1 đọc tài liệu private của người khác | `DENY` | Không lộ nội dung hoặc metadata |
| Admin t1 đọc tài liệu t2 | `DENY` | Kiểm tra ranh giới tenant kể cả admin |
| Editor t1 sửa tài liệu đã khóa | `DENY` | Điều kiện chặn thắng role permit |
| Editor t1 gọi `document.delete` | `DENY` | Action khác không kế thừa update |
| Editor t1 export dữ liệu | `DENY` | Export có chính sách riêng |
| Client tự sửa `role` hoặc `ownerId` trong body | Không tăng quyền | Đọc thuộc tính từ nguồn server |
| Membership bị thu hồi, token còn hiệu lực | `DENY` | Quyền hiện hành được xác minh |
| PDP lỗi hoặc thiếu thuộc tính bắt buộc | Không có `PERMIT` | Không fail open |
| `PERMIT` yêu cầu `MASK_FIELDS` | Chỉ trả dữ liệu đã che | PEP không bỏ qua obligations |
| Quyền thay đổi ngay trước lúc ghi | Không ghi trái phép | Điều kiện được bảo vệ tại data layer |
| List/search/export/download | Chỉ có dữ liệu được cấp | Mọi đường đọc đều thực thi policy |
| `PERMIT` cached sau thu hồi | Không vượt thời hạn quyền đã thiết kế | TTL/invalidation/tái đánh giá |
| Policy cấp Permit lẫn quy tắc khóa Deny | `DENY` cuối cùng | Thuật toán kết hợp policy đúng |

**Unit test** cho `decide(...)` chứng minh chính sách trả đúng với dữ liệu đầu vào. **Integration/API test** xác minh PEP gọi chính sách, truy vấn đúng tenant, lọc đúng field và chặn hoàn toàn dữ liệu trái quyền. Cần tạo ít nhất **hai chủ thể và hai tenant**, thử tráo ID trong cùng tenant và xuyên tenant để phát hiện **BOLA/IDOR**.

Đặc biệt, đừng chỉ khẳng định test thành công khi thấy `403`: hãy kiểm tra **không có bản ghi nào bị thay đổi**, không có file được tạo, không có dữ liệu trái quyền trong response, export, search, cache hoặc job nền.

## 14. Bài tập tình huống

Theo chính sách ở mục 4, hãy tự ra `PERMIT` hoặc `DENY`:

1. `u17` editor t1 sửa `doc42` chưa khóa.
2. `u17` editor t1 sửa `doc45` đã khóa.
3. `u19` admin t1 đọc `doc44` của tenant t2.
4. `u18` viewer t1 đọc `doc43` private do mình sở hữu.
5. `u17` đã bị thu hồi membership nhưng token xác thực còn hạn; muốn đọc `doc42`.
6. Policy theo role cấp `PERMIT` update, policy khóa trả `DENY`; hệ thống dùng `deny-overrides`.
7. PDP trả `PERMIT` đọc tài liệu với obligation `MASK_FIELDS`, nhưng PEP không thể che trường.
8. Server cấp `PERMIT` `document.read` rồi cho phép `document.export` mà không đánh giá thêm.
9. PDP không truy xuất được trạng thái membership và hệ thống mặc định cho qua.
10. Editor vừa được `PERMIT` sửa `doc42`, sau đó tài liệu bị khóa trước lúc DB ghi.

**Đáp án:**

1. **`PERMIT`** — đúng owner, role, tenant và trạng thái.
2. **`DENY`** — điều kiện khóa chặn.
3. **`DENY`** — admin của t1 không có quyền với t2.
4. **`PERMIT`** — owner hợp lệ được đọc tài liệu private.
5. **`DENY`** — token còn hạn không làm membership hợp lệ trở lại.
6. **`DENY` cuối cùng** — deny có hiệu lực thắng permit theo thuật toán đã chọn.
7. **Không trả nội dung** — obligation bắt buộc chưa thực hiện.
8. **Sai chính sách** — `PERMIT` cho read không cấp quyền export.
9. **Sai và nguy hiểm** — thiếu dữ liệu không được chuyển thành `PERMIT`.
10. **Không được ghi trái phép** — guard/giao dịch phải xử lý thay đổi trạng thái sau lần kiểm tra ban đầu.

### Tự kiểm tra

**Một quy tắc trả Permit đã đủ để API thực hiện action chưa?** Chưa. Cần quyết định **cuối cùng** sau khi kết hợp quy tắc và kiểm tra các nghĩa vụ bắt buộc.

**Một người được Permit đọc có mặc nhiên được Permit xóa không?** Không. Đây là hai action với chính sách riêng.

**Tại sao ngay cả admin cũng phải kiểm tra tenant?** Vì vai trò được cấp trong một phạm vi; admin tenant A không tự động có quyền với dữ liệu tenant B.

**Có thể Permit khi policy engine không đánh giá được không?** Không. PEP phải xử lý lỗi an toàn.

**Một dòng audit effect=PERMIT có khẳng định thao tác đã thành công không?** Không. Cần phân biệt decision với enforcement result.

**Điểm ghi nhớ:** **`PERMIT` là kết quả cấp quyền tường minh, có giới hạn và phụ thuộc ngữ cảnh.** Hệ thống chỉ thực thi action khi có quyết định cuối cùng được phép, trên **đúng subject, action, resource và tenant**, với thuộc tính đáng tin cậy, điều kiện và obligations được bảo đảm ở server.
