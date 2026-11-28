# Trường chỉ đọc, trường chỉ ghi và dữ liệu do hệ thống suy ra

Trong thiết kế API, biết một trường có kiểu `string`, `integer` hay `date-time` mới chỉ trả lời **giá trị có hình dạng gì**. Người tích hợp còn cần biết **ai có quyền cung cấp giá trị**, **giá trị xuất hiện trong request hay response**, và **hệ thống lấy giá trị đó từ đâu**.

Ví dụ, một đơn hàng có `id`, `customerId`, `items`, `totalMinor`, `paymentToken` và `createdAt`. Tất cả có thể có kiểu và ràng buộc schema rõ ràng, nhưng không thể cho client tự quyết định toàn bộ: `id` do server cấp, `totalMinor` do server tính, `paymentToken` chỉ nhận từ request và không được phản hồi, còn `items` là dữ liệu người gọi được khai báo trong phạm vi cho phép.

Bài thuộc chương **Ngữ nghĩa của trường dữ liệu và các trường hợp biên**, trong module **INTEGRATION_API_FUNDAMENTALS**. Nội dung nối tiếp tư duy API như một **hợp đồng giao tiếp giữa các hệ thống**, tập trung vào ý nghĩa của `readOnly`, `writeOnly`, trường suy ra, cách định nghĩa request/response, bảo mật, độ tin cậy và khả năng tương thích của tích hợp.

## 1. Tách hai trục: hướng dữ liệu và nguồn sự thật

Một sai lầm phổ biến là coi “chỉ đọc” đồng nghĩa với “được tính toán”. Thực tế, cần xem xét **hai trục khác nhau**:

- **Hướng trao đổi**: client được gửi trường đó lên hay chỉ được nhận từ server?
- **Quyền quyết định giá trị** (*authority/source of truth*): client, server, hệ thống danh tính, cơ sở dữ liệu hay dịch vụ nghiệp vụ nào là nguồn có thẩm quyền?

| Kiểu trường theo hợp đồng | Trong request của client | Trong response của server | Ai quyết định giá trị? | Ví dụ |
|---|---|---|---|---|
| Client được ghi, server có thể đọc lại | Có | Có thể có | Client đề xuất, server kiểm tra và lưu | `displayName`, `items[].quantity` |
| **Chỉ đọc** (read-only) | Không được phép do client thiết lập | Có | Server hoặc hệ thống có thẩm quyền | `id`, `createdAt`, `status` |
| **Chỉ ghi** (write-only) | Có, khi thao tác cho phép | Không | Client cung cấp, server sử dụng/xử lý an toàn | `newPassword`, `paymentToken` |
| **Suy ra** (derived/system-managed) | Thường không được chấp nhận trực tiếp | Có thể có | Server tính hoặc xác định từ nguồn tin cậy | `totalMinor`, `customerId`, `normalizedName` |

**Quan trọng:** “Suy ra” mô tả **nguồn và cách hình thành**, còn `readOnly`/`writeOnly` mô tả **hướng trao đổi**. Một trường do server suy ra thường nên là trường chỉ đọc trong API, nhưng một trường chỉ đọc chưa chắc được tính toán: `id` có thể là mã được server sinh; `createdAt` được ghi nhận từ đồng hồ server; `status` có thể được lưu và thay đổi qua quy trình nghiệp vụ.

Một trường `writeOnly` không đồng nghĩa “client được quyền sửa bất cứ lúc nào”. Hợp đồng từng **thao tác** vẫn quyết định trường đó được phép xuất hiện ở lúc tạo, thay đổi hay xoay vòng bí mật.

## 2. Read-only: server công bố, client không tự định đoạt

Trường **chỉ đọc** có ích khi server muốn trả thông tin cho client nhưng phải kiểm soát tính đúng đắn của nó.

Ví dụ phản hồi đơn hàng:

```json
{
  "id": "ord_9F2",
  "customerId": "cus_7A1",
  "status": "pending_payment",
  "createdAt": "2026-11-27T09:30:00Z",
  "totalMinor": 310000
}
```

Trong thiết kế này:

- `id` được sinh bởi server để tránh đụng độ hoặc giả mạo danh tính đơn hàng.
- `customerId` được suy ra từ danh tính đã xác thực; không tin chuỗi `customerId` do request tự khai.
- `status` do quy trình xử lý đơn quyết định.
- `createdAt` là thời điểm server ghi nhận, không phải thời điểm máy client tự khai.
- `totalMinor` do logic định giá tính từ giá đáng tin cậy, số lượng, phí và giảm giá.

Nếu client gửi:

```json
{
  "items": [{"productId": "prd_31A", "quantity": 2}],
  "id": "ord_tu_dat",
  "status": "confirmed",
  "totalMinor": 1
}
```

Server cần **từ chối hoặc loại bỏ các trường không được ghi theo chính sách được công bố**. Với API có yêu cầu bảo mật, phản hồi lỗi validation rõ ràng thường tốt hơn việc âm thầm bỏ qua vì client hoặc kẻ tấn công sẽ biết yêu cầu nào thực sự có tác dụng.

Không được dựa vào việc UI đã khóa ô nhập. Kẻ gọi API có thể gửi request thủ công hoặc sửa payload ngoài giao diện.

### Read-only không có nghĩa không bao giờ thay đổi

Một trường chỉ đọc với client vẫn có thể thay đổi bởi **server hoặc thao tác được ủy quyền khác**. Ví dụ, `status` chuyển từ `pending_payment` sang `confirmed` do hệ thống thanh toán; `updatedAt` đổi sau khi đơn được chỉnh sửa hợp lệ. Vì vậy:

- **Read-only**: client không trực tiếp gán giá trị cho trường trong thao tác này.
- **Immutable**: giá trị không được thay đổi sau khi thiết lập (hoặc chỉ theo điều kiện đặc biệt).
- **Server-managed**: server chịu trách nhiệm quản lý giá trị; giá trị vẫn có thể biến đổi.

Ba khái niệm liên quan nhưng không đồng nhất. `createdAt` thường vừa read-only vừa bất biến; `status` thường read-only nhưng thay đổi theo trạng thái nghiệp vụ.

## 3. Write-only: nhận thông tin mà không phản hồi lại giá trị

Trường **chỉ ghi** cho phép client cung cấp dữ liệu trong một thao tác, nhưng giá trị đó không được xuất hiện trong phản hồi công khai của API.

Những ví dụ thường gặp:

- `password` khi tạo tài khoản hoặc `newPassword` khi đổi mật khẩu.
- `apiKey` hoặc `clientSecret` do người quản trị nhập để cấu hình tích hợp.
- `paymentToken` dùng một lần hoặc ngắn hạn do nhà cung cấp thanh toán cấp.
- `recoveryCode` khi người dùng nộp mã để xác minh.

Ví dụ:

```http
POST /v1/integration-connections HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "provider": "example-pay",
  "displayName": "Cổng thanh toán chính",
  "apiKey": "<provider-key>"
}
```

Phản hồi thành công không lặp lại `apiKey`:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/integration-connections/cnx_83A

{
  "id": "cnx_83A",
  "provider": "example-pay",
  "displayName": "Cổng thanh toán chính",
  "hasCredential": true,
  "createdAt": "2026-11-27T09:30:00Z"
}
```

`hasCredential` ở đây là **thông tin suy ra an toàn hơn để công bố**, cho biết kết nối đang có thông tin xác thực đã lưu, thay vì tiết lộ giá trị. Trường này cũng không nên bị client điều khiển trực tiếp.

**Đừng trả bí mật dưới dạng giá trị che một phần rồi yêu cầu client gửi lại.** Chuỗi như `"********"` rất dễ bị UI/SDK hiểu thành dữ liệu thật và ghi đè bí mật trong lần cập nhật tiếp theo. Nếu cần hiển thị phần đuôi khóa để người dùng phân biệt, thiết kế một trường metadata riêng như `credentialLast4`, sau khi đánh giá rủi ro tiết lộ.

Cần hiểu đúng giới hạn của `writeOnly`:

1. Đây là **hợp đồng trao đổi**, không phải cơ chế mã hóa.
2. Việc không trả bí mật trong response không ngăn nó bị ghi vào log, trace hoặc thông báo lỗi nếu backend thiết kế sai.
3. Dữ liệu nhạy cảm vẫn cần HTTPS, kiểm soát quyền, xử lý lưu trữ thích hợp, che trong telemetry và chính sách vòng đời. Mật khẩu thường lưu dưới dạng băm mật khẩu chuyên dụng; API key có thể cần mã hóa để dùng lại, tùy nghiệp vụ.
4. Việc truyền một bí mật trong request không hàm ý client được quyền đọc bí mật sau đó. Khi cần thay thế, hãy cung cấp thao tác **rotate/update**, không thiết kế endpoint “đọc lại” giá trị gốc.

## 4. Dữ liệu suy ra: do hệ thống tính hoặc xác định

**Derived field** là trường có giá trị được hình thành từ dữ liệu khác hoặc từ quy tắc của hệ thống. Nó có thể được tính ngay khi tạo, cập nhật sau một sự kiện, hoặc tính động lúc đọc.

| Trường | Nguồn sự thật | Cách hình thành | Cần lưu ý |
|---|---|---|---|
| `customerId` | Principal đã xác thực | Rút ra từ danh tính/tenant được xác minh | Không lấy từ body không đáng tin |
| `createdAt` | Đồng hồ của server | Ghi thời điểm tạo | Múi giờ/độ chính xác thống nhất |
| `subtotalMinor` | Giá sản phẩm đáng tin + số lượng | Cộng các dòng hàng | Giá cần gắn với thời điểm chốt |
| `discountMinor` | Chính sách khuyến mại | Tính từ mã/điều kiện hợp lệ | Chống áp sai ưu đãi |
| `totalMinor` | Subtotal, giảm giá và các khoản phí | Công thức được công bố | Làm tròn và đơn vị tiền |
| `status` | Trạng thái nghiệp vụ | Máy trạng thái, sự kiện từ hệ thống liên quan | Tránh client tự chuyển trạng thái |
| `normalizedName` | `displayName` | Chuẩn hóa phục vụ tìm kiếm | Cần chính sách Unicode rõ ràng |
| `hasCredential` | Bản ghi/secret store | Đúng khi đã có secret được thiết lập | Không được suy ngược giá trị secret |

Ví dụ đơn hàng có hai dòng, giá lấy từ bảng giá server:

- Sản phẩm A: 2 × 150.000 đồng = 300.000 đồng.
- Phí giao: 30.000 đồng.
- Giảm giá hợp lệ: 20.000 đồng.
- Tổng thanh toán: 300.000 + 30.000 − 20.000 = **310.000 đồng**.

Client chỉ gửi mã sản phẩm, số lượng và dữ liệu cần thiết; server **tự tra giá, đánh giá quyền ưu đãi và tính tổng**. Nếu client gửi `totalMinor: 1`, server không được tin giá trị đó. Với tiền tệ, dùng số nguyên theo đơn vị tiền đã quy ước hoặc kiểu thập phân chính xác để tránh lỗi dấu phẩy động; thống nhất cách làm tròn và xử lý thuế/phí.

### Tính lại hay lưu ảnh chụp?

Có hai chiến lược khác nhau:

- **Giá trị động**: tính từ dữ liệu hiện tại, ví dụ số giỏ hàng chưa đặt, số thông báo chưa đọc. Giá trị có thể khác giữa các lần GET.
- **Giá trị chốt/snapshot**: tính và lưu tại thời điểm giao dịch, ví dụ `unitPriceMinor` và `totalMinor` của đơn đã xác nhận. Việc giá sản phẩm thay đổi ngày hôm sau không được tự động làm thay đổi hóa đơn cũ.

Đừng để một trường có lúc là “giá hiện tại”, có lúc là “giá chốt” mà không giải thích. Có thể phân biệt `estimatedTotalMinor` (ước tính có thể thay đổi) và `chargedTotalMinor` (đã chốt), hoặc thêm `pricedAt`/`calculatedAt`, kèm quy tắc nhất quán.

Một giá trị suy ra có thể trễ nếu đến từ xử lý bất đồng bộ. Ví dụ `paymentStatus` chỉ được cập nhật sau webhook từ đơn vị thanh toán. Hợp đồng cần mô tả trạng thái trung gian, điều kiện hoàn tất và độ trễ dự kiến theo SLA nếu có; không khẳng định thanh toán đã thành công chỉ vì request đã được tiếp nhận.

## 5. Trường có giá trị mặc định khác trường suy ra

Ba tình huống dễ bị đánh đồng:

| Khái niệm | Ai quyết định? | Ví dụ | Lưu ý |
|---|---|---|---|
| **Client truyền giá trị** | Client đề xuất, server kiểm tra | `quantity: 2` | Hợp lệ theo schema chưa chắc hợp lệ về quyền/nghiệp vụ |
| **Giá trị mặc định** (default) | Hợp đồng quy định khi client bỏ trống | `locale = "vi-VN"` nếu không gửi | Phải quy định rõ server có thật sự áp dụng không |
| **Giá trị suy ra** (derived) | Server tính từ quy tắc/nguồn dữ liệu | `totalMinor = subtotal + fee − discount` | Không cho client sửa nguồn sự thật ngoài phạm vi hợp lệ |

Ví dụ:

```json
{
  "type": "string",
  "enum": ["standard", "express"],
  "default": "standard"
}
```

Trong **JSON Schema**, `default` chủ yếu là **annotation**: bản thân keyword đó không bắt buộc validator thêm trường hay thay đổi dữ liệu đầu vào. Nếu muốn API tự điền `shippingSpeed = "standard"` khi thiếu, server phải triển khai hành vi này hoặc cấu hình công cụ phù hợp, đồng thời mô tả trong tài liệu.

Một giá trị mặc định không phải lúc nào cũng được trả lại nguyên trạng. Chẳng hạn client bỏ `locale`, server quyết định locale theo hồ sơ người dùng: đây là quy tắc **suy ra** (có thể ưu tiên thông tin hồ sơ), không đơn thuần gán hằng số.

## 6. OpenAPI biểu diễn readOnly và writeOnly như thế nào?

Trong **OpenAPI 3.1**, Schema Object dựa trên JSON Schema và hỗ trợ hai keyword:

- `readOnly: true`: thuộc tính dành cho **chiều phản hồi**; nếu cùng thuộc tính nằm trong danh sách `required`, yêu cầu hiện diện của thuộc tính được xét ở chiều response.
- `writeOnly: true`: thuộc tính dành cho **chiều yêu cầu**; nếu cùng thuộc tính nằm trong `required`, yêu cầu hiện diện được xét ở chiều request.
- Một thuộc tính **không được đồng thời** đặt cả `readOnly: true` và `writeOnly: true`.

Ví dụ schema dùng để mô tả một đối tượng tài khoản ở hai chiều:

```yaml
type: object
required:
  - id
  - email
  - password
  - createdAt
