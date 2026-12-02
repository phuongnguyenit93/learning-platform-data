# JSON schema validation: kiểm soát cấu trúc và dữ liệu API trước khi xử lý nghiệp vụ

## 1. JSON schema validation là gì và giải quyết vấn đề nào?

**JSON (JavaScript Object Notation)** là định dạng trao đổi dữ liệu phổ biến của REST API, webhook, message queue và các hệ thống tích hợp. JSON có cú pháp đơn giản: object, array, string, number, boolean và `null`. Khi một JSON parser đọc thành công một request, nó mới chứng minh rằng **biểu diễn dữ liệu có thể được phân tích theo cú pháp JSON**; nó chưa chứng minh request có đúng hợp đồng API hay người gửi có quyền yêu cầu thao tác tương ứng.

**JSON Schema** là một ngôn ngữ khai báo các ràng buộc trên **dữ liệu JSON**: kiểu, field bắt buộc, tập giá trị, giới hạn số, độ dài chuỗi, cấu trúc object/array và những quan hệ điều kiện. **JSON schema validation** là việc đối chiếu một JSON instance với schema mà ứng dụng đã phê duyệt, rồi từ chối dữ liệu không đạt trước khi đưa vào logic nghiệp vụ.

Ví dụ API tạo đơn hàng chỉ chấp nhận `customerId`, một danh sách `items` và `shippingMethod`. Nếu không kiểm tra schema, request có thể mang thêm `isAdmin`, `priceOverride`, một số lượng hàng quá lớn hoặc kiểu dữ liệu bất ngờ. JSON hoàn toàn có thể **đúng cú pháp nhưng sai ý định**.

Bài **“JSON schema validation”**, thuộc chương **API và JSON** của mô-đun **Injection Prevention**, đặt JSON Schema trong hệ thống phòng vệ khi dữ liệu ít tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Bài liên hệ với SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection: schema giữ dữ liệu theo **shape và miền giá trị đã duyệt**, nhưng **không** thay thế parameterized queries, output encoding hay authorization tại sink cuối.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **JSON parsing**, **JSON Schema validation**, **business validation** và **authorization**.
2. Định nghĩa schema có kiểu cụ thể, field bắt buộc, field bổ sung bị cấm và giới hạn object/array.
3. Sử dụng đúng các từ khóa của JSON Schema Draft 2020-12 như `type`, `properties`, `required`, `additionalProperties`, `unevaluatedProperties`, `enum` và `oneOf`.
4. Hiểu các giới hạn của `pattern`, `format`, `default`, `readOnly`/`writeOnly` và những metadata keyword khác.
5. Triển khai kiểm tra trong Node.js/Ajv hoặc Python/jsonschema theo hướng **không ép kiểu hoặc tự sửa request âm thầm**.
6. Kiểm soát các trường hợp khó: duplicate JSON keys, parser differences, Unicode, numeric precision, `null` và field bị bỏ qua.
7. Giảm nguy cơ mass assignment, operator injection và DoS; tách schema khỏi policy về user/tenant.
8. Thiết kế ma trận kiểm thử và quy trình đổi phiên bản schema an toàn.

## 2. Bốn ranh giới: parser, schema, nghiệp vụ và sink

```mermaid
flowchart TD
    A["HTTP / queue / webhook: JSON bytes không tin cậy"] --> B["Giới hạn bytes, content type, decoding"]
    B --> C["Strict JSON parser: syntax / duplicate-key policy"]
    C --> D["JSON Schema do server phê duyệt"]
    D --> E["Business validation và authorization"]
    E --> F["Typed DTO / service command"]
    F --> G["DB, file, URL, template... với API an toàn riêng"]
    G --> H["Response + audit có kiểm soát"]
    A -.-> I["Không dùng input làm schema / query / command source tùy ý"]
```

| Lớp | Chứng minh điều gì? | Không thể tự chứng minh |
| --- | --- | --- |
| Transport | Request thuộc phương thức/content type được phép, không quá số byte | JSON có đúng field, quyền hay không |
| JSON parser | Dữ liệu đúng cú pháp JSON và theo chính sách decoder | Kiểu nghiệp vụ/field có được phép hay không |
| JSON Schema validator | Instance đạt ràng buộc kiểu, shape, enum, độ dài, cấu trúc | Owner/tenant, inventory, giá thực, SQL injection ở resolver |
| Service/business validation | Điều kiện phụ thuộc database, quyền và trạng thái hiện tại | Query/file/HTML được dựng đúng ngữ cảnh hay không |
| Backend sink | Các giá trị không phá cú pháp SQL/NoSQL/OS/HTML... | Business rule đúng nếu app bỏ qua ACL |

**Ví dụ:** `{"customerId":"cus_42"}` có thể hợp lệ về schema, nhưng caller của tenant A không đương nhiên được đặt hàng cho `cus_42` thuộc tenant B. Ngược lại, một JSON object đã qua kiểm tra schema vẫn có thể gây SQL injection nếu code nối một field string vào SQL text.

### Tại sao phải validate ngay ở boundary?

- Giảm khả năng một trường bất ngờ đi sâu vào hệ thống.
- Cho client lỗi nhất quán, có mã lỗi ổn định.
- Tạo hợp đồng có thể dùng lại trong test, tài liệu API và code review.
- Ngăn nhiều trường hợp **type confusion** và **over-posting** trước khi domain model được thay đổi.
- Giới hạn một phần khối lượng xử lý trước khi gọi backend đắt đỏ.

Nhưng nếu transport đã phải parse một JSON body không giới hạn mới chạy schema validator, hệ thống **vẫn có thể bị DoS trước khi validation bắt đầu**. Cần chặn request size và tài nguyên ở từng giai đoạn.

## 3. JSON và JSON Schema: hai ngôn ngữ khác nhau

JSON instance:

```json
{
  "customerId": "cus_42",
  "items": [{"sku": "SKU-100", "quantity": 2}],
  "shippingMethod": "STANDARD"
}
```

Một schema tương ứng:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["customerId", "items", "shippingMethod"],
  "properties": {
    "customerId": {"type": "string"},
    "items": {"type": "array"},
    "shippingMethod": {"enum": ["STANDARD", "EXPRESS"]}
  },
  "additionalProperties": false
}
```

Hai vai trò cần phân biệt:

- **Instance** là dữ liệu mà request gửi tới. Nó không được tự quyết định policy.
- **Schema** là policy do server lựa chọn, được lưu/publish như cấu hình hoặc source code đã review.

**Không cho client tự gửi một JSON Schema để “chứng minh” chính request của họ hợp lệ.** Nếu caller có thể chọn schema thoải mái, họ có thể chọn schema quá rộng hoặc vô hiệu các ràng buộc. Một hệ thống cung cấp tính năng thiết kế schema cho khách hàng là use case riêng: cần giới hạn ngôn ngữ, nguồn `$ref`, tài nguyên compile và quyền publish.

### Draft và dialect

JSON Schema có nhiều phiên bản/dialect, chẳng hạn Draft 7, 2019-09 và 2020-12. Các từ khóa, behavior của reference và hỗ trợ trong thư viện **không hoàn toàn giống nhau**. Bài này dùng **Draft 2020-12** làm nền và chỉ rõ trường hợp cần lưu ý theo validator.

Khai báo `"$schema": "https://json-schema.org/draft/2020-12/schema"` giúp chỉ rõ dialect; nó **không tự cập nhật hoặc tải thư viện**. Ứng dụng cần dùng validator thật sự hỗ trợ dialect đó, cấu hình và kiểm thử trên phiên bản triển khai.

## 4. Thiết kế schema API tạo đơn hàng

Giả sử API tạo đơn hàng chỉ cho phép input gồm:

- `customerId`: ID theo hợp đồng.
- `items`: từ 1 đến 20 dòng, mỗi dòng có `sku` và `quantity`.
- `shippingMethod`: một trong `STANDARD` hoặc `EXPRESS`.
- `couponCode`: mã tùy chọn.

Không nhận `totalPrice`, `isPaid`, `role`, `tenantId` hay SQL filter từ client làm field có thẩm quyền.

### Schema Draft 2020-12 đầy đủ

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:example:schemas:create-order:v1",
  "title": "CreateOrderRequest",
  "type": "object",
  "required": ["customerId", "items", "shippingMethod"],
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 5,
      "maxLength": 52,
      "pattern": "^cus_[A-Za-z0-9_-]{1,48}$"
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "items": {
        "type": "object",
        "required": ["sku", "quantity"],
        "properties": {
          "sku": {
            "type": "string",
            "minLength": 1,
            "maxLength": 64,
            "pattern": "^[A-Za-z0-9_-]+$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          }
        },
        "additionalProperties": false
      }
    },
    "shippingMethod": {
      "enum": ["STANDARD", "EXPRESS"]
    },
    "couponCode": {
      "type": "string",
      "minLength": 1,
      "maxLength": 32
    }
  },
  "additionalProperties": false
}
```

