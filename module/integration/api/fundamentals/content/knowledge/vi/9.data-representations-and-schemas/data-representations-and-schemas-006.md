# Phân biệt thuộc tính bắt buộc, thuộc tính tùy chọn và giá trị mặc định

## 1. Một trường không xuất hiện trong JSON có nghĩa là gì?

Giả sử ứng dụng bán hàng gọi API tạo đơn. Người dùng chọn hai sản phẩm nhưng không chọn loại giao hàng. Backend có thể áp dụng loại giao hàng tiêu chuẩn; tuy nhiên, nếu khách không gửi `currency`, server có nên tự suy ra VND từ vị trí mạng không? Và khi client gửi `"note": null`, đó là yêu cầu xóa ghi chú, ghi chú chưa được nhập, hay một giá trị không hợp lệ?

Những câu hỏi này không thể trả lời chỉ bằng cách quan sát JSON. Hai hệ thống cần thống nhất **hợp đồng schema**: thuộc tính nào buộc có mặt, thuộc tính nào có thể vắng mặt, giá trị `null` có được phép hay không, và server/client xử lý thế nào khi không nhận một giá trị.

Bài học thuộc chương **Biểu diễn dữ liệu và hợp đồng schema** trong `INTEGRATION_API_FUNDAMENTALS`. Trong module xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, việc phân biệt các thuộc tính này liên quan trực tiếp đến cấu trúc request–response, validation, mã lỗi HTTP, bảo mật, độ tin cậy, hiệu năng, tiến hóa phiên bản và khả năng tương thích.

Sau bài này, người học có thể:

1. Phân biệt **required (bắt buộc hiện diện)**, **optional (có thể vắng mặt)**, **nullable (cho phép JSON null)** và **default (giá trị mặc định được mô tả hoặc áp dụng)**.
2. Viết schema JSON Schema/OpenAPI thể hiện chính xác các ràng buộc trên, kể cả object lồng và trường có điều kiện.
3. Thiết kế hành vi request, response, POST, PUT, PATCH khi trường bị bỏ qua hoặc có `null`.
4. Nêu rõ server hay client **thực sự áp dụng default**, ở thời điểm nào và cách kiểm thử.
5. Đánh giá rủi ro bảo mật, tương thích phiên bản và lỗi nghiệp vụ nếu ngữ nghĩa trường không được công bố rõ.

## 2. Bốn khái niệm không được đánh đồng

### 2.1. Thuộc tính bắt buộc (*required*)

Một thuộc tính **bắt buộc** nghĩa là key tương ứng **phải xuất hiện** trong object đang được kiểm tra theo schema. Trong JSON Schema, điều này được biểu diễn bằng danh sách `required` ở **cấp object chứa thuộc tính**, không phải bằng một cờ `required: true` đặt bên trong property.

Ví dụ:

```json
{
  "type": "object",
  "required": ["customerId"],
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 1
    }
  }
}
```

Input `{}` không hợp lệ vì thiếu key `customerId`. Input `{"customerId":null}` cũng không hợp lệ, nhưng **vì sai kiểu `string`**, không phải vì thiếu key. Input `{"customerId":""}` có key nhưng không đạt `minLength: 1`.

**Required chỉ kiểm tra sự hiện diện; giá trị hợp lệ còn phụ thuộc các ràng buộc khác.**

### 2.2. Thuộc tính tùy chọn (*optional*)

Một thuộc tính **tùy chọn** có thể vắng mặt. Nếu có mặt, nó vẫn phải hợp lệ theo schema của chính thuộc tính đó.

```json
{
  "type": "object",
  "properties": {
    "giftWrap": {
      "type": "boolean"
    }
  }
}
```

Với schema này:

- `{}` hợp lệ vì `giftWrap` không bắt buộc.
- `{"giftWrap":false}` hợp lệ.
- `{"giftWrap":true}` hợp lệ.
- `{"giftWrap":null}` **không hợp lệ** vì `null` không phải boolean.

Không gửi trường khác với gửi một giá trị không đúng kiểu. Client cũng không nên diễn giải một thuộc tính tùy chọn là “server chắc chắn sẽ điền nó” nếu hợp đồng chưa nêu hành vi.

### 2.3. Giá trị nullable (*cho phép null*)

Trong JSON, `null` là một giá trị cụ thể. Trường **nullable** là trường mà schema cho phép giá trị đó.

Với JSON Schema 2020-12 và OpenAPI 3.1 dùng cú pháp dựa trên JSON Schema:

```json
{
  "type": "object",
  "properties": {
    "note": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  }
}
```

Cả `{}`, `{"note":"Giao giờ hành chính"}` và `{"note":null}` đều hợp lệ. Tuy nhiên, **ba trường hợp có thể mang ý nghĩa nghiệp vụ khác nhau**.

Nếu muốn trường bắt buộc phải hiện diện nhưng vẫn được phép nhận null:

```json
{
  "type": "object",
  "required": ["middleName"],
  "properties": {
    "middleName": {
      "type": ["string", "null"]
    }
  }
}
```

`{}` không hợp lệ, trong khi `{"middleName":null}` hợp lệ. Đây là ví dụ cho thấy **required và nullable là hai trục độc lập**.

### 2.4. Giá trị mặc định (*default*)

Giá trị mặc định là giá trị được **định nghĩa để sử dụng trong một tình huống thiếu giá trị**, theo quy tắc của hệ thống hoặc thư viện. Trong JSON Schema, keyword `default` là **annotation**: nó mô tả giá trị đề xuất, nhưng **quá trình validation chuẩn không tự thêm key hoặc thay đổi dữ liệu đầu vào**.

Ví dụ:

```json
{
  "type": "object",
  "properties": {
    "deliveryPriority": {
      "type": "string",
      "enum": ["STANDARD", "EXPRESS"],
      "default": "STANDARD"
    }
  }
}
```

Với schema này, `{}` **vẫn là một object hợp lệ không có `deliveryPriority`**. Validator JSON Schema không được mặc định xem việc chèn `"deliveryPriority":"STANDARD"` là một tác dụng bắt buộc của `default`. Nếu API muốn áp dụng mặc định khi client bỏ trường, **server phải triển khai và công bố hành vi đó** hoặc sử dụng công cụ thực sự hỗ trợ điền default theo cấu hình rõ ràng.

> Quy tắc nhớ nhanh: **`required` nói key có phải xuất hiện không; `type` nói giá trị được phép là gì; `default` mô tả giá trị dự kiến khi không có đầu vào theo một quy ước, chứ không tự bảo đảm thao tác điền giá trị xảy ra.**

## 3. Bảng sự khác nhau giữa thiếu trường, null và giá trị hợp lệ

Xét request có trường `note` tùy chọn, có thể là string hoặc null, và trường `deliveryPriority` tùy chọn nhưng **không nullable**:

| Input | Có key `note`? | Giá trị `note` | Có thể hợp lệ? | Điểm cần hiểu |
|---|---:|---|---|---|
| `{}` | Không | Vắng mặt | Có | Không phải `note = null`. |
| `{"note":null}` | Có | `null` | Có nếu cho phép null | Có thể được hợp đồng hiểu là “không có ghi chú” hoặc “xóa ghi chú” tùy thao tác. |
| `{"note":""}` | Có | String rỗng | Có nếu không cấm rỗng | Không tự tương đương null; cần quy tắc business. |
| `{"note":"Giao sau 18h"}` | Có | String có nội dung | Có nếu thỏa validation | Giá trị rõ ràng từ client. |
| `{"deliveryPriority":null}` | Có | `null` | Không | Schema chỉ cho phép `STANDARD` hoặc `EXPRESS`. |
| `{"deliveryPriority":"STANDARD"}` | Có | String trong enum | Có | Client đã yêu cầu rõ giá trị đó. |
| `{"deliveryPriority":"SAME_DAY"}` | Có | String ngoài enum | Không | Không được ngầm chọn default để bỏ qua lỗi. |

Các giá trị `false`, `0`, `""`, `[]` và `{}` đều **khác JSON null và khác không có key**. Đặc biệt trong code xử lý request, cách kiểm tra kiểu “nếu giá trị falsy thì điền default” có thể vô tình thay **`false` bằng `true`**, **`0` bằng 20** hoặc bỏ ý định xóa một danh sách của người dùng.

Ví dụ pseudocode sai:

```text
if not request.giftWrap:
    request.giftWrap = true
```

Điều kiện trên có thể coi cả `false` và trường vắng mặt như nhau. Cách xử lý hợp đồng rõ hơn:

```text
if key "giftWrap" is absent:
    effectiveGiftWrap = false
else:
    validate request.giftWrap is boolean
    effectiveGiftWrap = request.giftWrap
```

Không dùng một phép kiểm tra truthy/falsy để quyết định key có tồn tại hay không.

## 4. Ví dụ JSON Schema đầy đủ cho request tạo đơn hàng

Dưới đây là ví dụ **JSON Schema Draft 2020-12** cho `POST /v1/orders`. Schema dùng `required`, `properties`, `type`, `enum` và `default`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CreateOrderRequest",
  "type": "object",
  "required": ["customerId", "currency", "items"],
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["productId", "quantity"],
        "properties": {
          "productId": {
            "type": "string",
            "minLength": 1
          },
          "quantity": {
            "type": "integer",
            "minimum": 1
          }
        },
        "additionalProperties": false
      }
    },
    "deliveryPriority": {
      "type": "string",
      "enum": ["STANDARD", "EXPRESS"],
      "default": "STANDARD"
    },
    "giftWrap": {
      "type": "boolean",
      "default": false
    },
    "note": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  },
  "additionalProperties": false
}
```

### 4.1. Đọc hợp đồng từng thuộc tính

| Trường | Bắt buộc? | Cho phép null? | Default mô tả | Ngữ nghĩa được API giả định |
|---|---:|---:|---|---|
| `customerId` | Có | Không | Không | Xác định khách được phép tạo đơn. |
| `currency` | Có | Không | Không | Client phải xác định đơn vị tiền, không đoán theo IP/locale. |
| `items` | Có | Không | Không | Phải có ít nhất một phần tử hợp lệ. |
| `items[].productId` | Có trong từng phần tử | Không | Không | Phải định danh sản phẩm. |
| `items[].quantity` | Có trong từng phần tử | Không | Không | Phải là số nguyên từ 1 trở lên. |
| `deliveryPriority` | Không | Không | `STANDARD` | Server có thể áp dụng `STANDARD` khi bỏ trường nếu hợp đồng quy định. |
| `giftWrap` | Không | Không | `false` | Server có thể chọn không gói quà nếu không có lựa chọn. |
| `note` | Không | Có | Không | Nếu có, chỉ chấp nhận string tối đa 500 ký tự hoặc null. |

**Lưu ý:** `additionalProperties: false` giúp chặn những key không được công bố ở ví dụ, nhưng cũng làm schema chặt hơn khi bổ sung trường mới. Việc chọn chế độ từ chối trường lạ hay chấp nhận mở rộng cần dựa vào chính sách an toàn và tương thích của API; không mặc định dùng một lựa chọn cho tất cả hợp đồng.

### 4.2. Những input hợp lệ

Một request tối thiểu hợp lệ về schema:

```json
{
  "customerId": "c_17",
  "currency": "VND",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ]
}
```

Một request nêu rõ các trường tùy chọn:

```json
{
  "customerId": "c_17",
  "currency": "VND",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ],
  "deliveryPriority": "EXPRESS",
  "giftWrap": false,
  "note": null
}
```

Việc `giftWrap` xuất hiện với giá trị `false` có thể quan trọng đối với audit: client chủ động không chọn gói quà khác với trường hợp khách chưa đưa ra lựa chọn và server tự áp dụng default. Nếu nghiệp vụ cần phân biệt, hệ thống phải lưu thêm nguồn gốc quyết định; chỉ nhìn giá trị effective `false` là không đủ.

### 4.3. Những input không hợp lệ và lý do

| Input rút gọn | Lý do không hợp lệ |
|---|---|
| `{"customerId":"c_17","items":[...]}` | Thiếu `currency` bắt buộc. |
| `{"currency":"VND","items":[...]}` | Thiếu `customerId` bắt buộc. |
| `{"customerId":null,"currency":"VND","items":[...]}` | Có key `customerId` nhưng sai kiểu. |
| `{"customerId":"c_17","currency":"VND","items":[]}` | `items` không đạt `minItems: 1`. |
| `{"customerId":"c_17","currency":"VND","items":[{"productId":"p_204"}]}` | Thiếu `quantity` trong phần tử mảng. |
| `{"customerId":"c_17","currency":"VND","items":[{"productId":"p_204","quantity":0}]}` | `quantity` nhỏ hơn mức tối thiểu. |
| `{"customerId":"c_17","currency":"VND","items":[{"productId":"p_204","quantity":1}],"giftWrap":null}` | `giftWrap` không nullable. |
| Có thêm `"isAdmin":true` | `additionalProperties: false` từ chối trường chưa khai báo. |

Một request đạt JSON Schema **chưa chắc được chấp nhận về nghiệp vụ**: `customerId` có thể không thuộc người gọi, sản phẩm có thể ngừng bán, tồn kho không đủ hoặc giá không hợp lệ. Schema validation là một tầng của hợp đồng, không thay thế **authentication, authorization và domain rules**.

## 5. Default trong schema không phải hành vi tự động của máy chủ

### 5.1. Phân biệt tài liệu, validator và nghiệp vụ

Ba bước độc lập:

1. **Khai báo schema:** `"default":"STANDARD"` thông báo giá trị mặc định được đề xuất cho `deliveryPriority`.
2. **Validation:** kiểm tra key nếu có, kiểu và enum; việc thiếu key không khiến validator tự chèn `STANDARD`.
3. **Xử lý request:** server **nếu hợp đồng quy định** sẽ áp dụng `STANDARD` khi key vắng mặt, sau đó dùng kết quả đó để tính phí và lưu đơn.

Một số framework có thể được cấu hình để tự chèn default khi deserialize/validate; một số thì không. **Đừng dựa vào giả định công cụ đã làm thay công việc này**. Cần test request thiếu trường và kiểm tra dữ liệu cuối cùng mà hệ thống ghi.

### 5.2. Bảng quyết định default của API

Với `deliveryPriority` kiểu string enum:

| Input | Hành vi ví dụ của API | Vì sao? |
|---|---|---|
| Không có key | Áp dụng `STANDARD` ở server | Hợp đồng công bố default khi vắng mặt. |
| `"deliveryPriority":"STANDARD"` | Dùng `STANDARD` | Giá trị hợp lệ do client gửi. |
| `"deliveryPriority":"EXPRESS"` | Dùng `EXPRESS` | Giá trị hợp lệ do client gửi. |
| `"deliveryPriority":null` | Từ chối validation | Không nullable; không dùng null làm tín hiệu fallback. |
| `"deliveryPriority":"OVERNIGHT"` | Từ chối validation | Không nằm trong enum; không sửa lặng lẽ thành STANDARD. |

Quy tắc hợp đồng cần nói rõ **vắng mặt** mới kích hoạt default, hay một trường hợp khác được phép. Những “fallback thông minh” như null, chuỗi rỗng và giá trị lạ đều mặc định sang STANDARD có thể che giấu lỗi client hoặc thay đổi ý định nghiệp vụ.

### 5.3. Default ở client và default ở server có thể khác nhau

Một form UI có thể hiển thị `STANDARD` là lựa chọn mặc định. Client có thể gửi rõ `"deliveryPriority":"STANDARD"`, hoặc bỏ trường và để server áp dụng. Cả hai cách có thể tạo cùng trạng thái đơn nếu được thiết kế như vậy.

Nhưng nếu một client cũ mặc định `STANDARD` còn server đổi default thành `EXPRESS`, client **gửi rõ STANDARD** vẫn giữ hành vi cũ; client **bỏ trường** có thể bị đổi hành vi. Do đó, nguồn mặc định và cách client gửi dữ liệu là một phần của **khả năng tương thích nghiệp vụ**, không chỉ của schema.

### 5.4. Default có điều kiện cần mô tả thêm

Ví dụ, phương thức vận chuyển mặc định có thể phụ thuộc địa chỉ và loại hàng. Một trường `default` tĩnh không đủ mô tả quy tắc “nếu địa chỉ thuộc miền đảo thì chọn phương án khác”. Nên ghi rõ ở tài liệu nghiệp vụ hoặc API contract, trả giá trị thực tế đã chọn trong response, và không để client tự đoán kết quả.

Với tiền, đơn vị tiền, quyền truy cập hoặc lựa chọn có ảnh hưởng pháp lý, thường nên **yêu cầu lựa chọn tường minh** hơn là âm thầm lấy default theo môi trường. Không phải default nào cũng an toàn.

## 6. Mỗi thao tác HTTP có ngữ nghĩa thiếu trường khác nhau

### 6.1. POST tạo mới: thiếu trường có thể kích hoạt default

Một request tối thiểu:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json

{
  "customerId": "c_17",
  "currency": "VND",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ]
}
```

