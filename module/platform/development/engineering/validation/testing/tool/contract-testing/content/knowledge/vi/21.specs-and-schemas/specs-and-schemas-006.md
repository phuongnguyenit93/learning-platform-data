# JSON Schema cho kiểu dữ liệu, trường bắt buộc và giá trị null

## Mục tiêu bài học

Trong contract testing, một JSON response có thể trông đúng khi đọc bằng mắt nhưng vẫn phá vỡ consumer vì kiểu dữ liệu thay đổi, field bắt buộc bị bỏ, hoặc giá trị null được dùng ở nơi consumer không chấp nhận. **JSON Schema** cung cấp cách khai báo cấu trúc và ràng buộc dữ liệu để kiểm tra những khác biệt này một cách nhất quán.

Ba khái niệm cần phân biệt:

- **type** quy định kiểu JSON mà một giá trị phải có, ví dụ string, integer, number, boolean, object, array hoặc null.
- **required** quy định những property nào phải hiện diện trong một object.
- **nullability** quy định một property có được phép mang giá trị JSON null hay không.

required không có nghĩa là “không được null”. Một property có thể bắt buộc phải xuất hiện nhưng giá trị vẫn được phép là null nếu schema cho phép. Ngược lại, property có thể không bắt buộc nhưng nếu xuất hiện thì phải là string không-null.

Bài học thuộc chương **Đặc tả và lược đồ** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**: thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, sinh stub, cô lập dữ liệu, quản lý version và CI/CD.

Sau bài học, bạn có thể:

- Đọc và viết JSON Schema cho object, nested object, array và scalar values.
- Phân biệt property bị thiếu, property có giá trị null và property có giá trị hợp lệ.
- Dùng keyword type, required, properties, additionalProperties, enum, const và composition để diễn đạt contract.
- Hiểu integer khác number, và vì sao "123" khác 123.
- Viết schema cho request/response của API Java/Spring.
- Hiểu sự khác nhau giữa JSON Schema, OpenAPI schema, Jackson DTO và Bean Validation.
- Kết nối schema validation với Pact, Spring Cloud Contract và provider tests.
- Đánh giá tác động tương thích khi thêm field, bỏ field, đổi type hoặc cho phép null.
- Thiết kế fixtures và CI để phát hiện breaking changes mà không khóa contract quá mức.

## 1. JSON có những kiểu dữ liệu nào?

JSON có sáu nhóm type cơ bản: object, array, string, number, boolean và null. JSON Schema dùng keyword type để giới hạn kiểu giá trị.

| JSON type | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| object | {"sku":"sku-42"} | Tập hợp các property theo tên |
| array | ["VND","USD"] | Danh sách các phần tử có thứ tự |
| string | "sku-42" | Chuỗi ký tự |
| number | 19.95 | Số JSON, có thể có phần thập phân |
| integer | 199 | Số không có phần thập phân về mặt toán học |
| boolean | true | Giá trị đúng/sai |
| null | null | Giá trị rỗng được biểu diễn tường minh |

JSON không có type date, decimal, long, UUID hay enum riêng. Những khái niệm này được biểu diễn bằng string/number và có thể được ràng buộc thêm bằng keyword như format, pattern, minimum, maximum hoặc enum.

### 1.1. Type phải khớp kiểu trên wire

Ví dụ response:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "available": true
}
~~~

Các type tương ứng:

- sku: string.
- priceMinor: integer.
- available: boolean.

Những payload sau không tương đương:

~~~json
{
  "sku": "sku-42",
  "priceMinor": "199000",
  "available": "true"
}
~~~

Ở payload thứ hai, priceMinor và available là string vì có dấu ngoặc kép. Một consumer Java có thể deserialize payload đầu thành long và boolean, nhưng thất bại hoặc xử lý sai với payload thứ hai.

Đừng chỉ kiểm tra rằng field tồn tại hoặc chuỗi có thể parse thành số. Contract phải mô tả đúng JSON type mà consumer nhận.

### 1.2. integer và number

JSON Schema có cả integer và number:

- number cho phép giá trị số nguyên hoặc có phần thập phân.
- integer yêu cầu giá trị là số nguyên về mặt toán học.

Ví dụ:

~~~json
{"amount": 12}
{"amount": 12.5}
{"amount": 12.0}
~~~

Theo semantics JSON Schema, 12.0 có giá trị toán học nguyên và có thể được coi là integer; validator không nên chỉ dựa vào cách token được viết có dấu thập phân hay không. Nếu contract yêu cầu một số tiền ở đơn vị nhỏ nhất, integer thường mô tả ý định rõ hơn number.

JSON Schema integer không quy định giới hạn Java int hay long. Nếu cần giới hạn miền số, dùng minimum/maximum hoặc ràng buộc phù hợp.

## 2. Schema tối thiểu cho một object

Ví dụ schema cho response Pricing:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "sku": {
      "type": "string"
    },
    "priceMinor": {
      "type": "integer"
    },
    "currency": {
      "type": "string"
    },
    "available": {
      "type": "boolean"
    }
  }
}
~~~

Schema này nói rằng nếu các property xuất hiện thì chúng phải có type tương ứng. Tuy nhiên, schema **chưa yêu cầu bất kỳ property nào phải xuất hiện** vì chưa có keyword required.

Payload rỗng sau đây vẫn có thể hợp lệ theo schema vừa viết:

~~~json
{}
~~~

Đây là một điểm quan trọng: khai báo trong properties không tự biến property thành bắt buộc.

### 2.1. Thêm required

