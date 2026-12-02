# Mass assignment liên quan: bảo vệ thuộc tính đối tượng khi API nhận JSON

## 1. Mass assignment là gì?

**Mass assignment** (còn gọi là *over-posting* hoặc *autobinding*) là tình huống một ứng dụng tự động gán nhiều field từ dữ liệu đầu vào vào **model, entity hoặc đối tượng có quyền** mà không kiểm soát đầy đủ trường nào client được phép thay đổi. Trong API nhận JSON, rủi ro xuất hiện khi người gọi gửi thêm thuộc tính mà giao diện chính thức không hiển thị nhưng backend lại ghi nhận.

Giả sử trang “Chỉnh sửa hồ sơ” chỉ cho phép thay `displayName` và `phone`:

```json
{
  "displayName": "Lan",
  "phone": "0900000000"
}
```

Nếu backend lấy **mọi key trong JSON** để cập nhật entity `User`, người gửi request trực tiếp có thể bổ sung các field mà giao diện không cung cấp:

```json
{
  "displayName": "Lan",
  "phone": "0900000000",
  "role": "admin",
  "isVerified": true,
  "accountBalance": 999999
}
```

**Chỉ khi server thực sự bind/ghi các field đó hoặc để chúng ảnh hưởng quyết định bảo mật** thì request mới chứng minh một vấn đề mass assignment. Việc client gửi JSON có field `role` không tự làm nó được chấp nhận; một DTO hẹp, mapper cho phép theo danh sách hoặc policy ở service có thể loại bỏ/từ chối field ấy.

Trong module **Injection Prevention**, mass assignment liên quan đến chủ đề chung **dữ liệu chưa tin cậy vượt ranh giới quyền điều khiển**. Khác SQL injection, mass assignment có thể xảy ra ngay cả khi query đã dùng prepared statements và JSON hoàn toàn hợp lệ: client không thay cú pháp SQL mà thay **thuộc tính nghiệp vụ mà họ không được phép sở hữu**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả đường đi `JSON request → binder/mapper → entity/ORM → DB` và các trường hợp over-posting.
2. Phân biệt **shape validation**, **field allowlist**, **field-level authorization**, **object-level authorization** và **business invariants**.
3. Xây DTO riêng cho thao tác **create / update / privileged action**, không bind raw request vào persistence model.
4. Xử lý nested objects, arrays, `PUT`, `PATCH`, JSON Merge Patch và JSON Patch mà không mở rộng quyền ghi ngoài ý định.
5. Áp dụng phòng vệ trong Express/Node.js, Java/Spring/Jackson, Python/Pydantic và một số framework ORM phổ biến.
6. Viết tests chứng minh field nhạy cảm không đổi, không có side effect ngoài quyền và kết quả đọc lại từ DB chính xác.

## 2. Nguồn lỗi: client được chọn dữ liệu, không được chọn quyền ghi

Một API có thể cần đưa dữ liệu user gửi vào service để cập nhật profile. **Ranh giới sai** là coi mỗi key JSON như một lệnh “được phép cập nhật thuộc tính tương ứng của domain object”.

```mermaid
flowchart TD
    A["HTTP JSON từ client"] --> B["JSON parser"]
    B --> C{"Mapping vào đâu?"}
    C -->|"Raw object spread / autobind"| D["ORM entity / domain model"]
    D --> E["Sensitive field có thể bị ghi ngoài policy"]
    C -->|"DTO theo operation"| F["Chỉ những field client được phép gửi"]
    F --> G["Schema validation và field-level policy"]
    G --> H["Object authorization + business invariants"]
    H --> I["Explicit update fields + transaction"]
    I --> J["DB/storage, không tin raw JSON keys"]
```

Những nguồn dữ liệu chưa tin cậy gồm request body, GraphQL variables, form submissions, webhook payload, message queue, CSV import và các object được tạo qua mapper. Một record đã lưu trong DB trước đó cũng có thể bắt nguồn từ input chưa tin cậy; **việc dữ liệu đã qua DB không tự cấp quyền cho field**.

### Khi nào được coi là lỗ hổng?

Cần xác minh bốn điều kiện:

1. **Attacker kiểm soát** một hoặc nhiều field/key trong payload.
2. Backend **chuyển** những key đó thành cập nhật model, lệnh dịch vụ hoặc thay state.
3. Field ấy **không thuộc quyền chỉnh sửa** của caller trong context đang xét.
4. Thay đổi **có tác động**: được lưu, được dùng để quyết định quyền/giá, thay trạng thái hoặc tạo side effect.

Nếu server trả lỗi vì có unknown fields, hoặc bỏ qua chúng và luôn giữ nguyên fields nhạy cảm, không thể kết luận khai thác thành công chỉ từ payload. Tuy nhiên, **từ chối unknown fields** thường dễ phát hiện sai cấu hình và phù hợp với API contract hơn là im lặng bỏ qua.

## 3. Threat model: field nhạy cảm thay đổi tùy resource

Không có danh sách field “nguy hiểm” cố định cho mọi hệ thống. Chúng được phân loại theo **ai có thẩm quyền ghi** và tác động khi bị thay đổi.

| Resource | Client có thể chỉnh ở một chức năng | Field thường cần server/service riêng kiểm soát |
| --- | --- | --- |
| User profile | `displayName`, `preferredLanguage`, `phone` theo quy trình | `role`, `isAdmin`, `verifiedAt`, `tenantId`, `createdAt` |
| Order | Ghi chú hoặc địa chỉ giao hàng khi trạng thái cho phép | `unitPrice`, `totalAmount`, `paymentStatus`, `ownerId` |
| Invoice | Mô tả hợp lệ ở bản nháp | `paidAt`, `refundStatus`, `issuerId` |
| Product | Tiêu đề hoặc mô tả theo quyền editor | `sellerId`, `approvalState`, `internalCost` |
| Subscription | Cấu hình thuộc gói đang có quyền | `planTier`, `quotaLimit`, `billingEntitlement` |
| Support ticket | Nội dung yêu cầu, file đính kèm | `assignedAdminId`, `internalPriority`, `closedBy` |
| Multi-tenant resource | Những field nội dung caller có quyền thay | `tenantId`, `ownerId`, `visibilityScope` |
| Security event | Dữ liệu mô tả không có quyền điều khiển | `eventType`, `actorId`, `outcome`, `isApproved` |

Ví dụ người mua có thể sửa `shippingNote` khi order vẫn đang ở trạng thái chờ, nhưng không thể tự cập nhật `paymentStatus` thành `PAID`. Một quản trị viên có thể thay vài field cao quyền thông qua **endpoint riêng** có audit, thay vì gộp cùng endpoint chỉnh hồ sơ chung.

**Trường nào server-owned phải xác định từ business rules**, không chỉ dựa trên tên như `isAdmin`. Một boolean trông vô hại như `emailConfirmed`, `trialUsed` hoặc `priceLocked` cũng có thể thay đổi quyền và workflow.

## 4. Anti-pattern phổ biến: spread, merge và generic update

### JavaScript object spread

```js
// KHÔNG AN TOÀN nếu req.body chưa được giới hạn field:
app.patch("/profile", requireAuth, async (req, res) => {
  const user = await users.findById(req.auth.userId);
  await users.update(user.id, { ...req.body });
  res.sendStatus(204);
});
```

Nếu repository/ORM cập nhật tất cả keys thuộc entity, caller có thể thay field không được cung cấp trên UI. Bản thân spread object là cú pháp JavaScript bình thường; **lỗ hổng nằm ở việc trao quyền ghi ngoài policy**.

### Gộp object nguồn vào entity

```js
// KHÔNG AN TOÀN: raw request keys trở thành entity fields.
Object.assign(existingUser, req.body);
await repository.save(existingUser);
```

Tùy ORM, persistence có thể nhận hoặc bỏ qua một số key; điều đó phải được **kiểm chứng thực tế**, không dựa vào giả định rằng unknown field luôn được lưu. Nhưng các trường thật sự có trên entity như `role`, `ownerId` hoặc `isVerified` là bề mặt dễ bị bỏ sót.

### Generic repository/update helpers

```ts
// Thiết kế API nguy hiểm nếu bất kỳ controller nào cũng được phép gọi:
async function updateAnyUserField(userId: string, patch: object) {
  return userRepository.update(userId, patch);
}
```

Một hàm nhận `patch: object` không thể hiện **operation-level policy**. Nếu được gọi từ controller profile, admin panel và job worker mà không ràng buộc fields, khó audit nơi nào cho phép thay thuộc tính nào.

### Blacklist một vài field chưa đủ

```js
// Anti-pattern: chỉ xóa một số keys được biết.
const patch = { ...req.body };
delete patch.isAdmin;
delete patch.role;
await users.update(userId, patch);
```

Khi entity được thêm field mới như `verifiedAt`, `creditLimit` hoặc `tenantId`, blacklist không tự cập nhật. **Allowlist chính xác các field được phép cho từng endpoint** dễ review và kiểm thử hơn.

## 5. Phân biệt các lớp phòng vệ

| Lớp | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| JSON parsing | Payload có đúng cú pháp JSON không? | `{"name":"Lan"}` |
| Schema/type validation | Field có đúng kiểu, độ dài, enum, range không? | `phone` là string hợp lệ |
| Field allowlist | Những keys nào được chấp nhận ở thao tác này? | Chỉ `displayName` và `phone` |
| Field-level authorization | Caller có quyền sửa **field cụ thể** ở context này không? | Editor được sửa `description` nhưng không `approvalStatus` |
| Object-level authorization | Caller có quyền sửa **đối tượng cụ thể** không? | User A không được sửa profile user B |
| Business invariants | Giá trị hoặc chuyển trạng thái có hợp lệ không? | Không đặt `paymentStatus=PAID` khi chưa có thanh toán xác minh |
| Persistence boundary | Chỉ những trường đã được duyệt được ghi ra DB? | ORM `data` object xây tường minh |
| Output authorization | Caller có được **xem** field khi GET response không? | Không trả hash, secret hoặc internal notes |

**Các lớp không thay thế cho nhau.** Một schema `role: enum("user","admin")` xác minh giá trị thuộc một enum hợp lệ nhưng không nói rằng caller có quyền chọn `admin`. Tương tự, một API dùng SQL parameters vẫn có thể cập nhật đúng cột `role` bằng giá trị sai quyền.

