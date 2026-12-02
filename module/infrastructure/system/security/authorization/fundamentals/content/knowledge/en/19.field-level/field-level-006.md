# Request field filtering — Lọc trường đầu vào theo quyền tại server

> **Chương:** Field-level  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Bảo vệ từng thuộc tính được gửi trong request cập nhật/tạo dữ liệu; chỉ cho phép những trường phù hợp **subject – action – resource – context**, kể cả khi tên trường tồn tại trong database và người gọi đã đăng nhập.

Một nhân viên được phép đổi tên hiển thị qua API:

~~~http
PATCH /api/tenants/t1/profiles/p17
Content-Type: application/json

{"displayName":"An Nguyen"}
~~~

Nếu backend nhận JSON và ghi toàn bộ thuộc tính vào entity:

~~~ts
// KHÔNG AN TOÀN: người gọi tự quyết định những cột nào được sửa.
await profileRepository.update(request.params.id, request.body);
~~~

người dùng có thể thử:

~~~json
{
  "displayName": "An Nguyen",
  "role": "tenant_admin",
  "tenantId": "t2",
  "isAdmin": true,
  "emailVerified": true
}
~~~

Nếu ORM chấp nhận những thuộc tính này, một request sửa profile đã trở thành đường **tự nâng đặc quyền, sửa phạm vi tenant hoặc giả trạng thái xác minh**. Kiểm tra user có permission `profile.updateSelf` là cần thiết nhưng **chưa đủ**: chính sách còn phải giới hạn **những field cụ thể được sửa**, dựa trên đối tượng thật và ngữ cảnh.

**Request field filtering** là quá trình nhận diện, kiểm chứng và giới hạn các trường đầu vào được phép xử lý. Nó đi cùng **input validation, field-level authorization, object-level authorization, tenant isolation và bảo vệ khi ghi**. Bài học này thuộc phạm vi module phân quyền theo RBAC/ABAC, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

Sau bài học, người học sẽ:

- Phân biệt permission của endpoint với quyền ghi từng thuộc tính.
- Hiểu **mass assignment**, **overposting** và **Broken Object Property Level Authorization (BOPLA)**.
- Chọn chiến lược **strict allowlist**, reject/strip và mapping DTO rõ ràng.
- Xử lý các trường không được phép trong object lồng nhau, array, JSON Patch, JSON Merge Patch, GraphQL và gRPC.
- Phân biệt field bị bỏ qua, `null`, chuỗi rỗng, `false` và giá trị mặc định.
- Xây ví dụ TypeScript và SQL có điều kiện owner/tenant/version; viết kiểm thử chống bypass.
- Tách quyền viết trường đầu vào khỏi quyền đọc trường đầu ra.

## 1. Lọc field nằm ở đâu trong vòng đời request?

Một request cập nhật có nhiều chiều:

~~~text
subject: u17
action: profile.updateSelf
resource: profile p17 thuộc tenant t1, userId u17
context: membership t1 còn hiệu lực, profile đang active
requestedFields: displayName, role
~~~

Policy có thể **PERMIT** hành động đổi tên với đối tượng này nhưng **DENY** field `role`. Không nên xem toàn bộ `PATCH` là một quyền ghi chung.

Công thức logic:

~~~text
MAY_APPLY(request) =
  authenticated(subject)
  AND canPerformAction(subject, action)
  AND canAccessObject(subject, action, resource, tenant)
  AND allRequestedFieldsAllowed(subject, action, resource, context)
  AND allValuesMeetSchemaAndBusinessInvariants
~~~

Chỉ sau đó mới có thể thực hiện thay đổi với guard thích hợp tại DB.

| Lớp | Câu hỏi | Kiểm tra |
|---|---|---|
| Authentication | Ai đang gọi? | Subject được xác thực |
| Function-level | Có quyền action nào? | `profile.updateSelf` |
| Object-level | Có được sửa profile này không? | `profile.userId=subject.id`, đúng tenant |
| Field-level | Có được sửa field nào? | `displayName`/`timezone`, không `role` |
| Validation | Giá trị hợp lệ không? | Độ dài, kiểu, enum, cấu trúc |
| Data-layer guard | Quyền còn đúng lúc ghi không? | Membership, resource state, version |

Các kiểm tra **bổ sung cho nhau**; thiếu một lớp có thể đủ tạo lỗ hổng.

## 2. Mass assignment, overposting và BOPLA

**Mass assignment** là việc tự động gán thuộc tính từ payload sang model/ORM mà không giới hạn rõ field client được phép ghi.

**Overposting** thường nhấn mạnh việc client gửi thêm thuộc tính ngoài mục đích của API, ví dụ gửi `isAdmin` cùng `displayName`.