Muốn yêu cầu cả bốn property phải xuất hiện:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "sku": { "type": "string" },
    "priceMinor": { "type": "integer" },
    "currency": { "type": "string" },
    "available": { "type": "boolean" }
  },
  "required": [
    "sku",
    "priceMinor",
    "currency",
    "available"
  ]
}
~~~

Bây giờ object rỗng không hợp lệ vì thiếu các property bắt buộc.

required là một mảng tên property ở cấp object hiện tại. Nó không khai báo type, không tạo giá trị mặc định và không ép một property thành non-null. Type vẫn được xác định trong properties hoặc các schema áp dụng khác.

### 2.2. required áp dụng tại đúng cấp object

Ví dụ nested object:

~~~json
{
  "type": "object",
  "properties": {
    "customer": {
      "type": "object",
      "properties": {
        "id": { "type": "string" },
        "email": { "type": "string" }
      },
      "required": ["id"]
    }
  },
  "required": ["customer"]
}
~~~

Schema trên yêu cầu:

- Root object phải có customer.
- Nếu customer là object thì nó phải có id.
- email có thể bị thiếu.

required ở root không tự làm id bắt buộc. Muốn yêu cầu property bên trong, phải khai báo required trong schema của customer.

## 3. Missing, null và value là ba trạng thái khác nhau

Đây là phần quan trọng nhất của bài.

Xét property middleName:

1. **Missing:** object không có key middleName.
2. **Null:** object có key middleName và giá trị JSON null.
3. **Value:** object có key middleName với một string, ví dụ An.

Ba payload:

~~~json
{"firstName": "Minh"}
~~~

~~~json
{"firstName": "Minh", "middleName": null}
~~~

~~~json
{"firstName": "Minh", "middleName": "An"}
~~~

Ba trạng thái có semantics khác nhau. API có thể diễn giải:

- Missing: consumer không cung cấp thông tin; giữ nguyên giá trị hiện tại.
- Null: consumer chủ động xóa giá trị.
- String: consumer đặt giá trị mới.

Hoặc với response:

- Missing: provider không hỗ trợ/không trả field.
- Null: provider biết field nhưng hiện không có giá trị.
- String: có dữ liệu.

Nếu contract gộp missing và null, consumer có thể vô tình bỏ qua một chỉ thị xóa dữ liệu hoặc thất bại khi deserialize.

### 3.1. Bảng kết hợp required và null

Có hai trục độc lập:

| Property có bắt buộc? | Schema cho phép null? | Missing | null | Value hợp lệ |
| --- | --- | --- | --- | --- |
| Không | Không | PASS | FAIL | PASS |
| Không | Có | PASS | PASS | PASS |
| Có | Không | FAIL | FAIL | PASS |
| Có | Có | FAIL | PASS | PASS |

Bảng này giả định value không-null có đúng type và thỏa các ràng buộc khác.

**Ghi nhớ:** required trả lời “key có hiện diện không?”; type trả lời “giá trị thuộc kiểu nào?”. Đừng dùng một keyword để thay cho keyword còn lại.

## 4. Cho phép null bằng union type

Trong JSON Schema Draft 2020-12, có thể khai báo property chấp nhận string hoặc null bằng mảng type:

~~~json
{
  "type": "object",
  "properties": {
    "middleName": {
      "type": ["string", "null"]
    }
  }
}
~~~

Khi đó:

~~~json
{"middleName": "An"}
~~~

và

~~~json
{"middleName": null}
~~~

đều hợp lệ. Nếu middleName không có trong required, object không có field này cũng hợp lệ.

Muốn field bắt buộc nhưng cho phép null:

~~~json
{
  "type": "object",
  "properties": {
    "middleName": {
      "type": ["string", "null"]
    }
  },
  "required": ["middleName"]
}
~~~

Kết quả:

| Payload | Kết quả | Lý do |
| --- | --- | --- |
| {} | FAIL | Thiếu key bắt buộc |
| {"middleName": null} | PASS | Có key và null được cho phép |
| {"middleName": "An"} | PASS | Có key và là string |
| {"middleName": 42} | FAIL | Type không hợp lệ |

### 4.1. Cách viết tương đương bằng anyOf

Một cách khác:

~~~json
{
  "type": "object",
  "properties": {
    "middleName": {
      "anyOf": [
        { "type": "string" },
        { "type": "null" }
      ]
    }
  }
}
~~~

Schema cho phép value khớp ít nhất một schema trong anyOf. Với hai nhánh type đơn giản này, semantics tương đương union type.

Có thể dùng oneOf khi yêu cầu value phải khớp đúng một nhánh. Tuy nhiên, oneOf phức tạp hơn và có thể gây lỗi nếu một value đồng thời khớp nhiều nhánh. Với string-or-null, union type thường dễ đọc hơn.

### 4.2. Không nhầm null với empty string

Các giá trị sau khác nhau:

~~~json
{"middleName": null}
{"middleName": ""}
{"middleName": " "}
~~~

- null: không có giá trị theo semantics JSON null.
- chuỗi rỗng: string có độ dài bằng không.
- chuỗi có khoảng trắng: string có một ký tự khoảng trắng.

Nếu chỉ cho phép string không rỗng, có thể dùng minLength: 1. Nếu muốn cấm cả chuỗi chỉ có khoảng trắng, cần thêm pattern phù hợp hoặc validation nghiệp vụ. Cho phép null không có nghĩa là cho phép chuỗi rỗng.

## 5. Optional property và nullable property