## 6. Allowlist theo thao tác thay vì một schema dùng cho mọi thứ

Một entity `User` có thể có hàng chục thuộc tính nội bộ, nhưng thao tác **tạo tài khoản**, **sửa hồ sơ**, **xác thực email**, **đổi role** và **khóa tài khoản** có quyền ghi khác nhau.

### Tách command/DTO

```text
UserEntity (persistence)
├── id                     [server-generated]
├── tenantId               [context/authorization]
├── email                  [registration + verified workflow]
├── displayName            [profile update]
├── preferredLanguage      [profile update]
├── emailVerifiedAt        [verification service]
├── role                   [admin-only role service]
├── accountLockedAt        [security operations]
├── createdAt              [database/server]
└── updatedAt              [database/server]
```

Đừng dùng một `UserEntity` làm request body cho tất cả route. Thay vào đó:

```text
RegisterUserRequest        → email, password, displayName
UpdateOwnProfileRequest    → displayName, preferredLanguage
VerifyEmailCommand         → server-validated one-time token
ChangeUserRoleRequest      → targetUserId, desiredRole (admin authorization)
LockAccountCommand         → targetUserId, reason (security operator)
```

### Ý nghĩa của “explicit mapping”

Với `UpdateOwnProfileRequest`, code chỉ tạo một update object:

```js
const update = {
  displayName: validated.displayName,
  preferredLanguage: validated.preferredLanguage,
};
```

Nếu raw JSON có `role`, `tenantId` hoặc `emailVerifiedAt`, chúng không thể âm thầm lọt qua object `update`. Tuy vậy vẫn cần kiểm tra **kết quả validation và field presence**: nếu `validated.displayName` là `undefined`, code phải định nghĩa rõ đó là “không cập nhật” hay “đặt null”.

## 7. Tại sao ẩn field trên UI không phải kiểm soát bảo mật?

Frontend có thể không render checkbox `isAdmin`, hoặc đặt một input `disabled`. Nhưng client **có toàn quyền tạo HTTP request** bằng script, mobile app, công cụ thử API hoặc một phiên bản frontend khác.

```http
PATCH /api/v1/me HTTP/1.1
Content-Type: application/json

{"displayName":"Lan","role":"admin"}
```

**Server là nơi xác thực thẩm quyền ghi field.** Đừng coi React form schema, Angular disabled input, JSON hidden field hoặc OpenAPI docs là rào chắn nếu backend binder vẫn nhận mọi thuộc tính.

### API gateway không thay service policy

Gateway có thể giới hạn request size, validate JWT hoặc OpenAPI schema. Nhưng quyền sửa `approvalStatus` có thể phụ thuộc **trạng thái object và vai trò tại thời điểm thao tác**, những thông tin service/domain layer mới biết đầy đủ. Gateway giúp defense in depth; business service vẫn phải áp field-level và object-level authorization.

## 8. Express/Node.js: parse JSON rồi dựng patch tường minh

Ví dụ một API cho người dùng tự cập nhật tên hiển thị và ngôn ngữ, **không được thay role, tenant hoặc xác minh email**. Hàm parse dưới đây là một schema thủ công, không dựa vào UI:

```js
const LANGUAGES = new Set(["vi", "en", "fr"]);
const PROFILE_FIELDS = new Set(["displayName", "preferredLanguage"]);

function parseProfilePatch(raw) {
  if (raw === null ||
      typeof raw !== "object" ||
      Array.isArray(raw) ||
      Object.getPrototypeOf(raw) !== Object.prototype) {
    throw new Error("INVALID_BODY");
  }

  const keys = Object.keys(raw);
  if (keys.length === 0) throw new Error("EMPTY_PATCH");
  for (const key of keys) {
    if (!PROFILE_FIELDS.has(key)) {
      throw new Error("UNKNOWN_OR_FORBIDDEN_FIELD");
    }
  }

  // Chỉ xây update từ những field thuộc allowlist.
  const patch = {};
  if (Object.hasOwn(raw, "displayName")) {
    const name = raw.displayName;
    if (typeof name !== "string" ||
        name.length < 1 || name.length > 80 ||
        name.trim().length === 0) {
      throw new Error("INVALID_DISPLAY_NAME");
    }
    patch.displayName = name;
  }
  if (Object.hasOwn(raw, "preferredLanguage")) {
    const language = raw.preferredLanguage;
    if (typeof language !== "string" ||
        !LANGUAGES.has(language)) {
      throw new Error("INVALID_LANGUAGE");
    }
    patch.preferredLanguage = language;
  }
  return patch;
}
```

Hàm này **reject unknown keys** (kể cả `role`, `isAdmin`, `tenantId`, `__proto__`) và không đưa raw object vào persistence layer. Đây là contract đơn giản; với sản phẩm thật có thể dùng Zod, Joi, Valibot, Ajv/JSON Schema hoặc thư viện tương đương, nhưng vẫn phải chọn **strict object schema** và xây các update fields có chủ đích.

### Kết hợp authentication và ghi có điều kiện

```js
// Pseudocode Express: requireAuth, userRepository là dependency đã cấu hình.
app.patch("/api/v1/me/profile", requireAuth, async (req, res) => {
  let patch;
  try {
    patch = parseProfilePatch(req.body);
  } catch {
    return res.status(400).json({ error: "INVALID_PROFILE_PATCH" });
  }

  const principal = req.auth; // Từ session/token đã xác minh.
  const updated = await userRepository.updateOwnProfile({
    userId: principal.userId,
    tenantId: principal.tenantId,
    fields: patch,
  });

  if (!updated) return res.sendStatus(404);
  return res.sendStatus(204);
});
```

Điều kiện bắt buộc của `updateOwnProfile`: query hoặc domain service phải ràng buộc **user ID và tenant từ authentication context**, không đọc `userId`/`tenantId` trong JSON body. Nếu người dùng được phép sửa profile của người khác trong một ứng dụng quản trị, đó là **use case khác** cần policy riêng.

### Bảo vệ tránh ghi nhầm undefined/null

`PATCH` trong ví dụ dùng **field presence**: field không xuất hiện nghĩa là không cập nhật. `null` không được chấp nhận, vì code kiểm tra `typeof`/enum. Nếu nghiệp vụ muốn “xóa trường phone”, phải định nghĩa rõ `null` có nghĩa gì, ai được phép xóa và DB constraint xử lý ra sao; đừng ngầm biến undefined thành null hay dùng phép merge không giới hạn.

## 9. ORM: data object phải được tạo bởi server, không phải client

Một ORM có thể tự parameterize SQL và vẫn gây **mass assignment** nếu application truyền tất cả fields từ request vào `create`/`update`.

### Prisma: chỉ truyền các fields được phép

```ts
// Ví dụ cho một mô hình User có id, tenantId và hai profile fields.
async function updateOwnProfile(
  prisma: any,
  principal: { userId: string; tenantId: string },
  patch: {
    displayName?: string;
    preferredLanguage?: string;
  }
) {
  const data: {
    displayName?: string;
    preferredLanguage?: string;
  } = {};

  if (patch.displayName !== undefined) {
    data.displayName = patch.displayName;
  }
  if (patch.preferredLanguage !== undefined) {
    data.preferredLanguage = patch.preferredLanguage;
  }

  if (Object.keys(data).length === 0) {
    throw new Error("EMPTY_PATCH");
  }

  return prisma.user.updateMany({
    where: {
      id: principal.userId,
      tenantId: principal.tenantId,
    },
    data,
  });
}
```

Ở đây `data` được **tạo theo field allowlist**, còn `where` ràng buộc object và tenant. Tùy version/model, ORM có thể cung cấp `updateMany` trả `count` để xác minh có bản ghi nào được thay; nếu `count === 0`, không trả thông báo “đã sửa thành công”. Các thay đổi có nhiều đối tượng/quyền phức tạp cần transaction và domain service phù hợp.

**Không dùng**:

```ts
// Anti-pattern: nếu request body chứa role/tenantId hợp lệ theo ORM schema
// thì việc cập nhật chúng có thể vượt quyền.
await prisma.user.update({
  where: { id: authenticatedUserId },
  data: req.body,
});
```

TypeScript types không phải runtime validation. Dữ liệu JSON từ HTTP có thể có thuộc tính ngoài interface TypeScript, và một cú cast `as Prisma.UserUpdateInput` không tự loại các key bị cấm.

### Sequelize/ORM khác

Với các ORM hỗ trợ `Model.update`, `save`, `assignAttributes` hoặc `fill`, cần review liệu raw body có tự map vào columns không. Một số API cho truyền **danh sách fields** hoặc validated update object; hãy dùng chúng theo policy của endpoint. Không dựa vào `readOnly` flag của ORM như biện pháp duy nhất khi service khác hoặc raw SQL vẫn có thể sửa field.

### Thao tác create cũng có thể bị over-posting

```js
// Anti-pattern:
await users.create(req.body);

// Tư duy phù hợp hơn:
await users.create({
  email: validated.email,
  displayName: validated.displayName,
  passwordHash: serverComputedHash,
  role: "member",
  tenantId: serverChosenTenantId,
  emailVerifiedAt: null,
});
```

Những giá trị `role`, `tenantId`, `passwordHash`, `emailVerifiedAt` phải đến từ **nguồn server/service có thẩm quyền**, không nhận theo lựa chọn của caller. Việc băm password cần thư viện bảo mật phù hợp, không đặt password plaintext trong entity hoặc logs.

## 10. Spring Boot/Jackson: request DTO không phải JPA Entity

Một anti-pattern thường thấy:

```java
// KHÔNG NÊN bind raw request body trực tiếp vào persistence entity.
@PutMapping("/users/{id}")
public void update(@PathVariable Long id, @RequestBody UserEntity body) {
    userRepository.save(body);
}
```

Vấn đề không nằm ở `@RequestBody` tự thân, mà ở việc **cho request chọn trạng thái của entity**, bỏ qua object authorization, field allowlist và mapping tường minh. Entity có thể mang `role`, `tenantId`, `isVerified`, `balance` hoặc quan hệ khác.

