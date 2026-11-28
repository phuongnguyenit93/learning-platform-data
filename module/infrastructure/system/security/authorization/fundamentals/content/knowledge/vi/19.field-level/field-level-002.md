# Read field permission: Quyền đọc đến từng trường dữ liệu

Một người dùng có quyền xem **bản ghi khách hàng** không đồng nghĩa được xem **mọi trường** của bản ghi đó. Nhân viên chăm sóc khách hàng có thể cần tên và số điện thoại để liên hệ, nhưng không cần số giấy tờ định danh, đánh giá rủi ro nội bộ hay thông tin lương. Nếu API trả nguyên bản ghi sau khi kiểm tra `customer:read`, người dùng có thể nhận dữ liệu nhạy cảm mà chính sách chưa từng cấp quyền.

**Read field permission** (quyền đọc trường dữ liệu) xác định **chủ thể nào, trong hành động và ngữ cảnh nào, được phép nhận giá trị của trường nào trên một đối tượng cụ thể**. Đây là một lớp bảo vệ bổ sung cho object-level authorization: kiểm tra có được truy cập **đối tượng** trước, sau đó quyết định được tiết lộ **trường** nào. Quyền đọc trường phải được thực thi tại **server**, không chỉ ẩn cột trên giao diện.

Bài thuộc chương **Field-level** trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, học phân quyền theo **subject – action – resource – context**, phân biệt xác thực và cấp quyền, thực hành RBAC/ABAC, quyền cấp đối tượng và tenant, quản lý chính sách, thực thi tại server, kiểm toán và kiểm thử lỗ hổng truy cập. Trọng tâm bài là **đọc dữ liệu**; quyền sửa trường là một hành động riêng và không được suy ra từ quyền đọc.

## 1. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Phân biệt **quyền đọc bản ghi** với **quyền đọc một trường cụ thể**, và tách hai quyền này khỏi quyền sửa/xuất dữ liệu.
2. Thiết kế ma trận field permission dựa trên role, quan hệ với đối tượng, tenant, phân loại dữ liệu và session context.
3. Chọn cách phản hồi **ẩn trường, từ chối yêu cầu hoặc che một phần giá trị** phù hợp hợp đồng API.
4. Viết **allowlist/projection** tại server để không phát tán trường nhạy cảm qua REST, GraphQL, danh sách, export hoặc API lồng nhau.
5. Xử lý dữ liệu dẫn xuất, mối quan hệ giữa các đối tượng, cache, tìm kiếm, sắp xếp và side channel có thể lộ trường bị cấm.
6. Xây dựng kiểm thử âm tính, audit và quy trình thay đổi schema/policy nhằm phát hiện và ngăn broken object property level authorization.

## 2. Định nghĩa chính xác “quyền đọc trường”

Giả sử cơ sở dữ liệu lưu đối tượng khách hàng:

```json
{
  "id": "C42",
  "tenantId": "alpha",
  "ownerId": "u-sales-7",
  "displayName": "Nguyễn An",
  "email": "an@example.test",
  "phone": "0900000000",
  "nationalId": "000000000000",
  "creditLimit": 100000000,
  "internalRiskNote": "Cần kiểm tra bổ sung",
  "version": 8
}
```

Đây là **dữ liệu lưu trữ**, không phải JSON mà API được tự do trả. Một nhân viên có quyền `customer:read` có thể chỉ được xem:

```json
{
  "id": "C42",
  "displayName": "Nguyễn An",
  "email": "an@example.test"
}
```

Các trường `nationalId`, `creditLimit`, `internalRiskNote` không xuất hiện vì không đủ quyền. Bản ghi tồn tại, subject được phép đọc một phần, nhưng **không có quyền đối với từng field khác**.

| Cấp kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| **Function-level** | Có được gọi chức năng/API này không? | Có permission `customer:read` |
| **Object-level** | Có được đọc bản ghi C42 không? | C42 cùng tenant, thuộc nhóm được phân công |
| **Field-level** | Trong C42, những trường nào được tiết lộ? | Cho `displayName`, không cho `nationalId` |
| **Context-level** | Điều kiện hiện tại có đủ cho trường nhạy cảm không? | MFA gần đây, clearance, mục đích sử dụng |

Kết luận: **`customer:read` không phải `customer:read:*`**. Một role có quyền đọc khách hàng có thể chỉ được đọc nhóm trường cơ bản. Quyền trên một trường cũng không tạo quyền trên bản ghi khác, tài nguyên khác hoặc tenant khác.

### “Đọc field” không chỉ là nhìn thấy trên màn hình

Rò rỉ có thể xảy ra ở bất cứ nơi nào giá trị trường xuất hiện hoặc được suy ra: response JSON, GraphQL nested resolver, CSV/PDF, thông báo lỗi, cache, search index, log, webhook, subscription, analytics, dữ liệu tải trước (prefetch), count, filter hoặc thứ tự sắp xếp. Nếu người dùng không được đọc `creditLimit` mà API cho lọc `creditLimit > 1000000`, kết quả lọc cũng có thể làm lộ thông tin dù không hiển thị số cụ thể.

## 3. RBAC và ABAC cho quyền đọc từng field

RBAC có thể xác định nhóm trường được xem theo vai trò; ABAC bổ sung thuộc tính chủ thể, đối tượng và ngữ cảnh. Ví dụ quy tắc minh họa của hệ thống CRM:

| Trường | `viewer` | `sales` | `finance` | `compliance` |
|---|---|---|---|---|
| `id`, `displayName` | Có, nếu đủ quyền object | Có | Có | Có |
| `email`, `phone` | Không mặc định | Có nếu được phân công | Có nếu phục vụ nghiệp vụ đã duyệt | Có theo policy |
| `creditLimit` | Không | Không | Có nếu đúng tenant và nhiệm vụ | Có nếu policy riêng cấp |
| `nationalId` | Không | Không | Không mặc định | Có điều kiện clearance/MFA/mục đích |
| `internalRiskNote` | Không | Không | Không | Có theo chính sách phân loại và quyền nghiệp vụ |

Đây là **ma trận giả định để học**, không phải chuẩn phân quyền cho mọi ngành. Quyền thực tế phụ thuộc vào tổ chức và yêu cầu pháp lý. Khi role cho phép một trường, các điều kiện khác vẫn phải đúng:

