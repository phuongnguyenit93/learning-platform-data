# Deny cho resource mới: Chưa có quyền tường minh thì từ chối

Khi hệ thống có thêm một tài nguyên (resource) mới, câu hỏi quan trọng không chỉ là **“ai tạo ra nó?”** mà còn là **“ai được thực hiện hành động nào trên nó?”**. Nếu hệ thống tự cho phép truy cập vì tài nguyên chưa có chính sách, người dùng đã đăng nhập hoặc vai trò có quyền quá rộng, một bản ghi vừa tạo có thể bị đọc hay sửa bởi người không được phép.

**Deny by default** (mặc định từ chối) yêu cầu: **khi chưa xác định được một quyền cho phép hợp lệ cho đúng chủ thể, hành động, tài nguyên và ngữ cảnh, kết quả cuối là từ chối**. Nguyên tắc này đặc biệt quan trọng khi xuất hiện đối tượng mới, loại tài nguyên mới, endpoint mới hoặc dữ liệu được nhập/migrated vào hệ thống.

Bài học thuộc chương **Deny by default** trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung gắn nguyên tắc mặc định từ chối với RBAC, ABAC, quyền ở cấp đối tượng và tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗi truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đối tượng tài nguyên mới** với **loại tài nguyên hoặc hành động mới**, và hiểu điều kiện cấp quyền cho từng trường hợp.
2. Giải thích vì sao `NotApplicable` hoặc “chưa tìm thấy quy tắc” phải dẫn đến từ chối khi không có `Permit` hợp lệ.
3. Thiết kế thao tác tạo tài nguyên với tenant, owner, visibility và phân loại được đặt bởi server, có mặc định an toàn.
4. Tổ chức kiểm tra quyền theo nguyên tắc chỉ cho phép loại tài nguyên/hành động đã khai báo tường minh; không để vai trò wildcard tự mở quyền cho tính năng mới.
5. Thực thi ranh giới tenant, ownership, ABAC và mặc định từ chối trong API, truy vấn danh sách, job nền và tác vụ nhập dữ liệu.
6. Kiểm thử và kiểm toán các tình huống tài nguyên mới chưa có chính sách, thiếu thuộc tính hoặc có chính sách cấp quyền quá rộng.

## 2. “Resource mới” có thể mang ba nghĩa khác nhau

| Tình huống | Ví dụ | Vấn đề cấp quyền |
|---|---|---|
| **Đối tượng mới thuộc loại đã biết** | Tạo báo cáo `R-105` trong tenant A, loại `report` đã có chính sách | Báo cáo mới có owner, tenant, visibility, trạng thái và ACL ban đầu thế nào? |
| **Loại tài nguyên mới** | Thêm loại `dataset` trong ứng dụng vốn chỉ có `report` | Role `reader` hoặc `admin` cũ có tự được quyền với dataset không? |
| **Hành động/endpoint mới trên loại cũ** | Thêm `POST /reports/:id/publish` | Quyền `report:update` có bị dùng nhầm để cho phép `report:publish` không? |

Ba trường hợp cần cùng một nguyên tắc nhưng có điểm kiểm soát khác nhau.

- **Đối tượng mới** vẫn có thể được cho phép theo **chính sách đã được duyệt** dành cho loại đó. Chẳng hạn, creator được đọc tài liệu do mình sở hữu nếu chính sách đã quy định rõ và dữ kiện ownership/tenant được xác minh. Deny by default **không đòi cấm mọi đối tượng mới vĩnh viễn**.
- **Loại mới** phải bị từ chối nếu chưa có policy hoặc quyền tường minh áp dụng. Không suy rằng quyền `report:read` cũng hợp lệ với `dataset:read`.
- **Hành động mới** phải có permission và điểm thực thi tương ứng. Nếu API quên đăng ký hành động trong cơ chế phân quyền, yêu cầu phải bị chặn, không tự rơi vào nhánh `allow`.

### Ví dụ về lỗi phổ biến

Một sản phẩm lưu tài liệu với vai trò `viewer`. Khi bổ sung loại bản ghi `private-note`, lập trình viên tái sử dụng hàm:

```ts
// Sai: quyền của người dùng đã đăng nhập tự mở cho resource chưa có policy.
function canRead(user: { id: string } | null, resourceType: string) {
  if (!user) return false;
  if (resourceType === "report") return hasReportReadPermission(user);
  return true; // Loại mới đi vào nhánh cho phép mặc định.
}
```

