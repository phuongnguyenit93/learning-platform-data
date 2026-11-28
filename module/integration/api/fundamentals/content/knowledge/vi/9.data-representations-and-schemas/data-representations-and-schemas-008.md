# Định nghĩa schema với kiểu, định dạng, giới hạn và ràng buộc

Một API không chỉ giao tiếp qua URL, phương thức HTTP và mã trạng thái. Hệ thống gọi còn phải hiểu chính xác **dữ liệu nào được phép gửi**, **dữ liệu nào có thể nhận**, và **điều kiện nào khiến một giá trị hợp lệ**. Phần đó được mô tả bằng **schema** — một thành phần cốt lõi của hợp đồng API.

Bài này thuộc chương **Biểu diễn dữ liệu và hợp đồng schema** của module **INTEGRATION_API_FUNDAMENTALS**. Trọng tâm là thiết kế schema cho dữ liệu trao đổi giữa các hệ thống: từ kiểu dữ liệu, định dạng và giới hạn đến các quy tắc phụ thuộc, tính tương thích, lỗi xác thực dữ liệu và các cân nhắc bảo mật, độ tin cậy.

Sau bài học, người học có thể đọc và viết một JSON Schema cơ bản; chọn ràng buộc phù hợp; phân biệt kiểm tra cấu trúc với quy tắc nghiệp vụ; nhận diện thay đổi schema có thể làm hỏng client; và xác định cách phản hồi khi dữ liệu không hợp lệ.

## 1. Schema là gì trong hợp đồng API?