```text
Permit read(customer.email) khi:
  session/identity của subject hợp lệ
  AND subject có quyền đọc customer này
  AND customer.tenantId == verifiedActiveTenantId
  AND subject có role sales/compliance theo policy trong tenant
  AND quan hệ phân công đối với customer thỏa (nếu cần)
  AND không có policy Deny ưu tiên hay lỗi attribute bắt buộc
```

Riêng field `nationalId` có thể đòi role `compliance`, clearance, lý do nghiệp vụ được phê duyệt và bằng chứng MFA đủ mới. **MFA không thay thế permission.** Một `viewer` vừa hoàn tất MFA vẫn không tự có quyền đọc trường đó.

### Mô hình quyết định theo ngũ bộ

Ở mức field, biểu diễn một yêu cầu như:

```text
subject  = user Alice với role, tenant membership, clearance
action   = customer:read_field
resource = customer C42 (canonical ID, tenant, owner, phân loại)
field    = nationalId (tên chuẩn và phân loại field)
context  = active tenant, session assurance, purpose, policy version
```

Về mặt mô hình, có thể coi `field` là một thuộc tính của resource hoặc **sub-resource**. Cách mô tả nào cũng được nếu thực thi nhất quán. Chính sách cần xét **đúng field trên đúng object**: được đọc `email` của C42 không đồng nghĩa được đọc `email` của C99 khi C99 không nằm trong scope.

## 4. Nguồn thuộc tính và ranh giới tin cậy

**PEP (Policy Enforcement Point)** tại server chặn việc tiết lộ dữ liệu; **PDP (Policy Decision Point)** đánh giá quyền; **PIP (Policy Information Point)** cung cấp thuộc tính tin cậy; **PAP (Policy Administration Point)** quản lý ma trận quyền, schema field và phiên bản policy.

| Thuộc tính | Nguồn được xem là có thẩm quyền | Không được dùng để tự cấp quyền |
|---|---|---|
| `subject.id`, session | Middleware/IdP đã xác minh token và phiên | `userId` trong body |
| Role, tenant membership, clearance | Entitlement/identity service đã xác minh | `X-Role: compliance` do client gửi |
| `customer.tenantId`, owner, team, status | Database/resource service hiện hành | `tenantId`, `ownerId` do client nhập |
| Field classification | Registry phân loại dữ liệu do server quản lý | Nhãn `public` do client tự đặt |
| MFA event, purpose/approval | Session/step-up service, workflow đã phê duyệt | `mfa=true` hoặc `purpose=auditing` chưa kiểm chứng |
| Clock/thời hạn | Server và dịch vụ thời gian phù hợp | Timestamp client gửi để vượt hạn |

Client **được chọn những field muốn lấy**, nhưng lựa chọn ấy chỉ là **yêu cầu**, không phải quyền. Ví dụ:

```http
GET /api/customers/C42?fields=id,displayName,nationalId
X-Role: compliance
```

Server phải parse tên field theo allowlist, kiểm tra quyền từ nguồn tin cậy và chỉ trả dữ liệu được phép. Header `X-Role` không tự bổ sung vai trò. Nếu PIP timeout hoặc không xác định được membership/tenant/classification bắt buộc, không được chuyển sang mặc định mở quyền.

## 5. Thiết kế schema và field permission catalog

Để tránh việc mỗi controller tự chọn một tập trường, nên khai báo danh mục trường có thể trả ra API:

| Metadata của field | Ví dụ | Mục đích |
|---|---|---|
| `fieldKey` | `customer.nationalId` | Định danh ổn định, độc lập tên cột database |
| `classification` | `sensitive-pii` | Quyết định clearance hoặc trường hợp sử dụng |
| `readPermission` / policy | `customer:read_national_id` | Phạm vi quyền nghiệp vụ |
| `allowedRoles` | `compliance` trong tenant | RBAC, không bỏ qua object-level |
| `contextRequirements` | MFA mới, purpose đã duyệt | ABAC và session assurance |
| `representation` | `omit` hoặc `masked` | Cách thể hiện khi thiếu quyền |
| `owner` / policy version | Nhóm dữ liệu và version | Rà soát thay đổi và audit |

**Không tự đưa tất cả cột database vào API.** Các cột như `passwordHash`, `apiKeySecret`, `resetToken` hoặc khóa nội bộ nên **không có mặt** trong public response model/registry, kể cả với người dùng có role `admin`. Field-level authorization không có nghĩa mọi bí mật đều có thể mở bằng role.

### Khi thêm field mới

Giả sử đội sản phẩm bổ sung `customer.bankAccount`. Nếu serializer dùng `{...customer}`, field mới có thể xuất hiện ngay trong mọi response. Cách an toàn là **deny by default đối với field mới**: chỉ trả khi field đã được thêm vào public field registry, được phân loại, cấp policy, kiểm thử và phê duyệt. Thay đổi schema lưu trữ **không tự cấp quyền đọc API**.

Các API khác phiên bản hoặc ứng dụng di động cũ có thể cần hợp đồng response nhất quán, nhưng không thể vì tương thích mà tự mở trường bí mật. Nếu một field bị hạ cấp từ công khai thành nhạy cảm, phải xem xét cache đã tạo, log, bản xuất và những client nhận dữ liệu từ trước.

## 6. Từ quyền trên object đến phép chiếu field an toàn

Luồng lý tưởng là **xác thực → nhận diện action → resolve object → quyết định quyền object → quyết định field → chiếu dữ liệu → phản hồi**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant I as PIP + resource store
    participant D as PDP
    C->>E: GET /customers/C42?fields=id,name,nationalId
    E->>E: Xác thực, action=customer:read
    E->>I: Resolve C42 theo tenant đã xác minh
    I-->>E: Metadata + record từ nguồn tin cậy
    E->>D: CanReadObject(subject, C42, context)?
    D-->>E: Permit / Deny / Indeterminate
    alt Không có Permit trên object
        E-->>C: Từ chối, không tiết lộ field
    else Permit trên object
        E->>D: CanReadField(subject, C42, từng field)?
        D-->>E: Tập field được phép / lỗi
        E->>E: Static allowlist + safe projection
        E-->>C: Chỉ các field được phép
    end
