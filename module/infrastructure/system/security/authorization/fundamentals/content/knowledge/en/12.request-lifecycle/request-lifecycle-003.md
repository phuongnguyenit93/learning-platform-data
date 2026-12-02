# Xác định resource trong request lifecycle: Quyết định quyền trên đúng đối tượng

Một yêu cầu API thường chứa đường dẫn như `GET /api/reports/R42`. Tuy nhiên, chuỗi `R42` trong URL chỉ là **một định danh do client đưa ra**. Trước khi cấp quyền, server phải xác định `R42` thực sự biểu diễn đối tượng nào, thuộc tenant nào, có chủ sở hữu và trạng thái gì, và hành động đang yêu cầu tác động đến đối tượng đó ra sao.

Trong chu trình xử lý request (**request lifecycle**), bước **xác định resource** biến định danh/đường dẫn đầu vào thành **ngữ cảnh tài nguyên có nguồn gốc đáng tin cậy** cho quyết định cấp quyền. Nếu làm sai bước này, một policy RBAC/ABAC được viết đúng vẫn có thể bị vượt qua bằng cách thay ID, nhầm tenant hoặc kiểm tra một đối tượng rồi thao tác trên đối tượng khác.

Bài học thuộc chương **Request lifecycle** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Chúng ta kết hợp subject, action, resource, context với RBAC, ABAC, quyền cấp đối tượng và tenant, nhấn mạnh thực thi ở server, kiểm toán và kiểm thử những lỗ hổng như IDOR/BOLA.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **resource identifier** (định danh được yêu cầu) với **resolved resource** (đối tượng và metadata được server xác minh).
2. Xác định resource cho các yêu cầu đọc, sửa, xóa, tạo mới, truy vấn tập hợp, truy cập lồng nhau và thao tác hàng loạt.
3. Lấy `tenantId`, `ownerId`, trạng thái, phân loại và version từ nguồn có thẩm quyền; không tin các trường phân quyền do client tự khai.
4. Thiết kế trình tự xác thực → ánh xạ action → giải quyết resource → đánh giá quyền → thực thi, có xử lý lỗi và hạn chế lộ sự tồn tại đối tượng.
5. Ngăn truy cập vượt tenant/đối tượng và lỗi **time-of-check to time-of-use (TOCTOU)**.
6. Kiểm thử API bằng cách thay ID, trộn tenant, thao tác resource lồng nhau và thay trạng thái giữa kiểm tra với thực thi.

## 2. Resource là gì, và tại sao ID chưa đủ?

**Resource** là đối tượng hoặc phạm vi nghiệp vụ mà policy bảo vệ. Trong API quản lý báo cáo, đó có thể là một báo cáo cụ thể, một tập báo cáo của tenant, một comment thuộc báo cáo, hoặc một tệp xuất dữ liệu.

| Khái niệm | Ví dụ | Ý nghĩa đối với authorization |
|---|---|---|
| Resource type | `report`, `comment`, `export` | Chọn tập policy phù hợp |
| Resource identifier | `R42` lấy từ path | Chỉ là khóa tra cứu, cần kiểm chứng |
| Canonical resource identity | `report:R42` trong tenant `alpha` | Xác định đối tượng thật để kiểm tra và audit |
| Resource attributes | `ownerId`, `tenantId`, `classification`, `status` | Dùng trong ABAC, ownership, tenant boundary |
| Resource relationship | `comment:C7` thuộc `report:R42` | Kiểm tra quyền theo cây quan hệ/đối tượng cha |
| Resource scope | Tập báo cáo được xem trong tenant `alpha` | Áp dụng cho list, search, aggregate và export |
| Resource version | `version=18` | Phát hiện thay đổi sau khi quyết định quyền |

Ví dụ request:

```http
PATCH /api/reports/R42
Authorization: Bearer <access-token>
Content-Type: application/json

{"title":"Tình hình Q4","tenantId":"beta","ownerId":"u-admin"}
```

Server có thể lấy `R42` làm ứng viên để truy vấn. Nhưng `tenantId=beta` và `ownerId=u-admin` trong body là dữ liệu **không đáng tin** để kiểm tra quyền; nếu client được chọn chủ sở hữu hoặc tenant theo ý mình, nó có thể thao túng quyết định.

