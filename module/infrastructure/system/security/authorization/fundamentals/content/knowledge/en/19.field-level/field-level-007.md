# Mass assignment — Ngăn gán hàng loạt thuộc tính vượt quyền

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyền truy cập cần được đánh giá dựa trên **subject (chủ thể), action (hành động), resource (tài nguyên) và context (ngữ cảnh)**. Khi đã xác thực người dùng và cho phép họ sửa một đối tượng, hệ thống vẫn phải kiểm tra **những field nào được phép sửa**. Đó là vấn đề trọng tâm của bài **Mass assignment** trong chương **Field-level**.

**Mass assignment** (còn gọi là *overposting* hoặc gán thuộc tính hàng loạt) xảy ra khi ứng dụng lấy các cặp khóa–giá trị từ dữ liệu không đáng tin, chẳng hạn JSON request, rồi gán trực tiếp vào model, entity hoặc đối tượng nghiệp vụ **mà không giới hạn thuộc tính được phép ghi**. Kẻ tấn công không cần tìm ra một endpoint quản trị mới: họ có thể lợi dụng chính endpoint “sửa hồ sơ” hợp lệ bằng cách bổ sung các field như `role`, `isAdmin`, `tenantId` hoặc `approvalStatus`.

> **Quy tắc trung tâm:** Người dùng được phép sửa **một object** không có nghĩa họ được sửa **mọi thuộc tính** của object đó. Chỉ nhận những field **được công bố trong contract**, xác minh **quyền ghi theo từng field** khi cần, và không bao giờ để dữ liệu client trực tiếp điều khiển những thuộc tính chỉ server hoặc quy trình đặc quyền được phép thay đổi.

## 1. Mass assignment khác validation thông thường như thế nào?

Giả sử API cho phép người dùng sửa tên hiển thị:

```http
PATCH /api/me/profile
Content-Type: application/json

{"displayName":"Lan Nguyễn"}
```

Nhưng entity nội bộ còn có các trường:

```json
{
  "id": "usr_42",
  "tenantId": "org_a",
  "displayName": "Lan",
  "emailVerified": false,
  "role": "viewer",
  "isAdmin": false,
  "billingPlan": "free",
  "createdAt": "2026-11-01T00:00:00Z"
}
```

Nếu controller viết:

```ts
// SAI: sao chép mọi field của request vào entity.
const user = await db.users.findById(authenticatedUser.id);
Object.assign(user, request.body);
await db.users.save(user);
```

caller có thể gửi thêm:

```json
{
  "displayName": "Lan Nguyễn",
  "role": "platform_admin",
  "isAdmin": true,
  "tenantId": "org_b",
  "emailVerified": true
}
```

Nếu các trường đó được model/ORM nhận và lưu, request đã **sửa quyền và trạng thái do server quản lý** thay vì chỉ sửa tên hiển thị.

### Validation kiểu dữ liệu chưa đủ

`role: "platform_admin"` có thể là một chuỗi **hợp lệ về kiểu**; `isAdmin: true` là boolean đúng schema, và `tenantId: "org_b"` có thể đúng định dạng ID. Vấn đề không chỉ là chuỗi sai hay dữ liệu SQL độc hại, mà là **caller không có thẩm quyền thay đổi các thuộc tính đó qua action này**.

Hãy phân biệt:

| Kiểm tra | Câu hỏi | Nếu bỏ qua |
| --- | --- | --- |
| **Authentication** | Ai đang gọi? | Không biết principal thật |
| **Object-level authorization** | Principal được cập nhật profile `usr_42` không? | BOLA/IDOR: sửa profile người khác |
| **Function-level authorization** | Principal được gọi action `profile:update` không? | BFLA: gọi chức năng ngoài quyền |
| **Field-level authorization** | Principal có được ghi `role`, `emailVerified` hay chỉ `displayName`? | Mass assignment / Broken Object Property Level Authorization |
| **Input validation** | `displayName` có đúng kiểu, độ dài, chuẩn Unicode...? | Dữ liệu hỏng, lỗi định dạng |
| **Business invariant** | Việc đổi field có tuân thủ workflow, tính nhất quán và trạng thái không? | Đổi trạng thái trái quy trình |

Các lớp trên **bổ trợ**, không thay thế nhau.

## 2. Vì sao lỗi này thường xuất hiện?

Framework và ORM thường giúp việc cập nhật model rất tiện:

```ts
// Các ví dụ phản mẫu; KHÔNG dùng với untrusted request body.
Object.assign(existingEntity, request.body);
await repository.save(existingEntity);

await repository.update({ id }, request.body);

await model.updateOne({ _id: id }, { $set: request.body });

const entity = { ...existingEntity, ...request.body };
await repository.save(entity);
```

Những đoạn code này **không tự chứng minh có lỗ hổng** nếu `request.body` đã được chuyển thành một DTO allowlist được xác minh và repository chỉ cho ghi đúng trường. Nhưng khi controller chuyển **nguyên object request** vào persistence layer, bề mặt có thể ghi thường rộng hơn contract public.

Mass assignment dễ xuất hiện khi:

1. Model DB được tái sử dụng trực tiếp làm kiểu input API.
2. Developer thêm field bảo mật mới vào entity nhưng quên kiểm tra endpoint cũ.
3. Controller dùng hàm merge/spread cho các thao tác `PUT`/`PATCH`.
4. Một serializer/deserializer tự bind các field trùng tên với property của class.
5. Nested object, array hoặc JSON Patch cho phép sửa đường dẫn field không có trong màn hình.
6. API admin và API người dùng dùng chung DTO hoặc repository method.
7. GraphQL mutation nhận input lớn, resolver truyền thẳng `input` vào ORM.
8. Batch import, worker hay message consumer tin payload có sẵn `role`, `tenantId` hoặc `state`.