properties:
  id:
    type: string
    readOnly: true
  email:
    type: string
    format: email
  password:
    type: string
    minLength: 12
    writeOnly: true
  createdAt:
    type: string
    format: date-time
    readOnly: true
```

Khi dùng schema đó theo ngữ nghĩa OpenAPI, các trường read-only trong `required` không buộc client phải gửi trong request; trường write-only trong `required` không buộc server phải trả trong response. **Tuy nhiên, cách diễn giải và thực thi phụ thuộc vào bộ công cụ OpenAPI/validator đang dùng.** Keyword `readOnly` và `writeOnly` thuộc nhóm annotation của JSON Schema, không tự trở thành biện pháp kiểm soát ghi/đọc nếu chỉ chạy một JSON Schema validator chung.

Vì vậy cần tránh hai suy luận sai:

1. “Đánh dấu `readOnly: true` thì backend tự động từ chối client gán trường” — **không bảo đảm**.
2. “Đánh dấu `writeOnly: true` thì backend tự động xóa trường khỏi JSON response/log” — **không bảo đảm**.

Bộ kiểm tra HTTP, handler, serializer và cơ chế phân quyền phải thực thi quy tắc thật. Với các endpoint quan trọng, phân chia **request schema và response schema** thường làm quyền ghi/đọc rõ hơn, hạn chế phụ thuộc vào việc code generator diễn giải annotation.

## 7. Ví dụ API đơn hàng: request khác response

Xét thao tác tạo đơn:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "items": [
    {
      "productId": "prd_31A",
      "quantity": 2
    }
  ],
  "deliveryMethod": "ship",
  "paymentToken": "<one-time-provider-token>"
}
```

Các trường server **không yêu cầu client gửi**:

- `customerId`: lấy từ principal đã xác thực.
- `id`: server sinh.
- `status`: do máy trạng thái đơn hàng quyết định.
- `unitPriceMinor`, `subtotalMinor`, `shippingMinor`, `discountMinor` và `totalMinor`: do server định giá/tính toán.
- `createdAt`, `version`: do hệ thống phát sinh.