Đối tượng thật có thể là:

```json
{
  "id": "R42",
  "type": "report",
  "tenantId": "alpha",
  "ownerId": "u-17",
  "classification": "restricted",
  "status": "draft",
  "version": 18
}
```

Các trường trên phải được lấy từ database/resource service hoặc PIP (Policy Information Point) có thẩm quyền. Từ đó, PDP (Policy Decision Point) mới có dữ kiện để đánh giá: subject có thuộc `alpha` không, có quyền `report:update` không, có phải owner không, và tài liệu có được sửa khi ở trạng thái `draft` không?

## 3. Vị trí của bước xác định resource trong chu trình request

Luồng điển hình của API đọc hoặc sửa một resource đã tồn tại:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant S as Session / Identity
    participant R as Resource repository / PIP
    participant D as PDP
    participant DB as Storage

    C->>E: PATCH /reports/R42
    E->>S: Xác minh token/session, lấy subject và tenant hiện hoạt
    S-->>E: Verified identity
    E->>E: Ánh xạ route thành report:update, kiểm tra ID
    E->>R: Resolve report:R42 trong phạm vi tenant tin cậy
    R->>DB: Tra metadata/tình trạng resource
    DB-->>R: Record hoặc NotFound
    R-->>E: Resource attributes đã xác minh
    E->>D: Authorize(subject, report:update, resource, context)
    D-->>E: Permit / Deny / Indeterminate
    alt Permit
        E->>DB: Ghi có điều kiện tenant, status và version
        DB-->>E: Kết quả thực thi
        E-->>C: Phản hồi được phép
    else Deny / lỗi / resource không hợp lệ
        E-->>C: Từ chối, không thực hiện nghiệp vụ
    end