```

Chú ý ba điểm:

1. Quyền `customer:read` ở route là cần thiết nhưng **không đủ**; phải có kiểm tra object và field.
2. Phép chiếu dữ liệu phải xảy ra **trước khi kết quả được serialize hoặc gửi qua mạng**. Không trả tất cả trường rồi dựa vào frontend ẩn đi.
3. Bất cứ lỗi PDP/PIP nào làm không thể chứng minh quyền cho trường nhạy cảm đều phải **fail closed**; nếu thiếu điều kiện cần cho object, dừng toàn bộ response object.

### Chọn chỗ thực thi projection

- **Ở tầng truy vấn (query projection):** chỉ chọn cột server đã cho phép. Giảm số dữ liệu nhạy cảm vào bộ nhớ và log. Cần field policy trước khi xây câu truy vấn.
- **Ở tầng serializer có allowlist:** từ resource đã tải, chỉ dựng DTO theo tập trường hợp lệ. Dễ áp quy tắc từng trường nhưng dữ liệu nhạy cảm có thể đã vào bộ nhớ service.
- **Ở BFF/GraphQL resolver:** vẫn cần chính sách tập trung và kiểm tra server. BFF không thể tự tin rằng downstream trả dữ liệu đã được lọc nếu hợp đồng giữa hai service không xác nhận điều đó.

Có thể kết hợp các lớp, nhưng **không có lớp nào được “bỏ qua” vì nghĩ lớp khác đã xử lý**. Nếu database dùng row-level security, điều đó giúp giới hạn **hàng**, không tự hạn chế **cột** hoặc trường JSON lồng nhau.

## 7. Định nghĩa hành vi API khi field bị từ chối

Có ba cách trình bày kết quả phổ biến, mỗi cách cần hợp đồng rõ ràng:

| Cách | Ví dụ | Ưu điểm | Lưu ý |
|---|---|---|---|
| **Omit** (bỏ trường) | `{"id":"C42","displayName":"An"}` | Không gửi giá trị cấm | Client phân biệt trường không có với `null` |
| **Deny cả yêu cầu** | `403` hoặc mã lỗi thống nhất | Hợp khi client **chỉ định rõ** trường bắt buộc và phải nhận đủ | Không tiết lộ lý do chi tiết làm lộ tên/trạng thái field |
| **Mask/redact** | `"phone":"***123"` | Hữu ích khi nghiệp vụ được phép biết một phần | Masking cũng là **tiết lộ dữ liệu** và cần policy riêng |

Không coi `"nationalId": null` tương đương field bị ẩn: `null` có thể nghĩa là dữ liệu thật chưa được nhập; dùng `null` để che quyền có thể gây mơ hồ hoặc lộ trạng thái thông qua so sánh. Các giá trị như `"***"` hay bốn chữ số cuối **vẫn là thông tin**; chỉ được trả khi chính sách cấp quyền cho *dạng dữ liệu đã che*, không coi là giải pháp tự động an toàn.

Một hợp đồng REST có thể quy định: **mặc định trả tập field an toàn**, còn khi client chỉ định field không được phép thì từ chối chung; cách khác là trả giao của requested fields và allowed fields. Chọn một phương án và kiểm thử nhất quán; đừng để controller A omit, controller B trả raw data và controller C thay bằng `null` không kiểm soát.

## 8. Ví dụ TypeScript: Kiểm tra object và từng field trước khi trả DTO

Ví dụ dùng CRM đa tenant. Để minh họa rõ, endpoint chấp nhận một danh sách trường yêu cầu. Chính sách ở đây là **strict explicit selection**: nếu client yêu cầu bất cứ field không đủ quyền, server từ chối toàn bộ yêu cầu với lý do chung; nếu client không chọn field, chỉ trả tập mặc định an toàn. Không tiết lộ dữ liệu trường bị cấm trong response.

```ts
type Role = "viewer" | "sales" | "finance" | "compliance";

type Customer = {
  id: string;
  tenantId: string;  // DB, không lấy từ body
  ownerId: string;
  assignedSalesId: string;
  classification: "normal" | "restricted";
  displayName: string;
  email: string;
  phone: string;
  creditLimit: number;
  nationalId: string;
  internalRiskNote: string;
  version: number;
};

type Subject = {
  id: string;
  active: boolean;
  activeTenantId: string;
  memberTenants: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: "standard" | "restricted";
  mfaVerifiedAtMs?: number; // từ session đã xác minh
};

type ReadContext = { sessionValid: boolean; nowMs: number };

// Chỉ các field công khai qua API mới được khai báo tại đây.
const API_FIELDS = [
  "id", "displayName", "email", "phone",
  "creditLimit", "nationalId", "internalRiskNote",
] as const;
type ApiField = typeof API_FIELDS[number];
const DEFAULT_FIELDS: readonly ApiField[] = ["id", "displayName"];

type Result =
  | { kind: "ok"; data: Record<string, string | number> }
  | { kind: "rejected"; reason: string };

function isApiField(v: unknown): v is ApiField {
  return typeof v === "string" &&
    (API_FIELDS as readonly string[]).includes(v);
}

function resolveRequestedFields(input: unknown):
  | { valid: true; fields: ApiField[] }
  | { valid: false } {
  if (input === undefined) {
    return { valid: true, fields: [...DEFAULT_FIELDS] };
  }
  if (!Array.isArray(input) || input.length === 0 ||
      input.length > API_FIELDS.length || !input.every(isApiField)) {
    return { valid: false };
  }
  return { valid: true, fields: [...new Set(input)] };
}

function canReadObject(s: Subject, c: Customer, ctx: ReadContext): boolean {
  if (!ctx.sessionValid || !s.active) return false;
  if (!s.memberTenants.includes(s.activeTenantId)) return false;
  if (c.tenantId !== s.activeTenantId) return false;
  const roles = s.rolesByTenant[s.activeTenantId];
  if (!Array.isArray(roles) || roles.length === 0) return false;
  // Giả định nghiệp vụ: owner hoặc sales được phân công hoặc compliance.
  return c.ownerId === s.id ||
    c.assignedSalesId === s.id ||
    roles.includes("compliance");
}

function isRecentMfa(s: Subject, nowMs: number): boolean {
  const at = s.mfaVerifiedAtMs;
  return typeof at === "number" && Number.isFinite(at) &&
    Number.isFinite(nowMs) && at <= nowMs &&
    nowMs - at <= 5 * 60_000;
}

