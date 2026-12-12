# Unknown field, mass assignment và field overposting

API thường nhận JSON, form data hoặc XML từ client rồi chuyển dữ liệu thành object trong ứng dụng. Nếu server bind toàn bộ input vào entity hoặc model lưu trữ, client có thể gửi thêm những trường mà giao diện không hiển thị, chẳng hạn `role`, `tenantId`, `ownerId`, `isAdmin`, `balance`, `status` hoặc `verifiedAt`. Khi các trường này được cập nhật mà không có kiểm soát, người gọi có thể thay đổi quyền hạn, quyền sở hữu hoặc trạng thái nghiệp vụ ngoài ý muốn.

**Mass assignment** là lỗi gán hàng loạt khi ứng dụng tự động ánh xạ nhiều trường từ request vào object nội bộ hoặc entity mà không giới hạn đúng những trường được phép thay đổi. **Field overposting** là hành vi client gửi thêm trường hoặc giá trị ngoài phạm vi thao tác được phép, thường nhằm khai thác lỗi mass assignment. **Unknown field** là trường không được định nghĩa trong hợp đồng API của endpoint đó; nó khác với trường đã biết nhưng client không có quyền sửa.

Kiểm soát tốt cần xác định rõ schema cho từng thao tác, quy định cách xử lý trường lạ, ánh xạ request qua DTO/command có allowlist, kiểm tra quyền ở cấp resource và field, rồi mới cập nhật entity. Không được coi việc frontend ẩn một trường, JSON Schema hợp lệ hoặc request đã qua API gateway là bằng chứng rằng client được phép thay đổi dữ liệu đó.

## 1. Phân biệt unknown field, forbidden field và mass assignment

Ba khái niệm liên quan nhưng không giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Unknown field | Tên trường không thuộc schema của endpoint/version hiện tại | Request tạo hồ sơ có thêm `debugMode` trong khi API không định nghĩa trường này |
| Known but non-writable field | Trường tồn tại trong domain hoặc response nhưng client không được ghi | `createdAt`, `tenantId`, `role`, `ownerId` |
| Field-level authorization failure | Trường có thể ghi trong một số tình huống, nhưng principal hiện tại không được phép sửa | Chỉ quản lý mới được thay `accountStatus`; người dùng chỉ được sửa `displayName` |
| Mass assignment | Cơ chế bind tự động cho phép request tác động lên nhiều thuộc tính hơn dự định | `Object.assign(entity, request.body)` ghi đè cả `role` hoặc `isAdmin` |
| Overposting | Client gửi các trường dư hoặc trường đặc quyền ngoài mục đích thao tác | Request cập nhật địa chỉ kèm `ownerId` và `approved=true` |

Unknown field có thể bị từ chối hoặc bỏ qua theo hợp đồng API. Nhưng dù chính sách unknown field là gì, các trường đã biết nhưng không writable vẫn phải bị loại khỏi đường ghi dữ liệu hoặc được từ chối rõ ràng. Một schema cho phép trường `role` vì response cần trả role không có nghĩa request update được phép nhận trường đó.

## 2. Vì sao bind trực tiếp request vào entity nguy hiểm?

Entity thường chứa nhiều thuộc tính hơn những gì client được phép thay đổi. Ngoài các trường nhập liệu, entity có thể chứa:

- Trường do server quản lý: `id`, `createdAt`, `updatedAt`, `createdBy`, `tenantId`, `ownerId`.
- Trường phân quyền: `role`, `permissions`, `isAdmin`, `isVerified`, `mfaEnabled`.
- Trường trạng thái nghiệp vụ: `status`, `approvedBy`, `approvedAt`, `lockedAt`.
- Trường tài chính hoặc hạn mức: `balance`, `creditLimit`, `price`, `discountRate`.
- Trường nội bộ: version, audit metadata, soft-delete flag, risk score hoặc moderation state.

Nếu request được merge vào entity, client có thể thử gửi những trường đó dù UI không có input tương ứng. API phải được xem như ranh giới tin cậy: bất kỳ người gọi nào cũng có thể tự tạo request, sửa JSON hoặc gọi endpoint trực tiếp.

### 2.1. Ví dụ mass assignment