```

**PEP (Policy Enforcement Point)** đặt ở API/server là nơi chặn hành động; **PDP** quyết định cấp quyền; **PIP** có thể cung cấp role, membership và metadata resource; **PAP (Policy Administration Point)** quản lý các policy được PDP sử dụng. Tùy kiến trúc, PDP có thể trực tiếp gọi PIP để tải resource thay vì PEP tải trước. Điểm bắt buộc là **thông tin cấp quyền có nguồn tin cậy và được kiểm tra trước khi thực thi**.

### Thứ tự không phải lúc nào cũng giống hệt

- **Xác thực chủ thể** thường diễn ra trước khi đọc resource; request vô danh không cần được phép dò sự tồn tại tài liệu nhạy cảm.
- **Kiểm tra quyền thô** như “token có thể gọi `report:update` không?” có thể thực hiện trước khi tải đối tượng để giảm tải.
- **Kiểm tra quyền cấp đối tượng** cần tài nguyên đã giải quyết, bao gồm tenant, owner, classification và trạng thái.
- **Thực thi/ghi** cần bảo vệ điều kiện tại thời điểm sử dụng, không mặc nhiên coi metadata đã tải là bất biến.

Đã xác thực thành công là điều kiện của danh tính, không phải chứng minh quyền trên `R42`.

## 4. Ánh xạ request thành action và loại resource

Trước khi tìm bản ghi, server cần biết request thực sự muốn thao tác **loại resource nào** và **hành động nghiệp vụ nào**. Không nên suy quyền chỉ từ HTTP method; nhiều hành động dùng cùng `POST` nhưng rủi ro khác nhau.

| Request | Action do server xác định | Resource/target cần xác định |
|---|---|---|
| `GET /reports/R42` | `report:read` | Báo cáo `R42` hiện có |
| `PATCH /reports/R42` | `report:update` | Báo cáo `R42` hiện có |
| `DELETE /reports/R42` | `report:delete` | Báo cáo `R42` hiện có |
| `POST /reports` | `report:create` | Collection báo cáo trong tenant đích đã xác minh |
| `GET /reports` | `report:list` | Tập báo cáo được phép thấy trong tenant |
| `POST /reports/R42/approve` | `report:approve` | Báo cáo `R42` và trạng thái phê duyệt |
| `GET /reports/R42/comments/C7` | `comment:read` | Comment `C7`, quan hệ với report `R42` |
| `POST /reports/R42/comments` | `comment:create` | Báo cáo `R42` là resource cha/đích tạo |
| `POST /reports/export` | `report:export` | Tập bản ghi và từng trường được phép xuất |
| `POST /reports/bulk-delete` | `report:delete` trên từng bản ghi | Từng ID trong batch, không chỉ collection |

**Action** phải được định nghĩa tại handler/route hoặc policy registry được kiểm soát. Không nhận `action` do client tự khai như `{"action":"report:read"}` để bỏ qua chức năng đang thực thi `approve`.

### Một request có thể có nhiều resource liên quan

Ví dụ `POST /reports/R42/comments` tạo comment mới. Comment **chưa có ID** nên resource cần kiểm tra lúc này là **report cha `R42`** và khả năng `comment:create` trong phạm vi nó. Sau khi tạo, comment mới cần mang `reportId` và `tenantId` từ nguồn đã xác minh. Nếu ứng dụng có chính sách “không cho comment vào report đã khóa”, cần kiểm tra `report.status` trước lúc ghi.

Với `POST /reports`, policy cho **tập report trong tenant A** quyết định được phép tạo hay không. Chính sách cho việc đọc/sửa report mới sau khi tạo là các quyết định khác, dựa trên metadata của report thực tế.

## 5. Giải quyết ID từ nguồn tin cậy và giữ đúng tenant

Khi nhận `reportId` từ URL, server nên thực hiện một chuỗi kiểm tra:

1. **Validate dạng ID:** giới hạn độ dài và định dạng ID, loại bỏ giá trị không hợp lệ trước khi truy vấn. Nếu ID là UUID, ULID hay slug, dùng parser phù hợp; không tùy tiện chuyển giữa các dạng khi chưa có quy tắc.
2. **Xác định tenant hiện hoạt:** lấy từ phiên đã xác thực và xác minh membership. Không tin tenant trong header/path chỉ vì client gửi.
3. **Truy vấn resource thật:** dùng repository/PIP có thẩm quyền để lấy metadata; ràng buộc theo tenant khi thích hợp.
4. **Xác minh identity của đối tượng:** ID tìm được phải đúng type, parent và tenant như yêu cầu; kiểm tra các alias/canonical ID nếu hệ thống có cơ chế định danh thay thế.
5. **Đánh giá quyền trên record thật:** role, owner, ACL, classification, status, context được kết hợp tại PDP.
6. **Thực thi cùng resource đã kiểm tra:** tránh bỏ qua tenant/ID hoặc dùng một ID khác trong câu truy vấn cuối cùng.

### Ví dụ: truy vấn có ràng buộc tenant

```sql
SELECT id, tenant_id, owner_id, classification, status, version
FROM reports
WHERE id = :reportId
  AND tenant_id = :verifiedActiveTenantId;
```

Trong mô hình này, một ID của tenant B thường trả “không tìm thấy” khi đang ở tenant A. Truy vấn phải dùng **tham số bind**, không ghép chuỗi SQL từ path. Kiểm tra membership/role vẫn cần thực hiện: tìm thấy report cùng tenant chưa chứng minh user có quyền đọc/sửa report đó.

Nếu database lưu ID chỉ duy nhất **trong từng tenant**, khóa định danh thực có thể là cặp `(tenantId, reportId)`. Cần dùng đủ cả hai thành phần trong truy vấn và cache; nếu chỉ cache theo `reportId`, ID trùng giữa các tenant có thể dẫn đến quyết định hoặc dữ liệu nhầm.

### Hai cách xử lý resource không tồn tại và không được phép

- **Tenant-scoped lookup:** truy vấn theo tenant đã xác minh ngay từ đầu; đối tượng tenant khác và ID không tồn tại đều có thể trả `404`, giúp hạn chế lộ sự tồn tại đối tượng ngoài phạm vi.
- **Lookup metadata nội bộ trước, rồi PDP quyết định:** trong một số kiến trúc PDP cần dữ kiện để đánh giá toàn bộ; phải bảo đảm metadata này không được tiết lộ cho client trước khi có quyền.

Mã `403` hoặc `404` là lựa chọn theo hợp đồng API, được áp dụng nhất quán để giảm khả năng dò ID. Không được trả tên owner, tenant hay classification của tài nguyên trái quyền trong thông báo lỗi.

## 6. Ví dụ TypeScript: resolve resource trước khi authorize

Ví dụ sau xây dựng resource descriptor từ database và session đã xác minh. Nó tập trung vào *bước xác định resource*; policy minh họa nhằm cho thấy dữ liệu được dùng đúng cách. Trong ứng dụng thật, PIP/repository phải validate schema JSON ở runtime, timeout và xử lý lỗi rõ ràng.

```ts
type Action = "report:read" | "report:update";
type Role = "viewer" | "editor";

