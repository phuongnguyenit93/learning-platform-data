# Deny khi thiếu attribute — Từ chối khi thiếu thuộc tính cần thiết để phân quyền

Trong chương **Deny by default** của học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một yêu cầu chỉ được thực thi khi hệ thống có **đủ căn cứ đáng tin để xác nhận quyền truy cập**. Điều này đặc biệt quan trọng với **attribute** (thuộc tính): khi chính sách cần role, tenant, trạng thái tài khoản, quan hệ sở hữu, phân loại tài nguyên hoặc điều kiện ngữ cảnh mà thông tin đó **không có**, hệ thống không được tự suy diễn một giá trị thuận lợi để cho phép.

Nguyên tắc trọng tâm: **không có bằng chứng thỏa điều kiện cấp quyền thì không cấp quyền**. Trong triển khai, phản hồi của PDP có thể là `Deny` hoặc `Indeterminate` tùy nguyên nhân và mô hình chính sách; **PEP tại server không được biến kết quả không chắc chắn thành `Permit`**.

## 1. Attribute nào tham gia quyết định phân quyền?

Một quyết định phân quyền thường phụ thuộc bộ bốn **subject – action – resource – context**:

| Nhóm thuộc tính | Ví dụ | Vì sao có thể bắt buộc |
| --- | --- | --- |
| **Subject / principal** | `principal.id`, `accountStatus`, `role`, `tenantMembership`, `clearance` | Xác định đúng chủ thể, trạng thái và các quyền được gán |
| **Action** | `document:read`, `document:share`, `invoice:approve` | Đánh giá đúng thao tác; quyền đọc không mặc nhiên cho quyền sửa |
| **Resource** | `document.id`, `tenantId`, `ownerId`, `classification`, `state` | Kiểm tra đối tượng và ranh giới bảo mật thật |
| **Context** | Thời gian server, MFA, phương thức xác thực, trạng thái phiên, ủy quyền thay mặt | Xác minh điều kiện bổ sung tại thời điểm thực thi |
| **Policy** | Version, scope, luật kết hợp, điều kiện ngoại lệ | Xác định thuộc tính nào thực sự cần để ra quyết định |

Ví dụ chính sách `document:read`:

```text
Permit khi:
  subject.accountStatus == "active"
  AND subject có membership còn hiệu lực tại resource.tenantId
  AND subject có quyền document:read cho resource này
  AND resource.state == "active"
  AND resource.classification thuộc {"internal", "restricted"}
  AND (resource.classification == "internal" OR MFA còn hiệu lực)
Ngược lại: không Permit
```

Nếu `resource.tenantId` không được tải thành công, server không thể biết có đang vượt tenant không. Nếu `subject.membership` bị thiếu, không có căn cứ để kết luận người dùng thuộc tenant. Nếu `classification` không có, server không thể giả định tài liệu là `internal` để bỏ qua MFA.

**Lưu ý quan trọng:** Chỉ các thuộc tính **liên quan đến nhánh chính sách áp dụng** mới phải có mặt. Nếu policy cho đọc một tài liệu `internal` mà không cần MFA, việc thiếu thông tin MFA không tự động buộc từ chối *chỉ vì trường đó trống*. Nhưng để biết tài liệu `internal`, thuộc tính `classification` phải được xác minh hợp lệ trước. Không được coi việc thiếu một trường quan trọng là dấu hiệu trường hợp ít hạn chế hơn.

## 2. “Thiếu attribute” không giống “attribute có giá trị phủ định”

Khi xử lý dữ liệu, cần phân biệt các trạng thái:

| Trạng thái | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| **Có giá trị hợp lệ, đáp ứng điều kiện** | `isActive: true`, `role: "editor"` | Có thể tiếp tục đánh giá các điều kiện khác |
| **Có giá trị hợp lệ nhưng không đáp ứng** | `isActive: false`, `role: "viewer"` | **Deny** nếu điều kiện bắt buộc không thỏa |
| **Thiếu** | `role` không tồn tại, `ownerId: undefined` | Không suy ra role/owner; đánh giá không đầy đủ |
| **Null** | `classification: null` | Có thể là “chưa được xác định”; không coi là `internal` |
| **Sai kiểu/giá trị không hợp lệ** | `approvalLimit: "unlimited"`, `mfaAt: NaN` | Không dùng giá trị để cấp quyền; ghi nhận lỗi dữ liệu |
| **Không tải được từ nguồn** | PIP/DB lỗi hoặc timeout | Không đồng nghĩa “không có quyền”; nhưng **không cấp quyền** khi chưa xác minh được |
| **Cũ hoặc chưa rõ hiệu lực** | Role đã thu hồi nhưng token/cache còn bản cũ | Không coi là chứng cứ đủ mới cho hành động nhạy cảm |