Giả sử một dịch vụ đơn hàng nhận:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "customerId": "cus_A12B34",
  "currency": "VND",
  "items": [
    {"productId": "prd_R67T89", "quantity": 2}
  ],
  "deliveryMethod": "ship",
  "shippingAddress": {
    "line1": "12 Đường Số 5",
    "city": "Đà Nẵng",
    "country": "VN"
  }
}
```

Nếu tài liệu API chỉ nói “body là JSON” thì vẫn còn rất nhiều câu hỏi:

- `quantity` là số nguyên hay có thể là `2.5`? Có được bằng `0` không?
- `currency` cho phép bất cứ chuỗi nào hay chỉ `VND`, `USD`?
- `items` có thể là danh sách rỗng hoặc chứa hàng nghìn phần tử không?
- `shippingAddress` có bắt buộc khi `deliveryMethod` bằng `ship` không?
- Có cho phép client tự thêm thuộc tính `totalPrice` để thay đổi giá tính tiền không?
- API phản hồi thế nào nếu payload sai quy tắc?

**Schema** giúp trả lời một phần lớn các câu hỏi đó dưới dạng máy có thể đọc được. Với JSON, một lựa chọn phổ biến là **JSON Schema**; trong hệ sinh thái API HTTP, **OpenAPI** có thể dùng Schema Object để mô tả request và response. Schema còn hỗ trợ tạo tài liệu, sinh kiểu dữ liệu cho SDK, kiểm thử hợp đồng và validation ở ranh giới hệ thống.

Cần phân biệt ba lớp:

| Lớp | Vai trò | Ví dụ |
|---|---|---|
| Biểu diễn dữ liệu | Dữ liệu được mã hóa và truyền như thế nào | JSON, UTF-8, `Content-Type: application/json` |
| Schema | Hình dạng và các ràng buộc kiểm tra được trên dữ liệu | `quantity` là số nguyên từ 1 đến 100 |
| Quy tắc nghiệp vụ và quyền truy cập | Dữ liệu có phù hợp với trạng thái hệ thống, người gọi và chính sách không | Khách hàng tồn tại, sản phẩm còn bán, người gọi được phép đặt hàng |

Một payload **đúng schema** chưa chắc được chấp nhận để xử lý nghiệp vụ. Schema là hợp đồng về cấu trúc và các điều kiện đã khai báo, không thay thế kiểm tra quyền, tình trạng dữ liệu hay quy trình giao dịch.

## 2. Bốn nhóm quyết định khi định nghĩa một trường

Để thiết kế một thuộc tính, nên hỏi bốn nhóm câu hỏi theo thứ tự:

| Nhóm | Câu hỏi | Ví dụ ràng buộc |
|---|---|---|
| **Kiểu (type)** | Giá trị thuộc loại nào? | `string`, `integer`, `boolean`, `array`, `object` |
| **Định dạng (format)** | Giá trị có quy ước biểu diễn đặc thù không? | `date-time`, `date`, `email`, `uri` |
| **Giới hạn (limit)** | Giá trị nhỏ/lớn, ngắn/dài, ít/nhiều tới đâu? | `minimum`, `maxLength`, `maxItems` |
| **Ràng buộc (constraint)** | Giá trị nào được phép và các trường liên quan thế nào? | `required`, `enum`, `pattern`, `if/then` |

Ví dụ, với `quantity`:

```json
{
  "type": "integer",
  "minimum": 1,
  "maximum": 100
}
```

Đây không phải bốn khái niệm độc lập hoàn toàn: giới hạn và ràng buộc cũng là các từ khóa của schema. Cách phân nhóm giúp người thiết kế tránh thiếu điều kiện khi viết hợp đồng.

## 3. Chọn đúng kiểu dữ liệu

JSON cung cấp sáu loại giá trị cơ bản, còn JSON Schema chia kiểu số thành `integer` và `number`:

| Kiểu trong JSON Schema | Ý nghĩa | Ví dụ hợp lệ |
|---|---|---|
| `string` | Chuỗi ký tự | `"VND"`, `"2026-11-30"` |
| `integer` | Số có giá trị toán học nguyên | `1`, `100` |
| `number` | Giá trị số; gồm cả số nguyên và số không nguyên | `2`, `2.5` |
| `boolean` | Giá trị đúng/sai | `true`, `false` |
| `object` | Đối tượng có các thuộc tính | `{"productId":"prd_R67T89"}` |
| `array` | Danh sách có thứ tự | `[{"quantity":2}]` |
| `null` | Giá trị null | `null` |

**Kiểu là một phần của giao kèo, không phải gợi ý ép kiểu.** Theo JSON Schema, `"2"` là chuỗi, không tự động hợp lệ cho `{"type":"integer"}`. Tương tự, `"false"` không phải boolean. Một số thư viện có thể tùy chọn ép kiểu trước khi kiểm tra, nhưng đó là hành vi cấu hình của công cụ, cần thống nhất rõ với client.

### Integer, number và số tiền

- Dùng `integer` cho số lượng, số trang, bộ đếm khi bản chất là số nguyên.
- Dùng `number` cho đại lượng chấp nhận phần lẻ, chẳng hạn khối lượng hoặc tỷ lệ.
- Cẩn thận với tiền và số thập phân cần tính **chính xác tuyệt đối**. Nhiều runtime dùng số dấu phẩy động nhị phân, gây sai khác làm tròn. Có thể truyền đơn vị nhỏ nhất bằng integer (ví dụ số đồng) hoặc truyền số thập phân bằng string với quy ước rõ ràng.

Ví dụ trường số tiền lưu bằng đơn vị nhỏ nhất:

```json
{
  "amountMinor": {
    "type": "integer",
    "minimum": 0,
    "description": "Số tiền ở đơn vị nhỏ nhất của currency"
  },
  "currency": {
    "type": "string",
    "enum": ["VND", "USD"]
  }
}
```

**Lưu ý:** Đoạn trên là hai định nghĩa trường minh họa, chưa phải schema cho một đối tượng hoàn chỉnh. Quy tắc chuyển đổi đơn vị phụ thuộc đơn vị phụ của từng đồng tiền và phải được tài liệu hóa. Với yêu cầu đặt hàng, tổng tiền thường phải do **server tính và xác nhận**, không tin vào trường giá do client tự khai.

### Một trường có thể null không?

Ba trạng thái **thiếu trường**, **có trường với `null`**, và **có trường với giá trị** không tương đương:

```json
{}
```

```json
{"middleName": null}
```

```json
{"middleName": "An"}
```

Trong JSON Schema 2020-12, có thể cho phép cả string và null:

```json
{
  "type": ["string", "null"],
  "maxLength": 100
}
```

Điều này **không bắt buộc** trường có mặt. Muốn trường bắt buộc xuất hiện, thêm tên trường vào danh sách `required` của schema đối tượng chứa nó. `required` kiểm tra **sự hiện diện của thuộc tính**, còn `type` kiểm tra **giá trị**. Ví dụ `"middleName": null` chỉ hợp lệ khi schema cho phép `null`.

Trong OpenAPI 3.0, cú pháp `nullable: true` từng được sử dụng; với OpenAPI 3.1 tương thích JSON Schema 2020-12, có thể dùng `type: ["string", "null"]`. Khi làm việc với nhiều phiên bản OpenAPI, cần đối chiếu phiên bản trước khi sao chép schema.

## 4. Định dạng: quy ước hình thức của một giá trị

Các định dạng thường gặp:

| `format` | Giá trị minh họa | Lưu ý khi áp dụng |
|---|---|---|
| `date` | `"2026-11-30"` | Ngày theo dạng đầy đủ, không chứa giờ |
| `date-time` | `"2026-11-30T10:00:00+07:00"` | Theo RFC 3339; chọn quy ước múi giờ khi tích hợp |
| `time` | `"10:00:00+07:00"` | Thời gian theo RFC 3339; cần ngữ cảnh ngày khi so sánh thời điểm |
| `email` | `"support@example.test"` | Hình thức địa chỉ, không chứng minh hộp thư tồn tại |
| `uri` | `"https://api.example.test/v1/orders"` | Chuỗi tuân theo cú pháp URI |
| `uuid` | `"f42a6db1-55a0-4c5f-85cf-e971ea3e176d"` | Giá trị biểu diễn UUID theo quy ước |

Ví dụ:

```json
{
  "type": "string",
  "format": "date-time"
}
```

Trong JSON Schema 2020-12, **`format` có thể chỉ là annotation**: công cụ chỉ kiểm tra cú pháp định dạng khi có hỗ trợ và được cấu hình bật chế độ *format assertion* tương ứng. Không được giả định mọi JSON Schema validator đều bác bỏ một chuỗi sai `date-time` chỉ vì khai báo `format`.

Ngay cả khi xác thực được định dạng, vẫn cần kiểm tra ngữ nghĩa nghiệp vụ:

- `2026-11-30T10:00:00+07:00` có thể đúng định dạng nhưng nằm ngoài khung giờ cho phép.
- Một email đúng cú pháp không bảo đảm người dùng sở hữu địa chỉ.
- Một URI đúng cú pháp chưa chắc trỏ đến tài nguyên an toàn hoặc truy cập được; **không trực tiếp fetch URI do client gửi** mà thiếu kiểm soát SSRF, scheme, host và mạng đích.

Khi hẹn giờ hoặc đồng bộ, nên dùng timestamp có offset hoặc quy ước UTC nhất quán; ghi rõ độ chính xác thời gian (giây/mili giây), cách xử lý leap second nếu liên quan, và cách diễn giải vùng giờ của nghiệp vụ.

## 5. Giới hạn số lượng, độ dài và phạm vi

### Chuỗi

```json
{
  "type": "string",
  "minLength": 1,
  "maxLength": 64,
  "pattern": "^[A-Za-z0-9_-]+$"
}
```

- `minLength`, `maxLength` ràng buộc số ký tự Unicode theo cách định nghĩa của JSON Schema (số *code point*, không phải số byte hay số ký tự người dùng nhìn thấy).
- `pattern` ràng buộc chuỗi bằng biểu thức chính quy theo quy ước ECMA-262; `^` và `$` giúp diễn đạt ý định kiểm tra toàn chuỗi trong nhiều trường hợp.
- `maxLength` không thay thế giới hạn kích thước request ở gateway/server. Một JSON rất lớn vẫn có thể gây chi phí parse trước khi validator chạy.

Với tên người, địa chỉ và văn bản tự do, đừng tùy tiện áp `pattern` chỉ cho phép chữ ASCII: điều đó làm dữ liệu tiếng Việt và nhiều ngôn ngữ khác bị từ chối. Pattern nên dành cho mã có quy ước rõ như `customerId` hoặc `trackingCode`.

### Số

```json
{
  "type": "number",
  "exclusiveMinimum": 0,
  "maximum": 70,
  "multipleOf": 0.1
}
```

Ví dụ mô tả cân nặng dương, tối đa 70 và theo bước 0,1 đơn vị. Với số thập phân, cần thống nhất độ chính xác và cách làm tròn của hệ thống. Nếu cần chính xác theo số nguyên đơn vị nhỏ nhất, dùng integer thường dễ tích hợp hơn.

Các từ khóa cơ bản:

| Từ khóa | Ý nghĩa |
|---|---|
| `minimum` / `maximum` | Giới hạn bao gồm cận |
| `exclusiveMinimum` / `exclusiveMaximum` | Giới hạn không bao gồm cận |
| `multipleOf` | Giá trị phải là bội số của số dương đã khai báo |

### Mảng và đối tượng

```json
{
  "type": "array",
  "minItems": 1,
  "maxItems": 50,
  "uniqueItems": true,
  "items": {"type": "string"}
}
```

Đây là mảng chứa từ 1 đến 50 chuỗi **không được trùng giá trị hoàn toàn**. Với mảng đối tượng, `uniqueItems: true` so sánh toàn bộ giá trị phần tử, **không** tự hiểu “hai object có cùng `productId` là trùng”. Nếu muốn mỗi `productId` chỉ xuất hiện một lần trong `items`, cần kiểm tra bổ sung hoặc mô hình hóa dữ liệu theo cách khác.

Với đối tượng:

```json
{
  "type": "object",
  "required": ["id", "status"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string", "enum": ["pending", "confirmed"]}
  },
  "additionalProperties": false,
  "minProperties": 2,
  "maxProperties": 2
}
```

`properties` mô tả schema cho từng khóa; `required` liệt kê khóa bắt buộc; `additionalProperties: false` cấm các khóa ngoài `properties`. `minProperties` và `maxProperties` hạn chế số lượng khóa, nhưng không phải lúc nào cũng cần thiết. Với schema đã có `required` và `additionalProperties: false` như ví dụ, hai giới hạn thuộc tính là dư thừa; chúng ở đây để minh họa ý nghĩa.

## 6. Các ràng buộc liên quan nhau

### Giới hạn tập giá trị bằng `enum` và `const`

```json
{
  "type": "string",
  "enum": ["draft", "submitted", "cancelled"]
}
```

`enum` thể hiện tập giá trị được chấp nhận; `const` buộc bằng đúng một giá trị, thường hữu ích cho discriminator hoặc điều kiện. Khác với `pattern`, enum thể hiện **danh sách giá trị nghiệp vụ**; đổi hoặc thêm giá trị enum cũng có thể ảnh hưởng client cũ.

### Khi điều kiện của trường này phụ thuộc trường khác

Giả sử chỉ đơn hàng giao tận nơi mới cần địa chỉ:

- Khi `deliveryMethod = "ship"`, phải có `shippingAddress`.
- Khi `deliveryMethod = "pickup"`, không gửi `shippingAddress`.

Có thể biểu diễn bằng `if`, `then`, `else`:

```json
{
  "type": "object",
  "required": ["deliveryMethod"],
  "properties": {
    "deliveryMethod": {
      "type": "string",
      "enum": ["ship", "pickup"]
    },
    "shippingAddress": {"type": "object"}
  },
  "if": {
    "properties": {
      "deliveryMethod": {"const": "ship"}
    },
    "required": ["deliveryMethod"]
  },
  "then": {
    "required": ["shippingAddress"]
  },
  "else": {
    "not": {
      "required": ["shippingAddress"]
    }
  }
}
```

Khi định nghĩa schema cho `shippingAddress` trong tài liệu thật, vẫn cần bổ sung các trường địa chỉ và kiểm tra giá trị của chúng. Chỉ khai báo `type: "object"` không tự bảo đảm đó là địa chỉ dùng được.

Các cách kết hợp khác trong JSON Schema:

- `allOf`: phải thỏa **mọi** schema con.
- `anyOf`: phải thỏa **ít nhất một** schema con.
- `oneOf`: phải thỏa **đúng một** schema con.
- `not`: không được thỏa schema con.
- `dependentRequired`: khi có khóa A thì yêu cầu thêm một hoặc nhiều khóa B.

Không nên lạm dụng tổ hợp phức tạp nếu có thể biểu diễn hợp đồng bằng đối tượng rõ ràng và quy tắc đơn giản; sinh SDK và thông báo lỗi sẽ dễ hiểu hơn.

## 7. Một JSON Schema hoàn chỉnh cho yêu cầu tạo đơn hàng

Dưới đây là schema theo **JSON Schema Draft 2020-12** cho body của `POST /v1/orders`. Đây là ví dụ dạy học: ID, giá trị enum và giới hạn là lựa chọn thiết kế minh họa, cần điều chỉnh theo nghiệp vụ thực tế.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://api.example.test/schemas/create-order-request.schema.json",
  "title": "CreateOrderRequest",
  "type": "object",
  "required": [
    "customerId",
    "currency",
    "items",
    "deliveryMethod"
  ],
  "properties": {
    "customerId": {
      "type": "string",
      "pattern": "^cus_[A-Za-z0-9]{6,32}$"
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "items": {
        "type": "object",
        "required": ["productId", "quantity"],
        "properties": {
          "productId": {
            "type": "string",
            "pattern": "^prd_[A-Za-z0-9]{6,32}$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          },
          "note": {
            "type": "string",
            "minLength": 1,
            "maxLength": 200
          }
        },
        "additionalProperties": false
      }
    },
    "deliveryMethod": {
      "type": "string",
      "enum": ["ship", "pickup"]
    },
    "shippingAddress": {
      "type": "object",
      "required": ["line1", "city", "country"],
      "properties": {
        "line1": {
          "type": "string",
          "minLength": 1,
          "maxLength": 200
        },
        "city": {
          "type": "string",
          "minLength": 1,
          "maxLength": 120
        },
        "country": {
          "type": "string",
          "pattern": "^[A-Z]{2}$"
        }
      },
      "additionalProperties": false
    },
    "requestedAt": {
      "type": "string",
      "format": "date-time"
    },
    "clientReference": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    }
  },
  "if": {
    "properties": {
      "deliveryMethod": {"const": "ship"}
    },
    "required": ["deliveryMethod"]
  },
  "then": {
    "required": ["shippingAddress"]
  },
  "else": {
    "not": {
      "required": ["shippingAddress"]
    }
  },
  "additionalProperties": false
}
```