function canReadField(
  s: Subject, c: Customer, field: ApiField, ctx: ReadContext,
): boolean {
  // Bắt buộc gọi sau khi object-level đã được cấp Permit.
  const roles = s.rolesByTenant[s.activeTenantId];
  if (!Array.isArray(roles)) return false;
  if (field === "id" || field === "displayName") return true;

  if (field === "email" || field === "phone") {
    return (roles.includes("sales") && c.assignedSalesId === s.id) ||
      (roles.includes("compliance") && c.classification === "normal");
  }
  if (field === "creditLimit") {
    return roles.includes("finance") &&
      c.classification === "normal";
  }
  if (field === "nationalId") {
    return roles.includes("compliance") &&
      s.clearance === "restricted" &&
      isRecentMfa(s, ctx.nowMs);
  }
  if (field === "internalRiskNote") {
    return roles.includes("compliance") &&
      s.clearance === "restricted";
  }
  return false; // Field chưa có policy: deny by default
}

// Getter do server định nghĩa, không lấy key tùy ý từ request.
const FIELD_GETTERS: Record<ApiField, (c: Customer) => string | number> = {
  id: c => c.id,
  displayName: c => c.displayName,
  email: c => c.email,
  phone: c => c.phone,
  creditLimit: c => c.creditLimit,
  nationalId: c => c.nationalId,
  internalRiskNote: c => c.internalRiskNote,
};

function createCustomerView(
  subject: Subject, customer: Customer,
  requestedFields: unknown, ctx: ReadContext,
): Result {
  // Trong ứng dụng thật: validate nguồn identity, resource, session
  // và schema trước khi tạo các object kiểu Subject/Customer/ReadContext.
  if (!canReadObject(subject, customer, ctx))
    return { kind: "rejected", reason: "not_authorized" };

  const selection = resolveRequestedFields(requestedFields);
  if (!selection.valid) {
    return { kind: "rejected", reason: "invalid_field_selection" };
  }
  if (selection.fields.some(field =>
    !canReadField(subject, customer, field, ctx))) {
    return { kind: "rejected", reason: "field_not_authorized" };
  }

  // Chỉ build response từ getter đã được kiểm tra.
  const data: Record<string, string | number> = {};
  for (const field of selection.fields) {
    data[field] = FIELD_GETTERS[field](customer);
  }
  return { kind: "ok", data };
}
```

**Điều mã làm đúng:** kiểm tra quyền **trên object trước**, chỉ cho field tên nằm trong registry, xét role/tenant/clearance/MFA từ server, không serialize toàn bộ `Customer`. Field không được khai báo hoặc không có `Permit` sẽ không xuất hiện trong response thành công.

**Giới hạn học tập:** kiểu TypeScript không tự đảm bảo dữ liệu network/DB đã qua kiểm chứng. Ứng dụng thật cần validate kiểu và tính đầy đủ của `Subject`, `Customer`, session và thuộc tính nguồn tại runtime; nếu thiếu `tenantId` hoặc classification bắt buộc thì chặn, không coi là giá trị mặc định thuận lợi. Ví dụ `finance` ở đây chỉ có quyền object nếu subject đồng thời là owner/sales được giao hoặc có role compliance; một hệ thống thực tế có thể dùng ACL riêng để cấp phạm vi object cho finance. Đó là quyết định nghiệp vụ cần thể hiện trong policy, không nên mở rộng object permission chỉ để một test field permission trả `true`.

Mã ví dụ cố ý phân biệt **nhóm field mặc định** với **danh sách field client chọn**. Policy của sản phẩm có thể chọn bỏ qua field không được phép thay vì từ chối cả request, nhưng không được đưa giá trị field trái quyền vào response. Chỉ cho phép field đọc **không tự cấp** quyền `customer:update_field` hoặc `customer:export`.

## 9. Query projection: Chỉ đọc những cột được cấp quyền

Trong ví dụ trước, API đã tải cả `nationalId` và `internalRiskNote` vào bộ nhớ rồi lọc khi tạo DTO. Cách đó có thể đúng về mặt phản hồi nhưng tăng nguy cơ dữ liệu bị ghi log hoặc lộ qua exception/telemetry. Với dữ liệu rất nhạy cảm, nên thực hiện **field-level projection ngay tại database hoặc resource service** sau khi tính được quyền.

### Truy vấn tối thiểu cho trường cơ bản

```sql
-- Các tham số subject/tenant lấy từ identity đã xác minh.
SELECT c.id, c.display_name
FROM customers c
WHERE c.id = :customerId
  AND c.tenant_id = :verifiedTenantId
  AND (
    c.owner_id = :verifiedSubjectId
    OR c.assigned_sales_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1 FROM customer_acl a
      WHERE a.tenant_id = c.tenant_id
        AND a.customer_id = c.id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_read = TRUE
    )
  );
```

Đây là một **mẫu policy object-level**, chưa tự thể hiện role/permission và mọi điều kiện ABAC. Cần bổ sung các điều kiện quyền từ PDP hoặc dùng truy vấn đã được chứng minh tương đương với policy. Chỉ vì row được tìm thấy không có nghĩa mọi field đã được cấp quyền.

### Không nối tên cột tùy ý từ request

Mẫu sai:

```ts
// SAI: fields do client gửi, SQL identifier không phải bind parameter.
const sql = "SELECT " + req.query.fields + " FROM customers WHERE id = ?";
```

Ngay cả khi escape tham số `customerId`, cách ghép chuỗi tên cột như trên vẫn làm client điều khiển SQL và có thể đọc cột chưa được phép, gây lỗi injection. Tham số bind bảo vệ **giá trị dữ liệu**, nhưng hầu hết driver không thể dùng bind parameter thay cho **SQL identifier**.

Để chọn động, map **chỉ các field đã được policy cấp** sang tên cột **hằng số do server định nghĩa**:

```ts
const COLUMN_MAP = {
  id: "c.id",
  displayName: "c.display_name",
  email: "c.email",
  phone: "c.phone",
  creditLimit: "c.credit_limit",
  nationalId: "c.national_id",
  internalRiskNote: "c.internal_risk_note",
} as const;