Đặc biệt, `false`, `0` và một mảng rỗng **có thể là giá trị hợp lệ** tùy schema. Ví dụ `isOwner: false` nghĩa là biết chắc user không phải owner; `approvalLimitMinor: 0` là hạn mức bằng 0, không phải trường bị thiếu; danh sách quyền rỗng có thể biểu thị “không được cấp quyền nào” nếu đó là snapshot **đầy đủ, đã xác minh**.

Không được dùng kiểm tra truthy/falsy thay cho kiểm tra kiểu và tình trạng dữ liệu:

```ts
// SAI: gom cả 0, false, "", null, undefined vào một nhánh.
if (!attributes.approvalLimitMinor) {
  // không phân biệt 0 hợp lệ với giá trị thiếu
}

// SAI: thiếu classification lại rơi vào nhánh public.
if (document.classification === "restricted") {
  requireFreshMfa();
} else {
  allowRead();
}
```

Ở ví dụ thứ hai, `classification === undefined` không phải `restricted` và bị xử lý như nội dung không nhạy cảm — một lỗi **fail-open**.

Thay vào đó, cần **xác minh thuộc tính bắt buộc trước**, sau đó mới áp dụng điều kiện nghiệp vụ:

```ts
if (document.classification !== "internal" &&
    document.classification !== "restricted") {
  return { effect: "Indeterminate", reason: "INVALID_CLASSIFICATION" };
}

if (document.classification === "restricted") {
  // Chỉ đi tiếp khi thông tin MFA đáng tin và còn hiệu lực.
}
```

## 3. Default deny, explicit deny, NotApplicable và Indeterminate

Các cơ chế đánh giá chính sách có thể phân biệt nhiều kết quả, thay vì chỉ boolean:

| Kết quả của PDP | Ý nghĩa chung | PEP phải xử lý thế nào theo nguyên tắc an toàn |
| --- | --- | --- |
| **Permit** | Có bằng chứng đủ để chính sách cho phép | Thực thi nếu mọi nghĩa vụ/điều kiện bắt buộc khác đều đáp ứng |
| **Deny** | Chính sách từ chối rõ ràng | Không thực hiện hành động |
| **NotApplicable** | Không có policy/rule áp dụng theo cách engine xác định | Không xem đó là cho phép; xử lý bằng luật kết hợp và mặc định từ chối |
| **Indeterminate** | Không đánh giá chắc chắn vì thiếu dữ liệu, lỗi hàm, lỗi nguồn... | Không thực thi; có thể báo lỗi phụ thuộc hạ tầng hoặc trả từ chối theo chiến lược API |

**Deny by default** là quy tắc ở ranh giới thực thi: **chỉ thực hiện khi có `Permit` hợp lệ**. Nó khác với **explicit deny** (một rule chủ động từ chối). Thiếu attribute bắt buộc có thể dẫn tới `Indeterminate` chứ không nhất thiết một rule `Deny`, nhưng kết quả cuối tại PEP vẫn là **không được thực thi**.

Trong mô hình chính sách kiểu XACML, một số `AttributeDesignator` có thể khai báo `MustBePresent`; khi attribute bắt buộc vắng mặt, kết quả đánh giá có thể là `Indeterminate` tùy cấu trúc policy và hàm được dùng. Nếu thuộc tính không bắt buộc, việc nhận một tập giá trị rỗng vẫn phải được xử lý theo ngữ nghĩa **của rule**, không được mặc định biến thành một điều kiện true.

Tương tự, trong engine biểu thức hoặc ngôn ngữ policy khác, trường vắng mặt có thể trả undefined, false, lỗi đánh giá hoặc không áp dụng rule. Vì vậy, hãy **định nghĩa kỳ vọng fail-closed ở API/PEP** và **kiểm thử hành vi thực tế** của engine đã chọn thay vì dựa vào suy đoán.

### Một ngoại lệ an toàn có điều kiện

Không phải “thiếu bất kỳ thuộc tính nào” đều bắt buộc cho quyết định `Deny`. Ví dụ một tài nguyên đã được **xác minh chắc chắn là public**, và policy cho phép `anonymous:read` độc lập với membership, thì thiếu membership là hợp lý cho nhánh public. Tuy nhiên cần:

1. Xác minh tài nguyên thật sự public bằng nguồn đáng tin.
2. Xác minh action được phép là `read` chứ không phải `edit` hoặc `share`.
3. Bảo đảm luật kết hợp không bỏ qua explicit deny hoặc điều kiện bắt buộc toàn cục.
4. Không sử dụng sự thiếu `classification` để **suy đoán** tài nguyên public.

Đây là việc **thiết kế rõ một nhánh cấp quyền độc lập**, không phải “nới mặc định để hệ thống hoạt động”.

## 4. Vì sao attribute bị thiếu hoặc không đáng tin?

