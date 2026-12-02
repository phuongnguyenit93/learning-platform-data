# Đánh giá policy — Điểm ra quyết định trong request lifecycle

> **Chương:** Request lifecycle  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Chuyển một yêu cầu đã được xác thực thành **quyết định phân quyền cuối cùng** bằng cách đánh giá chính sách trên đúng chủ thể, hành động, tài nguyên và ngữ cảnh; từ đó cho phép hoặc chặn tại server.

Trong một ứng dụng quản lý tài liệu, người dùng `u17` gửi `PATCH /tenants/t1/documents/doc42` để sửa tiêu đề. Middleware đã xác thực được danh tính `u17`. Nhưng **đăng nhập thành công không đủ**: server còn phải xác định `u17` được phép *sửa tài liệu này* hay không, tại *tenant này*, theo *chính sách đang có hiệu lực* và *trạng thái tài liệu hiện tại*.

**Đánh giá policy (policy evaluation)** là bước chuyển thông tin của yêu cầu thành một kết luận như `PERMIT` hoặc `DENY`. Nó nằm giữa **thu thập dữ kiện tin cậy** và **thực thi hành động**. Nếu bước này dùng sai loại action, sai tenant, dữ kiện từ client giả mạo hoặc xử lý lỗi theo kiểu “không có DENY thì ALLOW”, toàn bộ cơ chế authorization có thể bị vượt qua.

Bài học này đi sâu vào **bước đánh giá policy trong vòng đời của một request**, kết hợp mô hình subject – action – resource – context với RBAC, ABAC, phân quyền đối tượng và tenant, rồi nối kết quả sang thực thi, kiểm toán và kiểm thử.

Sau bài học, người học có thể:

- Chỉ ra vị trí policy evaluation và trách nhiệm của **PEP, PDP, PIP, PAP** trong luồng request.
- Chuẩn bị một **authorization request** chuẩn hóa: danh tính đã xác thực, action do server xác định, tài nguyên đã resolve và ngữ cảnh tin cậy.
- Viết điều kiện `PERMIT`/`DENY` kết hợp role, owner, trạng thái tài nguyên, ACL hoặc điều kiện tenant.
- Hiểu cách xử lý `NOT_APPLICABLE`, `INDETERMINATE`, quy tắc xung đột, **policy combining** và deny by default.
- Thực thi quyết định an toàn ở server, bảo vệ dữ liệu khi ghi và chống quyết định cũ bị dùng sai lúc trạng thái đổi.
- Thiết kế test chứng minh chính sách đúng **và** điểm thực thi thực sự tôn trọng quyết định đó.

## 1. Đánh giá policy diễn ra ở bước nào của request?

Một luồng API điển hình:

~~~mermaid
flowchart TD
    A[Client gọi API] --> B[Router và xác thực subject]
    B --> C[PEP xác định action và resource ID]
    C --> D[Validate ID, resolve scope và tenant]
    D --> E[PIP tải attributes tin cậy]
    F[PAP quản lý policy và version] --> G[PDP đánh giá policy]
    E --> G
    G --> H{Final decision}
    H -- PERMIT --> I[PEP kiểm tra nghĩa vụ và thực thi]
    H -- DENY hoặc không đánh giá được --> J[PEP chặn]
    I --> K[DB/service thao tác có bảo vệ]
    J --> L[Response và audit]
    K --> L
~~~

Các trách nhiệm được phân định như sau:

| Thành phần | Trách nhiệm trong một request | Không được nhầm với |
|---|---|---|
| **Authentication** | Kiểm chứng phiên/token và danh tính chủ thể | Quyền trên tài liệu cụ thể |
| **PEP — Policy Enforcement Point** | Chặn tại endpoint/service; yêu cầu quyết định, thực thi `PERMIT` hoặc từ chối | Chỉ ẩn nút trên frontend |
| **PIP — Policy Information Point** | Cung cấp role, membership, owner, trạng thái, tenant, các quan hệ đáng tin cậy | Nguồn tự khai chưa kiểm chứng từ client |
| **PDP — Policy Decision Point** | Đánh giá các quy tắc dựa trên yêu cầu và thuộc tính | Thao tác sửa/xóa thực tế |
| **PAP — Policy Administration Point** | Quản lý định nghĩa, phiên bản và phê duyệt chính sách | Quyết định ad hoc do request body chỉ định |
| **Data layer** | Truy vấn đúng scope và bảo vệ điều kiện lúc sử dụng | Giả định rằng quyền đã kiểm một lần sẽ luôn đúng |

PEP/PDP/PIP/PAP là **vai trò logic**, không bắt buộc triển khai thành bốn dịch vụ. Một backend nhỏ có thể dùng một hàm `decide(...)` và repository dữ liệu; hệ thống lớn có thể gọi một policy service riêng. Dù triển khai ra sao, kết quả đánh giá chỉ có ý nghĩa khi được **thực thi đúng ở mọi đường truy cập**.

### Authentication và authorization ở hai bước khác nhau

Một access token hợp lệ trả lời “ai đang gọi?”, chưa trả lời “người đó có được sửa `doc42` không?”. Hơn nữa, role trong token có thể đã lỗi thời sau khi người dùng bị thu hồi membership. Policy evaluation cần những thuộc tính thích hợp với **yêu cầu cụ thể và độ mới dữ liệu được chấp nhận**.

## 2. Chuẩn hóa authorization request trước khi đánh giá