```ts
// Không an toàn: mọi thuộc tính trong body có thể ghi đè entity.
async function updateAccount(accountId: string, body: any) {
  const account = await accountRepository.findById(accountId);
  Object.assign(account, body);
  await accountRepository.save(account);
}
```

Client có thể gửi:

```json
{
  "displayName": "Mai",
  "role": "admin",
  "tenantId": "another-tenant",
  "isVerified": true,
  "balance": 999999
}
```

Nếu entity có những thuộc tính này và ORM lưu toàn bộ object, các trường đặc quyền có thể bị ghi đè. Việc giao diện chỉ hiển thị `displayName` không hạn chế request do client tự tạo.

### 2.2. Spread operator cũng có thể gây lỗi tương tự

Các cách viết ngắn sau vẫn có nguy cơ overposting:

```ts
// Không an toàn nếu request chứa trường ngoài allowlist.
const updated = { ...existingEntity, ...request.body };

// Không an toàn nếu input object có thêm thuộc tính ngoài dự kiến.
await repository.update(id, request.body);
```

Không phải cú pháp `Object.assign` hay spread là nguyên nhân duy nhất. Vấn đề nằm ở việc để object do client kiểm soát quyết định những thuộc tính nào được ghi vào domain model hoặc database.

## 3. Xử lý unknown field theo hợp đồng API

API cần có chính sách rõ ràng cho trường không được định nghĩa. Hai lựa chọn phổ biến là strict rejection và tolerant handling.

### 3.1. Từ chối unknown field

Với endpoint ghi dữ liệu, đặc biệt là thao tác liên quan tới quyền, trạng thái, tiền hoặc dữ liệu cá nhân, strict schema thường là lựa chọn tốt. Server trả lỗi validation khi request có trường không được định nghĩa.

Ưu điểm:

- Phát hiện client gửi sai tên trường hoặc dùng nhầm phiên bản API.
- Làm lộ sớm nỗ lực overposting thay vì âm thầm bỏ qua.
- Giảm sự khác biệt giữa các service hoặc phiên bản schema.
- Giúp contract test và log vận hành chỉ ra request không khớp hợp đồng.

Nhược điểm là thay đổi schema có thể ảnh hưởng client cũ hoặc client gửi metadata không được hỗ trợ. Vì vậy, cần quản lý version, tài liệu API và quá trình rollout tương thích.

### 3.2. Bỏ qua unknown field có kiểm soát

Một số API chọn bỏ qua trường lạ để hỗ trợ tương thích hoặc mở rộng trong tương lai. Cách này chỉ an toàn nếu server vẫn bind bằng allowlist rõ ràng và không bao giờ merge toàn bộ input vào entity.

Nếu bỏ qua unknown field:

- Ghi nhận metadata như endpoint, phiên bản client, tên trường bị bỏ qua và request ID; không log toàn bộ payload hoặc dữ liệu nhạy cảm.
- Không đưa trường lạ vào command, entity, cache hoặc event.
- Cảnh báo hoặc từ chối các trường có tên nhạy cảm như `role`, `tenantId`, `ownerId`, `isAdmin` nếu hợp đồng không cho phép.
- Tài liệu hóa hành vi để client không hiểu nhầm rằng trường đó đã được lưu.
- Theo dõi tần suất để phát hiện client lỗi hoặc hành vi probing.

Không có một chính sách phù hợp cho mọi API. Điều quan trọng là lựa chọn phải được công bố và thực thi ở server. Với endpoint nhạy cảm, từ chối unknown field thường giúp phát hiện sai lệch tốt hơn.

### 3.3. Unknown field khác với trường đã biết nhưng bị cấm

Một request có `role` trong khi schema update profile không định nghĩa `role` có thể bị từ chối như unknown field. Nếu API schema chung nhận `role` cho một endpoint quản trị khác, thì trong endpoint profile, `role` là trường không writable hoặc không được phép trong ngữ cảnh này. Cần kiểm tra quyền và allowlist theo từng thao tác, không chỉ dựa vào schema dùng chung.

## 4. Thiết kế DTO riêng cho từng thao tác

Không dùng database entity làm request model. Hãy tạo DTO hoặc command chỉ chứa những trường endpoint cho phép client gửi.