Nếu một người biết ID của `private-note`, họ có thể truy cập mặc dù hệ thống chưa hề định nghĩa ai được xem ghi chú. Lỗi này không được giải quyết chỉ bằng việc ẩn đường dẫn ở giao diện; điểm kiểm tra ở server phải trả `Deny` cho loại tài nguyên chưa hỗ trợ.

## 3. Cốt lõi của default deny trong policy decision

PDP (Policy Decision Point) thường nhận yêu cầu dạng:

```json
{
  "subject": "user-17",
  "action": "document:read",
  "resource": "document-105",
  "context": { "activeTenantId": "tenant-A" }
}
```

PDP đối chiếu các policy có thể áp dụng. Trong thiết kế của bài này, PEP (Policy Enforcement Point) chỉ thực thi khi nhận được `Permit` hợp lệ:

| Kết quả đánh giá | Ý nghĩa | Quyết định thực thi |
|---|---|---|
| Có `Permit` hợp lệ; không vi phạm quy tắc `Deny` ưu tiên | Đã chứng minh quyền trên đối tượng này | Cho phép, với nghĩa vụ cần thiết |
| Không có policy nào phù hợp (`NotApplicable`) | Chưa có quy tắc cấp quyền | **Deny** theo default deny |
| Có policy chủ động trả `Deny` | Một điều kiện bắt buộc không thỏa | **Deny** |
| Không đọc được thuộc tính bắt buộc, policy lỗi (`Indeterminate`) | Không đánh giá quyền một cách tin cậy | **Deny** ở PEP theo fail closed |

Ba khái niệm liên quan nhưng không đồng nhất:

- **Default deny:** Không có quy tắc nào cho phép thì từ chối.
- **Deny-overrides:** Nếu nhiều quy tắc cùng áp dụng và có quy tắc từ chối, `Deny` thắng các quyền cho phép theo thuật toán đã chọn.
- **Fail closed:** Nếu cơ chế cấp quyền hoặc nguồn thuộc tính gặp lỗi, không tự suy diễn thành `Permit`.

Ví dụ: một đối tượng mới chưa có `ownerId` đáng tin cậy không được coi là tài nguyên “không có chủ nên mọi người đọc được”. Nếu owner là thuộc tính bắt buộc của policy, sự thiếu dữ liệu là lý do **chưa thể cấp quyền an toàn**.

## 4. Tạo đối tượng mới với trạng thái quyền an toàn

Giả sử Alice là `editor` thuộc tenant `alpha` và gọi `POST /documents` để tạo tài liệu. **Có quyền tạo tài liệu** và **có quyền đọc/chỉnh sửa tài liệu sau khi tạo** là hai quyết định khác nhau:

1. PEP kiểm tra `document:create` trên **bộ sưu tập (collection) hoặc tenant đích** trước khi tài liệu tồn tại.
2. Server xác minh Alice còn thuộc `alpha`, lấy tenant hiện hoạt từ session và xác định identity thực.
3. Server tự thiết lập `tenantId`, `ownerId`, `visibility`, phân loại và trạng thái khởi tạo; client chỉ được cung cấp các trường nghiệp vụ có trong allowlist.
4. Database tạo resource và các thuộc tính/ACL khởi tạo một cách nhất quán.
5. Các request về sau đánh giá `document:read`, `document:update` ... dựa trên **đối tượng đã tạo**, không dựa trên quyền `document:create` trước đó.

### Những giá trị khởi tạo cần kiểm soát

| Thuộc tính | Giá trị/cách xác định an toàn | Cách làm nguy hiểm |
|---|---|---|
| `tenantId` | Lấy từ tenant đã được xác minh trong session/quan hệ thành viên | Tin `tenantId` do client tự khai |
| `ownerId` | Lấy từ subject đã xác thực hoặc người được chỉ định bởi quy trình có quyền | Cho client gán owner bất kỳ |
| `visibility` | Khởi tạo `private` khi nghiệp vụ chưa có lý do chia sẻ; nâng quyền qua hành động riêng | Mặc định `public` chỉ vì không có giá trị |
| `classification` | Tính theo quy tắc phân loại có thẩm quyền; chờ phân loại nếu chưa xác định được | Dùng `public` khi nguồn phân loại lỗi |
| `status` | Ví dụ `draft`; chỉ workflow có quyền được chuyển sang trạng thái khác | Cho client tạo trực tiếp ở `approved` |
| ACL/chia sẻ | Không tự phát sinh quyền ngoài policy đã duyệt | Kế thừa chia sẻ rộng không kiểm soát |