Cách đọc lần lượt:

1. `$schema` khai báo bộ quy tắc của JSON Schema dùng để diễn giải tài liệu.
2. `type: "object"` yêu cầu body là một JSON object.
3. `required` buộc bốn trường chính phải xuất hiện.
4. `properties` chỉ rõ kiểu và ràng buộc của từng trường; mảng `items` kiểm tra từng phần tử qua `items` schema lồng bên trong.
5. `if/then/else` kiểm tra phụ thuộc giữa phương thức nhận hàng và địa chỉ.
6. `additionalProperties: false` không cho gửi các khóa chưa được định nghĩa ở cấp đơn hàng hoặc từng dòng hàng.

Schema này dùng `format: "date-time"` cho `requestedAt`; nếu validator không bật kiểm tra định dạng thì vẫn cần một bước kiểm tra tương ứng trong ứng dụng. Nó cũng **không kiểm tra** khách hàng hay sản phẩm có tồn tại, giá bán hợp lệ, đơn hàng trùng, số lượng tồn kho hoặc quyền đặt hàng.

### Payload hợp lệ

```json
{
  "customerId": "cus_A12B34",
  "currency": "VND",
  "items": [
    {
      "productId": "prd_R67T89",
      "quantity": 2,
      "note": "Đóng gói riêng"
    }
  ],
  "deliveryMethod": "ship",
  "shippingAddress": {
    "line1": "12 Đường Số 5",
    "city": "Đà Nẵng",
    "country": "VN"
  },
  "requestedAt": "2026-11-30T10:00:00+07:00",
  "clientReference": "web-checkout-1042"
}
```