Đầu vào của PDP nên có một hợp đồng rõ ràng:

~~~json
{
  "subject": { "id": "u17", "suspended": false },
  "action": "document.updateTitle",
  "resource": {
    "type": "document",
    "id": "doc42",
    "tenantId": "t1",
    "ownerId": "u17",
    "status": "draft",
    "locked": false
  },
  "context": {
    "requestedTenantId": "t1",
    "membershipRole": "editor",
    "membershipActive": true
  }
}
~~~

Các trường trong ví dụ có **nguồn tin cậy khác nhau**:

| Dữ liệu | Nguồn đáng tin | Cách dễ bị dùng sai |
|---|---|---|
| `subject.id` | Middleware xác thực phiên/token đã kiểm chứng | Lấy `userId` từ body |
| `action` | Route/service ánh xạ thành thao tác nghiệp vụ | Cho client tự khai quyền muốn được cấp |
| `requestedTenantId` | Giá trị route đã kiểm định, **chỉ là tenant được yêu cầu** | Coi tenant route là tenant thực của tài liệu |
| `membershipRole` và `membershipActive` | DB/dịch vụ membership theo subject và tenant | Tin `role=admin` trong JSON client |
| `resource.ownerId`, `status`, `locked` | Bản ghi tài nguyên phía server | Tin thuộc tính client gửi để xin quyền |
| `resource.tenantId` | Dữ liệu gốc về tài nguyên | Tự ghép từ URL mà không đối chiếu |
| `policyVersion` | Cấu hình/chính sách đã triển khai | Client tự chỉ định phiên bản có lợi |

**Trước khi đánh giá policy**, cần bảo đảm:

1. Đã xác thực hoặc có quy tắc truy cập công khai **tường minh** cho trường hợp không đăng nhập.
2. Đã xác định **action nghiệp vụ thực**, ví dụ `document.updateTitle` chứ không chỉ “HTTP PATCH”.
3. Đã parse/chuẩn hóa đúng định danh resource, tránh alias, đường dẫn hoặc ID cùng tên ở hai tenant bị diễn giải khác nhau.
4. Đã truy vấn resource và membership đúng scope; dữ kiện policy không dựa trên thông tin tự khai.
5. Đã xử lý thuộc tính thiếu, dữ liệu mâu thuẫn hoặc nguồn PIP không khả dụng theo hợp đồng an toàn.

**Resource identifier không phải bằng chứng quyền.** Biết `doc42` hay đoán được UUID chỉ giúp chỉ định đối tượng muốn thao tác; server vẫn phải kiểm tra quyền trên đối tượng đó.

## 3. Tình huống xuyên suốt: tài liệu của hai tenant

Giả sử nền tảng có dữ liệu:

~~~text
Tenant t1:
  u17: editor, active
  u18: viewer, active
  u19: admin, active

Tenant t2:
  u17: viewer, active
  u20: admin, active

doc42: tenant=t1, owner=u17, visibility=team,    status=draft, locked=false
doc43: tenant=t1, owner=u18, visibility=private, status=draft, locked=false
doc44: tenant=t2, owner=u20, visibility=team,    status=draft, locked=false
doc45: tenant=t1, owner=u17, visibility=team,    status=draft, locked=true
~~~

**Chính sách minh họa**:

- Người gọi phải có tài khoản hoạt động và membership hợp lệ tại **tenant của resource**.
- Với `document.read`: thành viên được đọc tài liệu `team`; tài liệu `private` chỉ owner hoặc admin cùng tenant được đọc.
- Với `document.updateTitle`: admin t1/t2 được đổi tiêu đề tài liệu chưa khóa trong tenant; editor chỉ được đổi tiêu đề tài liệu mình sở hữu, `status=draft`, chưa khóa.
- Với `document.delete`: chỉ admin của tenant được xóa tài liệu chưa khóa.
- Nếu không có quy tắc cấp quyền rõ ràng hoặc không xác định được điều kiện bắt buộc: **không cho phép**.

| Yêu cầu | Decision | Lý do |
|---|---|---|
| `u17` đọc `doc42` tại t1 | `PERMIT` | Đúng tenant, tài liệu team |
| `u17` sửa tiêu đề `doc42` | `PERMIT` | Editor là owner, draft, chưa khóa |
| `u17` sửa tiêu đề `doc43` | `DENY` | Editor không phải owner |
| `u18` đọc `doc43` | `PERMIT` | Owner của tài liệu private |
| `u17` sửa tiêu đề `doc45` | `DENY` | Tài liệu đã khóa |
| `u19` sửa tiêu đề `doc42` | `PERMIT` | Admin t1, tài liệu chưa khóa |
| `u19` đọc `doc44` | `DENY` | Admin t1 không thuộc t2 |
| `u17` đọc `doc44` | `PERMIT` | Có viewer membership ở t2, tài liệu team |
| `u17` sửa tiêu đề `doc44` | `DENY` | Tại t2 là viewer |
| `u17` xóa `doc42` | `DENY` | Editor không có quyền delete |

**Điểm mấu chốt:** Policy evaluation phải dùng đúng **role@tenant** và đúng **resource attributes**. Không được tra “role cao nhất của user” rồi áp cho mọi tenant, hay kiểm tra role trước mà quên owner của đối tượng cụ thể.

## 4. Từ policy rule đến decision cuối cùng

Một rule có thể biểu đạt:

~~~text
Rule R1:
  Target: action = document.updateTitle
  Condition:
    membership.active
    AND role = editor
    AND membership.tenantId = resource.tenantId
    AND resource.ownerId = subject.id
    AND resource.status = draft
    AND resource.locked = false
  Effect: PERMIT
~~~

Một quy tắc khác:

~~~text
Rule R2:
  Target: action = document.updateTitle
  Condition: resource.locked = true
  Effect: DENY
~~~

Với tài liệu đã khóa, một policy cho admin có thể trả `PERMIT` trong khi R2 trả `DENY`. Hệ thống cần có **thuật toán kết hợp chính sách** để tính **decision cuối cùng**. **Một rule trả PERMIT chưa đồng nghĩa PEP được cho phép thực thi.**

Các trạng thái thường gặp:

| Trạng thái đánh giá | Ý nghĩa | Cách PEP cần hiểu |
|---|---|---|
| `PERMIT` / `ALLOW` | Quy tắc hoặc policy cho phép | Chỉ thực thi khi đó là quyết định **cuối cùng**, có đủ điều kiện |
| `DENY` | Quy tắc từ chối áp dụng | Chặn nếu quyết định cuối là DENY |
| `NOT_APPLICABLE` | Quy tắc không áp dụng cho request | Tiếp tục kết hợp nếu còn rule; không tự coi là ALLOW |
| `INDETERMINATE` | Không thể đánh giá đầy đủ do lỗi/thiếu dữ kiện | Không thực thi nếu không có kết quả cuối cùng đáng tin cậy |

Một số engine chỉ trả nhị phân `ALLOW`/`DENY` ở giao diện ứng dụng; khi đó `NOT_APPLICABLE` và `INDETERMINATE` có thể được ánh xạ thành không cho phép. Với engine dùng thuật toán combining phức tạp, cần xác định rõ cách xử lý trạng thái trung gian và lỗi; không tự giả định mọi engine đều giống nhau.

## 5. Kết hợp nhiều rule: xung đột Permit và Deny

Các thuật toán kết hợp phổ biến:

| Thuật toán | Nguyên tắc | Điểm cần cảnh giác |
|---|---|---|
| **Deny-overrides** | Một kết quả từ chối có hiệu lực được ưu tiên theo đặc tả của engine | Phù hợp điều kiện chặn cứng nếu phạm vi/target đúng |
| **Permit-overrides** | Một kết quả cấp quyền có thể được ưu tiên | Không dùng bừa khi có ràng buộc tenant hoặc lock bắt buộc |
| **First-applicable** | Lấy kết quả từ rule phù hợp đầu tiên | Thứ tự policy là một phần của bảo mật |
| **Only-one-applicable** | Phát hiện trường hợp nhiều rule cùng phù hợp | Cần xử lý rõ ràng kết quả xung đột |

**Ví dụ sai:** policy A cho mọi admin sửa tài liệu, policy B chặn sửa tài liệu bị khóa; sử dụng permit-overrides không có điều kiện có thể cho admin sửa tài liệu đã khóa.

**Thiết kế an toàn cho ví dụ trong bài:**

~~~text
Hard constraints:
  account active
  AND membership active
  AND membership.tenantId = resource.tenantId
  AND resource.locked = false (với update/delete)

Business grants:
  admin được update trong tenant
  OR editor được update draft do mình sở hữu

Final PERMIT = hard constraints AND (ít nhất một grant hợp lệ)
~~~

Quy tắc bắt buộc nên được mô hình hóa để **không có nhánh ALLOW nào vượt qua** chúng. Khi chính sách có xung đột, test cần xác minh đúng thuật toán kết hợp, không chỉ từng rule riêng lẻ.

### Thứ tự rule không được là điều “tình cờ”

Nếu engine dùng `first-applicable`, đặt “admin được phép” trước “locked bị từ chối” có thể tạo kết quả khác khi đảo thứ tự. Hãy coi thứ tự là một phần của policy, có review và test hồi quy. Với điều kiện bảo vệ bắt buộc, có thể đánh giá chúng độc lập **trước** mọi rule cấp quyền để dễ kiểm chứng.

## 6. Kết hợp RBAC, ABAC, ACL và quan hệ trong một lần đánh giá

Một quyết định thực tế thường cần nhiều nguồn quyền:

| Cơ chế | Dữ kiện cần có | Ví dụ đóng góp |
|---|---|---|
| **RBAC** | Role của subject trong đúng tenant | `editor` có khả năng sửa bản nháp |
| **ABAC** | Thuộc tính subject/resource/context | `locked=false`, `status=draft` |
| **Object-level** | Owner, nhóm chia sẻ hoặc cấp quyền trên một ID | Editor chỉ sửa tài liệu mình sở hữu |
| **ACL** | Grant gắn đúng resource/action/tenant | Người dùng có `document.read` trên `doc43` |
| **ReBAC** | Quan hệ user–nhóm–project–document | Thành viên nhóm được chia sẻ tài liệu |
| **Tenant isolation** | Tenant thực của resource và membership | Không lấy role tenant A để quyết định quyền ở tenant B |

Một ACL `read` trên tài liệu không tự cho quyền `update`. Một quan hệ owner cũng không mặc nhiên bỏ qua việc tài khoản bị đình chỉ hoặc tài liệu đã khóa.