// authorizedFields phải được PEP/PDP tính trước cho đúng subject + resource.
function buildColumnList(authorizedFields: readonly ApiField[]): string {
  return authorizedFields.map(field => COLUMN_MAP[field]).join(", ");
}
```

Hàm trên **không tự cấp quyền**; nó chỉ chuyển tên field **đã được cho phép** thành fragment SQL an toàn từ allowlist. Query hoàn chỉnh vẫn cần `WHERE` bảo vệ object/tenant, parameter binding cho giá trị, và tránh sử dụng `SELECT *` trong serializer hoặc export. Nếu quyền field phụ thuộc vào **dữ liệu của từng row**, phải kiểm tra theo từng row/nhóm row tương đương, không chỉ quyết định một lần dựa trên row đầu.

### Column-level security và database view

Database view hoặc quyền cấp cột của hệ quản trị có thể giúp giảm quyền truy cập của service. Nhưng nếu ứng dụng truy cập DB bằng một tài khoản kỹ thuật chung, DB có thể không biết **user và tenant thực**. Khi đó ứng dụng vẫn phải truyền/áp ngữ cảnh đã xác minh và thực thi PEP/PDP phù hợp. **Row-level security (RLS)** bảo vệ hàng; **column-level grants/views** có thể bảo vệ cột; hai cơ chế giải quyết hai cấp khác nhau.

## 10. REST, GraphQL và dữ liệu lồng nhau

### 10.1. REST: Không có endpoint nào được trả “raw entity”

Các endpoint sau đều có thể tiết lộ một customer:

```http
GET /customers/C42
GET /customers?team=alpha
GET /teams/T9/customers
GET /orders/O77/customer
GET /customers/C42/activities
```

Nếu một endpoint trả DTO đã lọc nhưng endpoint khác trả toàn bộ object ORM, hệ thống vẫn có lỗ hổng. Nên có **serializer/projection dùng chung** theo tài nguyên và field policy, đồng thời chỉ rõ action và ngữ cảnh của từng đường vào.

Ví dụ order API trả đối tượng `customer` lồng bên trong không có nghĩa người gọi được xem mọi field customer. Phải kiểm tra quyền trên **customer object** và **field customer được đính kèm**, không suy ra từ `order:read`.

### 10.2. GraphQL: Field resolver là một bề mặt phân quyền

GraphQL cho phép client chọn trường:

```graphql
query CustomerDetails {
  customer(id: "C42") {
    id
    displayName
    nationalId
    internalRiskNote
  }
}
```

GraphQL schema khai báo trường **không đồng nghĩa** mọi caller được đọc trường. Cần kiểm soát ở resolver/policy layer dùng ngữ cảnh phiên và **object cha** tương ứng:

```ts
// Pseudocode resolver: parent phải là customer đã resolve từ nguồn tin cậy.
const resolvers = {
  Customer: {
    nationalId: async (parent: Customer, _args: unknown, ctx: ApiContext) => {
      const allowedObject = canReadObject(ctx.subject, parent, ctx.readContext);
      const allowedField = allowedObject &&
        canReadField(ctx.subject, parent, "nationalId", ctx.readContext);
      if (!allowedField) {
        throw new ForbiddenFieldError(); // xử lý lỗi theo GraphQL contract
      }
      return parent.nationalId;
    },
  },
};
```

Đoạn mã chỉ minh họa; các kiểu `ApiContext` và `ForbiddenFieldError` thuộc framework/app cụ thể. Với GraphQL, phải hiểu **null bubbling**: nếu resolver của trường non-null ném lỗi, lỗi có thể lan lên object cha hoặc cả query. Chọn nullable/non-null schema và cách xử lý lỗi có chủ đích; không để fallback resolver tự trả trường raw khi resolver bảo mật bị lỗi.

Những đường cần kiểm tra thêm:

- **Alias:** cùng field được yêu cầu dưới tên khác; không được bỏ qua kiểm tra vì alias không khớp tên field.
- **Fragments/nested relations:** field xuất hiện trong fragment hoặc object con vẫn cần quyền.
- **Dataloader/cache:** không dùng dữ liệu `Customer` chưa lọc từ request của admin làm kết quả dùng lại cho viewer; cache theo identity/tenant/policy hoặc cache data với enforcement tại chỗ trả.
- **GraphQL introspection:** việc biết tên field trong schema khác với quyền lấy **giá trị**. Tắt introspection không thể thay thế field-level authorization.
- **Subscriptions:** sự kiện đẩy về sau cần xét quyền còn hiệu lực và field scope tại thời điểm phát, không tự dùng quyền của lúc đăng ký suốt thời gian dài.

### 10.3. REST sparse fieldset và GraphQL selection đều là dữ liệu chưa tin cậy

Client có thể yêu cầu `?fields[]=nationalId` hoặc thêm fragment; server phải diễn giải theo **canonical field key**. Không chỉ kiểm tra chuỗi đầu tiên, không chấp nhận cách viết alias hoặc field path như `customer.nationalId` đi vòng qua registry. Với field lồng nhau, nên biểu diễn đường dẫn theo schema chuẩn, ví dụ `customer.contact.email`, và áp policy trên **mọi resource boundary** trong đường dẫn.

## 11. Side channel: Không trả giá trị vẫn có thể lộ thông tin

Hạn chế response field chưa đủ nếu API dùng field ấy theo cách người gọi có thể quan sát.

| Kênh lộ | Ví dụ | Nguyên tắc bảo vệ |
|---|---|---|
| **Filter** | `?creditLimit_gt=100000000` | Không cho filter trường nhạy cảm nếu policy không cấp quyền suy diễn phù hợp |
| **Sort** | `?sort=nationalId` | Không cho xếp thứ tự theo field bị hạn chế nếu thứ tự làm lộ thông tin |
| **Aggregate/count** | `count(customers where riskScore=high)` | Quyền trên aggregate hoặc cơ chế bảo vệ suy diễn riêng |
| **Error** | “nationalId của C42 không tồn tại” | Không tiết lộ trạng thái của field ngoài quyền |
| **Validation** | API phản hồi khác nhau theo giá trị field bí mật | Chỉ trả lý do ở mức an toàn; tránh dùng field bí mật để xác nhận đoán giá trị |
| **Cache / ETag** | Viewer thấy cache bản admin hoặc ETag phản ánh dữ liệu cấm | Cache response theo permission/view, xác định version hợp lệ |
| **Log/telemetry** | Log cả record JSON trước khi lọc | Log metadata tối thiểu; tránh serialize dữ liệu nhạy cảm |
| **Export/Webhook** | CSV hoặc event chứa field không có quyền | Cùng chính sách field-level cho mọi sink |

### Filter theo trường bí mật có thể là một “oracle”

Giả sử `nationalId` bị ẩn, nhưng API cho tìm `GET /customers?nationalId=...` và trả `0` hay `1`. Người dùng có thể thử nhiều giá trị để xác định số định danh của một người. **Read field permission cần bao phủ quyền truy vấn/dẫn xuất**, không chỉ payload. Có thể thiết kế `customer:search_by_national_id` riêng cho vai trò nghiệp vụ được phép, có giới hạn tần suất, audit và response tối thiểu; không tự dùng quyền `customer:read` để mở tìm kiếm mọi trường.

### Dữ liệu dẫn xuất vẫn là dữ liệu có nguồn gốc từ trường

Nếu field `salary` bị cấm đọc, `salaryBand` hoặc `isHighIncome` có thể tiết lộ một phần. Trường dẫn xuất cần **phân loại và policy riêng**, tùy mức tiết lộ và mục đích. Việc chỉ biến một số nhạy cảm thành boolean không chứng minh nó an toàn để công khai.

Với dữ liệu tổng hợp, số liệu có thể cho phép suy ra thông tin của cá nhân trong nhóm rất nhỏ. Cần chính sách aggregate phù hợp, chẳng hạn giới hạn loại truy vấn, kích thước nhóm, điều kiện lọc hoặc cơ chế bảo vệ riêng. Không mặc định `count` là vô hại.

## 12. Cache, phân trang và dữ liệu thời gian thực

### Cache theo “dạng nhìn thấy” chứ không chỉ ID

Đừng cache JSON đầy đủ cho `customer:C42` rồi trả lại nguyên cache cho mọi người dùng. Hai người đọc cùng C42 có thể có field permissions khác nhau; thậm chí một người có thể bị thu hồi quyền hoặc chuyển tenant.

Các chiến lược:

1. **Cache dữ liệu nội bộ với kiểm soát nghiêm ngặt**, sau đó luôn dùng serializer field-level ở mỗi request được phép.
2. **Cache response đã lọc** với key chứa subject/role/tenant, phiên bản policy và các yếu tố ảnh hưởng tới quyết định; TTL và invalidation phù hợp.
3. **Không cache response nhạy cảm ở nơi công khai**, đặt Cache-Control hoặc cơ chế bảo vệ đúng cho trình duyệt/CDN/proxy, cân nhắc response khác nhau theo authorization.

Không chỉ dựa vào `Vary: Authorization` như giải pháp duy nhất: cấu hình cache phía CDN/proxy và chính sách auth phải được kiểm chứng. ETag hoặc 304 cũng cần tương thích với quyền hiện hành; không dùng 304 của bản admin để cho viewer tái sử dụng response đầy đủ.

### Danh sách có các hàng mang quyền field khác nhau

Giả sử Alice được đọc `email` của C42 nhưng không được đọc `email` của C43. Trong API `GET /customers`, response phải áp policy **cho từng hàng**, hoặc một query đã được chứng minh tương đương với policy. Không lấy quyết định field của hàng đầu rồi dùng cho mọi hàng.

```json
{
  "items": [
    {"id":"C42","displayName":"An","email":"an@example.test"},
    {"id":"C43","displayName":"Bình"}
  ]
}
```

Ví dụ này dùng **omit** cho field không được phép và chỉ giả định C42/C43 đều đủ quyền object-level. Nếu client yêu cầu rõ `email` trong mọi hàng, API cần quyết định chính sách **all-or-nothing** hay **per-row omission** và tài liệu hóa. Đừng để phân trang 1 áp field filter còn phân trang 2 dùng serializer raw.

### Quyền thay đổi trong khi stream hoặc subscription

Với streaming response, CSV hoặc WebSocket, role/ACL và classification có thể thay đổi trong lúc dữ liệu được tạo. Cần một mô hình nhất quán rõ ràng: snapshot đã được cấp quyền theo policy, kiểm tra lại theo chunk, hoặc hủy stream khi không thể đảm bảo quyền còn hiệu lực. Không tự suy diễn rằng `Permit` lúc mở kết nối có hiệu lực mãi mãi.

## 13. Tách read, write, export, mask và reveal permission

**Field read permission** khác với:

| Hành động | Ý nghĩa | Vì sao không được suy ra từ read? |
|---|---|---|
| `customer:read_field` | Nhận giá trị field được phép | Chỉ tiết lộ thông tin |
| `customer:update_field` | Sửa giá trị field | Người xem được email không mặc nhiên được thay email |
| `customer:export_field` | Đưa field vào file tải hàng loạt | Export tăng phạm vi sao chép và tồn tại của dữ liệu |
| `customer:reveal_sensitive` | Xem dạng đầy đủ thay vì giá trị đã che | Quyền xem `***1234` không là quyền xem toàn bộ số |
| `customer:search_by_field` | Dùng field làm điều kiện tra cứu | Có thể tiết lộ thông tin gián tiếp qua kết quả |
| `customer:share_field` | Cho chủ thể khác truy cập trường | Thay đổi ACL, rủi ro khác với thao tác xem |

**Mass assignment** cũng liên quan: một endpoint có quyền `customer:update` không được nhận `{"nationalId":"...","tenantId":"..." }` rồi ghi hết nếu không có write policy cho các field đó. Đây là ranh giới riêng nhưng phải phù hợp với quyền đọc để tránh lộ dữ liệu sau khi thao túng trường.

Nếu API có cơ chế **masking**, hãy định nghĩa một representation hợp lệ, ví dụ `phoneLast4`, với permission riêng. Masking không tự làm dữ liệu vô hại: số cuối tài khoản, số điện thoại hay tiền lương theo khoảng vẫn có thể nhạy cảm và cần phân loại chính xác.

## 14. Ma trận kiểm thử quyền đọc field

Thiết lập tenant `alpha` và `beta`. Alice là sales trong `alpha`, được phân công chăm sóc C42, không được phân công C43. Bob là finance của `alpha`, có ACL đọc C43. Chi là compliance của `alpha`, có clearance restricted. D9 là dữ liệu thuộc `beta`. Chính sách của ví dụ TypeScript: object phải đúng tenant và ACL/quan hệ; field `nationalId` cần compliance, clearance restricted và MFA trong 5 phút.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| F01 | Alice yêu cầu `id,displayName` trên C42 | Cho phép đúng hai trường |
| F02 | Alice yêu cầu `email` trên C42 | Cho phép nếu role sales và được phân công |
| F03 | Alice yêu cầu `nationalId` trên C42 | Không xuất giá trị; strict API từ chối |
| F04 | Alice yêu cầu bất kỳ field nào của C43 không thuộc quyền object | Từ chối trước field-level |
| F05 | Bob finance có object ACL trên C43 và yêu cầu `creditLimit` | Cho phép nếu đủ các điều kiện field |
| F06 | Bob yêu cầu `internalRiskNote` dù là finance | Từ chối |
| F07 | Chi compliance, đúng tenant/ACL, clearance restricted, MFA mới | Cho phép `nationalId` khi policy đầy đủ |
| F08 | Chi có role compliance nhưng MFA cũ hoặc không có | Từ chối `nationalId` |
| F09 | Chi có MFA mới nhưng clearance standard | Từ chối `nationalId` |
| F10 | Alice có quyền trên C42 ở `alpha`, thử ID thuộc `beta` | Không trả bất kỳ field nào |
| F11 | Client gửi `X-Role: compliance` và `mfa=true` | Không thay đổi quyết định |
| F12 | Client yêu cầu field chưa có trong registry | Trả lỗi field selection; không trả raw property |
| F13 | Database thêm cột `bankAccount` nhưng serializer chưa có policy | Không xuất cột mới |
| F14 | `GET /customers` có C42, C43 với các quyền khác nhau | Áp projection riêng từng record |
| F15 | GraphQL dùng alias/fragment để yêu cầu `nationalId` | Vẫn bị field policy từ chối |
| F16 | GraphQL nested `order.customer.nationalId` | Đánh giá lại quyền trên customer và field |
| F17 | Client dùng `?sort=nationalId` hoặc `?nationalId=...` | Không tạo side channel nếu chưa có quyền tìm kiếm/sort phù hợp |
| F18 | Export hoặc webhook được gọi qua đường riêng | Không xuất field bị hạn chế |
| F19 | Cache trước đó chứa response cho compliance, sau đó viewer đọc C42 | Viewer không nhận các field nhạy cảm |
| F20 | Role/clearance bị thu hồi, cache còn tồn tại | Quyết định tuân thủ độ mới đã cam kết |
| F21 | PIP trả thiếu `tenantId`/classification hoặc sai schema | Fail closed; không mặc định field public |
| F22 | Request danh sách trường trùng, rỗng, quá dài hoặc sai kiểu | Chuẩn hóa hoặc từ chối theo hợp đồng |
| F23 | Response `403` chứa giá trị field bí mật trong error/trace | Test phát hiện; không lộ dữ liệu |
| F24 | Một trường dẫn xuất `salaryBand` được phép không rõ ràng | Phải có policy riêng trước khi tiết lộ |
| F25 | Phiên hết hạn hoặc MFA timestamp nằm trong tương lai | Không cấp quyền field nhạy cảm |

### Unit test minh họa cho hàm tạo DTO

```ts
// Giả định import các hàm/kiểu ở mục 8 và expect của Jest/Vitest.
const NOW = 1_800_000_000_000;
const customer: Customer = {
  id: "C42", tenantId: "alpha", ownerId: "owner-1",
  assignedSalesId: "alice", classification: "normal",
  displayName: "An", email: "an@example.test", phone: "0900000000",
  creditLimit: 100_000_000, nationalId: "000000000000",
  internalRiskNote: "Internal only", version: 8,
};
const alice: Subject = {
  id: "alice", active: true, activeTenantId: "alpha",
  memberTenants: ["alpha"], rolesByTenant: { alpha: ["sales"] },
  clearance: "standard",
};
const ctx: ReadContext = { sessionValid: true, nowMs: NOW };