| Nguyên nhân | Ví dụ | Rủi ro nếu tự động cho phép |
| --- | --- | --- |
| Claim không được phát hành | Access token không chứa `groups` hoặc `tenantId` | Suy nhầm user có membership mặc định |
| Đồng bộ danh tính chưa xong | IdP trả nhóm cũ; bảng role chưa cập nhật | Dùng quyền cũ hoặc sai phạm vi |
| Truy vấn PIP/DB lỗi | Không tải được ACL, owner, phân loại | Lấy đường xử lý dễ dãi để tránh lỗi |
| Dữ liệu quan hệ không nhất quán | Tài liệu có `folderId` nhưng thư mục cha bị xóa | Bỏ kiểm tra quyền kế thừa hoặc tenant |
| Tenant được chọn từ client | Client gửi `tenantId` không khớp tài nguyên | Vượt ranh giới tenant |
| Giá trị không được validate | `role: "super_admin"` đến từ payload | Leo thang quyền dọc hoặc mass assignment |
| Cache decision/attribute lỗi thời | Owner hoặc role đổi nhưng cache chưa invalidated | Còn dùng `Permit` sau thu hồi |
| Không có tín hiệu xác thực tăng cường | `mfaVerifiedAtMs` vắng mặt | Bỏ qua điều kiện step-up |

**Nguồn gốc dữ liệu quan trọng không kém sự hiện diện của dữ liệu.** `role: "tenant_admin"` do client tự gửi **không** trở thành thuộc tính đáng tin chỉ vì trường không rỗng. Server cần xác thực principal, ánh xạ danh tính từ token/phiên đã kiểm tra, rồi lấy membership/role/ACL từ nguồn có thẩm quyền.

Không tin token chỉ vì “JWT có ba phần”: phải kiểm tra chữ ký, issuer, audience, thời hạn, loại token và các ràng buộc của cơ chế xác thực đang dùng. Một claim role hợp lệ đối với ứng dụng A không tự cấp quyền ở API B.

## 5. Quy tắc xử lý tại PEP, PDP, PIP và PAP

```mermaid
flowchart TD
    A[API nhận yêu cầu] --> B[PEP xác thực chủ thể]
    B -->|Không có danh tính hợp lệ| U[401: không thực thi]
    B --> C[PIP lấy attribute từ nguồn tin cậy]
    C --> D{Thuộc tính bắt buộc đủ và hợp lệ?}
    D -->|Thiếu / sai kiểu / timeout| E[Indeterminate hoặc Deny]
    D -->|Đầy đủ| F[PDP áp dụng policy]
    F -->|Permit| G[PEP thực thi khi mọi điều kiện hợp lệ]
    F -->|Deny / NotApplicable / Indeterminate| H[PEP không thực thi]
    E --> H
    G --> I[Audit sự kiện]
    H --> I
```

- **PEP (Policy Enforcement Point):** Enforce ở server, chỉ cho thực hiện hành động khi nhận `Permit` phù hợp. UI có thể ẩn nút nhưng không thể thay thế PEP.
- **PDP (Policy Decision Point):** Đánh giá đủ chủ thể, hành động, tài nguyên, ngữ cảnh và rule đang có hiệu lực; thể hiện rõ trường hợp không thể xác định.
- **PIP (Policy Information Point):** Lấy/chuẩn hóa attribute tin cậy. Cần phân biệt `not found`, dữ liệu sai và timeout thay vì giả định cùng giá trị.
- **PAP (Policy Administration Point):** Quản lý policy, danh sách attribute bắt buộc, nguồn dữ liệu, phiên bản thay đổi và kiểm thử chính sách.

Quan trọng là **kiểm tra cả phía nhận và phía thực thi**: PIP có thể báo không tải được owner; PDP không được suy owner mặc định; PEP không được biến lỗi PDP thành cho phép chỉ để giữ API có phản hồi.

## 6. Thiết kế attribute contract và quy tắc validation

Một ứng dụng nên định nghĩa rõ **attribute contract** (hợp đồng thuộc tính) theo action:

| Action | Attribute bắt buộc trong ví dụ | Hành vi khi thiếu |
| --- | --- | --- |
| `document:read` | Actor ID, tenant membership, `document.tenantId`, `state`, `classification` | Không Permit |
| `document:update` | Như đọc, cộng role/ACL có quyền update và version đối tượng | Không Permit; kiểm tra nhất quán lúc ghi |
| `document:share` | Quyền cấp share, recipient hợp lệ, mức grant yêu cầu, tenant, phân loại | Không Permit; không tạo ACL |
| `invoice:approve` | Role approver, tenant, trạng thái invoice, hạn mức và người tạo | Không Permit; không phê duyệt |
| `policy:edit` | Quyền quản trị policy, scope, xác thực tăng cường và phê duyệt nếu cần | Không Permit; không cập nhật policy |