**Hãy định nghĩa chính sách kết hợp rõ ràng.** Ví dụ, cho phép đọc nếu cùng tenant và `visibility=team` **hoặc** có ACL `read` hợp lệ; tuy nhiên mọi nhánh vẫn phải qua điều kiện chủ thể hợp lệ và ranh giới tenant. Nếu sản phẩm cần chia sẻ ngoài tenant, đó phải là chức năng và policy tường minh, không phải một đường đi vòng qua điều kiện tenant.

## 7. Ví dụ TypeScript: policy evaluation thuần, mặc định từ chối

Đây là policy mẫu của mục 3. Việc kiểm tra định dạng/nguồn gốc thuộc tính diễn ra **trước** khi gọi hàm; dữ liệu từ client không được truyền vào như bằng chứng quyền.

~~~ts
type Role = "viewer" | "editor" | "admin";
type Action = "document.read" | "document.updateTitle" | "document.delete";
type Effect = "PERMIT" | "DENY";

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
  status: "draft" | "submitted" | "archived";
  locked: boolean;
};
type AuthzInput = {
  subject: Subject;
  action: Action;
  resource: Document;
  membership: Membership | null;
  requestedTenantId: string;
};
type Decision = {
  effect: Effect;
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "documents.v4";
const permit = (reasonCode: string): Decision => ({
  effect: "PERMIT",
  reasonCode,
  policyVersion: POLICY_VERSION
});
const deny = (reasonCode: string): Decision => ({
  effect: "DENY",
  reasonCode,
  policyVersion: POLICY_VERSION
});

function evaluateDocumentPolicy(input: AuthzInput): Decision {
  const { subject, action, resource: doc, membership: m } = input;

  // Các điều kiện bắt buộc đứng trước mọi nhánh PERMIT.
  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!m?.active || m.userId !== subject.id) {
    return deny("NO_MEMBERSHIP");
  }
  if (m.tenantId !== input.requestedTenantId ||
      doc.tenantId !== input.requestedTenantId) {
    return deny("TENANT_MISMATCH");
  }

  if (action === "document.read") {
    if (doc.visibility === "team") return permit("TEAM_READ");
    if (doc.ownerId === subject.id) return permit("OWNER_READ");
    if (m.role === "admin") return permit("ADMIN_READ");
    return deny("PRIVATE_DOCUMENT");
  }

  // Chặn mọi thao tác ghi lên tài liệu đã khóa/archived.
  if (doc.locked || doc.status === "archived") {
    return deny("RESOURCE_NOT_WRITABLE");
  }

  if (action === "document.updateTitle") {
    if (m.role === "admin") return permit("ADMIN_UPDATE");
    if (m.role === "editor" &&
        doc.ownerId === subject.id &&
        doc.status === "draft") {
      return permit("OWNER_DRAFT_UPDATE");
    }
    return deny("UPDATE_NOT_GRANTED");
  }

  if (action === "document.delete") {
    return m.role === "admin"
      ? permit("ADMIN_DELETE")
      : deny("DELETE_NOT_GRANTED");
  }

  // Phòng vệ khi runtime nhận action ngoài type/registry.
  return deny("UNKNOWN_ACTION");
}
~~~

**Phân tích:**

1. Không có `PERMIT` “mặc định”; action không nhận diện được trả `DENY`.
2. Membership và tenant phải khớp **cả actor lẫn resource** trước khi xét role.
3. Cùng role có thể khác quyết định theo `ownerId`, `visibility`, `status` và `locked`.
4. Quyền `read`, `updateTitle`, `delete` là các action độc lập, không suy quyền lẫn nhau.
5. `policyVersion` và `reasonCode` giúp giải thích/audit kết quả.
6. TypeScript không bảo đảm dữ liệu runtime từ database hoặc dịch vụ ngoài hợp lệ; adapter/PIP cần kiểm chứng schema và enum trước khi đánh giá.

Mã minh họa này cố tình không chứa query database để hàm quyết định có thể **unit test độc lập**. Cần kiểm thử integration để chắc chắn dữ liệu đến hàm là dữ liệu server đáng tin và quyết định được thực thi.

### Thử hai quyết định trên cùng chủ thể

~~~ts
const user = { id: "u17", suspended: false };
const member = {
  userId: "u17",
  tenantId: "t1",
  role: "editor" as const,
  active: true
};
const doc = {
  id: "doc42", tenantId: "t1", ownerId: "u17",
  visibility: "team" as const,
  status: "draft" as const,
  locked: false
};

const request: AuthzInput = {
  subject: user,
  action: "document.updateTitle",
  resource: doc,
  membership: member,
  requestedTenantId: "t1"
};

expect(evaluateDocumentPolicy(request).effect).toBe("PERMIT");
expect(evaluateDocumentPolicy({
  ...request, resource: { ...doc, ownerId: "u18" }
}).effect).toBe("DENY");
expect(evaluateDocumentPolicy({
  ...request, resource: { ...doc, locked: true }
}).effect).toBe("DENY");
~~~

## 8. PIP lấy thuộc tính thế nào để policy đánh giá chính xác?

Thông tin về subject, tenant và resource có thể nằm ở nhiều nơi:

~~~text
Authentication: subject.id = u17
Membership DB : role=editor, active=true, tenant=t1
Document DB   : doc42, tenant=t1, owner=u17, locked=false
Policy store  : documents.v4
~~~

Cần xác định **nguồn thẩm quyền** cho từng thuộc tính. `role` tự khai trong body hoặc `locked=false` từ client không thể dùng để cấp quyền. Khi PIP trả dữ liệu thiếu hoặc mâu thuẫn, PDP không được đoán giá trị thuận lợi.