Hai thuật ngữ này thường bị dùng lẫn:

- **Optional property:** property có thể không xuất hiện.
- **Nullable property:** property có thể xuất hiện với giá trị null.

Ví dụ schema:

~~~json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"]
    },
    "legalName": {
      "type": "string"
    }
  },
  "required": ["legalName"]
}
~~~

legalName bắt buộc và không-null. nickname optional và nullable.

Nếu muốn nickname optional nhưng không-null khi xuất hiện:

~~~json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": "string"
    }
  }
}
~~~

Nếu muốn nickname bắt buộc nhưng có thể null, thêm nickname vào required và giữ type union.

### 5.1. PATCH request là nơi missing/null/value đặc biệt quan trọng

Giả sử endpoint cập nhật hồ sơ:

~~~http
PATCH /api/v1/customers/customer-17
Content-Type: application/json
~~~

Một request:

~~~json
{"displayName": "Minh"}
~~~

có thể có nghĩa “chỉ cập nhật displayName, giữ nguyên phone”.

Một request:

~~~json
{"phone": null}
~~~

có thể có nghĩa “xóa phone”.

Một request:

~~~json
{"phone": "+84901234567"}
~~~

có nghĩa “đặt phone mới”.

Nếu schema chỉ cho phép field phone optional nhưng không cho null, client không thể biểu diễn thao tác xóa. Nếu schema cho null nhưng server lại coi null là “không thay đổi”, contract semantics vẫn không rõ. Cần tài liệu hóa hành vi cập nhật bên cạnh JSON Schema.

### 5.2. PUT và PATCH không nên suy ra cùng semantics

PUT thường được dùng để thay thế representation của resource; PATCH thường dùng để cập nhật một phần. Nhưng semantics cụ thể do API định nghĩa. JSON Schema chỉ kiểm tra hình dạng, type và presence; nó không tự quyết định field bị thiếu nghĩa là giữ nguyên, xóa hay dùng default.

Đừng suy ra semantics PATCH chỉ từ việc property không nằm trong required.

## 6. additionalProperties và thay đổi field

Theo mặc định, JSON Schema cho phép property không được liệt kê trong properties, trừ khi schema đặt giới hạn khác. Ví dụ:

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" }
  },
  "required": ["sku"]
}
~~~

Payload sau vẫn có thể hợp lệ:

~~~json
{
  "sku": "sku-42",
  "newMetadata": {
    "source": "mobile"
  }
}
~~~

Vì additionalProperties mặc định không bị cấm.

### 6.1. Cấm field chưa khai báo

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" }
  },
  "required": ["sku"],
  "additionalProperties": false
}
~~~

Giờ newMetadata sẽ làm validation fail.

Cấu hình strict này hữu ích khi muốn bắt typo hoặc bảo vệ request schema khỏi field lạ. Nhưng với response contract trong hệ thống cần tiến hóa additive, cấm mọi field mới có thể làm consumer cũ fail khi provider thêm property tương thích.

### 6.2. Ràng buộc kiểu của field bổ sung

additionalProperties cũng có thể nhận một schema:

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" }
  },
  "additionalProperties": {
    "type": "string"
  }
}
~~~

Trong ví dụ này, property ngoài sku được phép nhưng phải là string.

Cần chọn policy theo boundary:

- Request từ consumer đến provider có thể cần strict validation để từ chối input ngoài hợp đồng.
- Response từ provider đến consumer thường cần cân nhắc tolerant reading để hỗ trợ field additive.
- Event schema có thể cần policy khác tùy schema registry và consumer behavior.

## 7. Ràng buộc dữ liệu ngoài type

JSON Schema có nhiều keyword để làm contract cụ thể hơn.

### 7.1. String

~~~json
{
  "type": "string",
  "minLength": 1,
  "maxLength": 64,
  "pattern": "^[A-Z0-9-]+$"
}
~~~

- minLength và maxLength giới hạn độ dài.
- pattern dùng regular expression theo semantics của JSON Schema.
- format có thể chú thích hoặc được validator kiểm tra tùy dialect và cấu hình implementation.

Ví dụ SKU phải không rỗng, có chữ hoa/số/dấu gạch ngang.

### 7.2. Number và integer

~~~json
{
  "type": "integer",
  "minimum": 0,
  "maximum": 1000000000
}
~~~

Dùng để giới hạn priceMinor không âm và nằm trong miền API hỗ trợ. Nếu cần multiple-of hoặc precision rules, xem multipleOf và semantics số của validator.

### 7.3. Enum và const

~~~json
{
  "type": "string",
  "enum": ["VND", "USD", "EUR"]
}
~~~

enum giới hạn tập giá trị. const yêu cầu một giá trị duy nhất:

~~~json
{
  "type": "string",
  "const": "OrderCreated"
}
~~~

Có thể dùng để ràng buộc event type hoặc version marker khi những giá trị đó là phần contract ổn định.

### 7.4. Array

~~~json
{
  "type": "array",
  "items": {
    "type": "string"
  },
  "minItems": 1,
  "maxItems": 20,
  "uniqueItems": true
}
~~~

Schema yêu cầu mảng có từ 1 đến 20 string và không có phần tử trùng theo equality của JSON.

Nếu mỗi item là object, khai báo schema trong items; không chỉ kiểm tra outer value là array.

### 7.5. Object lồng nhau

~~~json
{
  "type": "object",
  "properties": {
    "price": {
      "type": "object",
      "properties": {
        "amountMinor": { "type": "integer", "minimum": 0 },
        "currency": { "type": "string", "enum": ["VND", "USD"] }
      },
      "required": ["amountMinor", "currency"],
      "additionalProperties": false
    }
  },
  "required": ["price"]
}
~~~

