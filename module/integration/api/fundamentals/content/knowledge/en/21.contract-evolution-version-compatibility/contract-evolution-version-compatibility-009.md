# Thiết kế mở rộng có kiểm soát và kỳ vọng xử lý trường chưa biết

## 1. Một trường mới có thể khiến client cũ ngừng hoạt động

Một API quản lý đơn hàng ban đầu trả:

```http
GET /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_401",
  "status": "READY",
  "totalAmountMinor": 250000,
  "currency": "VND"
}
```

Sau vài tháng, nhóm phát triển cần thêm thời gian đóng gói dự kiến:

```json
{
  "id": "ord_401",
  "status": "READY",
  "totalAmountMinor": 250000,
  "currency": "VND",
  "estimatedPackingAt": "2026-11-27T11:30:00Z"
}
```

Một client cũ chỉ cần `id` và `status` nhưng có JSON deserializer cấu hình **bắt lỗi mọi thuộc tính không nhận diện**, nên request bắt đầu thất bại ngay khi API có thêm field. Trong khi đó, một consumer khác bỏ qua thuộc tính mới và tiếp tục hoạt động bình thường.

Ở chiều ngược lại, client mới gửi:

```http
PATCH /v1/orders/ord_401 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v5"

{
  "shippingPriority": "EXPRESS"
}
```

Nếu server cũ **không biết** `shippingPriority` nhưng âm thầm trả thành công và bỏ qua field, client có thể hiểu sai rằng đơn đã được ưu tiên vận chuyển. Khi hệ thống dùng field mới cho định tuyến kho, lỗi trở thành sai lệch nghiệp vụ.

**Bài học cốt lõi: khả năng chịu trường chưa biết không thể áp một quy tắc giống nhau cho mọi chiều dữ liệu.** Việc mở rộng cần được thiết kế có chủ đích, với vùng có thể mở và vùng phải khép kín, xử lý lỗi rõ ràng, và chính sách tương thích ở từng loại hợp đồng.

Bài thuộc chương **Tiến hóa hợp đồng, phiên bản và khả năng tương thích** của module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu module là xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản và khả năng tương thích, đồng thời cân nhắc bảo mật, độ tin cậy, hiệu năng và yêu cầu tích hợp.

Sau bài học, bạn có thể:

1. Phân biệt **trường chưa biết**, **trường không bắt buộc**, **giá trị enum mới** và **loại sự kiện mới**.
2. Chọn cách xử lý hợp lý cho **response client nhận**, **request server nhận**, **PATCH**, **event/webhook** và **extension bag**.
3. Biểu diễn chính sách mở/đóng trong OpenAPI 3.1 và JSON Schema với `additionalProperties`, `patternProperties` và `unevaluatedProperties`.
4. Giảm nguy cơ **silent data loss, mass assignment, dữ liệu không được cấp quyền** và thay đổi hợp đồng làm hỏng client.
5. Thiết kế quy trình rollout có thử nghiệm khả năng tương thích, telemetry và phương án rollback.

## 2. “Trường chưa biết” không chỉ có một dạng

Một thuộc tính được xem là *unknown* khi bộ xử lý ở phiên bản hiện tại **không có quy tắc hợp đồng để nhận diện và xử lý thuộc tính đó**.

Các trường hợp thường gặp:

| Trường hợp | Ví dụ | Điều cần quyết định |
|---|---|---|
| Thuộc tính mới trong **response** | `estimatedPackingAt` được thêm vào object order | Client cũ có tiếp tục đọc các trường đã biết không? |
| Thuộc tính mới trong **request** | `shippingPriority` gửi tới server cũ | Server từ chối hay bỏ qua? Client nhận biết thế nào? |
| Thuộc tính mới trong **nested object** | `warehouse.zoneName` | Có cho mở rộng bên trong object con không? |
| Key tự do trong **metadata map** | `metadata.campaignCode` | Key/value hợp lệ, giới hạn dung lượng và quyền gì? |
| **Giá trị enum mới** | `status: "AWAITING_PICKUP"` | Client cũ có fallback an toàn không? |
| **Variant/event type mới** | `type: "shipment.rescheduled"` | Consumer cũ có thể bỏ qua hay phải dừng? |
| Trường mới trên **error response** | `retryableAfter` trong Problem Details | SDK cũ còn hiểu `type`/`status` không? |
| Trường lạ do **sai chính tả** | `shipingPriority` | Có phát hiện lỗi thay vì trả thành công giả không? |
| Trường lạ **nhạy cảm** | `isAdmin`, `creditLimit` | Chống mass assignment và vượt quyền thế nào? |

Đừng đánh đồng:

- **Unknown**: hệ thống **không nhận diện tên hoặc ngữ nghĩa** tại phiên bản đó.
- **Optional**: schema **biết field**, nhưng không bắt buộc xuất hiện.
- **Nullable**: schema cho phép giá trị `null` trong phạm vi cụ thể.
- **Deprecated**: schema vẫn **biết field** nhưng định hướng ngừng sử dụng.
- **Reserved**: tên đã được giữ cho mục đích đặc biệt; không được dùng tự do.
- **Extension point**: vùng được thiết kế để nhận key/value mở rộng theo giới hạn có công bố.

Một field **optional** không tự động là “không quan trọng”; khi được gửi, nó có thể tác động nghiêm trọng đến nghiệp vụ. Ngược lại, một field **unknown** có thể vô hại khi client chỉ hiển thị danh sách, nhưng nguy hiểm khi dùng làm lệnh ghi.

## 3. Hợp đồng phải phân biệt phía producer và consumer

Trong một API JSON, hai chiều có trách nhiệm khác nhau:

```mermaid
flowchart LR
    A[Client tạo request] --> B[Server nhận và validate request]
    B --> C[Server tạo response]
    C --> D[Client đọc và xử lý response]
    D --> E[Hành vi ứng dụng]
```

### 3.1. Server nhận request

Server sở hữu **ngữ nghĩa thao tác** và chịu trách nhiệm bảo đảm dữ liệu đầu vào được hiểu đúng. Nếu không hiểu field mới nhưng vẫn trả `200` hoặc `201` như đã áp dụng, consumer có thể bị đánh lừa.

**Chính sách khởi đầu thường hợp lý:** từ chối unknown fields trong **command/request schema có tác động nghiệp vụ**, ngoại trừ extension points được khai báo.

### 3.2. Client đọc response

Client thường chỉ cần một phần dữ liệu để hiển thị hoặc quyết định. Nếu server thêm field **không làm thay đổi ý nghĩa trường cũ**, client có thể bỏ qua trường mới và tiếp tục hoạt động.

**Chính sách khởi đầu thường hợp lý:** client không lỗi chỉ vì response có thuộc tính mới ngoài những thuộc tính nó dùng, nhưng vẫn validate những trường và kiểu **cần cho hành vi đúng**.

### 3.3. Phân biệt “không hiểu” với “không có quyền”

Một consumer cũ có thể bỏ qua `estimatedPackingAt` khi đọc đơn. Nhưng server không được bỏ qua field `isAdmin` trong request với lý do “không cần biết” rồi vô tình để data mapper ghi nó vào database.

**Tolerant reader không đồng nghĩa permissive writer**.

## 4. Ma trận chiều dữ liệu: bỏ qua, từ chối hay bảo toàn?

| Ngữ cảnh | Mặc định nên cân nhắc | Vì sao |
|---|---|---|
| Client đọc response **bổ sung field độc lập** | Bỏ qua field không dùng | Hỗ trợ phiên bản server mới hơn |
| Client gặp field cũ **đổi type/meaning** | Phát hiện lỗi/không sử dụng sai | Không còn là mở rộng vô hại |
| Server nhận request **create/update command** | Từ chối field chưa khai báo | Tránh typo, silent drop và mass assignment |
| Server nhận object `metadata` **được khai mở** | Nhận trong allowlist/schema/quotas | Hỗ trợ tùy biến có kiểm soát |
| PATCH với field chưa biết | Từ chối theo hợp đồng | Tránh báo thành công nhưng không thực hiện thay đổi |
| Consumer đọc **unknown enum** | Fallback an toàn hoặc báo trạng thái không hỗ trợ | Giá trị mới có thể thay đổi hành vi cần xử lý |
| Consumer nhận **event type mới** | Lọc/đưa vào luồng xử lý không hỗ trợ theo policy | Không chạy handler nhầm event |
| Proxy trung gian chuyển tiếp payload | Giữ nguyên dữ liệu nếu contract yêu cầu và an toàn | Tránh xóa field khi đi qua phiên bản cũ |
| Security-sensitive object | Strict parse/authorize | Không coi dữ liệu lạ là vô hại |
| Error envelope có extension fields | Đọc những trường chuẩn, bỏ qua extension không cần | Tương thích với thông tin lỗi mới |