Ví dụ tra membership theo đúng tenant:

~~~sql
-- $1: subject ID từ phiên đã xác thực
-- $2: tenant ID từ route đã kiểm định
SELECT user_id, tenant_id, role, active
FROM memberships
WHERE user_id = $1 AND tenant_id = $2;
~~~

Ví dụ tra resource đã giới hạn tenant:

~~~sql
-- $1: document ID, $2: tenant ID
SELECT id, tenant_id, owner_id, visibility, status, locked
FROM documents
WHERE id = $1 AND tenant_id = $2;
~~~

Nếu `documentId` chỉ duy nhất **trong từng tenant**, khóa định danh đầy đủ là `(tenantId, documentId)`. Không chỉ tra `id=42` rồi hy vọng lấy đúng đối tượng. Các truy vấn nên có tham số thay vì nối SQL từ dữ liệu client.

### Độ mới và tính nhất quán của thuộc tính

- Membership có thể bị thu hồi sau khi token được phát hành.
- Owner và lock của tài liệu có thể thay đổi giữa hai request.
- PIP lấy role từ cache nhưng resource từ DB mới có thể tạo một bộ thuộc tính không đồng thời.
- Một PDP ở node khác có thể đang dùng policy version cũ.

Độ mới dữ kiện phải phù hợp mức nhạy cảm. Với update/delete/export, thường cần kiểm tra đủ gần thời điểm thực thi; với yêu cầu thu hồi tức thì, phải xác định chiến lược consistency, cache invalidation hoặc locking. **Không chuyển lỗi PIP thành một `ALLOW` để giữ hệ thống “luôn hoạt động”.**

## 9. Tách policy evaluation khỏi enforcement ở endpoint

Endpoint `PATCH /tenants/:tenantId/documents/:documentId/title` thường có các bước:

~~~ts
async function updateTitle(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  // Các giá trị từ URL chỉ là yêu cầu, cần parse và kiểm chứng.
  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return http(400);

  const membership = await memberships.findByUserAndTenant(
    actor.id, tenantId
  );
  const document = await documents.findByIdAndTenant(
    documentId, tenantId
  );
  if (!membership || !document) return http(404);

  const decision = evaluateDocumentPolicy({
    subject: actor,
    action: "document.updateTitle",
    resource: document,
    membership,
    requestedTenantId: tenantId
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Chỉ nhận field thuộc action updateTitle.
  const title = validateTitle(request.body.title);

  const updated = await documents.updateTitleIfAuthorized({
    actorId: actor.id, tenantId, documentId, title
  });

  return updated ? http(204) : http(409);
}
~~~

Đây là giả mã kiến trúc; `Request`, `http`, `parse...` và repository không phải API thư viện cụ thể. Để vận hành thực tế, cần định nghĩa schema/validation runtime, các loại lỗi và transaction phù hợp.

### Không dùng kết quả policy cho action khác

Một `PERMIT` cho `document.read` **không** cho phép gọi `document.updateTitle`. Một `PERMIT` cho `doc42` **không** cho phép sửa `doc43`. Một `PERMIT` của role `admin@t1` **không** cho phép thao tác tài liệu `t2`.

Nếu endpoint dùng middleware chỉ kiểm tra “đã đăng nhập” hoặc “có quyền write” mà không xác định action và resource, việc đánh giá policy chưa đầy đủ.

## 10. TOCTOU: đánh giá đúng nhưng thực thi sau khi quyền đã đổi

Ví dụ:

~~~text
T0: PDP đánh giá u17 được phép sửa doc42 -> PERMIT.
T1: Workflow khóa doc42 hoặc membership u17 bị thu hồi.
T2: API gửi UPDATE nhưng không kiểm tra lại các điều kiện.
T3: Bản ghi bị sửa dù thời điểm thực thi không còn hợp lệ.
~~~

Đây là lỗi **time-of-check to time-of-use (TOCTOU)**. Cần bảo vệ các điều kiện dễ thay đổi **ngay lúc ghi**, qua truy vấn có điều kiện, transaction hoặc cơ chế tương đương.

Một ví dụ PostgreSQL theo chính sách mục 3:

~~~sql
-- $1: title hợp lệ
-- $2: document ID
-- $3: tenant ID
-- $4: actor ID từ phiên xác thực
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.locked = FALSE
  AND d.status <> 'archived'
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
        OR (
          m.role = 'editor'
          AND d.owner_id = m.user_id
          AND d.status = 'draft'
        )
      )
  )
RETURNING d.id;
~~~

Nếu không có hàng nào được cập nhật, API phải coi thao tác chưa thành công. Chỉ ra `PERMIT` tại T0 không chứng minh đã sửa thành công ở T2. Trong hệ thống có nhiều giao dịch đồng thời và yêu cầu thu hồi quyền ngay lập tức, cần chọn isolation/locking/cơ chế đồng bộ phù hợp; một truy vấn có điều kiện không tự bảo đảm mọi thuộc tính tại các bảng khác không đổi sau snapshot giao dịch.

**Phải thống nhất policy và điều kiện tại data layer.** Nếu PDP cho admin sửa tài liệu không thuộc sở hữu, câu SQL không được đòi admin cũng phải là owner. Nếu policy chặn tài liệu locked, SQL không được bỏ điều kiện `locked=false`.

