# Kiểm soát trường được đọc và trường được phép cập nhật

Một API có thể kiểm tra đúng danh tính, xác nhận người gọi thuộc cùng tổ chức với bản ghi và vẫn làm lộ dữ liệu nhạy cảm. Chẳng hạn, nhân viên hỗ trợ được phép mở hồ sơ khách hàng để xem tên và trạng thái tài khoản, nhưng phản hồi `GET /v1/accounts/{id}` lại trả cả email, hạn mức tín dụng và ghi chú điều tra nội bộ. Một lỗi khác xảy ra khi client chỉ được sửa tên hiển thị, nhưng backend gán toàn bộ JSON request vào bản ghi và vô tình cho phép thay đổi `role` hoặc `tenantId`.

Đây là vấn đề **phân quyền ở cấp trường dữ liệu** (*field-level authorization*): đối với **một danh tính, một tài nguyên và một thao tác cụ thể**, API phải quyết định **trường nào được phép đọc** và **trường nào được phép ghi**. Kiểm tra “có quyền truy cập bản ghi này không?” là điều kiện cần, nhưng chưa đủ để quyết định những thuộc tính nào của bản ghi có thể xuất hiện trong response hoặc bị thay đổi.

Bài thuộc chương **Phân quyền, cô lập dữ liệu và quyền riêng tư** của module **INTEGRATION_API_FUNDAMENTALS**. Trong tư duy API như **hợp đồng giao tiếp giữa các hệ thống**, quyền truy cập ở cấp trường liên quan trực tiếp tới schema request/response, lỗi HTTP, trải nghiệm client, sự an toàn của dữ liệu cá nhân và khả năng tiến hóa hợp đồng. Chúng ta sẽ thiết kế cách kiểm soát đủ rõ để phát triển, kiểm thử và vận hành trong hệ thống nhiều tenant.

Sau bài học, người học có thể xây dựng ma trận quyền đọc/ghi theo trường, tách field authorization khỏi `readOnly`/`writeOnly` của OpenAPI, ngăn rò rỉ dữ liệu khi tạo response và chặn *mass assignment* khi cập nhật, đồng thời kiểm tra các đường rò rỉ qua tìm kiếm, sắp xếp, bộ nhớ đệm, logging và API tích hợp.

## 1. Hai lớp phân quyền: tài nguyên và trường dữ liệu

Giả sử hệ thống quản lý các tài khoản khách hàng thuộc nhiều tổ chức. Một bản ghi nội bộ có cấu trúc:

```json
{
  "id": "acc_204",
  "tenantId": "tenant_A",
  "displayName": "Công ty Minh An",
  "contactEmail": "contact@example.test",
  "phone": "+84-900-000-000",
  "status": "active",
  "creditLimitMinor": 50000000,
  "riskFlag": "review",
  "internalNote": "Cần kiểm tra hồ sơ trước khi tăng hạn mức.",
  "passwordHash": "<internal-password-hash>",
  "createdAt": "2026-11-27T09:00:00Z"
}
```

Đây là **mô hình dữ liệu nội bộ để minh họa**. Nó không phải một response an toàn để trả nguyên vẹn cho mọi caller.

Có ít nhất hai câu hỏi độc lập:

1. **Object-level authorization:** Người gọi có được truy cập tài khoản `acc_204` hay không? Tài khoản thuộc tenant nào, có quan hệ sở hữu hoặc quyền hỗ trợ phù hợp không?
2. **Property-level authorization:** Trong tài khoản đã được cho phép truy cập, người gọi có thể xem `contactEmail`, `creditLimitMinor` hay `riskFlag` không? Có được cập nhật chúng không?

| Kiểm tra | Ví dụ câu hỏi | Lỗi khi bỏ qua |
|---|---|---|
| Cấp tài nguyên | User tenant B có được truy cập `acc_204` thuộc tenant A không? | Truy cập trái phép đối tượng (BOLA/IDOR) |
| Cấp trường khi đọc | Nhân viên hỗ trợ có được xem `creditLimitMinor` không? | Lộ dữ liệu nhạy cảm hoặc dữ liệu nội bộ |
| Cấp trường khi ghi | Chủ tài khoản có được gửi `"riskFlag":"clear"` không? | Thay đổi trường đặc quyền (*mass assignment*) |
| Cấp hành động/ngữ cảnh | Quyền sửa `phone` có còn hiệu lực khi tài khoản bị khóa không? | Vượt quy trình nghiệp vụ |
| Cấp mục đích xử lý | Có thực sự cần trả email cho thao tác xem trạng thái không? | Thu thập/công bố dữ liệu vượt nhu cầu |

**Quy tắc nền tảng:** Kiểm tra tài nguyên trước khi giải quyết quyền của từng trường; cả hai phép kiểm tra phải dùng **danh tính và ngữ cảnh đáng tin cậy**. `tenantId` hoặc `role` do client tự khai trong request không phải bằng chứng phân quyền.

Trong API nhiều tenant, một tài khoản có thể được phép nhìn thấy ở mức tổng quan nhưng một số thuộc tính của nó vẫn phải được bảo vệ. Quyền đọc tài nguyên không bao hàm quyền đọc toàn bộ hàng cơ sở dữ liệu.

## 2. Phân biệt readOnly/writeOnly với quyền thực tế

Trong OpenAPI, `readOnly: true` thường mô tả trường dành cho **response**, còn `writeOnly: true` mô tả trường dành cho **request**. Đây là thông tin hữu ích để tạo tài liệu, SDK và schema theo chiều trao đổi, nhưng **không tự thực thi phân quyền theo vai trò hoặc người dùng**.

So sánh:

| Khái niệm | Diễn đạt điều gì? | Ví dụ |
|---|---|---|
| `readOnly: true` | Trường được mô tả là chỉ trả về, không để client gán theo hợp đồng | `createdAt` |
| `writeOnly: true` | Trường được gửi lên nhưng không công bố lại trong response | `newPassword` |
| **Field read permission** | Danh tính/ngữ cảnh hiện tại có được **xem** giá trị trường không? | Chủ tài khoản xem email; nhân viên hỗ trợ không được xem |
| **Field write permission** | Danh tính/ngữ cảnh hiện tại có được **thay đổi** trường qua operation này không? | Chủ tài khoản sửa tên; nhân viên kiểm soát rủi ro sửa cờ rủi ro theo quy trình |
| **Server-managed/derived** | Ai quyết định giá trị nguồn sự thật? | `tenantId` lấy từ ngữ cảnh đã xác thực, `createdAt` do server cấp |