required bên trong price chỉ có hiệu lực khi price là object; vì vậy outer price cũng phải có type object và được yêu cầu nếu consumer luôn cần field đó.

## 8. Schema hoàn chỉnh cho response Pricing

Một schema minh họa theo JSON Schema Draft 2020-12:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/pricing/price-response-v1.json",
  "title": "PriceResponse",
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 1
    },
    "priceMinor": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD", "EUR"]
    },
    "available": {
      "type": "boolean"
    },
    "discountMinor": {
      "type": ["integer", "null"],
      "minimum": 0
    },
    "description": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  },
  "required": [
    "sku",
    "priceMinor",
    "currency",
    "available",
    "discountMinor"
  ],
  "additionalProperties": true
}
~~~

Semantics:

- sku, priceMinor, currency, available phải có mặt và đúng type.
- discountMinor phải có mặt nhưng có thể là integer hoặc null.
- description không bắt buộc; nếu có thì là string hoặc null.
- Các field chưa liệt kê vẫn được phép vì additionalProperties là true.

Các payload:

**Payload A — PASS: discount bằng null.**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true,
  "discountMinor": null
}
~~~

**Payload B — FAIL: thiếu discountMinor.**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true
}
~~~

**Payload C — FAIL: discountMinor là chuỗi.**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true,
  "discountMinor": "0"
}
~~~

**Payload D — PASS: description không xuất hiện.**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true,
  "discountMinor": 0
}
~~~

**Payload E — FAIL: currency ngoài enum.**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "GBP",
  "available": true,
  "discountMinor": 0
}
~~~

Ví dụ giúp thấy rõ type, required và null là các điều kiện độc lập.

## 9. Schema composition: allOf, anyOf, oneOf và not

Khi schema lớn, có thể tái sử dụng hoặc kết hợp schema con.

### 9.1. allOf

Value phải hợp lệ với tất cả schema trong mảng:

~~~json
{
  "allOf": [
    { "type": "object" },
    {
      "required": ["sku"],
      "properties": {
        "sku": { "type": "string" }
      }
    }
  ]
}
~~~

Thường dùng để ghép base schema với constraints bổ sung. Cẩn thận với additionalProperties: false trong một nhánh: property được khai báo ở nhánh khác không nhất thiết được coi là đã khai báo trong nhánh chứa additionalProperties. Trong Draft 2019-09/2020-12, unevaluatedProperties có thể phù hợp hơn cho một số composition patterns, nhưng phải kiểm tra validator/dialect hỗ trợ.

### 9.2. anyOf

Value phải hợp lệ với ít nhất một schema:

~~~json
{
  "anyOf": [
    { "type": "string" },
    { "type": "null" }
  ]
}
~~~

Phù hợp để biểu diễn nhiều dạng hợp lệ. Với nullable scalar đơn giản, union type thường ngắn hơn.

### 9.3. oneOf

Value phải hợp lệ với đúng một schema. Hữu ích khi có nhiều biến thể loại trừ nhau, ví dụ payment method card hoặc bank transfer, nhưng các nhánh cần được thiết kế để không cùng match một payload.

### 9.4. not

Value không được hợp lệ với schema con. Có thể dùng để loại một dạng cụ thể, nhưng schema phức tạp dùng not khó đọc và khó chẩn đoán hơn. Ưu tiên diễn đạt trực tiếp bằng type, enum hoặc constraints khi có thể.

## 10. format, date/time và UUID

JSON Schema core không tạo ra type date/time riêng. Giá trị thường vẫn là string:

~~~json
{
  "type": "string",
  "format": "date-time"
}
~~~

format có thể được validator xử lý như annotation hoặc assertion tùy dialect/vocabulary và cấu hình. Một số validator không bật format assertion mặc định. Nếu consumer phụ thuộc format chính xác, kiểm tra validator configuration và có test chứng minh chuỗi sai định dạng bị từ chối.

Ví dụ:

- date: ngày theo format tương ứng.
- date-time: timestamp có timezone theo RFC 3339.
- uuid: identifier dạng UUID nếu validator hỗ trợ format đó.
- email: địa chỉ email theo mức kiểm tra của implementation.

Không dùng format như bảo đảm mọi implementation kiểm tra giống nhau. Nếu cần một pattern nghiêm ngặt, có thể thêm pattern; tuy nhiên regex cũng cần được kiểm thử với validator thực tế.

## 11. default không tự điền giá trị

Một schema có thể khai báo:

~~~json
{
  "type": "object",
  "properties": {
    "currency": {
      "type": "string",
      "default": "VND"
    }
  }
}
~~~

Keyword default chủ yếu là annotation mô tả giá trị mặc định gợi ý. JSON Schema validation không tự thêm property currency vào instance chỉ vì schema có default.

Nếu provider muốn trả currency mặc định, implementation phải thực sự tạo field đó. Nếu consumer gửi request thiếu currency và server tự áp dụng VND, đó là behavior API cần test riêng.

Tương tự, required không tạo field, và nullable không đồng nghĩa có default null.

## 12. JSON Schema, OpenAPI, Jackson và Bean Validation

Các lớp này thường cùng xuất hiện trong Java/Spring nhưng có mục đích khác nhau.