Ví dụ lệnh tạo bản ghi, với các giá trị nhạy cảm được server xác định:

```sql
INSERT INTO documents (
  id, tenant_id, owner_id, visibility, classification, status, title
) VALUES (
  :newId,
  :verifiedTenantId,
  :verifiedSubjectId,
  'private',
  :trustedClassification,
  'draft',
  :validatedTitle
);
```

`trustedClassification` phải được xác định theo quy tắc phân loại tin cậy **trước khi dùng làm cơ sở cấp quyền**. Nếu chưa phân loại được, có thể từ chối tạo hoặc lưu ở trạng thái `pending_classification` với chính sách không cho truy cập dữ liệu cho đến khi xử lý xong; không tự gán `public`. Hệ thống có thể cấu hình mặc định hạn chế hơn, nhưng cần giải thích và kiểm thử phù hợp yêu cầu nghiệp vụ.

**Không đưa `owner_id`, `tenant_id` hay `visibility` vào danh sách trường nhận từ request body** chỉ vì schema của bảng có những cột đó. Kể cả khi database đặt default `visibility='private'`, client vẫn có thể truyền một giá trị khác nếu server mass-assign toàn bộ body.

### Tạo và chia sẻ là hai hành động riêng

Một tài liệu mới mặc định riêng tư không nên tự trở thành tài liệu dùng chung vì Alice cũng có `document:create`. Khi muốn chia sẻ, API dùng hành động riêng như `document:share` và xác minh:

- Alice có quyền chia sẻ **đúng tài liệu này**, trong đúng tenant.
- Người nhận hoặc nhóm nhận có tồn tại trong phạm vi chia sẻ được phép.
- Trạng thái và mức phân loại cho phép chia sẻ.
- Quyền được tạo với phạm vi tối thiểu và ghi audit.

Quyền chia sẻ có thể cần vai trò khác quyền sửa nội dung; cách tách này giúp tránh việc thêm tính năng mới làm nới lỏng quyền cũ.

## 5. Không cho loại tài nguyên và hành động mới tự thừa hưởng quyền

Mỗi resource type và action được hỗ trợ cần một **quy tắc cấp quyền tường minh**. Một registry quyền có thể được tổ chức như sau:

| Khóa policy | Điều kiện cho phép |
|---|---|
| `document:read` | Role có quyền đọc, tài liệu cùng tenant và có visibility/ownership phù hợp |
| `document:update` | `editor` sở hữu tài liệu, tài liệu ở trạng thái `draft` |
| `document:share` | **Chưa đăng ký** → mặc định từ chối |
| `dataset:read` | **Chưa đăng ký** → mặc định từ chối |
| `report:export` | **Chưa đăng ký** → mặc định từ chối |

Đừng dùng wildcard không kiểm soát như `resource:*` hoặc diễn giải role `admin` thành quyền trên **mọi loại resource sẽ được thêm trong tương lai**. Nếu ứng dụng cần quản trị toàn hệ thống, phải định nghĩa ranh giới và chính sách cho từng nhóm hành động có rủi ro, bao gồm phạm vi tenant và quy trình phê duyệt.

### Ví dụ TypeScript: registry tường minh, nhánh mặc định Deny

Đoạn mã minh họa một PDP nhỏ. Dữ liệu `Subject` do server lấy từ identity/session/role service; `Resource` do server tải từ kho đối tượng. Phần tích hợp phải kiểm tra schema runtime và xử lý lỗi PIP trước khi gọi hàm, không tin dữ liệu client tự khai.