Đây là **mẫu quyết định**, không phải mệnh lệnh toàn ngành. Nếu một API công bố “server bỏ qua unknown fields trong create requests” vì lý do tương thích đặc thù, nó phải nêu rõ hiệu ứng và có cách để client xác định field nào thật sự được áp dụng. Không nên biến lựa chọn rủi ro đó thành mặc định.

## 5. Khi nào thêm field trong response có thể tương thích?

Một thay đổi thường được coi là **mở rộng bổ sung (additive)** khi:

- Field được thêm vào object response; những field cũ giữ **tên, type, ý nghĩa, đơn vị và điều kiện xuất hiện**.
- Giá trị field mới không khiến client buộc thực hiện một bước nghiệp vụ khác mà nó chưa biết.
- Các trường mới không tiết lộ dữ liệu mà caller cũ không có quyền đọc.
- Serialization, discriminator và validation phía client không bị thiết kế quá nghiêm với field mở.
- Các ràng buộc về kích thước, timeout, cache và hiệu năng vẫn trong giới hạn.
- Documentation/schema được cập nhật và consumer được kiểm thử trên response mới.

Ví dụ:

```json
{
  "id": "ord_401",
  "status": "READY",
  "totalAmountMinor": 250000,
  "currency": "VND",
  "estimatedPackingAt": "2026-11-27T11:30:00Z"
}
```

Một UI chỉ render order ID, status và amount có thể tiếp tục hoạt động nếu nó chọn trường đã biết.

### Nhưng “thêm field” không luôn an toàn

| Thay đổi | Vì sao có thể breaking? |
|---|---|
| Thêm `shippingAddress` vào response public | Rò PII, dù không làm hỏng parser |
| Thêm field rất lớn vào mọi list item | Tăng bytes, latency, chi phí/cache |
| Thêm field mới trùng từ khóa/constructor option của SDK | Code generation hoặc reflection có thể xung đột |
| Bổ sung discriminator khiến parser chọn variant khác | Đổi cách hiểu object, không chỉ thêm metadata |
| Thêm một trường khiến response không còn khớp `additionalProperties: false` của client | Client strict sẽ reject |
| Thêm enum value vào field hiện có | Có thể làm cạn nhánh switch hoặc khiến quyết định sai |

**Backward compatibility là tính chất của cả producer, consumer và kỳ vọng nghiệp vụ**, không chỉ so hai file JSON Schema.

## 6. Unknown response fields: “đọc phần mình hiểu” nhưng không bỏ kiểm tra quan trọng

Một client TypeScript có thể chủ động ánh xạ những field cần cho UI:

```typescript
type OrderSummary = {
  id: string;
  status: string;
  totalAmountMinor: number;
  currency: string;
};

function readOrderSummary(raw: unknown): OrderSummary {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Invalid order response");
  }

  const v = raw as Record<string, unknown>;
  if (
    typeof v.id !== "string" ||
    typeof v.status !== "string" ||
    !Number.isSafeInteger(v.totalAmountMinor) ||
    typeof v.currency !== "string"
  ) {
    throw new Error("Missing or invalid required order fields");
  }

  return {
    id: v.id,
    status: v.status,
    totalAmountMinor: v.totalAmountMinor as number,
    currency: v.currency
    // Các field khác được bỏ qua, không làm hỏng đường đọc này.
  };
}
```

Ví dụ này chỉ minh họa **tolerant projection**. Một ứng dụng thực tế còn cần validate enum, đơn vị tiền, phạm vi số, authz/tenant, schema version và nguồn dữ liệu, tùy tác vụ. `typeof number` hoặc `Number.isSafeInteger` không tự chứng minh số tiền nằm trong khoảng hợp lệ.

### Tư duy đúng

- **Chặt với những điều mình dùng:** field bắt buộc phải có và đúng type/ngữ nghĩa.
- **Không phụ thuộc điều mình không dùng:** unknown fields độc lập không cần làm UI hỏng.
- **Không tự biến unknown thành default nguy hiểm:** ví dụ không coi trạng thái vận chuyển không hiểu là `DELIVERED`.
- **Không xây object cấp quyền từ dữ liệu tự khai:** field từ response chưa xác minh không phải nguồn quyền của backend.
- **Có chiến lược fallback:** hiển thị `Trạng thái chưa được hỗ trợ` nếu không hiểu enum.
- **Có telemetry có kiểm soát:** biết khi nào client cũ gặp các dạng chưa hiểu để lên kế hoạch nâng cấp.

Một thư viện JSON parser có cấu hình `ignoreUnknownProperties` có thể giúp xử lý response, nhưng chỉ là **một phần của hợp đồng**; nó không tự xử lý enum values, union variants hay logic nghiệp vụ.

## 7. Server nhận unknown request fields: silent drop là lỗi dễ bỏ qua

Client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "customerId": "cust_17",
  "deliveryMethod": "HOME",
  "shippingPrority": "EXPRESS"
}
```

Tên `shippingPrority` thiếu chữ `i` so với `shippingPriority`. Nếu server âm thầm bỏ qua unknown key rồi tạo đơn, client có thể tin đã yêu cầu chuyển phát nhanh trong khi đơn thực tế vẫn dùng mức giao hàng tiêu chuẩn.

Một contract nghiêm đối với create command có thể trả:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/unknown-field",
  "title": "Unknown request field",
  "status": 400,
  "code": "UNKNOWN_FIELD",
  "invalidParams": [
    {"name": "/shippingPrority", "reason": "Field is not supported"}
  ]
}
```

`code` và `invalidParams` ở đây là **extension members do API định nghĩa** theo RFC 9457, không phải những trường bắt buộc của mọi Problem Details response.

### 7.1. Nên 400 hay 422?

- `400 Bad Request` có thể dùng khi request không hợp lệ so với input contract.
- `422 Unprocessable Content` có thể dùng khi request content có cú pháp hiểu được nhưng không thể xử lý theo các chỉ dẫn/ngữ nghĩa được yêu cầu.
- Một API có thể chọn `400` cho unknown field và `422` cho business validation; API khác chọn `422` cho cả hai.

**HTTP không quy định status chuyên biệt duy nhất cho unknown JSON field**. Quan trọng là công bố chính sách, code ổn định và đường dẫn tới trường lỗi, thay vì tạo response có vẻ thành công.

### 7.2. Lỗi không nên tiết lộ nội dung nhạy cảm

Khi report unknown key, tránh echo cả giá trị nếu nó chứa token, mật khẩu, dữ liệu thanh toán hoặc thông tin không cần thiết. Có thể trả JSON Pointer chỉ tới tên/path đã được kiểm soát, kèm error code.

### 7.3. Nếu backward compatibility yêu cầu bỏ qua

Một số API đã công bố từ đầu rằng unknown fields trong một vùng input nhất định **được bỏ qua**. Không thể đột ngột chuyển sang reject mà không đánh giá breaking changes. Trong trường hợp đó, có thể cần API version mới, cảnh báo/telemetry hoặc schema được thỏa thuận để cải thiện tính an toàn. Tuy nhiên, không được để trường đã được dùng cho bảo mật hoặc nghiệp vụ quan trọng bị bỏ qua tùy tiện.

## 8. Mass assignment: “linh hoạt” không được phép thành “ghi được mọi field”

Một client gửi:

```json
{
  "displayName": "Nguyễn A",
  "isAdmin": true,
  "creditLimitMinor": 999999999
}
```

Nếu backend lấy mọi key từ request rồi ghi thẳng vào ORM entity, người gửi có thể thay thuộc tính **không được phép cập nhật**, dù schema UI không hiển thị chúng.

Phòng vệ cần:

- **Allowlist trường có thể ghi** theo endpoint, role và ngữ cảnh.
- Map input DTO sang business command rõ ràng, không auto-bind mọi thuộc tính.
- Kiểm tra quyền **object-level và field-level** độc lập với khả năng parse.
- Dùng schema validation để reject unknown fields ngoài extension points.
- Không để `metadata`/`extensions` là đường vòng ghi vào các field nội bộ.
- Ghi audit cho update nhạy cảm và theo dõi attempts trái phép mà không lộ raw PII.