| Công cụ/khái niệm | Mục đích | Điểm cần lưu ý |
| --- | --- | --- |
| JSON Schema | Mô tả/validate JSON instances | Có dialect/version và validator semantics |
| OpenAPI Schema Object | Mô tả schema trong API document | OpenAPI 3.0 và 3.1 có khác biệt quan trọng |
| Jackson DTO | Map JSON sang Java objects và ngược lại | Cấu hình serializer/deserializer ảnh hưởng missing/null |
| Jakarta Bean Validation | Validate object sau khi deserialize | Không thay thế kiểm tra JSON wire type/presence trong mọi trường hợp |
| Pact matching rules | Kiểm tra interaction consumer/provider | Không tự động tương đương với JSON Schema validation |
| Spring Cloud Contract DSL | Sinh provider tests/stubs từ contract source | Matcher behavior phụ thuộc DSL/tool version |

### 12.1. OpenAPI 3.0 và 3.1 về nullability

Trong OpenAPI 3.0, nullable: true là cách phổ biến để cho phép null trong Schema Object:

~~~yaml
type: string
nullable: true
~~~

OpenAPI 3.1 dựa trên JSON Schema Draft 2020-12 semantics nhiều hơn; cách biểu diễn union type như sau phù hợp với JSON Schema:

~~~yaml
type:
  - string
  - "null"
~~~

Không trộn nullable: true của OpenAPI 3.0 với JSON Schema thuần rồi mong mọi validator xử lý giống nhau. Cần xác định tài liệu là JSON Schema standalone hay OpenAPI Schema Object, và phiên bản OpenAPI nào.

### 12.2. Jackson có thể làm missing và null khó phân biệt

Khi deserialize JSON thành DTO Java, field reference có thể là null trong cả hai trường hợp:

- JSON không có property.
- JSON có property với giá trị null.

Nếu ứng dụng cần phân biệt hai trạng thái, DTO thông thường với field nullable có thể không đủ. Có thể cần custom deserializer, presence flag, wrapper/patch model hoặc cách biểu diễn update command rõ ràng.

Khi serialize response, cấu hình như JsonInclude NON_NULL có thể bỏ qua field null, khiến wire output biến null thành missing. Đây là thay đổi contract đáng kể nếu consumer mong đợi key xuất hiện với null.

### 12.3. Bean Validation không tự thay thế JSON Schema

Ví dụ DTO:

~~~java
public record PriceResponse(
    @NotBlank String sku,
    @NotNull Long priceMinor,
    @NotBlank String currency,
    @NotNull Boolean available
) {}
~~~

Các annotation Bean Validation kiểm tra object sau khi framework tạo object và chạy validation. Chúng không nhất thiết bắt được mọi khác biệt wire-level:

- Missing field có thể được deserialize thành null rồi bị NotNull bắt, nhưng kết quả phụ thuộc DTO, constructor và deserializer.
- Unknown JSON fields có thể bị ignore hoặc reject theo Jackson config.
- Type coercion có thể chuyển chuỗi thành số tùy cấu hình.
- Field null và missing có thể trở nên indistinguishable.
- Validation chỉ chạy nếu controller/framework gọi validation đúng cách.

Dùng JSON Schema hoặc contract matcher để kiểm tra wire representation; dùng Bean Validation cho object constraints; test cả serialization/deserialization thật khi hai lớp này ảnh hưởng consumer.

## 13. Kết hợp JSON Schema với Pact

Pact consumer-driven testing mô tả các interactions mà consumer cần. Pact artifacts thường chứa request/response examples và matching rules theo Pact Specification. Điều đó không có nghĩa Pact tự động dùng một JSON Schema độc lập làm toàn bộ contract.

Một số hướng kết hợp:

1. Consumer test tạo Pact interactions với matching rules đủ cụ thể.
2. Một bước riêng validate fixtures/request/response against JSON Schema.
3. Provider verification chạy các Pact interactions trên provider.
4. CI quản lý schema artifact/version và Pact artifact/version có quan hệ rõ ràng.
5. Không coi schema validation PASS là thay thế provider verification.

Ví dụ consumer cần:

- priceMinor là number/integer.
- currency phải là VND trong interaction này.
- available là boolean.

Pact Java DSL có thể mô tả type matcher cho number/boolean và exact value cho currency. JSON Schema có thể kiểm tra payload mẫu rộng hơn với type, enum và required. Hai bộ kiểm tra bổ trợ nhau, nhưng phải tránh để matcher Pact lỏng hơn schema mà consumer thực sự cần.

### 13.1. Contract cần mô tả consumer behavior, không chỉ schema tổng quát

Một JSON Schema chung có thể cho phép currency là VND, USD hoặc EUR. Nhưng Checkout có thể chỉ hỗ trợ VND trong một flow. Pact interaction nên thể hiện expectation cụ thể mà consumer phụ thuộc, còn schema có thể mô tả tập giá trị hợp lệ rộng hơn cho API.

Không dùng schema rộng để kết luận mọi consumer đều tương thích với mọi giá trị.

## 14. Kết hợp JSON Schema với Spring Cloud Contract

Spring Cloud Contract mô tả interactions bằng Groovy/YAML DSL và sinh provider tests/stubs. Contract DSL có matcher cho body/headers; schema validation có thể được bổ sung ở provider tests hoặc test utilities nếu dự án cần.

Ví dụ contract body:

~~~groovy
response {
    status OK()
    body(
        sku: "sku-42",
        priceMinor: 199000,
        currency: "VND",
        available: true
    )
    bodyMatchers {
        jsonPath('$.priceMinor', byType())
        jsonPath('$.available', byType())
    }
}
~~~

