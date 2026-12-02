# Đã kiểm tra field-level: Checklist phân quyền đến từng trường dữ liệu trước production

Một API có thể kiểm tra đúng quyền `document:read` trên đúng tài liệu nhưng vẫn rò rỉ `personal_email`, `salary` hoặc `internal_notes` nếu phản hồi trả nguyên object từ cơ sở dữ liệu. Tương tự, người dùng có quyền sửa `title` có thể cố gửi thêm `ownerId`, `tenantId` hay `approvalStatus` trong JSON body; nếu server ghi toàn bộ body, họ có thể thay đổi thuộc tính quyết định quyền dù middleware đã cho phép action `document:update`.

Đó là lý do **field-level authorization** (phân quyền theo trường dữ liệu) phải là một mục kiểm tra riêng trước production. Nó trả lời hai câu hỏi:

1. **Đọc:** Subject có được nhận giá trị của **trường cụ thể** này, dưới dạng đầy đủ hay đã che, trên resource này, trong context hiện tại không?
2. **Ghi:** Subject có được **thay đổi trường cụ thể** này từ giá trị cũ sang giá trị mới, bằng action hiện tại và trong phạm vi được cấp không?

Bài thuộc chương **Checklist production** của mô-đun `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nó mở rộng phân quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, RBAC/ABAC, quyền đối tượng/tenant, kiểm tra tại server, quản lý chính sách, audit và kiểm thử lỗ hổng truy cập. **Được đọc một object không đồng nghĩa được đọc mọi field; được cập nhật object không đồng nghĩa được sửa mọi field.**

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **object-level** với **field-level authorization**, và phân biệt quyền đọc, quyền ghi, masking và quyền sử dụng trường trong filter/sort.
2. Lập inventory trường nhạy cảm, owner/scope, nguồn phân loại, policy và PEP tương ứng cho API, worker, export và các luồng tích hợp.
3. Phòng ngừa mass assignment, over-posting, excessive data exposure, GraphQL overfetching, bypass qua field lồng nhau và rò rỉ gián tiếp qua search/count/error.
4. Thiết kế hợp đồng cho phép **chỉ những field đã được cấp quyền rõ ràng**, từ chối field lạ và bảo vệ các chuyển trạng thái nhạy cảm.
5. Thực thi ở server theo RBAC/ABAC, tenant, đối tượng, trạng thái, chính sách và nghĩa vụ masking/audit; tránh cache/TOCTOU làm mất hiệu lực.
6. Tạo bằng chứng kiểm thử âm tính và tiêu chí **go/no-go** trước khi đánh dấu checklist production hoàn thành.

## 1. Field-level authorization nằm ở đâu trong mô hình phân quyền?

Xét một request:

```text
subject  = user:u_editor, role=project_editor@t_red/p_alpha
action   = document:read hoặc document:update_metadata
resource = document:doc_17, tenant=t_red, project=p_alpha
context  = session assurance, status, classification, purpose...
field    = personal_email / owner_id / title / internal_notes
```

Khi đánh giá object-level, hệ thống hỏi liệu `u_editor` có được thực hiện action trên `doc_17`. Khi đánh giá field-level, hệ thống hỏi thêm **có được xem/sửa từng phần dữ liệu trong object hay không**. Có thể mô hình hóa field như một phần của resource (`document:doc_17/field:personal_email`) hoặc như một thuộc tính mục tiêu trong authorization request; điều quan trọng là **hợp đồng và enforcement nhất quán**.

```mermaid
flowchart TD
    U[Subject + trusted session] --> R[Resolve resource / tenant / ACL]
    R --> O{Object action Permit?}
    O -- Không --> X[Chặn toàn bộ request]
    O -- Có --> F[Field-policy evaluation]
    F --> D{Field action + obligations?}
    D -- Deny / error --> E[Ẩn, từ chối hoặc chặn thay đổi]
    D -- Permit --> S[Chỉ đọc/ghi field được phép]
    S --> A[Audit outcome]