Ví dụ, `contactEmail` không nhất thiết mang `readOnly: true` toàn cục: người dùng có thể được phép yêu cầu thay đổi email qua một luồng xác minh riêng. Tuy vậy, **nhân viên hỗ trợ thông thường có thể không được đọc email**, và không ai được phép tự cập nhật email qua endpoint sửa tên hiển thị.

Nhãn `readOnly` của một schema chung không đủ mô tả “member được đọc, support không được đọc, admin được đọc khi xử lý hồ sơ”. Các quyết định này phải được **thực thi ở backend theo principal, resource, operation và context**. Với API phức tạp, schema riêng cho từng thao tác hoặc từng dạng phản hồi giúp mô tả hợp đồng rõ hơn.

## 3. Mô hình hóa quyền theo người gọi, tài nguyên, hành động và trường

Một quyết định field-level có thể mô hình hóa bằng hàm:

```text
canAccessField(
  principal,   // danh tính và quyền đã xác minh
  action,      // read hoặc write theo operation
  resource,    // bản ghi thuộc tenant nào, trạng thái gì
  fieldPath,   // ví dụ "/contactEmail" hoặc "/addresses/0/phone"
  context      // mục đích, phiên làm việc, yêu cầu phê duyệt...
) -> allow | deny
```

Nguồn dữ liệu của từng tham số cần rõ ràng:

- **principal:** được xây dựng sau xác thực, bao gồm user ID, tenant ID, các vai trò/phạm vi quyền được cấp.
- **action:** thao tác thật đang chạy như `accounts.read`, `profiles.update` hoặc `credit-limit.change`; không do client tùy ý đặt.
- **resource:** bản ghi đã được tìm trong phạm vi được phép cùng với trạng thái nghiệp vụ.
- **fieldPath:** đường dẫn trường cụ thể, kể cả trường lồng bên trong object/array.
- **context:** yếu tố áp dụng chính sách như quan hệ sở hữu, hồ sơ hỗ trợ được phân công, quyết định phê duyệt và thời hạn quyền.

### 3.1. Vai trò là một phần của điều kiện

**RBAC** (*Role-Based Access Control*) cấp quyền theo vai trò, ví dụ `member`, `tenant_admin`, `finance` và `support`. Nhưng với dữ liệu riêng tư, chỉ biết “support” hoặc “admin” thường chưa đủ.

**ABAC** (*Attribute-Based Access Control*) có thể xét thêm quan hệ và thuộc tính: người gọi có thuộc tenant của bản ghi không, có phải chủ tài khoản không, có được giao case hỗ trợ hay không, trạng thái tài khoản là gì, hành động có nằm trong phạm vi đã phê duyệt không.

Một chính sách điển hình:

```text
Cho phép đọc contactEmail khi:
  cùng tenant
  VÀ (
    principal là chủ tài khoản
    HOẶC có quyền accounts.contact.read
       với mục đích nghiệp vụ được cho phép
  )
```

Không nên suy ra “mọi người có vai trò admin đều được thấy mọi trường” nếu chính sách quyền riêng tư không cho phép.

### 3.2. Tách chính sách đọc và ghi

Một người có thể **đọc được** trường nhưng không được sửa. Ngược lại, có luồng chỉ cho phép **gửi** dữ liệu nhạy cảm mà không được đọc lại, ví dụ nhập mật khẩu hoặc token.

Chính sách phải xét **hành động cụ thể**. Có quyền `accounts.read` không tự động cấp `accounts.update`; có quyền `accounts.update` cũng không có nghĩa được cập nhật `creditLimitMinor`.

## 4. Ma trận quyền cho API nhiều tenant

Xét một quy tắc minh họa cho hồ sơ khách hàng. Bốn nhóm người gọi:

- **Chủ tài khoản:** người sở hữu hồ sơ, đã xác thực trong tenant tương ứng.
- **Quản trị viên tenant:** quản trị dữ liệu chung của tổ chức nhưng không mặc nhiên xem dữ liệu tài chính hoặc điều tra.
- **Nhân viên tài chính:** có quyền tài chính hợp lệ trong tenant.
- **Nhân viên hỗ trợ:** chỉ được truy cập các tài khoản thuộc case đã phân công, có mục đích công việc hợp lệ.

Bảng dưới minh họa **quyền đọc**; ký hiệu “Có điều kiện” phải được kiểm tra qua chính sách cụ thể:

| Trường | Chủ tài khoản | Admin tenant | Tài chính | Hỗ trợ theo case |
|---|---|---|---|---|
| `id`, `displayName`, `status` | Đọc | Đọc | Đọc nếu phụ trách | Đọc |
| `contactEmail` | Đọc | Có điều kiện | Có điều kiện | Không |
| `phone` | Đọc | Có điều kiện | Không mặc định | Không |
| `creditLimitMinor` | Không mặc định | Không mặc định | Đọc nếu được cấp quyền | Không |
| `riskFlag` | Không | Không | Không mặc định | Không |
| `internalNote` | Không | Không | Không | Đọc khi được phép theo case |
| `passwordHash` | Không bao giờ trả qua API công khai | Không | Không | Không |

Ma trận **quyền ghi** có thể khác hoàn toàn:

| Trường | Operation được phép | Ai có thể thực hiện | Điều kiện |
|---|---|---|---|
| `displayName` | `PATCH /v1/me/profile` | Chủ tài khoản | Giá trị hợp schema, tài khoản được phép chỉnh sửa |
| `phone` | `PATCH /v1/me/profile` | Chủ tài khoản | Chính sách xác minh số điện thoại nếu cần |
| `contactEmail` | `POST /v1/me/email-change-requests` | Chủ tài khoản | Xác minh địa chỉ mới trước khi cập nhật chính thức |
| `creditLimitMinor` | `POST /v1/accounts/{id}/credit-limit-changes` | Người có quyền tài chính | Phê duyệt, kiểm tra giới hạn và audit |
| `internalNote` | Endpoint cập nhật ghi chú theo case | Hỗ trợ được phân công | Có case hợp lệ và quyền trong tenant |
| `tenantId`, `id`, `createdAt` | Không gán trực tiếp | Server | Lấy từ nguồn đáng tin cậy |
| `passwordHash` | Không có request ghi trường hash | Server | Xử lý mật khẩu qua endpoint chuyên biệt |