type VerifiedSubject = {
  id: string;
  active: boolean;
  activeTenantId: string;     // từ session đã xác minh
  memberTenantIds: string[];  // từ membership service
  rolesByTenant: Record<string, Role[]>;
  clearance: "standard" | "restricted";
};

type Report = {
  id: string;
  tenantId: string; // từ DB, không từ request body
  ownerId: string;
  classification: "public" | "restricted";
  status: "draft" | "locked";
  version: number;
};

type Resolution =
  | { kind: "found"; resource: Report }
  | { kind: "not_found" }
  | { kind: "invalid_id" }
  | { kind: "unavailable" };

interface ReportRepository {
  findInTenant(reportId: string, tenantId: string): Promise<Report | null>;
}

const REPORT_ID = /^R[0-9]{1,12}$/; // định dạng ví dụ của ứng dụng

async function resolveReport(
  candidateId: string,
  tenantId: string,
  repo: ReportRepository,
): Promise<Resolution> {
  if (!REPORT_ID.test(candidateId)) return { kind: "invalid_id" };

  try {
    const report = await repo.findInTenant(candidateId, tenantId);
    if (!report) return { kind: "not_found" };

    // Defense in depth: xác minh chính kết quả của repository.
    if (report.id !== candidateId || report.tenantId !== tenantId)
      return { kind: "unavailable" };

    const validMetadata =
      typeof report.ownerId === "string" && report.ownerId.length > 0 &&
      ["public", "restricted"].includes(report.classification) &&
      ["draft", "locked"].includes(report.status) &&
      Number.isSafeInteger(report.version) && report.version >= 0;
    if (!validMetadata) return { kind: "unavailable" };
    return { kind: "found", resource: report };
  } catch {
    // Lỗi truy vấn/kiểm chứng không được biến thành resource công khai.
    return { kind: "unavailable" };
  }
}

type Decision = { effect: "Permit" | "Deny"; reason: string };