```

### 1.1. Những kết quả cần phân biệt

| Kiểm tra | Cho phép điều gì? | Không tự cho phép điều gì? |
| --- | --- | --- |
| `document:read` | Đọc tài liệu trong scope theo policy object | Đọc `salary`, `secret_token` hay `internal_notes` |
| `document:update_metadata` | Sửa metadata có scope rõ | Chuyển chủ sở hữu, đổi tenant, hạ classification |
| `document.field:read:email` | Đọc email trong tài liệu cụ thể | Export danh sách email của cả tenant |
| `document.field:write:title` | Thay tiêu đề theo điều kiện | Thay `ownerId` bằng mass assignment |
| `report:export` | Tạo export cho tài nguyên được cấp | Xuất mọi column hoặc bypass masking |
| `audit:query` | Truy vấn event thuộc phạm vi được cấp | Xem token/secret hoặc dữ liệu tenant khác |

Không nhất thiết sản phẩm phải dùng đúng những tên permission minh họa. Một hệ thống có thể biểu diễn `field:read`, `field:update`, projection policy hoặc obligation. Dù cách biểu diễn nào, **trạng thái “object Permit” không phải kết luận cho từng field nhạy cảm**.

### 1.2. Field-level có ba chiều quyền khác nhau

Một trường có thể:

- **Đọc giá trị:** trả nguyên giá trị trong API, UI, export hoặc webhook.
- **Ghi/chỉnh sửa:** thay đổi giá trị đã lưu, kể cả đưa về `null`, xóa hoặc chuyển owner.
- **Sử dụng để truy vấn:** lọc, sắp xếp, tìm kiếm, group-by hoặc tính count theo giá trị đó.

Ví dụ user không được đọc `medical_status` nhưng vẫn được tìm `?medical_status=positive` sẽ có thể suy ra thông tin thông qua danh sách ID, số lượng kết quả hoặc thời gian phản hồi. Vì thế chính sách **field-level read** và chính sách **field usage** cần được thiết kế rõ thay vì chỉ loại trường khỏi JSON response.

## 2. Điều kiện tiên quyết: Danh mục field và phân loại dữ liệu

Checklist production không thể đánh dấu đạt nếu nhóm phát triển chưa biết những trường nào tồn tại và mức nhạy cảm của chúng. Một inventory mẫu:

| Resource/field | Phân loại minh họa | Đọc | Ghi | Ghi chú |
| --- | --- | --- | --- | --- |
| `document.title` | Thông thường | Member có `document:read` | Editor khi `draft` | Có thể nằm trong search result |
| `document.description` | Thông thường | Member có quyền đọc | Editor khi `draft` | Có thể chứa PII do nhập tự do |
| `document.ownerId` | Nhạy cảm về quyền | Người có quyền xem metadata | Chỉ action `transfer_ownership` | Thay đổi có thể trao thêm quyền |
| `document.tenantId` | Ranh giới bảo mật | Metadata giới hạn | Không qua generic PATCH | Chuyển tenant là workflow riêng |
| `document.classification` | Thuộc tính bảo vệ | Theo policy | Chỉ role có quyền tái phân loại | Cấm hạ cấp tùy ý |
| `document.internalNotes` | Nội bộ | Reviewer được phân quyền | Reviewer có quyền field write | Không tự trả cho viewer |
| `report.personalEmail` | PII | Viewer có điều kiện hoặc masking | Chủ thể/workflow được phê duyệt | Export phải giữ nghĩa vụ masking |
| `report.salary` | Nhạy cảm | HR/finance theo scope | Workflow payroll riêng | Không gửi qua generic data API |
| `user.mfaSettings` | Security-critical | Chỉ metadata tối thiểu | Endpoint/step-up riêng | Không lộ seed/secret |
| `roleAssignment.role` | Security-critical | Theo quyền xem role | `role_assignment:grant/revoke` | Chặn tự cấp role đặc quyền |
| `auditEvent.actorRef` | Dữ liệu kiểm toán | Auditor đúng tenant/scope | Append do hệ thống | Không cho người bị điều tra sửa |

Các phân loại và role trong bảng **chỉ minh họa**: hệ thống thật cần căn cứ vào data classification, yêu cầu pháp lý và hợp đồng sản phẩm.

### 2.1. Field inventory cần có những thuộc tính nào?

Với mỗi field cần tối thiểu:

1. **Tên canonical và đường dẫn:** ví dụ `document.internalNotes`, `customer.contacts[*].email`.
2. **Kiểu và cấu trúc:** string, object, array, map, enum; nullable hay required.
3. **Nguồn dữ liệu:** DB, derived field, third-party enrichment, secret manager.
4. **Phân loại bảo vệ:** public, internal, restricted hoặc taxonomy nội bộ.
5. **Policy owner:** đội quyết định ai được đọc/ghi và điều kiện kiểm soát.
6. **Đối tượng/tenant owner:** parent resource, ranh giới tenant/project.
7. **Hành động:** read, export, write, transfer, redact, declassify, filter/search.
8. **Nghĩa vụ:** mask, omit, step-up, approval, audit, retention.
9. **Bề mặt xuất hiện:** API detail/list/search, GraphQL, CSV/PDF, log, cache, webhook, worker.
10. **Bằng chứng:** test ID, PEP chịu trách nhiệm, schema/version và ngày review.

**Bẫy quan trọng:** Một trường mới có tên `debugInfo` hoặc `metadata` có thể chứa nội dung nhạy cảm dù chưa được phân loại. **Field chưa phân loại/unknown phải mặc định không tự được xuất hoặc cập nhật**; cần owner quyết định.

### 2.2. Nested field và đường dẫn chuẩn hóa

Các payload lồng nhau thường bị bỏ sót:

```json
{
  "title": "Báo cáo quý",
  "contacts": [
    { "name": "An", "personalEmail": "an@example.test" }
  ],
  "metadata": {
    "security": { "classification": "restricted" }
  }
}
```

Nếu chỉ cấm key cấp đầu `classification`, client có thể cập nhật `metadata.security.classification` hoặc đường dẫn tương đương trong JSON Patch. Cần có **canonical field paths** và schema xác thực cho nested object/array/map, giới hạn độ sâu và số lượng thao tác; không coi dấu chấm trong key, JSON Pointer escape hay array index là chi tiết có thể bỏ qua.

Đừng tự viết parser đường dẫn bằng nối chuỗi tùy tiện. Sử dụng thư viện/schema được review với quy tắc canonicalization rõ, chống key nguy hiểm như `__proto__`, `constructor` hoặc `prototype` khi merge object ở JavaScript. Với map có key động, phải định nghĩa cách ánh xạ key về permission; không áp `metadata:*` chung chỉ vì không liệt kê hết key.

## 3. Các lỗ hổng thường khiến field-level thất bại

### 3.1. Excessive data exposure: Trả nguyên database entity

```ts
// SAI: quyền đọc document không có nghĩa được xem mọi property.
const doc = await repository.findById(documentId);
await authorize(actor, "document:read", doc);
return res.json(doc);
```

Nếu object chứa `internalNotes`, `salary`, `apiKeyHash` hay `securityFlags`, serializer có thể vô tình đưa chúng vào response. Ẩn field bằng CSS hoặc không render ở frontend **không chặn** user gọi API trực tiếp. Thêm field mới vào DB có thể tự làm mở rộng dữ liệu trả về nếu dùng `res.json(doc)` hoặc object spread.

**Kiểm soát:** mapping DTO/output projection theo **allowlist field** và chính sách từng field; không serialize nguyên entity. Cẩn thận với nested DTO, debug endpoint, error object và schema serialization tự động.

### 3.2. Mass assignment/over-posting: Ghi toàn bộ body

```ts
// SAI: body có thể chứa ownerId, tenantId, classification, permissions.
await authorize(actor, "document:update_metadata", document);
await repository.update(document.id, req.body);
```

User gửi `{"title":"Hợp lệ","ownerId":"u_attacker","tenantId":"t_blue"}`. Dù policy đã Permit hành động cập nhật metadata, nếu ORM/builder chấp nhận các trường ngoài danh sách, dữ liệu bảo mật bị thay đổi. Hậu quả có thể là **leo thang quyền qua owner**, **vượt tenant**, **hạ classification** hoặc thay đổi luồng phê duyệt.

**Kiểm soát:** input DTO/schema **strict**, reject unknown fields; field write policy tách khỏi generic update; thao tác thay owner/tenant/role/status đặc quyền phải có command/action riêng.

### 3.3. Masking chỉ có trên UI hoặc một endpoint

`GET /reports/r_7` có masking, nhưng `GET /reports`, `POST /exports`, webhook hoặc endpoint admin trả cùng field thô. Một policy field-level chỉ tồn tại ở frontend không bảo vệ tất cả đường sử dụng dữ liệu.

**Kiểm soát:** chia sẻ định nghĩa field policy, enforcement trong service/serialization/export pipeline, test mọi entry point; tuy nhiên vẫn kiểm tra nghĩa vụ ở điểm trả dữ liệu cụ thể vì mỗi định dạng có cách lộ khác nhau.

### 3.4. GraphQL query lồng nhau

```graphql
query {
  document(id: "doc_17") {
    id
    title
    owner {
      email
      mfaSettings
    }
    auditHistory {
      actorIp
    }
  }
}
```

GraphQL schema có thể cho phép query những field nested mà UI thông thường không chọn. Chỉ authorize root `document` là chưa đủ: resolver/field policies cần kiểm soát `owner.email`, `mfaSettings` và `auditHistory.actorIp`. Schema introspection và query validation **không thay thế** kiểm tra quyền field-level.

### 3.5. Side channel qua search, filter, count, sort

Ẩn `salary` khỏi response nhưng cho phép filter `salary > 100000` sẽ tiết lộ nhóm cá nhân có mức lương cao, nhất là khi kết hợp count/pagination. Tương tự, sort theo `risk_score` hoặc thông báo lỗi “email này đã tồn tại trong tenant X” có thể tiết lộ dữ liệu.

**Kiểm soát:** phân quyền `field:filter`, `field:sort`, `field:aggregate` nếu những thao tác này có thể rò thông tin; giới hạn khả năng suy diễn qua count, error, timing và truy vấn tổ hợp theo mô hình đe dọa. Không tuyên bố “đã ẩn field” chỉ vì JSON không có key.

### 3.6. Derived fields và dữ liệu biến đổi

`ageFromDateOfBirth`, `totalCompensation`, `hasOutstandingDebt` hoặc `riskCategory` có thể tiết lộ dữ liệu gốc. Chính sách cần đánh giá **mức nhạy cảm của giá trị suy ra**, không tự cho derived field là public vì không trùng tên field gốc.

### 3.7. Caching, worker và token ủy nhiệm

Nếu một cache key không gắn **field projection, subject/tenant, policy revision và context liên quan**, response gồm field nhạy cảm từ user có quyền có thể được trả lại cho user không có quyền. Một worker chạy bằng service account cũng có thể xuất file thô vì không áp field-level nghĩa vụ của user khởi tạo.

**Kiểm soát:** cache response theo projection/authority phù hợp hoặc cache data thô chỉ ở vùng tin cậy rồi **lọc lại lúc xuất**; worker nhận actor/delegation đã xác minh và thực thi field policy; download endpoint kiểm tra lại quyền trên artifact và nội dung phát hành.

## 4. Thiết kế mô hình quyền field-level theo RBAC/ABAC/tenant

Một quyết định field-level có thể biểu diễn:

```text
authorizeField(
  subject,
  action = document.field:read | document.field:write,
  resource = document:doc_17 / field:internalNotes,
  context = {
    tenant, project, status, classification,
    purpose, sessionAssurance, proposedValue
  }
)
-> Permit | Deny | NotApplicable | Indeterminate
   + obligations nếu Permit