Một yêu cầu nhận tại quầy cũng có thể hợp lệ nếu dùng `"deliveryMethod": "pickup"` và **bỏ hẳn** `shippingAddress`.

### Payload không hợp lệ

```json
{
  "customerId": "cus_A12B34",
  "currency": "VND",
  "items": [
    {"productId": "prd_R67T89", "quantity": 0}
  ],
  "deliveryMethod": "ship"
}
```

Payload này vi phạm **hai** quy tắc: `quantity` thấp hơn `minimum: 1` và thiếu `shippingAddress` cho đơn giao hàng.

Một vài trường hợp khác:

| Dữ liệu đầu vào | Ràng buộc bị vi phạm |
|---|---|
| `"quantity": "2"` | Sai kiểu: string thay vì integer |
| `"currency": "EUR"` | Không thuộc `enum` đã khai báo |
| `"items": []` | `minItems: 1` |
| `"deliveryMethod": "pickup"` đồng thời có `shippingAddress` | Nhánh `else/not` |
| `"totalPrice": 1` | Thuộc tính chưa khai báo, bị cấm bởi `additionalProperties: false` |
| `"country": "Việt Nam"` | Không khớp `pattern` hai chữ cái viết hoa |
| `"requestedAt": "mai lúc 10h"` | Không theo `date-time`, nếu validator kiểm tra `format` |