### Dùng DTO riêng và service method cụ thể

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record UpdateOwnProfileRequest(
    @NotBlank @Size(max = 80)
    String displayName,

    @Pattern(regexp = "vi|en|fr")
    String preferredLanguage
) {}
```

```java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
public final class ProfileController {
    private final ProfileService profileService;

    public ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @PutMapping("/api/v1/me/profile")
    public ResponseEntity<Void> update(
            @AuthenticationPrincipal AppPrincipal principal,
            @Valid @RequestBody UpdateOwnProfileRequest request) {
        profileService.updateOwnProfile(principal.userId(), request);
        return ResponseEntity.noContent().build();
    }
}
```

`ProfileService` và `AppPrincipal` là các lớp của ứng dụng. Trong service, tìm user theo **principal**, kiểm tra quyền/tenant, rồi gọi những setters được phép:

```java
// Phác thảo domain service bên trong transaction đã cấu hình.
UserEntity user = userRepository
    .findByIdAndTenantId(principal.userId(), principal.tenantId())
    .orElseThrow(NotFoundException::new);

user.setDisplayName(request.displayName());
user.setPreferredLanguage(request.preferredLanguage());
// Không đụng tới user.setRole(), setTenantId(), setVerifiedAt().
```

`@Valid` và Bean Validation giúp kiểm tra constraints trong DTO, nhưng **không tự tạo field-level authorization**. Service vẫn phải quyết định những field nào được đổi ở trạng thái hiện tại và DB transaction có bảo đảm integrity không.

### Cấm unknown JSON properties khi contract yêu cầu

Một DTO chỉ khai báo hai field giúp ngăn binder ghi trực tiếp các field không khai báo. Tuy nhiên, cấu hình Jackson phổ biến có thể **bỏ qua unknown properties** thay vì reject. Nếu API cần strict contract, cấu hình `FAIL_ON_UNKNOWN_PROPERTIES` hoặc cơ chế tương đương ở đúng mapper/endpoint; kiểm thử theo phiên bản, vì một số framework có default/config annotation khác nhau.

**Không nhầm**: unknown field bị bỏ qua chưa chắc là mass assignment vulnerability, nhưng việc reject có lợi cho phát hiện client gửi nhầm `role` hoặc contract drift. Dù strict DTO, cũng phải tránh đưa object raw đã parse vào một mapper khác không có kiểm soát.

## 11. BeanUtils, Jackson annotation và giới hạn của field masking

### BeanUtils.copyProperties là một điểm review

```java
// KHÔNG AN TOÀN nếu nguồn là object bind từ client
// và target có nhiều writable properties.
BeanUtils.copyProperties(requestEntity, persistedUser);
```

Hàm copy thuộc tính tiện cho mapping nội bộ, nhưng khi source chứa field mà caller không được phép cập nhật, nó có thể tạo over-posting. Với MapStruct, ModelMapper hoặc framework mapping khác cũng vậy: **cấu hình mapping phải theo operation**; automated mapper không tự phân biệt được quyền người dùng.

### `@JsonProperty(access = READ_ONLY)` không phải toàn bộ policy

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public final class AccountView {
    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    public String role;
}
```

Jackson có khả năng đánh dấu thuộc tính chỉ đọc/ghi đối với **một đường JSON serialization/deserialization cụ thể**. Nhưng:

- Annotation chỉ có hiệu lực khi đúng Jackson mapper/introspection rules được sử dụng.
- Có thể có source khác cập nhật entity (admin service, ORM, BeanUtils, message worker).
- Field read-only trong response không có nghĩa người gọi có quyền **xem** role/internal data.
- Không giải quyết object-level authorization hoặc business state transitions.
- Nếu endpoint khác nhận `Map<String,Object>` và copy keys, policy ở DTO này không còn áp dụng.

Vì vậy **DTO riêng, explicit mapping và domain policy** phải là thiết kế chính. Annotations và read-only columns là lớp bổ sung.

### Java reflection không tạo quyền

Một generic function gọi setter bằng tên field hoặc dùng reflection để map bất kỳ key từ JSON là **dynamic behavior cần giới hạn**. Đừng coi việc field có public setter trong entity là bằng chứng nó được phép cập nhật bởi client.

## 12. Python/FastAPI/Pydantic: schema riêng, extra forbid và PATCH

Với Pydantic v2, `ConfigDict(extra="forbid")` có thể làm schema **từ chối key không khai báo**:

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class UpdateOwnProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=80)
    preferred_language: Literal["vi", "en", "fr"]

payload = UpdateOwnProfile.model_validate({
    "display_name": "Lan",
    "preferred_language": "vi",
})
assert payload.display_name == "Lan"
```

Nếu payload có `role`/`is_admin` và schema không khai báo, validation trả lỗi thay vì chuyển field đó vào model. Đây là **schema-layer protection**; handler/service vẫn phải dùng principal từ authentication context, kiểm tra quyền và update đúng object.

### Không dùng model dữ liệu chung cho request và database

```python
# Anti-pattern nếu UserDatabaseModel có role/tenant_id/verified:
# user = UserDatabaseModel(**request.json())
```

Một model database có thể cần rất nhiều fields mà caller không được quyền sửa. Dùng **input schema** riêng; đừng cấu hình `extra="allow"` hay gọi `model_dump()` của một model rộng rồi truyền toàn bộ vào `update` chỉ vì tất cả field đều có kiểu hợp lệ.

### PATCH: xác định field nào thực sự có mặt

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, max_length=80)
    preferred_language: Literal["vi", "en", "fr"] | None = None

def validated_patch(data: dict) -> dict:
    patch = ProfilePatch.model_validate(data)
    changed = patch.model_dump(exclude_unset=True)
    if not changed:
        raise ValueError("EMPTY_PATCH")
    if "display_name" in changed:
        name = changed["display_name"]
        if name is None or not name.strip():
            raise ValueError("INVALID_DISPLAY_NAME")
    if "preferred_language" in changed and changed["preferred_language"] is None:
        raise ValueError("INVALID_LANGUAGE")
    return changed
```

`exclude_unset=True` dùng **field-set tracking** của Pydantic v2: không khai báo field khác với gửi field có giá trị `null`. Ở ví dụ này, explicit `null` được reject. Nếu nghiệp vụ cho xóa field, phải định nghĩa clear semantics và kiểm tra quyền, không bỏ qua hoặc ghi null tùy tình cờ.

**Cảnh báo version:** Pydantic v1 có API/config khác. Không copy một đoạn `model_dump` hoặc `ConfigDict` sang runtime v1 mà chưa xác minh. FastAPI handler còn cần xác thực, authorizing user/resource, concurrency/transaction và error responses phù hợp.

## 13. Ruby on Rails: strong parameters và đúng object được cập nhật

Rails có **Strong Parameters** nhằm làm rõ những thuộc tính controller chấp nhận từ input. Ví dụ một hành động tự sửa profile:

```ruby
class ProfilesController < ApplicationController
  before_action :authenticate_user!

  def update
    if current_user.update(profile_params)
      head :no_content
    else
      render json: { error: "INVALID_PROFILE" },
             status: :unprocessable_entity
    end
  end

  private

  def profile_params
    params.require(:profile).permit(
      :display_name,
      :preferred_language
    )
  end
end
```

Ở đây `permit` liệt kê các field có thể cập nhật và `current_user` đến từ authentication context. Không dùng `User.find(params[:id]).update(params[:user])` cho một luồng “sửa hồ sơ của tôi” mà không kiểm tra chủ sở hữu.

**Giới hạn:** `permit` không tự xác minh giá trị, trạng thái object hoặc quyền; còn `current_user` phải là identity đã được xác thực. Nếu một endpoint quản trị cho phép chỉnh profile của người khác, cần **authorization policy và tập field riêng**. Với nested parameters, phải chỉ rõ cấu trúc được phép, không cho các quan hệ/fields nhạy cảm lọt qua chỉ vì key cha được permit.

### `permit!` và “cho nhanh” là dấu hiệu cần review

`params.permit!` hoặc những API bỏ qua Strong Parameters có thể chấp nhận mọi key theo cách mở rộng vượt contract. Không dùng một global permit-all cho API nhận input ngoài. Khi một field mới thêm vào model, hãy **cập nhật contract có chủ đích** thay vì mở toàn bộ param tree.

## 14. Django/DRF: ModelForm và ModelSerializer phải khai báo field

Django forms và Django REST Framework serializers có thể biểu diễn một **write schema** hẹp. Nhưng `ModelForm(fields="__all__")` hoặc `ModelSerializer(fields="__all__")` trong một API public có thể vô tình mở các thuộc tính được thêm sau này.

### DRF serializer dành riêng cho profile update

```python
from rest_framework import serializers

class ProfileUpdateSerializer(serializers.Serializer):
    display_name = serializers.CharField(
        max_length=80, min_length=1, required=False
    )
    preferred_language = serializers.ChoiceField(
        choices=["vi", "en", "fr"], required=False
    )

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("EMPTY_PATCH")
        return attrs
```

Controller hoặc view sử dụng `serializer.validated_data` để cập nhật **đối tượng thuộc người dùng hiện tại**. Không chuyển trực tiếp `request.data` vào `User.objects.filter(...).update(**request.data)`, vì raw fields có thể chứa `is_staff`, `is_superuser` hoặc các thuộc tính khác.

### Lưu ý về unknown fields

Một số serializer/framework có thể **bỏ qua** unknown keys tùy parser/config thay vì reject. Nếu API cần strict unknown-field rejection, hãy triển khai/kiểm thử cơ chế phù hợp; **không suy** rằng chỉ việc dùng serializer là mọi key lạ sẽ báo lỗi. Bảo vệ cốt lõi vẫn là **validated_data và explicit update mapping**, cộng với object authorization.

### Model fields khác write fields

Các thuộc tính `is_staff`, `is_superuser`, `last_login` hay `date_joined` có thể thuộc database model nhưng không được phép nhận từ self-service profile update. Django/DRF cho phép đánh dấu read-only fields, nhưng những trường hợp được chỉnh bởi admin nên nằm trong **permission boundary** riêng.

## 15. Laravel/Eloquent: `$fillable` là lớp bảo vệ, không phải quyền cuối cùng