Giả sử giá tin cậy là 150.000 đồng mỗi sản phẩm, phí giao 30.000 đồng và ưu đãi đã đủ điều kiện giảm 20.000 đồng, phản hồi có thể là:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_9F2
Cache-Control: no-store

{
  "id": "ord_9F2",
  "customerId": "cus_7A1",
  "items": [
    {
      "productId": "prd_31A",
      "quantity": 2,
      "unitPriceMinor": 150000,
      "lineTotalMinor": 300000
    }
  ],
  "currency": "VND",
  "deliveryMethod": "ship",
  "subtotalMinor": 300000,
  "shippingMinor": 30000,
  "discountMinor": 20000,
  "totalMinor": 310000,
  "status": "pending_payment",
  "createdAt": "2026-11-27T09:30:00Z",
  "version": 1
}
```

`paymentToken` là trường chỉ ghi nên không xuất hiện trong phản hồi. `totalMinor` là dữ liệu do server suy ra; `id` và `version` là dữ liệu server quản lý. Trường `items[].quantity` xuất hiện ở cả hai chiều vì client được khai số lượng và server trả lại số lượng đã chấp nhận.

### Định nghĩa schema riêng theo chiều thao tác

Đoạn **OpenAPI 3.1** dưới đây minh họa các Schema Object cho `CreateOrderRequest` và `OrderResponse`; có thể đưa chúng vào `components.schemas` của một tài liệu OpenAPI hoàn chỉnh:

```yaml
CreateOrderRequest:
  type: object
  additionalProperties: false
  required: [items, deliveryMethod, paymentToken]
  properties:
    items:
      type: array
      minItems: 1
      maxItems: 50
      items:
        $ref: "#/components/schemas/OrderLineInput"
    deliveryMethod:
      type: string
      enum: [ship, pickup]
    paymentToken:
      type: string
      minLength: 1
      maxLength: 512
      writeOnly: true

OrderLineInput:
  type: object
  additionalProperties: false
  required: [productId, quantity]
  properties:
    productId:
      type: string
      minLength: 1
    quantity:
      type: integer
      minimum: 1
      maximum: 100

OrderResponse:
  type: object
  additionalProperties: false
  required:
    - id
    - customerId
    - items
    - currency
    - deliveryMethod
    - subtotalMinor
    - shippingMinor
    - discountMinor
    - totalMinor
    - status
    - createdAt
    - version
  properties:
    id:
      type: string
      readOnly: true
    customerId:
      type: string
      readOnly: true
    items:
      type: array
      items:
        $ref: "#/components/schemas/OrderLineOutput"
    currency:
      type: string
      enum: [VND]
      readOnly: true
    deliveryMethod:
      type: string
      enum: [ship, pickup]
    subtotalMinor:
      type: integer
      minimum: 0
      readOnly: true
    shippingMinor:
      type: integer
      minimum: 0
      readOnly: true
    discountMinor:
      type: integer
      minimum: 0
      readOnly: true
    totalMinor:
      type: integer
      minimum: 0
      readOnly: true
    status:
      type: string
      enum: [pending_payment, confirmed, cancelled]
      readOnly: true
    createdAt:
      type: string
      format: date-time
      readOnly: true
    version:
      type: integer
      minimum: 1
      readOnly: true

OrderLineOutput:
  type: object
  additionalProperties: false
  required: [productId, quantity, unitPriceMinor, lineTotalMinor]
  properties:
    productId:
      type: string
    quantity:
      type: integer
      minimum: 1
    unitPriceMinor:
      type: integer
      minimum: 0
      readOnly: true
    lineTotalMinor:
      type: integer
      minimum: 0
      readOnly: true