```text
Không an toàn:
  entity.assign(request.body)
  entity.save()

Hợp đồng có kiểm soát:
  validated = validateCreateProfileRequest(request.body)
  profile.displayName = validated.displayName
  // Những field nội bộ không được bind từ request.
  save(profile)
```

**Một server “tolerant” có thể vẫn hoàn toàn an toàn nếu bỏ qua unknown field** khi nó map rất nghiêm sang allowlisted DTO; tuy nhiên, silent drop có thể làm sai kỳ vọng client. Vì vậy cần xét cả **an ninh** và **tính đúng đắn của hợp đồng**, không chỉ một phía.

## 9. JSON Schema: object mặc định có thể mở hơn bạn tưởng

Trong JSON Schema, một object có `properties` **không tự động cấm** những property khác. Nếu không ràng buộc thêm, unknown properties có thể được cho phép.

Ví dụ schema:

```json
{
  "type": "object",
  "required": ["id", "status"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string"}
  }
}
```

Một JSON instance có:

```json
{
  "id": "ord_401",
  "status": "READY",
  "estimatedPackingAt": "2026-11-27T11:30:00Z"
}
```

vẫn có thể **hợp lệ** với schema này vì chưa cấm `additionalProperties`. Nhưng **schema hợp lệ không bắt buộc code runtime đã biết field**; client hoặc deserializer có thể tự áp strict mode.

### 9.1. additionalProperties: false — đóng object

```json
{
  "type": "object",
  "required": ["id", "status"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string"}
  },
  "additionalProperties": false
}
```

Định nghĩa này từ chối `estimatedPackingAt` nếu nó chưa được khai báo trong schema tương ứng. Phù hợp cho **request commands cần ranh giới input chặt**, nhưng có thể cản trở response additive evolution nếu client cũ dùng schema này để validate mọi response.

### 9.2. additionalProperties với schema — mở có giới hạn

```json
{
  "type": "object",
  "required": ["id", "status"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string"}
  },
  "additionalProperties": {"type": "string"}
}
```

Schema này cho phép additional properties có **giá trị kiểu string**, không phải mọi kiểu dữ liệu. Tuy nhiên, nó cũng có thể cho phép một key nghiệp vụ chưa biết nằm cạnh `id` và `status`, nên hãy cân nhắc chỉ mở rộng trong **object con chuyên biệt** thay vì mở toàn bộ root.

### 9.3. additionalProperties thuộc vị trí schema

Một nested object có thể **mở** dù root **đóng**, và ngược lại. Trách nhiệm phải được đặt tại đúng object boundary, không áp giả định “đóng root thì mọi object con cũng đóng”.

## 10. Tạo extension point rõ ràng thay vì mở toàn bộ root

Một thiết kế có kiểm soát:

```json
{
  "orderId": "ord_401",
  "deliveryMethod": "HOME",
  "extensions": {
    "partner.campaignCode": "CAMPAIGN_17",
    "partner.salesChannel": "MOBILE"
  }
}
```

Trong đó:

- `orderId` và `deliveryMethod` là field nghiệp vụ được định nghĩa chặt.
- `extensions` là vùng được phép mở theo chính sách.
- Keys có namespace rõ để tránh va chạm.
- Values chỉ có kiểu đã được cho phép, giới hạn độ dài và kích thước.
- Hệ thống vẫn kiểm soát quyền, logging, retention và ngữ nghĩa dữ liệu.

Một schema JSON Schema Draft 2020-12 minh họa:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderId", "deliveryMethod"],
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 1
    },
    "deliveryMethod": {
      "type": "string",
      "enum": ["HOME", "PICKUP"]
    },
    "extensions": {
      "type": "object",
      "maxProperties": 10,
      "propertyNames": {
        "type": "string",
        "pattern": "^[a-z][a-z0-9-]*\\.[A-Za-z][A-Za-z0-9]{0,39}$",
        "maxLength": 80
      },
      "additionalProperties": {
        "type": "string",
        "maxLength": 256
      }
    }
  },
  "additionalProperties": false
}
```

**Đây là schema ví dụ**, pattern có chủ đích giới hạn phần namespace và tên key; nó không phải chuẩn đặt tên extension dùng chung cho mọi API. `maxProperties` giới hạn số key trong extensions, `additionalProperties` giới hạn kiểu và độ dài value, còn `propertyNames` giới hạn **tên key**.

### Cần nói rõ chính sách extension

- Namespace nào được cấp cho đối tác nào?
- Có cho một đối tác ghi đè key của đối tác khác không?
- Những key nào bị cấm (`role`, `isAdmin`, `authorization`)?
- Extension có được **lưu bền** và trả lại nguyên khi GET không?
- Có bị xóa trong update/replace hoặc khi bản ghi đổi chủ không?
- Search/filter/sort theo extension có được hỗ trợ không?
- Có được dùng extension làm quyết định nghiệp vụ/định tuyến/kiểm soát quyền không?
- Có cần audit/consent/retention với giá trị chứa PII không?
- Phiên bản nào của extension schema được dùng khi consumer thay đổi?

**Mặc định an toàn:** extension là metadata **không có hiệu lực đối với authorization, charge, shipment routing hoặc những quyết định nghiệp vụ trọng yếu** cho đến khi nó được chuẩn hóa và validator/consumer được xác nhận hỗ trợ.

## 11. patternProperties, propertyNames và giới hạn giá trị động

Một API tích hợp đôi khi cần map tùy biến như:

```json
{
  "labels": {
    "team:warehouse": "south",
    "team:priority": "normal"
  }
}
```

`patternProperties` có thể ràng buộc các property có tên khớp một regex:

```json
{
  "type": "object",
  "patternProperties": {
    "^team:[a-z][a-z0-9-]*$": {
      "type": "string",
      "maxLength": 60
    }
  },
  "additionalProperties": false,
  "maxProperties": 20
}
```

Những key có dạng `team:warehouse` hoặc `team:priority` hợp lệ; key ngoài pattern bị từ chối. Trong JSON Schema, regex trong `patternProperties` không tự được neo đầu/cuối nếu không viết `^`/`$`; nên chủ động neo pattern theo thiết kế.

### 11.1. Giới hạn map tránh lạm dụng

Một extension bag nhận mọi key, mọi value và số phần tử không giới hạn có thể gây:

- Memory/storage exhaustion.
- Index hoặc query cardinality bùng nổ.
- Tên field va chạm với field chuẩn ở các hệ thống khác nhau.
- Ghi log PII hoặc dữ liệu nhạy cảm vào hệ thống telemetry.
- Mất khả năng đảm bảo tương thích khi một client dùng metadata làm lệnh nghiệp vụ.

Hãy giới hạn **số key, bytes tổng, độ sâu, loại giá trị và chính sách truy vấn**, không chỉ validation một value đơn lẻ.

## 12. additionalProperties và allOf: cẩn thận khi kết hợp schema

Một hiểu nhầm thường gặp: đặt `additionalProperties: false` trong một nhánh schema cơ sở rồi mở rộng nó bằng `allOf`.

Ví dụ có thể gây thất vọng:

```json
{
  "allOf": [
    {
      "type": "object",
      "properties": {
        "id": {"type": "string"}
      },
      "additionalProperties": false
    },
    {
      "type": "object",
      "properties": {
        "estimatedPackingAt": {"type": "string"}
      }
    }
  ]
}
```

Nhánh đầu chỉ biết `id`, nên có thể **từ chối** `estimatedPackingAt`; `allOf` không tự gộp tất cả `properties` thành một bảng nhận diện chung cho `additionalProperties` trong nhánh đầu.

### 12.1. unevaluatedProperties: false trong JSON Schema hiện đại

JSON Schema 2019-09/2020-12 có `unevaluatedProperties` để áp ràng buộc cho những property chưa được đánh giá sau khi xét các applicator thích hợp. Ví dụ Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "allOf": [
    {
      "type": "object",
      "properties": {
        "id": {"type": "string"}
      },
      "required": ["id"]
    },
    {
      "type": "object",
      "properties": {
        "estimatedPackingAt": {"type": "string", "format": "date-time"}
      }
    }
  ],
  "unevaluatedProperties": false
}
```

Ở ví dụ này, schema có thể nhận hai field đã được xử lý qua `allOf` nhưng từ chối key lạ khác. Hành vi `unevaluatedProperties` phụ thuộc chi tiết **annotations và evaluation** của draft; cần chọn JSON Schema validator thực sự hỗ trợ đúng phiên bản và kiểm thử instance.