Nếu hợp đồng server quy định `deliveryPriority` mặc định STANDARD và `giftWrap` mặc định false, response có thể công bố **giá trị thực tế được lưu**:

```http
HTTP/1.1 201 Created
Location: /v1/orders/o_204
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "o_204",
  "status": "CREATED",
  "customerId": "c_17",
  "currency": "VND",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ],
  "deliveryPriority": "STANDARD",
  "giftWrap": false,
  "totalAmount": 350000
}
```

Response có `deliveryPriority` và `giftWrap` **không phải vì JSON Schema tự chèn**, mà vì server đã chọn áp dụng và công bố giá trị theo hợp đồng. Các trường `id`, `status` và `totalAmount` là dữ liệu do server quản lý, không được mặc nhiên cho client tạo/sửa.

### 6.2. PUT thay thế tài nguyên: thiếu trường không tự có nghĩa “giữ nguyên”

PUT mang ngữ nghĩa tạo hoặc thay thế trạng thái của **tài nguyên đích** theo biểu diễn được gửi. Nếu một thuộc tính không được gửi trong request PUT, client không nên mặc định server sẽ giữ giá trị cũ như PATCH.

Ví dụ tài nguyên cấu hình:

```http
PUT /v1/preferences/me HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "locale": "vi-VN",
  "theme": "dark"
}
```

Hợp đồng phải quy định `notificationsEnabled` có bắt buộc trong biểu diễn PUT không và server xử lý thiếu trường thế nào (từ chối, đưa về mặc định, v.v.). **Không dùng PUT như phép hợp nhất từng trường ngầm** rồi gọi đó là ngữ nghĩa chuẩn. Đối với response có những trường server quản lý không được client gửi, cần xây schema request PUT riêng và nói rõ cách xác định trạng thái sau thay thế.

### 6.3. PATCH cập nhật từng phần: thiếu trường thường nghĩa là không thay đổi

Với **JSON Merge Patch** (`application/merge-patch+json`), trường không xuất hiện trong tài liệu patch được giữ nguyên theo quy tắc định dạng; trường có giá trị `null` **loại bỏ member** khỏi object theo RFC 7396.

Giả sử đơn đã có `note`:

```json
{
  "id": "o_204",
  "note": "Gọi trước khi giao",
  "giftWrap": true
}
```

PATCH chỉ sửa ghi chú:

```http
PATCH /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "order-o_204-v2"

{"note":"Giao giờ hành chính"}
```

Theo Merge Patch, `giftWrap` không thay đổi. Nếu gửi `{"note":null}`, trường `note` bị loại bỏ theo định dạng. Điều này **không đồng nhất** với việc trong một POST tạo đơn, `note: null` có thể chỉ nghĩa “chưa có ghi chú”. Cùng hình dạng JSON có thể mang ngữ nghĩa khác nhau vì **method và media type khác nhau**.

Với **JSON Patch** (`application/json-patch+json`), có thể dùng operation `replace` để đặt giá trị null nếu schema cho phép:

```json
[
  {"op": "replace", "path": "/note", "value": null}
]
```

Trong JSON Patch, đây là một phép thay giá trị thành null, **không phải thao tác `remove`**. Nếu muốn xóa, dùng `{"op":"remove","path":"/note"}` theo quy tắc path tồn tại của RFC 6902.