```

**Cách bảo đảm quyền ghi:** Request schema chỉ khai báo những thuộc tính client được phép gửi và dùng `additionalProperties: false` theo chính sách ví dụ. Như vậy `id`, `totalMinor` hoặc `customerId` trong request bị validator từ chối vì không nằm trong schema, không cần dựa riêng vào annotation `readOnly`. Response schema chỉ công bố các trường được phép trả, không có `paymentToken`.

**Lưu ý phạm vi ví dụ:** Tài liệu thực tế còn cần khai báo endpoint, xác thực, mã lỗi, `format` và quy tắc nghiệp vụ chi tiết. OpenAPI này mô tả hợp đồng trường; việc tính giảm giá, kiểm tra token thanh toán và điều kiện trạng thái vẫn thuộc logic server.

## 8. CREATE, PUT, PATCH và thao tác nghiệp vụ: quyền ghi thay đổi theo ngữ cảnh

Không nên kết luận “có trường trong GET thì chắc được gửi lại nguyên JSON đó trong PUT/PATCH”. Mỗi thao tác có một **tập thuộc tính cho phép ghi**:

| Thao tác | Client có thể gửi | Trường server quản lý | Ngữ nghĩa chính |
|---|---|---|---|
| `POST /v1/orders` | `items`, `deliveryMethod`, `paymentToken` | `id`, `customerId`, giá và tổng, trạng thái, timestamp | Tạo đơn và suy ra các giá trị ban đầu |
| `GET /v1/orders/{id}` | Không có body dữ liệu đơn | Server trả các trường người gọi được phép xem | Đọc biểu diễn của đơn |
| `PATCH /v1/orders/{id}` | Chỉ các trường được sửa, ví dụ `deliveryInstructions` trước khi xác nhận | Giá trị suy ra được tính lại nếu nguồn thay đổi | Cập nhật một phần trong phạm vi chính sách |
| `POST /v1/orders/{id}/cancel` | Thông tin cần cho lệnh hủy, ví dụ lý do | `status` do máy trạng thái thay đổi | Thực hiện hành động nghiệp vụ có điều kiện |
| `POST /v1/connections/{id}/rotate-secret` | Secret mới theo cơ chế cho phép | `hasCredential`, `updatedAt` | Xoay vòng giá trị write-only |

Với `PATCH`, cần phân biệt:

- **Thiếu trường**: thông thường giữ nguyên giá trị cũ, nếu sử dụng ngữ nghĩa cập nhật từng phần thích hợp.
- **Có trường với `null`**: có thể nghĩa là xóa giá trị, gán null hoặc không hợp lệ tùy định dạng PATCH và hợp đồng.
- **Có trường với `""` hoặc `[]`**: là giá trị thật, phải được kiểm tra ràng buộc; không mặc nhiên xem như thiếu.
- **Có trường read-only**: từ chối hoặc xử lý theo quy tắc đã công bố; không coi đây là yêu cầu hợp lệ để thay giá trị.

Đặc biệt, **JSON Merge Patch** (`application/merge-patch+json`, RFC 7396) dùng `null` để yêu cầu xóa thành viên object, trong khi **JSON Patch** (`application/json-patch+json`, RFC 6902) dùng các thao tác như `add`, `remove`, `replace`. Không nên áp cùng cách hiểu `null` cho hai chuẩn này. Việc cập nhật trường read-only bị cấm trong cả hai nếu chính sách không cho phép.

Một `PUT` mang ngữ nghĩa thay thế biểu diễn của tài nguyên đích theo hợp đồng endpoint, nhưng **không vì thế** client được gán `createdAt`, `id` hay `totalMinor`. Khi có các trường server-managed, hãy định nghĩa schema và hành vi PUT rõ ràng, hoặc cung cấp tài nguyên/endpoint cập nhật riêng nếu điều đó tránh nhầm lẫn.

### Trạng thái nên thay qua hành động có điều kiện

Không nên cho phép request bất kỳ gửi `"status": "confirmed"` để đánh dấu đã thanh toán. Thay vào đó, server nhận sự kiện đã xác minh từ nhà cung cấp thanh toán hoặc xử lý lệnh nghiệp vụ được ủy quyền. Trước khi chuyển trạng thái, cần kiểm tra điều kiện hiện tại, quyền thao tác và tính hợp lệ của sự kiện.

```mermaid
flowchart TD
  A["Client tạo đơn: items, paymentToken"] --> B["Xác thực người gọi"]
  B --> C["Kiểm tra schema của request"]
  C --> D["Tra giá, quy tắc ưu đãi, điều kiện giao hàng"]
  D --> E["Sinh id, customerId, totals, createdAt, status"]
  E --> F["Lưu giao dịch và version"]
  F --> G["Serialize response theo schema công khai"]
  G --> H["Client nhận giá trị đọc được; không có paymentToken"]
```

Sơ đồ minh họa luồng; hệ thống thanh toán thật có thể cần tách luồng tạo đơn, thanh toán và xử lý webhook, với cơ chế idempotency và đối soát riêng.

## 9. Những trường hợp biên thường làm sai hợp đồng

### 9.1. Client sửa trường server-managed bằng mass assignment

Một đoạn triển khai rủi ro:

```javascript
// Ví dụ KHÔNG an toàn: lấy toàn bộ JSON body để cập nhật bản ghi.
await orders.update(orderId, request.body);
```

Nếu payload chứa `customerId`, `status`, `isAdmin` hoặc `totalMinor`, các trường không được phép có thể bị ghi đè khi lớp persistence tự ánh xạ. Đây là lỗi **mass assignment/over-posting**.

Hướng xử lý là ánh xạ có danh sách cho phép, kiểm tra quyền theo người gọi và tái tính trường hệ thống:

```javascript
// Mã giả rút gọn; vẫn phải có validation, quyền và transaction.
const update = {
  deliveryInstructions: request.body.deliveryInstructions
};