**BOPLA (Broken Object Property Level Authorization)** là lỗi phân quyền ở **cấp property**. Nó bao gồm việc cho sửa property trái phép và cả việc **trả field nhạy cảm** mà người dùng không có quyền đọc.

~~~ts
// Sai: áp toàn bộ dữ liệu client, kể cả property nội bộ.
Object.assign(existingProfile, request.body);
await repository.save(existingProfile);
~~~

Một ứng dụng dùng UUID cho profile, ẩn nút “Đổi role” hay có middleware đăng nhập **vẫn có thể mắc BOPLA** nếu cập nhật field không qua allowlist.

### Các nhóm field

| Loại thuộc tính | Ví dụ | Cách xử lý |
|---|---|---|
| User-editable | `displayName`, `timezone` | Cấp qua action cập nhật profile |
| Role-restricted | `departmentId`, `managerId` | Action riêng, role và tenant phù hợp |
| Workflow-derived | `approvedAt`, `approvedBy` | Server ghi khi phê duyệt hợp lệ |
| Security-critical | `role`, `isAdmin`, `tenantId` | Không nhận qua profile PATCH |
| Server-managed | `id`, `createdAt`, `version` | Server/DB quản lý |
| Derived | `totalAmount`, `riskScore` | Hệ thống tính từ nguồn tin cậy |
| Readonly | `lastLoginAt` | Có thể đọc nhưng không được ghi |
| Write-only input | `currentPassword` | Chỉ dùng để xác minh; không trả ra |

**Tên field tồn tại trong entity không tạo quyền cập nhật field đó.** Một schema database phục vụ nhiều nghiệp vụ; input schema phải phục vụ **một action cụ thể**.

## 3. Quy tắc đầu tiên: schema/DTO riêng cho mỗi action

Một API an toàn không trực tiếp nhận entity có mọi property, mà dùng **request DTO** giới hạn:

~~~text
profile.updateSelf:
  displayName
  timezone

profile.updateManaged:
  displayName
  timezone
  departmentId

tenant.membership.changeRole:
  targetRole, theo command chuyên biệt và policy cấp role

document.updateDraft:
  title
  content
  chỉ khi draft, chưa khóa và đúng owner

document.approve:
  confirmation/note nếu cho phép;
  status và approvedAt/approvedBy do server tự ghi
~~~

Nếu client gửi `role` trong `profile.updateSelf`, việc giá trị `"editor"` đúng enum không quan trọng: field đó **không thuộc hành động được cấp quyền**.

### Allowlist theo quyền thực tế

~~~text
allowedFields(subject, action, resource, context)
~~~

Tập cho phép có thể phụ thuộc:

- Permission/role của subject theo **đúng tenant**.
- Loại resource và quan hệ owner/project.
- Trạng thái như draft/locked/approved.
- Classification hoặc cấp độ bảo vệ dữ liệu.
- Policy version và sự phân tách nhiệm vụ.
- Những field có tính server-managed hoặc chỉ dành cho admin.

Một static allowlist là điểm khởi đầu tốt. Nhưng với field nhạy cảm, **permission riêng theo action** thường rõ và an toàn hơn một danh sách tự động mở rộng theo role.

## 4. Nên reject hay strip field không được phép?

Hai hướng xử lý:

| Cách | Hành vi | Ưu điểm | Cần chú ý |
|---|---|---|---|
| **Reject** | Trả lỗi, không ghi bất kỳ field nào | Minh bạch, dễ phát hiện overposting | Cần phối hợp version API/client |
| **Strip** | Bỏ field không được phép, chỉ ghi phần allowlist | Có thể giữ tương thích cho một số API | Client có thể tưởng thao tác đã thành công |

Đối với `role`, `tenantId`, `approvedBy`, `amountMinor` hoặc field an ninh khác, **reject request** thường là hợp đồng đơn giản và dễ kiểm toán.

Nếu thiết kế có chủ đích cho strip, phải:

1. Strip **trước mọi mapper, ORM hoặc side effect**.
2. Bảo đảm không dùng field bị loại để tính quyết định nghiệp vụ.
3. Định nghĩa cách response thể hiện những field đã bị bỏ qua.
4. Không biến một request toàn field trái quyền thành “cập nhật thành công” mơ hồ.
5. Có audit/metrics để phát hiện nhiều lần thử field nhạy cảm.

**Lưu ý:** Một field lạ không nhất thiết là tấn công; nhưng field không có trong hợp đồng action **không được phép đi vào persistence**.

## 5. Input validation khác field authorization

Ba tình huống:

~~~json
{"displayName":42}
~~~

Tên field được phép, giá trị sai kiểu.

~~~json
{"role":"tenant_admin"}
~~~

Tên và giá trị có thể hợp lệ về mặt schema entity, nhưng **không được ghi trong action profile.updateSelf**.

~~~json
{"displayName":"An"}
~~~