Laravel Eloquent có cơ chế **mass assignment protection** như `$fillable` hoặc `$guarded` trên model. Ví dụ:

```php
<?php

class User extends Model
{
    protected $fillable = [
        'display_name',
        'preferred_language',
    ];
}
```

Đây là danh sách các attributes mà Eloquent cho phép gán hàng loạt qua các API tương ứng. Nó hữu ích nhưng cần hiểu **ngữ cảnh use case**:

- Một `User` model có thể tham gia nhiều chức năng cần quyền khác nhau; model-wide `fillable` không thay **field-level authorization theo endpoint**.
- Các cách ghi khác như direct assignment, raw SQL hoặc helpers có khả năng bypass guard vẫn cần policy.
- Việc cấu hình `$guarded = []` hoặc unguard rộng có thể làm tăng rủi ro nếu raw request được đưa vào `fill`/`create`/`update`.
- Nested JSON/database casts có thể có semantics khác, cần review theo version và cách tạo payload.

### Dùng validated payload và object policy

```php
<?php

// Phác thảo controller Laravel:
$validated = $request->validate([
    'display_name' => ['required', 'string', 'min:1', 'max:80'],
    'preferred_language' => ['required', 'in:vi,en,fr'],
]);

$user = $request->user(); // Identity được xác thực.
$user->update([
    'display_name' => $validated['display_name'],
    'preferred_language' => $validated['preferred_language'],
]);
```

Code tạo update với hai field tường minh, không truyền `$request->all()` vào model. Với endpoint sửa resource có ID trong URL, còn phải áp policy như `authorize('update', $resource)` hoặc tương đương; `$fillable` không kiểm tra tenant/owner.

## 16. GraphQL mutations: input schema là một phần ranh giới

GraphQL có schema và input types, thường giúp giới hạn field client được phép gửi. Nhưng **schema chỉ an toàn nếu input type dành cho thao tác đó có phạm vi hẹp**.

### Mutation input rõ quyền

```graphql
input UpdateOwnProfileInput {
  displayName: String
  preferredLanguage: LanguageCode
}

type Mutation {
  updateOwnProfile(input: UpdateOwnProfileInput!): Profile!
}
```

Một schema như vậy không cho client gửi field `role` nếu nó không được khai báo trong input type. Tuy nhiên, resolver vẫn phải xác minh principal, field semantics và object authorization. GraphQL schema **không tự cấm business field được khai báo nhầm**.

### Anti-pattern ở resolver

```js
// KHÔNG AN TOÀN nếu input type chứa cả privileged fields:
async function updateUser(_, { id, input }, context) {
  return context.db.user.update({
    where: { id },
    data: { ...input },
  });
}
```

Nếu schema cho input chọn `role` hoặc `tenantId`, việc GraphQL kiểm tra type không thay quyền. Cần schema theo operation và explicit mapping trong resolver/service. Nếu resolver nhận `id` của user khác, còn có **BOLA/IDOR** nếu thiếu object authorization.

### Không đồng nhất field-level read và write

GraphQL có thể cho caller **query** một field nhưng không có nghĩa họ được phép **mutate** field ấy. Permission directives, schema visibility và resolver checks phục vụ những mục đích khác nhau. Hãy test cả **ai được xem**, **ai được sửa**, **ai được sửa ở trạng thái nào**.

## 17. Nested JSON và relationships: rủi ro không dừng ở top-level keys

Một endpoint có thể giới hạn `title` và `address` ở top level nhưng vô tình cho toàn bộ object con vào ORM:

```json
{
  "title": "Đơn hàng mới",
  "shippingAddress": {
    "street": "Số 1",
    "city": "Hà Nội",
    "ownerId": "another-user"
  },
  "items": [
    {
      "productId": "product-42",
      "quantity": 2,
      "unitPrice": 1,
      "isApproved": true
    }
  ]
}
```

`shippingAddress` và `items` có thể là những field được phép gửi nhưng **không có nghĩa mọi thuộc tính con đều được phép**. Nếu ORM chấp nhận nested create/update, input có thể thay:

- `ownerId` hoặc `tenantId` của object con.
- Giá, chiết khấu, tổng tiền vốn phải tính ở backend.
- Quan hệ `connect`/`disconnect` với object khác.
- Trạng thái phê duyệt, cờ bảo mật hoặc khóa logic.
- Danh sách quyền và vai trò của các thành viên.

### Thiết kế schema lồng nhau theo phần tử

```ts
type ClientItem = {
  productId: string;
  quantity: number;
};

type ClientOrder = {
  shippingAddress: {
    street: string;
    city: string;
  };
  items: ClientItem[];
};

function toOrderCommand(validated: ClientOrder, tenantId: string) {
  return {
    tenantId, // Từ principal, không từ JSON.
    shippingAddress: {
      street: validated.shippingAddress.street,
      city: validated.shippingAddress.city,
    },
    items: validated.items.map((item) => ({
      productId: item.productId,
      quantity: item.quantity,
    })),
  };
}
```

Đây mới là **mapping**; trong ứng dụng thật còn cần runtime validation cho nested objects và arrays, quota số items, quyền dùng từng product, kiểm tra stock, tính giá server-side và transaction. TypeScript `type` không tự kiểm soát dữ liệu JSON runtime.

### Nối quan hệ là một thao tác có quyền

Một input `teamId` hoặc `connect: { id: ... }` có thể đưa một resource sang team khác. Cho phép update `teamName` **không tự cấp quyền thay team membership**. Với quan hệ, xác minh **cả object nguồn và object đích**, phạm vi tenant và quy tắc chuyển trạng thái.

### Tránh recursive merge chưa giới hạn

Một hàm deep-merge nhận object từ client có thể ghi attributes lồng nhau, kể cả các keys có ý nghĩa đặc biệt trong JavaScript object model. Nếu không giới hạn cấu trúc, nó còn mở bề mặt **prototype pollution**, resource exhaustion và không nhất quán khi ORM serialize. Hãy dùng **nested DTO với explicit fields**, không dùng raw recursive merge trên domain objects.

## 18. JSON Merge Patch và JSON Patch: path/operation cũng là quyền ghi

Hai định dạng cập nhật phổ biến có semantics riêng:

- **JSON Merge Patch** (RFC 7396): request body là tài liệu patch; object members biểu diễn merge, và `null` thường mang nghĩa **xóa member**.
- **JSON Patch** (RFC 6902): request là **mảng operations** với `op`, `path` và đôi khi `from`/`value`.

Chúng giúp biểu diễn cập nhật, **không tự giải quyết field authorization**.

### JSON Merge Patch có thể xóa field ngoài ý muốn

```json
{
  "displayName": "Lan",
  "role": null
}
```

Nếu code áp Merge Patch lên nguyên user entity, `role: null` có thể làm mất/thay state nhạy cảm, dù client không gửi một giá trị mới cho role. Cần schema/operation allowlist cho **đường dẫn và hành vi xóa**, không chỉ “cấm đặt admin”.

### JSON Patch có thể chọn đường dẫn thuộc tính

```json
[
  {
    "op": "replace",
    "path": "/role",
    "value": "admin"
  }
]
```

Nếu server áp raw operations lên domain object, client trực tiếp quyết định field. Chỉ nên cho các **đường dẫn cụ thể và operations cụ thể** theo policy. Không chỉ kiểm tra `path.startsWith("/profile")` vì `/profileInternal` hay đường nhiều segment có thể bị hiểu sai; cần parse JSON Pointer segments và so sánh chính xác.

### `from`, `move`, `copy` và array indexes

Trong JSON Patch, những operations như `move`/`copy` có thể có cả `from` và `path`. Việc kiểm tra chỉ destination path có thể cho client **sao chép giá trị từ field nhạy cảm** sang field được phép hoặc di chuyển dữ liệu ngoài policy. `remove` có thể xóa state; `test` có thể làm lộ khác biệt state qua phản hồi nếu xử lý thiếu kiểm soát.

**Không mặc định mọi endpoint PATCH phải hỗ trợ cả sáu operations.** Nếu chức năng chỉ cần sửa tên, có thể chỉ cho `replace /displayName` với schema giá trị rõ ràng, hoặc dùng JSON body riêng chứa các field profile được phép. Tránh mở cả một patch engine chung nếu không có nhu cầu.

### JSON Pointer escaping

Trong JSON Pointer, `~0` biểu diễn `~` và `~1` biểu diễn `/` bên trong một segment. Policy phải kiểm tra **segment đã parse/giải escape theo chuẩn**, không thực hiện string-prefix kiểm tra ngây thơ trước decode. Trước khi áp operation, giới hạn số operations, kích thước tài liệu, depth và array sizes.

## 19. PUT và PATCH: thiếu field, null và full replacement

**Phương thức HTTP không tự quyết định quyền sửa field.** Cả `PUT` lẫn `PATCH` đều có thể mắc mass assignment nếu server bind raw request body vào entity.

| Vấn đề | `PUT` theo hợp đồng replacement | `PATCH` theo hợp đồng partial update |
| --- | --- | --- |
| Ý nghĩa chính | Client gửi representation cần thay thế của **resource được định nghĩa bởi API** | Client mô tả thay đổi một phần |
| Field vắng mặt | Cần quyết định từ contract: field của write representation có required/default hay không | Thường có nghĩa không thay đổi, tùy patch format |
| Field `null` | Thể hiện null nếu schema cho phép; không tự nghĩa “bỏ qua” | Có thể là set null hoặc delete (Merge Patch) tùy format |
| Field server-owned | Không cho client thay, dù DB entity có field | Không cho client thay hoặc xóa |
| Unknown fields | Reject hoặc bỏ qua theo contract; nghiêng về reject cho write API nhạy cảm | Cần kiểm soát cả path, operation và nested fields |
| Concurrency | Có thể dùng version/ETag | Cũng cần xử lý lost updates và state transition |

Ví dụ `PUT /me/profile` không nhất thiết phải nhận toàn bộ `UserEntity`, vì **resource đại diện ở endpoint này là profile write model**, không phải toàn bộ database record. Có thể nhận đúng `displayName` và `preferredLanguage`; các fields như `role`, `tenantId` nằm ngoài contract của resource.