await orders.updateEditableFields(orderId, principal, update);
```

Ngay cả khi dùng `additionalProperties: false` trong request schema, backend vẫn cần bảo đảm **validation được áp dụng thật** trước khi mapping và không có đường ghi khác bỏ qua quy tắc.

### 9.2. Client gửi response cũ làm request cập nhật

Giả sử GET trả `id`, `createdAt`, `version`, `totalMinor`. Một SDK sửa `deliveryInstructions` rồi gửi lại toàn bộ response có thể khiến API nhận thêm trường chỉ đọc. Nếu backend âm thầm bỏ qua, client dễ hiểu lầm; nếu backend cố ghi tất cả thì nguy hiểm.

Cách thiết kế tốt: SDK sinh **kiểu request riêng**, tài liệu có ví dụ request độc lập, server trả lỗi chỉ rõ trường không được cập nhật. Với ứng dụng cần tránh mất cập nhật, có thể dùng `ETag` và `If-Match`/version để phát hiện xung đột, thay vì cho phép sửa `version` trực tiếp.

### 9.3. Giá trị suy ra bị lỗi thời

Client xem `estimatedTotalMinor` trong giỏ hàng lúc 10:00, nhưng giá đổi lúc 10:01. Khi tạo đơn lúc 10:02, server phải tái định giá theo chính sách được công bố, trả giá chốt cho người dùng xác nhận nếu có thay đổi đáng kể. Không chấp nhận tổng tiền cũ chỉ vì nó từng được API trả về.

Nếu dữ liệu suy ra đến từ nhiều service và có độ trễ, tài liệu cần nói rõ lúc nào đọc được giá trị cuối cùng, lúc nào là dự kiến, và cơ chế đồng bộ/đối soát.

### 9.4. Server trả dữ liệu write-only do dùng serializer mặc định

Một object nội bộ có thể chứa `paymentToken` hoặc `passwordHash`. Nếu serialize nguyên object, endpoint GET vô tình rò rỉ dữ liệu dù schema có `writeOnly: true`. Cần dùng response DTO/danh sách cho phép và kiểm thử không xuất hiện các khóa bí mật. **Password hash cũng không nên công bố**, dù không phải mật khẩu gốc.

### 9.5. Null, chuỗi rỗng và giá trị bị che

Ba request sau có thể có nghĩa khác nhau:

```json
{}
```

```json
{"newPassword": null}
```

```json
{"newPassword": ""}
```

Khi đổi mật khẩu, hợp đồng có thể quy định thiếu `newPassword` nghĩa là không cập nhật; `null` hoặc chuỗi rỗng là không hợp lệ. Nếu một endpoint sử dụng quy tắc “null = xóa bí mật” thì phải yêu cầu xác thực/phân quyền tương ứng và ghi rõ, không mặc định áp dụng.

Không dùng giá trị che như `"********"` để đại diện cho secret chưa thay đổi trong request. Thay đổi bí mật là một thao tác nhạy cảm và nên có ngữ nghĩa riêng, rõ ràng.

### 9.6. Suy ra từ ngữ cảnh không đáng tin

Nếu `customerId` phải được suy từ access token thì server không được ưu tiên header `X-Customer-Id` hoặc trường body do client cung cấp. Với hệ thống multi-tenant, cần ràng buộc tenant và quyền truy cập trên mọi truy vấn dữ liệu.

Dữ liệu do hệ thống khác gửi đến cũng không tự động đáng tin: webhook, message queue và kết quả từ dịch vụ ngoài cần xác minh nguồn, chữ ký/xác thực, quyền và tính nhất quán trước khi cập nhật trường suy ra.

### 9.7. Dữ liệu suy ra phụ thuộc thời gian và quy tắc làm tròn

`createdAt` và `updatedAt` cần quy ước UTC hoặc offset rõ ràng, độ chính xác và ai cấp timestamp. Với giá và thuế, cần quy định tính theo từng dòng hay trên toàn đơn, thời điểm chốt tỷ giá nếu đa tiền tệ, thứ tự áp dụng giảm giá và xử lý làm tròn. Hai hệ thống tính khác thứ tự có thể cho ra tổng khác nhau dù cùng input.

## 10. Xử lý lỗi khi client gửi trường không được phép

Giả sử API tạo đơn nhận `totalMinor` do client tự gửi:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "items": [{"productId": "prd_31A", "quantity": 2}],
  "deliveryMethod": "ship",
  "paymentToken": "<one-time-provider-token>",
  "totalMinor": 1
}
```