## 11. Kết quả đánh giá có thể kèm nghĩa vụ bắt buộc

Một policy có thể cho phép **có điều kiện thực thi**. Ví dụ:

~~~json
{
  "effect": "PERMIT",
  "policyVersion": "documents.v5",
  "obligations": [
    { "type": "MASK_FIELDS", "fields": ["salary", "personalId"] },
    { "type": "AUDIT_ACCESS" }
  ]
}
~~~

Kết quả này cho phép trả **dữ liệu đã che trường**, không cho phép trả toàn bộ bản ghi. Nếu PEP không thể thực hiện nghĩa vụ `MASK_FIELDS`, phải thất bại an toàn. **Obligation** khác với **advice**: advice là gợi ý, không phải ràng buộc bảo mật bắt buộc.

Một số hệ thống thay nghĩa vụ masking bằng action/permission theo trường như `employee.readProfile` và `employee.readSalary`. Dù mô hình nào, **policy evaluation và enforcement phải thống nhất** về dữ liệu được phép trả.

Với write action, obligation có thể gồm yêu cầu audit bền vững hoặc phê duyệt bổ sung; chính sách phải định nghĩa rõ thời điểm kiểm tra và phản ứng khi cơ chế thực thi obligation không sẵn sàng.

## 12. Xử lý lỗi và không có policy: fail closed

Các tình huống đánh giá cần được phân loại:

| Tình huống | Policy state | Hành vi tại PEP |
|---|---|---|
| User chưa xác thực | Chưa có authorization request hợp lệ | Từ chối trước hoặc tại PEP |
| Role không có action được yêu cầu | Không có rule cấp quyền | DENY |
| Action chưa đăng ký | Unknown action | DENY hoặc lỗi đầu vào an toàn |
| Membership không có | Không đủ quyền theo scope | DENY/không tiết lộ tài nguyên |
| PIP timeout hoặc schema dữ liệu sai | Không đánh giá tin cậy được | Không thực thi |
| Policy store không có version cần dùng | Lỗi cấu hình hoặc unavailable | Không tự ALLOW |
| Hai rule xung đột | Cần combining algorithm | Áp dụng thuật toán đã định nghĩa |
| Có rule cấp quyền nhưng resource khác tenant | Vi phạm hard constraint | DENY |

**Fail closed** có nghĩa **không có quyết định `PERMIT` đáng tin thì không thực hiện hành động được bảo vệ**. Không nhất thiết mọi lỗi đều trả `403`: có thể trả `503` khi policy service unavailable, nhưng thao tác vẫn phải bị chặn.

Đối với API trả `404` để tránh lộ sự tồn tại của tài liệu ngoài scope, hãy áp dụng quy tắc nhất quán giữa endpoint. Đừng để thông điệp lỗi “tài liệu có tồn tại nhưng bạn không có quyền” vô tình tiết lộ dữ liệu tenant khác.

Nếu hệ thống hỗ trợ nội dung công khai, quyền công khai phải là **policy tường minh**, không phải fallback khi middleware, PDP hoặc PIP lỗi.

## 13. Đánh giá policy trong batch, list, search và job nền

Một request có thể động đến **nhiều resource**:

~~~text
POST /documents/export
resourceIds = [doc42, doc43, doc44]
~~~

Không thể đánh giá quyền trên `doc42` rồi suy ra cả ba đều được xuất. Có hai hướng theo hợp đồng:

1. **All-or-nothing:** mọi resource cần đạt điều kiện; nếu có một đối tượng trái quyền, từ chối toàn bộ.
2. **Filtered result:** chỉ trả tài nguyên người gọi được phép xuất; tuyệt đối không để lộ dữ liệu/metadata của những đối tượng bị loại.

Với **list và search**, điều kiện quyền phải được áp dụng trong/ trước truy vấn phân trang, count và facet; không truy vấn hết rồi hiển thị metadata của bản ghi không được đọc.

Với **GraphQL**, một request HTTP `POST` có thể chứa nhiều resolver/field khác nhau. Cần thực thi policy đúng **hành động và dữ liệu** của mỗi trường hoặc đối tượng nhạy cảm, không chỉ kiểm quyền chung cho `/graphql`.

Với **job bất đồng bộ**, việc `ALLOW` tạo job không mặc nhiên là quyền thực thi mãi về sau. Cần định nghĩa rõ actor, scope, action, thời điểm tái đánh giá, cách thu hồi, và phân quyền tải kết quả job.

### Cache quyết định phải giữ đúng phạm vi

Khóa cache dạng:

~~~text
userId + ":document.read"
~~~

không phân biệt tài liệu, tenant hoặc trạng thái resource. Một `ALLOW` trên `doc42` có thể bị dùng nhầm cho `doc43`.

Nếu cache decision, khóa và invalidation phải phản ánh **subject, action, resource, tenant, policy version và các thuộc tính ảnh hưởng kết quả**. Với thao tác nhạy cảm, có thể ưu tiên đánh giá lại gần thời điểm thực thi. Cache thuộc tính PIP cũng cần chiến lược độ mới và thu hồi; không được áp role cũ vô thời hạn.

## 14. Audit: policy nào cho phép hoặc từ chối request?

Để điều tra và kiểm thử, nên phân biệt **decision** với **enforcement result**:

~~~json
{
  "eventType": "authorization.decision",
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-98b4",
  "evaluationId": "eval-0042",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.updateTitle",
  "resourceType": "document",
  "resourceId": "doc45",
  "effect": "DENY",
  "reasonCode": "RESOURCE_NOT_WRITABLE",
  "policyVersion": "documents.v4"
}
~~~

Và khi PDP `PERMIT` nhưng DB không cập nhật do trạng thái thay đổi:

~~~json
{
  "eventType": "authorization.enforcement",
  "requestId": "req-98b5",
  "evaluationId": "eval-0043",
  "decisionEffect": "PERMIT",
  "enforcementResult": "CONFLICT",
  "affectedRows": 0
}
~~~

Một `PERMIT` **không chứng minh hành động đã hoàn tất**; một `DENY` **không tự chứng minh PEP đã chặn đúng** nếu endpoint bỏ qua quyết định. Khi cần, ghi policy version, nguồn thuộc tính hoặc revision để giải thích tại sao cùng một yêu cầu có kết quả khác sau rollout hoặc thu hồi quyền.

Audit log phải được bảo vệ: không ghi token, cookie, nội dung tài liệu hoặc giá trị bí mật; phân quyền người đọc log và quản lý retention phù hợp. Request ID và evaluation ID có thể giúp ghép trace qua PIP/PDP/PEP, nhưng không nên để chuỗi chưa kiểm chứng từ client chèn trực tiếp vào log.

## 15. Kiểm thử policy evaluation từ unit đến integration

Một policy “có vẻ đúng” chưa đủ. Hãy kiểm thử **trường hợp tích cực và tiêu cực**:

| Ca kiểm thử | Decision mong đợi | Điều cần xác minh ở hệ thống |
|---|---|---|
| Editor t1 sửa `doc42` mình sở hữu, draft, chưa khóa | `PERMIT` | DB chỉ cập nhật đúng title, đúng tenant |
| Editor t1 sửa `doc43` của đồng nghiệp | `DENY` | Không thay đổi tài liệu |
| Editor t1 sửa `doc45` đang khóa | `DENY` | Điều kiện chặn được thực thi |
| Admin t1 đọc `doc44` thuộc t2 | `DENY` | Không có dữ liệu t2 trong response |
| Viewer t2 sửa `doc44` | `DENY` | Không suy quyền từ read sang update |
| Viewer t2 đọc `doc44` có visibility team | `PERMIT` | Chỉ trả dữ liệu được phép |
| Action không đăng ký | Không `PERMIT` | Route/service không dùng default allow |
| Role/owner/locked do client tự khai | Không làm tăng quyền | Dữ liệu tin cậy được dùng |
| PIP thiếu membership hoặc timeout | Không `PERMIT` | PEP thất bại an toàn |
| Policy phiên bản mới cấm thao tác cũ | Theo policy mới | Kết quả và audit ghi đúng version |
| Một rule PERMIT và một rule DENY do tài liệu khóa | `DENY` theo thuật toán ví dụ | Combining xử lý đúng xung đột |
| `PERMIT` rồi khóa tài liệu ngay trước DB update | Không ghi trái phép | TOCTOU guard hoạt động |
| Batch chứa ID ngoài tenant | Không rò dữ liệu | Từng đối tượng được kiểm quyền |
| List/search trả count và snippet | Chỉ dữ liệu hợp quyền | Truy vấn lọc trước phân trang và tổng hợp |
| Cache còn membership cũ | Theo chính sách thu hồi | Không duy trì quyền quá thời hạn |
| `PERMIT` kèm obligation masking | Chỉ trả dữ liệu đã che | Không lộ trường raw khi masking thất bại |

**Unit test PDP:** dùng các bộ dữ liệu cố định để khẳng định `evaluateDocumentPolicy(...)` trả đúng theo role, owner, tenant, lock và action.

**Integration test PEP/API:** đăng nhập bằng các tài khoản khác nhau, thay resource ID trong URL, gửi body giả `ownerId`, thay tenant ID, kiểm tra status/body và số hàng DB thay đổi. Test phải chứng minh **action trái quyền không được thực hiện**, chứ không chỉ xem mã HTTP.

**Policy conflict test:** tạo đồng thời điều kiện cho phép theo role và từ chối theo lock, xác minh thứ tự/thuật toán kết hợp cho ra kết quả mong đợi.

### Test tối thiểu bằng TypeScript/Jest

~~~ts
const user = { id: "u17", suspended: false };
const member = {
  userId: "u17", tenantId: "t1",
  role: "editor" as const, active: true
};
const resource = {
  id: "doc42", tenantId: "t1", ownerId: "u17",
  visibility: "team" as const,
  status: "draft" as const, locked: false
};
const base: AuthzInput = {
  subject: user, membership: member,
  action: "document.updateTitle",
  resource, requestedTenantId: "t1"
};

expect(evaluateDocumentPolicy(base).effect).toBe("PERMIT");

expect(evaluateDocumentPolicy({
  ...base, resource: { ...resource, ownerId: "u18" }
}).effect).toBe("DENY");

expect(evaluateDocumentPolicy({
  ...base, resource: { ...resource, tenantId: "t2" }
}).effect).toBe("DENY");

expect(evaluateDocumentPolicy({
  ...base, action: "document.delete"
}).effect).toBe("DENY");
~~~

Những test trên chỉ kiểm **hàm quyết định**. Cần test riêng để chứng minh repository được gọi theo tenant, PEP không bỏ qua result, và dữ liệu không bị thay đổi khi bị từ chối.