**Phân biệt ba trường hợp khi lấy attribute:**

1. **Missing (không có):** nguồn có thẩm quyền xác nhận chưa có dữ liệu hoặc field vắng mặt.
2. **Invalid (không hợp lệ):** sai kiểu, sai enum, sai miền giá trị hoặc thiếu chữ ký/ngữ nghĩa cần thiết.
3. **Unavailable (không truy xuất được):** lỗi dịch vụ, timeout, nguồn dữ liệu không tin cậy hoặc không chứng minh được độ tươi.

Trong cả ba trường hợp, **không được cấp quyền khi field đó bắt buộc**. Nhưng kết quả kỹ thuật và xử lý vận hành có thể khác: `Missing` có thể phản ánh membership chưa được cấp, `Invalid` có thể phản ánh dữ liệu hỏng hoặc can thiệp, `Unavailable` là sự cố hạ tầng cần điều tra.

### Không dùng default value tạo quyền

```ts
// SAI: thiếu ownerId thì gán mặc định thành principal hiện tại.
const ownerId = document.ownerId ?? principal.id;

// SAI: coi tenant thiếu là tenant đang chọn ở client.
const tenantId = document.tenantId ?? request.body.tenantId;

// SAI: thiếu classification mặc định coi là internal.
const classification = document.classification ?? "internal";

// SAI: policy lỗi thì cho phép để không gián đoạn dịch vụ.
const allow = await evaluatePolicy().catch(() => true);
```

Thay thế bằng kiểm tra kiểu, enum, nguồn và trạng thái hiệu lực. Các giá trị mặc định chỉ có thể sử dụng nếu **được policy quy định rõ ràng, đáng tin và không làm nới quyền**; chẳng hạn mặc định `deny` khi membership không tồn tại.

## 7. Ví dụ TypeScript: từ chối khi thiếu field quan trọng

Giả sử API `GET /documents/:documentId` sử dụng chính sách minh họa:

- Actor phải đã xác thực, tài khoản `active` và có membership tại **tenant thật của tài liệu**.
- Tài liệu phải `active`; chỉ role `reader`, `editor`, `tenant_admin` tại tenant đó được đọc tài liệu `internal`.
- Tài liệu `restricted` yêu cầu thêm role `editor` hoặc `tenant_admin` **và** bằng chứng MFA đã xác minh trong 5 phút. Việc owner được hưởng quyền gì là lựa chọn policy riêng, không được tự suy.
- Nếu một thuộc tính **có liên quan đến nhánh quyết định** bị thiếu, sai loại hoặc không tải được, PDP trả `Indeterminate`; nếu có đủ dữ liệu nhưng không đáp ứng policy, trả `Deny`.
- PEP chỉ cho thực hiện khi kết quả là `Permit`.

Ví dụ này không giả định mọi ứng dụng có role như nhau; quy định MFA 5 phút là **giá trị để minh họa**, không phải chuẩn bắt buộc.

### Mô hình attribute có trạng thái

```ts
type Fact<T> =
  | { kind: "ok"; value: T }
  | { kind: "missing" }
  | { kind: "invalid" }
  | { kind: "unavailable" };

type Role = "reader" | "editor" | "tenant_admin";
type Classification = "internal" | "restricted";

type TrustedFacts = {
  actorId: Fact<string>;
  actorActive: Fact<boolean>;
  membershipTenantId: Fact<string>;
  membershipActive: Fact<boolean>;
  membershipRole: Fact<Role>;
  documentTenantId: Fact<string>;
  documentState: Fact<"active" | "archived">;
  classification: Fact<Classification>;
  mfaVerifiedAtMs: Fact<number>; // từ dịch vụ xác thực đáng tin
};

type Decision =
  | { effect: "Permit"; reason: "POLICY_SATISFIED" }
  | { effect: "Deny"; reason: "POLICY_NOT_SATISFIED" }
  | { effect: "Indeterminate"; reason: "REQUIRED_ATTRIBUTE_UNAVAILABLE" };

function isOk<T>(fact: Fact<T>): fact is { kind: "ok"; value: T } {
  return fact.kind === "ok";
}

const MAX_MFA_AGE_MS = 5 * 60 * 1000;

function evaluateDocumentRead(f: TrustedFacts, nowMs: number): Decision {
  // Những trường nền tảng luôn cần thiết.
  if (
    !isOk(f.actorId) ||
    !isOk(f.actorActive) ||
    !isOk(f.membershipTenantId) ||
    !isOk(f.membershipActive) ||
    !isOk(f.membershipRole) ||
    !isOk(f.documentTenantId) ||
    !isOk(f.documentState) ||
    !isOk(f.classification)
  ) {
    return {
      effect: "Indeterminate",
      reason: "REQUIRED_ATTRIBUTE_UNAVAILABLE",
    };
  }

  // Các field kind=ok phải đã được parse/validate từ dữ liệu runtime.
  if (
    !f.actorActive.value ||
    !f.membershipActive.value ||
    f.membershipTenantId.value !== f.documentTenantId.value ||
    f.documentState.value !== "active"
  ) {
    return { effect: "Deny", reason: "POLICY_NOT_SATISFIED" };
  }

  if (f.classification.value === "internal") {
    // Chưa cần MFA vì nhánh chính sách internal không phụ thuộc MFA.
    return { effect: "Permit", reason: "POLICY_SATISFIED" };
  }

  // Nhánh restricted có điều kiện bổ sung.
  if (
    f.membershipRole.value !== "editor" &&
    f.membershipRole.value !== "tenant_admin"
  ) {
    return { effect: "Deny", reason: "POLICY_NOT_SATISFIED" };
  }

  if (!isOk(f.mfaVerifiedAtMs)) {
    return {
      effect: "Indeterminate",
      reason: "REQUIRED_ATTRIBUTE_UNAVAILABLE",
    };
  }

  const mfaAt = f.mfaVerifiedAtMs.value;
  if (
    !Number.isFinite(mfaAt) ||
    mfaAt > nowMs ||
    nowMs - mfaAt >= MAX_MFA_AGE_MS
  ) {
    return { effect: "Deny", reason: "POLICY_NOT_SATISFIED" };
  }
  return { effect: "Permit", reason: "POLICY_SATISFIED" };
}
```