Mỗi dòng trong bảng là **quyết định sản phẩm minh họa**, không phải quy tắc bắt buộc của HTTP. Khi thiết kế thật, nhóm phụ trách nghiệp vụ và quyền riêng tư phải thống nhất **nguồn dữ liệu, mục đích xử lý, vai trò, điều kiện, hành động và vòng đời quyền**.

## 5. Kiểm soát trường trả về: response projection

Một lỗi nghiêm trọng là lấy object nội bộ rồi trả thẳng:

```javascript
// KHÔNG an toàn: đối tượng DB có thể có trường bí mật.
const account = await accountRepository.getById(request.params.id);
return json(account);
```

Nếu bản ghi có `passwordHash`, `internalNote`, `riskFlag`, `creditLimitMinor` hoặc thông tin đối tác, serializer mặc định có thể làm lộ tất cả, dù UI hiện tại không hiển thị chúng. Client có quyền đọc mọi byte được gửi trong response, kể cả trường bị ẩn bằng CSS.

Cách an toàn hơn là xây dựng **response từ tập trường được phép**, sau khi kiểm tra quyền đối với chính bản ghi.

### 5.1. Response của chủ tài khoản

Giả sử chủ tài khoản xem profile:

```http
GET /v1/me/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "acc_204",
  "displayName": "Công ty Minh An",
  "contactEmail": "contact@example.test",
  "phone": "+84-900-000-000",
  "status": "active"
}
```

Dù backend biết hạn mức tín dụng và ghi chú nội bộ, endpoint profile chỉ trả các trường cần thiết cho chủ tài khoản trong tình huống này.

### 5.2. Response của nhân viên hỗ trợ

Giả sử nhân viên hỗ trợ có case được phân công để xem **tổng quan** tài khoản:

```http
GET /v1/support/cases/case_81/account-summary HTTP/1.1
Host: api.example.test
Authorization: Bearer <support-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "acc_204",
  "displayName": "Công ty Minh An",
  "status": "active",
  "internalNote": "Cần kiểm tra hồ sơ trước khi tăng hạn mức."
}
```

Trong ví dụ, `internalNote` chỉ có trong phản hồi khi **case cụ thể** cho phép nhân viên hỗ trợ xem ghi chú. Nếu nhân viên hỗ trợ không được truy cập case, toàn bộ endpoint phải từ chối theo chính sách. Dữ liệu như `contactEmail` và `creditLimitMinor` không được đưa vào response chỉ vì chúng tồn tại ở model nội bộ.

Điều cần tránh là một schema response duy nhất chứa mọi thuộc tính nhưng client được yêu cầu “tự bỏ qua trường không thuộc vai trò”. **Server phải quyết định dữ liệu được công bố trước khi gửi.**

### 5.3. Trường bị từ chối nên bị bỏ hẳn hay trả null?

Hai cách có ý nghĩa khác nhau:

```json
{
  "displayName": "Công ty Minh An"
}
```

```json
{
  "displayName": "Công ty Minh An",
  "contactEmail": null
}
```

- **Bỏ hẳn trường:** Có thể nghĩa là không thuộc representation mà caller được phép xem.
- **Trả `null`:** Thường nghĩa là field có trong representation nhưng **giá trị là null**; nếu dùng để che quyền, có nguy cơ khiến client hiểu sai “chưa có email”.

Với field-level authorization, cách an toàn và rõ ràng thường là **không đưa trường bị cấm vào representation**. Nếu API muốn công bố trạng thái “đã che”, cần mô tả cấu trúc và chính sách riêng, không trộn lẫn ngẫu nhiên với null nghiệp vụ. Đồng thời tránh cung cấp metadata tiết lộ sự tồn tại của trường bí mật khi caller không được phép biết.

Khi một trường bị lược bỏ theo quyền, **schema response phải phản ánh khả năng vắng mặt đó**; không đánh dấu `required` cho field chỉ xuất hiện ở một số vai trò trong cùng response contract mà không có giải thích về biến thể schema.

## 6. Kiểm soát request cập nhật: chỉ nhận những trường được phép ghi

Bối cảnh: chủ tài khoản chỉ có quyền cập nhật `displayName` và `phone` qua endpoint profile. Request hợp lệ:

```http
PATCH /v1/me/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{
  "displayName": "Minh An Trading",
  "phone": "+84-911-222-333"
}
```

Request cố gắng cập nhật trường đặc quyền:

```json
{
  "displayName": "Minh An Trading",
  "creditLimitMinor": 100000000000,
  "riskFlag": "clear",
  "tenantId": "tenant_B"
}
```

Server phải **không ghi** ba trường bị cấm. Tùy chính sách, endpoint có thể trả lỗi xác thực dữ liệu/quyền ghi theo cấu trúc được công bố. Với API quan trọng, **từ chối rõ ràng request chứa field không được phép** thường giúp client sửa lỗi và giúp phát hiện hành vi bất thường; nhưng chi tiết lỗi phải được thiết kế để tránh lộ tên trường hay trạng thái nội bộ cho người không có quyền biết.

### 6.1. Mass assignment/over-posting

Một ví dụ triển khai không an toàn:

```javascript
// KHÔNG an toàn: nhận mọi key client gửi vào model.
await accountRepository.update(accountId, request.body);
```

Nếu ORM hoặc data mapper có các thuộc tính `isAdmin`, `tenantId`, `creditLimitMinor`, `role` hay `status`, client có thể thử gửi chúng để vượt quyền. Đây là rủi ro **mass assignment**: sự tồn tại của trường trong model bị hiểu nhầm là quyền gán trường đó qua API.

Biện pháp an toàn:

1. Dùng request DTO/schema **riêng theo operation**, chỉ khai báo các trường hợp lệ.
2. Từ chối khóa ngoài schema hoặc có chính sách xử lý được công bố.
3. Map có chọn lọc từ dữ liệu đã validate vào lệnh cập nhật.
4. Kiểm tra **field write permission** theo principal và resource tại thời điểm thực hiện.
5. Đảm bảo tầng persistence không có đường cập nhật khác bỏ qua chính sách.