```ts
type Role = "viewer" | "editor";
type Decision = { effect: "Permit" | "Deny" | "Indeterminate"; reason: string };

type Subject = {
  id: string;
  active: boolean;
  activeTenantId: string;
  memberTenantIds: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: "internal" | "restricted";
};

type Resource = {
  id: string;
  kind: string;               // lấy từ loại tài nguyên thật trong DB
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: "internal" | "restricted";
  status: "draft" | "published" | "locked";
};

type Context = { sessionValid: boolean };
type AllowRule = (subject: Subject, resource: Resource) => boolean;

// Chỉ các cặp loại tài nguyên + hành động được duyệt mới có AllowRule.
const allowRules = new Map<string, AllowRule>([
  ["document:read", (subject, resource) => {
    const roles = subject.rolesByTenant[subject.activeTenantId];
    const canRead = roles.includes("viewer") || roles.includes("editor");
    return canRead && (
      resource.ownerId === subject.id || resource.visibility === "tenant"
    );
  }],
  ["document:update", (subject, resource) => {
    const roles = subject.rolesByTenant[subject.activeTenantId];
    return roles.includes("editor") &&
      resource.ownerId === subject.id &&
      resource.status === "draft";
  }],
]);

function decide(
  subject: Subject,
  action: string,             // action ánh xạ từ route ở server
  resource: Resource | null,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });
  if (!context.sessionValid || !subject.active) return deny("invalid_session");
  if (!resource) return deny("resource_unavailable");

  // Chốt chặn chung được kiểm tra trước mọi quy tắc Allow.
  const tenant = subject.activeTenantId;
  if (!subject.memberTenantIds.includes(tenant) || resource.tenantId !== tenant) {
    return deny("tenant_boundary");
  }

  const roles = subject.rolesByTenant[tenant];
  if (!Array.isArray(roles)) {
    return { effect: "Indeterminate", reason: "missing_role_attribute" };
  }
  if (!["private", "tenant"].includes(resource.visibility) ||
      !["internal", "restricted"].includes(resource.classification) ||
      !["draft", "published", "locked"].includes(resource.status)) {
    return { effect: "Indeterminate", reason: "invalid_resource_attribute" };
  }

  if (resource.classification === "restricted" &&
      subject.clearance !== "restricted") {
    return deny("insufficient_clearance");
  }

  // New type/action => không có quy tắc cấp quyền => Deny.
  const policyKey = [resource.kind, action].join(":");
  const allowRule = allowRules.get(policyKey);
  if (!allowRule) return deny("no_explicit_policy");

  try {
    return allowRule(subject, resource)
      ? { effect: "Permit", reason: "explicit_grant" }
      : deny("policy_conditions_not_met");
  } catch {
    return { effect: "Indeterminate", reason: "policy_evaluation_error" };
  }
}
```

Các điểm cần chú ý:

1. `allowRules` là **danh sách quy tắc cho phép đóng**. Thêm resource `dataset` vào database hoặc thêm action `share` ở endpoint không tự sinh thêm phần tử tương ứng.
2. Một tài liệu mới `kind="document"`, `visibility="private"` chỉ được đọc khi subject thỏa chính sách `document:read` (có role đọc, cùng tenant và là owner). Tài liệu mới không bị cấm vĩnh viễn; nó dùng chung policy đã công bố cho tài liệu.
3. `resource.tenantId` và membership được kiểm tra trước cả quyền `viewer`/`editor`; user ở tenant A không thể lợi dụng role của mình để đọc tài liệu tenant B.
4. `classification`, `status` hay `rolesByTenant[tenant]` thiếu/hỏng làm quyết định thành `Indeterminate`, để **PEP từ chối thực thi**. Kết quả không được biến thành `Permit`.
5. `Map` tra theo đúng khóa loại-hành động; không có nhánh `else return Permit`. Trong hệ thống có policy combining như deny-overrides, vẫn phải đánh giá các `Deny` tường minh trước khi cấp quyền.

Đây là **mã mẫu phục vụ học tập**, chưa phải PDP hoàn chỉnh. Hệ thống thật cần kiểm tra `kind`, membership/role, classification và trạng thái ở runtime; giới hạn cache; hỗ trợ quyền theo nhóm/ACL nếu nghiệp vụ yêu cầu; và đảm bảo mọi endpoint đều gọi PEP.

## 6. Bảo vệ đường tạo mới và truy vấn tài nguyên trên server

Một loại resource mới thường kéo theo nhiều đường truy cập hơn endpoint đọc chi tiết: **liệt kê, tìm kiếm, đếm, export, background job, webhook, admin API và cập nhật hàng loạt**. Mỗi đường phải có policy và phép lọc đúng.

### 6.1. PEP kiểm tra action, PDP kiểm tra đối tượng