### Diễn giải theo lớp

| Ràng buộc | Mục đích | Điều còn phải làm |
| --- | --- | --- |
| `type: object` | Không nhận array, string, số làm request root | Giới hạn body, parser policy |
| `required` | Đảm bảo ba field có mặt | `null` cần xử lý bằng type, không chỉ required |
| `properties` | Gắn schema riêng cho từng field được biết | Không tự ngăn field lạ nếu thiếu `additionalProperties` |
| `additionalProperties: false` | Chặn field root/item không được khai báo | Không thay thế permission trên field được khai báo |
| `minItems` / `maxItems` | Giới hạn số dòng hàng | Kiểm tra tồn kho, số lượng tổng và tính tiền |
| `type: integer` + `minimum` / `maximum` | Không nhận số lượng âm/quá lớn | Business cap theo SKU và tồn kho |
| `enum` | Giới hạn tập shipping methods | Caller có được chọn EXPRESS ở khu vực này không |
| `minLength` / `maxLength` | Giới hạn độ dài theo semantics của spec | Giới hạn bytes transport và normalization |
| `pattern` | Giới hạn hình thức identifier | Kiểm tra **toàn bộ ID** và quyền sở hữu |
| `$id` / `$schema` | Nhận diện schema và dialect | Version governance, không dùng ID từ client để fetch tùy ý |

**Chú ý quan trọng về dấu `$` trong regex:** trong nhiều regex engine, `$` có thể khớp **trước một line terminator cuối**, không chỉ ở cuối tuyệt đối của string. JSON Schema `pattern` có semantics tìm một match, không tự bao toàn chuỗi. Vì vậy với những identifier quan trọng về quyền, service nên dùng một **full-string validator** hoặc so khớp exact theo định dạng hẹp sau schema; không xem ví dụ `"^...$"` là biện pháp duy nhất bảo đảm không có newline ở cuối.

### Bước nghiệp vụ sau schema

Một request đã hợp lệ vẫn phải qua:

1. Xác thực principal và xác định tenant từ context đáng tin.
2. Kiểm tra `customerId` thuộc phạm vi mà caller được đặt hàng.
3. Kiểm tra từng SKU tồn tại, được phép mua, số lượng và inventory.
4. Tính giá trên **server**, không dùng tổng tiền do client tự khai.
5. Kiểm tra coupon theo thời điểm, tenant, sản phẩm và quyền.
6. Tạo đơn qua transaction/service với ràng buộc nhất quán.

**JSON Schema xác minh dữ liệu có hình dạng đúng. Domain service xác minh hành động có được phép.**

## 5. Object keywords: `required`, `properties` và field bổ sung

### 5.1. `properties` không tự biến một field thành bắt buộc

```json
{
  "type": "object",
  "properties": {
    "email": {"type": "string"}
  }
}
```

Schema trên **vẫn cho phép `{}`** vì `email` không nằm trong `required`. Muốn field xuất hiện, phải khai báo:

```json
{
  "type": "object",
  "required": ["email"],
  "properties": {
    "email": {"type": "string", "minLength": 1}
  },
  "additionalProperties": false
}
```

`required` kiểm tra **field có tồn tại**, không tự cấm `null`. Chính `type: string` trong `properties` mới từ chối `null`.

### 5.2. Field bổ sung: chọn policy có chủ đích

```json
{
  "type": "object",
  "properties": {
    "name": {"type": "string"}
  },
  "additionalProperties": false
}
```

Input `{"name":"A","isAdmin":true}` bị từ chối. Đây là lựa chọn tốt cho request object có tập field hẹp, đặc biệt trước khi map sang domain command.

Ngược lại, `additionalProperties: true` hoặc bỏ keyword này cho phép các field không được định nghĩa trong `properties`, trừ khi có ràng buộc khác. Điều này đôi khi hợp lệ cho metadata object, nhưng phải kiểm soát namespace, kiểu, độ dài, số lượng key và **không map vào thuộc tính đặc quyền**.

### 5.3. `patternProperties` và `propertyNames`

Nếu một hệ thống cần bản đồ tùy biến có key tuân theo quy tắc:

```json
{
  "type": "object",
  "maxProperties": 10,
  "propertyNames": {
    "pattern": "^[a-z][a-z0-9_]{0,31}$"
  },
  "additionalProperties": {
    "type": "string",
    "maxLength": 100
  }
}
```

- `propertyNames` kiểm tra **tên key**.
- `additionalProperties` dạng schema kiểm tra **giá trị** của các property không thuộc `properties`/`patternProperties`.
- `maxProperties` giới hạn số key.
- `patternProperties` dùng regex để chọn những property names cần áp một subschema; phải review regex và semantics.

Không dùng object metadata do user nhập làm **ORM update object, command arguments hoặc query operators** chỉ vì tên key đúng một regex đơn giản.

## 6. `additionalProperties` và `unevaluatedProperties` trong schema composition

Một bẫy phổ biến khi dùng `allOf` là tưởng `additionalProperties: false` “nhìn xuyên” vào các field được khai báo bên trong schema con.

### Mẫu dễ sai

```json
{
  "allOf": [
    {
      "type": "object",
      "properties": {
        "id": {"type": "string"}
      }
    }
  ],
  "additionalProperties": false
}
```

Ở vị trí này, `additionalProperties` đánh giá dựa trên những property được nhận diện trong **cùng schema object** theo quy tắc của keyword; nó không đơn giản coi tất cả `properties` của `allOf` là khai báo tại cấp cha. Kết quả có thể từ chối luôn `id`, trái điều developer mong đợi.

Với Draft 2020-12 và validator hỗ trợ đầy đủ, `unevaluatedProperties` có thể đóng field còn lại **sau** khi các subschema áp dụng được đánh giá:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "allOf": [
    {
      "properties": {
        "id": {"type": "string"}
      },
      "required": ["id"]
    },
    {
      "properties": {
        "status": {"enum": ["ACTIVE", "PAUSED"]}
      }
    }
  ],
  "unevaluatedProperties": false
}
```

**Cần lưu ý:**

- `unevaluatedProperties` phụ thuộc annotation và những nhánh subschema được đánh giá; semantics phức tạp hơn `additionalProperties`.
- Thư viện phải hỗ trợ đúng dialect; validator cũ có thể không nhận hoặc không xử lý giống mong đợi.
- Khi có `$ref`, `if/then/else`, `oneOf` và `anyOf`, hãy test **từng nhánh**, không tự giả định danh sách field hợp lệ.
- Nếu có thể, thiết kế request schema **phẳng và rõ ràng**; đừng thêm composition không cần thiết vào API security boundary.

## 7. Array, nested object và collection constraints

### 7.1. `items`, `minItems` và `maxItems`

```json
{
  "type": "array",
  "minItems": 1,
  "maxItems": 20,
  "items": {
    "type": "string",
    "minLength": 1,
    "maxLength": 64
  }
}
```

Schema giới hạn **số phần tử và shape của từng phần tử**. Nó không xác minh các ID trong danh sách thuộc user hoặc tenant nào.

### 7.2. `uniqueItems` không thay business uniqueness

```json
{
  "type": "array",
  "maxItems": 20,
  "uniqueItems": true,
  "items": {
    "type": "string"
  }
}
```

`uniqueItems` so sánh giá trị JSON theo semantics của validator. Hai object khác nhau về field phụ có thể vẫn được coi khác nhau, dù nghiệp vụ nhận chúng là **cùng một SKU**. Nếu cần mỗi SKU xuất hiện một lần, kiểm tra **tập SKU** ở service layer. Ngoài ra, so sánh deep equality với các collection lớn có thể gây chi phí đáng kể: **giới hạn `maxItems` trước**.

### 7.3. `contains`, `minContains` và `maxContains`

Draft 2020-12 hỗ trợ ràng buộc số phần tử thỏa một subschema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "array",
  "maxItems": 10,
  "contains": {
    "type": "object",
    "properties": {
      "primary": {"const": true}
    },
    "required": ["primary"]
  },
  "minContains": 1,
  "maxContains": 1
}
```