Đây là matcher minh họa theo SCC DSL; cú pháp và mức hỗ trợ phải khớp version dự án.

Nếu project có JSON Schema artifact, có thể thêm test xác minh response instance với schema tương ứng. Cần bảo đảm schema validation thực sự chạy trên body được serialize, không chỉ trên một Java DTO trước khi Jackson tạo JSON.

### 14.1. Một nguồn sự thật hay hai nguồn?

Nếu vừa duy trì JSON Schema vừa duy trì SCC contract source, có nguy cơ drift:

- Schema cho phép discountMinor null nhưng SCC contract không.
- Schema yêu cầu currency nhưng generated stub bỏ field.
- SCC matcher chấp nhận number rộng hơn schema integer.
- Một bên cho phép field mới, bên kia đặt additionalProperties false.

Đặt rõ trách nhiệm:

- Schema mô tả cấu trúc payload dùng chung giữa nhiều consumer.
- Pact/SCC mô tả interaction cụ thể tại một boundary.
- CI kiểm tra các fixture/contracts liên quan không mâu thuẫn.
- Khi thay đổi type/required/nullability, review cả schema và interactions bị ảnh hưởng.

Không tạo hai bản contract độc lập chỉ để có nhiều định dạng.

## 15. Thiết kế schema cho request và response

Request và response có thể cần policy khác nhau.

### 15.1. Request schema

Request là dữ liệu consumer gửi. Provider thường cần xác định rõ:

- Field bắt buộc để xử lý.
- Field nào có thể null.
- Field nào không được phép.
- Field unknown được reject hay ignore.
- Default được áp dụng ra sao.
- Error response khi type sai hoặc thiếu field.

Ví dụ request tạo order:

~~~json
{
  "type": "object",
  "properties": {
    "customerId": { "type": "string", "minLength": 1 },
    "currency": { "type": "string", "enum": ["VND", "USD"] },
    "note": { "type": ["string", "null"], "maxLength": 500 }
  },
  "required": ["customerId", "currency"],
  "additionalProperties": false
}
~~~

note optional và nullable; nếu thiếu, provider có thể dùng semantics mặc định; nếu null, provider cần xử lý null theo policy. additionalProperties false khiến provider từ chối field ngoài schema nếu validator được dùng để enforce.

### 15.2. Response schema

Response là dữ liệu provider gửi. Consumer có thể cần tolerant reading:

~~~json
{
  "type": "object",
  "properties": {
    "orderId": { "type": "string" },
    "status": { "type": "string", "enum": ["CREATED", "PENDING"] },
    "note": { "type": ["string", "null"] }
  },
  "required": ["orderId", "status"],
  "additionalProperties": true
}
~~~

Trong ví dụ, note optional và nullable; consumer chấp nhận field bổ sung. Cách này hỗ trợ additive evolution nhưng không có nghĩa consumer phải ignore mọi field hoặc chấp nhận mọi status.

### 15.3. Cân nhắc strictness ở từng chiều

| Chiều | Strictness thường cần cân nhắc | Lý do |
| --- | --- | --- |
| Consumer request → provider | Strict input validation có thể hữu ích | Bắt typo, input sai type hoặc field không được phép |
| Provider response → consumer | Tolerant với field additive khi an toàn | Tránh consumer cũ fail vì provider thêm field |
| Event producer → event consumer | Phụ thuộc schema governance | Nhiều consumer có thể nâng cấp lệch nhịp |
| Internal command | Có thể strict hơn public response | Ownership và rollout phối hợp dễ hơn |

Đây là nguyên tắc thiết kế, không phải quy tắc bắt buộc cho mọi API. Quyết định phải dựa vào consumer thực tế và compatibility policy.

## 16. Schema evolution: thêm, bỏ và đổi type

Mỗi thay đổi cần xem cả ba trạng thái missing/null/value.

| Thay đổi | Tác động có thể có | Cần kiểm tra |
| --- | --- | --- |
| Thêm optional field | Thường additive nếu consumer bỏ qua unknown fields | Deserializer và strict schema của consumer |
| Thêm required field vào request | Consumer cũ không gửi field sẽ fail | Deployed consumer versions |
| Thêm required field vào response | Consumer cũ có thể không biết field; schema exact có thể fail | Consumer strictness và generated contracts |
| Đổi string thành integer | Breaking type change | Java DTO, serializer và Pact matchers |
| Cho phép null | Consumer có thể nhận trạng thái trước đây không thể có | Null handling trong code |
| Bỏ khả năng null | Provider có thể ngừng trả null; thường thu hẹp domain | Consumers dựa vào null behavior |
| Đổi null thành missing | Có thể đổi semantics PATCH/response | Presence handling và serializer |
| Bỏ field optional | Consumer có thể đang dùng field | Consumer versions còn deployed |
| Đổi enum value | Consumer parser/switch có thể fail | Unknown enum behavior |
| Đặt additionalProperties false | Field additive mới bị reject | Tất cả producer/consumer payloads |

### 16.1. Thêm field không tự động là breaking hay non-breaking

Nếu provider thêm description vào response và consumer bỏ qua field không biết, thay đổi thường tương thích. Nhưng nếu consumer dùng strict schema với additionalProperties false, hoặc Java deserializer được cấu hình reject unknown properties, consumer có thể fail.

Ngược lại, thêm field optional vào request không đảm bảo provider cũ hiểu field đó. Nếu consumer bắt đầu gửi field mới mà provider cũ reject unknown properties, request có thể fail.