### 6.4. GET response: thuộc tính có thể vắng mặt vì quyền hoặc trạng thái

Một response có thể bỏ `trackingNumber` khi chưa tạo vận đơn, hoặc chỉ công bố `paymentSummary` khi caller đủ quyền. API phải mô tả:

- Thuộc tính response luôn có mặt hay chỉ xuất hiện ở một số trạng thái?
- Vắng mặt nghĩa “không có”, “không áp dụng”, “không được phép biết” hay “chưa tính xong”?
- Nếu dùng `null`, ý nghĩa của null khác gì với thuộc tính vắng mặt?
- Giá trị default có thực sự nằm trong response, hay chỉ là một giá trị mà client nên hiển thị khi thiếu?

Khi một response có `"trackingNumber": null`, client phải hiểu theo **hợp đồng đã công bố**; JSON không tự diễn đạt tất cả lý do vì sao giá trị là null.

## 7. Required trong request và required trong response không nhất thiết giống nhau

Không nên dùng một schema chung cho mọi thao tác rồi mặc định cùng danh sách `required` và cùng quyền ghi. Ví dụ:

| Trường | `POST /orders` request | `GET /orders/{id}` response | Vì sao? |
|---|---|---|---|
| `customerId` | Required | Required nếu contract công bố | Client xác định khách, server xác minh quyền. |
| `currency` | Required | Required | Tránh đơn vị tiền ngầm không an toàn. |
| `items` | Required | Required | Cần danh sách hàng hợp lệ và biểu diễn thống nhất. |
| `deliveryPriority` | Optional, server áp dụng default | Required sau khi tạo trong ví dụ | Server đã xác định một giá trị hiệu lực. |
| `giftWrap` | Optional, server áp dụng default | Required sau khi tạo trong ví dụ | Server đã chốt lựa chọn hiệu lực. |
| `note` | Optional, nullable | Optional/nullable theo quy tắc response | Ghi chú có thể vắng mặt hoặc bị xóa. |
| `id` | Không cho client ghi | Required | Server cấp định danh. |
| `status` | Không cho client ghi | Required | Server sở hữu trạng thái nghiệp vụ. |
| `totalAmount` | Không cho client ghi | Required nếu đã tính xong | Không cho client tự ghi tiền phải trả. |

Một **response schema** có thể dùng:

```json
{
  "type": "object",
  "required": ["id", "status", "currency", "items", "deliveryPriority", "giftWrap"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string"},
    "currency": {"type": "string"},
    "items": {"type": "array"},
    "deliveryPriority": {"type": "string"},
    "giftWrap": {"type": "boolean"},
    "note": {"type": ["string", "null"]}
  }
}
```

Đây chỉ là phần schema minh họa; muốn kiểm tra thực tế cần khai báo đầy đủ các cấu trúc lồng và các kiểu trạng thái. Ý chính là **“request optional” không kéo theo “response optional”**. Server có thể hoàn thiện các trường trước khi trả representation. Ngược lại, response có trường chỉ đọc không có nghĩa client được gửi nó trong request.

### readOnly và writeOnly trong OpenAPI

OpenAPI cung cấp các annotation như `readOnly` và `writeOnly` để diễn đạt khả năng xuất hiện của property theo hướng giao tiếp. Ví dụ, `id` do server cấp là read-only; `password` gửi lúc tạo tài khoản có thể write-only và không được trả về.

Tuy nhiên, khi dùng `required` cùng `readOnly`/`writeOnly`, phải hiểu theo **ngữ nghĩa của phiên bản OpenAPI đang sử dụng** và không đồng nhất một schema chung với chính sách an toàn. Việc backend chỉ định `readOnly` trong tài liệu **không ngăn client độc hại gửi trường đó**. Server vẫn phải kiểm tra danh sách trường được phép ghi.

Một cách thường rõ ràng hơn là định nghĩa **CreateOrderRequest**, **UpdateOrderRequest** và **OrderResponse** tách biệt, tái sử dụng schema con khi thích hợp.

## 8. OpenAPI 3.0 và OpenAPI 3.1: chú ý cú pháp nullable

Trong OpenAPI **3.1**, Schema Object dựa trên JSON Schema 2020-12, nên cho phép kiểu hợp như:

```yaml
note:
  type:
    - string
    - "null"
  maxLength: 500
```

Trong **OpenAPI 3.0**, cú pháp thường dùng để diễn đạt nullable là:

```yaml
note:
  type: string
  nullable: true
  maxLength: 500
```

Không copy `nullable: true` từ một tài liệu OAS 3.0 sang OAS 3.1 rồi giả định mọi validator JSON Schema 2020-12 đều diễn giải nó giống nhau. `nullable` không phải keyword validation chuẩn của JSON Schema 2020-12.

### Minh họa OpenAPI 3.1 cho request tạo đơn

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo đơn hàng
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required:
                - customerId
                - currency
                - items
              properties:
                customerId:
                  type: string
                  minLength: 1
                currency:
                  type: string
                  enum: [VND, USD]
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [productId, quantity]
                    properties:
                      productId:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
                deliveryPriority:
                  type: string
                  enum: [STANDARD, EXPRESS]
                  default: STANDARD
                giftWrap:
                  type: boolean
                  default: false
                note:
                  type: [string, "null"]
      responses:
        "201":
          description: Đơn hàng đã được tạo
          headers:
            Location:
              description: URI của đơn hàng vừa tạo
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
        "400":
          description: Request không hợp lệ