**Không tự sửa schema cũ bằng cách thêm `unevaluatedProperties` khi validator/client codegen không hỗ trợ nó**. OpenAPI 3.1 tương thích hơn với JSON Schema Draft 2020-12 so với OpenAPI 3.0, nhưng hỗ trợ từ từng thư viện có thể khác nhau.

## 13. OpenAPI: yêu cầu xử lý unknown fields cần được công bố theo chiều

Ví dụ một hợp đồng **OpenAPI 3.1 rút gọn**:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo đơn với input fields được khai báo chặt
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrderRequest"
      responses:
        "201":
          description: Đơn đã được tạo
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderResponse"
        "400":
          description: Cú pháp hoặc field đầu vào không được hỗ trợ
          content:
            application/problem+json:
              schema:
                type: object
        "422":
          description: Dữ liệu không thể xử lý theo chính sách
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, deliveryMethod]
      properties:
        customerId:
          type: string
        deliveryMethod:
          type: string
          enum: [HOME, PICKUP]
        extensions:
          type: object
          maxProperties: 10
          additionalProperties:
            type: string
            maxLength: 256
      additionalProperties: false
    OrderResponse:
      type: object
      required: [id, status, customerId, deliveryMethod]
      description: >
        Clients should ignore additional response properties they do not use,
        while strictly validating fields required for their behavior.
      properties:
        id:
          type: string
        status:
          type: string
        customerId:
          type: string
        deliveryMethod:
          type: string
      additionalProperties: true
```

**Ý nghĩa cụ thể trong ví dụ:**

- Request root **đóng**: chỉ nhận `customerId`, `deliveryMethod`, `extensions`.
- `extensions` là object có giới hạn số key, mỗi value dạng string. Cần bổ sung key naming/scope, tổng byte, PII rules khi triển khai thật.
- Response root **mở**: việc thêm field không tự làm schema cũ từ chối response.
- Client vẫn có thể reject unknown enum hoặc thiếu field; tài liệu phải nêu thêm chính sách xử lý.
- `additionalProperties: true` mô tả schema cho phép field khác; **không phải bảo đảm mọi runtime deserializer sẽ tự bỏ qua field lạ**.
- OpenAPI không thực thi authorization, mapping DTO, metadata quota hoặc versioning chỉ vì schema đã khai báo.

### 13.1. Khi API dùng OpenAPI 3.0

OpenAPI 3.0 và 3.1 có khác biệt về hệ schema và khả năng biểu đạt, đặc biệt quanh JSON Schema 2020-12 và nullability. Không sao chép máy móc `type: ["string", "null"]` hay `unevaluatedProperties` từ OAS 3.1 vào OAS 3.0 rồi giả định codegen giống nhau.

### 13.2. Chính sách văn bản bổ sung là bắt buộc

Schema chưa trả lời đầy đủ:

- Server từ chối unknown request fields bằng `400` hay `422`?
- Client phải làm gì khi gặp enum value mới?
- Extension có được round-trip qua read–modify–write không?
- Nếu khác API version gửi thêm field, proxy có được bỏ không?
- Khi server thay đổi mode strict trong production, client được thông báo và migration thế nào?
- Nếu validation không hiểu một keyword JSON Schema, implementation có fail-open hay cảnh báo không?

Các điểm đó cần được mô tả bằng lời, ví dụ request/response và contract tests.

## 14. Unknown field trong PATCH: ngữ nghĩa không được bỏ qua im lặng

Với JSON Merge Patch (RFC 7396), client gửi một object chứa những thay đổi muốn áp dụng. Server xử lý những thuộc tính hiện diện theo quy tắc merge patch và policy của resource.

```http
PATCH /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "order-v5"

{
  "shippingPriority": "EXPRESS"
}
```

Nếu server không hỗ trợ `shippingPriority`:

- Không trả `204 No Content` rồi không thay gì mà **không có giải thích theo contract**.
- Không tự đưa field vào database entity chỉ vì nó xuất hiện trong patch.
- Có thể trả `400`/`422` với `UNKNOWN_FIELD` (tùy chính sách).
- Không áp một phần patch rồi trả lỗi nếu contract yêu cầu tính nguyên tử.
- Không bỏ qua `If-Match`/concurrency chỉ vì field chưa được hỗ trợ.

### 14.1. JSON Merge Patch: thiếu khác null

```json
{}
```

khác:

```json
{"deliveryNote": null}
```

Theo ngữ nghĩa JSON Merge Patch, một giá trị `null` trong object patch thường biểu thị loại bỏ thuộc tính, trong khi vắng mặt biểu thị không đề cập tới nó. Validator/fingerprint không được tùy tiện xóa mọi field null rồi coi hai request tương đương.

### 14.2. JSON Patch: path và operation là một phần hợp đồng

Với JSON Patch (RFC 6902):

```json
[
  {"op": "replace", "path": "/shippingPriority", "value": "EXPRESS"}
]
```

Nếu path không tồn tại hoặc không được phép cập nhật, server phải thực thi các điều kiện áp dụng JSON Patch và policy của API, không âm thầm bỏ qua thao tác chỉ vì nó liên quan field mới. Cần kiểm tra authorization và tính nguyên tử của tài liệu patch trong phạm vi được cam kết.

### 14.3. Update toàn phần (PUT)

Nếu client đọc một representation có extension fields rồi gửi PUT thiếu những field đó, các field có thể bị loại bỏ hoặc reset tùy semantics tài nguyên và contract. Một API không nên tự khẳng định “unknown fields sẽ luôn được bảo toàn” khi cơ chế PUT thay thế representation không bảo đảm điều đó.

## 15. Read–modify–write và nguy cơ mất field tương lai

Một tình huống thường gặp:

1. Client cũ GET order mới có `deliveryInstructions`.
2. Client cũ chỉ biết `id`, `status`, `note` nên deserialize vào DTO **loại bỏ** unknown fields.
3. Client sửa `note`.
4. Client gửi PUT toàn phần từ DTO, **không có `deliveryInstructions`**.
5. Server coi PUT là thay thế đầy đủ và xóa dữ liệu của field mới.

```mermaid
sequenceDiagram
    participant C as Client cũ
    participant A as Orders API
    C->>A: GET /orders/ord_401
    A-->>C: id, status, note, deliveryInstructions
    Note over C: DTO bỏ qua deliveryInstructions
    C->>A: PUT chỉ id, status, note
    A-->>C: 200/204 theo replacement contract
    Note over A: Field mới có thể bị mất nếu PUT thay thế toàn phần
```

**Tolerant reader giúp client không crash, nhưng chưa đủ bảo toàn unknown fields trong vòng đọc–sửa–ghi.**

### Các cách giảm rủi ro

| Cách | Lợi ích | Giới hạn |
|---|---|---|
| **PATCH đúng semantics** | Chỉ gửi field cần đổi, ít nguy cơ xóa field khác | Cần authz, validation, atomicity, concurrency |
| **Client giữ unknown fields** | Có thể round-trip nguyên object | Có rủi ro replay field cũ/không có quyền hoặc thay đổi schema |
| **ETag + If-Match** | Tránh ghi đè khi tài nguyên đã đổi từ lúc đọc | Không tự bảo vệ field bị mất khi cùng version và PUT thiếu field |
| **Versioned write DTO** | Server chỉ cho phép update field của contract version đã chọn | Cần triển khai và vận hành nhiều contract |
| **Command endpoint** | Gửi ý định, không thay thế cả resource | Cần thiết kế operation đúng domain |
| **Tách server-managed fields** | Không cho client PUT các thuộc tính do server quản lý | Cần nêu rõ field ownership và replacement semantics |

### Cẩn trọng với “giữ nguyên toàn bộ unknown”

Nếu client lưu rồi gửi lại mọi unknown field một cách mù quáng, nó có thể vô tình chuyển tiếp token, dữ liệu PII hoặc trường chỉ-đọc. **Bảo toàn unknown dữ liệu cần giới hạn theo contract, không được biến thành mass assignment**.

## 16. Unknown enum value: field biết rồi nhưng giá trị chưa biết

Response có schema:

```json
{
  "id": "ord_401",
  "status": "READY"
}
```

Phiên bản mới thêm trạng thái:

```json
{
  "id": "ord_401",
  "status": "AWAITING_CARRIER"
}
```

Một client cũ biết key `status` nhưng không biết value `AWAITING_CARRIER`. Đây **không phải unknown field** mà là **unknown enum value**, có thể gây vấn đề nghiêm trọng hơn thêm field độc lập.

### 16.1. Switch exhaustive có thể hỏng

```typescript
type KnownStatus = "READY" | "PACKING" | "SHIPPED";