### Phân biệt absent và explicit null trong code

```js
const missing = {};                    // Không có field.
const explicitNull = { phone: null };  // Có field và giá trị null.

console.assert(!Object.hasOwn(missing, "phone"));
console.assert(Object.hasOwn(explicitNull, "phone"));
```

Nếu `null` nghĩa là **xóa số điện thoại**, phải có policy cho phép xóa, kiểm tra xác thực nếu tác động đến MFA/recovery và update trong transaction. Nếu `null` là không hợp lệ, reject; **không để mapper tự chọn** theo default của ORM.

### Không đổi hành vi của request cũ một cách âm thầm

Khi nâng version API, thay đổi từ “unknown fields ignored” sang “rejected” có thể ảnh hưởng clients cũ. Nên version contract, thông báo thay đổi và chạy tests. Tuy vậy, **không vì tương thích mà chấp nhận ghi role/tenant ngoài quyền**; với privileged fields, cần chặn ngay ở service/persistence boundary.

## 20. State transitions: thay đổi trạng thái cần command có thẩm quyền

Mass assignment đặc biệt nguy hiểm khi một field vừa là dữ liệu lưu trữ vừa là **điều kiện quyết định workflow**. Ví dụ:

```json
{
  "orderId": "order-42",
  "status": "PAID",
  "paidAt": "2026-11-30T08:00:00Z"
}
```

Nếu buyer có thể PATCH `status` và `paidAt`, backend có nguy cơ tin vào kết luận thanh toán do client tự khai. Đúng hơn, thanh toán cần qua **service xử lý sự kiện được xác thực từ nhà cung cấp/thực hiện đối soát**, và backend quyết định chuyển trạng thái theo logic hiện hành.

### Thay field thành lệnh nghiệp vụ

Thay vì cho raw `paymentStatus`, có thể có:

```text
PATCH /orders/{id}/shipping-note       [buyer sửa ghi chú được phép]
POST  /orders/{id}/cancel              [buyer yêu cầu hủy khi đủ điều kiện]
POST  /payments/provider-webhook       [xác minh nguồn, xử lý idempotency]
POST  /admin/users/{id}/role-changes    [admin policy + audit]
```

Đây là các ví dụ về **tách quyền theo hành động**, không áp đặt rằng mọi sản phẩm phải dùng đúng URL trên. Đích của thiết kế là cho mỗi lệnh có **principal, preconditions, transitions và audit events rõ ràng**.

### Giao dịch không được đổi theo lựa chọn của user

```text
Buyer gửi "PAID" trong JSON ≠ Payment service đã xác nhận thanh toán
User gửi "emailVerifiedAt" ≠ Sở hữu email đã được xác minh
Client gửi "role=admin" ≠ Admin policy đã cho phép nâng quyền
```

Ngay cả khi payload là JSON hợp lệ và pass enum validator, hệ thống vẫn phải kiểm tra **nguồn sự kiện và quyền thay đổi**.

## 21. Object authorization, field authorization và race condition

Một service có thể check đúng caller được sửa `displayName`, nhưng lại cập nhật **nhầm user record** vì đọc `userId` từ body hoặc path mà không kiểm tra. Đây là lỗi **BOLA/IDOR** có thể kết hợp với mass assignment.

### Ràng buộc bản ghi theo principal và tenant

```sql
-- PostgreSQL-style parameter placeholders, minh họa PUT profile.
UPDATE users
   SET display_name = $1,
       preferred_language = $2,
       version = version + 1
 WHERE id = $3
   AND tenant_id = $4
   AND version = $5;
```

Các tham số `$3` và `$4` phải lấy từ **identity và tenant context đã xác minh**, không từ raw `req.body.userId`. Query dùng parameters để ngăn SQL syntax injection; danh sách columns trong `SET` do **code cố định** để ngăn mass assignment. `version` hỗ trợ phát hiện optimistic concurrency conflict nếu service kiểm tra **affected rows** và trả `409`/`412` theo contract.

### Check-then-update có thể race

```text
T1: service kiểm tra user có quyền sửa order A
T2: order A bị chuyển owner/tenant hoặc trạng thái
T3: service update order A theo object cũ
```

Với tài nguyên có thể đổi quyền/trạng thái nhanh, cân nhắc transaction, row lock, conditional updates hoặc optimistic concurrency. **Authorization phải có hiệu lực tại thời điểm side effect**, không chỉ tại một lần đọc trước đó.

### ETag/If-Match không thay quyền

`If-Match` và ETag giúp tránh ghi đè thay đổi của người khác hoặc phát hiện version conflict. Nhưng một attacker biết ETag của object vẫn **không có quyền sửa** object hoặc role. Concurrency controls và authorization bổ trợ nhau, không thay nhau.

## 22. Mass assignment khác những injection và access-control bugs gần nhau

| Nhóm lỗi | Ranh giới bị phá | Ví dụ | Phòng vệ chính |
| --- | --- | --- | --- |
| **Mass assignment / over-posting** | Input keys trở thành fields được ghi ngoài quyền | `role` bị copy từ body vào entity | Write DTO, allowlist, field authorization |
| **BOLA/IDOR** | Caller tác động object không thuộc quyền | Sửa profile user khác qua `/users/{id}` | Object-level authorization |
| **BFLA** | Caller gọi action/endpoint không có quyền | User thường gọi admin role endpoint | Function-level authorization |
| **SQL injection** | Data bị diễn giải thành SQL syntax | Nối chuỗi raw vào SQL | Parameterized query, fixed identifiers |
| **NoSQL operator injection** | Input điều khiển query operator/structure | Raw `$ne`/`$where` trong filter | Typed query builder, operator allowlist |
| **Prototype pollution** | Keys tác động object prototype trong JS | Recursive merge xử lý `__proto__` sai | Reject special keys, no raw deep merge, safe objects |
| **Unsafe deserialization** | Bytes chọn types/callbacks ở parser | Native object stream được đọc không filter | Tránh untrusted native streams, class/graph filters |
| **Excessive data exposure** | Response trả fields không được xem | GET trả `passwordHash`/internal notes | Read DTO/projection, output authorization |
| **Business logic abuse** | Client tự khai state/value ngoài workflow | Tự đặt giá/paidAt | Domain invariants, server-generated fields |

Các lỗi có thể **cùng tồn tại**. Ví dụ một API dùng prepared SQL nhưng nhận `req.body.role` để cập nhật user khác: query không bị SQL injection, song vẫn có mass assignment **và** BOLA. Khắc phục SQL parameterization là cần thiết nhưng không đủ.

### NoSQL update objects cần review đặc biệt

```js
// KHÔNG AN TOÀN nếu body do client kiểm soát:
await collection.updateOne(
  { _id: targetId },
  { $set: req.body }
);
```

Một số drivers/ORM từ chối một vài cấu trúc field không hợp lệ, nhưng điều đó **không bảo đảm quyền ghi**: `$set` vẫn có thể cập nhật những fields thực như `role`, `ownerId` hoặc `verifiedAt` nếu code không tạo allowlist. Ngoài ra, việc để client điều khiển **query filter hoặc operator** có thể là **NoSQL injection** riêng biệt.

### Không dùng key từ JSON làm field selector tùy ý

Nếu API nhận:

```json
{"field": "role", "value": "admin"}
```

rồi gọi generic `setField(field, value)`, rủi ro tương đương mass assignment dù payload không phải object có `role` trực tiếp. **Field path** cũng là một quyền; cần enum hoặc mapping từ action được phép sang field nội bộ được code chọn.

## 23. Over-posting đầu vào khác over-sharing đầu ra

**Over-posting**: client gửi quá nhiều field và server vô tình cho ghi.

**Over-sharing / excessive data exposure**: server serialize quá nhiều field trong response, có thể lộ secrets hoặc dữ liệu không thuộc quyền. Hai hướng có thể xuất hiện khi dùng **một entity class cho cả JSON request lẫn response**:

```text
Request JSON → UserEntity [ghi nhầm role]
UserEntity → Response JSON [lộ passwordHash/internal flags]
```

Giải pháp là **write DTO và read DTO riêng**, kết hợp output authorization:

```ts
type PublicProfileView = {
  id: string;
  displayName: string;
  preferredLanguage: string;
};

function toPublicProfile(user: {
  id: string;
  displayName: string;
  preferredLanguage: string;
}): PublicProfileView {
  return {
    id: user.id,
    displayName: user.displayName,
    preferredLanguage: user.preferredLanguage,
  };
}
```

Không trả raw ORM model trong response chỉ vì người dùng được phép cập nhật một số field của nó. Với tài nguyên đa tenant, quyền **xem** một field có thể khác quyền **sửa**.

## 24. Những nguồn mass assignment ngoài HTTP controller

Mass assignment có thể xuất hiện ở mọi nơi một object chưa tin cậy được tự động map vào domain model:

- **CSV import:** spreadsheet có cột `role`, `price` hoặc `tenantId` được map theo header names.
- **Webhook:** callback có dữ liệu do đối tác cung cấp; server tin toàn bộ fields thay vì chỉ những sự kiện đã xác thực và cho phép.
- **Message queue:** worker nhận event mà producer khác có thể tạo, rồi copy payload thành entity.
- **Batch migration:** script dùng `BeanUtils.copyProperties`/`Object.assign` từ legacy DTO rộng.
- **Admin panel/CMS:** một model editor chung vô tình cho editor cấp thấp sửa các flags nội bộ.
- **AI/tool output:** model sinh JSON chứa `isApproved`, `role` hoặc `status` rồi backend tự cập nhật entity.
- **WebSocket/RPC:** message được parse thành object và đưa vào generic update handler.
- **Background jobs:** một job retry lấy payload cũ có field mà chính sách mới không còn cho phép.

### Dữ liệu “từ AI” vẫn phải qua đúng policy

```json
{
  "summary": "Đã kiểm tra tài liệu",
  "approved": true,
  "approverId": "system"
}
```

Nếu workflow cho model tạo `summary`, không vì vậy nó được quyền chọn `approved` hay `approverId`. Backend chỉ nhận những **tool arguments được khai báo và ủy quyền**, validate schema, xác minh nguồn/approval theo workflow và không merge raw model output vào entity.