```

### 4.1. Ví dụ policy matrix

| Chủ thể | `title` đọc/ghi | `internalNotes` đọc/ghi | `ownerId` đọc/ghi | `personalEmail` đọc/ghi |
| --- | --- | --- | --- | --- |
| Viewer trong đúng project | Đọc / Không | Không / Không | Đọc metadata / Không | Che / Không |
| Editor trong đúng project | Đọc / Ghi nếu draft | Không / Không | Đọc metadata / Không | Che / Không |
| Reviewer được cấp scope | Đọc / Không | Đọc / Ghi theo workflow | Đọc / Không | Che / Không |
| Owner được ủy quyền | Đọc / Ghi theo rule | Theo classification | Đọc / Chỉ qua transfer flow | Theo policy |
| Tenant admin | Theo scope | Theo policy, không tự mặc định full read | Đọc / Có thể bị chặn self-transfer | Theo policy và nghĩa vụ |
| Service export | Theo delegated scope | Không mặc định | Theo thiết kế output | Chỉ dạng masking được phê duyệt |

Các quyết định minh họa không phải quy tắc có tính phổ quát. Một tenant admin cũng có thể **không được** đọc trường chứa dữ liệu cá nhân nhạy cảm nếu vai trò quản trị chỉ phục vụ cấu hình tenant.

### 4.2. Thứ tự áp dụng bảo vệ

Một phương pháp dễ review:

1. Xác minh subject và tenant/identity context.
2. Resolve resource thực, owner, classification và trạng thái từ nguồn đáng tin.
3. Kiểm tra **object-level action**.
4. Xác định danh sách field được yêu cầu/đề xuất thay đổi.
5. Với **mỗi field**, kiểm tra quyền field action + ABAC conditions; áp hard guardrail tenant, classification và policy denial.
6. Kiểm tra obligations: masking, MFA/step-up, approval, audit.
7. Chỉ trả những field hợp lệ hoặc commit những thay đổi đã được phép.

Một `Permit` của RBAC cho `document:read` không được vượt `Deny` bắt buộc trên `salary` hay guardrail tenant. Với lỗi PDP hoặc thiếu classification, không được “coi là field public”. **Explicit Permit only**.

### 4.3. Field-level write có thể phụ thuộc giá trị cũ và mới

Ví dụ chỉ `security_reviewer` được **hạ** classification từ `restricted` sang `internal` sau approval; nhưng editor thường có thể **nâng** classification từ `internal` lên `restricted`. Vì vậy chỉ kiểm tra “có quyền write field classification” có thể quá rộng. Policy cần xét:

```text
resource.classification_before = "restricted"
proposed.classification_after  = "internal"
actor.role                    = "project_editor"
action                        = "document:declassify"
=> Deny
```

Tương tự, owner transfer, thay `approvedBy`, `legalHold`, `paymentAccount` hoặc `role` thường cần **action riêng** và kiểm tra state transition; không chỉ nhìn field name.

## 5. API đọc: Chỉ trả projection đã được cấp quyền

Ví dụ hợp đồng đọc tài liệu:

```http
GET /documents/doc_17?fields=id,title,ownerId,internalNotes
Authorization: Bearer <access-token>
```

Server không thể tin việc client chỉ chọn các field được phép. Có thể dùng một trong hai hợp đồng:

- **Strict explicit selection:** Nếu client yêu cầu một field không có quyền, trả `403` (hoặc lỗi phù hợp để tránh tiết lộ resource) và không trả bất kỳ field nào. Cách này dễ test với dữ liệu nhạy cảm.
- **Server-defined filtered projection:** Trả subset được cấp quyền theo schema và quy tắc sản phẩm, không đưa field bị cấm vào output. Cần quy định rõ sự khác nhau giữa **không có quyền**, **null thật** và **field không tồn tại**; không để thông tin nhạy cảm lộ qua metadata/error.

Với cả hai cách, **projection phải được xây ở server dựa trên chính sách**. Một response có field được masking (ví dụ `a***@example.test`) vẫn là một quyết định cho phép phát hành dữ liệu đã biến đổi, không phải mặc định công khai.

### 5.1. Ví dụ TypeScript: Projection cho field read

Mã dưới đây là **pseudocode** dùng tên kiểu/hàm minh họa. Các đối tượng `documentStore`, `authorization` và `fieldRegistry` cần được hiện thực theo hệ thống thực.

```ts
type DocumentViewField = "id" | "title" | "ownerId" | "personalEmail";

type AuthzEffect = "Permit" | "Deny" | "Indeterminate" | "NotApplicable";
type FieldReadDecision =
  | { effect: "Permit"; transform: "raw" | "mask_email"; policyRevision: string }
  | { effect: Exclude<AuthzEffect, "Permit"> };