Đánh giá compatibility phải theo chiều thay đổi và policy parsing thực tế.

### 16.2. Nullability thay đổi có thể phá vỡ code Java

Nếu trước đây priceMinor luôn là integer, consumer có thể dùng primitive long. Nếu provider bắt đầu trả null, primitive không thể biểu diễn null và deserialization có thể fail hoặc dùng giá trị mặc định tùy cấu hình.

Nếu provider đổi description từ null sang omitted, consumer có thể không phân biệt được trạng thái “được biết là không có mô tả” với “field không được gửi”.

Đừng xem null là chi tiết serialization nhỏ; nó là một giá trị trên wire có thể ảnh hưởng logic nghiệp vụ.

## 17. Ví dụ Java/Spring: kiểm tra missing và null ở boundary

DTO đơn giản:

~~~java
public record CustomerPatch(
    String displayName,
    String phone
) {}
~~~

DTO này không nhất thiết giữ được sự khác biệt giữa missing và explicit null sau deserialization. Nếu endpoint PATCH cần ba trạng thái, có thể dùng model riêng:

~~~java
public sealed interface FieldUpdate<T> {
    record Absent<T>() implements FieldUpdate<T> {}
    record Present<T>(T value) implements FieldUpdate<T> {}
}
~~~

Một custom deserializer/patch parser có thể ánh xạ:

- Key không xuất hiện → Absent.
- Key có null → Present(null).
- Key có value → Present(value).

Đây là ý tưởng mô hình hóa, không phải implementation Jackson đầy đủ. Trong project thật, cần test parser với ba JSON instances riêng biệt và đảm bảo serializer không làm mất semantics.

### 17.1. Kiểm tra ba payload độc lập

| JSON input | Trạng thái mong đợi |
| --- | --- |
| {} | Không yêu cầu thay đổi phone |
| {"phone":null} | Yêu cầu xóa phone nếu API quy định |
| {"phone":"+84901234567"} | Cập nhật phone |

Nếu implementation biến cả ba thành cùng một Java null, API không thể thực hiện semantics phân biệt. JSON Schema có thể xác nhận payload thuộc cấu trúc hợp lệ; code cần bảo toàn presence information để thực thi behavior.

## 18. Validation test strategy trong Java/Spring

Một bộ test hữu ích có thể chia theo tầng:

1. **Schema unit tests:** validate fixtures PASS/FAIL theo JSON Schema.
2. **Serialization tests:** Jackson serialize/deserialize đúng type, missing và null.
3. **Controller/API tests:** request/response thực có đúng schema.
4. **Consumer contract tests:** Pact interactions hoặc consumer expectations cụ thể.
5. **Provider verification:** provider đáp ứng Pact/SCC contracts.
6. **Compatibility checks:** schema/contract evolution không phá consumer versions đang hỗ trợ.

Ví dụ test cases cho PriceResponse:

| Case | Input/response | Kết quả |
| --- | --- | --- |
| Happy path | priceMinor: 199000 | PASS |
| Missing required | Bỏ priceMinor | FAIL |
| Explicit null không được phép | priceMinor: null | FAIL |
| Wrong type | priceMinor: "199000" | FAIL |
| Negative amount | priceMinor: -1 | FAIL nếu minimum 0 |
| Nullable optional | description: null | PASS nếu schema cho phép |
| Omitted optional | Bỏ description | PASS nếu không required |
| Unknown property | Thêm source | Theo additionalProperties |
| Currency ngoài enum | currency: GBP | FAIL nếu enum giới hạn |

### 18.1. Đừng chỉ validate DTO trước serialization

Nếu mục tiêu là kiểm tra wire contract, hãy lấy JSON thực được ứng dụng serialize hoặc body HTTP thực, rồi validate instance đó. DTO có thể đúng kiểu Java nhưng serializer có thể:

- Bỏ null field.
- Đổi tên property.
- Chuyển enum thành tên hoặc ordinal.
- Serialize date/time với format khác.
- Coerce numeric type.
- Thêm wrapper hoặc cấu trúc lồng nhau.

Schema cần được áp dụng tại đúng boundary cần bảo vệ.

### 18.2. Đừng dùng schema validation thay business validation

Schema có thể kiểm tra priceMinor là integer không âm. Nó không nhất thiết kiểm tra giá có khớp campaign, tax, discount hoặc quyền truy cập của khách hàng.

Chia trách nhiệm:

- Schema: cấu trúc, type, presence và constraints dữ liệu có thể biểu diễn.
- Bean Validation: object-level input constraints.
- Domain/service tests: business invariants.
- Contract tests: behavior mà consumer phụ thuộc tại boundary.
- Integration tests: persistence, messaging và hệ thống phối hợp.