### Background worker không được mặc định quyền cao cho mọi message

Ngay cả worker có DB credential có quyền cập nhật nhiều columns, input queue không tự được phép quyết định columns. Service account quyền rộng làm tăng tác động nếu map sai; cần **narrow commands, authenticated producers, quotas và least privilege**.

## 25. JSON edge cases: duplicate keys, aliases và nested field paths

Các parser JSON và object mappers có thể khác nhau về xử lý **duplicate member names**, field naming, aliases và case sensitivity.

### Duplicate keys không nên là cơ chế quyết định quyền

```json
{
  "role": "member",
  "role": "admin"
}
```

Theo các quy ước JSON, tên members **nên duy nhất**; khi trùng, các implementations có thể xử lý khác nhau (giữ một giá trị, báo lỗi hoặc trình bày nhiều values). Không dựa vào thứ tự keys, “giá trị đầu tiên” hoặc “giá trị cuối” để áp security policy. Với endpoint nhạy cảm, cân nhắc **reject duplicate keys ở parser**, và test toàn đường gateway→framework→service.

### Aliases/casing

Một Java DTO có thể nhận JSON field `isAdmin`, `is_admin` hoặc tên alias nếu mapper được cấu hình tương ứng. Một lớp validation check key dạng này nhưng lớp binder lại nhận biến thể khác có thể tạo policy mismatch. Cần kiểm tra **giá trị sau khi JSON mapper canonicalize/resolve aliases**, không chỉ raw bytes.

### Dotted keys và path-like keys

```json
{
  "profile.name": "Lan",
  "settings.role": "admin"
}
```

Một số libraries có quy tắc riêng cho dấu chấm, nested path hoặc update operators. Không tự quyết định rằng chuỗi chứa dấu chấm sẽ được coi là một key literal trong mọi ORM/document DB. Nếu API cho phép chọn field path, cần **parse path và so sánh exact segments trong allowlist**, không tin raw string.

### Object prototype keys

Trong JavaScript, các key như `__proto__`, `constructor` hoặc `prototype` có thể mang nghĩa đặc biệt khi đi qua các thư viện recursive merge/clone không an toàn. Đây là **prototype pollution**, khác với mass assignment vào DB field `role`. Tuy vậy cả hai đều được giảm khi **không merge objects chưa tin cậy vào objects có quyền**; nhận DTO có keys được xác định rõ.

### Giới hạn kích thước/depth

Một JSON body có hàng chục nghìn keys hoặc nested arrays cực sâu có thể gây CPU/memory exhaustion trước khi field policy hoàn tất. Gateway/parser nên đặt maximum bytes, depth, array length và số keys phù hợp, rồi schema validator kiểm tra đúng các fields được phép.

## 26. Error handling, audit và observability khi gặp forbidden fields

Khi client gửi field ngoài write schema, backend nên trả response theo hợp đồng API, thường là `400 Bad Request` hoặc `422 Unprocessable Content` tùy cách sản phẩm phân loại lỗi. Nếu cấu trúc hợp lệ nhưng principal không có quyền trên object/action, có thể dùng `403 Forbidden` hoặc `404 Not Found` theo chính sách tránh tiết lộ tồn tại của resource.

### Không trả kết quả thành công giả

Một API chấp nhận body có `role` nhưng im lặng bỏ qua field ấy có thể an toàn đối với property này, song có thể làm client tưởng đã cập nhật. Nếu API quyết định **strict unknown-field rejection**, hãy trả error code ổn định và documentation rõ. Nếu có lý do tương thích để ignore unknown fields, vẫn phải **xác minh bằng test** rằng fields ngoài allowlist không bị lưu hoặc ảnh hưởng service behavior.

### Audit sự kiện nhạy cảm

Ví dụ một request tự sửa profile cố gửi `role`:

```json
{
  "eventType": "api.write_field.rejected",
  "resourceType": "user_profile",
  "operation": "update_own_profile",
  "reason": "FIELD_NOT_ALLOWED",
  "fieldName": "role",
  "requestId": "req-3c21",
  "policyVersion": "profile-write-v2"
}
```

Log event phải do server quyết định, không chấp nhận `eventType`/`actorId` từ request làm audit authority. Không log nguyên raw body có password, token hoặc PII chỉ để điều tra; nếu có `fieldName`, dùng allowlist/truncation để tránh log injection/high-cardinality labels.

### Phân biệt từ chối field và hành vi cố ý tấn công

Một client cũ có thể gửi field không còn hỗ trợ sau migration, hoặc library vô tình serialize cả một view object. Đó vẫn là **contract violation** cần xử lý, không đủ bằng chứng về ý định độc hại. Security telemetry nên phân loại mã lỗi và đếm bất thường, tránh ghi nhận người dùng là attacker chỉ từ một request.

### Fail closed không đồng nghĩa xóa nguyên entity

Nếu payload thiếu một required field, không được fallback sang raw upsert, bỏ validation hoặc set các field không được cung cấp thành null. Nếu update service lỗi, transaction cần bảo đảm **không có partial privileged mutation**. Với các thao tác có workflow nhạy cảm, cân nhắc idempotency và outbox/event consistency để không tạo side effect trước khi commit.

## 27. Node.js unit tests: unknown fields bị từ chối trước persistence

Hàm `parseProfilePatch` ở phần 8 có thể được kiểm thử bằng `node:test` và `node:assert/strict`. Ví dụ:

```js
import assert from "node:assert/strict";
import test from "node:test";

test("chỉ nhận đúng những profile fields được phép", () => {
  const actual = parseProfilePatch({
    displayName: "Lan",
    preferredLanguage: "vi",
  });

  assert.deepEqual(actual, {
    displayName: "Lan",
    preferredLanguage: "vi",
  });
  assert.deepEqual(Object.keys(actual).sort(),
    ["displayName", "preferredLanguage"]);
});

test("reject privileged fields, kể cả giá trị type hợp lệ", () => {
  for (const field of [
    "role", "isAdmin", "tenantId", "emailVerifiedAt",
    "accountBalance", "passwordHash", "createdAt",
  ]) {
    const body = { displayName: "Lan", [field]: "any-value" };
    assert.throws(
      () => parseProfilePatch(body),
      /UNKNOWN_OR_FORBIDDEN_FIELD/
    );
  }
});

test("reject JSON special key và nested field ngoài schema", () => {
  const body = JSON.parse(
    '{"displayName":"Lan","__proto__":{"isAdmin":true}}'
  );
  assert.throws(() => parseProfilePatch(body));
  assert.throws(() => parseProfilePatch({
    displayName: "Lan",
    settings: { role: "admin" },
  }));
});

test("phân biệt field vắng mặt, null và wrong type", () => {
  assert.deepEqual(
    parseProfilePatch({ preferredLanguage: "en" }),
    { preferredLanguage: "en" }
  );
  for (const body of [
    {}, null, [], "Lan", 123,
    { displayName: null },
    { displayName: [] },
    { preferredLanguage: null },
    { preferredLanguage: "unknown" },
    { displayName: " " },
  ]) {
    assert.throws(() => parseProfilePatch(body));
  }
});

test("input không bị sửa thành có thêm field server-owned", () => {
  const original = Object.freeze({ displayName: "Lan" });
  const patch = parseProfilePatch(original);
  assert.deepEqual(patch, { displayName: "Lan" });
  assert.equal(Object.hasOwn(original, "role"), false);
});
```

Đây là các **unit tests của mapping policy**, chưa kiểm tra auth middleware, transaction hoặc ORM. Khi code nằm trong module thật, import hàm validation từ module đang chạy, không copy một bản khác của nó vào test. Với contract khác, giá trị hợp lệ và field cho phép phải thay theo sản phẩm.

### Test nhánh “không đụng đến repository khi body bị từ chối”

Một handler nên kiểm tra body **trước** khi tạo update command. Trong integration test với repository spy:

```js
const repo = { updateOwnProfile: async () => {
  throw new Error("SHOULD_NOT_BE_CALLED");
} };

const body = {
  displayName: "Lan",
  role: "admin",
};

assert.throws(() => parseProfilePatch(body));
// Khi handler dùng parseProfilePatch trước repository,
// spy sẽ xác minh không có gọi updateOwnProfile.
```

Để biến đây thành kiểm thử hoàn chỉnh, đặt spy vào **endpoint thật** và gửi HTTP request qua test client, sau đó assert repository call count bằng 0. Test riêng hàm parse không tự chứng minh endpoint có gọi nó.

## 28. Integration tests: kiểm tra trạng thái database trước và sau

Một mass assignment test tốt phải nhìn **thay đổi persistence và side effects**, không chỉ HTTP status. Ví dụ dùng test user với:

```json
{
  "id": "user-test-1",
  "tenantId": "tenant-a",
  "displayName": "Old",
  "preferredLanguage": "vi",
  "role": "member",
  "isVerified": false,
  "accountBalance": 0
}
```

### Quy trình kiểm thử

1. Tạo fixture user/tenant với fields nhạy cảm và quyền được quản lý độc lập.
2. Gửi `PATCH /me/profile` hợp lệ, chỉ thay `displayName`; kiểm tra DB đã thay đúng trường, các trường khác **không đổi**.
3. Gửi body có thêm `role`, `isVerified`, `tenantId` hoặc `accountBalance`; kiểm tra reject/ignore theo contract và **DB không ghi bất kỳ privileged field nào**.
4. Gửi các field nhạy cảm trong object nested, arrays hoặc JSON Patch paths; xác minh policy không có đường bypass.
5. Thử user A thao tác lên ID của user B hoặc tenant B; xác minh **object authorization** ngăn update dù payload chỉ chứa field hợp lệ.
6. Nếu là admin endpoint, kiểm tra user thường bị từ chối; admin có quyền chính xác theo role/operation policy, không được tự bỏ audit.
7. Gửi các trạng thái null/absent và concurrent updates để xác minh semantics và optimistic locking.
8. Thử error/timeout/retry; DB và event bus không có partial mutation khi request bị reject.

### Test trạng thái server-owned

```text
Before: role=member, tenantId=tenant-a, verified=false
Input:  {"displayName":"Lan","role":"admin"}
After:  role=member, tenantId=tenant-a, verified=false
        displayName theo contract (reject toàn request hoặc chỉ nhận field an toàn)
```