Không nên chấp nhận `totalPrice` chỉ vì client gửi: ngay cả khi thêm trường này, backend cần quyết định rõ liệu đó là dữ liệu tham khảo hay giá trị được phép tác động giao dịch.

## 8. Thiết kế phản hồi lỗi validation để client sửa được

Khi dữ liệu không đạt schema, server nên phản hồi mã HTTP, mã lỗi ứng dụng và vị trí trường sai một cách **ổn định**, đủ để client sửa lỗi.

Ví dụ, một API chọn mã `422 Unprocessable Content` cho payload JSON hợp cú pháp nhưng sai ràng buộc:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation",
  "title": "Dữ liệu yêu cầu không hợp lệ",
  "status": 422,
  "detail": "Có 2 trường hoặc điều kiện không hợp lệ.",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "MINIMUM",
      "message": "Số lượng phải từ 1 trở lên."
    },
    {
      "pointer": "/shippingAddress",
      "code": "REQUIRED",
      "message": "Cần địa chỉ khi chọn giao hàng."
    }
  ]
}
```

Ở ví dụ này, `application/problem+json` dựa trên mô hình **Problem Details (RFC 9457)**; trường mở rộng `errors` là lựa chọn riêng của API, cần được tài liệu hóa. `pointer` có thể dùng cú pháp JSON Pointer để chỉ vị trí lỗi, giúp ứng dụng tô sáng chính xác trường biểu mẫu.

Một chính sách phân loại lỗi thường dùng:

| Tình huống | Mã HTTP có thể chọn | Gợi ý |
|---|---|---|
| JSON sai cú pháp, không parse được | `400 Bad Request` | Không có đối tượng JSON hợp lệ để validate |
| JSON parse được nhưng vi phạm schema | `400` hoặc `422` theo hợp đồng | Chọn một chính sách thống nhất trên endpoint |
| `Content-Type` không được hỗ trợ | `415 Unsupported Media Type` | Ví dụ gửi XML vào endpoint chỉ nhận JSON |
| Thiếu/không hợp lệ thông tin xác thực | `401 Unauthorized` | Đây là lỗi xác thực, không phải lỗi schema |
| Đã xác thực nhưng thiếu quyền thao tác | `403 Forbidden` | Đây là lỗi phân quyền |
| Dữ liệu đạt schema nhưng xung đột trạng thái tài nguyên | Có thể là `409 Conflict` | Ví dụ một mã tham chiếu phải duy nhất đã tồn tại |

Không có quy tắc bắt buộc mọi API đều phải dùng `422` cho lỗi schema. Điều quan trọng là công bố và duy trì chính sách HTTP, error code, đường dẫn lỗi, giới hạn kích thước danh sách lỗi và hành vi của client.

**Bảo mật thông báo lỗi:** Không đưa nguyên token, mật khẩu, số thẻ, dữ liệu nhạy cảm hoặc cấu trúc nội bộ của backend vào `message`. Khi lỗi liên quan đến trường nhạy cảm, chỉ công bố thông tin đủ để sửa đầu vào. Ghi log chi tiết trong hệ thống có kiểm soát truy cập, liên kết bằng `requestId` khi cần.

## 9. Schema validation ở đâu trong luồng xử lý?

Một luồng tổng quát:

```mermaid
flowchart TD
  A["Client gửi HTTP request"] --> B["Kiểm tra Content-Type và kích thước body"]
  B --> C{"Parse JSON được?"}
  C -->|Không| E400["400: JSON sai cú pháp"]
  C -->|Có| D{"Payload thỏa schema?"}
  D -->|Không| E422["400/422: Lỗi validation"]
  D -->|Có| E["Xác thực, phân quyền và kiểm tra nghiệp vụ"]
  E --> F{"Được phép và thỏa điều kiện hệ thống?"}
  F -->|Không| G["Trả lỗi nghiệp vụ/quyền tương ứng"]
  F -->|Có| H["Xử lý, lưu và phản hồi"]