## 16. Bài tập: tự đi qua bước đánh giá policy

Cho hệ thống theo chính sách mục 3:

~~~text
u17: editor tại t1, viewer tại t2
u19: admin tại t1

doc42: t1, owner=u17, team, draft, unlocked
doc43: t1, owner=u18, private, draft, unlocked
doc44: t2, owner=u20, team, draft, unlocked
doc45: t1, owner=u17, team, draft, locked
~~~

Hãy xác định:

1. `u17` gửi `PATCH` đổi tiêu đề `doc42`. Những thuộc tính nào PDP cần để ra quyết định?
2. `u17` gửi `PATCH` đổi tiêu đề `doc43`, nhưng body ghi `ownerId=u17`. Kết quả là gì?
3. `u19` là admin t1 và muốn xóa `doc44` ở t2. Kết quả là gì?
4. `u17` là viewer t2; có được đọc `doc44` không?
5. `u17` được `PERMIT` sửa `doc42`; trước khi ghi, tài liệu bị khóa. Phải xử lý ra sao?
6. Policy theo role cấp editor quyền update, policy khác chặn tài liệu khóa; kết hợp dùng deny-overrides. Kết quả cho `doc45`?
7. PIP timeout khi đang tìm membership; có thể cho tiếp vì token của user hợp lệ không?
8. API danh sách trả tổng số tài liệu toàn tenant, sau đó chỉ lọc bản ghi chi tiết theo quyền. Vấn đề là gì?
9. PDP `PERMIT` đọc tài liệu nhưng kèm obligation phải che trường cá nhân; PEP chưa có chức năng che. Có được trả bản gốc?
10. Export ba tài liệu, trong đó một tài liệu thuộc tenant người khác. Có thể dựa vào `ALLOW` trên tài liệu đầu tiên để export cả ba không?

**Đáp án gợi ý:**

1. Danh tính và trạng thái tài khoản; membership `editor@t1`; action `document.updateTitle`; tenant của `doc42`; owner, status và locked của tài liệu; policy version/ngữ cảnh liên quan.
2. **`DENY`**. Owner thật từ server là `u18`; body tự khai không được dùng cấp quyền.
3. **`DENY`**. Admin t1 không tự có quyền tại t2.
4. **`PERMIT`** theo chính sách mẫu: viewer hợp lệ trong t2 được đọc tài liệu team.
5. Data layer phải ngăn cập nhật bằng điều kiện ghi hoặc cơ chế đồng bộ phù hợp; decision cũ không cho phép ghi trái trạng thái hiện hành.
6. **`DENY`** vì locked là điều kiện chặn bắt buộc.
7. **Không.** Thiếu dữ liệu tin cậy thì không thể cấp quyền; xử lý lỗi an toàn.
8. Count cũng có thể làm lộ thông tin; nên tính trên tập dữ liệu được phép xem hoặc theo chính sách thống kê riêng.
9. **Không.** Obligation bắt buộc chưa thực thi thì không được trả trường nhạy cảm.
10. **Không.** Phải đánh giá từng đối tượng hoặc áp dụng một truy vấn có điều kiện phân quyền tương đương; xác định all-or-nothing hay filtered result rõ ràng.

## 17. Checklist đánh giá policy trong mỗi request

- [ ] Subject được xác thực hoặc thuộc quy tắc công khai tường minh, không nhận danh tính tự khai.
- [ ] Action nghiệp vụ được xác định từ route/service, không suy chung từ HTTP method.
- [ ] Resource ID đã parse/chuẩn hóa và được resolve đúng loại, tenant, quan hệ cha/con.
- [ ] PIP cung cấp role, owner, trạng thái, ACL/quan hệ từ nguồn tin cậy với độ mới phù hợp.
- [ ] Hard constraints như account, tenant, lock và trạng thái được áp dụng trước mọi nhánh cấp quyền.
- [ ] PDP kết hợp rule nhất quán, xử lý `NOT_APPLICABLE` và `INDETERMINATE` an toàn.
- [ ] Policy không áp dụng, action lạ hoặc nguồn dữ liệu lỗi **không** biến thành ALLOW.
- [ ] PEP chỉ thực thi khi có `PERMIT` cuối cùng cho đúng subject, action, resource và context.
- [ ] Obligations bắt buộc được thực hiện trước khi đưa dữ liệu/thao tác ra ngoài.
- [ ] Với write, có bảo vệ điều kiện tại DB/giao dịch để hạn chế TOCTOU.
- [ ] List/search/export/batch/GraphQL/job nền đều được xét quyền trên đúng phạm vi.
- [ ] Cache thuộc tính/quyết định có tenant/action/resource/policy scope và cơ chế thu hồi.
- [ ] Audit phân biệt decision và enforcement outcome, không ghi token hoặc dữ liệu nhạy cảm.
- [ ] Đã kiểm thử role khác nhau, owner khác nhau, hai tenant, lỗi policy, rule conflict và đường bypass.

**Điểm ghi nhớ:** **Đánh giá policy là bước quyết định “ai được làm gì trên đối tượng nào, trong điều kiện nào” của request lifecycle.** Nó chỉ an toàn khi có đầu vào đáng tin, cách kết hợp policy rõ ràng, mặc định từ chối nếu không đủ căn cứ và PEP thực thi đúng kết quả trên server — kể cả khi dữ liệu thay đổi sau thời điểm đánh giá.