function legacyLabel(status: KnownStatus): string {
  switch (status) {
    case "READY": return "Chờ đóng gói";
    case "PACKING": return "Đang đóng gói";
    case "SHIPPED": return "Đã gửi đi";
  }
}
```

Nếu dữ liệu runtime có một giá trị khác type được khai báo, code có thể không xử lý đúng hoặc rơi vào đường logic không kiểm soát. Không dùng compile-time union như bằng chứng runtime chỉ có ba giá trị.

### 16.2. Fallback cần an toàn

```typescript
function displayOrderStatus(value: unknown): string {
  switch (value) {
    case "READY": return "Chờ đóng gói";
    case "PACKING": return "Đang đóng gói";
    case "SHIPPED": return "Đã gửi đi";
    default: return "Trạng thái chưa được hỗ trợ";
  }
}
```

Fallback này có thể đủ cho **UI chỉ hiển thị text**, nhưng **không đủ** nếu client dùng status để tự cho phép gửi lệnh thanh toán, giao hàng hoặc hủy. Với quyết định nhạy cảm, phải **fail closed** hoặc gọi API có thẩm quyền để kiểm tra capability.

### 16.3. Open enum và closed enum

- **Closed enum:** hợp đồng coi tập giá trị cố định trong một phiên bản; thêm value có thể breaking.
- **Open enum:** hợp đồng nói có thể thêm value và client phải hỗ trợ `UNKNOWN`/fallback phù hợp.

Không phải chỉ bỏ `enum` khỏi schema thì consumer tự biết xử lý giá trị mới. **Chính sách hành vi phải được tài liệu hóa và kiểm thử**.


## 17. Unknown union variant và discriminator: không đoán thay nghiệp vụ

Một hợp đồng giao hàng có discriminator `kind`:

```json
{"kind":"HOME_DELIVERY","address":{"city":"Ho Chi Minh City"}}
```

Phiên bản mới hỗ trợ nhận hàng tại tủ tự phục vụ:

```json
{"kind":"LOCKER_PICKUP","lockerId":"locker_31","pickupDeadlineAt":"2026-11-27T18:00:00Z"}
```

Client cũ hiểu `HOME_DELIVERY` và `STORE_PICKUP` nhưng chưa biết `LOCKER_PICKUP`. Đây là **unknown variant**, không chỉ một property phụ. Không thể tự lấy `address` hoặc giả định quy trình mới giống giao hàng tận nhà.

Cách xử lý phải phù hợp tác vụ:

- **UI chỉ hiển thị:** có thể hiện “Hình thức nhận hàng chưa được hỗ trợ” và hướng người dùng cập nhật ứng dụng.
- **Client điều khiển thao tác giao hàng:** không tự cho phép confirm/cancel dựa trên variant không hiểu; yêu cầu server xác minh capability.
- **Middleware chuyển tiếp:** chỉ bảo toàn variant lạ nếu hợp đồng xác định được phép pass-through, không tự biến nó thành một variant khác.
- **API producer:** nếu biết client cũ không xử lý được variant mới, có thể cần version/capability negotiation hoặc representation khác.
- **SDK/codegen:** kiểm thử thực tế `oneOf`/`discriminator` và nhánh fallback; một số thư viện deserialize strict sẽ báo lỗi khi gặp variant mới.

**Mở thêm variant không tự động tương thích như mở thêm thuộc tính hiển thị.**

## 18. Event và webhook: unknown field khác unknown event type

Một producer phát:

```http
POST /webhooks/orders HTTP/1.1
Host: partner.example.test
Content-Type: application/json
X-Event-Id: evt_901
X-Webhook-Signature: <signature_example>

{
  "id": "evt_901",
  "type": "order.status_changed",
  "data": {
    "orderId": "ord_401",
    "previousStatus": "READY",
    "currentStatus": "PACKING",
    "estimatedPackingAt": "2026-11-27T11:30:00Z"
  }
}
```

Một consumer cũ có thể bỏ qua `estimatedPackingAt` và vẫn xử lý event type đã biết **nếu ngữ nghĩa các field cũ không đổi**. Nhưng khi producer thêm event:

```json
{
  "id": "evt_902",
  "type": "order.recalled",
  "data": {"orderId":"ord_401","reason":"PRODUCT_SAFETY"}
}
```

consumer chưa biết `order.recalled` có thể phải thông báo, đối soát và nâng cấp; không thể mặc định bỏ qua một sự kiện thu hồi sản phẩm ảnh hưởng an toàn.

| Trường hợp | Hướng xử lý |
|---|---|
| Event type đã biết, thêm thuộc tính tùy chọn | Bỏ qua thuộc tính không dùng, validate phần cần cho handler |
| Event type mới chỉ mang thông tin tùy chọn | Có thể acknowledge/skip có ghi nhận nếu hợp đồng cho phép |
| Event type mới ảnh hưởng tài chính, quyền, an toàn | Không tự đánh dấu đã xử lý nghiệp vụ; cảnh báo, dead-letter/reconciliation |
| Event có chữ ký không hợp lệ | Từ chối trước khi dispatch handler |
| Event lặp | Dedup theo event ID/phạm vi, không tạo side effect trùng |
| Event đến sai thứ tự | Dùng sequence/version hoặc GET resource có thẩm quyền |

**HTTP 2xx trả cho webhook có thể chỉ là acknowledgement giao nhận**, không phải bằng chứng consumer đã áp dụng mọi hiệu ứng nghiệp vụ. Producer và consumer phải công bố chính sách ACK/retry/dead-letter, loại event tùy chọn hay bắt buộc. Một số webhook dùng at-least-once delivery: cần idempotency ngay cả khi có event ID.

Nếu chữ ký/HMAC tính theo bytes body, middleware không nên parse rồi serialize lại mà không xét hợp đồng ký; việc đổi thứ tự field có thể làm signature validation thất bại.

## 19. Proxy/BFF: bảo toàn unknown hay chuyển đổi có chủ đích?

Một hệ thống có luồng:

```text
Mobile Client V2 → BFF V1 → Orders Service V2 → Partner Adapter
```

Client gửi `shippingPriority` nhưng BFF V1 parse request vào DTO cũ rồi serialize lại chỉ những field nó biết. Orders Service V2 **không bao giờ nhận được field mới**, dù backend hỗ trợ. Đây là lỗi **mất dữ liệu trong tầng trung gian**.

Ba vai trò khác nhau:

| Vai trò | Policy hợp lý | Điểm cần cảnh giác |
|---|---|---|
| Validator có thẩm quyền | Từ chối request field không hỗ trợ | Không âm thầm drop sau đó trả 2xx |
| Transparent forwarder | Giữ nguyên các trường/bytes được phép theo protocol | Phải xử lý auth, chữ ký, size và boundaries |
| Semantic translator | Map schema V1 ↔ V2 theo quy tắc rõ | Trường nào mất, default và compatibility đều cần kiểm thử |

Khi cần **unknown-field preservation** để round-trip qua proxy, phải có scope được công bố. Không giữ hoặc chuyển tiếp mọi field nhạy cảm, token hay dữ liệu trái quyền; không gửi `Authorization` sang origin không được phép; không chuyển một field không hiểu vào ORM như thuộc tính ghi tùy ý.

Với request được ký, quy tắc canonicalization cần xác định bytes và danh sách field trong signature. Nếu server/proxy bỏ unknown field nhưng phía đối tác xác minh cả payload, thông điệp có thể bị thay đổi ngoài cam kết toàn vẹn.

## 20. Error envelope và unknown error code cũng cần fallback

Một API trả Problem Details:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "traceId": "req_901",
  "invalidParams": [
    {
      "name": "/shippingPriority",
      "code": "UNSUPPORTED_VALUE",
      "reason": "Supported values are STANDARD and EXPRESS."
    }
  ]
}
```

`traceId` và `invalidParams` là **extension members** của mô hình RFC 9457. Một SDK không dùng chúng có thể bỏ qua mà vẫn đọc `type`, `status` và các field chuẩn.

Cũng có thể phát sinh mã lỗi mới `EXTENSION_QUOTA_EXCEEDED`. Client cũ không nên:

```text
if error.code is unknown:
    assume success
```