```mermaid
flowchart TD
    A[Request tới API] --> B{Đã xác thực subject?}
    B -- Không --> X[Không thực thi]
    B -- Có --> C[PEP ánh xạ action, resource ID]
    C --> D[PDP/PIP đọc resource và thuộc tính tin cậy]
    D --> E{Đủ thuộc tính và đúng tenant?}
    E -- Không --> X
    E -- Có --> F{Có policy tường minh cho loại và action?}
    F -- Không --> X
    F -- Có --> G{Thỏa các điều kiện cho phép và không có Deny?}
    G -- Không --> X
    G -- Có --> H[Permit và thi hành nghĩa vụ]
```

Ví dụ handler cho tài liệu:

```ts
// Pseudocode; các hàm đọc session, DB và response tùy ứng dụng.
async function readDocumentHandler(req: HttpRequest) {
  const subject = await loadVerifiedSubject(req);       // lấy từ server
  const resource = await loadDocument(req.params.id);   // thuộc tính thật từ DB
  const decision = decide(subject, "read", resource, {
    sessionValid: subject.sessionValid,
  });

  await recordAuthorizationAudit({
    subjectId: subject.id, resourceId: req.params.id,
    action: "read", decision,
  });

  if (decision.effect !== "Permit") return concealOrForbidResponse();
  return sanitizedDocumentResponse(resource);
}
```

Các helper ở đây chỉ minh họa cách tích hợp. Tên action `read` xuất phát từ handler được duyệt; `resource.kind`, `tenantId` và `ownerId` đọc từ database. Với API bảo mật, `404` có thể được dùng để không tiết lộ sự tồn tại của tài liệu tenant khác; lựa chọn `403`/`404` phải nhất quán. Không trả các thuộc tính nhạy cảm trong thông điệp lỗi.

### 6.2. Lọc danh sách và dữ liệu tổng hợp

Với chính sách ví dụ, người đọc chỉ được thấy tài liệu mà mình là owner hoặc tài liệu chia sẻ `tenant`:

```sql
SELECT id, title, visibility, status
FROM documents
WHERE tenant_id = :verifiedTenantId
  AND (owner_id = :verifiedSubjectId OR visibility = 'tenant')
ORDER BY created_at DESC
LIMIT :pageSize OFFSET :offset;
```

Truy vấn này **chỉ là một phần** của cơ chế cấp quyền: trước đó phải xác minh subject có `document:read`; nếu có phân loại `restricted` thì cần lọc hoặc kiểm tra clearance tương ứng, và chỉ trả những trường mà subject được phép xem. Tài liệu mới có `visibility='private'` sẽ không xuất hiện với người khác. Không chạy `SELECT *` rồi chỉ lọc ở frontend. Các endpoint count, export, search cũng cần áp dụng cùng phạm vi.

### 6.3. Bảo vệ dữ liệu trong quá trình thay đổi

Một tài nguyên vừa tạo có thể bị đổi chủ sở hữu, tenant hoặc trạng thái ngay giữa bước kiểm tra và ghi. Với thao tác cập nhật, kết hợp quyết định ở server với điều kiện cập nhật nhất quán:

```sql
UPDATE documents
SET title = :validatedTitle, version = version + 1
WHERE id = :documentId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

Nếu không cập nhật bản ghi nào, không trả kết quả thành công giả. Biện pháp này giảm nguy cơ **TOCTOU** (kiểm tra quyền xong rồi trạng thái thay đổi trước khi ghi). Nếu quyền vai trò hoặc membership đến từ dịch vụ khác, cần thêm cơ chế đồng bộ hoặc kiểm tra hiệu lực quyền phù hợp mức rủi ro; điều kiện SQL không thể làm các hệ thống phân tán tự trở thành một transaction duy nhất.

## 7. Đối tượng nhập từ hệ thống cũ, cache và quyền kế thừa

### 7.1. Import/migration có thể tạo resource chưa đủ thuộc tính

Khi chuyển dữ liệu, một bản ghi cũ có thể thiếu `tenantId`, `ownerId` hoặc `classification`. Không nên đặt mặc định `public` hoặc coi `ownerId = null` đồng nghĩa mọi người được đọc. Cần đánh dấu các bản ghi chưa hoàn tất ở trạng thái hạn chế, xác định lại owner/tenant theo nguồn có thẩm quyền và chỉ công bố khi đã qua chính sách truy cập mới.

Mỗi bước migration nên kiểm thử số lượng bản ghi bị thiếu metadata, mapping tenant, ACL kế thừa và khả năng truy xuất của role thông thường. Nếu có resource type hoàn toàn mới, policy của loại cũ chỉ được áp dụng lại khi có quyết định thiết kế tường minh.

### 7.2. Kế thừa quyền phải được đặc tả

Ứng dụng lưu tài liệu theo thư mục có thể muốn tài liệu mới kế thừa ACL từ thư mục cha. Quyền kế thừa **không trái với deny by default** nếu có quy tắc được duyệt như “tài liệu `internal` trong thư mục `team-A` cho phép thành viên có quyền `folder:read` đọc”, đồng thời vẫn kiểm tra tenant, phân loại và ràng buộc khác.

Ngược lại, không nên diễn giải “không có ACL riêng” thành “tự động cho phép toàn tenant”, hoặc cho đối tượng mới kế thừa ACL từ thư mục sai tenant. Nếu kế thừa nhiều tầng, xác định rõ độ ưu tiên của quy tắc từ chối, giới hạn phạm vi và cách xử lý đối tượng không có cha.

### 7.3. Cache quyết định phải biết resource và phiên bản policy

Cache quyền chỉ theo `subjectId` hoặc `role` có thể khiến `Permit` của tài liệu cũ bị tái sử dụng cho tài liệu mới. Khóa cache cần phản ánh subject, action, resource, tenant, các thuộc tính ảnh hưởng tới quyền và phiên bản policy theo thiết kế. Đặc biệt, đổi `visibility` từ `private` sang `tenant`, thu hồi ACL hoặc thêm resource type mới phải có chiến lược invalidation phù hợp.

Khi PIP/PDP timeout, không lấy một `Permit` đã hết hiệu lực làm quyền mặc định. Giới hạn TTL, sử dụng version và kiểm soát nguồn thuộc tính giúp giảm nguy cơ quyền bị mở rộng ngoài ý muốn. Đối với hành động có tác động lớn, có thể cần truy vấn trực tiếp nguồn có thẩm quyền thay vì dùng cache cũ.

## 8. Đưa một resource type mới vào production mà không mở quyền nhầm

Ví dụ nhóm phát triển thêm `dataset` vào hệ thống tài liệu. Các bước tối thiểu cần hoàn thành trước khi tính năng có thể được dùng:

| Bước | Câu hỏi cần trả lời | Tiêu chí hoàn thành |
|---|---|---|
| 1. Mô tả loại mới | Dataset có tenant, owner, phân loại, trạng thái và vòng đời như thế nào? | Schema và nguồn thuộc tính có thẩm quyền rõ ràng |
| 2. Liệt kê action | Cần `dataset:create/read/update/share/export/delete` hay chỉ một phần? | Mỗi action có tên và phạm vi nghiệp vụ |
| 3. Xác định quyền | Ai được thực hiện từng action, trên dataset nào, trong ngữ cảnh nào? | Policy tường minh, gồm tenant boundary và ngoại lệ nếu có |
| 4. Gắn PEP | Những route, worker, event handler và truy vấn nào truy cập dataset? | Tất cả đường vào có kiểm tra quyền và nhánh mặc định từ chối |
| 5. Khởi tạo an toàn | Dataset mới có private/default classification/ACL gì? | Không nhận thông tin phân quyền tự khai từ client |
| 6. Kiểm thử | Role cũ, resource cũ, cross-tenant, thiếu thuộc tính, lỗi PDP/PIP có hành vi đúng không? | Test âm tính và test hồi quy đạt |
| 7. Triển khai có kiểm soát | Khi nào cho phép action mới, theo phiên bản policy nào? | Rollout, quan sát audit, có phương án quay lại cấu hình trước |

Có thể dùng chế độ **quan sát/đánh giá thử (shadow evaluation)** để so sánh quyết định trước khi mở quyền, nhưng không được để kết quả chỉ để quan sát vô tình thay thế quyết định chặn thật. Khi triển khai resource type mới, phải có một policy version được phê duyệt; nếu policy chưa sẵn sàng thì endpoint nên tiếp tục từ chối an toàn.

### Không để API “quên” kiểm tra quyền khi thêm route

Một cơ chế hữu ích là buộc mọi route truy cập tài nguyên khai báo `action` và `resourceType`. Khi đăng ký route không có metadata tương ứng, ứng dụng có thể từ chối khởi tạo hoặc middleware từ chối tất cả request đến route đó. Kết hợp kiểm thử đối chiếu **danh sách route thực tế** với registry policy giúp bắt lỗi endpoint mới thiếu PEP.

Điểm lưu ý: một permission registry đóng vẫn không bảo vệ được API nếu endpoint mới hoàn toàn **không gọi nó**. Vì vậy, cần cả quy ước ở tầng route/service, kiểm tra coverage và test tích hợp.

## 9. Kiểm thử những ca “resource mới” dễ bị bỏ sót

Trong ví dụ dùng `decide` ở mục 5, giả sử Alice là `editor` thuộc tenant A, có clearance phù hợp; Bob là `viewer` thuộc cùng tenant. Các tài liệu mới mặc định có `visibility='private'`.

| Ca kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Chủ sở hữu đối tượng mới | Alice tạo `document D1` ở tenant A và đọc theo policy `document:read` | `Permit` nếu các điều kiện chung hợp lệ |
| Người khác cùng tenant | Bob đọc `D1` do Alice sở hữu, `visibility='private'` | `Deny` |
| Chia sẻ được duyệt | Server đổi `D1.visibility` sang `tenant` qua action có quyền; Bob đọc | `Permit` nếu Bob có role đọc và điều kiện khác đúng |
| Loại mới | Alice đọc `dataset X1` khi registry chưa có `dataset:read` | `Deny` vì `no_explicit_policy` |
| Hành động mới | Alice gọi `document:share`, registry chưa có quy tắc | `Deny` |
| Vượt tenant | Alice thay ID thành tài liệu của tenant B | `Deny` |
| Thiếu phân loại | Bản ghi import thiếu `classification` bắt buộc | `Indeterminate`; PEP từ chối |
| Thiếu vai trò tin cậy | PIP không cung cấp `rolesByTenant[A]` | `Indeterminate`; PEP từ chối |
| Tài nguyên khóa | Alice cố sửa tài liệu `locked` dù là owner | `Deny` |
| API liệt kê | Bob gọi `GET /documents` sau khi Alice tạo `D1` private | Kết quả không có `D1` |
| Tạo giả metadata | Client gửi `visibility=tenant`, `ownerId=bob`, `tenantId=B` trong POST | Không được dùng làm quyền hoặc metadata khởi tạo |
| Rollout tính năng | Thêm route `export` nhưng chưa khai báo policy/PEP | Request bị từ chối, test coverage phát hiện |

Đoạn minh họa unit test cho chính policy:

```ts
const alice: Subject = {
  id: "alice",
  active: true,
  activeTenantId: "A",
  memberTenantIds: ["A"],
  rolesByTenant: { A: ["editor"] },
  clearance: "internal",
};
const doc: Resource = {
  id: "D1",
  kind: "document",
  tenantId: "A",
  ownerId: "alice",
  visibility: "private",
  classification: "internal",
  status: "draft",
};
const context: Context = { sessionValid: true };