```

Đây là **ví dụ cấu trúc tối giản** để tập trung vào `required`, `type` và `default`, chưa phải hợp đồng Orders API hoàn thiện. Phải bổ sung schema response thực tế, quyền truy cập, lỗi, giới hạn kích thước, idempotency và các quy tắc nghiệp vụ trước khi triển khai.

Lưu ý quan trọng: `requestBody.required: true` trong OpenAPI nói rằng **request body phải có**, khác với `schema.required` nói **các property nào phải có trong object của body**.

## 9. Trường bắt buộc có điều kiện: không phải mọi quy tắc đều áp dụng vô điều kiện

Một số thuộc tính chỉ bắt buộc khi trường khác có giá trị cụ thể. Ví dụ:

- Nếu `deliveryMethod = "DELIVERY"`, cần `deliveryAddress`.
- Nếu `deliveryMethod = "PICKUP"`, không cần địa chỉ giao hàng nhưng có thể cần `pickupPointId`.

Không nên đưa `deliveryAddress` và `pickupPointId` vào `required` vô điều kiện, vì sẽ buộc client gửi cả hai ngay cả khi chỉ chọn một hình thức giao nhận.

JSON Schema có thể dùng `if`/`then` để mô tả phụ thuộc:

```json
{
  "type": "object",
  "required": ["deliveryMethod"],
  "properties": {
    "deliveryMethod": {
      "type": "string",
      "enum": ["DELIVERY", "PICKUP"]
    },
    "deliveryAddress": {
      "type": "object",
      "required": ["city", "country"],
      "properties": {
        "city": {"type": "string", "minLength": 1},
        "country": {"type": "string", "minLength": 2}
      }
    },
    "pickupPointId": {
      "type": "string",
      "minLength": 1
    }
  },
  "allOf": [
    {
      "if": {
        "properties": {"deliveryMethod": {"const": "DELIVERY"}},
        "required": ["deliveryMethod"]
      },
      "then": {"required": ["deliveryAddress"]}
    },
    {
      "if": {
        "properties": {"deliveryMethod": {"const": "PICKUP"}},
        "required": ["deliveryMethod"]
      },
      "then": {"required": ["pickupPointId"]}
    }
  ]
}
```

Schema trên **yêu cầu** địa chỉ trong trường hợp DELIVERY và điểm lấy hàng trong trường hợp PICKUP; nó **chưa cấm** client gửi thêm trường của phương án còn lại. Nếu doanh nghiệp muốn loại trừ các trường không liên quan, cần bổ sung ràng buộc thích hợp hoặc kiểm tra nghiệp vụ.

### Các quy tắc phụ thuộc khác

- `dependentRequired` có thể diễn đạt: khi có một property thì phải có thêm những property khác.
- `oneOf` hữu ích khi mô hình có các biến thể loại trừ nhau và mỗi biến thể có schema rõ.
- `minProperties`, `minItems`, `minLength` bảo đảm giá trị có nội dung đủ mức, không chỉ “có key”.
- Ràng buộc quan hệ nghiệp vụ như “ngày giao không trước ngày tạo” hoặc “người mua có quyền dùng địa chỉ” có thể cần validation ở server, vì JSON Schema không có ngữ nghĩa nghiệp vụ cho dữ liệu từ database.

**Đừng dùng default để né các điều kiện bắt buộc.** Nếu `deliveryMethod` thiếu và không có lựa chọn an toàn, API nên từ chối thay vì tự chọn DELIVERY rồi yêu cầu địa chỉ mà client không có ý định cung cấp.

## 10. Sơ đồ quyết định cho một trường trong request

```mermaid
flowchart TD
    A[Đọc object request] --> B{Key có xuất hiện không?}
    B -- Không --> C{Required trong ngữ cảnh này?}
    C -- Có --> D[Từ chối thiếu trường]
    C -- Không --> E{API có quy tắc default khi thiếu?}
    E -- Có --> F[Server áp dụng default theo hợp đồng]
    E -- Không --> G[Giữ trạng thái không cung cấp]
    B -- Có --> H{Giá trị là null?}
    H -- Có --> I{Schema cho phép null?}
    I -- Không --> J[Từ chối sai kiểu]
    I -- Có --> K[Áp dụng ngữ nghĩa null theo operation]
    H -- Không --> L{Đúng kiểu, enum và ràng buộc?}
    L -- Không --> M[Từ chối validation]
    L -- Có --> N[Áp dụng giá trị client cung cấp]
    F --> O[Kiểm tra quyền và quy tắc nghiệp vụ]
    G --> O
    K --> O
    N --> O
    O --> P{Bất biến và quyền hợp lệ?}
    P -- Không --> Q[Từ chối nghiệp vụ]
    P -- Có --> R[Ghi theo giao dịch và trả kết quả]
```

Sơ đồ là một **mô hình ra quyết định** cho hợp đồng request, không phải cơ chế mà mọi thư viện JSON tự thực hiện. Ở bước `K`, ý nghĩa của null phụ thuộc vào POST/PUT/PATCH và media type; JSON Merge Patch có ngữ nghĩa xóa khác với một JSON request tạo mới.

## 11. Validation, mã lỗi HTTP và phản hồi có cấu trúc

Server cần kiểm tra ít nhất ba lớp:

1. **Cú pháp:** body là JSON hợp lệ, `Content-Type` được hỗ trợ.
2. **Schema:** required, type, nullable, enum, độ dài, phạm vi số, cấu trúc lồng và ràng buộc điều kiện.
3. **Nghiệp vụ và quyền:** người dùng có được phép tạo đơn cho `customerId`, sản phẩm có còn bán, tổng tiền có hợp lệ, các bất biến có được bảo vệ?

Các mã trạng thái thường được dùng:

| Status | Tình huống minh họa | Hành vi client |
|---|---|---|
| `400 Bad Request` | JSON sai cú pháp hoặc request không đáp ứng cú pháp được API quy định | Sửa request. |
| `415 Unsupported Media Type` | Gửi `text/plain` trong khi endpoint yêu cầu JSON | Dùng đúng `Content-Type`. |
| `422 Unprocessable Content` | JSON hợp lệ nhưng thiếu required, sai enum hoặc vi phạm validation theo quy ước API | Sửa dữ liệu; không retry y nguyên. |
| `401 Unauthorized` | Thiếu hoặc sai credential | Xử lý xác thực. |
| `403 Forbidden` | Có token nhưng không được phép tạo đơn cho khách cụ thể | Không suy ra đổi schema sẽ giải quyết quyền. |
| `409 Conflict` | Trạng thái tài nguyên/nghiệp vụ hiện tại không cho phép thao tác | Đọc lại hoặc sửa ý định nghiệp vụ. |
| `412 Precondition Failed` | `If-Match`/precondition không còn khớp trong cập nhật có điều kiện | Lấy phiên bản mới, xử lý xung đột. |
| `429 Too Many Requests` | Vượt hạn mức | Giới hạn retry, tôn trọng `Retry-After` nếu có. |

Không có một quy tắc duy nhất buộc mọi lỗi schema phải là `400` hay `422`. API cần **chọn chính sách nhất quán và công bố trong hợp đồng**. Lỗi validation không nên âm thầm bị đổi thành default rồi trả `200` để “cứ cho chạy”, vì điều đó làm client khó phát hiện bug.

Ví dụ response lỗi theo RFC 9457:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "invalidParams": [
    {"name": "/currency", "reason": "required"},
    {"name": "/giftWrap", "reason": "expected boolean"}
  ]
}
```

`invalidParams` là **extension member do API tự định nghĩa**, không phải trường bắt buộc của RFC 9457. Lỗi cần chỉ đúng path và lý do, tránh trả bí mật, giá trị nhạy cảm hoặc cấu trúc nội bộ không cần thiết. Đặc biệt, khi một thuộc tính vừa vắng mặt vừa được đánh dấu required, báo “required” khác với “giá trị null không được cho phép”.

## 12. Rủi ro bảo mật khi lẫn default, optional và quyền ghi

### 12.1. Không cho client sửa trường server sở hữu

Giả sử response có:

```json
{
  "id": "o_204",
  "status": "CONFIRMED",
  "totalAmount": 350000,
  "isFraudReviewed": false
}
```