Ví dụ, endpoint tạo hồ sơ chỉ cho phép tên hiển thị và phần giới thiệu:

```ts
import { z } from 'zod';

const CreateProfileInput = z.object({
  displayName: z.string().trim().min(1).max(80),
  bio: z.string().max(500).optional()
}).strict();

type CreateProfileInput = z.infer<typeof CreateProfileInput>;

async function createProfile(rawBody: unknown, principal: Principal) {
  const parsed = CreateProfileInput.safeParse(rawBody);
  if (!parsed.success) {
    throw new BadRequestError('request fields do not match this operation');
  }

  const command = {
    displayName: parsed.data.displayName,
    bio: parsed.data.bio ?? '',
    tenantId: principal.tenantId,
    ownerId: principal.subjectId
  };

  return profileService.create(command);
}
```

Trong ví dụ, `.strict()` yêu cầu từ chối key không được khai báo. `tenantId` và `ownerId` được lấy từ principal đã xác thực, không lấy từ request. Chỉ những trường có trong DTO mới được chuyển sang command. API thực tế cần dùng middleware xác thực và xử lý lỗi phù hợp với framework.

### 4.1. Allowlist theo endpoint và thao tác

Mỗi thao tác nên có input schema riêng:

| Endpoint/command | Trường client có thể gửi | Trường server tự quyết định |
|---|---|---|
| Tạo tài khoản | `email`, `displayName`, thông tin đăng ký được phép | `id`, `tenantId`, role ban đầu, `createdAt`, trạng thái xác minh |
| Cập nhật hồ sơ | `displayName`, `bio`, tùy chọn liên hệ được phép | `ownerId`, `tenantId`, `role`, `isVerified`, `updatedAt` |
| Đổi mật khẩu | `currentPassword`, `newPassword` | `passwordHash`, thời điểm đổi, session revocation |
| Tạo đơn hàng | `items`, địa chỉ giao hàng đã chọn, ghi chú | `customerId`, giá cuối, thuế, trạng thái, quyền sở hữu |
| Phê duyệt | Dữ liệu nghiệp vụ tối thiểu hoặc lý do nếu policy cho phép | `approvedBy`, `approvedAt`, kết quả quyết định |

Không dùng một DTO chung cho create, update, admin update và response chỉ vì các object có nhiều trường giống nhau. Một field có thể được phép trong một thao tác nhưng bị cấm trong thao tác khác.

### 4.2. Ánh xạ tường minh sang command/domain model

Sau khi parse và validate, ánh xạ từng trường được phép:

```ts
const command: UpdateProfileCommand = {
  displayName: input.displayName,
  bio: input.bio,
  actorId: principal.subjectId,
  tenantId: principal.tenantId
};
```

Không dùng spread từ `input` vào entity. Ánh xạ tường minh giúp reviewer nhìn thấy chính xác dữ liệu nào có thể thay đổi và dữ liệu nào do server cung cấp.

## 5. Field-level authorization và server-owned fields

Allowlist xác định endpoint có nhận một trường hay không. Authorization xác định principal hiện tại có được phép thay đổi trường đó trong ngữ cảnh cụ thể hay không. Hai kiểm soát phải được kết hợp.

Ví dụ, `accountStatus` có thể là trường hợp lệ của API quản trị nhưng chỉ quản trị viên có quyền thay đổi. Người dùng thông thường có thể cập nhật `displayName`, nhưng không được tự chuyển trạng thái tài khoản sang `active`, `suspended` hoặc `verified`.

### 5.1. Không tin trường định danh và quyền hạn trong payload

Những trường sau thường phải được lấy từ context server-side hoặc từ quy trình nghiệp vụ có thẩm quyền:

- `subjectId`, `userId`, `ownerId`, `tenantId` dùng để xác định actor hoặc phạm vi tài nguyên.
- `role`, `permissions`, `isAdmin`, `isVerified`, `mfaEnabled` dùng cho quyền và trạng thái xác minh.
- `createdAt`, `createdBy`, `approvedBy`, `approvedAt`, `updatedAt` dùng cho audit.
- `balance`, `price`, `discount`, `creditLimit`, `riskScore` được tính hoặc kiểm soát bởi server.
- `status`, `locked`, `deleted`, `published` gắn với state machine hoặc workflow.