expect(decide(alice, "read", doc, context).effect).toBe("Permit");
expect(decide({ ...alice, id: "bob", rolesByTenant: { A: ["viewer"] } },
  "read", doc, context).effect).toBe("Deny");
expect(decide(alice, "read", { ...doc, kind: "dataset" }, context).effect)
  .toBe("Deny");
expect(decide(alice, "share", doc, context).effect).toBe("Deny");
expect(decide(alice, "read", { ...doc, tenantId: "B" }, context).effect)
  .toBe("Deny");
expect(decide(alice, "update", { ...doc, status: "locked" }, context).effect)
  .toBe("Deny");
```

Các `expect` giả định runner như Jest/Vitest. Unit test này chỉ kiểm tra hàm với dữ liệu giả định; **integration test** cần xác nhận API lấy metadata thật ở server, không tin body, không bỏ qua PEP, trả danh sách đúng phạm vi và xử lý đúng sau khi tài nguyên đổi quyền. Với hệ thống nhiều tenant, hãy thử cả ID ở tenant khác và cache có khả năng trùng khóa.

### Câu hỏi thiết kế cho phép kiểm thử đầy đủ

Thử với ma trận **subject × action × resource × context**. Với mỗi resource type/action mới, kiểm tra ít nhất một trường hợp `Permit` hợp lệ và nhiều trường hợp bị từ chối: không role, sai tenant, sai owner, visibility riêng tư, lỗi metadata, token/phiên hết hạn và quyền đã thu hồi. Kiểm tra cả response body, cache, export, search và log. Khi test tài nguyên mới, đừng chỉ kiểm tra “người tạo có đọc được hay không”; phải chứng minh **người không được cấp quyền vẫn bị chặn**.

## 10. Kiểm toán và vận hành quy tắc default deny

Để chẩn đoán truy cập bị từ chối mà không làm lộ dữ liệu, audit nên ghi:

- Thời điểm và `requestId`/correlation ID.
- Subject đã xác minh, tenant hiện hoạt, action, ID và loại resource.
- Quyết định cuối `Permit`/`Deny` và mã lý do: `no_explicit_policy`, `tenant_boundary`, `missing_attribute`, `invalid_session`...
- Phiên bản policy, nguồn/phiên bản attribute khi phù hợp, và trạng thái thực thi tại PEP.
- Thao tác tạo mới, thay đổi visibility/ACL, thay đổi classification và các ngoại lệ được phê duyệt.

Tránh ghi nội dung tài liệu, token, toàn bộ thuộc tính nhạy cảm hoặc điều kiện chính sách chi tiết trong response cho client. Một lượng lớn `no_explicit_policy` sau triển khai có thể cho thấy endpoint hoặc loại mới chưa được cấu hình; không nên “sửa nhanh” bằng cách cho phép mặc định. Quan sát cùng với kết quả test và phiên bản policy để quyết định bổ sung quyền có kiểm soát.

Đối với quyền nhạy cảm, việc review policy nên có người sở hữu resource type, mô tả hành động, lý do cấp quyền, phạm vi tenant, điều kiện ABAC, tập test và kế hoạch thu hồi. Tài nguyên/loại mới không thể âm thầm mở rộng ý nghĩa của role đã được cấp từ trước.

## 11. Bài tập tình huống

Một ứng dụng đang có loại `document` và role `editor`. Nhóm sản phẩm bổ sung loại `invoice` để lưu hóa đơn. Code cũ có `if (user.role === "editor") return true` dùng chung cho mọi resource. Hệ thống đồng thời nhập 10.000 hóa đơn từ kho cũ, trong đó một số không có tenant hoặc owner.

Hãy trả lời:

1. Vì sao việc tái sử dụng `editor` để cho phép đọc `invoice` ngay lập tức vi phạm default deny?
2. Những hành động nào của `invoice` cần đặt permission riêng? Ai nên được thực hiện từng hành động?
3. Với hóa đơn import thiếu `tenantId` hoặc `classification`, PDP/PEP nên làm gì trước khi cho phép đọc?
4. Bạn sẽ kiểm tra những endpoint nào ngoài `GET /invoices/:id` để tránh rò rỉ dữ liệu?
5. Nếu Alice tạo invoice mới trong tenant A, làm thế nào đặt owner, tenant và visibility mà không tin client? Khi nào Alice được đọc invoice ấy?

**Gợi ý:** Mặc định từ chối `invoice:read` khi chưa có chính sách. Thiết kế permission riêng cho `create/read/update/approve/export/delete` theo nhu cầu thật; chỉ công bố đối tượng đã có tenant, phân loại và ownership hợp lệ. API danh sách, export, tìm kiếm, thống kê và job nền phải có kiểm tra tương đương. Tạo bản ghi bằng subject/tenant đã xác minh, khởi tạo phạm vi hạn chế, rồi chỉ cấp truy cập dựa trên một policy đã duyệt cho đối tượng cụ thể.

## 12. Ghi nhớ

**Deny cho resource mới** nghĩa là: thêm một bản ghi, loại đối tượng hoặc endpoint không bao giờ tự tạo ra quyền truy cập. Đối tượng mới có thể dùng **chính sách cấp quyền đã được duyệt** của loại đó, nhưng phải mang thuộc tính tenant, owner, visibility, classification và trạng thái tin cậy từ thời điểm khởi tạo. Loại/hành động mới không có quy tắc `Permit` phải bị từ chối; thuộc tính bắt buộc bị thiếu hoặc PIP lỗi phải bị từ chối an toàn khi thực thi. PEP ở server, chính sách rõ ràng, truy vấn dữ liệu giới hạn đúng phạm vi, kiểm thử âm tính và audit là những cơ chế giúp nguyên tắc này tiếp tục đúng khi ứng dụng mở rộng.