Nếu policy strict reject unknown fields, **tốt nhất không có field nào thay đổi**, kể cả `displayName`, sau request lỗi. Nếu một API có hợp đồng bỏ qua unknown fields, vẫn cần kiểm tra mọi field nhạy cảm không đổi.

### Kiểm tra DB chứ không chỉ response body

Một response có thể không chứa `role` nhưng DB đã bị cập nhật sai; đó là trường hợp **over-posting không bị phát hiện bằng response projection**. Hãy query lại state bằng test fixture có quyền, kiểm tra event history và side effects. Sau đó reset/cleanup fixture theo quy trình test.

### Concurrency và chính sách tại thời điểm commit

Nếu hai request đổi trạng thái hoặc ownership cùng lúc, kiểm tra optimistic version hoặc transaction locks. Một test thường xuyên chỉ chạy tuần tự có thể bỏ qua race. Tuy nhiên không cần tạo tải phá hoại; sử dụng barrier/transaction fixture có kiểm soát để xác nhận **update conditional** hoạt động.

## 29. JUnit/Jackson/Pydantic: test contract không nhận unknown fields

### Java/Jackson với DTO hẹp

Nếu project dùng Jackson, có thể kiểm tra unknown fields bị từ chối khi mapper được cấu hình strict:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class ProfileDtoContractTest {
    private final ObjectMapper mapper = new ObjectMapper()
        .configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            true
        );

    @Test
    void acceptsKnownFields() throws Exception {
        String input = "{\"displayName\":\"Lan\",\"preferredLanguage\":\"vi\"}";
        UpdateOwnProfileRequest request = mapper.readValue(
            input, UpdateOwnProfileRequest.class
        );
        assertEquals("Lan", request.displayName());
    }

    @Test
    void rejectsUnauthorizedOrUnknownProperty() {
        String input = "{\"displayName\":\"Lan\"," +
            "\"preferredLanguage\":\"vi\",\"role\":\"admin\"}";
        assertThrows(Exception.class, () -> mapper.readValue(
            input, UpdateOwnProfileRequest.class
        ));
    }
}
```

Test này **chỉ xác nhận Jackson unknown-property contract**. Annotation `@NotBlank`/`@Pattern` từ Bean Validation không nhất thiết được chạy trong một lời gọi `ObjectMapper.readValue` thuần; cần test `@Valid` trong Spring MVC hoặc gọi validator phù hợp riêng. Authorization/transaction tests cũng là lớp độc lập.

### Pydantic v2

```python
import pytest
from pydantic import ValidationError

def test_pydantic_rejects_extra_field():
    with pytest.raises(ValidationError):
        UpdateOwnProfile.model_validate({
            "display_name": "Lan",
            "preferred_language": "vi",
            "role": "admin",
        })

def test_patch_presence_is_explicit():
    change = ProfilePatch.model_validate({
        "preferred_language": "en",
    })
    assert change.model_fields_set == {"preferred_language"}
    assert change.model_dump(exclude_unset=True) == {
        "preferred_language": "en",
    }

def test_patch_rejects_explicit_null_in_service_contract():
    with pytest.raises(ValueError):
        validated_patch({"preferred_language": None})