Field hợp lệ và giá trị hợp lệ; vẫn phải kiểm subject có quyền với **profile cụ thể** hay không.

Do đó:

- **Validation:** Kiểm kiểu, định dạng, độ dài, enum, cấu trúc và business invariants.
- **Field filtering/authorization:** Kiểm field có thuộc tập được phép sửa trong action/context.
- **Object authorization:** Kiểm đúng resource, tenant, owner và mối quan hệ.
- **Enforcement:** Ghi đúng những field đã được kiểm, không ghi từ body gốc.

Không dùng một schema JSON rộng có `additionalProperties: true` rồi cho rằng đã an toàn vì mọi giá trị đều có thể parse.

## 6. Client không phải nguồn thẩm quyền

Client có thể khai:

~~~json
{
  "userId":"u17",
  "tenantId":"t1",
  "role":"admin",
  "ownerId":"u17",
  "status":"active"
}
~~~

Những thông tin này là **dữ liệu yêu cầu**, không phải bằng chứng người gọi là admin hay là chủ resource.

Nguồn đúng:

| Dữ kiện | Nguồn tin cậy |
|---|---|
| Subject ID | Authentication middleware |
| Role/membership | Database hoặc dịch vụ membership được xác minh |
| Tenant của resource | Bản ghi thật từ DB |
| Owner/status/locked | Dữ liệu resource đã resolve |
| Action nghiệp vụ | Route/service phía server xác định |
| Policy/allowed fields | PAP/PDP/registry phía server |
| Thời điểm phê duyệt | Server clock |
| Approver | Subject đã xác thực và được cấp quyền |

Ngay cả khi client gửi `tenantId=t1` trong URL, server vẫn phải kiểm **resource thực sự thuộc t1** và role của actor có hiệu lực ở t1. Field filtering **không thay thế tenant isolation**.

## 7. Luồng triển khai ở PEP/PDP/PIP/PAP

~~~mermaid
flowchart TD
    A[Client gửi PATCH với danh sách field] --> B[Authentication nhận diện subject]
    B --> C[PEP xác định action và resource ID]
    C --> D[PIP tải resource membership tenant trạng thái]
    E[PAP quản lý policy/version và field rules] --> F[PDP đánh giá quyền]
    D --> F
    F --> G{PERMIT cuối cùng?}
    G -- Không --> H[Chặn, không ghi]
    G -- Có --> I[Validate schema và field allowlist]
    I --> J{Mọi field hợp lệ?}
    J -- Không --> K[Reject/strip theo hợp đồng]
    J -- Có --> L[Map DTO tường minh]
    K --> M{Còn phần hợp lệ?}
    M -- Không --> H
    M -- Có --> L
    L --> N[Guarded update hoặc transaction]
    N --> O[Audit decision và outcome]
    H --> O
~~~

Luồng có thể parse schema trước khi gọi PDP để tránh truy vấn tốn kém; thứ tự chi tiết tùy ứng dụng. Nhưng không được **thực thi side effect trước khi mọi điều kiện bắt buộc đạt**.

Một `ALLOW` cho action không được dùng để áp **field ngoài danh sách đã kiểm**. Với các công việc nhiều bước, cần xác định chính sách kiểm quyền trên **từng bước thật sự thay đổi dữ liệu**.

## 8. TypeScript: strict DTO và explicit field mapping

Ví dụ minh họa action `profile.updateSelf` chỉ nhận `displayName` và `timezone`:

~~~ts
type ProfilePatch = {
  displayName?: string;
  timezone?: "UTC" | "Asia/Ho_Chi_Minh" | "Asia/Singapore";
};

type ParseResult =
  | { ok: true; value: ProfilePatch }
  | { ok: false; reason: string };

const allowedFields = new Set(["displayName", "timezone"]);