hoặc tự retry mọi POST khi không hiểu mã lỗi. Hãy dùng HTTP status, mã lỗi đã biết và retry/idempotency contract. Với unknown error code, fallback là thông báo lỗi an toàn, có thể hướng người dùng thử lại/đối soát **theo điều kiện**, không tuyên bố nghiệp vụ chưa chạy.

Error response chỉ nên tiết lộ path/code cần thiết; tránh echo token, payload có PII, giá trị extension chưa được làm sạch hoặc cấu trúc hệ thống nội bộ.

## 21. “Thêm trường optional” chỉ tương thích theo một số chiều

```text
CreateOrderRequest V1:
  customerId: string (required)
  deliveryMethod: HOME | PICKUP (required)

CreateOrderRequest V2:
  customerId: string (required)
  deliveryMethod: HOME | PICKUP (required)
  shippingPriority?: STANDARD | EXPRESS
```

Nếu server V2 chấp nhận input V1 và mặc định `shippingPriority=STANDARD`, request V1 vẫn hoạt động. Nhưng client V2 gửi field mới tới server V1 có thể bị từ chối, hoặc tệ hơn bị bỏ qua mà không báo.

| Producer/consumer | Khả năng tương thích cần kiểm |
|---|---|
| Client V1 → Server V2 | V2 chấp nhận input V1, default/ngữ nghĩa cũ được bảo toàn |
| Client V2 (gửi field mới) → Server V1 | V1 có thể reject field; không được mặc định thành công |
| Server V2 (response field mới) → Client V1 | Có thể hoạt động khi client V1 bỏ qua trường mới không dùng |
| Server V1 (response cũ) → Client V2 | Client V2 không được đòi trường chỉ có ở V2 nếu còn kết nối V1 |

### Required và optional

Thêm một **required request field** thường làm client cũ lỗi vì không gửi. Muốn giữ tương thích có thể dùng default hoặc phiên bản/capability mới.

Thêm **required response field** không nhất thiết làm client cũ hỏng, nhưng client mới sẽ không đọc được server cũ nếu cho rằng trường mới luôn tồn tại.

### Một thay đổi “additive” vẫn có thể phá hành vi

- Field mới thêm PII không được phép vào một response public.
- Field làm body tăng gấp nhiều lần, khiến client timeout.
- Enum value mới làm switch không còn nhánh hợp lệ.
- Một field thêm nhưng thay đổi cách diễn giải field cũ.
- SDK generate kiểu mới và gây xung đột tên/property.
- Logic cache/version không phân biệt hai representations.

Vì vậy cần nói rõ **additive đối với contract nào, chiều dữ liệu nào và loại client nào**, không chỉ nhìn JSON diff.

## 22. Tolerant reader không đồng nghĩa permissive server

Câu khẩu quyết “be liberal in what you accept” không thể dùng như một quy tắc tuyệt đối cho API có dữ liệu nhạy cảm.

**Khoan dung có ích** khi client đọc response bổ sung một trường độc lập mà nó không cần, hoặc consumer nhận thêm metadata không làm đổi semantics.

**Khoan dung nguy hiểm** khi server nhận command thanh toán chưa hiểu, bỏ qua field mà báo thành công; khi update mapper gán mọi input vào entity; khi client coi status không hiểu là đã giao hàng; hoặc khi event quan trọng bị mất vì handler “ignore all unknown”.

Một chính sách thực tế:

- Tolerant với **thông tin response bổ sung được thiết kế để mở**.
- Strict với **input command, field được cấp quyền, PATCH path và ranh giới transaction**.
- Bounded với **metadata/extension bag**.
- Fail-safe với **enum/variant/event type có tác động nghiệp vụ**.

Không phải mọi server bắt buộc reject unknown input trong mọi trường hợp; nếu legacy contract đã công bố bỏ qua, thay đổi policy có thể breaking. Cần version/migration hoặc telemetry trước khi đổi.

## 23. Extension không được biến thành đường vòng phân quyền

Giả sử client gửi:

```json
{
  "displayName": "Kho Quận 7",
  "extensions": {
    "partner.note": "Giao trước 17 giờ",
    "system.role": "ADMIN",
    "system.routeOverride": "payment-vip"
  }
}
```

Một server không nên coi `system.*` như metadata cho phép tất cả caller ghi. Nếu downstream dùng key đó để quyết định routing hoặc quyền, extension đã trở thành **đầu vào nghiệp vụ có hiệu lực**, cần ràng buộc và kiểm tra quyền riêng.

Biện pháp phòng vệ:

1. Namespace ownership: đối tác nào được ghi key nào.
2. Reserved prefixes: từ chối `system.*`, `auth.*` và key nội bộ theo policy.
3. Field-level auth: kiểm tra cả khả năng đọc và ghi extension.
4. Type/length/depth/total bytes quotas.
5. Không tự động bind metadata vào ORM, billing, routing hay role.
6. Tránh prototype pollution với dynamic map trong JavaScript: không trộn tùy ý key `__proto__`, `constructor`, `prototype` vào plain objects.
7. Khi render hoặc lưu giá trị, áp encoding/sanitization theo **ngữ cảnh sử dụng**, không coi validation tên key là đã đủ.
8. Khi một extension trở thành field chuẩn, thiết kế migration/version và xử lý xung đột nguồn dữ liệu.

**Không phải mọi unknown field đều nguy hiểm**, nhưng “không biết” cũng không chứng minh dữ liệu được phép dùng để quyết định.

## 24. Khả năng mở rộng phải có ngân sách tài nguyên

Một JSON response được thêm 50 MB metadata là **additive theo tên field**, nhưng có thể làm client cũ hết RAM. Một request extension bag có hàng trăm nghìn keys tạo gánh nặng cho validation, index và log.

| Giới hạn | Vai trò |
|---|---|
| Tổng body bytes | Chặn request/response vượt ngân sách |
| Độ sâu JSON | Tránh parser stack/memory exhaustion |
| Số property và array items | Ngăn fan-out quá lớn |
| Độ dài tên key và value | Tránh cardinality/storage bùng nổ |
| Max số extension keys | Giới hạn metadata tùy biến |
| Kiểu dữ liệu extension | Không nhận object/nested arrays tùy ý nếu chỉ cần string |
| Validation complexity | Hạn chế regex/schema xử lý tốn CPU |
| Retention/PII policy | Không giữ dữ liệu nhạy cảm vô thời hạn |
| Field-level auth | Ngăn mở rộng đọc/ghi vượt quyền |

Một client bỏ qua field mới **vẫn phải parse/nhận bytes của response**, vì vậy hiệu năng là một phần của compatibility SLO.

## 25. Chọn giữa field chuẩn, extension bag và tài nguyên riêng

Ba thiết kế có thể hỗ trợ đối tác gắn mã chiến dịch:

| Lựa chọn | Ví dụ | Khi phù hợp |
|---|---|---|
| **Field chuẩn** | `marketingCampaignId` | Có semantics ổn định dùng chung, server thật sự hiểu |
| **Extension có namespace** | `extensions["partner.campaignCode"]` | Metadata đối tác chưa chuẩn hóa, không chi phối nghiệp vụ lõi |
| **Resource riêng** | `/orders/{id}/annotations` | Có vòng đời, quyền, audit, search hoặc retention độc lập |

### Khi nâng extension thành field chuẩn

Nếu backend bắt đầu dùng `partner.campaignCode` để tính phí, cấp quyền hoặc điều hướng giao hàng, cần chuẩn hóa nó: type, validation, authority, migration, version, default, quyền và audit. Hãy công bố cách xử lý khi extension cũ và field mới có hai giá trị mâu thuẫn. Không âm thầm ưu tiên dữ liệu chưa xác minh.

## 26. Khi nào cần phiên bản hoặc capability negotiation?

Không thể chỉ bảo client “ignore unknown fields” nếu:

- Đổi kiểu `amountMinor` từ integer sang string mà không có chuyển đổi tương thích.
- Đổi đơn vị, timezone hoặc ý nghĩa trường cũ.
- Bỏ/đổi tên field client đang dùng.
- Thêm bước nghiệp vụ bắt buộc vào workflow cũ.
- Thêm enum/event type mà client cần hành động mới.
- Đổi model quyền/tenant mà consumer không thể suy ra.
- Bắt request cũ gửi một field mới trước đây không bắt buộc.

Những phương án versioning:

| Phương án | Ví dụ | Điều cần kiểm soát |
|---|---|---|
| Version theo URI | `/v1/orders`, `/v2/orders` | Support/deprecation, migration |
| Media type | `Accept: application/vnd.example.orders.v2+json` | Negotiation, `Vary`, cache |
| Header ứng dụng | `API-Version: 2026-11` | Version pinning và backend routing |
| Capability | `supportsLockerPickup=true` | Giá trị tin cậy, fallback, feature rollout |
| Opt-in expansion | `include=estimatedPackingAt` | Field nào được chọn, giới hạn body/quyền |

Không có cơ chế versioning duy nhất bắt buộc cho mọi REST API. Chọn theo client base, độ nhạy của breaking changes và khả năng vận hành.

**Capability chỉ biểu thị khả năng xử lý representation**, không phải authorization. Client tự khai `supportsLockerPickup` không có nghĩa nó có quyền xác nhận giao hàng.

Khi response khác theo version ở header, cache key và `Vary` phải được thiết kế đúng; không trộn representation V1 và V2.

## 27. Rollout nhiều phiên bản: mở rộng trước, chuyển dần, thu hẹp sau

Một lộ trình điển hình:

```mermaid
flowchart TD
    A[Phân tích current contract và consumer] --> B[Server hỗ trợ data mới nhưng vẫn đọc request cũ]
    B --> C[Thêm schema, default, validator và tests]
    C --> D[Canary/feature opt-in trên một nhóm consumer]
    D --> E[Đo lỗi deserialization, validation và latency]
    E --> F{Đạt tiêu chí compatibility?}
    F -- Không --> G[Tắt feature / rollback có kiểm soát]
    F -- Có --> H[Triển khai rộng]
    H --> I[Migration/Deprecation theo thông báo]
```

### Ví dụ server-first cho `shippingPriority`

1. Server V2 được triển khai và chấp nhận input V1 (trường mới vắng mặt vẫn hoạt động).
2. Thêm validation và storage field mới nhưng chưa bật client V2 gửi trên mọi vùng.
3. Client V2 chỉ gửi khi hệ thống đích/region hỗ trợ; có feature gate hoặc version negotiation.
4. Chạy contract tests với server/client V1 và V2.
5. Theo dõi unknown fields và mismatch, rồi mở rộng rollout.
6. Sau khi consumer đã nâng cấp và chính sách deprecation hoàn tất, mới cân nhắc đổi required/default.

**Rollback code không đồng nghĩa rollback dữ liệu.** Nếu bản ghi đã chứa field mới, server cũ cần có cách đọc an toàn, không xóa unknown field qua full replacement hoặc yêu cầu migration/tắt write mới trước khi rollback.

### Lưu ý về multi-region

Khi các vùng backend không nâng cấp đồng thời, request client mới có thể được load-balanced vào vùng cũ và gặp unknown field error. Cần định tuyến/version capability nhất quán hoặc trì hoãn việc gửi field mới, không chỉ nghĩ “đã deploy server mới tại một vùng là xong”.

## 28. Contract tests theo ma trận consumer–producer

| Tình huống | Client/producer | Server/consumer | Kỳ vọng |
|---|---|---|---|
| Field response mới | Client V1 | Server V2 | Client cũ đọc field đã biết, bỏ qua field bổ sung |
| Response không có field mới | Client V2 | Server V1 | Client mới không đòi field chỉ có ở V2 trừ khi negotiation |
| Request V1 | Client V1 | Server V2 | Default/semantics cũ vẫn đúng |
| Request V2 có field mới | Client V2 | Server V1 | Lỗi hoặc fallback rõ; không thành công giả |
| Typo unknown field | Client bất kỳ | Server V2 | Lỗi `UNKNOWN_FIELD` và không tạo side effect |
| Extension hợp lệ | Client V2 | Server V2 | Value được kiểm và lưu/round-trip theo contract |
| Extension không được cấp quyền | Client bất kỳ | Server V2 | Không bind vào field đặc quyền |
| JSON Patch unknown path | Client bất kỳ | Server V2 | Từ chối và giữ tính nguyên tử |
| GET → PUT từ DTO cũ | Client V1 | Server V2 | Field mới không bị xóa trái hợp đồng |
| Unknown enum | Client V1 | Server V2 | Fallback an toàn hoặc error có kiểm soát |
| Unknown event type | Consumer V1 | Producer V2 | Không dispatch sai; ACK/reconcile theo policy |
| Lỗi có extension member | Client V1 | Server V2 | Đọc `type`/`status`, không crash |
| Server rollback | Client V1/V2 | Server V1 đọc data V2 | Không mất dữ liệu trái chính sách |
| Multi-region mixed versions | Client V2 | Server V1/V2 | Version/feature detection đúng |

**Test parser thật, không chỉ validate schema.** SDK Java/Kotlin/C#/TypeScript có thể reject unknown field vì runtime flags, exhaust enum hoặc xử lý `oneOf` khác với validator JSON Schema.

### Golden payloads

Nên lưu test fixtures chứa:

- Response V1, response V2 thêm unknown field.
- Required field thiếu hoặc sai type.
- Response có unknown enum và union variant.
- Create/PATCH request typo và field bị cấm.
- Event type tùy chọn/quan trọng chưa biết.
- Hai payload read–modify–write có unknown field để kiểm tra mất dữ liệu.

Không bắt tất cả SDK phải lưu unknown fields; bài test cần so **hành vi theo hợp đồng từng tác vụ**, không ép tất cả consumer có cùng internal representation.

## 29. Kiểm thử bảo mật và dữ liệu không mong đợi

| Input/tình huống | Kết quả kỳ vọng |
|---|---|
| POST có `isAdmin=true` ngoài schema | Không ghi field đặc quyền |
| POST có `shippingPrority` typo | Không trả success giả |
| PATCH trường chưa khai báo | Lỗi ổn định, không partial effect ngoài policy |
| JSON Merge Patch `null` so với field vắng | Không diễn giải hai trường hợp giống nhau |
| PUT từ client cũ | Không làm mất field mới trái contract |
| Extension key `system.role` | Bị từ chối theo namespace permissions |
| Extension key `__proto__` | Không gây prototype pollution |
| Extension vượt số key/bytes | Chặn theo quota |
| JSON quá sâu/quá nhiều items | Parser/validator có giới hạn |
| Response thêm PII | Object/field-level authorization áp trước trả |
| Cùng event ID lặp | Không tạo effect trùng |
| Event thiếu chữ ký hợp lệ | Không dispatch handler |
| Unknown event type quan trọng | Có cảnh báo/reconciliation phù hợp |
| Error code mới | Client không suy ra success hoặc retry POST mù |
| Field mới qua BFF cũ | Không bị mất âm thầm nếu contract yêu cầu preserve |
| Thay signed payload | Không qua kiểm tra integrity |
| Cache trả representation khác version | Validator/variant scope phân biệt đúng |
| Request chứa duplicate JSON keys | Có parse policy nhất quán giữa gateway/validator/backend |
| Server nhận keyword schema chưa hỗ trợ | Toolchain báo vấn đề, không giả định validate đúng |
| Response tăng bytes mạnh sau field mới | Các SLO latency/memory vẫn đạt hoặc rollout bị dừng |

Với write command bị từ chối, không chỉ kiểm HTTP status; phải xác minh **database, external side effects, event/outbox và idempotency state** không chứa tác động trái ý định.

## 30. Quan sát trong rollout và hỗ trợ consumer cũ

Những chỉ số cần đo:

- Tỷ lệ `UNKNOWN_FIELD` trên mỗi endpoint/API version/client class.
- Deserialization failures trong SDK có telemetry.
- Số unknown enum values/union variants/event types.
- 4xx sau rollout và số lượng client bị ảnh hưởng.
- Lần request mới bị gửi tới server cũ trong multi-region.
- Data loss của GET→PUT và read model.
- Response bytes, p95/p99 latency, CPU/memory.
- Extension key count/bytes và quota violations.
- Lỗi authorization, dữ liệu được trả ngoài scope.
- Webhook DLQ, ACK failures và retry amplification.

Một log có thể chỉ cần:

```json
{
  "requestId": "req_901",
  "apiVersion": "v1",
  "clientClass": "mobile-legacy",
  "operation": "orders.update",
  "validationCode": "UNKNOWN_FIELD",
  "fieldPaths": ["/shippingPrority"]
}
```

Không đưa toàn body, giá trị extensions, token hoặc PII vào log để phát hiện unknown fields. Field names cũng có thể là dữ liệu không tin cậy: cần giới hạn/lọc trước khi ghi log.