Nếu client gửi những trường này, server nên từ chối hoặc bỏ qua theo hợp đồng, đồng thời không bao giờ ghi chúng trực tiếp vào entity. Với thao tác quản trị hợp lệ, tạo command chuyên biệt, kiểm tra role/permission và ghi audit đầy đủ.

### 5.2. Kiểm tra quyền trên resource cụ thể

Không chỉ kiểm tra principal có role `editor` hay không. Server cần xác định resource thuộc tenant nào, principal có quan hệ sở hữu/chia sẻ nào và hành động có được phép trên resource đó không.

```ts
async function updateDocument(
  input: UpdateDocumentInput,
  principal: Principal
) {
  const document = await documentRepository.findByIdAndTenant(
    input.documentId,
    principal.tenantId
  );
  if (!document) throw new NotFoundError();

  await authorization.requirePermission({
    principal,
    action: 'document:update',
    resource: document
  });

  const changes = {
    title: input.title,
    body: input.body
  };
  return documentRepository.update(document.id, changes);
}
```

`documentId` được dùng để tìm resource trong tenant của principal. Các trường cập nhật được ánh xạ tường minh. Việc request chứa `tenantId` khác không thể mở rộng phạm vi truy vấn vì tenant lấy từ principal đã xác thực.

### 5.3. Trường được phép theo vai trò

Nếu một field có thể chỉnh sửa bởi một nhóm principal nhưng không phải nhóm khác, hãy kiểm tra quyền field-level rõ ràng. Ví dụ, `supportNote` chỉ cho nhân viên hỗ trợ; `accountStatus` chỉ cho quản trị viên; `displayName` cho chính người dùng.

Không cho phép field chỉ vì principal có một role rộng nếu chính sách cần kiểm tra resource, tenant, trạng thái hoặc phê duyệt kép. Authorization phải gắn với action và resource thực tế.

## 6. Nested object, array và mass assignment đệ quy

Chỉ allowlist trường ở cấp ngoài là chưa đủ. Request có thể chứa object lồng nhau, array hoặc map tùy ý. Nếu ứng dụng merge sâu hoặc bind đệ quy, trường đặc quyền có thể nằm trong một object con.

Ví dụ:

```json
{
  "displayName": "Mai",
  "preferences": {
    "theme": "dark",
    "security": {
      "mfaEnabled": false,
      "recoveryEmailVerified": true
    }
  }
}
```

Nếu endpoint chỉ cho phép `preferences.theme`, không được bind toàn bộ object `preferences` vào entity. Schema nested cần khai báo rõ các key được phép ở từng cấp và từ chối/bỏ qua key còn lại theo policy.

```ts
const PreferencesInput = z.object({
  theme: z.enum(['light', 'dark', 'system']),
  locale: z.string().max(20).optional()
}).strict();

const UpdateProfileInput = z.object({
  displayName: z.string().trim().min(1).max(80).optional(),
  preferences: PreferencesInput.optional()
}).strict();
```

Schema lồng nhau dùng `.strict()` để từ chối key ngoài allowlist ở cả cấp ngoài và cấp `preferences`. Không nhận `Record<string, unknown>` hoặc map tùy ý nếu endpoint không thực sự cần key động.

Với array, validate từng phần tử, số lượng tối đa và trường của từng object. Không chỉ kiểm tra array là hợp lệ rồi merge từng phần tử vào entity. Nếu một request cập nhật nhiều resource, kiểm tra quyền trên từng resource và bảo đảm toàn bộ thao tác có tính nguyên tử theo hợp đồng.

## 7. PUT, PATCH và ý nghĩa của trường bị thiếu

Các thao tác cập nhật cần quy định rõ absent, `null` và giá trị cụ thể. Nếu không, một request có thể vô tình xóa dữ liệu hoặc ghi đè bằng default.

| Thao tác | Trường bị thiếu | `null` | Giá trị cụ thể |
|---|---|---|---|
| POST tạo mới | Lỗi nếu required; dùng default server-side nếu optional theo hợp đồng | Chỉ chấp nhận nếu nullable | Validate rồi ánh xạ vào command |
| PUT thay thế | Thường biểu diễn trạng thái mới đầy đủ theo hợp đồng; trường thiếu có thể bị từ chối hoặc reset theo định nghĩa | Chỉ chấp nhận nếu nullable | Validate representation mới |
| PATCH cập nhật từng phần | Thường có nghĩa giữ nguyên | Có thể có nghĩa xóa/clear nếu API quy định | Validate và cập nhật trường được phép |