Client có thể nhìn thấy những trường này nhưng không được quyền gửi:

```json
{
  "status": "PAID",
  "totalAmount": 1000,
  "isFraudReviewed": true
}
```

để thay đổi nghiệp vụ. Nếu backend deserialize toàn bộ request vào entity lưu trữ, có thể xảy ra **mass assignment**. Nên dùng schema request riêng, allowlist field và phân quyền theo tài nguyên/trường, đồng thời từ chối thao tác cập nhật những trường không cho phép.

### 12.2. Default liên quan quyền truy cập phải an toàn

Ví dụ tạo API key với trường `scope` tùy chọn. Nếu server mặc định `"scope":"admin"` khi thiếu, một client không gửi scope có thể nhận quyền cao ngoài ý muốn. **Quyền tối thiểu** yêu cầu default có giới hạn hoặc bắt client chọn rõ khi rủi ro cao. Cần kiểm thử request **vắng mặt**, **null**, **chuỗi rỗng** và **giá trị không nhận biết**; không để tất cả bị chuyển thành quyền cao.

### 12.3. Không để UI là nơi quyết định default bảo mật

Ứng dụng web có thể ẩn checkbox hoặc đặt một giá trị mặc định an toàn, nhưng client khác vẫn gửi request trực tiếp. Server phải áp dụng default và validation đã được cam kết, không dựa vào việc mọi client đều chạy cùng form.

### 12.4. Tránh rò thông tin qua giá trị mặc định

Default dựa theo địa chỉ IP, thời gian, vị trí hoặc dữ liệu người dùng có thể đưa ra quyết định khác nhau và vô tình tiết lộ đặc điểm cá nhân. Nếu có hành vi này, cần kiểm soát quyền riêng tư và tài liệu hóa nguồn dữ liệu được sử dụng. Với dữ liệu quan trọng, ưu tiên input tường minh.

## 13. Tác động đến tương thích và tiến hóa schema

### 13.1. Thêm trường required vào request thường là thay đổi phá vỡ client cũ

Một API đang chấp nhận:

```json
{"customerId":"c_17","currency":"VND","items":[{"productId":"p_204","quantity":1}]}
```

Nếu phiên bản mới yêu cầu `deliveryMethod` mà các client cũ chưa gửi, chúng sẽ bắt đầu nhận lỗi. Đổi một trường **optional thành required trong request** thường là **breaking change**.

Một cách phát triển an toàn hơn có thể là:

- Giữ trường mới là optional với default **thực sự an toàn** và server áp dụng nhất quán.
- Phát hành phiên bản hợp đồng mới nếu cần bắt buộc lựa chọn tường minh.
- Thông báo hạn chuyển đổi, đo tỷ lệ client chưa gửi trường và kiểm thử tương thích.

Không nên thêm default chỉ để che một thay đổi nghiệp vụ quan trọng: nếu quyết định ảnh hưởng tiền, quyền hoặc tuân thủ, phiên bản mới và sự đồng ý tường minh có thể phù hợp hơn.

### 13.2. Thêm trường optional thường dễ tương thích hơn, nhưng không phải lúc nào

Nếu client/server bỏ qua trường không nhận biết theo hợp đồng, thêm optional field thường dễ triển khai dần. Nhưng với schema request có `additionalProperties: false`, client mới gửi field mới tới **server cũ** có thể bị từ chối. Ngược lại, client cũ với parser chặt có thể lỗi khi response mới thêm trường.

Hãy đánh giá **hướng tương thích**:

| Thay đổi | Client cũ → server mới | Client mới → server cũ | Lưu ý |
|---|---|---|---|
| Thêm request optional với default an toàn | Thường tiếp tục chạy | Có thể bị từ chối nếu client gửi field server cũ không biết | Cần chính sách chấp nhận trường lạ và triển khai theo thứ tự. |
| Thêm request required không có đường chuyển đổi | Có nguy cơ lỗi | Không nhất thiết lỗi nếu server cũ bỏ qua | Thường là breaking change cho client cũ. |
| Đổi request optional thành required | Có nguy cơ lỗi ngay | Không giải quyết client cũ | Cần version hoặc migration. |
| Đổi request required thành optional | Thường nới lỏng validation | Client mới bỏ field có thể bị server cũ từ chối | Server cũ có thể vẫn yêu cầu trường. |
| Thêm response field | Có thể lỗi với client parse quá chặt | Client mới có thể không thấy field khi gọi server cũ | Client phải xử lý khả năng trường chưa xuất hiện. |
| Đổi response optional thành required | Server mới có thể gửi nhất quán hơn | Client mới có thể sai nếu server cũ không trả | Cần kiểm tra quá trình rollout. |
| Đổi nghĩa hoặc giá trị default | Có thể đổi kết quả dù JSON request không đổi | Tùy server cũ | **Có thể phá vỡ tương thích nghiệp vụ** dù schema vẫn hợp lệ. |
| Bắt đầu cho phép null | Client cũ có thể không xử lý `null` | Tùy đường triển khai | Nới lỏng server không đồng nghĩa client cũ chấp nhận. |

### 13.3. Thay đổi default có thể là breaking change ẩn

Ví dụ `deliveryPriority` mặc định `STANDARD` ở phiên bản 1 và đổi thành `EXPRESS` ở phiên bản 2. Client cũ vẫn gửi request hợp lệ vì không có trường này, nhưng phí, SLA và kết quả nghiệp vụ có thể đổi. **Schema tương thích về cú pháp không bảo đảm hành vi tương thích**.

Cần version hoặc truyền chính sách mặc định được lựa chọn theo quy tắc rõ; trong một số nghiệp vụ, giữ default cũ cho client cũ là cần thiết. Đặc biệt nên kiểm thử cả request **gửi rõ giá trị cũ** và request **vắng mặt**.

### 13.4. Thay đổi required ở response có rủi ro riêng

Nếu server từng luôn trả `deliveryPriority` mà schema chưa ghi required, việc sửa schema để khớp thực tế có thể không làm đổi bytes response. Nhưng nếu code generator mới bắt đầu coi trường đó không thể thiếu, client mới vẫn có thể crash khi gặp server cũ, cache cũ hoặc trạng thái ngoại lệ không trả field. Hợp đồng phải bám sát hành vi thật và có quy trình rollout.

## 14. Default, tính nhất quán và hiệu năng giữa nhiều hệ thống

### 14.1. Tất cả instance phải áp dụng cùng chính sách

Nếu một API chạy trên nhiều server:

- Instance A dùng default `STANDARD`.
- Instance B dùng default `EXPRESS`.
- Client bỏ `deliveryPriority`.

Hai lần gửi request tương tự có thể tạo kết quả khác nhau tùy instance. Cần cấu hình mặc định tập trung hoặc version rõ ràng, có kiểm thử và quan sát sự khác biệt khi triển khai nhiều phiên bản.