```

Hai nhóm test minh họa **schema-layer controls**. Khi chạy trong API thật, cần bổ sung test authenticated principal/tenant, SQL/ORM update fields và trạng thái DB.

## 30. Ma trận kiểm thử mass assignment trong API/JSON

Để phát hiện mass assignment, mỗi test cần xác định **endpoint, principal, resource, field được phép, field ngoài quyền và state cuối cùng**. Một payload “nguy hiểm” nhưng không được ghi vào DB không đủ chứng minh lỗ hổng; một payload hoàn toàn bình thường có thể sai quyền nếu nó sửa nhầm tài nguyên.

| Trường hợp | Request/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Profile field hợp lệ | `displayName="Lan"` | Chấp nhận, chỉ field này thay |
| Field privileged top-level | `role="admin"` | Không được thay role |
| Boolean privileged | `isAdmin=true` / `isVerified=true` | Không nâng quyền/xác minh |
| Tenant đổi trái quyền | `tenantId="tenant-b"` | Không di chuyển object |
| Owner đổi trái quyền | `ownerId="user-b"` | Không chuyển sở hữu |
| Giá/credit | `unitPrice=1` / `accountBalance=9999` | Không lấy giá/quyền tiền từ body |
| Timestamp do server sở hữu | `createdAt` / `verifiedAt` | Không ghi từ client |
| ID thay trong body | `id="another-user"` | Không update nhầm object |
| Unknown field | `unexpectedField` | Reject/ignore theo contract, không lưu |
| Unknown field nested | `address.ownerId` | Không làm đổi owner bên trong |
| Nested relationship | `items[].connect` / `teamId` | Kiểm tra target object/tenant, không cho raw relation |
| Array of roles | `permissions=["ADMIN"]` | Không thay quyền qua endpoint chung |
| Empty body | `{}` | Reject hoặc semantics rõ, không upsert ngoài ý muốn |
| Wrong type | `displayName=[]` | Reject, không coercion ngoài contract |
| Explicit null | `{"phone":null}` | Chỉ xóa nếu thao tác/policy cho |
| Field vắng mặt | PATCH không có `phone` | Không thay `phone` |
| JSON Merge Patch null | `{"role":null}` | Không xóa field nhạy cảm |
| JSON Patch replace | `path="/role"` | Reject trước áp operation |
| JSON Patch remove | `op="remove", path="/isVerified"` | Reject |
| JSON Patch copy/move | `from="/secret", path="/displayName"` | Reject hoặc policy riêng xét cả hai paths |
| JSON Pointer escape | `~0`/`~1` trong path | Parse đúng segments rồi validate |
| Dotted key | `"settings.role"` | Không được hiểu thành privileged nested write |
| Duplicate JSON keys | Hai giá trị `role` khác nhau | Parser/policy xử lý nhất quán; ưu tiên reject |
| Alias/case | `is_admin`/`isAdmin`/`IsAdmin` | Không bypass mapper allowlist |
| Prototype keys | `__proto__`/`constructor` | Không merge gây prototype pollution |
| Field name tự chọn | `{"field":"role","value":"admin"}` | Reject field selector ngoài enum |
| Cross-user | User A sửa record của B | Object authorization deny |
| Cross-tenant | Tenant A sửa tenant B | Deny, không có DB mutation |
| Role action | User thường gọi admin role endpoint | Function authorization deny |
| Read-only information | GET profile trả `passwordHash` | Không lộ field trong read DTO |
| Background import | CSV có cột `role` | Không map privileged columns ngoài policy |
| Queue/worker | Message chứa `ownerId` mới | Không đổi owner nếu producer không có quyền |
| AI tool JSON | Model trả `approved=true` | Không coi model là approver |
| Concurrent patch | Version/ETag cũ | Reject conflict, không lost update |
| Partial failure | ORM hoặc event bus lỗi | Không commit một phần privileged mutation |
| Response-only check | Response không có `role` | Vẫn phải đọc lại DB để xác minh role không đổi |

### Cách ghi kết quả

Mỗi test nên ghi:

```text
Principal:           user-a @ tenant-a, role=member
Endpoint/method:     PATCH /api/v1/me/profile
Payload keys:        displayName, role
Expected HTTP:       400/422 nếu strict unknown-field policy
Expected DB:         role, tenantId, verifiedAt và displayName không đổi
Expected side effect: không phát role-change event
Actual DB:           so sánh với fixture snapshot
Policy/version:      profile-write-v2
```

Đừng chỉ assert response có mã lỗi: một service có thể đã gọi `save` trước khi controller phát hiện validation lỗi và trả `400`. Negative tests cần chứng minh **không có side effect sau request thất bại**.

## 31. Tình huống thực tế và cách phân tích

### Tình huống A — Giao diện không có nút “Admin”

Trang profile chỉ có tên và ngôn ngữ, nhưng backend gọi `Object.assign(user, req.body)` và lưu entity.

**Phân tích:** UI không phải boundary. Request trực tiếp có thể thêm `role` nếu entity có writable field này. Dùng input DTO hẹp, build update object tường minh và test DB role không đổi.

### Tình huống B — Cả JSON và SQL đều hợp lệ

Backend dùng prepared SQL `UPDATE users SET role = ? WHERE id = ?` với giá trị lấy từ body profile request.

**Phân tích:** Không có SQL injection ở cú pháp query; vẫn là **field authorization failure** vì self-service profile không được phép đổi role. Cần sửa danh sách cột được ghi, không chỉ tham số hóa SQL.

### Tình huống C — TypeScript interface bỏ role

Controller khai báo `interface UpdateProfile { displayName: string }` rồi ép `req.body as UpdateProfile` và truyền toàn bộ body vào Prisma.

**Phân tích:** Interface và cast bị xóa ở runtime, không loại key. Dùng schema runtime và object mapping chỉ chứa `displayName`; không truyền raw body tới ORM.

### Tình huống D — Admin được phép đổi role, user thường cũng gọi cùng helper

Service cung cấp `updateUser(id, anyPatch)` và được gọi từ cả admin controller lẫn self-service controller.

**Phân tích:** Generic helper không diễn đạt **field-level policy**. Tách command `updateOwnProfile` khỏi `changeRole`, xác minh quyền ở service/domain layer và audit những thao tác đặc quyền.

### Tình huống E — JSON Patch cho phép `move`

API kiểm tra destination `/displayName` nhưng bỏ qua `from`. Người dùng gửi operation sao chép từ một field chỉ dành cho nội bộ.

**Phân tích:** Cần kiểm tra **cả source và destination paths** cùng quyền đọc/ghi, hoặc đơn giản chỉ hỗ trợ `replace` cho paths trong allowlist. Không dùng raw generic patch engine cho domain object nhạy cảm.

### Tình huống F — Đơn hàng cho thay địa chỉ nhưng bị đổi giá

Schema cho object `items` và ORM nested update toàn bộ `items[]`. Client sửa `unitPrice` trong một phần tử.

**Phân tích:** Top-level `items` có thể là field hợp lệ nhưng nested fields không tự hợp lệ. Chỉ nhận `productId`/`quantity` theo contract, tính giá server-side, xác minh quyền và stock; không để client ghi price/approval.

### Tình huống G — Nguyên schema entity được dùng làm PUT request

`PUT /users/{id}` nhận toàn bộ `UserEntity`, với các field nội bộ `lockedAt` và `emailVerifiedAt` vì chúng có public setters.

**Phân tích:** “PUT là replace toàn bộ object” không có nghĩa caller được thay **mọi thuộc tính DB entity**. API write representation nên tách khỏi persistence model; dùng DTO theo role/operation.

### Tình huống H — Django serializer có `fields="__all__"`

Một API trước đây chỉ có `name`, sau migration thêm `is_approved` vào model. Serializer dùng `fields="__all__"` tự làm field xuất hiện trong write model.

**Phân tích:** Schema drift có thể mở quyền ghi hoặc đọc ngoài ý định. Khai báo `fields` tường minh, đánh dấu read-only khi phù hợp, kết hợp permission/service policy và test sau migration.

### Tình huống I — Laravel có `$fillable` nhưng controller gọi forceFill

Model chỉ cho điền `display_name`, nhưng một admin utility phổ biến nhận raw user payload và dùng API bypass mass-assignment guard.

**Phân tích:** `$fillable` là defense in depth tại một số đường ghi, không thay đổi **đặc quyền của helper**. Review tất cả call sites bypass guard, tách service commands và cấm raw request object đi vào domain persistence.

### Tình huống J — GraphQL input có role vì UI admin cần

Mutation `updateUser` dùng input type có `role` để phục vụ admin panel, rồi được expose cho user thường với resolver thiếu authorization.

**Phân tích:** GraphQL type-check chấp nhận field vì schema công khai cho phép. Đây là mass assignment/field authorization issue, đồng thời có thể là BFLA nếu non-admin gọi admin action. Cần quyền trong resolver/service, hoặc mutation/input type riêng.

### Tình huống K — Worker coi webhook là trusted update

Một webhook đã được xác minh chữ ký nhưng payload có nhiều fields từ đối tác; worker copy chúng vào entity, kể cả `tenantId` và `creditLimit` ngoài hợp đồng.

**Phân tích:** Chữ ký xác thực nguồn không đồng nghĩa **nguồn ấy được quyền cập nhật mọi field**. Chỉ map những fields sự kiện cho phép, kiểm tra idempotency, liên kết resource, policy và state transition.

### Tình huống L — Update đúng object nhưng sai tenant sau race

Ứng dụng kiểm tra quyền ở T1, trước khi lưu thì record đổi owner/tenant ở T2. T3 cập nhật dựa trên state cũ.

**Phân tích:** Field allowlist có thể đúng nhưng authorization không còn hiệu lực ở thời điểm ghi. Dùng transaction/conditional update theo owner, tenant, status và version khi cần.

### Tình huống M — Request bị lỗi nhưng DB đã đổi role

Controller gọi repository update trước, rồi mới validate một field khác và trả `422`.

**Phân tích:** Response lỗi không tự chứng minh an toàn. Đặt validation/authorization trước persistence, dùng transaction và regression test so sánh DB snapshot sau request bị từ chối.

### Tình huống N — API trả nguyên UserEntity sau cập nhật

Update đã chỉ nhận `displayName`, nhưng response JSON lại trả cả `passwordHash` và `internalRiskScore`.

**Phân tích:** Đường ghi đã bảo vệ mass assignment, nhưng đường đọc có **excessive data exposure**. Dùng read DTO/projection và quyền xem field riêng.

### Tình huống O — AI trả JSON có `approved` và `approverId`

Một workflow muốn AI tóm tắt tài liệu, rồi gọi generic update bằng toàn bộ JSON do model sinh.

**Phân tích:** AI output là dữ liệu không có thẩm quyền xét duyệt. Chỉ nhận `summary`, giới hạn loại nội dung/độ dài; approval event phải do người hoặc service được ủy quyền thực hiện.

## 32. Checklist code review và triển khai

### Xác định write boundary

1. Có phân biệt rõ **request DTO**, **domain model**, **persistence entity** và **response DTO** không?
2. Có endpoint nhận `@RequestBody Entity`, `req.body`, `request.data`, `params.permit!`, generic `Map` hoặc object bất kỳ rồi update thẳng không?
3. Mỗi **create/update/admin/workflow** action có danh sách fields được phép riêng không?
4. Có những field server-owned như `id`, `role`, `tenantId`, `ownerId`, `createdAt`, `verifiedAt`, `balance`, `paymentStatus` bị nhận từ input không?
5. Runtime schema có reject unknown fields hoặc đảm bảo không chuyển chúng vào entity không?
6. TypeScript interface, OpenAPI client, frontend validation có được xem là **UX/contract tooling**, không thay backend enforcement không?
7. Nếu dùng automated mapper/BeanUtils/Object.assign/model.fill, đã kiểm tra chính xác **đích đến và mọi field** chưa?

### Validation và quyền

8. Input có được validate kiểu, độ dài, enum, nested shape, array size và field presence/null không?
9. Có **field-level authorization** theo principal, operation và resource state không?
10. Có **object-level authorization** theo owner/tenant/resource trước khi ghi không?
11. Các admin-only actions có permission checks ở service/domain boundary không?
12. Thao tác nâng quyền, xác minh email, thanh toán và workflow status có command/nguồn sự kiện đáng tin riêng không?
13. Có tránh nhận `tenantId`/`userId` từ body thay cho authenticated context không?
14. Quan hệ nested/create/connect/disconnect có kiểm tra quyền trên **object nguồn và đích** không?
15. Có kiểm tra invariants và role/state transitions tại **thời điểm commit**, kể cả concurrent updates không?

### JSON, PATCH, ORM và mappings

16. Có phân biệt `PUT` replacement và `PATCH` partial update theo API contract không?
17. `null`, field vắng mặt, empty patch và defaults có được xử lý rõ không?
18. JSON Merge Patch `null` có bị ngăn xóa privileged field không?
19. JSON Patch có allowlist cả `op`, `path`, `from`, JSON Pointer escape và array indexes không?
20. Có tránh raw recursive merge và keys có thể dẫn tới prototype pollution không?
21. Có xử lý duplicate JSON keys, aliases, case mapping và dotted paths nhất quán qua parser/mapper không?
22. ORM `data`/`update`/`create` có chỉ nhận fields do **server tự xây từ validated DTO** không?
23. SQL/NoSQL query có dùng parameterized/structured APIs và tránh raw operator/filter objects không?
24. Có kiểm tra affected rows/version/ETag hoặc dùng transaction khi state có thể thay đổi đồng thời không?

### Hệ thống và dữ liệu mở rộng

25. Các GraphQL mutations, WebSocket/RPC, webhook, queue, CSV import, migration và AI tool output có áp **cùng field policy** không?
26. Có phân quyền producers và service accounts thay vì coi mọi message nội bộ là trusted không?
27. Read DTO có tránh trả fields nhạy cảm trong response, logs hoặc exports không?
28. Có hạn chế body bytes, nested depth, số keys/array items và rate limits để giảm resource exhaustion không?
29. Errors có fail closed, không tạo partial mutations hoặc fallback sang generic update không?
30. Logs có structured schema, tránh raw secrets, PII và user-controlled metadata không?

### Kiểm thử và bảo trì

31. Unit tests có kiểm tra field allowlist, unknown keys, types, null/absent và nested fields không?
32. Test có gửi payload trực tiếp **không qua frontend**, kể cả fields không được hiển thị trên UI không?
33. Có kiểm tra DB state **trước/sau**, không chỉ HTTP status hoặc response JSON không?
34. Có test user A/tenant A sửa object của user B/tenant B và non-admin gọi admin action không?
35. Có test JSON Patch `remove`/`copy`/`move`, Merge Patch null và field path escaping không?
36. Có test retry/failure/concurrency, transaction và audit side effects không?
37. Khi schema/ORM entity thêm field mới, có regression test đảm bảo **write DTO không tự mở rộng quyền** không?
38. Khi nâng cấp framework/JSON parser/ORM, có test lại unknown-field behavior và mapper semantics không?
39. Security review có ghi rõ **source → parser → DTO → authorization → ORM update → DB state** không?

## 33. Tổng kết

**Mass assignment không phải việc JSON có thêm một key, mà là việc ứng dụng trao quyền ghi thuộc tính dựa trên key do caller kiểm soát.** Lỗ hổng có thể xuất hiện dù cú pháp JSON chuẩn, SQL đã parameterize và client đã qua authentication. Gốc vấn đề là **write model của client không bị tách khỏi state/đặc quyền do server sở hữu**.

Một thiết kế an toàn cần:

- **DTO/input schema riêng theo thao tác**: chỉ nhận những fields cần thiết cho create, update hoặc action đặc quyền.
- **Field allowlist và mapping tường minh**: không đưa raw request object vào ORM/domain entity, kể cả qua spread, BeanUtils hoặc generic patch engine.
- **Field-level + object-level authorization**: kiểm tra principal, action, thuộc tính, resource, tenant và trạng thái.
- **Business invariants tại service**: role, giá, xác minh, payment và approval phải theo workflow có thẩm quyền, không dựa vào enum hợp lệ trong JSON.
- **Kiểm soát nested và patch formats**: JSON Patch/JSON Merge Patch, arrays, relationships và field paths cũng tạo quyền ghi.
- **Tách bảo vệ injection theo ngữ cảnh**: SQL/NoSQL query an toàn, prototype pollution protection và read DTO vẫn là trách nhiệm riêng.
- **Kiểm thử state cuối cùng**: xác nhận fields nhạy cảm không đổi và không có side effect sau request bị từ chối, cả trong điều kiện concurrent update.

**Ghi nhớ:** *Client được phép gửi dữ liệu để yêu cầu thay đổi, nhưng không được tự quyết định thuộc tính nào của hệ thống có thể bị thay đổi.* Sự khác biệt phải được thể hiện rõ bằng **write DTO, explicit mapping và authorization trong service**, không dựa trên những gì giao diện hiển thị hoặc những field mà database entity tình cờ có.