Ví dụ khái niệm:

```javascript
const input = validateProfilePatch(request.body);

const patch = {
  ...(input.displayName !== undefined
    ? {displayName: input.displayName} : {}),
  ...(input.phone !== undefined
    ? {phone: input.phone} : {})
};

// Kiểm tra quyền sở hữu / tenant và trạng thái tài khoản.
await profileService.updateAllowedFields(principal, patch);
```

Mã giả này minh họa **allowlist**; trong triển khai thật phải phân biệt chính xác “thiếu trường” với giá trị `null` hợp lệ, xử lý transaction và áp dụng policy ở service thay vì tin request handler đơn lẻ.

### 6.2. Cấm trường lồng nhau và trong mảng

Chỉ lọc các key cấp cao nhất là chưa đủ. Ví dụ:

```json
{
  "displayName": "Minh An Trading",
  "preferences": {
    "theme": "dark",
    "security": {
      "allowExternalExport": true
    }
  }
}
```

Nếu người dùng chỉ được sửa `preferences.theme`, backend không được nhận nguyên object `preferences` và ghi đè cả `preferences.security.allowExternalExport`. Hãy xác định quyền trên **đường dẫn thuộc tính cụ thể** (ví dụ JSON Pointer) và validate cấu trúc lồng nhau.

Với mảng đối tượng, mỗi phần tử có thể chứa ID của tài nguyên khác; kiểm tra quyền cấp **từng phần tử** và tenant scope khi cập nhật. Cấm việc client đưa ID của người khác vào danh sách để thay đổi dữ liệu dù cấu trúc JSON hoàn toàn hợp lệ.

## 7. PATCH, null và quyền cập nhật theo từng operation

Cập nhật một phần yêu cầu ngữ nghĩa thật rõ ràng. Ba giá trị sau thường khác nhau:

```json
{}
```

```json
{"phone": null}
```

```json
{"phone": ""}
```

Nếu dùng **JSON Merge Patch** (RFC 7396), `null` trong một object thường mang nghĩa **xóa member**, còn trường vắng mặt nghĩa là không yêu cầu thay đổi. Nếu dùng **JSON Patch** (RFC 6902), client gửi danh sách operation như `add`, `remove` hoặc `replace` với path. Nếu API dùng một định dạng PATCH tùy chỉnh, phải mô tả riêng ngữ nghĩa.

Điều quan trọng là **quyền xóa trường cũng là quyền ghi**, không phải phép lách qua validation. Một caller không được cập nhật `riskFlag` thì cũng không được xóa bằng `null` hoặc thao tác `remove`.

Ví dụ JSON Patch cố thay đổi field cấm:

```http
PATCH /v1/accounts/acc_204 HTTP/1.1
Content-Type: application/json-patch+json
Authorization: Bearer <access-token>

[
  {"op": "replace", "path": "/riskFlag", "value": "clear"}
]
```

Backend cần kiểm tra **mỗi operation và path**, bao gồm cả `from` trong các operation như `move`/`copy`, vì việc sao chép giá trị cũng có thể đọc trường bị hạn chế. Khi path trỏ đến array index hoặc object lồng nhau, kiểm tra quyền theo tài nguyên thật được tham chiếu, không chỉ theo chuỗi path ban đầu.

### 7.1. Tránh phản hồi thành công khi chỉ bỏ qua phần bị cấm

Giả sử client gửi cả `displayName` hợp lệ và `creditLimitMinor` bị cấm. Nếu server chỉ lưu `displayName` rồi trả `200 OK` mà không giải thích, hệ thống gọi có thể cho rằng cả hai cập nhật đã thành công.

Một chính sách rõ ràng là **từ chối toàn bộ cập nhật** khi request chứa field không được phép. Nếu hệ thống cố ý hỗ trợ partial success, cần định nghĩa cấu trúc kết quả từng trường và cách xử lý transaction; không nên ngầm coi đó là hành vi mặc định của PATCH.

### 7.2. Trạng thái và giao dịch đồng thời

Ngay cả khi người gọi có quyền sửa `phone`, một yêu cầu vẫn có thể bị từ chối nếu bản ghi đã bị khóa hoặc đã thay đổi sau lần đọc. **ETag/If-Match** hoặc version field có thể giúp phát hiện cập nhật đồng thời:

```http
PATCH /v1/me/profile HTTP/1.1
If-Match: "profile-v7"
Content-Type: application/merge-patch+json

{"displayName": "Minh An Trading"}
```

Kiểm soát phiên bản giúp tránh mất cập nhật; **không thay thế phân quyền field**. Khi trả `412 Precondition Failed` hoặc `409 Conflict` theo hợp đồng, backend vẫn phải bảo vệ nội dung bản ghi hiện tại và không tiết lộ giá trị các field mà caller không được xem.

## 8. Một kiến trúc kiểm tra quyền có thể kiểm thử được

Nên gom quyết định phân quyền vào một lớp chính sách có giao diện rõ ràng, tránh sao chép các câu lệnh `if (role === "admin")` ở mọi controller và serializer.

```mermaid
flowchart TD
  A["Request đã xác thực"] --> B["Lấy principal và phạm vi tenant đáng tin"]
  B --> C["Tìm tài nguyên trong phạm vi visibility"]
  C --> D{"Được truy cập tài nguyên?"}
  D -->|Không| N["403 hoặc 404 theo chính sách che giấu"]
  D -->|Có| E{"Operation đọc hay ghi?"}
  E -->|Đọc| F["Chính sách quyền đọc từng field"]
  F --> G["Response DTO chỉ chứa field được phép"]
  E -->|Ghi| H["Validate request schema và field paths"]
  H --> I{"Có quyền ghi tất cả field?"}
  I -->|Không| J["Từ chối request theo hợp đồng"]
  I -->|Có| K["Kiểm tra nghiệp vụ, transaction và concurrency"]
  K --> L["Ghi thuộc tính cho phép, audit"]
  L --> G
```

Sơ đồ minh họa luồng; trên thực tế thứ tự validate và xác thực có thể thay đổi theo lớp bảo vệ, nhưng **không được chạy thao tác ghi trước khi xác định quyền trên tài nguyên và các field**.

### 8.1. Mã giả policy và response DTO