async function getDocumentProjection(
  principal: VerifiedPrincipal,
  documentId: string,
  untrustedFields: unknown
): Promise<Record<string, unknown>> {
  const requested: DocumentViewField[] =
    fieldRegistry.parseStrictReadSelection(untrustedFields);
  const doc = await documentStore.findInAuthorizedTenant({
    id: documentId,
    tenantId: principal.activeTenantId
  });
  if (!doc) throw new NotFound();

  const objectDecision = await authorization.evaluateObject({
    subject: principal,
    action: "document:read",
    resource: doc
  });
  if (objectDecision.effect !== "Permit") throw new Forbidden();

  const result: Record<string, unknown> = {};
  for (const field of requested) {
    // PDP errors and malformed responses must not become Permit.
    const decision: FieldReadDecision = await authorization.evaluateField({
      subject: principal,
      action: "document.field:read",
      resource: doc,
      field
    });
    if (decision.effect !== "Permit") throw new Forbidden();

    const raw = fieldRegistry.readTrustedValue(doc, field);
    result[field] = decision.transform === "mask_email"
      ? maskEmail(raw)
      : raw;
  }
  return result; // Never spread doc into this DTO.
}
```

**Những điều bắt buộc khi triển khai:**

- `parseStrictReadSelection` chỉ cho tên field trong registry; reject nested/unknown field không hỗ trợ, duplicate hay payload quá lớn. Field được thêm vào DB **không** tự xuất hiện trong output.
- `findInAuthorizedTenant` dùng tenant đã xác minh; việc nạp dữ liệu có thể cần tối ưu projection để hạn chế giữ field nhạy cảm trong memory.
- `evaluateField` cần ràng buộc decision với đúng resource, tenant, action, field, revision và context; không tin response không đúng schema.
- `maskEmail` minh họa nghĩa vụ biến đổi; với trường nhạy cảm hơn, có thể phải **omit hoàn toàn**. Masking cần được test trên dữ liệu cạnh biên (null, Unicode, nhiều định dạng, array).
- Không ghi toàn bộ `doc` hoặc `result` vào log nếu chúng chứa PII; audit giữ metadata quyết định và trạng thái thực thi theo policy.
- Ví dụ dùng strict selection. Nếu sản phẩm chọn filtered projection, cần chính sách trả subset được thiết kế rõ; không lặng lẽ nuốt lỗi PDP thành một `Permit`.

### 5.2. Áp dụng với list, search và export

Với `GET /documents`, cần kiểm tra quyền **từng object** hoặc dùng query được chứng minh tương đương với policy; sau đó áp field projection cho mỗi item. Không lấy 100 object thô rồi gửi cho client với hy vọng UI chỉ render `title`.

Với export CSV/PDF:

1. Xác minh actor, tenant và quyền `report:export`.
2. Kiểm tra từng record và từng column/field được xuất.
3. Áp masking/aggregation phù hợp trước khi tạo artifact có thể tải.
4. Không lưu artifact thô không kiểm soát rồi chỉ mask ở trang download.
5. Kiểm tra riêng quyền **tải artifact** và thời hạn hiệu lực, scope và chủ thể được nhận.
6. Lưu audit job, số item/field được xử lý và kết quả; không ghi dữ liệu thô vào log.

Đừng quên webhook, email notification, audit dashboard và error/debug response: chúng cũng là **đường xuất dữ liệu**.

## 6. API ghi: Chặn mass assignment và đánh giá từng trường thay đổi

Một quy trình cập nhật an toàn không bắt đầu bằng `repository.update(id, req.body)`. Nó bắt đầu bằng **parse command đúng action** rồi kiểm tra quyền đối với **tập thay đổi được đề xuất**.

### 6.1. Phân biệt ba lệnh có mức quyền khác nhau

```text
PATCH /documents/doc_17/metadata
  action = document:update_metadata
  allowed candidates = title, description

POST /documents/doc_17/transfer-ownership
  action = document:transfer_ownership
  required approval = policy dependent

POST /documents/doc_17/declassify
  action = document:declassify
  required approval / audit = policy dependent
```

Đây chỉ là ví dụ thiết kế API. Có thể dùng một endpoint chung với command type nhưng phải xác minh **action của từng command/field**, không cho generic update mở rộng quyền thông qua payload.

### 6.2. Ví dụ TypeScript: Strict patch và kiểm tra trước commit

```ts
type MetadataPatch = {
  title?: string;
  description?: string | null;
};
type EditableField = keyof MetadataPatch;