**Điểm cần nhận thấy:** Code kiểm tra `kind === "ok"` thay vì truthy, nên `actorActive: {kind: "ok", value: false}` là **dữ liệu hợp lệ nhưng khiến `Deny`**, không bị nhầm với attribute thiếu. Khi tài liệu là `internal`, chính sách không yêu cầu MFA; với `restricted`, MFA là điều kiện bắt buộc và thiếu sẽ không thể `Permit`.

Ví dụ cố ý **tách bước thu thập và xác minh attribute** khỏi hàm policy. Trước khi tạo `{kind: "ok", value: ...}`, hệ thống phải kiểm tra runtime type, enum, độ tươi, nguồn phát hành và quan hệ thực tế. Không cho client tự tạo `TrustedFacts` hoặc tự gắn `kind: "ok"`.

### Chuyển dữ liệu từ nguồn sang Fact an toàn

```ts
function requiredBoolean(raw: unknown): Fact<boolean> {
  if (raw === undefined || raw === null) return { kind: "missing" };
  if (typeof raw !== "boolean") return { kind: "invalid" };
  return { kind: "ok", value: raw }; // false vẫn là dữ liệu hợp lệ
}

function requiredRole(raw: unknown): Fact<Role> {
  if (raw === undefined || raw === null) return { kind: "missing" };
  if (raw === "reader" || raw === "editor" || raw === "tenant_admin") {
    return { kind: "ok", value: raw };
  }
  return { kind: "invalid" };
}

function requiredNonEmptyId(raw: unknown): Fact<string> {
  if (raw === undefined || raw === null) return { kind: "missing" };
  if (typeof raw !== "string" || raw.trim().length === 0) {
    return { kind: "invalid" };
  }
  return { kind: "ok", value: raw };
}

function requiredTimestampMs(raw: unknown): Fact<number> {
  if (raw === undefined || raw === null) return { kind: "missing" };
  if (typeof raw !== "number" || !Number.isFinite(raw)) {
    return { kind: "invalid" };
  }
  return { kind: "ok", value: raw }; // cần thêm kiểm tra hiệu lực tại PDP
}
```

Với các trường `classification`, `documentState` và `membershipTenantId` cũng phải có parser tương ứng; `kind: "unavailable"` được tạo khi PIP/DB không thể cung cấp dữ liệu hợp lệ. Một bản ghi membership **đầy đủ và được xác nhận không tồn tại** có thể được biểu diễn bằng một kết quả nghiệp vụ `Deny`, còn sự cố kết nối không được biến thành “member mặc định”.

### Áp dụng quyết định tại PEP phía server

```ts
// Giả mã tích hợp; các hàm phía dưới do ứng dụng triển khai.
const principal = await authenticateRequest(request);
if (!principal) {
  return reply.status(401).send({ error: "UNAUTHENTICATED" });
}

const facts = await loadAndValidateTrustedFacts({
  principalId: principal.id,
  documentId: request.params.documentId,
});

const decision = evaluateDocumentRead(facts, Date.now());
await auditAuthorizationDecision(principal.id, decision.effect, decision.reason);

if (decision.effect !== "Permit") {
  // Giữ lý do chi tiết trong audit; phản hồi công khai không lộ ACL/tenant.
  return reply.status(
    decision.effect === "Indeterminate" ? 503 : 403
  ).send({ error: "ACCESS_NOT_GRANTED" });
}

return serveDocumentAfterAuthorization(request.params.documentId);
```