**Không thấy lỗi không có nghĩa mọi client tương thích**: có ứng dụng offline, khách hàng ít hoạt động hoặc không có telemetry. Cần duy trì ma trận consumer được hỗ trợ, thời hạn nâng cấp và quy trình thông báo/deprecation.

## 31. Bài tập tình huống: hợp đồng giao hàng nhiều đối tác

Một nền tảng quản lý đơn có:

```text
POST  /v1/orders
GET   /v1/orders/{id}
PUT   /v1/orders/{id}
PATCH /v1/orders/{id}
Webhook: order.status_changed
```

Nhóm sản phẩm dự kiến:

- Thêm `estimatedPackingAt` vào response để hiển thị.
- Nhận field `shippingPriority` và `extensions["partner.campaignCode"]` từ đối tác mới.
- Có một số SDK V1 reject unknown response fields.
- Client V1 đọc order, sửa `note` rồi PUT toàn DTO, làm mất field không biết.
- Server V1 đang bỏ qua unknown fields trong POST, bao gồm typo `shippingPrority`.
- JSON Schema của adapter dùng `allOf` nhưng nhánh base có `additionalProperties: false`.
- Bổ sung status `AWAITING_CARRIER` và webhook mới `order.recalled`.
- Extension bag không giới hạn và được ghi thẳng vào logs.
- Một số region chưa nâng cấp trong thời gian canary.

**Câu hỏi:**

1. Phân loại thay đổi theo response field, input command, unknown enum/event và workflow.
2. Với `estimatedPackingAt`, client V1 nào sẽ hỏng và phải điều chỉnh runtime như thế nào?
3. Vì sao server V1 bỏ qua `shippingPriority` có thể nguy hiểm hơn trả `400`?
4. Thiết kế request strict ở root nhưng có extension bag với namespace, type và quota rõ.
5. Vì sao `additionalProperties: false` trong nhánh `allOf` có thể reject field từ nhánh khác?
6. Đề xuất biện pháp tránh mất field khi client V1 dùng GET→PUT.
7. Có nên coi `AWAITING_CARRIER` như `SHIPPED`? Vì sao?
8. Consumer nên làm gì với event mới ảnh hưởng an toàn/sản phẩm?
9. Làm sao tránh client V2 gửi field mới tới vùng backend V1 chưa hỗ trợ?
10. Nêu mười contract tests và ba metric vận hành quan trọng nhất.
11. Khi nào dùng API version/capability thay vì chỉ bảo client bỏ qua unknown?
12. Nếu rollback server, các bản ghi có field mới được xử lý thế nào?

### Gợi ý

- **Additive response:** thường bỏ qua field không cần, nhưng vẫn cần kiểm tra bảo mật/độ lớn và runtime strict.
- **Request extension:** cần server hiểu ý nghĩa hoặc từ chối; không báo đã áp dụng khi thực tế bỏ qua.
- **Schema:** đóng root, mở `extensions` có cấu trúc và hạn mức.
- **PUT:** dùng PATCH có điều kiện, versioned write DTO hoặc bảo toàn field theo contract.
- **Enum/event:** fallback UI có thể được, command cần authoritative validation; event quan trọng cần alert/reconcile.
- **Rollout:** server-first, canary, feature flags, capability/version và rollback plan.
- **Testing:** cả request/response, SDK V1/V2, worker, proxy, event và business side effects.

**Bài tập mở rộng:** Tạo một OpenAPI 3.1 có request `additionalProperties: false` và extension bag giới hạn, response cho phép bổ sung field. Vẽ chuỗi GET→PUT mất dữ liệu và chuỗi PATCH có `If-Match`. Giải thích vì sao **accept unknown response fields** không bảo đảm **preserve unknown fields when writing back**.

## 32. Checklist trước khi phát hành hợp đồng có thể mở rộng

- [ ] Phân biệt unknown, optional, nullable, deprecated, reserved và unknown enum/variant.
- [ ] Công bố chính sách unknown fields riêng cho request, response, PATCH/PUT và event.
- [ ] Client không crash vì field response bổ sung không ảnh hưởng tác vụ.
- [ ] Client vẫn validate những field/type bắt buộc cho hành vi đúng.
- [ ] Unknown enum/variant có fallback an toàn hoặc thông báo không hỗ trợ.
- [ ] Unknown event type có policy ACK/retry/DLQ/reconcile theo mức quan trọng.
- [ ] Server không âm thầm bỏ unknown command field rồi trả success giả.
- [ ] DTO mapping có allowlist, field-level auth và chống mass assignment.
- [ ] `400`/`422` và error code/path cho input sai được tài liệu hóa.
- [ ] JSON Schema `additionalProperties`/`patternProperties`/`propertyNames` được áp ở đúng object boundary.
- [ ] `allOf`/`unevaluatedProperties` được kiểm thử với draft/validator thực tế.
- [ ] Extension bag có namespace, quyền, giới hạn key/bytes/depth và retention.
- [ ] Metadata không ngầm kích hoạt những quyết định nghiệp vụ nhạy cảm.
- [ ] JSON Patch/JSON Merge Patch giữ semantics về unknown path, missing và null.
- [ ] GET→PUT không mất field mới ngoài chính sách replacement.
- [ ] `If-Match`/concurrency không bị lược khi thay đổi contract.
- [ ] Proxy/adapter có quy tắc preserve/reject/translate thay vì xóa field ngẫu nhiên.
- [ ] Request signatures/canonicalization vẫn được bảo vệ khi forward payload mới.
- [ ] Error code/extension members mới không làm consumer cũ coi lỗi thành success.
- [ ] Additive request field đã được thử với server cũ và mixed-version rollout.
- [ ] Breaking semantic changes có version/capability strategy.
- [ ] Cache key/ETag phản ánh representation/version phù hợp.
- [ ] Có canary, telemetry, migration và rollback strategy cả dữ liệu lẫn code.
- [ ] Contract tests chạy với SDK/client V1/V2, không chỉ JSON Schema validator.
- [ ] Có giới hạn body/CPU/memory và theo dõi hiệu năng sau mở rộng.
- [ ] Unknown/extension values không bị ghi log thừa gây rò token hoặc PII.

## 33. Ghi nhớ

**Thiết kế mở rộng có kiểm soát không có nghĩa cho phép mọi object chứa mọi field.** Tính tương thích cần phân biệt ba hành động: **bỏ qua**, **từ chối** và **bảo toàn** những gì hệ thống chưa hiểu.

**Ở chiều response**, consumer có thể bỏ qua thuộc tính mới không cần, nhưng vẫn phải kiểm tra các field quan trọng và có fallback an toàn khi enum/variant mới xuất hiện. **Ở chiều request**, server nên kiểm tra chặt những command có tác động; field lạ ngoài vùng được phép cần lỗi rõ ràng, không silent drop hay mass assignment. **Ở điểm mở rộng**, dùng namespace, schema, ownership, quotas và quyền truy cập; không biến metadata thành lệnh nghiệp vụ chưa được chuẩn hóa.

**Ở vòng read–modify–write**, client cũ có thể bỏ unknown field và PUT làm mất dữ liệu mới: cần hợp đồng PATCH, version/field ownership hoặc preservation đúng phạm vi. Với JSON Schema, `additionalProperties`, `patternProperties` và `unevaluatedProperties` mô tả ranh giới mở/đóng, nhưng còn phụ thuộc draft, validator và runtime. Khi thay đổi cả nghĩa, type, enum, event hoặc workflow, cần version/capability negotiation, rollout có kiểm chứng và chiến lược rollback.

Những quy tắc này giúp `INTEGRATION_API_FUNDAMENTALS` đạt mục tiêu thiết kế API như **hợp đồng giao tiếp bền vững** giữa các phiên bản client và server, vừa linh hoạt vừa bảo toàn độ đúng đắn, bảo mật, độ tin cậy và khả năng tích hợp.

**Tài liệu tham khảo:**

- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): `properties`, `additionalProperties`, `patternProperties`, `propertyNames`, `unevaluatedProperties`.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): request/response schemas, content negotiation và hợp đồng API.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): representation, method semantics, status và conditional requests.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): xử lý field thiếu so với `null`.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): operations và paths cho PATCH.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): error extension members.
- [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785): chuẩn hóa JSON khi cần hash/chữ ký theo contract.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): các rủi ro object/field authorization và input không tin cậy.