Ví dụ biểu diễn điều kiện **đúng một object có `primary: true`** trong danh sách. Muốn **mỗi item** đều có schema hẹp, phải bổ sung `items` và field policies. Không dùng riêng `contains` để thay validation toàn bộ collection.

### 7.4. Tuple và `prefixItems`

Với dữ liệu dạng tuple cố định, Draft 2020-12 dùng `prefixItems` và `items` phù hợp. Đừng lẫn cú pháp của `items` giữa Draft 7 và 2020-12 khi chuyển version.

Tuy nhiên, với HTTP business API, **object có tên field** thường dễ đọc, dễ mở rộng và ít rủi ro nhầm thứ tự hơn tuple chứa ý nghĩa ngầm.

## 8. Chuỗi, Unicode, regex `pattern` và `format`

### 8.1. `minLength` / `maxLength` không phải giới hạn byte

JSON Schema định nghĩa độ dài string dựa trên **Unicode code points** theo semantics của tiêu chuẩn. Trong JavaScript, `string.length` đếm **UTF-16 code units**, còn `Buffer.byteLength` đo số byte UTF-8 khi encode. Những giá trị này có thể khác nhau với emoji hoặc ký tự ngoài BMP.

Ví dụ:

```js
const sample = "😀";

console.log(sample.length);                  // 2 UTF-16 units
console.log([...sample].length);             // 1 code point
console.log(Buffer.byteLength(sample, "utf8")); // 4 bytes
```

Vì thế, **schema maxLength không thay thế HTTP body byte limit**. Với field quan trọng về storage/index, cần định nghĩa giới hạn theo ký tự, code point, grapheme hay bytes và kiểm tra theo hệ thống thực dùng.

### 8.2. `pattern` là regex search semantics

JSON Schema keyword `pattern` sử dụng regex theo định hướng ECMA-262 trong tiêu chuẩn. Validator có thể biên dịch bằng regex engine của runtime; một số feature/Unicode behavior có thể khác giữa JavaScript, Python hoặc Java. Không dùng regex phức tạp không portable khi schema cần chạy qua nhiều ngôn ngữ.

Quan trọng: `pattern` **không mặc định bao toàn chuỗi**. Schema:

```json
{"type": "string", "pattern": "[A-Za-z0-9]+"}
```

có thể chấp nhận một string chỉ **chứa một đoạn** alphanumeric cùng ký tự khác. Nếu hợp đồng là chỉ gồm các ký tự cho phép, cần anchor đúng engine và kiểm tra full-string tại service cho identifier nhạy cảm.

Một regex có backtracking xấu còn có thể gây **ReDoS** ngay trong schema validation; review `pattern` và `patternProperties` như source code, giới hạn input và tránh cho user sửa schema tùy ý.

### 8.3. `format` không tự là assertion

Một schema có thể khai báo:

```json
{
  "type": "string",
  "format": "email",
  "maxLength": 254
}
```

Trong JSON Schema Draft 2020-12, `format` có phân biệt **annotation** và **assertion vocabulary**. Không được mặc định rằng mọi validator **sẽ từ chối** một email sai định dạng chỉ vì có `format: email`. Việc kiểm tra format phụ thuộc dialect/vocabulary, thư viện, plugin và cấu hình.

Với Ajv 8, các format phổ biến thường được cung cấp qua plugin như `ajv-formats` khi dự án chủ động cài đặt; phải test đúng cấu hình. Ngay cả khi một format email/URI/date-time được kiểm tra thành công, nó **không chứng minh** email có thật, URL được backend phép fetch hoặc người gửi có quyền.

### 8.4. `contentEncoding` và `contentMediaType`

Các metadata liên quan nội dung của một JSON string (ví dụ encoding/loại nội dung) **không nên được hiểu là luôn decode, validate file hoặc sanitize nội dung**. Cần xem chính sách validator/dialect; nếu nhận base64, phải giới hạn **bytes sau decode**, định dạng tệp và thao tác xử lý tiếp theo.

**Không dùng JSON Schema để thay parser an toàn** của HTML, XML, URL, CSV hoặc những ngôn ngữ nằm trong giá trị string.

## 9. Số, precision và `integer` trong JSON

JSON có cú pháp `number`, nhưng cách runtime lưu trữ số khác nhau.

```json
{
  "quantity": 2,
  "unitPriceCents": 125000
}
```

### Các rủi ro cần kiểm soát

- JSON Schema `type: integer` kiểm tra giá trị số nguyên theo semantics của instance. Một giá trị `1.0` có thể được coi là integer về mặt toán học, tùy parser/coercion và representation.
- JavaScript `Number` dùng IEEE-754 double: integer rất lớn có thể mất chính xác trước khi schema validation chạy.
- JSON text như `1e309` có thể được một số parser chuyển thành số không hữu hạn; service phải yêu cầu `Number.isFinite` khi phù hợp.
- `NaN` và `Infinity` không phải literal JSON chuẩn, nhưng một số decoder cho phép chúng ở chế độ không chuẩn. Cần tắt behavior ấy ở boundary.
- Đối với giá tiền, sử dụng **integer cents** trong khoảng phù hợp hoặc decimal string với parser exact, không ngầm tính tiền bằng floating point.
- `minimum`/`maximum` giới hạn khoảng giá trị; `exclusiveMinimum`/`exclusiveMaximum` có semantics riêng và phiên bản JSON Schema cần đúng.
- `multipleOf` hữu ích cho bước giá trị nhưng có thể gặp vấn đề numeric precision/implementation; hãy kiểm thử với biểu diễn thực của runtime.

### Schema ví dụ cho số tiền

```json
{
  "type": "integer",
  "minimum": 0,
  "maximum": 1000000000
}
```

Đây là quy tắc giới hạn dữ liệu, **không quyết định client được phép khai giá**. Nếu đơn giá phải lấy từ catalog phía server, request **không nên có field tiền** dù schema có thể kiểm tra nó.

## 10. Logic điều kiện: `oneOf`, `anyOf`, `allOf`, `if/then/else`

Một API có thể hỗ trợ nhiều biến thể dữ liệu theo **discriminator nghiệp vụ**. Ví dụ phương thức liên hệ bằng email hoặc SMS.