Các hàm `authenticateRequest`, `loadAndValidateTrustedFacts`, `auditAuthorizationDecision` và `serveDocumentAfterAuthorization` là điểm tích hợp **minh họa**, không phải code chạy độc lập. Khi xử lý `404`/`403`, cần chiến lược nhất quán để không lộ tài nguyên hoặc tenant khác; `503` có thể phù hợp với lỗi phụ thuộc hạ tầng, nhưng không bắt buộc mọi `Indeterminate` đều trả HTTP `503`.

**Lưu ý về tính nhất quán:** Nếu tài nguyên, membership hoặc chính sách có thể đổi sau khi load facts và trước lúc truy xuất/thay đổi tài nguyên, cần thiết kế guard, version hoặc transaction phù hợp. Với các action ghi như `invoice:approve`, `share:create`, `role:grant`, không được chỉ tin `Permit` từ một snapshot có thể lỗi thời.

## 8. Thiếu attribute trong RBAC, ABAC, quyền cấp đối tượng và multi-tenant

### RBAC: role không có không đồng nghĩa role mặc định

User đã đăng nhập nhưng không có assignment `editor` tại tenant cần truy cập thì không được sửa tài liệu. Nếu role không xuất hiện vì truy vấn membership lỗi, phải xử lý đó là **thiếu căn cứ** chứ không cấp `editor` để “duy trì hoạt động”.

Trong một hệ thống có role mặc định `viewer`, việc áp dụng role mặc định cũng phải được policy và workflow quản lý membership **quy định rõ**. Không dùng một phép coalesce tùy tiện biến role thiếu thành `viewer` nếu role đó mở truy cập dữ liệu không công khai.

### ABAC: thiếu thuộc tính có thể đổi nhánh policy

Ví dụ yêu cầu đọc tài liệu `restricted` phụ thuộc `clearance >= requiredClearance`. Nếu `requiredClearance` thiếu, không được mặc định mức thấp nhất; nếu `subject.clearance` thiếu, không được gán mức cao nhất. Nếu một thuộc tính bổ sung không liên quan đến nhánh `internal` đã được xác minh, policy có thể không cần đến nó.

### Quyền theo đối tượng: owner/ACL cần nguồn đáng tin

Đừng dùng `resource.ownerId ?? principal.id` khi thiếu owner, vì sẽ biến **mọi tài liệu thiếu owner** thành tài liệu mà người gọi “sở hữu”. Nếu `ownerId` hoặc ACL bị hỏng, không có căn cứ cho nhánh owner/ACL; những nhánh độc lập khác chỉ được cho phép nếu policy chứng minh đầy đủ điều kiện và không bỏ qua deny bắt buộc.

### Multi-tenant: tenantId là điều kiện nền tảng

Đối với tài nguyên riêng tư của SaaS, việc thiếu `resource.tenantId` thường khiến không thể xác minh ranh giới tenant. Không dùng `request.tenantId` hoặc “tenant đang active trong UI” như bằng chứng sở hữu; server phải lấy tenant **thực sự** của tài nguyên và so với membership/quan hệ hợp lệ.

Một tài khoản có role `tenant_admin` ở tenant A không được dùng quyền đó khi `resource.tenantId` thiếu hoặc nằm ở tenant B. Với chia sẻ xuyên tenant được sản phẩm cho phép, phải có policy chia sẻ rõ ràng — không coi việc thiếu tenant là cơ hội rẽ vào luồng chia sẻ mặc định.

## 9. Lỗi hệ thống, cache và khả năng phục hồi

**Fail closed** không có nghĩa “mọi lỗi phải trả 403”; nó nghĩa là **không thực thi hành động được bảo vệ khi không chứng minh được `Permit`**.

| Tình huống | Không được làm | Giải pháp an toàn |
| --- | --- | --- |
| PIP timeout khi tải ACL | Cho phép vì user đã đăng nhập | Retry có giới hạn nếu phù hợp; đánh giá lại hoặc từ chối/trả lỗi |
| Chính sách bị lỗi/`Indeterminate` | Đổi thành `Permit` | Không cấp quyền; ghi nhận sự cố |
| DB thiếu classification | Mặc định `internal` hoặc `public` | Không Permit khi phân loại là điều kiện bắt buộc |
| Cache có `Permit` cũ sau khi thu hồi role | Dùng như dự phòng khi nguồn chính lỗi | Revalidate version/TTL; nếu không xác minh được thì không cấp quyền |
| Đồng bộ nhóm chưa đủ | Mặc định user nằm trong group có quyền | Chỉ dùng dữ liệu nhóm đủ mới, tin cậy theo chính sách |
| Tài nguyên con mất quan hệ cha | Bỏ kiểm tra tenant/ACL cha | Coi quan hệ không xác định là điều kiện không thỏa/không thể đánh giá |
| Rule `Deny` bị lỗi đọc thuộc tính | Dùng một rule `Allow` khác để bỏ qua | Định nghĩa rõ combining algorithm và xử lý `Indeterminate` an toàn |