function decide(
  subject: VerifiedSubject,
  action: Action,
  resource: Report,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });
  if (!subject.active || !subject.memberTenantIds.includes(subject.activeTenantId))
    return deny("inactive_or_not_member");
  if (resource.tenantId !== subject.activeTenantId)
    return deny("cross_tenant");

  const roles = subject.rolesByTenant[subject.activeTenantId];
  if (!Array.isArray(roles)) return deny("missing_roles");
  if (resource.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("insufficient_clearance");

  if (action === "report:read") {
    const hasRole = roles.includes("viewer") || roles.includes("editor");
    return hasRole ? { effect: "Permit", reason: "can_read" } : deny("no_grant");
  }

  if (resource.status !== "draft") return deny("resource_locked");
  const canUpdate = roles.includes("editor") && resource.ownerId === subject.id;
  return canUpdate
    ? { effect: "Permit", reason: "can_update" }
    : deny("not_owner_editor");
}
```

`resolveReport` không cho phép một ID từ URL tự quyết định `tenantId` hay owner. Cả trường hợp repository lỗi và metadata không hợp lệ đều làm PEP **không thể tiếp tục bằng một quyết định cho phép**. Trong hệ thống policy engine đầy đủ, lỗi này có thể biểu diễn là `Indeterminate`; PEP phải từ chối theo nguyên tắc fail closed.

### Handler minh họa liên kết đúng resource đã kiểm tra

```ts
// Pseudocode tích hợp API: các helper phụ thuộc framework và database cụ thể.
async function patchReport(req: HttpRequest, repo: ReportRepository) {
  const subject: VerifiedSubject = await requireVerifiedSubject(req);
  const candidateId = req.params.reportId;

  const resolved = await resolveReport(
    candidateId, subject.activeTenantId, repo,
  );
  if (resolved.kind === "invalid_id") return badRequestResponse();
  if (resolved.kind === "not_found") return notFoundResponse();
  if (resolved.kind !== "found") return serviceUnavailableResponse();

  const resource = resolved.resource;
  const decision = decide(subject, "report:update", resource);
  await auditAuthzDecision({
    subjectId: subject.id,
    action: "report:update",
    resourceId: resource.id,
    tenantId: resource.tenantId,
    decision,
  });
  if (decision.effect !== "Permit") return forbiddenResponse();

  // Chỉ title là trường client được sửa trong ví dụ.
  const title = validateTitle(req.body.title);
  const result = await updateDraftReportConditionally({
    reportId: resource.id,
    tenantId: resource.tenantId,
    ownerId: subject.id,
    expectedVersion: resource.version,
    title,
  });
  return result ? okResponse(result) : conflictOrNotFoundResponse();
}
```

`HttpRequest`, các hàm response, audit và database trong handler là giao diện minh họa. Quyền `report:update` phải do route chọn; `req.body.tenantId` hoặc `req.body.ownerId` không được dùng để cấp quyền hay chuyển chủ/tenant. Cần thêm kiểm tra quyền đối với mọi đường nghiệp vụ thực tế, không chỉ một handler này.

## 7. Bảo vệ liên kết giữa resource đã kiểm tra và hành động thực thi

Một sai lầm nguy hiểm là **kiểm tra trên resource A nhưng ghi lên resource B**:

```ts
// Sai: kiểm tra report từ path nhưng cập nhật report do body chọn.
const checked = await loadReport(req.params.reportId);
if (canUpdate(user, checked)) {
  await db.updateReport(req.body.reportId, req.body); // ID có thể đã đổi!
}
```

Để tránh, truy vấn ghi phải dùng **ID và tenant của resource đã resolve**; hạn chế body bằng allowlist. Chỉ dùng request body để cung cấp trường nghiệp vụ thực sự cho phép sửa.

### Kiểm tra lại khi ghi để chống TOCTOU

Nếu report còn `draft` ở thời điểm PDP đánh giá nhưng bị khóa ngay trước khi ghi, quyết định cũ đã lỗi thời:

```text
T1: Resolve report R42, tenant A, version 18, status draft.
T2: PDP trả Permit report:update.
T3: Một request khác khóa report, version tăng thành 19.
T4: Request đầu cố cập nhật dựa trên version 18.
```

Có thể dùng optimistic locking/conditional update:

```sql
UPDATE reports
SET title = :validatedTitle, version = version + 1
WHERE id = :resolvedReportId
  AND tenant_id = :resolvedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :resolvedVersion;
```

Nếu số dòng bị ảnh hưởng bằng `0`, thao tác **không thành công** và phải trả lỗi phù hợp/đánh giá lại. Với policy phụ thuộc dữ liệu từ dịch vụ quyền khác, cần chiến lược nhất quán/kiểm tra lại thích hợp; câu SQL này chỉ bảo vệ những ràng buộc nằm trong bảng dữ liệu được ghi, không bảo đảm mọi hệ thống phân tán đồng bộ tuyệt đối.

## 8. Xác định resource trong những API phức tạp

### 8.1. Resource lồng nhau

Request `GET /tenants/alpha/reports/R42/comments/C7` mang **ba ứng viên định danh**: tenant, report và comment. Chỉ kiểm tra quyền `comment:read` trên `C7` mà không chứng minh comment thuộc `R42` và cả hai thuộc tenant hợp lệ sẽ mở lỗ hổng truy cập.

Truy vấn nên gắn toàn bộ quan hệ:

```sql
SELECT c.id, c.report_id, c.tenant_id, c.author_id,
       r.id AS parent_id, r.tenant_id AS report_tenant_id
FROM comments c
JOIN reports r ON r.id = c.report_id AND r.tenant_id = c.tenant_id
WHERE c.id = :commentId
  AND r.id = :reportId
  AND c.tenant_id = :verifiedTenantId;