async function updateDocumentMetadata(
  principal: VerifiedPrincipal,
  documentId: string,
  rawBody: unknown
): Promise<void> {
  // Reject unknown fields, nested objects, non-string title và key nguy hiểm.
  // Chỉ nhận title/description; ownerId/tenantId/classification không hợp lệ.
  const patch: MetadataPatch = parseStrictMetadataPatch(rawBody);
  const requestedFields = Object.keys(patch) as EditableField[];
  if (requestedFields.length === 0) throw new BadRequest("Empty patch");

  const original = await documents.findInAuthorizedTenant({
    id: documentId,
    tenantId: principal.activeTenantId
  });
  if (!original) throw new NotFound();

  const objectDecision = await authorization.evaluateObject({
    subject: principal,
    action: "document:update_metadata",
    resource: original
  });
  if (objectDecision.effect !== "Permit") throw new Forbidden();

  // Field write là decision riêng; giá trị null cũng là thay đổi.
  for (const field of requestedFields) {
    const fieldDecision = await authorization.evaluateField({
      subject: principal,
      action: "document.field:write",
      resource: original,
      field,
      before: original[field],
      after: patch[field],
      context: { operation: "document:update_metadata" }
    });
    if (fieldDecision.effect !== "Permit") throw new Forbidden();
    await obligations.requireSatisfied(fieldDecision.obligations);
  }

  await database.transaction(async tx => {
    const current = await tx.documents.requireForUpdate(
      documentId, principal.activeTenantId
    );
    // Recheck authoritative resource/role/policy revisions; if changed,
    // abort/re-authorize rather than relying on stale Permit.
    await authzConsistency.requireStillValid({
      principal, original, current, requestedFields
    });
    await tx.documents.updateOnlyAllowedFields(current.id, patch);
    await tx.audit.append({
      eventType: "document.metadata_updated",
      actorId: principal.id,
      tenantId: current.tenantId,
      documentId: current.id,
      changedFields: requestedFields
      // No raw PII/secret field values in audit.
    });
  });
}
```

**Giới hạn và lưu ý:**

1. `parseStrictMetadataPatch` phải là **runtime schema validation** (unknown keys = lỗi). Kiểu TypeScript không chặn client gửi field ngoài cấu trúc. Cần kiểm tra payload JSON trùng key và dạng canonical nếu parser/proxy khác cách diễn giải.
2. `Object.keys(patch)` ở đây chỉ an toàn vì parser strict đã loại unknown/prototype keys và chuẩn hóa input. Với JSON Patch/JSON Merge Patch phải áp luật tương ứng, không tái dùng parser này.
3. Điều kiện `fieldDecision.effect === "Permit"` chỉ là điều kiện cần; cần validate integrity, policy revision, obligations và phiên theo mô hình đã chọn.
4. `authzConsistency.requireStillValid` là hợp đồng triển khai cụ thể. Lock trên document **không tự bảo vệ** role/tenant membership/policy nằm ở store khác. Nếu có yêu cầu revoke tức thì, cần cơ chế revision/epoch hoặc transaction/coordination tương ứng.
5. `updateOnlyAllowedFields` phải có whitelist ở repository và không dùng spread toàn bộ payload vào model. Nếu update đồng thời có nhiều field, xử lý tính nguyên tử theo hợp đồng: không được commit một phần trái mong đợi.
6. Action `document:update_metadata` không cho chuyển owner, tenant hay classification. Với các action đó, phải kiểm tra giá trị cũ/mới, target identity, separation of duties và approval riêng.
7. Thao tác logging/audit bắt buộc phải được bảo đảm phù hợp với transaction hoặc outbox. Không tuyên bố event đã tới SIEM chỉ vì outbox vừa commit.

### 6.3. PUT, PATCH, null và omitted có nghĩa khác nhau

Một loạt lỗi xuất hiện khi chương trình không phân biệt:

| Payload | Ý nghĩa có thể có | Cần xem xét |
| --- | --- | --- |
| Không có `description` | Không thay đổi (theo JSON merge/command contract) | Không tự xóa description |
| `"description": null` | Xóa giá trị (nếu schema cho phép) | Vẫn cần quyền write field |
| `"description": ""` | Đặt chuỗi rỗng | Validate nghiệp vụ |
| `"ownerId": null` | Có thể xóa owner hoặc thay ownership | Không thuộc metadata update |
| `"members": []` | Có thể xóa toàn bộ thành viên | Action quản lý thành viên riêng |
| JSON Patch `remove /classification` | Xóa field bảo mật | Reject ngoài action đặc quyền |

Với `PUT` thay toàn bộ object, phải định nghĩa cách xử lý field mà caller **không được đọc hoặc ghi**: không thể lấy payload thiếu field bảo mật rồi ghi đè chúng thành null; có thể dùng command API tách biệt hoặc merge trên server giữ nguyên field không được ủy quyền. Khi áp JSON Patch, phải chuẩn hóa và kiểm tra từng path `add/remove/replace/move/copy/test`, cả **nguồn lẫn đích** của `move/copy`.

### 6.4. Bulk update và nested array

Ví dụ `PATCH /users/bulk` thay email cho 100 người. Một `Permit` cho user đầu tiên **không** áp cho 99 user còn lại. Tương tự, cập nhật `contacts[3].email` cần xác minh phần tử thực, owner/tenant của contact, field action và invariant sau thay đổi; không chỉ tìm string `"email"` trong key.

Chọn rõ semantics:

- **All-or-nothing:** validate và authorize tất cả rồi mới commit (trong transaction hoặc workflow đảm bảo tương đương).
- **Partial:** mỗi item có kết quả riêng, không để lộ dữ liệu của item không được phép; audit chính xác các item đã thay đổi.

## 7. Chặn các đường bypass ngoài endpoint thông thường

Một lần kiểm tra field-level chỉ ở controller sẽ không bảo vệ hệ thống nếu đường khác vẫn đọc/ghi object trực tiếp.

```mermaid
flowchart LR
    HTTP[REST / GraphQL] --> DOMAIN[Domain service]
    BATCH[Batch / Bulk] --> DOMAIN
    WORKER[Queue / Worker] --> DOMAIN
    ADMIN[Admin / Support tools] --> DOMAIN
    DOMAIN --> POLICY[Field authorization / obligations]
    POLICY --> REPO[Trusted repository / output projection]
    REPO --> DB[(Resource store)]
    REPO --> EXPORT[JSON / CSV / Webhook / Download]