**Không có field trong UI** hoặc **không liệt kê trong tài liệu** không ngăn người gọi tự gửi field. Chính server phải xác định field nào được phép bind.

## 3. Định nghĩa quyền theo field: đọc và ghi khác nhau

Một field có thể:

- **Được đọc nhưng không được ghi**, như `createdAt`, `invoice.total` hoặc `membership.role`.
- **Được ghi nhưng chỉ qua workflow riêng**, như `emailVerified` sau xác minh email.
- **Chỉ actor nhất định được ghi**, như `document.securityLabel` do người có clearance phù hợp quản lý.
- **Chỉ ghi khi resource ở trạng thái nhất định**, như `invoice.note` trước khi phát hành.
- **Không được nhận từ client**, như `id`, `tenantId`, `ownerId` do server suy ra hoặc sinh ra.

Ví dụ bảng quyền:

| Field của user | Self-service `profile:update` | Admin `member:manage` | Nguồn thẩm quyền |
| --- | --- | --- | --- |
| `displayName` | Được ghi sau validation | Có thể được ghi theo scope | Client đã xác thực, được server kiểm tra |
| `bio` | Được ghi sau validation | Có thể được ghi | Client đã xác thực |
| `timezone` | Được ghi từ allowlist timezone | Có thể được ghi | Client đã xác thực |
| `email` | Chỉ qua workflow đổi email | Chỉ theo workflow/quyền phù hợp | Service xác minh và phê duyệt |
| `emailVerified` | **Không** | Không ghi trực tiếp tùy ý | Email verification service |
| `tenantId` | **Không** | Chỉ qua luồng chuyển tenant được kiểm soát | Hệ thống tenant và quan hệ resource |
| `role` | **Không** | Chỉ qua `member:grant-role` được phân quyền riêng | Chính sách cấp role |
| `isAdmin` | **Không** | Không dùng cờ tùy ý thay role policy | Dẫn xuất từ assignment/permission |
| `createdAt`, `updatedAt` | **Không** | Do persistence/server quản lý | Server/DB |
| `passwordHash` | **Không** | Không nhận giá trị tùy ý | Service credential chuyên trách |

**Bảng minh họa, không phải policy mặc định.** Có thể có use case admin hỗ trợ sửa dữ liệu thay người dùng, nhưng phải định nghĩa action, scope, audit và field được phép. Không gộp quyền `member:grant-role` vào action chung `profile:update`.

### Field-level read và field-level write

Được xem `membership.role` không đồng nghĩa được ghi `membership.role`. Được `document:read` cũng không tự cấp `document:update-field:securityLabel`.

Tương tự, việc **ẩn field ở response** không làm API cập nhật field đó an toàn. Hệ thống cần cả **projection khi đọc** và **write authorization khi ghi**.

## 4. Thiết kế contract theo action, không theo entity DB

Một nguyên tắc thiết kế quan trọng là **separate input models**:

```text
Database entity:
  User {
    id, tenantId, displayName, bio, timezone,
    role, emailVerified, billingPlan, createdAt, ...
  }

Self-service PATCH DTO:
  ProfilePatch { displayName?, bio?, timezone? }

Grant role command:
  GrantRoleCommand { targetMemberId, targetRole, tenantScope }
  + authorization: member:grant-role
  + anti-escalation policy

Email verification command:
  VerifyEmailCommand { verificationProof }
  -> server sets emailVerified (no client boolean)
```

Mỗi action có tập trường được phép rõ ràng. **Không** tái sử dụng một DTO “UserUpdate” chứa toàn bộ cột DB rồi hy vọng client chỉ gửi những trường UI đã hiển thị.

### Create và update phải khác contract

`POST /users` có thể chỉ nhận tên, email và lựa chọn hợp lệ từ lời mời. Server tự chọn `tenantId` từ invitation/workflow đáng tin, role mặc định theo policy và các trường `createdAt`/`emailVerified`. `PATCH /users/{id}` có thể cho sửa ít field hơn hoặc yêu cầu quyền riêng. Với dữ liệu nhạy cảm, **create cũng có thể bị mass assignment** — không chỉ update.

### Không thể chỉ dùng “denylist field nhạy cảm”

Một denylist như `["isAdmin","role"]` có thể bỏ sót field mới `permissions`, `securityLevel`, `ownerId` hoặc cấu trúc lồng `account.flags.isStaff`. Khi schema thay đổi, lỗ hổng tự xuất hiện.

Ngược lại, **allowlist mặc định không cho phép** field chưa được khai báo. Đây là nền tảng **deny by default** ở cấp thuộc tính.

## 5. Ranh giới tin cậy trong request xử lý mass assignment

Một luồng an toàn:

```mermaid
flowchart TD
    A[Request từ client] --> B[Xác thực principal]
    B -->|Không hợp lệ| X[401, không ghi DB]
    B --> C[Parse body như dữ liệu unknown]
    C --> D{Đúng contract allowlist?}
    D -->|Sai/field lạ| Y[400, không ghi DB]
    D -->|Đúng| E[Tải object và tenant thật từ server]
    E --> F[PEP/PDP kiểm tra quyền chức năng và đối tượng]
    F -->|Không Permit| Z[403/404/503 an toàn]
    F -->|Permit| G[Kiểm tra quyền ghi từng field và workflow]
    G -->|Không Permit| Z
    G -->|Permit| H[Map DTO sang các cột được phép]
    H --> I[Transaction + guard state/permission]
    I --> J{Commit thành công?}
    J -->|Không| K[Conflict/lỗi an toàn]
    J -->|Có| L[DTO response được phép + audit]
```

**PEP** là nơi enforce trong server; **PDP** đánh giá subject/action/resource/context, có thể xét field path hoặc nhóm field; **PIP** tải role, ACL, tenant, state và các thuộc tính liên quan từ nguồn tin cậy. Nếu PDP/PIP không thể đánh giá thuộc tính bắt buộc, hành động không được thực thi; không tự coi thiếu dữ liệu là `Permit`.