```

Nếu `C7` tồn tại nhưng nằm dưới `R99`, request gắn nó dưới `R42` phải bị chặn. Không tin path `/tenants/alpha` như bằng chứng membership trong `alpha`; tenant hiện hoạt và quan hệ thành viên phải được xác minh từ identity/membership service.

### 8.2. Tạo mới: resource đích là collection hoặc parent

Khi `POST /reports`, chưa có report ID để tra. Server xác định **tenant/collection đích** từ session, rồi kiểm tra `report:create` trên phạm vi đó; nếu cho phép, khởi tạo `tenantId`, `ownerId` và `visibility` theo chính sách. Client có thể nhập title/nội dung nhưng không tự chọn thuộc tính phân quyền nhạy cảm.

Nếu tạo comment dưới `/reports/R42/comments`, resource đích để đánh giá `comment:create` là **report cha** và ngữ cảnh hiện hành. Sau khi tạo, comment phải tham chiếu đúng report đã kiểm tra và cùng tenant. Với request tạo tài nguyên có quan hệ, cần kiểm tra cả quyền trên parent và các liên kết đầu vào mà client chỉ định.

### 8.3. List, search và export: resource là tập hợp có phạm vi

Với `GET /reports`, không có một `reportId` duy nhất. Phải xác định tập báo cáo mà subject được phép nhìn thấy rồi **đưa ranh giới vào truy vấn**:

```sql
SELECT id, title, status
FROM reports
WHERE tenant_id = :verifiedTenantId
  AND (
    owner_id = :verifiedSubjectId
    OR visibility = 'tenant'
  )