Đừng tự suy diễn hành vi từ HTTP method. Hãy mô tả rõ semantics trong API contract và kiểm thử. Với PATCH, chỉ áp dụng các key thực sự xuất hiện và có trong allowlist; không merge payload tùy ý.

### 7.1. Ví dụ PATCH không overpost

```ts
const ProfilePatchInput = z.object({
  displayName: z.string().trim().min(1).max(80).optional(),
  bio: z.string().max(500).nullable().optional()
}).strict();

async function patchProfile(rawBody: unknown, principal: Principal) {
  const parsed = ProfilePatchInput.safeParse(rawBody);
  if (!parsed.success) throw new BadRequestError('invalid patch fields');

  const input = parsed.data;
  const changes: Partial<Profile> = {};

  if (Object.hasOwn(input, 'displayName')) {
    changes.displayName = input.displayName;
  }
  if (Object.hasOwn(input, 'bio')) {
    changes.bio = input.bio;
  }

  return profileService.updateOwnedProfile(principal, changes);
}
```

Ví dụ minh họa cách chỉ ánh xạ các trường được schema cho phép và giữ ý nghĩa field presence. Cần xác định rõ schema/runtime có giữ thuộc tính `undefined` hay không; JSON trên wire không biểu diễn `undefined`. Nếu `bio: null` có nghĩa xóa, service phải triển khai đúng semantics đó. `profileService` vẫn phải tìm resource trong phạm vi principal và kiểm tra quyền trước khi ghi.

### 7.2. Không áp dụng default để ghi đè trường thiếu trong PATCH

Một lỗi thường gặp là parse PATCH bằng DTO có default rồi merge toàn bộ kết quả vào entity. Khi đó trường bị thiếu có thể nhận default và ghi đè giá trị hiện tại. Với PATCH, default chỉ nên áp dụng nếu hợp đồng định nghĩa rõ; thông thường absent nghĩa là không thay đổi.

## 8. Unknown field trong JSON, form, XML và GraphQL

Nguyên tắc allowlist không phụ thuộc định dạng truyền tải:

- **JSON:** dùng schema strict hoặc mapping tường minh; không `Object.assign` body vào entity.
- **Form data:** chỉ bind các field được khai báo; từ chối tên lặp hoặc field không mong đợi theo policy. Không tin hidden input.
- **XML:** XSD có thể xác định cấu trúc, nhưng vẫn cần DTO mapping và authorization. Một phần tử hợp lệ theo schema không tự trở thành writable.
- **GraphQL:** input type giới hạn field được khai báo, nhưng resolver vẫn phải kiểm tra quyền trên resource và không map trực tiếp input vào entity có thuộc tính đặc quyền.
- **Message queue/webhook:** message đến từ integration vẫn là input không tin cậy; xác thực nguồn, schema/version và allowlist field trước khi cập nhật dữ liệu.

API gateway có thể kiểm tra schema hoặc loại bỏ trường lạ, nhưng origin service vẫn phải thực thi allowlist và authorization. Gateway không phải ranh giới duy nhất vì có thể tồn tại đường gọi nội bộ, job hoặc endpoint khác bỏ qua gateway.

## 9. ORM, model binding và persistence

ORM giúp ánh xạ object vào database nhưng không tự hiểu field nào client được phép sửa. Các tính năng mass update, model binding, reflection mapping hoặc mapper tự động có thể biến một request hợp lệ về kiểu thành một cập nhật quá rộng.

### 9.1. Không bind trực tiếp entity

Dùng request DTO tách biệt với persistence entity. Chỉ chuyển những field đã được validate và allowlist vào command. Entity có thể chứa field server-owned mà DTO không bao giờ công khai.

Trong framework hỗ trợ bind attribute hoặc field allowlist, cấu hình đó có thể là một lớp bảo vệ bổ sung. Tuy nhiên, phải hiểu semantics của framework và không dựa vào annotation cũ hoặc cấu hình global có thể bị thay đổi. DTO chuyên biệt cùng mapping tường minh thường dễ review hơn.