**Decision cache** và **attribute cache** phải có chính sách TTL, invalidation và độ tươi phù hợp. Khi thuộc tính bắt buộc không tải được, cache chỉ được dùng nếu **có thể chứng minh bản ghi còn hợp lệ theo cùng principal, action, resource, context và policy**, không phải vì cache đã từng trả `Permit`. Đối với thu hồi quyền yêu cầu hiệu lực tức thời, có thể phải bỏ cache hoặc xác nhận lại qua nguồn nhất quán.

## 10. Kiểm toán và quan sát tình trạng thiếu attribute

Các trường hợp thiếu dữ liệu có thể là lỗi tích hợp, dữ liệu không nhất quán hoặc dấu hiệu tấn công. Vì vậy, PEP/PDP nên ghi lại thông tin đủ để phân tích:

- `subjectId`, `action`, `resourceId`, `tenantId` (khi có thể ghi an toàn), phiên bản policy.
- Kết quả `Deny`/`Indeterminate`, mã lý do nội bộ, nhóm attribute thiếu (không nhất thiết là giá trị nhạy cảm).
- Nguồn PIP/DB, trạng thái timeout, version hoặc dấu thời gian truy vấn khi liên quan.
- Việc dùng decision cache/attribute cache và tình trạng revalidation.
- Sự kiện cố tình gửi `isAdmin`, `role`, `tenantId` giả trong payload và tần suất bất thường nếu quy trình phát hiện hỗ trợ.

Không ghi nguyên access token, secret, toàn bộ dữ liệu cá nhân hoặc tài liệu vào audit. Không trả cho client danh sách ACL, thông tin thành viên tenant hay lý do đủ chi tiết để dò tài nguyên ngoài phạm vi.

Một vài metric hữu ích: tỷ lệ `missing_required_attribute` theo action/PIP, số lần `invalid_attribute`, `PIP_timeout`, `policy_indeterminate`, tỷ lệ fail-closed và thời gian khôi phục dịch vụ. Cần giám sát riêng những thay đổi sau deploy policy hoặc migration schema vì chúng có thể khiến một thuộc tính mới thành bắt buộc nhưng hệ thống cũ chưa cấp.

## 11. Ma trận kiểm thử deny khi thiếu attribute

Không chỉ kiểm thử nhánh `Permit` với dữ liệu đầy đủ. Hãy chủ động xóa, làm sai, làm lỗi thời từng thuộc tính và kiểm tra rằng quyền không mở rộng:

| Kịch bản | Kỳ vọng |
| --- | --- |
| User chưa xác thực | Trả `401` hoặc tương đương; không tạo `Permit` |
| User đã xác thực, role `reader` tại tenant tài liệu, tài liệu `internal` hợp lệ | `Permit` theo chính sách ví dụ |
| `actorActive = false` | `Deny`; phân biệt với attribute thiếu |
| `actorActive = undefined` hoặc `null` | Không Permit; dữ liệu bắt buộc thiếu |
| `document.tenantId` bị xóa | Không Permit; không thay bằng tenant từ request |
| Membership ở tenant A, tài liệu thuộc tenant B | `Deny`, không truy cập chéo tenant |
| Role không được tải do PIP timeout | Không Permit; `Indeterminate` hoặc lỗi an toàn |
| Role là chuỗi lạ `"super_reader"` | Không Permit; không mặc định quy về admin |
| `classification` bị thiếu hoặc `null` | Không Permit; không coi là `internal` |
| Tài liệu `restricted`, role phù hợp nhưng thiếu MFA | Không Permit |
| Tài liệu `internal`, mọi điều kiện khác đủ, thiếu MFA | Có thể `Permit` vì nhánh này không yêu cầu MFA |
| MFA timestamp sai kiểu, `NaN`, ở tương lai hoặc quá hạn | Không Permit cho `restricted` |
| `approvalLimitMinor = 0` trong policy phê duyệt | Giữ giá trị `0` hợp lệ; các khoản dương không vượt qua kiểm tra hạn mức |
| `isOwner = false` có nguồn đáng tin | Không coi là thiếu; nhánh owner không thỏa |
| `ownerId` thiếu và code dùng `ownerId ?? subject.id` | Test phát hiện lỗi, không cho user trở thành owner mặc định |
| Missing field trong policy mới sau deploy | Các instance không tự Permit; có cảnh báo tích hợp/schema |
| `Permit` cache được làm nóng rồi ACL/role bị thu hồi | Không dùng quyết định cũ vượt giới hạn thu hồi đã cam kết |
| Gửi trực tiếp API bằng payload `isAdmin=true` | Không biến dữ liệu client thành attribute đáng tin |
| PIP thất bại đồng thời có route API khác phục vụ cùng resource | Mọi điểm thực thi đều tuân thủ chính sách an toàn tương đương |