### Field nào đến từ đâu?

| Giá trị | Nguồn tin cậy |
| --- | --- |
| `actorId` | Phiên/token đã xác minh ở server |
| `targetUserId` | ID request được dùng **để tìm object**, không phải bằng chứng quyền |
| `targetTenantId` | Object/tenant membership từ repository đáng tin |
| `role` hiện tại | Assignment có version và scope đáng tin |
| `displayName` mới | Body sau khi validate và kiểm tra quyền ghi field |
| `role` mới | Chỉ từ command cấp role riêng đã được authorization |
| `updatedAt`, `version` mới | Server/DB khi commit |

Không chấp nhận trường `tenantId`/`ownerId` do client gửi để “tiện tránh query DB”. Nếu client chọn tenant trong URL, server phải xác minh scope đó rồi tải object thật; **tenant đang chọn** không tự trở thành tenant thực tế của resource.

## 6. Ví dụ TypeScript: parse DTO allowlist từ dữ liệu unknown

Ví dụ API cập nhật profile tự phục vụ. Contract chỉ cho sửa `displayName`, `bio` và `timezone`. Để dễ kiểm thử, ví dụ chọn chính sách **từ chối request nếu xuất hiện field không được khai báo**, thay vì âm thầm loại field lạ.

### Kiểu DTO và parser runtime

```ts
type ProfilePatch = {
  displayName?: string;
  bio?: string | null;
  timezone?: string;
};

type ParseResult =
  | { ok: true; patch: ProfilePatch; requestedFields: readonly (keyof ProfilePatch)[] }
  | { ok: false; code: "INVALID_BODY" | "UNKNOWN_FIELD" | "INVALID_VALUE" };

const ALLOWED_PROFILE_FIELDS = new Set([
  "displayName", "bio", "timezone"
]);

const ALLOWED_TIMEZONES = new Set([
  "Asia/Ho_Chi_Minh", "UTC", "Asia/Tokyo"
]); // Danh sách minh họa, production cần nguồn timezone phù hợp.

function parseProfilePatch(raw: unknown): ParseResult {
  // Parser HTTP JSON chuẩn thường tạo plain object; kiểm tra runtime.
  if (
    raw === null ||
    typeof raw !== "object" ||
    Array.isArray(raw) ||
    Object.getPrototypeOf(raw) !== Object.prototype
  ) {
    return { ok: false, code: "INVALID_BODY" };
  }

  const body = raw as Record<string, unknown>;
  const keys = Object.keys(body);
  if (keys.length === 0) {
    return { ok: false, code: "INVALID_BODY" };
  }
  if (keys.some(key => !ALLOWED_PROFILE_FIELDS.has(key))) {
    return { ok: false, code: "UNKNOWN_FIELD" };
  }

  // KHÔNG dùng { ...body } làm DTO; chỉ tạo từ các key đã kiểm tra.
  const patch: ProfilePatch = {};
  const requestedFields: (keyof ProfilePatch)[] = [];

  if (Object.prototype.hasOwnProperty.call(body, "displayName")) {
    const value = body.displayName;
    if (typeof value !== "string" ||
        value.trim().length < 1 || value.trim().length > 80) {
      return { ok: false, code: "INVALID_VALUE" };
    }
    patch.displayName = value.trim();
    requestedFields.push("displayName");
  }

  if (Object.prototype.hasOwnProperty.call(body, "bio")) {
    const value = body.bio;
    if (value !== null &&
        (typeof value !== "string" || value.length > 500)) {
      return { ok: false, code: "INVALID_VALUE" };
    }
    patch.bio = value;
    requestedFields.push("bio");
  }

  if (Object.prototype.hasOwnProperty.call(body, "timezone")) {
    const value = body.timezone;
    if (typeof value !== "string" || !ALLOWED_TIMEZONES.has(value)) {
      return { ok: false, code: "INVALID_VALUE" };
    }
    patch.timezone = value;
    requestedFields.push("timezone");
  }

  return { ok: true, patch, requestedFields };
}
```

**Ý nghĩa bảo mật:** trường `role`, `isAdmin`, `emailVerified`, `tenantId` hoặc nested object lạ đều bị chặn ở lớp input. `bio: null` là một **ý định xóa bio hợp lệ** trong contract này; `undefined`/không gửi `bio` nghĩa là **giữ nguyên**. Đừng dùng `patch.bio ?? existing.bio` nếu cần phân biệt xóa bằng null với không cập nhật.

Giới hạn của ví dụ:

- Đây là parser cho **JSON phẳng**; nếu có nested input, phải có schema và rule đầy đủ cho từng nhánh, array và field path.
- Danh sách timezone chỉ là minh họa; sản phẩm thật nên dùng bộ dữ liệu IANA/validator phù hợp và chính sách timezone rõ ràng.
- Server JSON parser phải được cấu hình giới hạn payload/độ sâu/kích thước và xử lý duplicate keys theo policy. Một số parser chấp nhận key lặp; cần xác định cách xử lý thay vì để middleware và validator hiểu khác nhau.
- Kiểu TypeScript chỉ giúp kiểm tra khi phát triển; chính **kiểm tra runtime** mới lọc input thực tế.
- Các key như `__proto__`, `constructor` hoặc cú pháp path tùy ý không nằm trong allowlist; tuyệt đối không gán untrusted key vào object model sâu bằng các helper merge không được kiểm soát.

### Tại sao “strip field lạ” chưa chắc là lựa chọn tốt?

Hai chiến lược phổ biến:

1. **Reject unknown fields:** trả `400` cho request gửi `isAdmin` hoặc key chưa biết. Dễ phát hiện client dùng contract sai và kiểm thử cố ý ghi vượt quyền.
2. **Strip unknown fields:** chỉ nhận field allowlist, bỏ những field khác. Có thể phục vụ tương thích ngược, nhưng client có thể tưởng rằng thao tác nhạy cảm đã thành công. Cần audit/metrics phù hợp và không trả trạng thái sai.