function isPlainObject(value: unknown): value is Record<string, unknown> {
  if (typeof value !== "object" || value === null ||
      Array.isArray(value)) return false;
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function parseProfilePatch(input: unknown): ParseResult {
  if (!isPlainObject(input)) {
    return { ok: false, reason: "INVALID_OBJECT" };
  }

  const keys = Object.keys(input);
  if (keys.length === 0) {
    return { ok: false, reason: "EMPTY_PATCH" };
  }
  for (const key of keys) {
    if (!allowedFields.has(key)) {
      return { ok: false, reason: "FIELD_NOT_ALLOWED" };
    }
  }

  // Tạo DTO mới từng field; tuyệt đối không spread input.
  const changes: ProfilePatch = {};

  if (Object.prototype.hasOwnProperty.call(input, "displayName")) {
    const v = input.displayName;
    if (typeof v !== "string" || v.trim().length === 0 ||
        v.length > 120) {
      return { ok: false, reason: "INVALID_DISPLAY_NAME" };
    }
    changes.displayName = v.trim();
  }

  if (Object.prototype.hasOwnProperty.call(input, "timezone")) {
    const v = input.timezone;
    if (v !== "UTC" &&
        v !== "Asia/Ho_Chi_Minh" &&
        v !== "Asia/Singapore") {
      return { ok: false, reason: "INVALID_TIMEZONE" };
    }
    changes.timezone = v;
  }

  return { ok: true, value: changes };
}
~~~

Kết quả:

~~~text
{"displayName":"An"}                       -> ACCEPT
{"timezone":"UTC"}                       -> ACCEPT
{"displayName":"An","role":"admin"}       -> REJECT
{"tenantId":"t2"}                        -> REJECT
{"displayName":null}                     -> REJECT
{"displayName":""}                       -> REJECT
{}                                       -> REJECT
~~~

Điểm chính:

- Không nhận mọi key mà entity có.
- Trường `role` hoặc `__proto__`/`constructor` không có trong allowlist nên bị từ chối.
- Không dùng input gốc sau khi parse.
- Dùng kiểm **key tồn tại**, không chỉ kiểm giá trị truthy.
- Runtime validation vẫn cần dù TypeScript đã định nghĩa kiểu.
- Action khác phải có parser/DTO và policy riêng.

Với thư viện Zod, Joi, JSON Schema hoặc class-validator, cần cấu hình strict/whitelist thực tế, không mặc định mọi công cụ đều chặn field lạ cùng một cách.

## 9. Endpoint: kiểm action, object, tenant rồi ghi DTO

~~~ts
async function updateOwnProfile(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const profileId = parseProfileId(request.params.profileId);
  if (!tenantId || !profileId) return http(400);

  const parsed = parseProfilePatch(request.body);
  if (!parsed.ok) return http(400, { code: parsed.reason });

  const [profile, membership] = await Promise.all([
    profiles.findByIdAndTenant(profileId, tenantId),
    memberships.findActive(actor.id, tenantId)
  ]);
  if (!profile || !membership) return http(404);

  const decision = await pdp.decide({
    subject: actor,
    action: "profile.updateSelf",
    resource: profile,
    membership,
    context: { tenantId }
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Chỉ truyền DTO đã validate, không truyền request.body.
  const updated = await profiles.updateOwnWithGuard({
    actorId: actor.id,
    tenantId,
    profileId,
    expectedVersion: profile.version,
    changes: parsed.value
  });

  return updated ? http(204) : http(409);
}
~~~

Đây là pseudocode kiến trúc. `http`, `Request`, `pdp` và repository không phải API cụ thể. Production cần định nghĩa validation/transaction, lỗi PIP/PDP, nghĩa vụ policy và độ bền audit.

**Một số hệ thống kiểm schema trước khi xác định resource; số khác kiểm quyền trước khi trả lỗi field.** Hãy chọn thứ tự phù hợp để tránh lộ dữ liệu, nhưng **tuyệt đối không ghi field từ request trước khi kiểm quyền**.

## 10. SQL guarded update chỉ sửa cột được duyệt

Giả sử bảng `profiles` có:

~~~text
id, user_id, tenant_id, display_name, timezone,
role, status, created_at, updated_at, version
~~~

Action `profile.updateSelf` không được cập nhật `role`, `tenant_id`, `status`.

~~~sql
-- $1 profileId, $2 tenantId, $3 actorId xác thực
-- $4 hasDisplayName, $5 validatedDisplayName
-- $6 hasTimezone, $7 validatedTimezone
-- $8 expectedVersion
UPDATE profiles AS p
SET display_name =
      CASE WHEN $4 THEN $5 ELSE p.display_name END,
    timezone =
      CASE WHEN $6 THEN $7 ELSE p.timezone END,
    updated_at = CURRENT_TIMESTAMP,
    version = p.version + 1
WHERE p.id = $1
  AND p.tenant_id = $2
  AND p.user_id = $3
  AND p.status = 'active'
  AND p.version = $8
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $3
      AND m.tenant_id = p.tenant_id
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING p.id, p.version;
~~~

Cờ `hasDisplayName` và `hasTimezone` phải do **server tạo từ DTO**; client không được tự khai cờ đó để điều khiển SQL. Có thể dùng query builder xây lệnh theo field đã validate, nhưng tên cột phải đến từ mapping tĩnh, không nối chuỗi `Object.keys(request.body)` tùy ý.

Mẫu này bảo vệ:

1. Chỉ cột `display_name`/`timezone` được ghi; field security không nằm trong `SET`.
2. Đúng profile, tenant và actor.
3. Membership còn hiệu lực, subject không bị đình chỉ.
4. Record version phải phù hợp nhằm phát hiện thay đổi đồng thời.
5. `RETURNING` rỗng nghĩa là không có update thành công.

Nếu sản phẩm không muốn tăng version khi giá trị thực sự không đổi, cần kiểm no-op theo hợp đồng. Với yêu cầu thu hồi quyền tức thì hoặc giao dịch đồng thời, isolation/locking/version phù hợp cần được thiết kế thêm.

## 11. Phân biệt absent, null, rỗng và false

Một request PATCH có thể có các trạng thái:

| Request | Ý nghĩa cần định nghĩa |
|---|---|
| `{}` | Không yêu cầu field nào |
| `{"displayName":null}` | Muốn đặt null/xóa field hay không hợp lệ? |
| `{"displayName":""}` | Muốn đặt chuỗi rỗng |
| `{"enabled":false}` | Muốn đặt Boolean false |
| `{"quota":0}` | Muốn đặt số 0 |

Không nên viết:

~~~ts
// SAI: false hoặc 0 cũng bị bỏ qua.
if (request.body.enabled) {
  entity.enabled = request.body.enabled;
}
~~~

Hãy kiểm **sự hiện diện của key** và **giá trị hợp lệ** tách biệt. `null` không tự mang nghĩa “bỏ qua”; semantics phải dựa trên loại request và field.

- **PATCH** là cập nhật một phần theo định dạng patch.
- **PUT** thường mang ý nghĩa thay thế representation theo hợp đồng của resource.

Dù dùng PUT hay PATCH, quyền ghi từng field vẫn phải được kiểm. Một PUT không tự cho client thay `tenantId`, `createdAt` hoặc `role`.

## 12. Nested object: lọc đường dẫn đến tận field

Ví dụ:

~~~json
{
  "profile": {
    "displayName": "An",
    "preferences": {
      "timezone": "Asia/Ho_Chi_Minh",
      "notifications": true,
      "isAdmin": true
    }
  },
  "security": {
    "mfaEnabled": false
  }
}
~~~

Chỉ cho phép key cấp đầu `profile` là **không đủ** nếu server merge tự do toàn bộ object con. Allowlist phải theo đường dẫn có ngữ nghĩa:

~~~text
ALLOW:
  profile.displayName
  profile.preferences.timezone
  profile.preferences.notifications

DENY:
  profile.preferences.isAdmin
  security.mfaEnabled
  profile.role
~~~

Validator phải kiểm **đệ quy**. Tránh để `preferences: Record<string, any>` hoặc `additionalProperties: true` chấp nhận mọi thuộc tính nếu người dùng chỉ được chỉnh một tập con.

### Array và map

~~~json
{
  "members": [
    {"userId":"u17","role":"viewer"},
    {"userId":"u18","role":"admin"}
  ]
}
~~~

Một field `members` được phép không đồng nghĩa actor được sửa role của **mọi phần tử trong array**. Cần kiểm action, user/tenant đích, role có thể gán, SoD và trạng thái của từng phần tử, hoặc tách API thay role chuyên biệt.

Với map có key do client đặt, kiểm canonical path và không cho dynamic key lách qua field path allowlist.

## 13. JSON Patch: kiểm cả op, path và from

Với `application/json-patch+json`:

~~~json
[
  {"op":"replace","path":"/displayName","value":"An"}
]
~~~

Có thể chấp nhận theo action `profile.updateSelf`. Nhưng:

~~~json
[
  {"op":"replace","path":"/role","value":"admin"},
  {"op":"remove","path":"/security/mfaEnabled"}
]
~~~

phải bị chặn.

Một chính sách dễ kiểm chứng là chỉ cho phép:

- Operation `replace`.
- Path chính xác `/displayName` hoặc `/timezone`.
- Value hợp lệ theo schema tương ứng.
- Không duplicate path mơ hồ nếu hợp đồng không hỗ trợ.
- Áp dụng nguyên tử hoặc rollback nếu một operation không hợp lệ.

Nếu muốn hỗ trợ `move`/`copy`, cần xét **cả nguồn `from` và đích `path`**. Copy từ field secret sang field công khai có thể làm lộ dữ liệu, ngay cả khi đích là field hợp lệ.

**Canonicalization:** JSON Pointer hỗ trợ escape `~0` cho `~` và `~1` cho `/`. Không so text path thiếu chuẩn hóa rồi để thư viện áp semantics khác. Parse path chuẩn, giải mã chính xác, kiểm từng đoạn và trạng thái resource.

Với array index, cần kiểm phần tử thực ở index và tránh việc thay thứ tự khiến policy áp nhầm object.

## 14. JSON Merge Patch: null có thể là lệnh xóa

Ví dụ `application/merge-patch+json`:

~~~json
{
  "displayName": "An",
  "security": {
    "recoveryEmail": null
  }
}
~~~

Trong JSON Merge Patch, `null` thường diễn đạt yêu cầu **xóa member** khỏi đối tượng, không phải chỉ đặt giá trị null. Nếu server dùng recursive merge chung lên entity bảo mật, client có thể xóa thuộc tính không được phép.

Cần:

1. Định nghĩa rõ định dạng patch và semantics xóa.
2. Kiểm mọi đường dẫn sau khi diễn giải merge.
3. Phân biệt quyền **set** và quyền **remove** nếu khác nhau.
4. Kiểm business invariants sau khi tính trạng thái dự kiến.
5. Chỉ áp dụng vào DTO/entity đúng tập field, không merge object gốc tùy ý.
6. Không nhận `null` là “không cập nhật” nếu hợp đồng không định nghĩa như vậy.

## 15. GraphQL và gRPC không tự giải quyết field-level authorization

GraphQL:

~~~graphql
input UpdateProfileInput {
  displayName: String
  timezone: String
}

type Mutation {
  updateProfile(id: ID!, input: UpdateProfileInput!): Profile!
}
~~~

Schema input chặt có thể giảm overposting, nhưng **schema hợp lệ không đồng nghĩa user có quyền trên object cụ thể**. Resolver vẫn cần PDP/PEP với actor, resource, tenant và field.

Nguy cơ xảy ra khi tái dùng một `UpdateUserInput` quá rộng cho cả user thường lẫn admin mutation, hoặc khi resolver chuyển toàn bộ input sang ORM.

Trong gRPC, `FieldMask` có thể chỉ định các field được sửa:

~~~text
update_mask: "display_name,timezone"
~~~

Field mask do client gửi là **danh sách được yêu cầu**, không phải quyền đã cấp. Nếu mask chứa `role`, `active` hoặc nested path nhạy cảm, backend phải DENY dù field tồn tại trong protobuf schema.

Tương tự với job, webhook hoặc internal service: xác thực service và policy theo action/resource/field vẫn bắt buộc, không tự tin mọi payload nội bộ.

## 16. Bulk update: kiểm cặp object và field

Một request:

~~~json
{
  "memberIds": ["u17","u18","u20"],
  "changes": {
    "displayName": "Updated",
    "role": "admin"
  }
}
~~~

cần đánh giá **trên từng đối tượng và từng field**, không chỉ kiểm quyền với item đầu:

~~~text
for each member in batch:
  verify tenant/object scope
  verify action
  verify each requested field
  verify current state
  apply policy and transaction strategy
~~~

Hai hợp đồng có thể áp dụng:

| Cách | Hành vi |
|---|---|
| **All-or-nothing** | Một item/field bị cấm thì cả batch không ghi |
| **Partial/per-item** | Chỉ xử lý item hợp lệ, trả kết quả rõ và không lộ đối tượng ngoài scope |

Không dùng role tại tenant A để sửa user tenant B. Không dùng `ALLOW` với `u17` để cập nhật `u18`. Count và lỗi chi tiết cũng có thể lộ sự tồn tại của resource ngoài phạm vi; response cần theo chính sách không tiết lộ.

## 17. Workflow field: server mới có quyền đặt trạng thái

Một số thuộc tính là **kết quả** của một action nghiệp vụ:

~~~text
invoice.approvedBy
invoice.approvedAt
invoice.status = approved
payment.executedAt
document.publishedAt
user.emailVerified
~~~

Không nên nhận trực tiếp các field này trong update thông thường.

Ví dụ `invoice.approve`:

~~~text
Client gửi invoiceId và confirmation/note được cho phép.
Server xác thực approver.
PDP kiểm invoice.approve, tenant, assignedApprover, SoD.
DB chuyển submitted -> approved theo guard.
Server tự đặt approvedBy và approvedAt.
Audit ghi decision và actual outcome.
~~~

Nếu client gửi `approvedBy=u18`, nó không chứng minh người duyệt là u18. Subject ID phải từ authentication. Để đổi owner/role hay publish, ưu tiên **command chuyên biệt**, có permission, state transition và audit rõ ràng thay vì PATCH tự do vào entity.

## 18. TOCTOU, policy cache và nguồn quyền

Cho dù filter đúng, trạng thái có thể đổi giữa lúc PDP quyết định và DB ghi:

~~~text
T0: u17 được phép sửa profile t1.
T1: Membership bị thu hồi hoặc profile bị khóa.
T2: API ghi patch đã allowlist mà không guard.
~~~

Đó là lỗi **time-of-check to time-of-use (TOCTOU)**.

Đối với write quan trọng:

- Kiểm owner, tenant và membership gần lúc update.
- Bảo vệ trạng thái/version bằng conditional UPDATE/transaction.
- Không cập nhật resource khác với resource đã được PDP xét.
- Invalidate cached decisions/role/field-policy khi grant hoặc status thay đổi.
- Nếu thiếu dữ liệu PIP hoặc PDP lỗi, không tự mặc định ALLOW.
- Với yêu cầu thu hồi tức thời, thiết kế isolation/locking/cơ chế đồng bộ phù hợp.

Permission field có thể thay đổi khi role hoặc workflow đổi. Cache chỉ theo `userId` sẽ sai nếu action, tenant, object hoặc policy version khác nhau.

## 19. Input filtering và output projection là hai vấn đề

**Request field filtering** kiểm những field client được **ghi**.

**Response field filtering** kiểm những field client được **đọc**.

Ví dụ:

~~~text
User được gửi:
  displayName, timezone

User được đọc:
  displayName, timezone, profileStatus

User không được gửi:
  role, tenantId, emailVerified

User không được đọc:
  passwordHash, refreshTokens, internalRiskScore
~~~

Nếu endpoint cập nhật đúng allowlist nhưng trả lại **nguyên entity từ ORM**, ứng dụng vẫn có thể lộ field bí mật. Cần serializer/response DTO theo read policy, không tái dùng chung DB entity cho input, logic và output.

Quyền `profile.read` không tự cho `profile.updateSelf`; tương tự, một field readonly có thể được trả nhưng không được đặt bằng request.

## 20. Audit và kiểm thử request field filtering

Một event có thể ghi **tên field** và kết quả, không ghi giá trị nhạy cảm:

~~~json
{
  "eventType": "authorization.field_filter",
  "requestId": "req-123",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "profile.updateSelf",
  "resourceType": "profile",
  "resourceId": "p17",
  "requestedFieldNames": ["displayName","role"],
  "rejectedFieldNames": ["role"],
  "effect": "DENY",
  "reasonCode": "FIELD_NOT_ALLOWED",
  "policyVersion": "profiles.v4"
}
~~~

Audit cần phân biệt **decision**, **filter result** và **enforcement outcome**. Một log DENY không tự chứng minh dữ liệu chưa bị ghi; integration test cần kiểm cả DB và side effects.

| Test | Kết quả mong đợi |
|---|---|
| `displayName` đúng kiểu | Accepted nếu actor/object hợp lệ |
| `timezone` trong enum | Accepted |
| `displayName` + `role` | Reject toàn bộ theo strict contract |
| `tenantId`, `isAdmin` | Reject, không thay DB |
| `__proto__` hoặc `constructor` | Reject |
| Payload null/array/string | Reject |
| Object rỗng | Reject hoặc no-op theo contract |
| `displayName=null`/chuỗi rỗng | Reject theo schema mẫu |
| `enabled=false` nếu hỗ trợ | Không bị bỏ do falsy |
| Profile người khác | DENY object-level |
| Route tenant khác | DENY tenant |
| Membership bị thu hồi | Không ghi |
| Resource đổi version | Conflict, không ghi trái phép |
| JSON Patch đổi `/role` | Reject |
| JSON Patch `move` từ secret | Reject |
| Merge Patch xóa security field | Reject |
| Nested field `preferences.isAdmin` | Reject |
| Array sửa role phần tử khác | DENY nếu không đủ permission |
| GraphQL input rộng | Resolver vẫn chặn |
| gRPC FieldMask chứa `role` | Reject |
| Batch có resource khác tenant | Không ghi trái scope |
| Output sau cập nhật | Không lộ secret |
| Policy/PIP lỗi | Không thực thi |
| SQL affectedRows=0 | Không báo thành công giả |

### Unit test cho parser

~~~ts
expect(parseProfilePatch({
  displayName: "An",
  timezone: "UTC"
}).ok).toBe(true);

expect(parseProfilePatch({
  displayName: "An",
  role: "admin"
}).ok).toBe(false);

expect(parseProfilePatch({ tenantId: "t2" }).ok).toBe(false);
expect(parseProfilePatch({ displayName: null }).ok).toBe(false);
expect(parseProfilePatch({ displayName: "" }).ok).toBe(false);
expect(parseProfilePatch({}).ok).toBe(false);
expect(parseProfilePatch([]).ok).toBe(false);
~~~

**Unit test parser không đủ**. Integration test cần xác nhận endpoint thật không gọi repository sai quyền, không thay field nhạy cảm, không trả dữ liệu private, kể cả qua GraphQL, batch và worker.

## 21. Bài tập vận dụng

Cho hệ thống:

~~~text
Document:
  id, tenantId, ownerId, title, content,
  status, approvedBy, approvedAt, createdAt, version

Member:
  id, userId, tenantId, role, active

Actions:
  document.updateTitle
  document.updateContent
  document.approve
  document.changeOwner
  tenant.membership.changeRole
~~~

Giả định `u17` là editor trong tenant t1, owner của `doc42` đang draft; `u18` là reviewer được phân công; `doc43` là tài liệu private do người khác sở hữu; `u19` là editor tại t2 nhưng không thuộc t1.

**Câu hỏi:**

1. `u17` cập nhật title nhưng gửi kèm `status=approved`. Xử lý?
2. `u17` chỉ gửi title với `doc42`. Cần kiểm những gì ngoài allowlist?
3. `u17` thêm `ownerId=u17` để sửa `doc43`. Có tạo quyền không?
4. `u19` có thể dùng role editor@t2 để sửa `doc42@t1` không?
5. Reviewer gửi `approvedBy` và `approvedAt` khi duyệt. Server có nên tin không?
6. `null` và field không xuất hiện khác nhau thế nào?
7. Vì sao `if(body.enabled)` có thể sai?
8. JSON Patch `move` từ `/secret` sang `/title` có an toàn nếu `/title` allowlisted?
9. Merge Patch xóa `security.mfaEnabled` cần kiểm gì?
10. Tại sao chỉ lọc key cấp đầu chưa đủ?
11. SQL chỉ `WHERE id = ?` có thể còn thiếu những điều kiện nào?
12. Một batch chứa một resource ngoài tenant có được tự động cập nhật không?
13. Vì sao một GraphQL mutation dùng ORM mass assignment vẫn nguy hiểm dù REST đã được sửa?
14. Audit nên ghi gì khi request chứa `role`?
15. Tại sao sau field filtering vẫn phải lọc response?

**Đáp án gợi ý:**

1. **Reject** theo strict contract; `status` không thuộc `document.updateTitle`.
2. Authentication, role/membership, tenant, owner, status/locked, action và guard DB/version.
3. **Không**; owner phải lấy từ resource thật.
4. **Không**; role không vượt tenant.
5. **Không**; server ghi người duyệt/thời điểm từ danh tính và clock tin cậy.
6. Absent có thể là không thay đổi, `null` là giá trị hoặc xóa tùy định dạng; phải có hợp đồng.
7. `false` là giá trị hợp lệ nhưng bị bỏ qua vì falsy.
8. **Không**, nguồn cũng có thể là field bí mật; tốt nhất không hỗ trợ move nếu không cần.
9. Kiểm quyền xóa nested field, action, business invariant và semantics Merge Patch.
10. Nested security field có thể đi qua một object cha hợp lệ.
11. Tenant, actor/owner, membership, status/lock, version/transaction.
12. Không, phải đánh giá từng object/field hoặc lọc tương đương.
13. Mọi entry point đều cần cùng chính sách/DTO và enforcement.
14. Actor, action, resource, tenant, tên field bị từ chối, reason, policy version và outcome; **không log giá trị bí mật**.
15. Input write permission khác output read permission; có thể có secret không được trả.

## 22. Checklist triển khai

- [ ] Request DTO riêng cho từng action; không nhận DB entity toàn phần.
- [ ] Schema strict/allowlist rõ ràng; unknown field và unauthorized field không đi vào ORM.
- [ ] Chỉ map field tường minh đã validate; không spread request body vào entity.
- [ ] Subject, membership, owner, tenant và status từ server đáng tin.
- [ ] RBAC/ABAC và object/tenant authorization trước mọi side effect.
- [ ] Tách field security/workflow/derived khỏi PATCH thông thường.
- [ ] Field authorization có thể phụ thuộc role, object, status và policy version.
- [ ] Định nghĩa reject hay strip; không báo thành công cho request bị loại toàn bộ một cách mơ hồ.
- [ ] Phân biệt field absent, `null`, false, zero và empty string.
- [ ] Nested object/array/map được kiểm đệ quy.
- [ ] JSON Patch kiểm op, canonical path, source/target; Merge Patch kiểm xóa field.
- [ ] GraphQL resolver, gRPC FieldMask, batch, worker và API legacy có policy tương đương.
- [ ] SQL update đúng cột allowlisted, tenant, actor, membership, trạng thái và version.
- [ ] Workflow changeRole/approve/publish là command riêng khi nhạy cảm.
- [ ] Response projection ngăn lộ field readonly/secret.
- [ ] Audit decision/filter/outcome có dữ liệu tối thiểu, không log payload nhạy cảm.
- [ ] Test mass assignment, nested injection, extra fields, cross-tenant, changed state, cache, concurrency và bypass.
- [ ] Action và field mới mặc định từ chối tới khi được review/cấp quyền.

**Điểm ghi nhớ:** **Được phép gọi API cập nhật không có nghĩa được phép sửa mọi thuộc tính của đối tượng.** Request field filtering phải được thực thi **ở server**, dựa vào action, object, tenant và context; chỉ chấp nhận field đã cấp quyền, dùng DTO và mapping tường minh, kiểm dữ liệu lồng nhau và bảo vệ khi ghi để chống **mass assignment, overposting và BOPLA**.