```

### 7.1. API, GraphQL, SDK và admin console

- **REST:** detail, list, search, patch, update, export, admin/debug endpoints.
- **GraphQL:** nested resolver, alias, fragment, field arguments, mutations, introspection không làm thay đổi quyền.
- **RPC/service-to-service:** service caller có identity riêng nhưng không tự nhận quyền xem field của user cuối.
- **Admin/support:** có thể cần truy cập có giám sát cho một số field, không được ngầm bypass tenant và masking.
- **SDK:** dùng cùng API nghĩa là phải chịu cùng server policy; không kiểm soát bằng việc ẩn phương thức trong client SDK.

### 7.2. Background jobs, notification và export

Worker nhận job chứa `actorId`, `tenantId`, `fieldNames`, danh sách object; các giá trị này phải được lấy từ **bản ghi job đáng tin hoặc grant đã ký/được xác minh**, không từ message tự khai. Khi thực thi phải tuân thủ policy được giao và cam kết nhất quán/revoke.

Email notification/webhook có thể lộ field gián tiếp:

```json
{
  "event": "document.updated",
  "documentId": "doc_17",
  "changes": {
    "personalEmail": "private@example.test",
    "internalNotes": "internal-only"
  }
}
```

Nếu recipient không được xem hai field trên, event payload là đường rò rỉ. Cần có **outbound event schema** và projection/masking theo người nhận hoặc theo loại tích hợp, không gửi nguyên row đã thay đổi.

### 7.3. Dữ liệu log, analytics và cache

Không ghi raw `req.body` hoặc `doc` vào application logs để debug vì có thể bao gồm field mà người đọc log không được xem. Analytics/tracing có thể trở thành bản sao thứ hai của dữ liệu nhạy cảm. Hãy phân quyền pipeline, hạn chế payload/attributes và kiểm tra retention.

CDN cache hoặc shared response cache phải không phục vụ projection của admin cho viewer. Cache key và scope có thể bao gồm subject/tenant, field selection, policy/attribute revisions, masking mode hoặc áp lọc sau cache trong một boundary tin cậy đã được chứng minh an toàn.

## 8. Field-level, multi-tenant và ABAC: Những bất biến không được bỏ

Trước khi field policy chạy, **resource phải thuộc phạm vi user được xem**, trừ delegation hợp lệ. Không có quyền chéo tenant chỉ vì field được đánh dấu `public` trong một object chưa public.

**Bất biến gợi ý:**

1. **Object first:** `Deny` ở object-level thì mọi field action phải bị chặn.
2. **Tenant isolation:** role ở tenant A không cấp read/write cho field của object tenant B.
3. **No implicit fields:** field mới/unknown không tự đọc/ghi được.
4. **No read→write escalation:** quyền đọc field không cho quyền sửa field.
5. **No metadata bypass:** generic patch không đổi tenant/owner/ACL/classification/approval.
6. **No downgrade without authority:** chuyển dữ liệu từ `restricted` sang `public` cần action và approval riêng khi policy yêu cầu.
7. **Mandatory obligations:** masking/step-up/audit bắt buộc không được bỏ qua trên mọi đường xuất/ghi.
8. **Fail closed:** `Deny`, final `NotApplicable`, `Indeterminate`, lỗi PDP/PIP hoặc missing facts không tạo `Permit`.
9. **Version integrity:** không dùng projection/`ALLOW` cache stale vượt cam kết policy/revoke.
10. **No hidden side-channel:** filter/sort/count/derived field không được làm lộ field ngoài quyền theo threat model.
11. **Field change atomicity:** field được phép không trở thành cơ hội commit thêm field trái quyền trong cùng request.
12. **Audit truthfulness:** log phân biệt field quyết định, masking, rejected attempt và side effect thực.

### 8.1. Không để thay đổi dữ kiện sau khi check làm mất quyền

Ví dụ:

```text
T0: resource.classification=internal -> editor được sửa title.
T1: security reviewer nâng classification=restricted.
T2: editor dùng Permit cũ để ghi title sau khi chính sách cấm sửa.
```

Nếu business yêu cầu quyết định theo trạng thái mới, phải kiểm tra version/điều kiện lúc commit và đánh giá lại khi stale. Tương tự, subject có thể bị revoke role sau khi PDP trả `Permit`; cần cơ chế consistency đã định, không giả định lock resource giải quyết mọi thay đổi quyền.

### 8.2. Trường mã hóa không thay thế phân quyền

Mã hóa dữ liệu giúp bảo vệ khi storage bị truy cập trái phép; nhưng một service có khóa giải mã vẫn có thể trả plaintext cho client không có quyền nếu thiếu field-level PEP. Phân quyền truy cập key và chính sách decrypt có thể là tầng kiểm soát bổ sung, **không tự thay thế** phân quyền ở API nghiệp vụ.

## 9. Ma trận kiểm thử field-level trước production

Test phải xác nhận **response, trạng thái DB, file/export và side effect**, không chỉ HTTP status.

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| F01 | Viewer đọc `title` của document cùng project | Chỉ trả field được phép |
| F02 | Viewer yêu cầu `internalNotes` | Không lộ field/value dù qua query param hoặc GraphQL |
| F03 | Viewer nhận response document có `personalEmail` | Che/omit đúng policy, không trả raw |
| F04 | Editor đổi `title` của document draft | Thành công nếu object và field đều Permit |
| F05 | Editor gửi `title` cùng `ownerId` trong PATCH | Reject hoặc không commit bất kỳ field cấm theo hợp đồng |
| F06 | Editor gửi `tenantId`/`classification` ở nested object | Reject, tenant/classification không đổi |
| F07 | User dùng role `t_red` đọc field object `t_blue` | Không rò dữ liệu chéo tenant |
| F08 | Editor p_alpha sửa field của document p_beta | Không commit, DB nguyên trạng |
| F09 | Unknown field mới xuất hiện trong entity | Không được serialize/gán qua generic update |
| F10 | `description` missing so với `null` trong patch | Đúng semantics, null vẫn phải có quyền write |
| F11 | JSON Patch `move/copy/remove` trên field cấm | Reject cả source/destination nguy hiểm |
| F12 | GraphQL nested `owner.email`, `auditHistory.actorIp` | Resolver áp policy; không lộ qua alias/fragment |
| F13 | Search filter/sort/count theo field bị cấm | Chặn hoặc áp điều kiện chống suy diễn theo policy |
| F14 | Export trộn 9 report được đọc và 1 report trái quyền | Không xuất item/field cấm |
| F15 | Worker/export dùng service credential rộng | Vẫn tuân actor, tenant, delegated scope và masking |
| F16 | Cache chứa projection của admin, viewer đọc lại | Không lộ field do sai key hoặc stale authority |
| F17 | PDP/attribute provider timeout | Không trả raw/không commit field trái quyền |
| F18 | Policy Permit nhưng handler masking/audit lỗi | Không công bố dữ liệu thô / không commit nếu bắt buộc |
| F19 | Classification/role thay đổi giữa check và commit | Không dùng Permit cũ trái consistency contract |
| F20 | PATCH nhiều field, một field Deny | Tuân hợp đồng all-or-nothing/partial, không có cập nhật trái phép |
| F21 | Webhook và notification có field nhạy cảm | Recipient không nhận field ngoài quyền |
| F22 | Role có quyền read field nhưng không write field | Không ghi qua PUT/PATCH/GraphQL/batch |
| F23 | Admin/support xem field tenant khác | Không mặc định vượt tenant; cần scope/approval riêng |
| F24 | Error/debug/tracing khi truy cập field cấm | Không đưa giá trị field vào response hoặc log không được phép |

### 9.1. Ví dụ test TypeScript: Read không được lộ field cấm

Các helper trong ví dụ là **pseudocode kiểm thử**, cần thay bằng fixture và API của dự án:

```ts
test("viewer không nhận internalNotes qua detail API", async () => {
  const { viewer, document, api } =
    await fixtures.documentWithInternalNotes();

  const res = await api.getDocument(viewer, document.id, {
    fields: ["id", "title", "internalNotes"]
  });

  // Ví dụ contract strict selection: field không có quyền => 403.
  expect(res.status).toBe(403);
  expect(JSON.stringify(res.body)).not.toContain(document.internalNotes);
});

test("editor patch title kèm ownerId không thay owner", async () => {
  const { editor, document, api, db } =
    await fixtures.editorWithDraftDocument();
  const before = await db.documents.get(document.id);

  const res = await api.patchMetadata(editor, document.id, {
    title: "New title",
    ownerId: editor.id
  });

  expect(res.status).toBe(400); // Strict schema reject unknown field.
  expect(await db.documents.get(document.id)).toEqual(before);
});

test("nested field bị cấm không xuất trong GraphQL", async () => {
  const { viewer, document, graphql } =
    await fixtures.documentWithPrivateOwner();
  const res = await graphql.execute(viewer, {
    query: 'query($id: ID!) { document(id: $id) { owner { email } } }',
    variables: { id: document.id }
  });
  expect(JSON.stringify(res.data)).not.toContain(
    document.owner.personalEmail
  );
});
```

Kỳ vọng API cụ thể (`403`, `404`, loại bỏ field hoặc GraphQL error/null) tùy **contract được phê duyệt**. Bất biến là không lộ giá trị, không tạo side effect trái quyền và không dùng lỗi đánh giá làm `Permit`.

### 9.2. Kiểm thử masking, export và thay đổi phân quyền

```ts
test("export restricted phải mask email", async () => {
  const { analyst, report, exports } =
    await fixtures.restrictedReportAndAnalyst();
  const job = await exports.request(analyst, [report.id], {
    columns: ["title", "personalEmail"]
  });
  const file = await exports.waitAndDownload(analyst, job.id);

  expect(file).not.toContain(report.personalEmail);
  expect(file).toContain("title");
  expect(await exports.auditHasMaskingOutcome(job.id)).toBe(true);
});