### 10.1. `oneOf`: đúng một nhánh

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "oneOf": [
    {
      "type": "object",
      "required": ["kind", "email"],
      "properties": {
        "kind": {"const": "EMAIL"},
        "email": {"type": "string", "minLength": 3, "maxLength": 254}
      },
      "additionalProperties": false
    },
    {
      "type": "object",
      "required": ["kind", "phone"],
      "properties": {
        "kind": {"const": "SMS"},
        "phone": {"type": "string", "minLength": 6, "maxLength": 24}
      },
      "additionalProperties": false
    }
  ]
}
```

`oneOf` yêu cầu **đúng một** nhánh thành công. `anyOf` chấp nhận **ít nhất một**, còn `allOf` yêu cầu **tất cả**. Với một discriminator `kind` cố định, các nhánh `oneOf` dễ loại trừ nhau và dễ review hơn các nhánh chồng lấn.

**Lưu ý:** validator vẫn cần xét các nhánh, nên schema quá lớn hoặc nhiều `oneOf` lồng nhau có thể làm tăng chi phí. Không cho client tự tạo schema phức tạp rồi bắt server compile không giới hạn.

### 10.2. `if/then/else`

```json
{
  "type": "object",
  "required": ["method"],
  "properties": {
    "method": {"enum": ["PICKUP", "DELIVERY"]},
    "address": {"type": "string", "minLength": 5, "maxLength": 500}
  },
  "if": {
    "properties": {
      "method": {"const": "DELIVERY"}
    },
    "required": ["method"]
  },
  "then": {
    "required": ["address"]
  },
  "else": {
    "not": {"required": ["address"]}
  },
  "additionalProperties": false
}
```

Schema này yêu cầu `address` khi `method = DELIVERY` và cấm `address` khi `PICKUP`. Phần `required` trong `if` rất quan trọng: một subschema chỉ có `properties.method` có thể vacuously valid khi field `method` vắng mặt.

### 10.3. `dependentRequired` và `dependentSchemas`

Có thể dùng những keyword này khi một field kéo theo yêu cầu có field khác hoặc một subschema khác. Tuy nhiên, chúng vẫn chỉ diễn đạt **ràng buộc dữ liệu**, không tự biết tồn kho, tài khoản đang đăng nhập hoặc trạng thái giao dịch hiện tại.

## 11. `$ref`, registry và schema không đáng tin

Schema có thể tái sử dụng cấu trúc qua `$defs` và `$ref`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "Sku": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    }
  },
  "type": "object",
  "properties": {
    "sku": {"$ref": "#/$defs/Sku"}
  },
  "required": ["sku"],
  "additionalProperties": false
}
```

`$ref` là cơ chế tái sử dụng/phân giải schema, **không phải trường hợp dữ liệu request được tự chọn một URL để backend fetch**.

### Chính sách an toàn cho reference resolution

1. Schema chính và dependencies được **server phê duyệt/pin version**.
2. Ưu tiên `$defs`/`$ref` nội bộ hoặc registry offline đã duyệt.
3. Không nhận arbitrary remote `$ref` do request hoặc tenant chưa được cấp quyền kiểm soát.
4. Nếu sản phẩm cố ý hỗ trợ import schema, đặt allowlist scheme/origin, chặn redirect ngoài chính sách, hạn chế DNS/IP, timeout và quotas; tốt hơn là **fetch/publish qua pipeline quản trị riêng**, không trong request validation.
5. Cache và giới hạn số schema, số reference, độ sâu/chu kỳ và số lần compile.
6. Cần hiểu `$dynamicRef` và `$dynamicAnchor` ở Draft 2020-12 nếu dùng; không xem mọi reference là một chuỗi thay thế đơn giản.
7. Không dùng schema registry URL chưa xác minh làm đường đọc file/mạng ở quyền của API process.

**SSRF không tự xảy ra từ ký tự `$ref` trong JSON instance.** Nó phụ thuộc vào việc **schema loader/validator thực sự đi tải remote resource**. Một số validator chỉ resolve schema đã đăng ký và mặc định không fetch ngoài. Rủi ro xuất hiện nếu ứng dụng bật/viết remote loader không được kiểm soát.

## 12. Node.js với Ajv: validate schema trước khi tạo business command

Đây là ví dụ với **Ajv 8 dùng dialect Draft 2020-12**. API import và cấu hình có thể cần điều chỉnh theo môi trường ESM/CommonJS thực tế; hãy kiểm tra đúng phiên bản thư viện của dự án.

### 12.1. Compile schema trusted một lần

```js
import Ajv2020 from "ajv/dist/2020.js";

const schema = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  type: "object",
  required: ["customerId", "items", "shippingMethod"],
  properties: {
    customerId: {
      type: "string",
      minLength: 5,
      maxLength: 52,
      pattern: "^cus_[A-Za-z0-9_-]{1,48}$",
    },
    items: {
      type: "array",
      minItems: 1,
      maxItems: 20,
      items: {
        type: "object",
        required: ["sku", "quantity"],
        properties: {
          sku: {
            type: "string", minLength: 1, maxLength: 64,
            pattern: "^[A-Za-z0-9_-]+$",
          },
          quantity: {
            type: "integer", minimum: 1, maximum: 100,
          },
        },
        additionalProperties: false,
      },
    },
    shippingMethod: { enum: ["STANDARD", "EXPRESS"] },
    couponCode: {
      type: "string", minLength: 1, maxLength: 32,
    },
  },
  additionalProperties: false,
};

const ajv = new Ajv2020({
  strict: true,
  allErrors: false,
  coerceTypes: false,
  useDefaults: false,
  removeAdditional: false,
});

export const validateCreateOrder = ajv.compile(schema);
```

**Vì sao lựa chọn này quan trọng?**

- `strict: true` giúp phát hiện một số lỗi/mơ hồ trong **schema source** trong quá trình compile; không có nghĩa JSON input tự an toàn về mọi mặt.
- `coerceTypes: false` tránh việc validator tự chuyển `"2"` thành số `2` hoặc thay đổi kiểu input.
- `useDefaults: false` không tự điền field rồi tạo ra semantics ngoài ý định.
- `removeAdditional: false` không âm thầm xóa field lạ; kết hợp `additionalProperties: false` để **từ chối request** ngoài hợp đồng.
- `allErrors: false` chỉ nhằm giảm số lỗi được thu thập/chi phí và rủi ro lộ chi tiết; không thay thế quota parser.
- Schema do code quản lý và được compile **một lần**, không tạo validator mới từ JSON do mỗi client gửi.
- Không dùng custom formats ở ví dụ này; nếu thêm `format`, phải đăng ký và kiểm thử plugin/vocabulary phù hợp.

### 12.2. Nhận bytes và kiểm tra dữ liệu

```js
import { TextDecoder } from "node:util";

const decoder = new TextDecoder("utf-8", { fatal: true });
const MAX_BODY_BYTES = 16 * 1024;

function badRequest() {
  // API thực nên chuyển lỗi này thành 400 với mã ổn định.
  return new Error("INVALID_CREATE_ORDER_REQUEST");
}

export function decodeCreateOrder(rawBody) {
  if (!Buffer.isBuffer(rawBody) ||
      rawBody.length < 1 ||
      rawBody.length > MAX_BODY_BYTES) {
    throw badRequest();
  }

  let data;
  try {
    const jsonText = decoder.decode(rawBody);
    data = JSON.parse(jsonText);
  } catch {
    throw badRequest();
  }

  // Cần giới hạn depth/parse workload và duplicate keys riêng;
  // JSON.parse của JavaScript không tự reject duplicate keys.
  if (!validateCreateOrder(data)) {
    throw badRequest();
  }

  // Bảo đảm regex khớp toàn bộ identifier, kể cả khi
  // dấu $ có thể khớp trước newline cuối trong một engine.
  function exactMatch(pattern, value) {
    const match = pattern.exec(value);
    return match !== null && match[0] === value;
  }

  if (!exactMatch(/^cus_[A-Za-z0-9_-]{1,48}$/, data.customerId) ||
      !data.items.every((item) =>
        exactMatch(/^[A-Za-z0-9_-]+$/, item.sku))) {
    throw badRequest();
  }

  // Tạo command mới gồm đúng các field hợp lệ;
  // không spread data vào entity/trạng thái đặc quyền.
  return {
    customerId: data.customerId,
    items: data.items.map((line) => ({
      sku: line.sku,
      quantity: line.quantity,
    })),
    shippingMethod: data.shippingMethod,
    ...(Object.hasOwn(data, "couponCode")
      ? { couponCode: data.couponCode }
      : {}),
  };
}
```