### 9.2. Database constraints vẫn cần thiết

Sau khi mapping, database vẫn nên bảo vệ bất biến quan trọng bằng `NOT NULL`, `CHECK`, `UNIQUE`, foreign key và transaction phù hợp. Điều này không thay thế API allowlist, nhưng giúp ngăn dữ liệu sai qua các đường ghi khác như batch job, integration hoặc service nội bộ.

Không cho client quyết định trực tiếp các cột quyền hạn hoặc audit. Nếu một thao tác hợp lệ cần thay đổi `status` hoặc `role`, hãy đi qua command chuyên biệt có authorization, workflow và audit thay vì cho phép cập nhật cột tùy ý.

### 9.3. Kiểm tra concurrency

Nếu authorization hoặc business rule phụ thuộc trạng thái hiện tại, việc kiểm tra và ghi cần được thực hiện trong transaction hoặc cơ chế version/optimistic locking. Nếu resource đổi trạng thái giữa lúc kiểm tra và cập nhật, request có thể ghi vào một trạng thái không còn hợp lệ.

## 10. Phân biệt input overposting và output overexposure

Mass assignment là vấn đề chiều ghi: client có thể gửi trường không được phép và làm thay đổi dữ liệu nội bộ. Một lỗi liên quan ở chiều đọc là overexposure: API trả về nhiều trường hơn caller được phép xem.

Không serialize trực tiếp toàn bộ entity làm response. Dùng response DTO riêng, allowlist field được phép hiển thị theo principal và endpoint. Ví dụ, response tài khoản có thể chứa `displayName` và `email`, nhưng không chứa `passwordHash`, reset token, internal note hoặc metadata bảo mật.

Request DTO và response DTO có thể khác nhau. Một trường có thể được trả về nhưng không được ghi, hoặc được ghi nhưng không được hiển thị cho một principal nhất định. Không tái sử dụng một entity/model duy nhất cho mọi thao tác chỉ để giảm code.

## 11. Kiểm thử mass assignment và unknown field

Kiểm thử cần chứng minh rằng trường ngoài allowlist không thể thay đổi trạng thái, kể cả khi client gửi trực tiếp request không thông qua giao diện.

| Nhóm test | Request/điều kiện | Kết quả mong đợi |
|---|---|---|
| Unknown field | Thêm `debugMode` hoặc `unexpected` vào request | Bị từ chối hoặc bỏ qua theo hợp đồng; không được lưu |
| Privileged field | Thêm `role`, `isAdmin`, `permissions` | Không thể nâng quyền; từ chối hoặc bỏ qua theo policy |
| Ownership/tenant | Gửi `ownerId` hoặc `tenantId` khác | Không thể chuyển quyền sở hữu hoặc đổi tenant |
| Audit fields | Gửi `createdAt`, `approvedBy`, `verifiedAt` | Server không nhận giá trị client làm nguồn có thẩm quyền |
| Financial fields | Gửi `balance`, `price`, `discountRate` | Giá trị được tính/kiểm tra server-side; không bị overpost |
| Nested object | Chèn field lạ trong `preferences.security` hoặc object con | Schema lồng nhau phát hiện; không merge đệ quy tùy ý |
| Array | Phần tử có field dư hoặc resource ngoài tenant | Validate từng phần tử và kiểm tra quyền trên từng resource |
| PATCH absent/null | Bỏ field, gửi `null`, gửi giá trị mới | Đúng semantics giữ nguyên/xóa/cập nhật đã công bố |
| Role boundary | User thường gửi field chỉ admin được sửa | Authorization từ chối; không thay đổi entity |
| Direct API call | Gửi request thủ công không qua UI | Server vẫn áp dụng cùng allowlist và authorization |
| API version | Client cũ gửi field mới hoặc field đã deprecated | Hành vi tương thích đúng hợp đồng version |
| Output DTO | Entity có secret/internal fields | Response chỉ chứa field caller được phép xem |
| Concurrency | Resource đổi trạng thái trong lúc update | Transaction/version check ngăn cập nhật sai trạng thái |