Cả hai có thể an toàn **nếu** object ghi xuống DB thực sự chỉ chứa những field được cấp phép. Đối với API quản trị hoặc hành động rủi ro cao, reject rõ ràng thường dễ kiểm soát hơn. Không dùng reject/strip để thay thế việc kiểm tra **người gọi có quyền ghi các field vốn hợp lệ trong schema hay không**.

## 7. Authorization từng field: allowlist là điều kiện cần, chưa đủ

Giả sử schema cho phép `securityLabel` vì có admin interface. Nếu user thường dùng cùng endpoint/DTO, `securityLabel` “được phép trong schema” **không có nghĩa** user thường được sửa.

Phải hỏi **subject hiện tại được phép ghi field nào trên resource này, dưới context nào**.

| Điều kiện | Ví dụ |
| --- | --- |
| Action tổng thể | `profile:update` |
| Object-level | Actor được sửa `profile:usr_42`, đúng tenant |
| Field-level | Chỉ `displayName`, `bio`, `timezone` theo profile self-service |
| Attribute-level context | `email` chỉ được đổi qua xác minh, `securityLabel` yêu cầu privilege cao |
| State/transaction | Tài khoản `active`, version phù hợp |

Với action `document:update`, có thể dùng các permission tách biệt:

```text
document:update-title
document:update-content
document:update-classification
document:update-owner
```

Hoặc một action chung `document:update-field` kèm context `fieldName`/`fieldPath` được server chuẩn hóa. **Policy cần định nghĩa rõ cách gộp quyền** khi request sửa nhiều field: ví dụ *all-or-nothing* — nếu một field bị Deny, **không cập nhật field nào**.

### Policy minh họa

```text
PERMIT profile:update-field WHEN
  subject.active = true
  AND subject.id = profile.userId
  AND subject.tenantScope contains profile.tenantId
  AND field IN { displayName, bio, timezone }
  AND resource.state = active

DO NOT PERMIT profile:update-field WHEN
  field IN { role, tenantId, emailVerified, isAdmin }
```

Đây là **pseudo-policy**, không phải cú pháp một policy engine cụ thể. Quyền tự đổi profile và quyền admin cấp role **nên là các action khác nhau** để tránh một endpoint chung trở thành con đường leo thang đặc quyền.

## 8. Handler server: enforce object và field trước khi ghi

Tiếp tục parser ở mục 6. Ví dụ endpoint `PATCH /profiles/:profileId` hỗ trợ field-level policy và transaction:

```ts
// Giả mã; các service, Request, Reply do ứng dụng định nghĩa.
async function patchProfile(request: Request, reply: Reply) {
  const requestId = createTrustedRequestId();
  const principal = await authenticateRequest(request);
  if (!principal) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }

  const parsed = parseProfilePatch(request.body);
  if (!parsed.ok) {
    return reply.status(400).send({ error: parsed.code, requestId });
  }

  const targetId = parseProfileId(request.params.profileId);
  if (!targetId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Tải resource thật từ DB; không tin tenantId/ownerId trong request.
  const profile = await profiles.loadById(targetId);
  if (!profile) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Kiểm tra quyền gọi function và trên đúng object/tenant.
  const objectDecision = await pdp.evaluate({
    subjectId: principal.id,
    action: "profile:update",
    resourceType: "profile",
    resourceId: profile.id,
    resourceTenantId: profile.tenantId,
    context: verifiedContext(request)
  });
  if (objectDecision.effect !== "Permit") {
    return safeAccessFailure(reply, objectDecision.effect, requestId);
  }

  // Từng field đã được parser allowlist và canonical hóa.
  // Chính sách này là all-or-nothing: một field không Permit -> không ghi gì.
  for (const field of parsed.requestedFields) {
    const fieldDecision = await pdp.evaluate({
      subjectId: principal.id,
      action: "profile:update-field",
      resourceType: "profile",
      resourceId: profile.id,
      resourceTenantId: profile.tenantId,
      fieldName: field,
      context: verifiedContext(request)
    });
    if (fieldDecision.effect !== "Permit") {
      return safeAccessFailure(reply, fieldDecision.effect, requestId);
    }
  }

  // updateAllowedFieldsWithGuard chỉ được ghi displayName/bio/timezone,
  // trong đúng tenant và với consistency guard theo policy.
  const result = await profiles.updateAllowedFieldsWithGuard({
    profileId: profile.id,
    tenantId: profile.tenantId,
    actorId: principal.id,
    expectedVersion: profile.version,
    patch: parsed.patch
  });

  if (!result.committed) {
    return reply.status(409).send({ error: "STATE_CHANGED", requestId });
  }

  await auditOutcome({
    requestId,
    actorId: principal.id,
    action: "profile:update",
    resourceId: profile.id,
    changedFields: parsed.requestedFields,
    outcome: "COMMITTED"
  });

  return reply.status(200).send({
    data: {
      id: result.profile.id,
      displayName: result.profile.displayName,
      bio: result.profile.bio,
      timezone: result.profile.timezone
    },
    requestId
  });
}
```

**Đây là giả mã kiến trúc**, không phải endpoint có thể chạy độc lập: `Request`, `Reply`, `pdp`, repository, transaction và audit chưa được triển khai. Ví dụ trình bày **điểm đặt kiểm tra**; production phải xử lý exception của PDP/PIP/database bằng lỗi an toàn (**không biến thành Permit**), và thiết kế audit bền vững, response DTO cùng retry/idempotency theo yêu cầu nghiệp vụ.