Giả định `validateCreateOrder` và `schema` ở cùng module hoặc được import từ module cấu hình trusted. Hàm trên minh họa ranh giới **bytes → UTF-8 → JSON.parse → Ajv → DTO mới**.

**Giới hạn quan trọng của ví dụ:**

- `JSON.parse` mặc định **không từ chối duplicate JSON object keys**. Nếu hợp đồng yêu cầu reject duplicate, cần một JSON parser/streaming decoder hỗ trợ strict duplicate-key detection trước khi có JS object; **không dùng regex để tìm duplicate keys**.
- Body limit 16 KiB kiểm soát bytes đầu vào, nhưng một JSON object có nesting cực sâu vẫn có thể làm parser/validator đệ quy tốn tài nguyên. Với input đe dọa cao, dùng parser có depth/node constraints hoặc cô lập worker phù hợp; không coi Ajv tự bảo đảm mọi quota.
- Với Unicode có ký tự bất thường, cần xác định policy decode và representation trong các thành phần khác nhau; `TextDecoder` với `fatal: true` từ chối byte sequence UTF-8 không hợp lệ.
- Một `number` cực lớn có thể mất precision hoặc thành `Infinity` khi parse ở runtime. Giới hạn `quantity <= 100` trong ví dụ ngăn nhận giá trị đó cho quantity, nhưng các trường numeric khác cần bounds/`Number.isSafeInteger` phù hợp.
- `pattern` trong schema minh họa chưa tự chứng minh ID tuyệt đối không có newline cuối; ví dụ đã bổ sung **kiểm tra full-string trên ID/SKU** sau schema. Ngoài ra còn phải xác minh ID thực thuộc registry/tenant trong service.
- Với production, HTTP middleware vẫn phải giới hạn **trước khi buffer toàn bộ body**, áp authentication/rate limiting và tối thiểu hóa thông tin lỗi.

### 12.3. Không bao giờ lấy schema source từ field request

```js
// KHÔNG AN TOÀN về policy nếu client tự chọn schema.
// const validate = ajv.compile(req.body.schema);
// if (validate(req.body.data)) { ... }
```

Nếu sản phẩm thật sự cung cấp “schema builder”, đó là một chức năng đặc quyền khác: cần giới hạn dialect, keyword, reference, compile cost, publish rights và cách áp dụng schema; không dùng nó như ranh giới bảo vệ endpoint nhạy cảm.

## 13. Python với jsonschema: kiểm tra JSON parser và Draft 2020-12

Python `json` chuẩn có thể dùng với `jsonschema` để áp schema, nhưng cần chú ý **duplicate keys**, nonstandard numeric literals và JSON byte limits.

### 13.1. Bộ decoder strict cho ví dụ hẹp

```python
import json
from jsonschema import Draft202012Validator

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["name", "quantity"],
    "properties": {
        "name": {
            "type": "string",
            "minLength": 1,
            "maxLength": 100,
        },
        "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100,
        },
    },
    "additionalProperties": False,
}

Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)

def unique_keys(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("DUPLICATE_JSON_KEY")
        output[key] = value
    return output

def reject_nonstandard_number(value):
    raise ValueError("NON_STANDARD_JSON_NUMBER")

def parse_request(raw: bytes):
    if not isinstance(raw, bytes) or not (1 <= len(raw) <= 8192):
        raise ValueError("INVALID_BODY_SIZE")

    text = raw.decode("utf-8", errors="strict")

    data = json.loads(
        text,
        object_pairs_hook=unique_keys,
        parse_constant=reject_nonstandard_number,
    )

    VALIDATOR.validate(data)

    # Không dùng raw dict để mass-assign entity nội bộ.
    return {
        "name": data["name"],
        "quantity": data["quantity"],
    }
```

### Phân tích

- `object_pairs_hook` nhận các cặp key/value theo thứ tự parser đọc và **từ chối duplicate keys**, kể cả ở object lồng sâu.
- `parse_constant` từ chối `NaN`/`Infinity` và những literal không thuộc JSON chuẩn mà `json.loads` có thể chấp nhận theo mặc định.
- `check_schema` kiểm tra schema do developer quản lý theo dialect; không dùng schema do request cung cấp.
- `VALIDATOR.validate` kiểm tra instance; nếu lỗi, service phải chuyển thành response có **mã lỗi phù hợp**, không in nguyên serialized error chứa PII/paths.
- Python `bool` là subtype của `int` trong ngôn ngữ, nhưng `jsonschema` có type checking riêng; test cần xác minh `true` không được nhận như `integer`.
- JSON numbers rất lớn, nesting sâu và parser exceptions vẫn phải chịu quotas và exception handling. Schema không bảo vệ memory nếu parser đọc dữ liệu quá lớn trước khi kiểm tra.

**Khác biệt engine:** JSON Schema `pattern` hướng tới semantics ECMA-262, nhưng Python validators có thể dựa vào Python regex trong triển khai. Nếu schema có những pattern phức tạp, phải test **cùng fixtures trên từng validator ngôn ngữ**, không mặc định semantics đồng nhất.

### 13.2. Không auto-fix input khi contract muốn từ chối

Một số tool/validator hỗ trợ **coercion**, tự thêm defaults hoặc loại field không biết. Những tính năng đó có thể hữu ích trong cấu hình nội bộ nhưng có thể khiến API nhận dữ liệu khác với thứ client gửi:

```text
Request:
    {"quantity": "2", "isAdmin": true}

Policy mong đợi:
    INVALID_REQUEST

Auto-mutation ngoài ý định:
    quantity: "2" -> 2
    isAdmin: true -> bị xóa
    request được coi là hợp lệ
```

Với security boundary, thường nên **từ chối rõ ràng** và yêu cầu client sửa request; nếu có nhu cầu normalize/coerce, cần định nghĩa chính xác transformation order, ghi dấu audit và test nhất quán giữa các tầng.

## 14. Duplicate keys, parser khác nhau và canonical representation

JSON object dùng tên property; nhưng cùng một payload có thể được giải thích khác giữa các parser, middleware hoặc ngôn ngữ khi gặp **duplicate keys**.

Ví dụ:

```json
{
  "role": "viewer",
  "role": "admin"
}
```

Nhiều decoder chọn **giá trị cuối**, một số có thể từ chối, còn hệ thống kiểm tra chữ ký/gateway và service có thể dùng library khác nhau. Nếu hai thành phần hiểu khác nhau, một request có thể vượt qua kiểm tra ở nơi này nhưng mang ý nghĩa khác ở nơi sau.

### Chính sách nên có

1. Quy định **reject duplicate object member names** tại JSON decoder ở trust boundary nếu cần deterministic contract.
2. Bật strict duplicate detection bằng thư viện hỗ trợ. JSON Schema chạy **sau khi parse** không thể khôi phục thông tin rằng source từng có duplicate key nếu parser đã ghi đè nó.
3. Kiểm tra **invalid UTF-8** và các trường hợp string escapes theo decoder policy; không để gateway và backend dùng hai cách decode khác nhau.
4. Không tự viết phát hiện duplicate bằng regex: chuỗi JSON có quote, escapes, nesting khiến regex giản lược dễ sai.
5. Nếu có HMAC/signature trên JSON, định nghĩa ký cái gì (raw bytes hay canonicalized representation) và parser/coercion policy; không giả định JSON objects có một biểu diễn byte duy nhất.
6. Kiểm tra numeric precision và `1` so với `1.0` qua các parser khác nhau; ý nghĩa nghiệp vụ không nên dựa vào một quyết định ép kiểu ngầm.
7. Bảo vệ ở **transport, deserializer, schema và service** bằng cùng contract; không có một bước thứ hai tự decode/normalize input sau validation rồi dùng biểu diễn khác.