## 19. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Field nằm trong properties nhưng vẫn thiếu mà PASS | Chưa khai báo required | Thêm required ở đúng object level |
| Field required nhưng null vẫn PASS | Schema cho phép null qua type union/anyOf | Quy định non-null type nếu cần |
| Field optional nhưng null FAIL | Không cho null trong type | Thêm null vào union nếu đó là behavior mong muốn |
| "42" PASS dù cần integer | Validator/coercion layer chuyển string thành số hoặc schema chưa check type | Validate raw JSON instance, kiểm tra coercion |
| 12.5 PASS cho integer | Schema dùng number thay vì integer hoặc validator không theo semantics mong muốn | Xác nhận schema và validator dialect |
| Null bị biến thành missing | Jackson NON_NULL hoặc custom serialization | Kiểm tra serialized HTTP body |
| Missing và null thành cùng Java null | DTO/deserializer mất presence information | Dùng patch model/custom deserializer |
| Field mới làm consumer cũ fail | additionalProperties false hoặc reject unknown properties | Kiểm tra schema và Jackson configuration |
| format date-time không bắt chuỗi sai | Format assertion chưa bật hoặc validator khác dialect | Kiểm tra validator configuration |
| OpenAPI 3.0 schema không nhận type array null | Dùng cú pháp JSON Schema 2020-12 trong Schema Object 3.0 | Dùng nullable theo OAS 3.0 hoặc nâng OAS 3.1 |
| SCC contract PASS nhưng schema FAIL | Hai bộ matcher/constraints không tương đương | So sánh source và generated behavior |
| Pact PASS nhưng schema FAIL | Pact interaction không kiểm tra toàn bộ schema constraints | Thêm schema validation hoặc matcher cần thiết |
| Schema PASS nhưng provider behavior sai | Schema chỉ kiểm tra instance shape | Chạy provider verification và business tests |
| CI dùng schema cũ | Schema artifact/version không được pin | Ghi schema version/checksum và dependency |
| allOf với additionalProperties từ chối field | Schema composition không chia sẻ evaluated properties như mong đợi | Xem unevaluatedProperties và dialect support |

## 20. Bài tập thực hành

Bạn xây dựng Pricing API cho Checkout. Response mong đợi:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "discountMinor": null,
  "description": null,
  "available": true
}
~~~

### Phần A — Viết JSON Schema

1. Khai báo schema Draft 2020-12 cho root object.
2. Yêu cầu sku, priceMinor, currency, discountMinor, available.
3. Cho phép discountMinor là integer hoặc null.
4. Cho phép description optional và nullable.
5. Giới hạn currency bằng enum.
6. Cấm hoặc cho phép additional properties theo quyết định public API.
7. Thêm minimum cho price và discount.

### Phần B — Kiểm tra missing/null/type

8. Tạo fixture bỏ discountMinor.
9. Tạo fixture có discountMinor: null.
10. Tạo fixture discountMinor: "0".
11. Tạo fixture bỏ description.
12. Tạo fixture description: null.
13. Tạo fixture priceMinor: 199000.0 và xác định validator theo semantics integer xử lý thế nào.
14. Ghi rõ mỗi fixture PASS/FAIL và keyword quyết định.

### Phần C — Java/Spring và contract testing

15. Tạo DTO Java cho response và kiểm tra Jackson serialization.
16. Kiểm tra cấu hình NON_NULL có làm missing thay cho null không.
17. Viết một consumer Pact interaction với type matcher phù hợp.
18. Viết provider verification hoặc SCC contract cho cùng response.
19. Xác minh JSON Schema và Pact/SCC matchers không mâu thuẫn.
20. Đánh giá tác động nếu provider thêm field, đổi type hoặc bỏ khả năng null.
21. Thiết kế CI để validate schema fixtures và chạy provider verification.
22. Nếu là PATCH request, mô hình hóa riêng missing, null và value để giữ semantics.

**Tiêu chí đạt:** phân biệt đúng ba trạng thái missing/null/value; schema kiểm tra đúng type và required ở từng cấp object; hiểu giới hạn JSON Schema so với Jackson, Bean Validation, Pact và Spring Cloud Contract; có test cho các thay đổi tiến hóa quan trọng.

## 21. Checklist review JSON Schema trong contract testing

- [ ] Đã khai báo $schema đúng dialect mà validator hỗ trợ.
- [ ] Root và nested objects có type object.
- [ ] properties mô tả đúng JSON type trên wire.
- [ ] required nằm ở đúng cấp object.
- [ ] Field required/non-null không vô tình chấp nhận null.
- [ ] Field optional/nullable có semantics được ghi rõ.
- [ ] Missing, null và empty string được phân biệt.
- [ ] Number/integer được dùng đúng.
- [ ] String constraints, enum và format có ý nghĩa với consumer.
- [ ] Array items được kiểm tra đúng cấu trúc.
- [ ] additionalProperties được chọn theo compatibility policy.
- [ ] default không bị hiểu nhầm là validator tự điền dữ liệu.
- [ ] OpenAPI 3.0/3.1 nullability syntax không bị trộn.
- [ ] Jackson serialization không làm thay đổi presence/null semantics ngoài ý muốn.
- [ ] Pact/SCC matcher không mâu thuẫn với schema.
- [ ] Schema validation chạy trên JSON tại boundary phù hợp.
- [ ] Có fixtures cho missing, null, wrong type và additional fields.
- [ ] Schema version được quản lý và truy vết trong CI.
- [ ] Business invariants được kiểm tra ở tầng phù hợp, không dựa riêng vào schema.

## Tổng kết

**JSON Schema tách bạch ba câu hỏi: property có xuất hiện không, giá trị có kiểu gì, và null có được phép không.** required chỉ kiểm tra presence; type giới hạn kiểu; nullable cần được khai báo tường minh bằng union type hoặc schema composition phù hợp. Missing, null và value có thể mang semantics khác nhau, đặc biệt trong PATCH request và event payloads. Trong Java/Spring, cần đối chiếu schema với Jackson serialization/deserialization, Bean Validation và matching rules của Pact/Spring Cloud Contract. Khi validate JSON thực tại boundary, kiểm tra fixtures cho đủ ba trạng thái và quản lý schema version cùng contract artifacts, team có thể phát hiện sớm các thay đổi kiểu dữ liệu hoặc nullability gây breaking changes.