```javascript
function canReadField(principal, account, field, context) {
  if (principal.tenantId !== account.tenantId) return false;

  const isOwner = principal.accountId === account.id;
  const hasSupportCase =
    principal.permissions.includes("support.case.read") &&
    context.assignedCaseAccountId === account.id;

  switch (field) {
    case "id":
    case "displayName":
    case "status":
      return isOwner || hasSupportCase ||
        principal.permissions.includes("accounts.summary.read");
    case "contactEmail":
    case "phone":
      return isOwner;
    case "internalNote":
      return hasSupportCase &&
        principal.permissions.includes("support.note.read");
    case "creditLimitMinor":
      return principal.permissions.includes("accounts.credit.read");
    default:
      return false;
  }
}

function toAccountResponse(principal, account, context) {
  const permitted = [
    "id", "displayName", "status",
    "contactEmail", "phone",
    "internalNote", "creditLimitMinor"
  ];
  const output = {};

  for (const field of permitted) {
    if (canReadField(principal, account, field, context)) {
      output[field] = account[field];
    }
  }
  return output;
}
```

**Giới hạn ví dụ:** Đoạn mã giả dùng một `tenantId` và một số quyền đơn giản để minh họa. Hệ thống thật có thể có mô hình ủy quyền xuyên tổ chức, chính sách theo thời gian, case được phân công và yêu cầu nghiệp vụ phức tạp hơn; những điều đó cần được thiết kế/kiểm thử riêng. Các quyền như `accounts.credit.read` phải được **cấp hợp lệ và giới hạn phạm vi**, không tin một danh sách permissions mà client tự gửi.

Việc bảo vệ `passwordHash` bằng cách **không bao giờ có nó trong danh sách `permitted`** là quyết định thiết kế cố định. Không nên có một chế độ debug bỏ qua danh sách cho phép.

### 8.2. Mã giả kiểm tra quyền ghi trước khi cập nhật

```javascript
const EDITABLE_PROFILE_FIELDS = new Set(["displayName", "phone"]);

async function patchOwnProfile(principal, body, ifMatch) {
  const account = await accountRepository.findVisibleForUpdate({
    tenantId: principal.tenantId,
    accountId: principal.accountId
  });
  if (!account) throw notFound();

  const requestedFields = Object.keys(body);
  for (const field of requestedFields) {
    if (!EDITABLE_PROFILE_FIELDS.has(field)) {
      throw forbiddenField();
    }
  }

  const patch = validateProfilePatch(body);

  if (account.status !== "active") {
    throw conflict("ACCOUNT_NOT_EDITABLE");
  }

  return accountRepository.updateAllowedFields({
    accountId: account.id,
    tenantId: principal.tenantId,
    fields: patch,
    expectedVersion: ifMatch
  });
}
```

Đây là mã giả. Với JSON Merge Patch, kiểm tra quyền phải được áp dụng cho **toàn bộ cây thay đổi** nếu endpoint cho object lồng nhau; `Object.keys` cấp cao chỉ phù hợp cho DTO phẳng trong ví dụ. `findVisibleForUpdate` và câu lệnh cập nhật cần áp quyền/tenant trong cùng quy trình tin cậy; một lần GET thành công trước đó không phải giấy phép ghi vĩnh viễn.

## 9. Tối ưu truy vấn nhưng không làm lộ trường cấm

Để giảm băng thông, server có thể chỉ SELECT các cột cần cho endpoint:

```sql
SELECT id, display_name, status
FROM accounts
WHERE tenant_id = :principal_tenant
  AND id = :account_id;
```

Đây là cách tốt cho endpoint summary **khi ba trường trên đều được caller phép đọc**. Tuy nhiên chỉ chọn cột trong SQL chưa thay thế hoàn toàn policy: SQL có thể dùng trong nhiều endpoint, các field động theo vai trò cần được giải quyết trước khi quyết định projection.

Một kiến trúc hiệu quả:

1. Xác định danh tính và quyền truy cập tài nguyên.
2. Xác định tập field được phép trả theo operation và ngữ cảnh.
3. Truy vấn dữ liệu với **projection phù hợp** nếu repository hỗ trợ.
4. Vẫn xây response qua DTO/serializer có allowlist.
5. Không chạy fan-out tới dịch vụ chứa dữ liệu nhạy cảm khi caller không có quyền và endpoint không cần dữ liệu đó.

Điểm lợi là ít dữ liệu nhạy cảm được đưa vào bộ nhớ và log, giảm cả rủi ro quyền riêng tư lẫn chi phí I/O. Nhưng nếu một phép kiểm tra quyền cần đọc thêm metadata nội bộ, backend có thể truy vấn nó trong vùng tin cậy mà **không công bố ra response**.

## 10. Kiểm soát yêu cầu chọn field, expand và include

Nhiều API cho client chọn các thuộc tính cần trả để tối ưu dữ liệu:

```http
GET /v1/accounts/acc_204?fields=id,displayName,contactEmail HTTP/1.1
```

**Query `fields` chỉ là yêu cầu chọn từ những field đã được phép đọc**, không phải quyền mới. Caller support yêu cầu `contactEmail` vẫn không được nhận email.

Có hai chính sách khả dĩ:

- **Strict:** Từ chối yêu cầu nếu client chọn field ngoài tập được phép. Hữu ích khi SDK cần phát hiện lỗi rõ ràng, nhưng phải chú ý thông báo không tiết lộ thông tin cấm.
- **Intersect:** Chỉ trả giao giữa tập field client yêu cầu và tập được phép, có tài liệu rõ rằng các field không có quyền sẽ bị bỏ qua. Hữu ích với một số API tổng hợp, nhưng dễ khiến client hiểu nhầm rằng giá trị đang null.

Chọn một quy tắc và công bố nhất quán. Nếu phản hồi sai field có thể tiết lộ **tên hoặc sự tồn tại của một thuộc tính bí mật**, thông báo nên trung tính; không cần trả danh sách toàn bộ field “bị ẩn” cho caller.

Tương tự, query dạng `include=contacts` hoặc `expand=paymentMethods` phải kiểm tra cả quyền trên **quan hệ và các trường của object được mở rộng**. Không cho phép một quyền xem summary tự động mở rộng sang dữ liệu chi tiết.

### 10.1. Filtering, sorting và searching cũng là bề mặt rò rỉ

Cấm trả `creditLimitMinor` trong response là chưa đủ nếu client được quyền:

```http
GET /v1/accounts?minCreditLimit=100000000
```

hoặc:

```http
GET /v1/accounts?sort=-riskFlag
```

Caller có thể suy ra giá trị/đặc điểm nhạy cảm qua **việc bản ghi có xuất hiện, thứ tự, số lượng kết quả hoặc thời gian phản hồi**, dù không nhận trực tiếp trường.

Vì vậy quyền truy cập field phải được cân nhắc cả ở **lọc, sắp xếp, nhóm, tìm kiếm, export, thống kê và aggregation**, không chỉ JSON response. API nên có danh sách filter/sort cho phép theo policy và tránh dựng câu SQL tùy ý từ tên cột do client cung cấp.

Một trường được dùng nội bộ để thực thi chính sách (ví dụ `riskFlag`) không có nghĩa client được phép tùy ý lọc hoặc quan sát theo trường đó.

## 11. Quyết định lỗi HTTP: 400, 403 và 404

Có ba nhóm lỗi cần phân biệt:

| Trường hợp | HTTP thường phù hợp | Cách xử lý |
|---|---|---|
| Trường không có trong request schema hoặc sai kiểu | `400 Bad Request` hoặc `422 Unprocessable Content` theo hợp đồng | Client sửa cấu trúc payload |
| Trường có trong schema nghiệp vụ nhưng caller không có quyền ghi | `403 Forbidden` hoặc lỗi đầu vào đã được chuẩn hóa để tránh lộ chi tiết | Client không tự thử lại cùng quyền |
| Caller không được phép biết tài nguyên tồn tại | `404 Not Found` có chủ đích theo visibility policy | Client không nên suy đoán tài nguyên ẩn |
| Quyền hợp lệ nhưng đối tượng đã khóa và không còn cho phép sửa | Có thể `409 Conflict` hoặc lỗi nghiệp vụ tương ứng | Client cần xử lý trạng thái mới |
| Thiếu hoặc sai thông tin xác thực | `401 Unauthorized` cùng challenge phù hợp | Client xác thực lại theo chính sách |

**Không dùng một mã duy nhất cho mọi lỗi**; client cần phân biệt “payload sai” với “không có quyền” và “tài nguyên không tồn tại”. Tuy nhiên, trong trường hợp bảo vệ sự tồn tại của đối tượng hoặc tên trường, **không nên tiết lộ khác biệt nhạy cảm** qua mã, message, thời gian phản hồi hay metadata.