### Câu hỏi tự đánh giá

**Câu 1.** Khi thiếu `document.classification`, một developer gán mặc định `"internal"` để user không bị lỗi đọc. Có an toàn không?

**Trả lời:** Không, nếu phân loại quyết định yêu cầu bảo vệ. Việc thiếu nhãn không phải bằng chứng tài liệu ít nhạy cảm; cần xác minh lại hoặc không cấp quyền.

**Câu 2.** API dựa vào `if (!approvalLimitMinor)` để báo thiếu hạn mức. Khi giá trị là `0`, kết luận đó có chính xác không?

**Trả lời:** Không. `0` là giá trị số hợp lệ. Cần kiểm tra `undefined`/`null`, kiểu `number` và giới hạn nghiệp vụ một cách riêng biệt.

**Câu 3.** PDP trả `Indeterminate` vì không tải được ACL. Có nhất thiết phải trả HTTP `403` không?

**Trả lời:** Không nhất thiết. Có thể trả lỗi an toàn như `503` tùy API và tình huống. Điều bắt buộc là **không thực thi hành động** như khi có `Permit`.

**Câu 4.** Tài liệu được xác minh chắc chắn `internal`, actor đủ role/membership, nhưng attribute MFA thiếu. Có bắt buộc từ chối theo mọi chính sách không?

**Trả lời:** Không. Nếu nhánh `internal` không cần MFA và mọi điều kiện bắt buộc khác đều đáp ứng, policy có thể `Permit`. Ngược lại, nếu phân loại cũng thiếu, không thể dùng nhánh đó.

**Câu 5.** Khi resource thuộc tenant B nhưng client chọn tenant A, hệ thống nên tin giá trị nào?

**Trả lời:** Thuộc tính tenant của **tài nguyên thật do server tải từ nguồn có thẩm quyền**, và phải so với membership/quyền của actor. Giá trị client chỉ là input yêu cầu, không phải bằng chứng phân quyền.

## 12. Checklist triển khai

- [ ] Có mô tả attribute **bắt buộc theo từng action/nhánh policy** và nguồn cấp đáng tin?
- [ ] Có phân biệt `missing`, `invalid`, `unavailable` và giá trị hợp lệ `false`/`0`?
- [ ] Có validate kiểu, enum, phạm vi tenant, độ tươi và quan hệ của dữ liệu trước khi đưa vào PDP?
- [ ] Có đảm bảo chỉ `Permit` hợp lệ mới khiến PEP thực thi?
- [ ] Có tránh dùng `??` hoặc default value để tự gán role, owner, tenant, classification thuận lợi?
- [ ] Có fail-closed khi PIP timeout, policy lỗi, cache cũ hoặc thiếu field bắt buộc?
- [ ] Có chính sách riêng cho public resource và các ngoại lệ đã xác minh, thay vì suy public từ thiếu metadata?
- [ ] Có audit/metric đủ để phát hiện tích hợp thiếu attribute sau migration/deploy?
- [ ] Có kiểm thử negative test: thiếu/null/sai kiểu/thay tenant/role/ACL/MFA?
- [ ] Có bảo đảm cùng policy tại mọi API, service, background job và điểm thực thi khác?

## 13. Kết luận

**Deny khi thiếu attribute** không phải quy tắc “cứ thiếu một trường bất kỳ là luôn trả 403”, mà là yêu cầu **không cấp quyền nếu thiếu hoặc không xác minh được thuộc tính thiết yếu cho quyết định đang áp dụng**. Giá trị `false` và `0` có thể hợp lệ; lỗi tải dữ liệu phải được phân biệt với dữ liệu thật sự không tồn tại; và `Indeterminate` không được vô tình trở thành `Permit`.

Trong hệ thống phân quyền an toàn, hãy xác thực principal, thu thập thuộc tính từ nguồn server đáng tin, kiểm tra action và resource thật, ràng buộc đúng tenant, áp dụng policy với điều kiện bắt buộc rõ ràng, thực thi tại PEP và audit các trường hợp thiếu dữ liệu. Làm đúng những bước này giúp tránh fail-open, leo thang đặc quyền, BOLA/IDOR và truy cập chéo tenant ngay cả khi một phụ thuộc dữ liệu hoặc dịch vụ phân quyền gặp sự cố.