**Điểm chính:** schema validation là phép kiểm trên **giá trị JSON mà validator nhận được**, không phải là bằng chứng mọi thành phần đã hiểu raw bytes giống nhau.

## 15. Schema validation không chặn injection ở sink tiếp theo

### 15.1. SQL: string hợp lệ vẫn là dữ liệu không tin cậy

```js
// KHÔNG AN TOÀN dù payload đã đạt JSON Schema.
const sql = "SELECT * FROM orders WHERE customer_id = '" +
  request.customerId + "'";
```

Một schema cho `customerId: string` hoặc regex ID hẹp làm giảm input bất thường, nhưng **không thay thế SQL parameterization**. Hãy giữ SQL source cố định:

```js
async function listOrders(db, context, request) {
  if (!context?.principalId || !context?.tenantId) {
    throw new Error("UNAUTHENTICATED");
  }

  const result = await db.query(
    "SELECT id, state FROM orders " +
      "WHERE tenant_id = $1 AND customer_id = $2",
    [context.tenantId, request.customerId],
  );

  return result.rows;
}
```

Còn phải kiểm tra `request.customerId` thuộc tập resource mà caller được xem. SQL bind chặn giá trị biến thành SQL syntax, **không cấp quyền dữ liệu**.

### 15.2. NoSQL: không pass raw object/filter

```js
// KHÔNG AN TOÀN khi request.filter là object JSON từ client.
// db.collection("orders").find(request.filter)
```

Nếu cho user chọn toàn bộ predicate, họ có thể đưa key/toán tử khác với hợp đồng như `$ne`, `$or` hoặc operator/path của engine. Thay bằng schema input cụ thể và query builder do code quản lý:

```js
const doc = await db.collection("orders").findOne({
  tenantId: context.tenantId,
  customerId: { $eq: request.customerId },
});
```

Ngay cả JSON object có `additionalProperties: false` vẫn cần **authorization** và mapping rõ ràng cho từng query field. Đừng tái dùng metadata client làm collection name, operator hay update document tùy ý.

### 15.3. Regex, file, URL, template, shell và HTML

| Sink | Sai lầm sau schema | Phòng vệ bổ sung |
| --- | --- | --- |
| Regex | Dùng một chuỗi từ JSON làm regex source | Literal search hoặc escape theo regex engine |
| File | Dùng field `filePath` để mở file | File ID registry, path containment, no-follow/open-time controls |
| URL fetch | Fetch URL có format URI hợp lệ | Scheme/host/IP/redirect/SSRF policy |
| OS command | Ghép field vào shell command string | Command/argument API và allowlist |
| Template | Biến field thành template source | Template trusted, text/data binding |
| HTML | Đưa JSON string vào `innerHTML` | Output encoding/textContent/sanitizer theo context |
| CSV | Xuất string thành spreadsheet cell | CSV quoting **và** formula-injection policy |

**Không có “sanitization toàn cục” cho mọi sink.** JSON Schema giúp giới hạn dữ liệu tại boundary; khi dữ liệu đi vào một ngôn ngữ khác, cần API và encoding theo ngữ cảnh đó.

## 16. Mass assignment, trường đặc quyền và field-level authorization

Một request có thể chứa những field không nên do client quyết định:

```json
{
  "customerId": "cus_42",
  "items": [{"sku": "SKU-100", "quantity": 2}],
  "shippingMethod": "STANDARD",
  "isPaid": true,
  "tenantId": "another_tenant",
  "totalPriceCents": 1
}
```

Schema tạo đơn ở mục 4 từ chối object này vì `additionalProperties: false`. Nhưng kiểm tra ở schema chỉ là **một lớp**. Domain service vẫn cần tránh:

```js
// KHÔNG NÊN: copy trực tiếp object request vào database entity.
// await repository.insert({ ...requestBody });
```

### Mapping có kiểm soát

```js
async function createOrder(service, context, validated) {
  if (!context?.principalId || !context?.tenantId) {
    throw new Error("UNAUTHENTICATED");
  }

  return service.createAuthorized({
    tenantId: context.tenantId,
    principalId: context.principalId,
    customerId: validated.customerId,
    items: validated.items.map((item) => ({
      sku: item.sku,
      quantity: item.quantity,
    })),
    shippingMethod: validated.shippingMethod,
    ...(validated.couponCode !== undefined
      ? { couponCode: validated.couponCode }
      : {}),
  });
}
```

Bên trong `service.createAuthorized` vẫn phải kiểm tra customer/sku ownership, tồn kho, coupon, hạn mức và tính giá **trên server**. Schema có thể chấp nhận một `customerId` đúng regex nhưng không biết principal có quyền trên customer đó không.

### Prototype pollution ở JavaScript

`JSON.parse` một mình không tự sửa prototype của mọi object chỉ vì payload có key `__proto__`. Rủi ro thường xuất hiện khi code **deep merge**, set thuộc tính theo đường dẫn hoặc dùng thư viện xử lý map không an toàn. `additionalProperties: false` giúp không nhận các key lạ trong request object hẹp, nhưng còn cần tránh merge raw input vào object cấu hình/privileged state.

## 17. Resource limits: không để parser hoặc validator trở thành DoS sink

Một request có thể **sai schema** nhưng vẫn khiến parser/validator phải xử lý rất nhiều bytes trước khi biết nó sai.

### Các giới hạn cần kết hợp

| Tài nguyên | Rủi ro | Biện pháp |
| --- | --- | --- |
| HTTP body bytes | Payload khổng lồ trước parse | Max body/upload bytes ngay ở transport |
| Decompressed bytes | Nội dung nén nhỏ nhưng phình lớn | Quota sau giải nén và trước parser |
| JSON nesting depth | Stack/heap hoặc parser recursion | Depth limit ở decoder/validator hoặc worker cô lập |
| Số object/array nodes | Graph JSON quá rộng | Node/collection quota, schema `maxItems`/`maxProperties` |
| Độ dài field | Text rất dài, Unicode phức tạp | `maxLength` cộng byte quotas |
| Regex complexity | `pattern`/`patternProperties` gây backtracking | Review regex, giới hạn input, engine/timeout phù hợp |
| Schema compilation | Schema quá lớn/nhiều `$ref` | Compile trusted schemas trước, cache có giới hạn |
| Validation errors | Rất nhiều lỗi được tạo và phản hồi | Giới hạn error count, redaction, không lộ raw input |
| CPU/time | Validation hoặc xử lý nghiệp vụ lâu | Deadline/cancellation/worker quotas |
| Concurrency | Nhiều request hợp lệ cùng lúc | Rate limit, queue bound, memory budget |
| Backend data | Schema hợp lệ nhưng truy vấn nhiều records | Pagination, query timeout, row limit |
| Logging | Input/lỗi quá dài | Structured logs có redaction/truncation |

**`maxItems: 20` không thay `maxDepth`**; `maxLength: 100` không thay tổng byte limit. Một schema phẳng/hẹp có thể giúp giảm chi phí, nhưng nếu body rất lớn hoặc có cấu trúc ngoài schema, parser vẫn phải đọc nó để từ chối.

### Validation phải fail closed

- Nếu không load/compile được schema yêu cầu, **không fallback sang accept-all**.
- Nếu validator báo lỗi hoặc timeout, **không tiếp tục thực hiện command nghiệp vụ**.
- Nếu một schema mới chưa được review/publish, không tự dùng version do client chỉ định.
- Nếu quá trình parse/validate lỗi, response phải thể hiện request bị từ chối, không trả một object mặc định rồi chạy.
- Nếu có auto-coercion hoặc remove unknown fields, phải là quyết định có chủ đích với bộ test tương ứng; không âm thầm cho qua.

## 18. Kiểm thử JSON schema validation theo từng ranh giới

### 18.1. Ma trận kiểm thử