```

Thứ tự trong sơ đồ chỉ minh họa ranh giới kiểm tra. Trên hệ thống thật, xác thực và phân quyền **có thể, và thường nên, diễn ra sớm hơn** để tránh tốn tài nguyên hoặc tiết lộ quy tắc validation cho người gọi không có quyền. Cần xác định thứ tự ở gateway, service và handler sao cho phù hợp chính sách bảo mật và hiệu năng.

Schema validation nên nằm ở **ranh giới nhận dữ liệu** trước khi dữ liệu chưa được tin cậy đi sâu vào nghiệp vụ. Ngoài ra, service có thể kiểm tra schema response trong thử nghiệm hợp đồng hoặc môi trường kiểm thử để phát hiện backend trả sai dữ liệu.

Schema không thể thay thế:

- Kiểm tra quyền theo tài nguyên cụ thể (chống IDOR/BOLA).
- Tra cứu tính tồn tại, trạng thái, quyền sở hữu hoặc tính duy nhất trong cơ sở dữ liệu.
- Kiểm soát giới hạn body và tài nguyên CPU/RAM trước/trong parser.
- Chuẩn hóa, kiểm soát encoding và xử lý chuỗi có nguy cơ injection ở tầng sử dụng.
- Kiểm soát quy tắc tiền tệ, thời điểm, nghiệp vụ liên quan nhiều bản ghi.

**Không tin dữ liệu chỉ vì “đã validate”:** Một chuỗi đúng `pattern` vẫn là dữ liệu do người ngoài cung cấp; khi dùng trong SQL, shell, HTML hoặc URL cần áp dụng tham số hóa, escaping theo ngữ cảnh và các biện pháp tương ứng.

## 10. Tính tương thích khi thay đổi schema

Schema là một phần của **hợp đồng được client phụ thuộc**. Thay đổi nhỏ trong file có thể tạo lỗi lớn trong môi trường tích hợp.

| Thay đổi | Ảnh hưởng tiềm năng |
|---|---|
| Thêm trường **bắt buộc** vào request | Client cũ không gửi trường nên bị từ chối: thường là breaking |
| Thêm trường **tùy chọn** vào request | Thường an toàn hơn với client cũ; client mới cần kiểm tra server cũ có chấp nhận không |
| Đổi `quantity` từ integer sang string | Phá tương thích kiểu dữ liệu và SDK |
| Giảm `maxItems` từ 50 xuống 10 | Request từng hợp lệ có thể bị từ chối |
| Siết `pattern` hay giới hạn độ dài | Có thể làm dữ liệu đang lưu hoặc payload của client cũ trở nên không hợp lệ |
| Thêm giá trị enum vào response | Có thể phá client xử lý enum theo danh sách đóng |
| Thêm trường tùy chọn vào response | Thường an toàn với client bỏ qua trường lạ; vẫn có rủi ro nếu client validate response theo schema đóng |
| Bỏ trường từng có trong response | Có thể phá client còn đọc trường đó |
| Đổi `required` hoặc quy tắc `if/then` | Cần đánh giá riêng theo dữ liệu đang gửi và nhận |

Khả năng tương thích phụ thuộc **hướng dữ liệu**: request đi từ client sang server; response đi từ server sang client. Nới điều kiện nhận request thường dễ hỗ trợ client hơn, trong khi thay đổi response cần xét client cũ xử lý dữ liệu mới thế nào.

Đặc biệt, `additionalProperties: false` giúp bắt lỗi gõ sai trường và không cho client gửi tham số không định nghĩa, nhưng có thể khiến client cũ **từ chối response** khi server bổ sung trường mới. Một chính sách phổ biến là **validate request chặt**, còn với **response**, client xử lý được các trường lạ khi hợp đồng cho phép. Không nên tự áp một nguyên tắc này cho mọi API; cần căn cứ yêu cầu quản lý thay đổi và mức độ kiểm soát client.

Quản trị schema theo phiên bản giúp ích cho vận hành:

1. Lưu schema cùng phiên bản API và tài liệu OpenAPI được công bố.
2. Thử payload hợp lệ và không hợp lệ của client hiện hành trước khi triển khai thay đổi.
3. Kiểm tra các thay đổi về kiểu, `required`, giới hạn, enum và cấu trúc response.
4. Thông báo trước thay đổi breaking, cung cấp thời gian chuyển đổi và chiến lược tương thích/phiên bản hóa khi cần.
5. Kiểm tra thực tế trên gateway, backend, SDK và pipeline tích hợp, không chỉ một thư viện validator.

## 11. Bài tập áp dụng: tự xác định bộ quy tắc

Giả sử phải thiết kế endpoint `POST /v1/subscriptions`, với dữ liệu dự kiến:

```json
{
  "customerId": "cus_A12B34",
  "plan": "pro",
  "seats": 12,
  "autoRenew": true,
  "startDate": "2026-12-01",
  "couponCode": "WELCOME10"
}
```

Hãy tự chọn quy tắc rồi so sánh với gợi ý dưới đây:

| Trường | Kiểu và định dạng | Giới hạn/ràng buộc đề xuất | Câu hỏi nghiệp vụ còn lại |
|---|---|---|---|
| `customerId` | string | Bắt buộc, pattern mã khách hàng | Khách hàng có tồn tại và được phép đăng ký không? |
| `plan` | string | Bắt buộc, enum từ danh mục plan công bố | Plan còn hoạt động không? |
| `seats` | integer | Bắt buộc, minimum 1, maximum theo gói nếu có | Khách hàng có được mua số ghế đó không? |
| `autoRenew` | boolean | Có thể bắt buộc để tránh mặc định không rõ | Người dùng đã chấp nhận điều khoản gia hạn chưa? |
| `startDate` | string + `date` | Bắt buộc hoặc có giá trị mặc định được mô tả | Có cho phép chọn ngày quá khứ không? |
| `couponCode` | string | Tùy chọn, độ dài và tập ký tự phù hợp | Mã còn hiệu lực và áp dụng cho plan này không? |

Một thiết kế tốt cũng cần quy định: thiếu `autoRenew` thì server có dùng mặc định không; `couponCode: null` có khác không gửi trường không; `plan` có thể bổ sung giá trị mới theo phiên bản không; và response công bố các giá trị tính toán (giá, ngày gia hạn) ở đâu.

## 12. Danh sách rà soát trước khi công bố schema

Trước khi coi một schema là hợp đồng API sẵn sàng tích hợp, kiểm tra các điểm sau:

- [ ] Mỗi trường có kiểu phù hợp; phân biệt rõ optional, `required` và `null`.
- [ ] Các trường cần quy ước hình thức có `format`/`pattern` và quy định validator nào thực thi.
- [ ] Có giới hạn hợp lý cho độ dài, số lượng, kích thước và phạm vi giá trị.
- [ ] Enum, const và các phụ thuộc giữa trường được định nghĩa nhất quán với nghiệp vụ.
- [ ] Quyết định rõ cách xử lý thuộc tính lạ ở request và response.
- [ ] Nêu rõ dữ liệu nào chỉ được server tính, không tin giá trị do client gửi.
- [ ] Có ví dụ đúng, ví dụ sai và hợp đồng lỗi validation đủ rõ cho client sửa.
- [ ] Đã cân nhắc quyền truy cập, giới hạn tài nguyên, khả năng tương thích và thay đổi phiên bản.
- [ ] Có kiểm thử hợp đồng giữa schema công bố và validator thực tế.
- [ ] Chỉ dùng validator/schema dialect, keyword và `format` mà môi trường triển khai thực sự hỗ trợ.

Khi định nghĩa schema, mục tiêu không phải đưa càng nhiều từ khóa càng tốt. Mục tiêu là làm cho **đầu vào/đầu ra của API có thể dự đoán, kiểm tra và tiến hóa an toàn**. Chọn đúng kiểu giúp hệ thống hiểu giá trị; định dạng thống nhất biểu diễn; giới hạn bảo vệ tài nguyên; ràng buộc giữ dữ liệu nhất quán; còn tài liệu và kiểm thử hợp đồng giúp các hệ thống tích hợp hoạt động bền vững.

### Tài liệu tham khảo

- **JSON Schema Draft 2020-12** (core, validation, vocabularies): https://json-schema.org/draft/2020-12
- **JSON Schema: Understanding JSON Schema** (hướng dẫn keyword và ví dụ): https://json-schema.org/understanding-json-schema/
- **OpenAPI Specification 3.1** (Schema Object và mô tả hợp đồng HTTP): https://spec.openapis.org/oas/v3.1.1.html
- **RFC 3339** (Date and Time on the Internet): https://www.rfc-editor.org/rfc/rfc3339
- **RFC 9457** (Problem Details for HTTP APIs): https://www.rfc-editor.org/rfc/rfc9457