ORDER BY created_at DESC
LIMIT :limit OFFSET :offset;
```

Đây là ví dụ nếu policy cấp quyền đọc cho owner hoặc tài liệu chia sẻ trong tenant. Vẫn phải kiểm tra role/scope và các điều kiện ABAC (như clearance với dữ liệu `restricted`); thêm các điều kiện đó vào query hoặc lọc bằng cơ chế đúng trước khi trả response. Quy tắc tương tự phải áp dụng cho `count`, pagination, search, thống kê, export và cache kết quả. Không đọc toàn bộ dữ liệu rồi chỉ ẩn ở frontend.

### 8.4. Batch, GraphQL và tác vụ nền

- **Bulk update/delete:** client gửi nhiều ID. Server phải resolve và quyết định quyền cho **từng đối tượng**, hoặc dùng một chính sách tập hợp đã chứng minh bao phủ từng bản ghi. Chọn rõ cơ chế all-or-nothing hay partial success; một mục ngoài tenant không được sửa chỉ vì 9 mục còn lại hợp lệ.
- **GraphQL:** resolver cấp trường/danh sách có thể truy cập một đối tượng không đi qua REST handler. Mỗi resolver cần nhận diện resource và áp dụng quy tắc phù hợp, tránh chỉ cấp quyền ở root query.
- **Background job:** resource được chỉ định lúc tạo job có thể đổi owner/tenant/trạng thái trước lúc worker chạy. Worker cần dùng danh tính, phạm vi ủy quyền và cách đánh giá lại phù hợp thời điểm thực thi, không mặc nhiên sử dụng quyền đã hết hiệu lực.
- **Alias/slug/redirect:** nếu tài nguyên có nhiều tên (slug cũ, short ID, ID ngoài hệ thống), resolve về một **canonical ID** ở server trước quyết định và audit. Mọi alias phải dẫn tới cùng đối tượng và tenant; không để alias vượt kiểm tra.

## 9. Những lỗi bảo mật thường bắt nguồn từ bước xác định resource

| Lỗi | Mẫu gây lỗi | Cách phòng ngừa |
|---|---|---|
| **IDOR/BOLA** | Đổi `R42` thành `R43` để xem báo cáo của người khác | Resolve record thật, check owner/ACL/tenant trên từng ID |
| **Vượt tenant** | Dùng role `editor` tenant A để sửa resource tenant B | Xác minh membership + `resource.tenantId` |
| **Mass assignment** | Gửi `{"ownerId":"me","tenantId":"A"}` để giành quyền | Allowlist trường được sửa, metadata quyền lấy từ server |
| **Parent-child mismatch** | Dùng comment `C7` dưới report khác trong path | Join/check `comment.reportId` với parent thực |
| **Nhầm type** | Cùng ID nhưng route report truy ra dataset | Resource type là một phần của identity/policy key |
| **Cache nhầm khóa** | Cache decision theo `resourceId` mà thiếu tenant/action | Khóa theo subject, action, resource, tenant, version và thuộc tính liên quan |
| **Lỗi tồn tại/không tồn tại** | `403` tiết lộ owner/tenant của ID người khác | 403/404 nhất quán, không tiết lộ metadata |
| **TOCTOU** | Check `draft`, ghi sau khi bị `locked` | Conditional update/transaction và version |
| **Đường truy cập phụ** | Export hoặc job nền bỏ qua resolve resource | Bảo vệ toàn bộ đường truy cập server |

**ID khó đoán không phải là cơ chế cấp quyền**. UUID/ULID giảm khả năng đoán ID, nhưng người dùng vẫn có thể nhận được URL của người khác qua log, email hoặc liên kết; API phải xác minh quyền với ID bất kỳ được yêu cầu.

## 10. Ma trận kiểm thử xác định resource

Để kiểm thử, chuẩn bị hai tenant `alpha` và `beta`. Alice là `editor` của `alpha`, có quyền sửa báo cáo do mình sở hữu. `R42` do Alice sở hữu thuộc `alpha`, `draft`, `public`; `R43` thuộc `beta`; `R44` thuộc `alpha` nhưng do Bob sở hữu. Cài các ca sau:

| Ca | Request / điều kiện | Kỳ vọng |
|---|---|---|
| R01 | Alice sửa `R42` với ID hợp lệ, version còn đúng | `Permit` và chỉ `R42` thay đổi |
| R02 | Alice sửa `R43` của tenant `beta` | Từ chối/`404`; không thay đổi `R43` |
| R03 | Alice sửa `R44` cùng tenant nhưng khác owner | `Deny`; không ghi |
| R04 | ID không đúng định dạng | `400` hoặc lỗi đầu vào đã quy định; không lookup |
| R05 | ID đúng định dạng nhưng không tồn tại | `404`; không tạo mới ngầm |
| R06 | Body gửi `ownerId`/`tenantId` trái với DB | Không thay đổi metadata quyền; không nâng quyền |
| R07 | `resource.tenantId` từ PIP thiếu/không hợp lệ | Chặn an toàn, không coi như tenant nào cũng được |
| R08 | Resource bị đổi `draft` → `locked` giữa kiểm tra và ghi | Không ghi; trả conflict/lỗi phù hợp |
| R09 | Path comment `C7` gắn với report không phải cha | Từ chối; không lộ nội dung comment |
| R10 | Hai tenant có ID báo cáo cục bộ trùng nhau | Không trộn dữ liệu/cache quyết định giữa tenant |
| R11 | `GET /reports` có report private và cross-tenant | Chỉ trả bản ghi/trường trong phạm vi quyền |
| R12 | Batch gồm 2 ID hợp lệ và 1 ID ngoài tenant | Không thao tác ID trái quyền |
| R13 | Route mới hoặc resolver khác truy cập report | Vẫn đi qua PEP và resolve đúng resource |
| R14 | Repository/PIP timeout | Không có `Permit` tự động, không trả metadata nhạy cảm |

Ngoài mã phản hồi, kiểm tra **database trước/sau**, phiên bản bản ghi, response body, event queue và audit. Test có một trường hợp `Permit` hợp lệ để tránh “đạt” chỉ vì hệ thống luôn từ chối.

Ví dụ unit test cho `resolveReport` (Jest/Vitest; helper nhỏ ở đây có thể sử dụng với hàm `resolveReport` mục 6):

```ts
const goodReport: Report = {
  id: "R42", tenantId: "alpha", ownerId: "alice",
  classification: "public", status: "draft", version: 18,
};
const repo: ReportRepository = {
  findInTenant: async (id, tenant) =>
    id === "R42" && tenant === "alpha" ? goodReport : null,
};

expect((await resolveReport("R42", "alpha", repo)).kind).toBe("found");
expect((await resolveReport("R42", "beta", repo)).kind).toBe("not_found");
expect((await resolveReport("invalid-id", "alpha", repo)).kind).toBe("invalid_id");