const base = createCustomerView(alice, customer, undefined, ctx);
expect(base).toEqual({
  kind: "ok", data: { id: "C42", displayName: "An" },
});

const contact = createCustomerView(alice, customer, ["email"], ctx);
expect(contact).toEqual({
  kind: "ok", data: { email: "an@example.test" },
});

expect(createCustomerView(alice, customer, ["nationalId"], ctx).kind)
  .toBe("rejected");
expect(createCustomerView(alice, { ...customer, tenantId: "beta" },
  ["id"], ctx).kind).toBe("rejected");
expect(createCustomerView(alice, customer, ["bankAccount"], ctx).kind)
  .toBe("rejected");

const chi: Subject = {
  ...alice, id: "chi", clearance: "restricted",
  rolesByTenant: { alpha: ["compliance"] },
  mfaVerifiedAtMs: NOW - 60_000,
};
expect(createCustomerView(chi, customer, ["nationalId"], ctx).kind)
  .toBe("ok");
expect(createCustomerView({ ...chi, mfaVerifiedAtMs: NOW - 10 * 60_000 },
  customer, ["nationalId"], ctx).kind).toBe("rejected");
```

Các test ở đây xác minh logic field selection và object-level đối với dữ liệu giả. Chúng **không chứng minh** route HTTP thật đã dùng serializer, PIP có dữ liệu đúng, hay truy vấn database chỉ đọc các cột an toàn. Integration test phải mở response thật, so sánh **đúng tập key** và **giá trị** (không chỉ status code), thử list/GraphQL/export/cache và khẳng định log/error không chứa field bị cấm.

### Kiểm tra thứ tự ưu tiên khi lỗi

Nếu subject không được đọc C42, API nên từ chối object trước khi tiết lộ field nào tồn tại. Nếu PIP không cung cấp được tenant hoặc resource classification bắt buộc, không tự xếp trường vào mức công khai; dùng trạng thái không thể đánh giá được và PEP chặn. Không trả `200` với dữ liệu thô khi serializer bị exception.

## 15. Audit, vận hành và vòng đời policy field

Audit cho field-level nên cung cấp bằng chứng *ai được tiết lộ nhóm trường nào* mà không tự trở thành một kho chứa dữ liệu bí mật:

- Subject/tenant đã xác minh, action, canonical resource type/ID và request correlation ID.
- Danh sách **tên field hoặc nhóm phân loại** được yêu cầu/cho phép/từ chối, ở mức cần thiết theo chính sách lưu log.
- Decision `Permit/Deny/Indeterminate`, reason code và policy version.
- Nguồn attribute cần thiết, độ mới của role/ACL/session khi liên quan; không lưu toàn bộ identity token.
- Endpoint/serializer, kết quả thực thi và định dạng phản hồi (REST, GraphQL, export) để hỗ trợ điều tra.

Không đưa **giá trị** `nationalId`, email, ghi chú rủi ro, token hay payload nguyên bản vào audit. Với trường rất nhạy cảm, cân nhắc chỉ ghi **nhóm trường** hoặc mã policy thay vì danh sách tên cụ thể nếu việc ghi tên cũng không cần thiết.

Khi thay đổi role, schema hoặc phân loại, cần xem xét **toàn bộ đường sử dụng field**: API chi tiết, list, search, sort, aggregate, GraphQL, export, webhook, event, cache và log. Policy mới phải đi kèm test từ chối với role/tenant/record khác nhau. Không tự diễn giải wildcard `read:*` là cho phép mọi field mới nếu điều đó làm mở rộng quyền ngoài ý định.

Đối với khả năng vận hành, theo dõi những tín hiệu như số request bị chặn do field không có quyền, sai schema, thiếu attribute, lỗi PIP/PDP, mismatch policy version, rò rỉ trong contract test và cache hit bất thường. Việc tăng lỗi sau khi thay đổi schema nên được điều tra, không “khắc phục” bằng cách bỏ bước projection.

## 16. Bài tập tình huống: API nhân sự và trường lương

Một nền tảng HR đa tenant có endpoint `GET /employees/:id`. Các trường lưu trữ:

```json
{
  "id": "E42",
  "tenantId": "north",
  "name": "Mai",
  "department": "Engineering",
  "salary": 50000000,
  "bankAccount": "sensitive-value",
  "performanceNote": "confidential",
  "managerId": "M7"
}
```

Policy dự kiến:

- `employee:read` cho phép manager đọc nhân viên thuộc phạm vi quản lý trong đúng tenant.
- `name` và `department` có thể được xem khi đủ quyền object-level.
- `salary` cần permission `employee:read_salary`, đúng trách nhiệm và session assurance theo policy.
- `bankAccount` cần chính sách bảo vệ riêng, không mặc nhiên trả chỉ vì có quyền `employee:read`.
- `performanceNote` chỉ được đọc bởi nhóm được chỉ định và không được tự động xuất trong `GET /employees`.

Các request xuất hiện:

1. Manager M7 đọc E42 với `fields=name,department,salary` nhưng không có quyền `read_salary`.
2. Manager M7 thử `?sort=salary` và `?salary_gt=40000000` trên danh sách nhân viên.
3. Alice thuộc tenant `south` biết ID E42 và thử `GET /employees/E42`.
4. GraphQL query lấy `team { employees { bankAccount } }` mà root `team` đã được cấp quyền.
5. Một developer bổ sung `taxIdentifier` vào entity rồi đổi serializer thành `{...employee}`.
6. Hệ thống cache response của nhân viên HR có quyền xem salary, sau đó trả cho manager không có quyền salary.

**Yêu cầu:** Với mỗi tình huống, xác định lớp bảo vệ cần có, phản hồi an toàn, cách kiểm thử ở HTTP/database/cache và những thay đổi policy/schema cần thực hiện.

**Gợi ý:** Object-level trước field-level; không có quyền salary thì không được tiết lộ giá trị ngay cả qua sort/filter; cross-tenant không có quyền trên record; resolver lồng phải kiểm tra quyền employee và field; field mới mặc định không có trong public DTO; cache response phải tách quyền hoặc được lọc lại trước khi trả. Bất cứ field nào bị che/mask đều cần policy riêng cho lượng thông tin còn được tiết lộ.

## 17. Checklist triển khai và ghi nhớ

Trước khi phát hành một API trả dữ liệu, hãy kiểm tra:

1. **Xác thực**, permission endpoint, **object-level** và **field-level** đều được thực thi tại server theo đúng subject, action, resource, context và tenant.
2. Mỗi field trả ra nằm trong **schema public/allowlist** có phân loại, chủ sở hữu policy và quyền đọc được phê duyệt.
3. Đọc field và sửa/export/search/share field là **các hành động khác nhau**; không dùng một quyền `read` rộng để suy ra mọi hành vi.
4. Response DTO chỉ dựng từ các getter/cột đã được cấp phép; không dùng `SELECT *`/`{...entity}` để gửi dữ liệu thô.
5. Các đường REST, list, nested, GraphQL, subscription, export, webhook và event có cùng ranh giới dữ liệu.
6. Trường dẫn xuất, sort, filter, count, masking và message lỗi không biến thành kênh đọc gián tiếp trái quyền.
7. Cache và dữ liệu truy vấn được phân biệt theo tenant, quyền, phiên bản policy hoặc lọc lại trên mỗi request.
8. Thiếu attribute, timeout PIP/PDP, schema sai hay field chưa định nghĩa dẫn tới **default deny/fail closed**, không trả dữ liệu rộng hơn.
9. Có test âm tính với khác role, object, tenant, clearance, MFA, field mới và đường truy cập phụ; kiểm tra **nội dung response**, không chỉ mã HTTP.
10. Log/audit đủ truy vết quyết định nhưng không chứa giá trị nhạy cảm bị từ chối.

**Ghi nhớ:** **Read field permission** là quyết định *được xem trường nào* trên **đúng đối tượng** đã được cho phép. RBAC có thể cấp nhóm quyền, ABAC bổ sung tenant, quan hệ, phân loại và ngữ cảnh; PEP thực thi server-side, PDP đánh giá, PIP cung cấp dữ kiện và PAP quản lý chính sách. Chỉ phép chiếu allowlist với quy tắc mặc định từ chối, được kiểm tra xuyên mọi API và đường dữ liệu, mới giúp ngăn việc lộ trường nhạy cảm dù quyền xem đối tượng ban đầu hợp lệ.