Ví dụ lỗi cho endpoint có hợp đồng công khai cho biết `creditLimitMinor` không được chỉnh sửa tại đây:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/field-not-writable",
  "title": "Không được phép cập nhật trường",
  "status": 403,
  "detail": "Một trường trong yêu cầu không được phép thay đổi.",
  "requestId": "req_4F2"
}
```

`application/problem+json` dựa trên Problem Details (RFC 9457); `requestId` là extension tùy API. Nếu chính sách cho phép, API có thể kèm con trỏ tới field sai để client sửa; với field nhạy cảm chưa được công bố, tránh nêu tên field hoặc thông tin nội bộ.

Trong các API có nhiều nhóm caller, công bố hành vi lỗi **theo endpoint và mức được phép tiết lộ**, không chỉ theo cách validator tình cờ trả exception.

## 12. Bảo vệ quyền riêng tư trong cache, log, export và tích hợp

### 12.1. Cache và CDN

Hai người cùng gọi `GET /v1/accounts/acc_204` nhưng có quyền đọc field khác nhau. Nếu shared cache dùng chung kết quả mà không phân biệt đúng danh tính/quyền, phản hồi chứa email dành cho người có quyền có thể bị phục vụ cho người không có quyền.

Một chính sách bảo thủ cho dữ liệu tài khoản riêng tư:

```http
Cache-Control: private, no-store
```

Nếu cần caching, phải thiết kế cache key và kiểm tra quyền phù hợp, hiểu đầy đủ hành vi shared cache, `Authorization` và các header liên quan. **`Vary: Authorization` không phải biện pháp thay thế việc kiểm soát cache và phân quyền**, và việc quyền thay đổi làm vấn đề invalidation phức tạp hơn. Đối với dữ liệu nhạy cảm, `no-store` thường là lựa chọn đơn giản hơn.

### 12.2. Log, trace, analytics và xuất dữ liệu

Một response không chứa email vẫn không an toàn nếu request/response body thô, bản ghi ORM hoặc kết quả SQL đầy đủ được ghi vào log/trace. Phải đảm bảo:

- Log chỉ ghi thông tin cần thiết, chẳng hạn `requestId`, operation, principal đã xác minh và quyết định allow/deny theo chính sách.
- Không ghi token, mật khẩu, giá trị bí mật, hay toàn bộ bản ghi chứa trường cấm.
- Quyền xem log, dữ liệu hỗ trợ và export cũng phải được kiểm soát.
- Khi có lý do nghiệp vụ ghi audit giá trị trước/sau cho trường quan trọng, áp chính sách bảo vệ dữ liệu audit riêng, hạn chế người xem và vòng đời lưu trữ.
- Các API export, báo cáo và webhook **không được tự động dùng schema nội bộ** để xuất thêm field mà GET thông thường đã cấm.

### 12.3. Lỗi phụ thuộc nhiều hệ thống

Nếu API A gọi dịch vụ B để lấy thông tin khách hàng, A chỉ nên yêu cầu/truyền những trường cần cho mục đích đã xác định. Đừng giả định rằng dịch vụ B đã phân quyền thì A có thể chuyển tiếp toàn bộ dữ liệu đến client cuối; danh tính service-to-service và danh tính người dùng cuối có thể có quyền khác nhau.

Khi fan-out sang dịch vụ khác, phải truyền ngữ cảnh ủy quyền tin cậy hoặc áp lại policy tại lớp trả kết quả. **Danh tính kỹ thuật của service** thường có quyền rộng để vận hành, nhưng không được biến quyền đó thành quyền quan sát của người dùng cuối.

## 13. Hiệu năng và tính nhất quán của kiểm soát trường

Field-level authorization có thể thêm chi phí tính policy, nhưng cần thiết kế để chi phí có thể dự đoán:

- Gom quyết định quyền cho các field thường dùng của một representation, tránh gọi dịch vụ policy riêng cho từng thuộc tính khi không cần.
- Ưu tiên **policy quyết định một lần dựa trên ngữ cảnh đã xác thực**, sau đó áp vào projection và serializer.
- Không cache quyết định quyền lâu hơn độ tin cậy của vai trò, quan hệ sở hữu, trạng thái hoặc case hỗ trợ.
- Chỉ lấy metadata cần để quyết định quyền; dùng index phù hợp cho tenant và quan hệ truy cập.
- Với endpoint danh sách, tránh lỗi N+1 khi kiểm tra quyền từng bản ghi; có thể áp filter quyền trong query và kết hợp projection theo field.

Các quyết định này phải đúng trong **trạng thái thay đổi**. Nếu quyền hỗ trợ vừa bị thu hồi, request mới không được đọc lại dữ liệu chỉ vì cache policy chưa hết hạn. Với cập nhật, kiểm tra permission và ghi dữ liệu nên nằm trong quy trình transaction/kiểm soát đồng thời phù hợp để hạn chế **TOCTOU**: quyền hoặc trạng thái thay đổi giữa lúc kiểm tra và lúc ghi.

Một request GET có thể nhận dữ liệu vào đúng thời điểm quyền còn hiệu lực, nhưng đó không đồng nghĩa quyền tiếp tục hợp lệ trong lần PATCH vài phút sau. Mỗi operation phải kiểm tra tại thời điểm thực hiện.

## 14. Kiểm thử quyền theo trường: ma trận cần có

Kiểm thử **đủ role nhưng sai đối tượng**, **đúng đối tượng nhưng sai field** và **cập nhật lồng nhau** sẽ phát hiện nhiều lỗi mà một test “admin đọc được tài khoản” không phát hiện.

| Ca | Principal / đầu vào | Kết quả mong đợi |
|---|---|---|
| Chủ tài khoản đọc hồ sơ | Owner tenant A gọi `GET /v1/me/profile` | Có tên, email, điện thoại; không có field nội bộ |
| Hỗ trợ đọc summary có case | Support được phân công case thuộc tenant A | Có field summary/case được phép; không có email/hạn mức |
| Hỗ trợ không có case | Support gọi case không được phân công | Từ chối tài nguyên; không tiết lộ field |
| Khác tenant | Caller tenant B gọi `acc_204` của A | Không thể đọc, lọc, cập nhật hoặc suy ra thông tin cấm |
| Chủ tài khoản sửa tên | `PATCH` với `displayName` hợp lệ | Thành công theo policy và validation |
| Cố sửa hạn mức | `PATCH` thêm `creditLimitMinor` | Từ chối, không sửa bất kỳ field nào nếu policy atomic |
| Cố sửa tenant/role | Body chứa `tenantId` hoặc `role` | Từ chối; không có mass assignment |
| Cố sửa field lồng | Body chứa `preferences.security.allowExternalExport` | Kiểm tra path sâu, không cấp quyền từ object cha |
| JSON Patch `move` | `from` đọc field bị cấm | Từ chối dù path đích là field ghi được |
| Merge Patch xóa | Gửi `null` cho field cấm | Không thể xóa field chỉ bằng null |
| Field selector | Support yêu cầu `fields=contactEmail` | Theo chính sách strict/intersect; không trả email |
| Filter/sort bí mật | Caller không có quyền lọc theo `riskFlag` | Từ chối/giới hạn; không rò rỉ qua số kết quả |
| Response serializer | Model nội bộ chứa `passwordHash` | Không bao giờ có trong JSON, log hoặc export |
| Cache phân quyền | Owner rồi support gọi cùng URI | Không phát tán response có field owner cho support |
| Quyền bị thu hồi | Thu hồi case/role rồi gọi lại | Quyết định phản ánh quyền mới theo hợp đồng |
| Update đồng thời | Field update cùng lúc thay đổi trạng thái/quyền | Không vượt policy và tránh lost update |
| Job/export/webhook | Kênh ngoài đọc cùng tài khoản | Áp tập field và mục đích công bố phù hợp |
| Client cũ | Response thêm field tùy chọn mới | Đánh giá client có bỏ qua field lạ và quyền vẫn đúng |

Cần kiểm thử cả khi request hợp schema nhưng **không hợp quyền**. Đồng thời chạy test kiểm tra response có **không** xuất hiện những khóa cấm, vì một lỗi serializer có thể không làm endpoint trả mã HTTP khác.

### 14.1. Kiểm thử bất biến của mô hình quyền

Một số bất biến có thể kiểm tra tự động:

- Thêm một thuộc tính vào model DB **không tự động** khiến nó xuất hiện trong API response.
- Thêm một thuộc tính vào JSON request **không tự động** khiến backend ghi nó.
- Không principal nào nhận `passwordHash` qua API công khai.
- Mọi truy vấn/ghi theo `accountId` đều ràng buộc phạm vi tenant/quyền phù hợp.
- Thu hồi quyền đọc không làm khả dụng lại dữ liệu qua một endpoint danh sách, export hoặc cache.
- Vai trò cao hơn ở một nghiệp vụ **không tự động** có toàn quyền trên tất cả field của nghiệp vụ khác.

Những bất biến này đặc biệt có giá trị khi thêm field mới hoặc thay đổi ORM/serializer, vì chúng phát hiện lỗi lan truyền dữ liệu do cập nhật mã nguồn tưởng như không liên quan.

## 15. Thay đổi field và khả năng tương thích của API

Các thay đổi về quyền có thể ảnh hưởng client ngay cả khi kiểu dữ liệu không đổi:

| Thay đổi | Ảnh hưởng |
|---|---|
| Bắt đầu ẩn `contactEmail` với một nhóm caller | Client nhóm đó có thể đang phụ thuộc field trước đây luôn xuất hiện |
| Bỏ quyền ghi trực tiếp `creditLimitMinor` | Request cũ trở thành lỗi; cần chuyển sang workflow được cấp phép |
| Thêm field nhạy cảm vào DB | Nếu serializer trả toàn entity, API có thể rò rỉ field mới |
| Thêm field tùy chọn vào response | Có thể ảnh hưởng client kiểm tra schema đóng; vẫn phải xét quyền đọc |
| Đổi quy tắc `null` trong PATCH | Có thể làm dữ liệu bị xóa hoặc giữ sai |
| Thay đổi vai trò/điều kiện ABAC | Cần đánh giá cả trường hợp cho phép và từ chối trên từng field |
| Đổi response thành phần theo role | SDK cần biểu diễn field tùy chọn/biến thể đúng, không giả định luôn có |
| Đổi chính sách cache | Có thể lộ dữ liệu hoặc tạo dữ liệu cũ sau thu hồi quyền nếu không kiểm soát |

Khi giảm quyền xem hoặc ghi một field vì yêu cầu bảo mật, cần ưu tiên bảo vệ dữ liệu, đồng thời cung cấp hướng di chuyển hợp lệ cho client nếu có thể. Thay đổi quyền là một phần của **hợp đồng nghiệp vụ và quyền riêng tư**, không chỉ sửa code kiểm tra role.

Đối với SDK, nên biểu diễn các field phụ thuộc quyền là **tùy chọn trong response công khai** hoặc sử dụng các endpoint/response schema chuyên biệt. Tránh khẳng định trong OpenAPI rằng một field “required cho mọi caller” khi server có thể hợp lệ loại bỏ nó vì policy.

## 16. Tình huống thực hành: quyền xem và sửa hồ sơ khách hàng

Một API mới nhận yêu cầu:

> “Nhân viên hỗ trợ cần xác nhận khách hàng đang hoạt động và ghi chú tiến trình xử lý. Chủ tài khoản cần tự sửa tên và số điện thoại. Nhân viên tài chính được xem hạn mức tín dụng. Không ai được nhận password hash.”

Bài toán thiết kế gồm bốn bước:

1. **Phân loại dữ liệu:** `displayName` và `status` thuộc summary; `contactEmail`/`phone` là dữ liệu liên hệ; `creditLimitMinor` thuộc tài chính; `internalNote` thuộc case; `passwordHash` chỉ dùng nội bộ.
2. **Xác định scope theo principal/resource:** cùng tenant, ownership, case assignment, finance permission và trạng thái bản ghi.
3. **Tách operation:** `GET /v1/me/profile`, `PATCH /v1/me/profile`, `GET /v1/support/cases/{id}/account-summary`, endpoint finance riêng và luồng thay đổi email có xác minh.
4. **Kiểm thử cả chiều đọc và ghi:** trường nhạy cảm không xuất hiện trái phép; request sửa field đặc quyền không có tác dụng; quyền ở mọi endpoint và cache nhất quán.

Giả sử một nhân viên hỗ trợ thêm query `fields=creditLimitMinor` vào endpoint account-summary. Kết quả đúng là **không công bố hạn mức**; API có thể từ chối truy vấn bằng lỗi trung tính hoặc chỉ trả phần giao với field được phép tùy hợp đồng. Việc backend có sẵn giá trị đó trong DB không làm phát sinh quyền xem.

Giả sử chủ tài khoản gửi `PATCH /v1/me/profile` kèm `{"displayName":"Tên mới","riskFlag":"clear"}`. Chính sách nên **từ chối request** theo hợp đồng và không cho `riskFlag` thay đổi. Nếu chủ tài khoản muốn đề nghị gỡ cờ rủi ro, API phải có workflow xin xét duyệt riêng, có audit và người có thẩm quyền quyết định.

## 17. Checklist thiết kế kiểm soát trường

- [ ] Kiểm tra quyền truy cập tài nguyên/tenant trước khi quyết định quyền trên field.
- [ ] Có bảng hoặc policy rõ cho từng trường: ai được đọc, ai được ghi, ở operation/ngữ cảnh nào.
- [ ] Không dùng `readOnly`/`writeOnly` trong OpenAPI như biện pháp bảo mật duy nhất.
- [ ] Mọi response được xây qua DTO/projection có allowlist, không serialize toàn bộ entity nội bộ.
- [ ] Những field bí mật (hash, token, internal flags) không được công bố qua API ngoài ý muốn.
- [ ] Mọi request ghi được validate theo schema và field path, kể cả trường lồng nhau và array.
- [ ] Không có mass assignment; dữ liệu client không thể tự gán role, tenant hay field server-managed.
- [ ] PATCH xử lý đúng missing/null/replace/remove và quyền của mọi path liên quan.
- [ ] Field selector, include, expand, search, filter, sort, aggregate và export đều áp chính sách tương ứng.
- [ ] HTTP status và thông báo lỗi phân biệt lỗi cấu trúc với lỗi quyền mà không tiết lộ chi tiết cần ẩn.
- [ ] Cache, log, trace, webhook và tích hợp downstream không làm lộ field cấm.
- [ ] Chính sách thay đổi theo trạng thái/quyền được kiểm tra lại tại thời điểm thao tác, có kiểm soát đồng thời khi cần.
- [ ] Có kiểm thử âm tính theo role, tenant, object, field, nested path và các kênh phụ.
- [ ] Thay đổi quyền xem/ghi được đánh giá như thay đổi hợp đồng, có kế hoạch tương thích SDK nếu cần.

**Đọc được bản ghi không đồng nghĩa đọc được mọi thuộc tính; sửa được bản ghi không đồng nghĩa sửa được mọi trường.** Khi API kiểm soát cả **tài nguyên**, **trường**, **hành động** và **ngữ cảnh**, dữ liệu riêng tư được công bố theo đúng nhu cầu, các trường đặc quyền được bảo vệ khỏi cập nhật trái phép, và client hiểu được hành vi nhất quán qua mỗi hợp đồng request/response.

### Tài liệu tham khảo

- **OWASP API Security Top 10 (2023) — API3: Broken Object Property Level Authorization**: https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/
- **OWASP API Security Top 10 (2023) — API1: Broken Object Level Authorization**: https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/
- **OWASP Authorization Cheat Sheet** (least privilege, deny by default, kiểm tra quyền ở mỗi request): https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **OpenAPI Specification 3.1** (Schema Object, readOnly và writeOnly): https://spec.openapis.org/oas/v3.1.1.html
- **RFC 7396 — JSON Merge Patch**: https://www.rfc-editor.org/rfc/rfc7396
- **RFC 6902 — JSON Patch**: https://www.rfc-editor.org/rfc/rfc6902
- **RFC 9110 — HTTP Semantics** (401, 403, 404 và điều kiện HTTP): https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**: https://www.rfc-editor.org/rfc/rfc9457