Nếu request schema không cho thuộc tính này, API có thể trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-field",
  "title": "Dữ liệu yêu cầu không hợp lệ",
  "status": 422,
  "detail": "Một hoặc nhiều trường không được phép trong thao tác này.",
  "errors": [
    {
      "pointer": "/totalMinor",
      "code": "READ_ONLY_FIELD",
      "message": "Trường này do hệ thống quản lý."
    }
  ]
}
```

Trong ví dụ, `errors` là **extension do API tự định nghĩa** trên cấu trúc Problem Details (RFC 9457). Mã `422` là **lựa chọn của hợp đồng** cho payload hợp cú pháp nhưng sai quy tắc; một API khác có thể chọn `400 Bad Request` và vẫn đúng nếu công bố nhất quán. `pointer` dùng đường dẫn tương tự JSON Pointer để client xác định trường lỗi.

Không trả phản hồi chứa toàn bộ request hoặc giá trị `paymentToken` để “debug”. Với yêu cầu chưa được xác thực, chính sách có thể ưu tiên lỗi xác thực trước lỗi validation để tránh tiết lộ cấu trúc hoặc điều kiện nội bộ.

Nếu caller thiếu quyền thay đổi trạng thái nhưng request vẫn hợp schema, đó có thể là **403 Forbidden**; nếu thao tác hợp lệ về quyền nhưng xung đột trạng thái hiện tại, có thể là **409 Conflict**. Cần phân biệt lỗi schema, lỗi phân quyền và lỗi trạng thái nghiệp vụ vì client có hành động khắc phục khác nhau.

## 11. Cách triển khai ranh giới tin cậy ở backend

Một quy trình hợp lý cho endpoint tạo đơn:

1. Xác thực principal, xác định tenant và phạm vi quyền của người gọi.
2. Giới hạn kích thước body, parse JSON, validate **request schema** theo đúng operation.
3. Từ payload đã được chấp nhận, chọn **chỉ các trường client được ghi** như `items` và `deliveryMethod`; xử lý `paymentToken` bằng đường nhạy cảm.
4. Tra khách hàng/quyền sở hữu, danh mục sản phẩm, giá và chính sách từ nguồn tin cậy.
5. Tính các trường suy ra, sinh ID, timestamp và trạng thái khởi tạo; thực thi các ràng buộc nhất quán trong transaction phù hợp.
6. Lưu dữ liệu cần thiết; xử lý thanh toán theo luồng an toàn và có idempotency nếu có tác dụng phụ.
7. Tạo response từ **danh sách thuộc tính được phép trả**, không serialize toàn bộ entity nội bộ.
8. Kiểm tra response contract trong test/quan sát, không ghi bí mật vào log/tracing.

Mã giả minh họa tách quyền ghi và serialization:

```javascript
async function createOrder(request, principal) {
  const input = validateCreateOrderRequest(request.body);

  // Chỉ dùng danh tính do tầng xác thực cung cấp.
  const customerId = principal.customerId;

  // Tra giá trong hệ thống đáng tin; không nhận total từ input.
  const pricing = await priceOrder({
    customerId,
    items: input.items,
    deliveryMethod: input.deliveryMethod
  });

  const order = await orderRepository.create({
    customerId,
    items: pricing.lines,
    currency: pricing.currency,
    deliveryMethod: input.deliveryMethod,
    subtotalMinor: pricing.subtotalMinor,
    shippingMinor: pricing.shippingMinor,
    discountMinor: pricing.discountMinor,
    totalMinor: pricing.totalMinor,
    status: "pending_payment"
  });

  // Việc dùng token phải được bảo vệ khỏi retry tạo giao dịch trùng.
  await paymentWorkflow.acceptToken(order.id, input.paymentToken);

  // Chỉ xây trường công khai; không spread entity nội bộ.
  return {
    id: order.id,
    customerId: order.customerId,
    items: order.items.map((line) => ({
      productId: line.productId,
      quantity: line.quantity,
      unitPriceMinor: line.unitPriceMinor,
      lineTotalMinor: line.lineTotalMinor
    })),
    currency: order.currency,
    deliveryMethod: order.deliveryMethod,
    subtotalMinor: order.subtotalMinor,
    shippingMinor: order.shippingMinor,
    discountMinor: order.discountMinor,
    totalMinor: order.totalMinor,
    status: order.status,
    createdAt: order.createdAt,
    version: order.version
  };
}
```

Đây là **mã giả minh họa**, chưa phải một giao dịch thanh toán production: trong triển khai thực, không thể giả định bước lưu đơn và gọi dịch vụ thanh toán bên ngoài tạo thành một transaction nguyên tử. Cần thiết kế nhất quán với outbox/queue, trạng thái trung gian, idempotency và bù trừ khi lỗi để tránh tạo đơn đã lưu nhưng thanh toán ở trạng thái không rõ. Luôn kiểm soát log và dấu vết request của trường nhạy cảm.

## 12. Kiểm thử hợp đồng theo từng hướng trao đổi

Kiểm thử cần xác nhận cả **đầu vào được chấp nhận**, **đầu vào bị từ chối**, **giá trị suy ra đúng**, và **đầu ra không tiết lộ thông tin**.

| Ca kiểm thử | Dữ liệu/hành động | Kỳ vọng |
|---|---|---|
| Tạo đơn hợp lệ | Client chỉ gửi `items`, `deliveryMethod`, `paymentToken` | Server sinh ID, lấy customer từ principal, tính tổng, trả `201` |
| Cố tự gán `id` | Request thêm `id` | Bị từ chối theo request schema/chính sách |
| Cố sửa tổng tiền | Request thêm `totalMinor: 1` | Không làm thay đổi giá tính; phản hồi lỗi hợp đồng |
| Cố đổi trạng thái | PATCH thường gửi `status: "confirmed"` | Bị từ chối; chỉ thao tác/sự kiện được phép mới đổi trạng thái |
| Chỉ ghi | Request chứa `paymentToken` | Response, GET, log và thông báo lỗi không lộ token |
| Giá thay đổi | Sản phẩm tăng giá trước khi xác nhận đơn | Tính đúng theo thời điểm chốt, không tin tổng cũ của client |
| Giá đã chốt | Thay đổi bảng giá sau khi đơn hoàn tất | Tổng đã chốt không tự đổi ngoài quy trình điều chỉnh |
| Trường thiếu vs null | PATCH không gửi trường / gửi `null` | Xử lý đúng ngữ nghĩa format PATCH và schema |
| Cập nhật đồng thời | Hai client sửa cùng đơn | Có quy tắc phát hiện/giải quyết xung đột, tránh mất cập nhật |
| Khác tenant | Caller A thử gán `customerId` của B | Không thể thay đổi phạm vi tài nguyên của caller |
| API trả dư trường | Entity nội bộ chứa `paymentToken` hoặc `passwordHash` | Serializer chỉ trả trường theo response schema |
| Client phiên bản cũ | Server bổ sung metadata read-only mới | Đánh giá khả năng client bỏ qua trường lạ và kiểm thử tương thích |

Với dữ liệu tiền tệ, test cả trường hợp số lượng bằng 0, vượt giới hạn, áp giảm giá lớn hơn subtotal, giá trị rất lớn và tràn số ở runtime. Với dữ liệu bí mật, kiểm thử chủ động cả đường lỗi exception, log, tracing và xuất dữ liệu hỗ trợ vận hành; không chỉ kiểm tra response thành công.

## 13. Thay đổi hợp đồng và khả năng tương thích

Thêm thuộc tính mới có thể trông như một thay đổi nhỏ nhưng ảnh hưởng đến client:

| Thay đổi | Rủi ro | Cách đánh giá |
|---|---|---|
| Thêm trường chỉ đọc vào response | Client cũ có thể lỗi nếu không cho phép khóa lạ | Thử SDK và response validator cũ |
| Thêm trường write-only **bắt buộc** vào request | Client cũ không gửi sẽ bị từ chối | Cần versioning, giai đoạn chuyển tiếp hoặc giá trị thay thế |
| Chuyển trường đang cho client ghi thành read-only | Request cũ bị từ chối hoặc bỏ qua | Đây thường là thay đổi breaking |
| Chuyển trường read-only thành có thể ghi | Mở rộng bề mặt ghi, nguy cơ mass assignment | Đánh giá quyền, validation và kiểm soát dữ liệu |
| Thay công thức tính `totalMinor` | Client có thể nhận kết quả khác dù request giống nhau | Công bố thay đổi nghiệp vụ, cân nhắc lưu snapshot |
| Ngừng trả một trường suy ra | UI/SDK có thể còn phụ thuộc vào trường | Chính sách deprecation và migration |
| Thêm enum cho `status` | Client xử lý enum đóng có thể không hiểu | Thiết kế fallback và kiểm thử |
| Đổi cách diễn giải `null` hoặc thiếu trường | Có thể xóa nhầm dữ liệu hoặc làm sai default | Rà soát từng operation và migration |

**Sự tương thích theo hướng:** request đi từ client đến server; response đi từ server đến client. Có thể nới request theo cách không ảnh hưởng client cũ nhưng bổ sung trường response chưa chắc an toàn nếu client sinh từ schema với `additionalProperties: false`. Khi công bố OpenAPI, cần dùng đúng phiên bản, thử công cụ sinh SDK thực tế và ghi rõ nguồn phát sinh các trường server-managed.

Thay đổi công thức suy ra còn có vấn đề **ngữ nghĩa**, không chỉ schema: `totalMinor` vẫn là integer nhưng cách tính phí đã đổi có thể làm hệ thống đối soát sai. Hợp đồng nên mô tả nguồn giá, thời điểm tính và cách làm tròn quan trọng đối với các hệ thống tích hợp.

## 14. Tình huống thực hành

Một nhóm đang thiết kế API hồ sơ nhân viên:

```json
{
  "id": "emp_209",
  "displayName": "Nguyễn An",
  "workEmail": "an@example.test",
  "temporaryPassword": "<secret>",
  "departmentId": "dep_12",
  "departmentName": "Kỹ thuật",
  "createdAt": "2026-11-27T09:30:00Z",
  "lastLoginAt": null,
  "isActive": true
}
```

Hãy phân loại trường nào client được nhập khi tạo, trường nào chỉ đọc, trường nào chỉ ghi, và trường nào được suy ra. Một phương án hợp lý:

- `displayName`, `workEmail`: client được gửi nếu người gọi có quyền quản lý hồ sơ và giá trị qua validation.
- `temporaryPassword`: **write-only**, chỉ được gửi trong thao tác cho phép; không phản hồi và không lưu dạng rõ nếu là mật khẩu đăng nhập.
- `id`, `createdAt`, `lastLoginAt`: **read-only** với client thông thường; server cấp ID và timestamp, `lastLoginAt` có thể null khi chưa đăng nhập.
- `departmentId`: có thể do người quản trị gửi hoặc do hệ thống nhân sự gán; quyết định phụ thuộc hệ thống nguồn sự thật.
- `departmentName`: thường **suy ra** từ `departmentId` qua danh mục phòng ban; không nhận như thuộc tính ghi song song nếu dễ gây mâu thuẫn.
- `isActive`: dù biểu diễn là boolean, không nên mặc định cho client tự sửa. Có thể cung cấp thao tác kích hoạt/vô hiệu hóa với phân quyền chuyên biệt.

Điểm cần giải quyết là quyền theo **vai trò và từng thao tác**. Cùng trường `departmentId` có thể do người quản trị được ghi nhưng chỉ đọc đối với nhân viên. Không thể gói mọi trường hợp chỉ bằng một nhãn `readOnly` toàn cục nếu policy khác nhau theo role; cần kết hợp schema theo operation và kiểm tra authorization trong backend.

## 15. Checklist cho thiết kế trường chỉ đọc, chỉ ghi và suy ra

- [ ] Đã chỉ rõ trường nào thuộc quyền nhập của client, trường nào do server quản lý.
- [ ] Đã phân biệt hướng trao đổi (readOnly/writeOnly) với nguồn sự thật (derived/server-managed).
- [ ] Request và response schema phù hợp từng thao tác, không dựa hoàn toàn vào annotation để bảo vệ quyền ghi.
- [ ] Không có đường code mass assignment cho phép gán `id`, `status`, `totalMinor` hoặc trường đặc quyền.
- [ ] Trường write-only không xuất hiện trong response, exception, log, trace, dữ liệu hỗ trợ hoặc export ngoài ý muốn.
- [ ] Có quy tắc rõ cho trường thiếu, `null`, chuỗi rỗng và giá trị mặc định, đặc biệt khi PATCH.
- [ ] Trường suy ra xác định nguồn tin cậy, công thức, thời điểm tính, quy tắc làm tròn và cách cập nhật.
- [ ] Quyền thao tác và khả năng nhìn thấy tài nguyên được kiểm tra độc lập với schema.
- [ ] Có test cho client gửi thêm trường cấm và cho backend vô tình trả trường bí mật.
- [ ] Đã cân nhắc tương thích SDK, versioning, trạng thái đồng thời và sai lệch dữ liệu khi các hệ thống tích hợp.

Một hợp đồng trường dữ liệu tốt phải trả lời được **giá trị đến từ đâu, ai được phép thay đổi, và người gọi được phép nhìn thấy bao nhiêu**. Tách rõ trường do client khai báo, trường chỉ đọc, trường chỉ ghi và dữ liệu do hệ thống suy ra giúp bảo vệ tính toàn vẹn dữ liệu, hạn chế rò rỉ bí mật và làm cho ứng dụng tích hợp xử lý request/response nhất quán.

### Tài liệu tiêu chuẩn để đối chiếu

- **OpenAPI Specification 3.1 — Schema Object**, đặc biệt `readOnly` và `writeOnly`: https://spec.openapis.org/oas/v3.1.1.html
- **JSON Schema Draft 2020-12 — Validation**, nhóm keyword annotation `readOnly`, `writeOnly` và `default`: https://json-schema.org/draft/2020-12/json-schema-validation
- **RFC 7396 — JSON Merge Patch**: https://www.rfc-editor.org/rfc/rfc7396
- **RFC 6902 — JSON Patch**: https://www.rfc-editor.org/rfc/rfc6902
- **RFC 9457 — Problem Details for HTTP APIs**: https://www.rfc-editor.org/rfc/rfc9457