### 14.2. Khi retry, phải giữ nguyên ý định nghiệp vụ

Client gửi POST tạo đơn thiếu `deliveryPriority`, bị timeout, rồi retry. Nếu trong lúc đó default đổi, hai lần xử lý có thể có kết quả khác nhau nếu server không có cơ chế idempotency. Với tác vụ quan trọng, hợp đồng có thể yêu cầu `Idempotency-Key` và lưu **kết quả hiệu lực** đã được xác định ở lần đầu để retry cùng ý định không gây thêm tác động.

**Không nhận được response chưa đủ để kết luận request đầu thất bại**. Chỉ dùng một schema đúng không tự giải quyết vấn đề xử lý trùng, nhất quán hay giao dịch phân tán.

### 14.3. Giá trị mặc định cho query parameter

Trong API đọc danh sách:

```http
GET /v1/products?sort=createdAt HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server có thể chọn `limit=20` nếu không có tham số `limit` và quy định giá trị tối đa `limit <= 100` theo hợp đồng. Lưu ý query parameter **khác một thuộc tính JSON**; cách biểu diễn mặc định và validation của query được mô tả tại parameter trong OpenAPI, không dùng trực tiếp logic key JSON body.

Ví dụ các request:

- `GET /v1/products` — server áp dụng limit 20 theo hợp đồng.
- `GET /v1/products?limit=20` — client yêu cầu rõ 20.
- `GET /v1/products?limit=0` — phải có chính sách: có cho phép 0 hay từ chối; không được tự xem là “thiếu” vì số 0.
- `GET /v1/products?limit=abc` — giá trị sai kiểu; trả lỗi thay vì mặc định thành 20 nếu hợp đồng không cho phép.

Hai URI khác nhau có thể tạo **cache key khác nhau** ở gateway/CDN dù sau khi xử lý có ngữ nghĩa giống nhau. Nếu muốn chuẩn hóa URL hoặc cache, cần làm có chủ đích, giữ đúng phân trang, `Vary`, quyền và validator. Default lớn cũng có thể làm tăng tải và thời gian phản hồi; nên chọn dựa trên nhu cầu client và năng lực hệ thống.

### 14.4. Server nên công bố giá trị hiệu lực khi cần

Nếu request bỏ trường nhưng server áp dụng default, phản hồi trả lại **giá trị đã chốt** giúp client không phải tự suy diễn. Điều này đặc biệt hữu ích khi default phụ thuộc chính sách, phiên bản hoặc điều kiện hệ thống. Phân biệt:

- **Raw input:** client đã gửi gì?
- **Effective value:** server thực sự chọn gì sau default/validation?
- **Stored value:** dữ liệu cuối cùng được ghi nhận ở nguồn có thẩm quyền là gì?
- **Presented value:** client hiển thị gì từ biểu diễn response?

Bốn khái niệm có thể trùng nhưng không phải lúc nào cũng giống nhau. Audit quan trọng nên lưu nguồn của lựa chọn khi cần giải thích quyết định.

## 15. Kiểm thử hợp đồng theo ma trận trạng thái của trường

Một bộ test chỉ kiểm tra “đủ trường thì 201” là không đủ. Mỗi trường nên được kiểm tra theo **vắng mặt, null, giá trị rỗng, đúng kiểu, sai kiểu, enum lạ, ranh giới kích thước** và ngữ cảnh phụ thuộc.

| Trường/ca | Input | Kỳ vọng |
|---|---|---|
| `customerId` required | Vắng mặt | Lỗi validation theo status đã công bố. |
| `customerId` required | `null` | Lỗi sai kiểu. |
| `customerId` required | `""` | Lỗi `minLength`. |
| `currency` required | Vắng mặt | Lỗi validation, không tự đoán VND. |
| `items` required | `[]` | Lỗi `minItems`. |
| `items[].quantity` required | Một item không có `quantity` | Lỗi ở phần tử mảng tương ứng. |
| `deliveryPriority` optional | Vắng mặt | Server thực sự áp dụng `STANDARD` theo hợp đồng. |
| `deliveryPriority` optional | `null` | Bị từ chối; không coi là thiếu. |
| `deliveryPriority` optional | `EXPRESS` | Dùng đúng lựa chọn, không ghi default. |
| `giftWrap` optional | Vắng mặt | Áp dụng `false` nếu server cam kết. |
| `giftWrap` optional | `false` | Giữ `false`, không bị xử lý falsy rồi đổi thành true. |
| `note` optional nullable | Vắng mặt | Theo ngữ nghĩa POST đã công bố. |
| `note` optional nullable | `null` | Hợp lệ với POST nếu cho phép, kiểm tra representation sau xử lý. |
| `note` optional nullable | String vượt 500 ký tự | Từ chối theo giới hạn. |
| Không cho field lạ | `{"isAdmin":true}` bổ sung | Từ chối theo schema/mass assignment policy. |
| Trường có điều kiện | `deliveryMethod=DELIVERY` không có địa chỉ | Lỗi thiếu trường điều kiện. |
| PATCH Merge Patch | Không gửi `note` | Không thay đổi ghi chú hiện có. |
| PATCH Merge Patch | `"note":null` | Xóa member theo RFC 7396 nếu nghiệp vụ cho phép. |
| PUT | Thiếu trường trong biểu diễn thay thế | Hành vi đúng theo contract PUT, không tự coi là PATCH. |
| Multi-version | Client cũ không gửi trường mới | Server mới xử lý theo chính sách tương thích. |
| Timeout sau commit | Retry cùng idempotency key | Không tạo tác động nghiệp vụ thứ hai. |

Ngoài test validator, phải kiểm tra **database/trạng thái nguồn**, response, log audit và đường qua API gateway. Một endpoint có thể trả `201` nhưng không ghi default như tài liệu nói; hoặc ghi giá trị đúng mà response bỏ trường đã được công bố là required. Cả hai đều là lỗi hợp đồng.

## 16. Bài tập tình huống: API đăng ký khóa học

Một nền tảng học tập muốn cung cấp:

```text
POST  /v1/enrollments
GET   /v1/enrollments/{id}
PATCH /v1/enrollments/{id}
```

Yêu cầu nghiệp vụ:

- `studentId` và `courseId` bắt buộc khi đăng ký.
- `enrollmentMode` tùy chọn; nếu không gửi thì hệ thống dùng `SELF_PACED`; có hai giá trị hợp lệ: `SELF_PACED`, `INSTRUCTOR_LED`.
- `reminderEnabled` tùy chọn, mặc định `false`.
- `mentorNote` tùy chọn và có thể là string hoặc null.
- `status` do hệ thống quản lý, client không được đặt thẳng thành `COMPLETED`.
- Nếu `enrollmentMode` là `INSTRUCTOR_LED`, phải có `cohortId`.
- Khi PATCH `mentorNote` qua Merge Patch, gửi `null` để xóa ghi chú hiện có.
- Người học chỉ được xem và chỉnh những thông tin mà policy cho phép; không được sửa enrollment của người khác.

### Các request cần phân loại

**A. Tối thiểu:**

```json
{"studentId":"s_11","courseId":"course_9"}
```

**B. Trường optional có null:**

```json
{
  "studentId":"s_11",
  "courseId":"course_9",
  "enrollmentMode":null,
  "reminderEnabled":false,
  "mentorNote":null
}
```

**C. Có điều kiện thiếu trường:**

```json
{
  "studentId":"s_11",
  "courseId":"course_9",
  "enrollmentMode":"INSTRUCTOR_LED"
}
```

**D. Cố đặt trạng thái server:**

```json
{
  "studentId":"s_11",
  "courseId":"course_9",
  "status":"COMPLETED"
}
```

**E. Gửi lựa chọn rõ ràng:**

```json
{
  "studentId":"s_11",
  "courseId":"course_9",
  "enrollmentMode":"INSTRUCTOR_LED",
  "cohortId":"cohort_5",
  "reminderEnabled":false
}
```

### Câu hỏi

1. Request nào hợp lệ về mặt schema đã mô tả? Request nào cần bị từ chối và vì sao?
2. Viết một schema JSON Schema 2020-12 biểu diễn `required`, `enum`, `default`, nullable và ràng buộc điều kiện `cohortId`.
3. Nếu client không gửi `reminderEnabled`, việc có `"default": false` trong schema đã bảo đảm database lưu false chưa?
4. Tại sao request gửi `reminderEnabled: false` không được xử lý như thiếu trường?
5. `mentorNote: null` khi POST và khi PATCH Merge Patch có bắt buộc cùng ngữ nghĩa không?
6. Khi thêm trường `acceptTerms` bắt buộc, những client cũ có thể gặp vấn đề gì? Có nên âm thầm mặc định true không?
7. Nếu client timeout sau khi tạo enrollment và retry, cần cơ chế nào để tránh ghi danh trùng?

### Gợi ý giải quyết

- **A:** Hợp lệ về cấu trúc các required nếu API áp dụng default `SELF_PACED` và `false` ở server. Hệ thống vẫn phải kiểm tra quyền đăng ký.
- **B:** Không hợp lệ vì `enrollmentMode` không nullable; `reminderEnabled: false` và `mentorNote: null` tự chúng có thể hợp lệ.
- **C:** Không hợp lệ vì khi `INSTRUCTOR_LED` thì cần `cohortId`.
- **D:** Phải từ chối hoặc xử lý theo chính sách chống mass assignment: `status` do hệ thống sở hữu, không phải trường cho phép ghi trong CreateEnrollmentRequest.
- **E:** Hợp lệ về cấu trúc nếu các ID và quyền hợp lệ; `false` là giá trị tường minh phải được giữ.
- **Default:** JSON Schema chỉ mô tả default; backend cần triển khai áp dụng và lưu đúng. Có thể kiểm thử response và dữ liệu cuối cùng.
- **Null và PATCH:** Trong JSON Merge Patch, `null` yêu cầu xóa member; POST JSON thông thường có thể cho phép null để biểu thị không có ghi chú. Hai ngữ nghĩa không tự động giống nhau.
- **Thêm `acceptTerms`:** Không được mặc định `true` để “tương thích”, vì đây có thể là một sự đồng ý quan trọng. Cần phiên bản/luồng xác nhận rõ, thông báo client và lưu bằng chứng đồng ý phù hợp.
- **Retry:** Client cần định danh ý định ổn định hoặc idempotency key; server chống trùng trên cùng ý định và trả kết quả có thể tra cứu, không coi mất response là thất bại.

Bài tập mở rộng: tự viết bảng kiểm thử cho sáu trường kể trên, bao gồm giá trị null, chuỗi rỗng, enum ngoài danh sách, một phiên bản API cũ và hai POST đồng thời với cùng định danh ý định.

## 17. Checklist trước khi công bố schema

- [ ] Mỗi **request property** có mô tả: required/optional, kiểu, nullable, giới hạn và quyền ghi.
- [ ] Mỗi **response property** có chính sách hiện diện rõ, độc lập với request schema.
- [ ] Tài liệu chỉ rõ **khi nào và ở đâu** default được thực sự áp dụng; không nhầm JSON Schema annotation với xử lý server.
- [ ] **Vắng mặt, null, string rỗng, 0 và false** không bị gộp một cách vô ý.
- [ ] Trường có điều kiện được kiểm tra theo ngữ cảnh; các bất biến nghiệp vụ có vị trí thực thi rõ.
- [ ] POST, PUT, PATCH được mô tả đúng ngữ nghĩa, đặc biệt Merge Patch `null` và cập nhật một phần.
- [ ] Server kiểm tra cả field-level authorization và object-level authorization; không mass assign trường chỉ đọc.
- [ ] Schema request và response có chiến lược mở rộng/tương thích, kiểm thử phiên bản cũ–mới.
- [ ] Validation trả status và lỗi có cấu trúc, có path và lý do nhưng không lộ dữ liệu nhạy cảm.
- [ ] Default mang hệ quả tiền, quyền hoặc pháp lý được xem xét kỹ; khi cần, yêu cầu lựa chọn tường minh.
- [ ] Giá trị hiệu lực được trả về và có thể truy vết nếu liên quan đến quyết định nghiệp vụ.
- [ ] Gateway, cache, nhiều instance và retry không làm thay đổi ngầm default hay tạo tác động trùng.
- [ ] Có contract tests cho các tình huống biên: thiếu, null, sai kiểu, sai enum, điều kiện, phiên bản và mất response.

## 18. Ghi nhớ

**Bắt buộc, tùy chọn, nullable và mặc định là những khái niệm khác nhau.** Một thuộc tính required phải có key; property tùy chọn có thể vắng mặt; nullable cho phép giá trị JSON null; `default` trong JSON Schema là annotation, **không tự chèn dữ liệu khi validation**.

Ngữ nghĩa của một trường còn phụ thuộc thao tác và media type: POST có thể dùng default khi thiếu, PUT thường mô tả trạng thái thay thế, PATCH theo JSON Merge Patch giữ nguyên trường vắng mặt và xóa trường có `null`. Hợp đồng tốt phải xác định **nguồn áp dụng default, quyền ghi, validation, lỗi, trạng thái trả về và tính tương thích**, nhất là khi dữ liệu ảnh hưởng đến tiền, bảo mật hoặc quyền của người dùng.

**Tài liệu tham khảo:** [JSON Schema — Understanding JSON Schema](https://json-schema.org/understanding-json-schema/) (required, type, annotation default); [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) (ngữ nghĩa validation và annotation); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (request/response schemas, version-specific keywords); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (POST, PUT, PATCH context và status); [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789); [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396); [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457).