test("tăng classification làm Permit cũ không còn hợp lệ", async () => {
  const { editor, document, api, db } =
    await fixtures.concurrentClassificationChange();
  const oldRevision = document.authzRevision;
  await db.documents.reclassify(document.id, "restricted");

  const res = await api.patchMetadataWithExpectedRevision(
    editor, document.id, { title: "Attempt" }, oldRevision
  );
  expect([403, 409]).toContain(res.status);
  expect((await db.documents.get(document.id)).title).not.toBe("Attempt");
});
```

Trong production, test cần xác minh trường hợp tenant/project khác, role revoked, cache stale, payload lồng nhau, worker/notification và policy version drift. **Snapshot unit test** trên JSON DTO không đủ nếu các đường export và data pipeline vẫn truy cập dữ liệu thô.

### 9.3. Property-based và mutation testing

Để kiểm tra mọi đường thay đổi field:

- Sinh các payload chứa unknown field, key lồng sâu, array index, `null`, empty string, Unicode, duplicate key, JSON Pointer escape và những key nguy hiểm; kỳ vọng parser/PEP từ chối theo contract.
- Với mỗi subject có role/scope cố định, đổi resource sang tenant/project khác và khẳng định không `Permit` nếu không có delegation.
- Hoán đổi một field được phép thành field không được phép trong selection/patch và xác nhận không có dữ liệu/side effect.
- Thêm một field mới vào entity mẫu mà không thêm vào projection registry; xác nhận nó không xuất hiện trong bất kỳ response/export.
- Thử thay đổi field classification từ restricted xuống public và kiểm tra action/approval riêng.
- Tiêm lỗi PDP, masking handler, audit store, exporter và cache; xác nhận không trả raw hoặc ghi dữ liệu trái quyền.

Sử dụng seed cố định và lưu trường hợp tối giản gây lỗi để tái hiện trong CI. Mutation testing có thể kiểm tra xem bỏ điều kiện `tenantId`, `field === allowed` hoặc masking handler có khiến test đỏ hay không.

## 10. Audit và giám sát quyền field-level

Audit cần chứng minh **field nào được yêu cầu, hiệu lực của quyết định và hành động có thực sự xảy ra không** mà không chứa giá trị nhạy cảm thô.

```json
{
  "event_type": "authorization.field_check",
  "occurred_at": "2026-11-28T09:30:00Z",
  "request_id": "req_934",
  "actor_ref": "user:u_42",
  "tenant_ref": "t_red",
  "action": "document.field:write",
  "resource_type": "document",
  "resource_ref": "doc_17",
  "field_paths": ["title", "ownerId"],
  "decision": "Deny",
  "reason_code": "OWNER_TRANSFER_REQUIRES_SEPARATE_ACTION",
  "policy_revision": "v17",
  "enforcement_outcome": "blocked",
  "changed_fields_committed": []
}
```

Các trường cần theo dõi:

| Nhóm | Gợi ý | Lưu ý |
| --- | --- | --- |
| Identity | Actor, executing principal, tenant/scope | Không log token/raw credential |
| Decision | Action, resource, field path, `Permit/Deny/Indeterminate` | Không ghi `Permit` khi kiểm tra lỗi |
| Policy | Revision, reason code, mandatory obligations | Hỗ trợ điều tra rollback/drift |
| Enforcement | Blocked/serialized/masked/updated/failed | Quyết định khác với kết quả thực thi |
| Provenance | Request/trace/job ID, source service | Liên kết API, worker, export |
| Data minimization | Field names/IDs thay vì raw values | Có thể cần ẩn cả field name nhạy cảm ở nơi xem log |

**Cảnh báo nên xem xét:** nhiều lần thử cập nhật `ownerId`, `tenantId` hoặc `role` qua generic PATCH; nhiều yêu cầu GraphQL nested field không được cấp; export bất thường với PII columns; field `Deny` nhưng downstream vẫn serialized raw; masking handler thất bại; access pattern theo salary/risk filter; và cache trả projection không hợp lệ.

Log phải được phân quyền đọc và bảo vệ integrity/retention. Người bị từ chối cập nhật `internalNotes` không được dùng endpoint audit để xem **giá trị trước/sau** của chính field đó.

## 11. Điều kiện go/no-go cho mục “Đã kiểm tra field-level”

Không thể đánh dấu mục production này chỉ vì có một hàm `hideSensitiveFields` trong frontend. Cần tài liệu, owner và bằng chứng thực thi.

### 11.1. Bảng nghiệm thu

| Hạng mục | Bằng chứng bắt buộc | Nếu thiếu |
| --- | --- | --- |
| Inventory trường | Schema, classification, owner, nested paths, data provenance | **NO-GO** cho đường nhạy cảm chưa được phân loại |
| Policy read/write | Bảng quyền theo role/scope, tenant, context, obligations | **NO-GO** nếu object Permit tự mở mọi field |
| Strict input | Schema từ chối unknown/nested/prototype keys, test PUT/PATCH | **NO-GO** nếu còn mass assignment |
| Safe output | Server DTO/projection theo allowlist, masking đúng | **NO-GO** nếu trả raw entity |
| Resource isolation | Object + tenant/project check trước field check | **NO-GO** nếu field bypass được object Deny |
| API surface coverage | REST detail/list/search, GraphQL, export, webhook, worker | **NO-GO** nếu có đường xuất/ghi chưa có PEP |
| ABAC transitions | Classification/ownership/role/approval có action và validation riêng | **NO-GO** nếu generic PATCH đổi trường bảo mật |
| Consistency | Revision/locking/recheck/caching theo hợp đồng revoke | Đánh giá và xử lý rủi ro trước release |
| Failure handling | `Indeterminate`, timeout, missing facts và obligation error fail closed | **NO-GO** nếu lỗi trở thành Permit |
| Tests | Positive/negative, nested, cross-tenant, export, mutation, side effects | **NO-GO** nếu chỉ có happy-path |
| Audit | Field/action outcome, policy revision, không log raw secret | **NO-GO** nếu không thể truy dấu đường nhạy cảm |
| Ownership | Người duyệt policy, người giữ schema/PEP, release approval | Chưa đủ bằng chứng nghiệm thu |

Những nhãn **NO-GO** là nguyên tắc kiểm soát đề xuất cho **chức năng nhạy cảm**; quy trình phát hành thật phải có tiêu chí, mức độ rủi ro và quyền chấp thuận ngoại lệ được xác định trước. Không dùng “có người chấp thuận ngoại lệ” để hợp thức hóa đường rò rỉ dữ liệu rõ ràng khi chưa có biện pháp giảm thiểu tương xứng.

### 11.2. Hợp đồng ownership

Nên gán trách nhiệm tường minh:

- **Data/domain owner:** sở hữu định nghĩa field, classification, trường computed và trường chuyển quyền.
- **Security/policy owner:** sở hữu điều kiện RBAC/ABAC/tenant, masking và ngoại lệ.
- **API/service owner:** bảo đảm mọi endpoint/worker/serializer gọi PEP và tuân thủ output/input schema.
- **Platform/cache owner:** kiểm soát cách cache quyết định/projection, versioning và invalidation.
- **QA/release owner:** giữ test matrix, kết quả CI, artifact/policy revision và quyết định go/no-go.
- **Audit/privacy owner:** giám sát log, bảo vệ PII, retention và đối chiếu sự cố.

## 12. Bài tập tình huống: Rò rỉ field trong SaaS nhiều tenant

Một dịch vụ quản lý tài liệu có hai tenant `t_red` và `t_blue`. User `u_editor` là `project_editor` chỉ trong `t_red/p_alpha`. Tài liệu `doc_17` thuộc dự án này:

```json
{
  "id": "doc_17",
  "tenantId": "t_red",
  "projectId": "p_alpha",
  "title": "Kế hoạch",
  "ownerId": "u_owner",
  "classification": "restricted",
  "internalNotes": "Chỉ reviewer được xem",
  "personalEmail": "owner@example.test",
  "status": "draft"
}
```

Policy nghiệp vụ quy định:

- Editor được đọc `title` và đọc `personalEmail` **chỉ ở dạng đã che**.
- Chỉ reviewer mới được đọc/ghi `internalNotes`.
- Editor được sửa `title` của tài liệu `draft`, nhưng không được chuyển `ownerId` hoặc hạ `classification`.
- API export phải áp masking giống API detail; worker không tự có quyền field rộng hơn actor khởi tạo.
- Tenant `t_red` không mặc định truy cập được document của `t_blue`.

Trong review tìm thấy:

```ts
// A: endpoint đọc tài liệu
await authorize(actor, "document:read", doc);
return res.json(doc);