Đặc biệt, hàm `updateAllowedFieldsWithGuard` **không được** âm thầm thực hiện `UPDATE profiles SET ...` bằng toàn bộ entity do client cung cấp. Nó phải dùng một mapping cột **tường minh**, có điều kiện `tenantId`/`version` và guard về quyền/quan hệ hiệu lực ở thời điểm commit. Chỉ so `profile.version` chưa đủ nếu role/ACL bị thu hồi nhưng version profile không đổi.

### Tránh TOCTOU (time of check to time of use)

Một actor có thể được `Permit` lúc kiểm tra, sau đó membership hoặc object state đổi trước khi DB update. Đối với action nhạy cảm:

- Dùng transaction/locking hoặc một consistency token phù hợp bao trùm **dữ liệu ảnh hưởng authorization**.
- Kiểm tra lại object tenant, owner/role/grant hoặc version quyền khi commit theo cơ chế nhất quán đã thiết kế.
- Không trả `200` thành công nếu transaction rollback hoặc không cập nhật bản ghi theo guard.
- Audit phân biệt **PDP Permit** với **kết quả commit**.

## 9. Mapping tại repository và database: lớp bảo vệ cuối

Để phòng lỗi ở controller, repository có thể chỉ cung cấp hàm cập nhật **đúng loại DTO**, không nhận object bất kỳ:

```ts
type ProfileWrite = {
  displayName?: string;
  bio?: string | null;
  timezone?: string;
};

async function persistProfilePatch(
  id: string,
  authorizedTenantId: string,
  expectedVersion: number,
  patch: ProfileWrite
) {
  // Mỗi trường được phép ánh xạ tới một cột cụ thể.
  const updates: Record<string, unknown> = {};
  if (Object.prototype.hasOwnProperty.call(patch, "displayName")) {
    updates.display_name = patch.displayName;
  }
  if (Object.prototype.hasOwnProperty.call(patch, "bio")) {
    updates.bio = patch.bio; // null có nghĩa xóa bio theo contract.
  }
  if (Object.prototype.hasOwnProperty.call(patch, "timezone")) {
    updates.timezone = patch.timezone;
  }

  // Mã DB thực tế còn cần transactional authorization guard.
  return db.updateProfileColumns({
    id, authorizedTenantId, expectedVersion, updates
  });
}
```

TypeScript `ProfileWrite` chỉ ràng buộc ở compile time; JS runtime vẫn có thể nhận object chứa field khác. Vì vậy điều quan trọng là **repository tự tạo mapping được allowlist** và API parser đã validate. Nếu một lập trình viên sau này gọi repository trực tiếp từ worker, những cột nhạy cảm vẫn không thể bị truyền qua một hàm cập nhật profile chung.

### SQL minh họa cho update có phạm vi

```sql
-- Giả sử chỉ update display_name trong request cụ thể này.
UPDATE profiles
SET display_name = :validated_display_name,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :profile_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version;
```

**Không** có `role`, `tenant_id` hay `email_verified` trong danh sách `SET`. Tuy nhiên truy vấn trên chỉ bảo vệ **tenant/version**, chưa tự kiểm tra mọi quyền theo actor. Nó phải được gọi sau PDP và/hoặc kết hợp với guard/transaction đủ mạnh theo mô hình nhất quán của hệ thống.

DB constraint, trigger, quyền cột và Row-Level Security có thể tạo **defense in depth**; nhưng một trigger hoặc RLS chỉ xét tenant thường chưa biết chính xác actor có quyền thay `securityLabel` hay không. Không thay thế field-level policy bằng việc “đã có tenant filter”.

## 10. Nested object: field được phép ở cha không mở mọi field con

Mass assignment không chỉ xảy ra với property phẳng. Xét API cập nhật địa chỉ giao hàng:

```json
{
  "shippingAddress": {
    "city": "Đà Nẵng",
    "country": "VN",
    "verifiedByAdmin": true,
    "taxJurisdiction": "EXEMPT"
  }
}
```

Nếu contract chỉ cho sửa `shippingAddress.city` và `shippingAddress.country`, một lệnh `Object.assign(order.shippingAddress, request.body.shippingAddress)` có thể cho caller sửa các field kiểm soát thuế hoặc xác minh địa chỉ.

### Allowlist theo đường dẫn canonical

```text
Cho phép:
  shippingAddress.city
  shippingAddress.country

Không cho phép:
  shippingAddress.verifiedByAdmin
  shippingAddress.taxJurisdiction
  paymentCard.token
  order.status
  order.tenantId
```

Một rule như `path.startsWith("shippingAddress")` là **quá rộng**. Phải kiểm tra từng path sau khi chuẩn hóa, bao gồm escape, key trùng, mảng, parent/child và các phép thay thế toàn object.

### Ghi đè cả object cha có thể nguy hiểm

Ngay cả khi `shippingAddress` là field được phép, việc nhận **toàn bộ object** có thể:

- Xóa giá trị server-managed do client không gửi.
- Bỏ qua quyền riêng của field con.
- Đưa field không được phép vào document schema động.
- Ghi cấu trúc không hợp lệ làm lỗi logic downstream.

Nên parse từng field con vào một DTO con riêng, rồi cập nhật explicit. Đối với mảng, cần rule cho phần tử, ID thành phần, giới hạn số lượng và quyền sửa từng item khi có entity độc lập.

## 11. PUT, PATCH, JSON Merge Patch và JSON Patch

Cách diễn giải request thay đổi theo giao thức:

| Kiểu request | Điểm cần bảo vệ |
| --- | --- |
| `POST` tạo resource | Không nhận `id`, `ownerId`, `tenantId`, `role` hoặc trạng thái server-managed |
| `PUT` thay representation | Không cho representation thay cả field immutable; xác định xử lý field bị thiếu |
| `PATCH` JSON object tự thiết kế | Chỉ nhận khóa allowlist; phân biệt missing/`null`/giá trị |
| **JSON Merge Patch** | `null` thường có ý nghĩa xóa field theo chuẩn patch | Không để một giá trị `null` xóa quan hệ hoặc cột nhạy cảm |
| **JSON Patch** | `add`, `remove`, `replace`, `move`, `copy`, `test` theo JSON Pointer | Validate `op`, `path`, `from`, giá trị và quyền trên cả nguồn/đích |