### 11.1. Kiểm thử invariant trước và sau request

Với test mass assignment, không chỉ kiểm tra HTTP status. Hãy đọc lại entity hoặc database sau request và xác minh các field server-owned không đổi. Ví dụ, gửi `role=admin` phải không thay đổi role; gửi `tenantId` khác không thay đổi tenant; gửi `approved=true` không tạo bản ghi phê duyệt.

Kiểm thử cả trường hợp unknown field bị từ chối và trường hợp server bỏ qua unknown field theo hợp đồng. Trong cả hai trường hợp, xác minh field đó không được ghi, phát event hoặc ảnh hưởng cache.

### 11.2. Audit và telemetry

Có thể ghi nhận endpoint, principal, request ID, danh sách tên trường bị từ chối và kết quả validation. Không ghi toàn bộ payload, password, token, thông tin thanh toán hoặc dữ liệu cá nhân. Nếu phát hiện cố gửi field đặc quyền, có thể tạo security event theo chính sách vận hành mà không biến mọi lỗi client thành cảnh báo mức nghiêm trọng.

## 12. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Bind body trực tiếp vào entity | Client có thể ghi đè field nội bộ | Dùng DTO riêng và mapping allowlist |
| Chỉ ẩn field trên UI | Client tự tạo request gửi field đó | Thực thi schema và quyền ở server |
| Dùng một DTO cho mọi endpoint | Field hợp lệ ở một thao tác bị mở rộng sang thao tác khác | DTO riêng theo command/version |
| Allowlist chỉ ở cấp ngoài | Nested object/array vẫn overpost | Validate đệ quy từng object và phần tử |
| Bỏ qua unknown field nhưng vẫn merge body | Trường lạ có thể đi vào entity | Parse schema rồi ánh xạ field tường minh |
| Cho client gửi `tenantId`/`ownerId` | IDOR hoặc chuyển quyền sở hữu | Lấy phạm vi từ principal và kiểm tra resource |
| Dùng default khi PATCH thiếu field | Ghi đè dữ liệu hiện tại | Giữ semantics absent/null/value rõ ràng |
| Serialize entity làm response | Lộ password hash hoặc internal metadata | Response DTO allowlist |
| Chỉ dựa vào API gateway | Đường gọi khác có thể bỏ qua gateway | Validate và authorize tại origin service |

## 13. Checklist triển khai

- [ ] Mỗi endpoint có request DTO/schema riêng theo thao tác.
- [ ] Unknown field có chính sách rõ: reject hoặc ignore có kiểm soát.
- [ ] Trường đã biết nhưng không writable được loại khỏi DTO hoặc bị từ chối theo hợp đồng.
- [ ] Không dùng `Object.assign`, spread hoặc generic mapper để merge request vào entity.
- [ ] Mapping từ DTO sang command/entity được thực hiện tường minh.
- [ ] Nested object, array và map có allowlist đệ quy; giới hạn số lượng và độ sâu.
- [ ] `role`, `tenantId`, `ownerId`, audit fields và trạng thái đặc quyền lấy từ server-side context/workflow.
- [ ] Authorization kiểm tra principal, action, resource, tenant và field-level policy khi cần.
- [ ] PUT/PATCH phân biệt absent, `null` và giá trị cụ thể; default không ghi đè ngoài ý muốn.
- [ ] Database constraints và transaction bảo vệ bất biến quan trọng.
- [ ] Response DTO riêng ngăn output overexposure.
- [ ] API gateway và origin service áp dụng chính sách tương thích; không chỉ tin UI.
- [ ] Có test cho unknown field, privileged field, nested overposting, tenant boundary, direct API call và concurrency.
- [ ] Log chỉ ghi metadata cần thiết, không ghi payload hoặc secret.

Unknown field policy giúp server xử lý rõ những trường không thuộc hợp đồng API; field allowlisting xác định chính xác dữ liệu client được phép gửi; authorization quyết định principal có được thực hiện thao tác trên resource và field cụ thể hay không. Khi tách request DTO khỏi entity, ánh xạ tường minh, kiểm tra nested object và giữ các trường đặc quyền ở phía server, ứng dụng sẽ ngăn được mass assignment và field overposting ngay cả khi client tự tạo request ngoài giao diện.