| Ca kiểm thử | Payload/tình huống | Kỳ vọng |
| --- | --- | --- |
| Request hợp lệ | Đủ customerId/items/shippingMethod | Parse/validate thành công |
| Object root sai kiểu | `[]`, `null`, string | Từ chối |
| Thiếu required | Không có `items` | Từ chối |
| Required có `null` | `items: null` | Từ chối qua `type: array` |
| Field rỗng | `items: []` | Từ chối qua `minItems` |
| Quá nhiều items | 21 dòng | Từ chối qua `maxItems` |
| Item sai kiểu | Array chứa string thay vì object | Từ chối |
| Field item lạ | Thêm `priceOverride` | Từ chối qua nested `additionalProperties` |
| Field root lạ | Thêm `isAdmin` | Từ chối |
| String quá dài | `sku` > 64 ký tự | Từ chối |
| Identifier khác format | `customerId` không đúng quy tắc | Từ chối |
| Identifier có newline cuối | `"cus_42\\n"` | Kiểm tra full-string policy; không chỉ dựa vào `$` anchor |
| Numeric string | `quantity: "2"` | Từ chối nếu không bật coercion |
| Decimal quantity | `quantity: 1.5` | Từ chối |
| Quantity ngoài range | `0` hoặc `101` | Từ chối |
| Number quá lớn | Giá trị vượt range/safe integer | Từ chối, không silent precision loss |
| Nonstandard number | JSON literal `NaN` / `Infinity` | Strict JSON parser từ chối |
| Shipping method lạ | `"DRONE"` | Từ chối qua enum |
| Coupon omitted | Không có `couponCode` | Hợp lệ nếu optional |
| Coupon null | `couponCode: null` | Từ chối nếu chỉ type string |
| Duplicate JSON key | Hai `shippingMethod` | Strict parser từ chối nếu đó là policy |
| Invalid UTF-8 | Byte sequence hỏng | Strict transport/parser từ chối |
| Schema source bị thay | Request gửi `$schema`/`$ref` để điều khiển policy | Bị coi là field lạ, không tải schema mới |
| Remote schema reference | Registry bị chỉnh trỏ URL ngoài | Không fetch ngoài allowlist |
| Regex input | Text chứa metacharacters | Không phá syntax ở sink tiếp theo |
| Unknown property với `allOf` | Field chưa được evaluated | `unevaluatedProperties` hoạt động theo dialect |
| `oneOf` overlap | Hai branch cùng chấp nhận | Bị từ chối nếu không đúng một |
| Conditional rule | DELIVERY thiếu address | Từ chối |
| Array uniqueness nghiệp vụ | Trùng SKU ở các object khác nhau | Service kiểm tra trùng SKU |
| Customer khác tenant | ID hợp lệ nhưng owner khác | Authorization từ chối |
| Backend SQL | String giống SQL fragment | Query parameter binding; không thay SQL source |
| MongoDB operator | Raw `$ne` object trong request | Schema/builder không đưa operator tùy ý vào query |
| Mass assignment | `isPaid`, `tenantId` | Không tạo privileged state |
| Depth/size budget | Payload sâu/rộng/quá byte | Quota chặn trước side effect |
| Error response | Input chứa token giả/PII | Không echo secret/stack trace |
| Schema upgrade | Thêm field/oneOf mới | Regression về compatibility và security |

### 18.2. Vitest cho Ajv schema

```js
import { describe, expect, it } from "vitest";

// Giả định validateCreateOrder được export từ module trusted
// chứa schema/ajv ở mục 12.
import { validateCreateOrder, decodeCreateOrder } from "./order-schema.js";

const valid = {
  customerId: "cus_42",
  items: [{ sku: "SKU-100", quantity: 2 }],
  shippingMethod: "STANDARD",
};

describe("CreateOrder JSON Schema", () => {
  it("nhận request đúng hợp đồng", () => {
    expect(validateCreateOrder(valid)).toBe(true);
  });

  it("từ chối field root và item không được khai báo", () => {
    expect(validateCreateOrder({
      ...valid,
      isPaid: true,
    })).toBe(false);

    expect(validateCreateOrder({
      ...valid,
      items: [{ sku: "SKU-100", quantity: 2, price: 1 }],
    })).toBe(false);
  });

  it("không ép kiểu numeric string", () => {
    expect(validateCreateOrder({
      ...valid,
      items: [{ sku: "SKU-100", quantity: "2" }],
    })).toBe(false);
  });

  it("giới hạn danh sách và enum", () => {
    expect(validateCreateOrder({
      ...valid,
      items: Array.from({ length: 21 },
        () => ({ sku: "SKU-100", quantity: 1 })),
    })).toBe(false);

    expect(validateCreateOrder({
      ...valid,
      shippingMethod: "DRONE",
    })).toBe(false);
  });

  it("từ chối identifier chứa newline ở cuối", () => {
    const payload = Buffer.from(JSON.stringify({
      ...valid,
      customerId: "cus_42\n",
    }));
    expect(() => decodeCreateOrder(payload))
      .toThrow("INVALID_CREATE_ORDER_REQUEST");
  });
});
```

**Đây là test trên JSON object đã parse**, chưa kiểm tra raw bytes và duplicate keys. Cần thêm test ở HTTP decoder/strict JSON parser và integration test tới service để xác minh quyền, không có side effect khi request sai.

### 18.3. Pytest cho decoder strict

```python
import pytest
from jsonschema.exceptions import ValidationError

def test_valid_payload():
    data = parse_request(b'{"name":"box","quantity":2}')
    assert data == {"name": "box", "quantity": 2}

def test_unknown_field():
    with pytest.raises(ValidationError):
        parse_request(
            b'{"name":"box","quantity":2,"isAdmin":true}'
        )

def test_duplicate_key():
    with pytest.raises(ValueError, match="DUPLICATE_JSON_KEY"):
        parse_request(
            b'{"name":"box","quantity":2,"quantity":5}'
        )

def test_nonstandard_number():
    with pytest.raises(ValueError, match="NON_STANDARD_JSON_NUMBER"):
        parse_request(
            b'{"name":"box","quantity":NaN}'
        )

def test_numeric_string():
    with pytest.raises(ValidationError):
        parse_request(
            b'{"name":"box","quantity":"2"}'
        )
```

Dùng exception assertions là một phần của kiểm thử; phải bổ sung kiểm tra **không có database write, file read hay external request** khi dữ liệu bị từ chối. Không sử dụng dữ liệu production nhạy cảm làm fixture.

### 18.4. Property-based testing và integration

- Sinh một tập nhỏ input có giới hạn: `null`, missing, unknown, nested, emoji, control characters, số ngoài range, duplicate keys.
- Xác nhận cùng một instance được chấp nhận/từ chối nhất quán ở gateway/backend nếu có nhiều implementation JSON Schema.
- Chạy integration qua **endpoint thật**, đảm bảo size/quota áp trước parser, không chỉ gọi `ajv.validate` trong unit test.
- Dùng hai user/tenant có dữ liệu giả để kiểm tra object-level authorization.
- Khi đổi schema version, chạy lại fixtures của client cũ và input bị từ chối trước đây.
- Kiểm thử error redaction, logging, monitoring và các downstream sinks (SQL/NoSQL/HTML/CSV).
- Nếu có feature nhận schema từ user, test remote refs, cache/compile quotas và quyền publish trong môi trường cô lập.

## 19. Schema evolution, compatibility và quản lý hợp đồng API

### 19.1. Strict validation và khả năng mở rộng

`additionalProperties: false` giúp tránh over-posting ở request có schema hẹp, nhưng có thể làm client cũ/mới không tương thích khi thêm field. Cần versioning rõ:

1. Có version của request contract và schema được server định nghĩa.
2. Thay đổi field bắt buộc/enum/range có kiểm tra tác động tới client.
3. Nếu thêm field tùy chọn, cập nhật schema đã duyệt rồi publish đồng bộ.
4. Không tự bỏ `additionalProperties: false` ở mọi object “cho dễ tương thích”.
5. Nếu API cần metadata mở rộng, đặt nó trong một object `metadata` riêng với schema, key/size limits và **không map sang privileged attributes**.
6. Thêm version trong telemetry/contract tests; không cho user tự gửi schema arbitrary để né validation.

### 19.2. OpenAPI và JSON Schema khác nhau ở từng phiên bản

OpenAPI 3.0 dùng một **Schema Object** có những đặc thù riêng, không đồng nhất với toàn bộ JSON Schema Draft 2020-12. OpenAPI 3.1 có mức căn chỉnh tốt hơn với JSON Schema nhưng còn liên quan dialect/vocabulary và tooling. Đừng copy một schema giữa OpenAPI 3.0, OpenAPI 3.1 và validator 2020-12 rồi giả định mọi keyword có cùng semantics.

**Một tài liệu OpenAPI không tự thực hiện runtime validation**. Phải xác nhận middleware/validator đang chạy thật áp hợp đồng mong muốn, bao gồm cả request/response, unknown fields và error handling.

### 19.3. Ghi nhận kết quả validation và thay đổi policy

Log nên có event name, endpoint, schema version, mã lỗi, request ID, principal/tenant tin cậy và thời gian xử lý. Không dump raw request chứa token, mật khẩu, dữ liệu cá nhân hoặc những chuỗi quá dài. Nếu cần error paths, chỉ đưa tên field có trong allowlist và không lộ nội dung field nhạy cảm.

Với schema registry hoặc config dynamic, quản lý quyền chỉnh sửa và quy trình review; một schema nới rộng policy có thể là **thay đổi bảo mật**, không chỉ thay đổi tài liệu.

## 20. Những hiểu lầm thường gặp

- **“JSON parse thành công nghĩa request hợp lệ.”** Parser chỉ kiểm tra cú pháp/representation, không xác minh schema hay quyền.
- **“JSON Schema chặn SQL injection.”** Resolver vẫn phải parameterize SQL, allowlist identifiers và kiểm tra quyền.
- **“`properties` tự làm tất cả field bắt buộc.”** Cần `required` độc lập.
- **“`required` tự cấm `null`.”** Cần ràng buộc kiểu hoặc semantic policy riêng.
- **“`type: integer` đủ cho mọi số.”** Cần kiểm tra range, precision và miền nghiệp vụ.
- **“`maxLength` là giới hạn bytes UTF-8.”** Chuỗi và transport byte size có semantics khác nhau.
- **“`pattern` tự full-match.”** Regex thường dùng search semantics; cần full-string policy cho ID.
- **“`format: email` luôn được mọi validator kiểm tra.”** Cần assertion/plugin/config phù hợp.
- **“`default` tự được thêm vào JSON instance.”** Default là metadata/annotation trừ khi tool chủ động mutate.
- **“`readOnly`/`writeOnly` là authorization.”** Chúng không thay thế kiểm tra quyền trong service và runtime.
- **“`additionalProperties: false` luôn nhìn được các field của `allOf`.”** Scope keyword có giới hạn; xem `unevaluatedProperties` ở đúng dialect.
- **“`uniqueItems` bảo đảm SKU không trùng nghiệp vụ.”** Nó so giá trị JSON, không suy ra khóa doanh nghiệp.
- **“`oneOf` nghĩa chỉ có một field.”** `oneOf` yêu cầu đúng một **subschema** match, không tự đếm field.
- **“Schema validator tự chặn JSON duplicate keys.”** Khi parser đã ghi đè, thông tin duplicate thường mất.
- **“Thêm `$ref` là tự động fetch URL ngoài.”** Phụ thuộc loader/provider; remote refs phải có policy.
- **“Unknown fields nên tự xóa cho tiện.”** Auto-remove có thể che lỗi client và thay semantics request.
- **“JSON đã ký có thể bỏ schema.”** Authenticity không chứng minh publisher có quyền ra lệnh mọi thao tác.
- **“Dữ liệu qua schema là safe cho HTML/regex/URL/file.”** Mỗi sink có cú pháp/quyền riêng.
- **“Strict schema là đủ chống DoS.”** Parser, reference resolution, regex và số lượng request vẫn cần quotas.
- **“Dữ liệu từ DB/queue luôn đáng tin.”** Nếu user từng sửa field, lần parse sau vẫn phải xem là dữ liệu ngoài.
- **“Unit test validator PASS là endpoint production an toàn.”** Cần test bytes, middleware, service ACL, backend sinks và concurrency.

## 21. Checklist triển khai và code review: JSON schema validation

1. Có xác định rõ dữ liệu JSON nào đến từ HTTP, webhook, queue, database, file hoặc bên thứ ba không?
2. API có giới hạn **raw body bytes, decompressed bytes, content type và request rate** trước khi parse không?
3. JSON decoder có chính sách về invalid UTF-8, duplicate keys, nonstandard numbers và numeric precision không?
4. Mọi request command có schema **do server phê duyệt**, không do client tự cung cấp không?
5. Schema có khai báo đúng `$schema`/dialect và được validator hỗ trợ trên runtime thực không?
6. Object root/child có `type`, `required`, `properties`, `additionalProperties` hoặc `unevaluatedProperties` phù hợp không?
7. List có `minItems`/`maxItems`, nested objects có field/size limits và uniqueness theo business keys không?
8. String có `minLength`/`maxLength`, charset/normalization policy và regex được review chống bypass/ReDoS không?
9. Số có đúng kiểu, range, precision/safe integer và không dùng floating point sai cho tiền không?
10. Enum/discriminator có chỉ nhận tập hành vi đã duyệt; `oneOf`/`if/then/else` có được test mọi nhánh không?
11. `format`, `contentEncoding`, `default`, `readOnly` và `writeOnly` có được hiểu đúng semantics, không coi như defense tự động không?
12. `$ref` và schema registry có bị kiểm soát nguồn, phiên bản, remote loading, redirect và quota không?
13. Validator có **từ chối** unknown fields/type mismatch thay vì âm thầm coerce/remove ngoài contract không?
14. Request DTO có được map tường minh, tránh mass assignment vào entity/config/privileged state không?
15. ID/tenant/owner/role/price/status có được kiểm tra **quyền và ngữ nghĩa** trong service sau schema không?
16. Resolver SQL/NoSQL, regex, shell, file, URL và HTML có phòng vệ riêng theo **sink context** không?
17. Có byte/depth/node/regex/compile/CPU/time/concurrency limits ở tất cả bước parse–validate–execute không?
18. Errors/logs có mask secrets, giới hạn số lỗi và lưu audit metadata đủ dùng không?
19. Khi bổ sung field hoặc thay schema version, có regression tests về client compatibility và quyền không?
20. Test có bao phủ duplicate keys, null/missing, unknown fields, arrays, enums, Unicode, numeric boundaries, condition branches, remote refs và malformed bytes không?
21. Integration test có gọi **HTTP endpoint thật** và kiểm tra không có DB write/file/network side effect khi request bị từ chối không?
22. Nếu nhiều ngôn ngữ/tooling dùng cùng schema, có cross-validator test để phát hiện khác biệt pattern, format và number semantics không?

**Nguyên tắc cốt lõi:** **một JSON request phải vượt qua cả cú pháp, schema, nghiệp vụ và quyền truy cập trước khi tạo tác động**. Dùng **JSON Schema có dialect rõ, cấu trúc hẹp, giới hạn tài nguyên và validator được cấu hình nghiêm ngặt**; từ chối các field/kiểu ngoài hợp đồng và kiểm thử parser nhất quán. Nhưng đừng xem schema là rào chắn duy nhất: mọi giá trị đã validate vẫn phải được **parameterize, encode hoặc xử lý bằng API an toàn tại sink cuối**, và mọi hành động cần **authorization** dựa trên trạng thái tin cậy của server.