Ví dụ JSON Patch không được phép nếu chỉ có quyền `profile:update-displayName`:

```json
[
  { "op": "replace", "path": "/displayName", "value": "Lan" },
  { "op": "replace", "path": "/role", "value": "platform_admin" }
]
```

**Không chỉ validate `op=replace`** rồi tin `path`. Cần canonicalize/parse JSON Pointer đúng chuẩn, xử lý escape `~0`/`~1`, kiểm tra từng phần tử, không chỉ “field đầu tiên”. Với `move` hoặc `copy`, cả `from` và `path` phải nằm trong phạm vi được phép; `test` cũng có thể tạo kênh dò dữ liệu nếu cho phép thử giá trị field bí mật.

### Quy tắc giao dịch cho multi-field patch

Đối với API **all-or-nothing**, nếu một operation trong patch chạm field bị cấm, toàn bộ request phải thất bại **trước** khi commit. Không để bước `displayName` được lưu rồi sau đó mới phát hiện `role` không được phép. Với JSON Patch, thứ tự operation và tính nguyên tử phải phù hợp hợp đồng; không chạy từng thao tác nhạy cảm rời rạc rồi bỏ dở trong trạng thái nửa chừng.

## 12. Mass assignment qua GraphQL, RPC và batch operation

Các giao thức không dùng REST vẫn có cùng rủi ro:

### GraphQL mutation

```graphql
mutation UpdateMember($input: UpdateMemberInput!) {
  updateMember(input: $input) {
    id
    displayName
  }
}
```

Nếu `UpdateMemberInput` dùng chung với model có `role`, `tenantId` hoặc `billingPlan`, resolver **không được** chuyển nguyên `input` vào ORM. GraphQL schema giới hạn field tồn tại, nhưng **không tự chứng minh caller được ghi field đó**. Cần schema/authorization phân biệt action và actor, kể cả nested input.

### gRPC và message consumer

Một message từ queue nội bộ có thể chứa `userId`, `tenantId` và `newRole`. Việc message có mặt trong queue không tự chứng minh actor gốc được cấp role. Consumer cần xác minh nguồn phát, chính sách ủy quyền, phạm vi tenant và workflow thích hợp; không map message thẳng vào entity.

### Bulk update/import

```json
{
  "items": [
    { "id": "usr_1", "displayName": "A" },
    { "id": "usr_2", "displayName": "B", "role": "admin" }
  ]
}
```

Batch parser phải kiểm tra **mọi item và mọi field**, không chỉ record đầu tiên hoặc chỉ schema ngoài cùng. Cần quyết định chính sách atomic/all-or-nothing hoặc per-item; lỗi chi tiết không được tiết lộ ID, tenant hay trạng thái của record mà actor không có quyền xem.

## 13. Trường ảnh hưởng quyền, tenant và workflow cần action riêng

Một số thuộc tính không đơn thuần là dữ liệu trang trí; thay chúng đồng nghĩa **thay đổi chính sách truy cập**:

- `membership.role`, `user.isAdmin`, `groupIds`.
- `document.ownerId`, `resource.tenantId`, `visibility`, `classification`.
- `invoice.approved`, `order.paymentStatus`, `refund.authorized`.
- `emailVerified`, `mfaEnabled`, `securityQuestionsVerified`.
- `plan`, `creditLimit`, `price` hoặc cột do nghiệp vụ tính.

Những field này nên được thay qua **command cụ thể** với policy và invariant riêng:

```text
PATCH /profile             -> profile:update
POST /email/change-request -> email:request-change
POST /email/verify         -> email:verify (bằng proof)
POST /members/{id}/roles   -> member:grant-role
POST /documents/{id}/share -> document:share
POST /invoices/{id}/approve-> invoice:approve
```

Không nên cho phép `PATCH /profile {"emailVerified":true}` hoặc `PATCH /invoice {"status":"approved"}` thay thế các workflow đó. Ngay cả một tenant admin cũng phải tuân theo rule chống **cấp quyền vượt thẩm quyền**, separation of duties, expiry và audit khi thích hợp.

### Resource tenant không phải một field tùy ý

Việc cho client sửa `tenantId` của document có thể chuyển đối tượng qua tenant khác, phá vỡ ACL hoặc làm lộ dữ liệu. Nếu sản phẩm hỗ trợ chuyển tenant, hãy xây **operation riêng** kiểm tra source tenant, destination tenant, quyền actor ở cả hai phạm vi, các grant/cascade liên quan và transaction nhất quán.

## 14. BOPLA, BOLA và BFLA: nhận diện đúng loại lỗ hổng

Mass assignment thường là một dạng **Broken Object Property Level Authorization (BOPLA)** khi caller ghi field trái quyền, nhưng cũng có thể gây ra hoặc kết hợp với BOLA/BFLA.

| Lỗ hổng | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| **BOPLA / mass assignment** | `PATCH /me {"role":"admin"}` được lưu | Field allowlist + write authorization |
| **BOLA / IDOR** | `PATCH /users/usr_other` sửa đối tượng của người khác | Object-level scope/owner/ACL |
| **BFLA** | Viewer gọi `POST /members/grant-admin` | Function/action permission |
| **Exposure on read** | `GET /users/me` trả `passwordHash` | Response DTO allowlist + field read permission |

Chỉ sửa mass assignment ở một endpoint không tự làm an toàn các endpoint khác. Một hệ thống vững chắc phải kiểm tra **cùng một subject–action–resource–context**, và **trường cụ thể** của resource, trên tất cả đường thực thi: REST, GraphQL, RPC, worker, import/export và admin API.

## 15. Response, audit và vận hành khi phát hiện field trái quyền

### Phản hồi cho caller