const brokenRepo: ReportRepository = {
  findInTenant: async () => ({ ...goodReport, tenantId: "beta" }),
};
expect((await resolveReport("R42", "alpha", brokenRepo)).kind)
  .toBe("unavailable");
```

Đây chỉ là test đơn vị của lớp giải quyết resource. Integration test phải xác nhận repository query đúng tenant, handler **dùng chính ID vừa resolve**, PDP áp dụng owner/role/ABAC và transaction không sửa resource đã đổi trạng thái.

## 11. Kiểm toán và vận hành

Bản ghi audit quyết định quyền nên chứa:

- `requestId`, thời điểm, subject ID đã xác minh, active tenant, action.
- Resource type và **canonical resource ID**; parent ID nếu có, tránh nhầm với ID client tự nhập.
- Mã quyết định (`Permit`/`Deny`/`Indeterminate`), reason code, policy version.
- Metadata tối thiểu phục vụ điều tra như resource version và nguồn attribute khi cần.
- Kết quả thực thi thực tế (đọc/ghi thành công, không tìm thấy, version conflict), tách khỏi kết quả cấp quyền.

Không log token, toàn bộ tài liệu, dữ liệu nhạy cảm hoặc trường chưa được phép đọc. Nếu resource không được tìm thấy, không tự ghi giả metadata owner/tenant. Với API nhạy cảm, cần đối chiếu log PEP/PDP với database và dấu vết nghiệp vụ thông qua correlation ID.

Theo dõi các mẫu bất thường như nhiều lần thử ID ngoài tenant, tỷ lệ `not_found` cao, ID format lỗi, parent-child mismatch, quyết định thiếu attribute và version conflict. Đây là tín hiệu hữu ích cho phát hiện dò ID, lỗi tích hợp hoặc ranh giới quyền chưa nhất quán.

## 12. Bài tập tình huống

Một ứng dụng có hai tenant `north` và `south`. Mai là `editor` trong `north`, sở hữu report `R100`. Report này ở trạng thái `draft`. `R200` thuộc `south`, và comment `C9` thuộc report `R200`. Mai gửi:

1. `PATCH /reports/R100` với body gồm `{"title":"Q4","ownerId":"mai","tenantId":"south"}`.
2. `PATCH /reports/R200`, dù path chứa ID hợp lệ.
3. `GET /reports/R100/comments/C9`, dù comment tồn tại.
4. `POST /reports` với tenant đích trong JSON là `south`.
5. `PATCH /reports/R100` sau khi report vừa bị chuyển sang `locked`.

**Câu hỏi:** Resource nào phải được xác định ở mỗi yêu cầu? Thuộc tính nào cần lấy từ nguồn tin cậy? Phải chặn trường hợp nào trước PDP hoặc tại PDP? Làm sao bảo đảm request (5) không ghi dựa trên dữ liệu cũ?

**Gợi ý:** Với (1), server dùng `R100` thực, chỉ sửa trường hợp lệ; không nhận owner/tenant trong body. (2) bị chặn bởi tenant boundary. (3) phải chứng minh quan hệ `C9.reportId = R100`, nên không được trả comment của `R200`. (4) kiểm tra `report:create` trong tenant đã được xác minh; client không tự chuyển tenant. (5) phải kiểm tra trạng thái/version trong cùng thao tác ghi có điều kiện hoặc cơ chế nhất quán tương đương.

## 13. Ghi nhớ

**Xác định resource** là bước chuyển từ **ID và đường dẫn do client đưa ra** thành **đối tượng, phạm vi và thuộc tính thật đã được server xác minh**. Resource cần có type, canonical ID, tenant, owner, trạng thái, quan hệ cha/con và phiên bản khi liên quan tới policy. Với thao tác tạo mới, resource để cấp quyền thường là collection hoặc parent; với list, export và batch, phải kiểm tra cả tập hoặc từng đối tượng. PEP/PDP áp dụng chính sách trên đúng subject, action, resource và context, sau đó lớp dữ liệu giữ nguyên ranh giới ấy khi thực thi. Điều này ngăn truy cập vượt đối tượng, vượt tenant và các sai lệch giữa lúc kiểm tra quyền với lúc dùng quyền.