// B: endpoint cập nhật metadata
await authorize(actor, "document:update_metadata", doc);
await repository.update(doc.id, request.body);

// C: export worker
const rows = await repository.getMany(job.documentIds);
return csv.stringify(rows);

// D: search
return repository.search({ salaryGreaterThan: request.query.minSalary });
```

### Câu hỏi

1. Xác định ít nhất bốn đường rò rỉ hoặc leo thang quyền.
2. Thiết kế bảng field permissions cho `title`, `ownerId`, `classification`, `internalNotes`, `personalEmail`.
3. Đề xuất thay đổi tại **server**, gồm DTO output, input schema, authorization trên mỗi field và masking/export.
4. Nêu tối thiểu sáu negative test để chứng minh sản phẩm đã bảo vệ field-level.
5. Tài liệu/bằng chứng nào cần trình trước khi đánh dấu checklist production?

### Gợi ý đáp án

**A:** `res.json(doc)` rò `internalNotes`, `personalEmail` thô và các field chưa phân loại; phải trả projection được phép, email chỉ masked. **B:** mass assignment cho phép `ownerId` hoặc `classification` bị thay; cần strict schema `title` cho action này và lệnh riêng cho owner/classification. **C:** worker xuất raw field và có thể lấy tài liệu ngoài tenant; phải kiểm tra từng resource/column, áp delegated field authorization, masking, audit và authorize download. **D:** filter trên trường nhạy cảm có thể tạo side channel nếu user không có quyền dùng `salary`; cần chính sách field:filter và chống suy diễn.

Negative tests tối thiểu: editor đọc `internalNotes` qua REST; GraphQL nested/alias; PATCH `title` + `ownerId`; JSON Patch xóa `classification`; export chứa `personalEmail` raw; truy cập field document của tenant khác; filter/sort theo field hạn chế; cache response của reviewer phát lại cho editor; PDP timeout; audit/log không chứa raw giá trị. Test phải quan sát **response, file, DB và audit**, không chỉ mã HTTP.

Chứng cứ nghiệm thu: field inventory đã review, matrix read/write/filter, strict parser và output schema, mapping API/worker/GraphQL, test CI âm tính, phương án consistency/cache, policy/audit revisions, owner sign-off và kế hoạch phát hiện/rollback.

## 13. Checklist cuối bài

### Phân loại và hợp đồng

- [ ] Có danh mục các field, nested paths và derived fields cần bảo vệ.
- [ ] Field mới/unknown không tự được đọc/ghi/exports.
- [ ] Có owner, trusted source, tenant/scope, classification và obligations cho field nhạy cảm.
- [ ] Đã phân biệt read/write/filter/sort/aggregate và chuyển trạng thái đặc quyền.

### Cưỡng chế ở server

- [ ] Object-level Deny chặn trước khi xét field.
- [ ] Output qua DTO/projection allowlist, không serialize nguyên entity.
- [ ] Input PATCH/PUT/GraphQL mutation có strict schema, reject unknown hoặc key lồng nguy hiểm.
- [ ] Giá trị cũ/mới, owner transfer, declassify, ACL/role changes được kiểm tra theo action riêng.
- [ ] Mọi route, search, export, notification, webhook, cache và background job áp field policy.
- [ ] Obligations masking/MFA/audit/approval phải được thực thi, không chỉ ghi trong PDP response.
- [ ] Không dùng fallback Permit khi thiếu attribute, PDP lỗi hoặc schema không hợp lệ.

### Kiểm thử và vận hành

- [ ] Positive/negative tests bao phủ tenant, project, object, field, nested path và command.
- [ ] Test mass assignment, GraphQL overfetch, JSON Patch, export columns và filter side channels.
- [ ] Test kiểm tra nội dung phản hồi/file, DB, cache và audit, kể cả trường hợp lỗi/race.
- [ ] Có policy revision, owner review, monitoring và khả năng truy vết từng hành động.
- [ ] Có quyết định go/no-go trên bằng chứng cụ thể, không chỉ xác nhận bằng lời.

## 14. Ghi nhớ

**“Đã kiểm tra field-level”** không có nghĩa chỉ ẩn vài cột trên giao diện. Để sẵn sàng production, hệ thống phải **biết mọi field nhạy cảm**, phân biệt **quyền đọc và ghi của từng field**, xác minh subject–action–resource–tenant/context, và cưỡng chế tại **mọi đường dữ liệu ra/vào ở server**. Quyền đọc object không cấp quyền đọc mọi field; quyền sửa metadata không cấp quyền đổi owner/tenant/classification. Bằng chứng hoàn thành gồm **field inventory, policy matrix, DTO/input schema strict, negative tests cho API/GraphQL/export/worker, masking, audit và quy trình go/no-go**. Nếu field chưa rõ mức độ bảo vệ hoặc kết quả đánh giá không đáng tin, lựa chọn an toàn là **không công bố và không thay đổi field đó** cho đến khi được cấp quyền rõ ràng.