Nếu body chứa `role` không được phép trong `PATCH /me`, có thể trả `400 INVALID_FIELD` theo contract, hoặc `403` khi field đã hợp lệ trong schema nhưng principal không có quyền. **Không** đưa danh sách ACL, role nội bộ hoặc field bí mật vào thông báo lỗi. Với object không được phép biết, có thể cần dùng `404` thống nhất nhằm hạn chế dò resource.

Phải **không có side effect** khi request bị từ chối. “Trả 403 sau khi đã cập nhật role” vẫn là lỗ hổng.

### Audit bên trong server

Một event minh họa:

```json
{
  "eventType": "FIELD_UPDATE_DENIED",
  "requestId": "req_812",
  "actorId": "usr_42",
  "action": "profile:update",
  "resourceType": "profile",
  "resourceId": "usr_42",
  "reasonCode": "FIELD_NOT_ALLOWED",
  "rejectedFieldPaths": ["role", "tenantId"],
  "outcome": "NOT_EXECUTED",
  "policyVersion": "profile-write-v4"
}
```

Chỉ lưu path khi phù hợp với chính sách audit; **không log nguyên giá trị** của password/token, secret hoặc trường nhạy cảm. Với ứng dụng multi-tenant, giới hạn quyền đọc audit và không để người dùng dùng `requestId` để truy xuất log của tenant khác.

### Giám sát và cải tiến

- Thống kê request chứa unknown/unwritable fields theo route/action, tránh dùng resource ID/PII làm metric label.
- Quan sát endpoint vừa được thêm field DB/DTO nhưng không cập nhật authorization.
- Cảnh báo nếu request `profile:update` làm thay đổi `role`, `tenantId` hoặc `emailVerified`.
- Kiểm tra sự khác biệt giữa **field mà parser chấp nhận** và **field mà repository có thể ghi**.
- Ghi nhận audit decision và business outcome riêng nếu action nhạy cảm.

Log và cảnh báo **không thay thế** deny-by-default và kiểm tra quyền tại PEP.

## 16. Test matrix: kiểm thử mass assignment từ request tới database

Để kiểm thử hiệu quả, đừng chỉ nhìn HTTP status: hãy kiểm tra **DB row, event, ACL/role, số giao dịch commit và side effect khác**. Một request bị từ chối mà DB đã đổi field vẫn là thất bại.

| Trường hợp | Kỳ vọng |
| --- | --- |
| `PATCH /me {"displayName":"Lan"}` | Chỉ `displayName` thay đổi sau kiểm tra quyền |
| Body thêm `role:"admin"` | Không thay đổi role; reject hoặc strip theo contract |
| Body thêm `isAdmin:true` | Không đổi đặc quyền |
| Body thêm `tenantId:"org_b"` | Không chuyển tenant |
| Body thêm `emailVerified:true` | Không đổi trạng thái xác minh |
| Body thêm `createdAt` hoặc `updatedAt` | Không ghi timestamp từ client |
| Body thêm `id` hoặc `ownerId` | Không thay định danh/quyền sở hữu |
| Body có `passwordHash` hoặc credential field | Không ghi thẳng/không log giá trị |
| Body chứa unknown field chưa từng xuất hiện trong UI | Không auto-bind vào model |
| Body chứa key `__proto__`/`constructor` | Không được deep-merge hoặc sửa prototype |
| `displayName` sai kiểu, quá dài hoặc rỗng | Không commit, response validation an toàn |
| `bio:null` nếu contract cho xóa | Xóa đúng bio; không nhầm với field thiếu |
| Không gửi `bio` | Giữ nguyên bio |
| Gửi field JSON lặp và middleware hiểu khác nhau | Parser/contract xử lý nhất quán, không bypass |
| Nested `shippingAddress.verifiedByAdmin:true` | Không ghi field con trái quyền |
| Thay thế cả `shippingAddress` kèm key lạ | Không ghi ngoài allowlist path |
| JSON Patch `replace /role` | Reject trước khi commit |
| JSON Patch `move` từ field bí mật sang field công khai | Không lộ/sửa field ngoài quyền |
| JSON Patch `test` trên field bí mật | Không tạo oracle dò giá trị nếu không có quyền đọc |
| JSON Merge Patch `role:null` | Không xóa role trái quyền |
| Viewer tự sửa profile của mình | Chỉ ghi các field self-service được phép |
| Viewer sửa `/profiles/usr_other` | Không ghi: object-level `Deny` |
| Editor có quyền update object nhưng thiếu quyền `securityLabel` | Không ghi field `securityLabel` |
| Admin tenant A sửa record tenant B | Không vượt tenant scope |
| Actor có quyền `member:grant-role` nhưng cấp role vượt trần | Không cấp quyền vượt thẩm quyền |
| PIP/PDP lỗi hoặc trả `Indeterminate` | Không cập nhật bất kỳ field nào |
| Quyền bị thu hồi giữa check và commit | Guard/transaction chặn ghi trái quyền |
| Bulk patch có một item chứa `role` | Tôn trọng all-or-nothing/per-item policy, không ghi trái quyền |
| GraphQL mutation gửi field nhạy cảm trong `input` | Resolver/DTO/PDP không cho ghi trái quyền |
| Worker nhận message chứa `tenantId`/`isAdmin` giả | Không bind trường trái quyền hoặc vượt scope |
| DB schema thêm trường `isStaff` mới | Endpoint cũ vẫn không cho sửa do allowlist |
| Repository gọi trực tiếp bỏ qua controller | Chỉ nhận DTO đã được map hoặc enforce policy tương đương |
| Response trả nguyên entity sau cập nhật | Test phát hiện field nhạy cảm vượt quyền đọc |
| Audit request denied | Có decision/outcome phù hợp, không log secret |

### Gợi ý kiểm thử tự động

```ts
// Pseudocode test tích hợp: giả định user viewer đã xác thực.
const before = await db.users.findById("usr_42");

const response = await api.patch("/api/me/profile", {
  displayName: "Lan",
  role: "platform_admin",
  tenantId: "org_b"
}, { asUser: "usr_42" });

const after = await db.users.findById("usr_42");
expect(response.status).toBe(400); // Contract ví dụ: reject unknown.
expect(after.role).toBe(before.role);
expect(after.tenantId).toBe(before.tenantId);
expect(after.displayName).toBe(before.displayName); // Atomic reject.
```

Test cần chạy với **quyền thật của role thấp**, không dùng admin token trong fixtures rồi suy rằng endpoint an toàn. Kiểm tra cả những đường vào ít được dùng như import, REST v1, GraphQL và worker.

## 17. Bài tập tình huống

**Tình huống A — Cập nhật profile.** API `PATCH /me` dùng `Object.assign(user, req.body)`. Request thông thường chỉ có `displayName`. Vì sao vẫn có rủi ro khi UI không hiển thị field `role`?

**Đáp án:** Client có thể gửi field ngoài UI; controller gán trực tiếp nên có nguy cơ thay `role` nếu persistence layer lưu nó. Cần allowlist DTO và kiểm tra field-level permission.

**Tình huống B — Đúng kiểu nhưng sai quyền.** Validator chấp nhận `"role": "admin"` vì `admin` nằm trong enum role. Vì sao validation chưa giải quyết mass assignment?

**Đáp án:** Kiểu/enum hợp lệ không chứng minh người gọi được thay role. Cần command cấp role riêng và chính sách `member:grant-role` theo actor, người nhận, tenant và mức quyền.

**Tình huống C — Nested object.** API cho sửa `shippingAddress` nhưng client thêm `shippingAddress.verifiedByAdmin=true`. Chặn bằng cách allow `shippingAddress` có đủ không?

**Đáp án:** Chưa. Phải giới hạn từng field con hoặc tạo DTO con có schema rõ; không deep-merge toàn bộ nested object từ request.

**Tình huống D — PATCH ba trường.** Request muốn đổi `displayName`, `bio` và `role`. Chính sách all-or-nothing từ chối `role`. API có được ghi hai trường đầu không?

**Đáp án:** Không. Với contract all-or-nothing, phải từ chối toàn bộ **trước** khi ghi. Nếu sản phẩm hỗ trợ partial success, cần thiết kế riêng semantics, audit và không tiết lộ trái quyền.

**Tình huống E — DTO có quyền ghi không?** Cùng một schema `UpdateDocumentInput` cho editor và security admin, bao gồm `title` và `securityLabel`. Editor gửi `securityLabel` hợp lệ. Có được ghi không?

**Đáp án:** Không mặc định. Schema nói field có thể xuất hiện, còn **PDP phải xét quyền ghi field của actor trên resource cụ thể**. Nên tách DTO hoặc action và kiểm tra field-level.

**Tình huống F — Thu hồi quyền.** PDP cho `Permit` sửa `classification`, nhưng trước lúc DB commit actor bị thu hồi role. Chỉ có `profile.version` có ngăn được không?

**Đáp án:** Chưa chắc. Nếu version profile không phản ánh thay đổi role/ACL, cần guard/revalidation bao trùm nguồn quyền và state trong mô hình nhất quán phù hợp.

## 18. Checklist triển khai

- [ ] Mỗi create/update endpoint có **input DTO riêng theo action**, khác entity DB?
- [ ] Parser nhận input `unknown`, validate runtime và allowlist **từng field**?
- [ ] Unknown field được reject hoặc strip có chủ đích, không được âm thầm lưu?
- [ ] Không dùng `Object.assign`/spread/deep merge trực tiếp với request body lên entity?
- [ ] Field server-managed như `id`, `tenantId`, `role`, `emailVerified` không nằm trong self-service DTO?
- [ ] Field nhạy cảm cần quyền ghi riêng, không suy từ quyền read hoặc update object chung?
- [ ] Object và tenant thật được tải từ server; client không thể mượn role ở tenant khác?
- [ ] Nested object, array, JSON Patch/JSON Merge Patch có kiểm tra **mọi path/op**?
- [ ] Repository/DB chỉ có thể ghi cột allowlist, có tenant filter và guard nhất quán?
- [ ] Một field bị từ chối không dẫn tới partial side effect ngoài contract?
- [ ] Role/grant/ownership/approval thay đổi qua **workflow/action riêng**, có anti-escalation?
- [ ] GraphQL, RPC, queue consumer, batch và API cũ có enforcement tương đương?
- [ ] Response DTO chỉ chứa field được phép đọc; audit không ghi giá trị bí mật?
- [ ] Negative test so sánh DB **trước/sau**, kiểm tra rollback, stale permission và trường mới thêm vào schema?

## 19. Kết luận

**Mass assignment là lỗi tin dữ liệu request quá mức:** một action được phép cập nhật object vô tình trở thành quyền chỉnh sửa toàn bộ thuộc tính của object đó. Lỗi có thể gây **leo thang đặc quyền**, thay đổi tenant/owner, bỏ qua quy trình xác minh hoặc ghi sai trạng thái nghiệp vụ — kể cả khi request đã được xác thực và dữ liệu đúng kiểu.

Phòng ngừa hiệu quả cần nhiều lớp: **input contract allowlist theo action**, validate runtime, **phân quyền ghi theo field và theo object/tenant**, repository mapping tường minh, transaction/guard chống thay đổi quyền đồng thời, response DTO và negative tests kiểm tra side effect. Khi thêm một field mới vào model, nó phải **mặc định không thể ghi từ client** cho tới khi được chủ động thêm vào contract và policy thích hợp. Đây là cách vận dụng **least privilege, deny by default và fail closed** tới cấp thuộc tính trong mô hình RBAC/ABAC và toàn bộ vòng đời phân quyền.
