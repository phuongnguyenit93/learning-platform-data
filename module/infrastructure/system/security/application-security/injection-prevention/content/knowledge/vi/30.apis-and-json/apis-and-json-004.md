# Nested object validation: kiểm tra JSON lồng nhau đến từng trường và ranh giới tin cậy

> **Chương:** API và JSON  
> **Bài học:** Nested object validation  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **JSON syntax parsing** với **schema validation**, **business validation** và **authorization** của một object graph lồng nhau.
2. Xác định các nguồn không tin cậy và các sink xử lý JSON nested: ORM updates, NoSQL filters, SQL queries, render templates, URLs, email và công cụ nội bộ.
3. Kiểm tra **kiểu dữ liệu, required fields, nullable, unknown properties, ranges, độ dài, collections, nested arrays** ở **mọi cấp**, kể cả từng phần tử trong một mảng.
4. Dùng **JSON Schema**, DTO/typed models và validators có cấu trúc; không chỉ kiểm tra các field ở root rồi chuyển toàn bộ object xuống database.
5. Hiểu các điểm dễ sai của JSON Schema như `additionalProperties`, `unevaluatedProperties`, `oneOf`, `allOf`, `$ref`, `format`, conditional schemas và recursive references.
6. Tránh **mass assignment**, **prototype pollution**, **NoSQL operator injection** và **nested IDOR/BOLA** khi request chứa nested objects.
7. Áp dụng ví dụ **Python/Pydantic v2/FastAPI**, **Node.js/Ajv**, **Java/Jackson/Jakarta Bean Validation** và **Go encoding/json**.
8. Đặt giới hạn body bytes, parser depth, array sizes, total nodes và CPU/memory **trước hoặc trong parsing** khi cần.
9. Viết unit/integration/property-based tests bao gồm cả các trường hợp sai kiểu, key dư, phần tử sai, phân quyền sai và lỗi serialization/parser mismatch.

## 1. Nested object validation là gì?

Một API nhận dữ liệu JSON có thể gồm object bên trong object, array chứa object, hoặc kết hợp nhiều cấp:

```json
{
  "orderId": "O-2026-0042",
  "shipping": {
    "recipient": "Nguyễn An",
    "address": {
      "city": "Hồ Chí Minh",
      "country": "VN"
    }
  },
  "items": [
    {"sku": "BOOK-001", "quantity": 2},
    {"sku": "PEN-002", "quantity": 1}
  ]
}
```

**Nested object validation** là quá trình xác nhận rằng **toàn bộ cây dữ liệu** tuân theo cấu trúc, kiểu và quy tắc được phép ở từng vị trí — chứ không phải chỉ kiểm tra `orderId`, `shipping` và `items` có tồn tại.

Ví dụ:

- `shipping` phải là object, không phải string hoặc array.
- `shipping.address.city` phải là string theo giới hạn.
- Mỗi `items[i]` phải là object có đúng các field được chấp nhận.
- `quantity` phải là số nguyên trong khoảng nghiệp vụ.
- `items[i].priceOverride` không được phép do client quyết định.
- `shipping.address.internalRoute` cũng không được phép xuất hiện.
- Mỗi `sku`/resource ID phải được kiểm tra quyền và trạng thái tồn tại, **không chỉ đúng cú pháp**.

Một JSON hoàn toàn **parse hợp lệ** vẫn có thể là một request **không hợp lệ về schema hoặc quyền**.

## 2. Cấu trúc và niềm tin: các mức kiểm tra khác nhau

| Mức | Câu hỏi | Ví dụ |
|---|---|---|
| **Transport** | Body có quá lớn, nén hoặc sai content type? | `Content-Type: application/json`, max bytes |
| **Parser** | Chuỗi bytes có phải JSON cú pháp hợp lệ? | Dấu ngoặc, quotes, numbers |
| **Shape/schema** | Object và các field bên trong đúng kiểu, bắt buộc, giới hạn? | `items` là array các `LineItem` |
| **Semantic/business** | Giá trị hợp lý theo quy tắc nghiệp vụ? | Quantity không vượt stock/limit |
| **Authorization** | Caller có quyền thay tài nguyên/trường đó? | `shipping.addressId` thuộc account? |
| **Sink safety** | Dữ liệu sau validation đi vào interpreter nào? | DB bind, HTML encoding, URL policy |
| **Resource budget** | Việc parse/validate/ghi dữ liệu có hữu hạn? | Depth, nodes, items, CPU, writes |

Không thể thay tất cả bằng một hàm `isValidJson()`.

**Schema validation xác nhận hình dạng, không tự xác thực quyền.** Một `userId` hoặc `tenantId` có format đúng vẫn có thể trỏ tới tài nguyên thuộc người khác.

**Parser thành công cũng không có nghĩa các giá trị phù hợp để truyền sang SQL, shell, template hoặc NoSQL query.** Mỗi sink tiếp theo phải có cách tách dữ liệu khỏi cú pháp tương ứng.

## 3. Threat model: source → parser → nested sinks

```text
HTTP JSON / webhook / message queue / DB record
                      |
                      v
        Body-size, content-type, parser
                      |
                      v
            Root object validation
                      |
               +------+------+
               |             |
               v             v
         Nested objects   Arrays of objects
               |             |
               +------+------+
                      |
                      v
       Unknown-key rejection + typed DTO
                      |
                      v
        Business rules + authorization
                      |
          +-----------+------------+
          |           |            |
          v           v            v
      SQL/ORM       NoSQL query   HTML/template
      updates       DSL/operators rendering
          |           |            |
          +-----------+------------+
                      |
                      v
                Side effects
```

Các **sources** có thể gồm request body, multipart metadata, webhook, database/queue payload đã lưu, hoặc kết quả của công cụ AI. Các **sinks** bao gồm:

- ORM `create`/`update` khi truyền object trực tiếp.
- MongoDB/NoSQL filters hoặc update documents.
- JSON-to-SQL mapping.
- Template/HTML output.
- Commands/CLI arguments.
- HTTP headers/redirect URLs.
- Object storage paths và file names.
- Background jobs, notifications và external integrations.

**Cùng một nested field** có thể vô hại khi hiển thị text, nhưng nguy hiểm khi được dùng làm tên cột SQL, NoSQL operator hay server-side property.

## 4. Một lỗi điển hình: chỉ validate root

Ví dụ cần review:

```javascript
function acceptOrder(input) {
  if (!input || typeof input !== "object") {
    throw new Error("Invalid order");
  }

  if (!input.orderId || !input.items) {
    throw new Error("Missing fields");
  }

  return database.orders.create({ data: input });
}
```

Lỗi:

1. `typeof [] === "object"` và `typeof null === "object"` trong JavaScript.
2. `items` có thể là string, object hoặc array chứa dữ liệu sai kiểu.
3. Không giới hạn số phần tử hoặc nested depth.
4. Không reject unknown fields, kể cả fields có quyền cao.
5. Caller có thể gửi `totalPrice`, `status`, `tenantId` nếu ORM cho phép mapping.
6. Không kiểm tra tài nguyên/tenant mà `orderId` tham chiếu.
7. Không chuẩn hóa lỗi hay giới hạn số DB operations.
8. Không phân biệt kiểu số nguyên và string.
9. Có thể có rủi ro prototype pollution ở bước merge trước ORM, tùy code.

Cần **DTO/data allowlist** và **field mapping có chủ đích**, không chỉ kiểm tra root rồi spread `input` vào model.

## 5. Contract mẫu: một request tạo đơn hàng

Dùng mô hình sau trong suốt bài:

```json
{
  "clientOrderRef": "web-0042",
  "shipping": {
    "recipient": "Nguyễn An",
    "address": {
      "street": "12 Đường Hoa",
      "city": "Hồ Chí Minh",
      "country": "VN"
    }
  },
  "items": [
    {
      "productId": "P-001",
      "quantity": 2,
      "options": {
        "giftWrap": false,
        "note": "Giao buổi sáng"
      }
    }
  ]
}
```

Các quy tắc ví dụ:

- Root chỉ được chứa `clientOrderRef`, `shipping` và `items`.
- `shipping` và `shipping.address` là objects bắt buộc.
- `street`, `city` là strings không rỗng, có giới hạn.
- `country` là enum như `VN`, `SG` theo phạm vi service.
- `items` chứa 1–50 objects; **mọi phần tử** phải đúng schema.
- `productId` là ID chứ không phải NoSQL filter.
- `quantity` là integer từ 1 đến 100.
- `options` nếu có chỉ gồm `giftWrap` boolean và `note` string tối đa 200 ký tự.
- `totalPrice`, `orderStatus`, `ownerId`, `tenantId` và `discountOverride` là các field **server-owned**, client không được gửi.
- Server tra product, giá, tồn kho và quyền dùng product ID **từ nguồn tin cậy**, không từ JSON.

Những ràng buộc là **ví dụ nghiệp vụ**, không phải chuẩn chung cho mọi API.

## 6. Khi JSON parse thành công vẫn sai kiểu

Những request sau đều có thể là JSON hợp lệ:

```json
{"shipping": "12 Street", "items": []}
```

```json
{"shipping": [], "items": {}}
```

```json
{"shipping": null, "items": [null]}
```

```json
{"shipping": {"address": {"city": 42}}, "items": [{"quantity": "2"}]}
```

Không được:

- Ép `"2"` thành integer nếu contract yêu cầu **JSON number integer thật** và dữ liệu phải được kiểm tra strict.
- Chấp nhận `null` chỉ vì property tồn tại.
- Chấp nhận `{}` hoặc `[]` như “bằng nhau” về logic.
- Chấp nhận `true` như số `1` trong Python vì `bool` là subclass của `int`.
- Chấp nhận `items` là object mang keys `"0"`/`"1"` như một array.
- Coi whitespace/trim hoặc Unicode normalization là biện pháp bảo mật cho sai kiểu.

Chính sách coercion cần **tường minh** và nhất quán giữa gateway, service và database. Đối với API bảo mật cao, **strict type checking** thường giảm ambiguity.

## 7. Required, optional, missing và explicit null

Một nested field có ít nhất bốn trạng thái quan trọng:

1. **Missing:** property không xuất hiện.
2. **Present/null:** property xuất hiện với JSON `null`.
3. **Present/empty:** `""`, `[]` hoặc `{}`.
4. **Present/value:** giá trị đúng kiểu.

Ví dụ:

```json
{"shipping": {"address": {}}}
```

khác với:

```json
{"shipping": {"address": null}}
```

Trong API PATCH, phân biệt này còn quan trọng hơn:

- Missing có thể nghĩa **không cập nhật**.
- Null có thể nghĩa **xóa giá trị**, nếu nghiệp vụ cho phép.
- Empty string có thể là input không hợp lệ hoặc một giá trị hợp lệ.
- Empty array có thể là thao tác **xóa toàn bộ items**, gây side effect lớn.
- Một field server-owned không được cập nhật chỉ vì request có property cùng tên.

Không dùng phép xử lý như `input.shipping?.address || defaultAddress` nếu nó vô tình gộp missing/null/empty/malformed thành một đường xử lý và che giấu lỗi.

## 8. Validate “sâu” bao nhiêu là đủ?

Nếu dữ liệu có độ sâu 5 cấp, cần kiểm tra đến **mọi leaf có thể tác động nghiệp vụ**:

```text
root
  |
  +-- shipping
  |      |
  |      +-- address
  |             |
  |             +-- city
  |             +-- country
  |
  +-- items[]
         |
         +-- productId
         +-- quantity
         +-- options
                |
                +-- giftWrap
                +-- note
```

Một schema đầy đủ quy định:

- Allowed property names ở mỗi object.
- Required fields ở mỗi object.
- Scalar types, ranges, lengths, enum/pattern.
- Array item schema và min/max items.
- Optional/nullability.
- Cross-field constraints khi có.
- Resource/auth semantics cho các references.
- Complexity/resource ceilings cho mọi đường parse.

Điều này thường được gọi là **deep validation** hoặc **recursive validation**, nhưng không nhất thiết phải dùng recursive code; thư viện schema có thể xử lý cây.

**Không dùng `Object.keys(root)` rồi kết luận toàn bộ subtree đã được kiểm tra.**

## 9. Allowlist properties ở mọi mức

Ví dụ request không được phép:

```json
{
  "clientOrderRef": "web-0042",
  "shipping": {
    "recipient": "Nguyễn An",
    "address": {
      "city": "Hồ Chí Minh",
      "country": "VN",
      "internalRoute": "priority"
    }
  },
  "items": [
    {
      "productId": "P-001",
      "quantity": 2,
      "unitPrice": 0
    }
  ]
}
```

Ngay cả khi root chỉ có ba field hợp lệ, những fields `shipping.address.internalRoute` và `items[0].unitPrice` là **nested unknown properties**.

Nếu chính sách yêu cầu cấu trúc kín, phải reject tại đúng cấp thay vì chỉ có:

```json
{
  "type": "object",
  "additionalProperties": false
}
```

ở root. Quy tắc của root **không tự lan xuống** mọi nested object schema.

**Một API có thể vô tình mass-assign một field ở sâu trong nested object dù root được validate đúng.**

## 10. JSON Schema: ngôn ngữ khai báo contract

**JSON Schema** cho phép mô tả cấu trúc JSON với keywords như:

- `type`, `properties`, `required`.
- `additionalProperties`, `unevaluatedProperties`.
- `items`, `prefixItems`, `minItems`, `maxItems`, `uniqueItems`.
- `minLength`, `maxLength`, `pattern`, `enum`, `const`.
- `minimum`, `maximum`, `multipleOf`.
- `$defs`, `$ref`.
- `oneOf`, `anyOf`, `allOf`, `if`/`then`/`else`.
- `format` khi validator được cấu hình kiểm tra định dạng.

Các keywords cần được hiểu theo **dialect/draft** và validator/version thực tế. Bài này minh họa **JSON Schema draft 2020-12** cho cấu trúc có nested references.

Không sử dụng JSON Schema để nhận arbitrary user-defined schemas ở runtime nếu không có policy, vì **schema cũng có thể làm validator tốn tài nguyên** hoặc tham chiếu tài nguyên không được phép.

## 11. JSON Schema hoàn chỉnh: phần root

Ví dụ một schema cho order contract:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/orders/create-v1",
  "type": "object",
  "properties": {
    "clientOrderRef": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "shipping": {
      "$ref": "#/$defs/shipping"
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "items": {"$ref": "#/$defs/lineItem"}
    }
  },
  "required": ["clientOrderRef", "shipping", "items"],
  "additionalProperties": false,
  "$defs": {
    "shipping": {
      "type": "object",
      "properties": {
        "recipient": {"type": "string", "minLength": 1, "maxLength": 100},
        "address": {"$ref": "#/$defs/address"}
      },
      "required": ["recipient", "address"],
      "additionalProperties": false
    },
    "address": {
      "type": "object",
      "properties": {
        "street": {"type": "string", "minLength": 1, "maxLength": 160},
        "city": {"type": "string", "minLength": 1, "maxLength": 80},
        "country": {"type": "string", "enum": ["VN", "SG"]}
      },
      "required": ["street", "city", "country"],
      "additionalProperties": false
    },
    "lineItem": {
      "type": "object",
      "properties": {
        "productId": {"type": "string", "minLength": 1, "maxLength": 64},
        "quantity": {"type": "integer", "minimum": 1, "maximum": 100},
        "options": {"$ref": "#/$defs/itemOptions"}
      },
      "required": ["productId", "quantity"],
      "additionalProperties": false
    },
    "itemOptions": {
      "type": "object",
      "properties": {
        "giftWrap": {"type": "boolean"},
        "note": {"type": "string", "maxLength": 200}
      },
      "additionalProperties": false
    }
  }
}
```

Điểm quan trọng:

- `additionalProperties: false` có mặt ở **root và mọi nested object**.
- `items` có schema riêng cho **từng phần tử**, không chỉ check array.
- `options` không bắt buộc; nhưng **nếu được gửi, nó phải là object đúng schema**.
- `note` có thể là empty string vì schema đặt `maxLength` nhưng không có `minLength`; muốn cấm rỗng phải khai báo.
- `productId` chỉ được kiểm tra **hình dạng string**; việc product thuộc danh mục hợp lệ và caller được dùng nó vẫn cần service/database policy.
- `$id` dùng domain `example.test` minh họa, không yêu cầu tải schema từ mạng khi schema đã được cung cấp/đăng ký local.

## 12. Chạy schema chỉ có giá trị khi schema chính xác

Một lỗi thường gặp là khai báo:

```json
{
  "type": "object",
  "properties": {
    "shipping": {"type": "object"},
    "items": {"type": "array"}
  }
}
```

Schema này có thể cho phép:

- `shipping` chứa arbitrary keys/values.
- `items` chứa strings, arrays, numbers, objects sai.
- Root thiếu hai properties vì không có `required`.
- Root chứa `isAdmin` hoặc `tenantId` vì không có `additionalProperties: false`.
- String vô hạn và arrays vô hạn nếu không có length/cardinality limits.

Không được kết luận “đã dùng JSON Schema” đồng nghĩa “đã validate nested fields”. **Bằng chứng là contract đầy đủ và validator thực sự enforce đúng contract đó.**

## 13. Array item validation: mỗi phần tử đều cần schema

Giả sử `items` chứa:

```json
[
  {"productId": "P-001", "quantity": 2},
  {"productId": "P-002", "quantity": "1"}
]
```

Schema root có `items: {"type":"array"}` sẽ cho qua. Khi có:

```json
{
  "type": "array",
  "minItems": 1,
  "maxItems": 50,
  "items": {"$ref": "#/$defs/lineItem"}
}
```

validator phải kiểm tra **từng element**, và phát hiện `items[1].quantity` là string thay vì integer.

Cần lưu ý:

- Trong JSON Schema draft 2020-12, `items` xử lý homogeneous items thông thường; `prefixItems` phục vụ vị trí đầu với schema khác nhau.
- Nếu business không cho tuple-like arrays, không tự mở rộng thành `prefixItems` mà chưa có lý do.
- `minItems`/`maxItems` là cardinality, không thay **total request size cap** hoặc CPU quota.
- Với arrays lồng nhau, các `items` schemas có thể tiếp tục chứa `items`; phải đặt depth/size policy đúng ở mỗi tầng.
- Tránh validate chỉ `items[0]` rồi assume các phần tử còn lại giống phần tử đầu.

## 14. Giới hạn số phần tử và tổng độ phức tạp

Một array có tối đa 50 items là hợp lý cho order demo, nhưng payload có thể còn:

- Mỗi item chứa nested options.
- Mỗi item có array tags.
- Một số schema dùng recursive `$ref`.
- Một string có thể rất dài nếu không được giới hạn.
- Một payload hợp lệ có nhiều object nhỏ hơn mức cho phép nhưng tổng số nodes vẫn lớn.

Vì vậy cần nhiều ngân sách:

```text
max HTTP body bytes
max JSON nesting depth
max total tokens/nodes
max total items per request
max items per collection
max properties per object
max scalar bytes/characters
max business-side effects
max parse/validation time + concurrency
```

**Đặt `maxItems` trong JSON Schema thường chỉ được kiểm tra sau khi JSON object đã được parser dựng xong** nếu validator làm việc trên tree. Giới hạn body/parser-level vẫn cần để chặn resource exhaustion **trước** schema validation.

## 15. Integer, number và boolean có thể bị diễn giải khác nhau

Trong JSON:

```json
{
  "quantity": 2,
  "giftWrap": false,
  "ratio": 0.5
}
```

`quantity` phải là integer. Những giá trị có thể cần reject:

```json
{"quantity": "2"}
```

```json
{"quantity": true}
```

```json
{"quantity": 2.25}
```

Các điểm cần hiểu:

- JSON Schema `type: "integer"` là khái niệm số nguyên theo **giá trị**, và cách nó được validator thể hiện có thể khác ngôn ngữ chạy. Chẳng hạn một JSON number `2.0` có thể được coi là integer theo chuẩn schema nếu giá trị toán học nguyên; nếu API cần đúng **lexical representation**, phải định nghĩa ràng buộc riêng ở parser.
- Python `isinstance(True, int)` trả `True`; khi viết manual validator, dùng `type(value) is int` nếu muốn từ chối boolean.
- JavaScript chỉ có một loại number thông dụng; kiểm tra `Number.isInteger` và safe integer khi cần bảo toàn chính xác.
- Số lớn trong JSON có thể mất precision ở JavaScript; dùng ID string hoặc parser số phù hợp cho tiền/số nguyên lớn.
- Không tự bật coercion từ `"2"` sang `2` khi mục tiêu là strict request validation.

## 16. String length, Unicode và chuẩn hóa

Với `shipping.address.city` hoặc `options.note`, cần giới hạn chiều dài, nhưng “length” có nhiều khái niệm:

- **UTF-8 byte length** trên wire.
- Unicode code points.
- UTF-16 code units trong JavaScript `string.length`.
- Grapheme clusters mà người dùng nhìn như “một ký tự”.
- Số ký tự sau Unicode normalization.

JSON Schema `minLength`/`maxLength` mô tả độ dài string theo các quy tắc Unicode của specification; thư viện thực tế cần được kiểm tra với non-BMP characters.

Ví dụ `"🇻🇳"` có cách đếm khác nhau theo bytes/code points/graphemes.

Phòng vệ:

1. Chặn raw body bytes trước parse.
2. Validate scalar length theo schema và runtime.
3. Nếu nghiệp vụ cần NFC normalization, áp dụng **cùng biểu diễn** khi check uniqueness và dùng dữ liệu.
4. Với username/identifier, có thể dùng alphabet/grammar hẹp hơn city/display name.
5. Không dùng regex ASCII cho mọi địa chỉ Unicode nếu sản phẩm thực sự hỗ trợ tiếng Việt.
6. Không coi Unicode normalization là cách chống SQL/HTML/NoSQL injection; các sink vẫn cần cấu trúc/encoding riêng.

## 17. Unknown keys: reject, strip hay ignore?

Có ba chính sách thường gặp:

| Chính sách | Hành vi | Ưu/nhược |
|---|---|---|
| **Reject unknown** | Báo lỗi nếu property ngoài schema | Dễ audit, sớm phát hiện client gửi field sai |
| **Strip/remove unknown** | Xóa property không được duyệt | Có thể thuận tiện, nhưng cần hiểu mutation và mismatch |
| **Ignore unknown** | Cho tồn tại nhưng code không dùng | Có thể tương thích, nhưng nguy hiểm nếu object được chuyển tiếp |

Với endpoint thay đổi dữ liệu hoặc tác vụ có quyền, **reject unknown properties ở mọi cấp** thường dễ bảo vệ nhất.

Nếu chọn strip để tương thích, phải đảm bảo **chỉ dùng bản object đã được xác minh và canonicalized**, không còn nơi nào truy cập raw object sau đó. Các validator có thể mutate input tùy option; test phải rõ trước/sau.

**Đừng chỉ ignore unknown rồi vô tình forward `req.body` sang ORM/NoSQL ở bước khác**.

## 18. Mass assignment trong nested object

**Mass assignment** xảy ra khi application tự động gán nhiều trường của request vào entity/domain object, kể cả trường caller không được phép thay.

Ví dụ:

```javascript
// Anti-pattern: spread toàn bộ nested input vào object persist.
await db.user.update({
  where: { id: userId },
  data: {
    ...req.body.profile
  }
});
```

Nếu `profile` có field `isVerified` hoặc `creditLimit` mà không được phép, lỗi không nhất thiết đến từ syntax injection. Đây là **field-level authorization**.

Thiết kế:

```javascript
const validated = validateProfileInput(req.body.profile);

await db.user.update({
  where: { id: authorizedUserId },
  data: {
    displayName: validated.displayName,
    locale: validated.locale
  }
});
```

**Chỉ copy các trường được phép từ DTO đã validate**, không spread toàn bộ nested user input vào entity.

Tương tự khi dùng Java bean copying, Python `**data`, C# object mapping hay NoSQL `$set`, cần field allowlist theo **action** (create/update/admin) và role.

## 19. Nested authorization: ID đúng format chưa đủ

Một JSON lồng nhau có thể chứa resource references:

```json
{
  "orderId": "O-42",
  "items": [
    {"productId": "P-100", "quantity": 1}
  ],
  "shipping": {
    "addressId": "ADDR-900"
  }
}
```

Validator có thể xác nhận `ADDR-900` là string đúng pattern. Nhưng:

- Address có thuộc **account/tenant** của caller không?
- Người dùng có quyền gửi hàng tới địa chỉ đó không?
- Product có được bán tại tenant/region đó không?
- Order có thuộc quyền sửa của caller không?
- Một nested `ownerId` có bị thay đổi ngoài ý định không?
- Các object IDs có thực sự tồn tại và còn hoạt động không?

Đây là các vấn đề **Broken Object Level Authorization (BOLA/IDOR)** hoặc **field/property-level authorization** tùy trường hợp.

Schema chỉ xác nhận **hình dạng**. Sau schema, service cần **truy vấn tài nguyên theo phạm vi principal/tenant**, không tìm theo ID global rồi mặc định cấp quyền.

## 20. Thứ tự đúng khi xử lý nested request

```text
Authenticate request
        |
        v
Bounded body reader + JSON parser
        |
        v
Validate entire nested schema
        |
        v
Normalize to trusted typed DTO
        |
        v
Authorize action + nested resource IDs
        |
        v
Read server-owned fields (price/status/tenant)
        |
        v
Business invariants and work quotas
        |
        v
Transactional persistence / side effects
```

Có thể thay đổi chi tiết thứ tự nhằm giảm cost hoặc chống enumeration, nhưng những điều kiện tối thiểu phải giữ:

- Không có side effect trước authorization.
- Không dùng raw object làm DB command/update document.
- Không tin `tenantId` hoặc `role` do client gửi nếu service tự quyết định.
- Không đọc hoặc trả data của resource ngoài quyền.
- Không dùng validation errors để làm lộ danh sách resource IDs.
- Có transaction/idempotency cho update nhiều items.

**Validated DTO không đồng nghĩa authorized DTO**. Hai bước phải được thực hiện với ý nghĩa tách biệt.

## 21. Prototype pollution: JSON.parse và merge là hai giai đoạn khác nhau

Trong JavaScript, các property names như:

```text
__proto__
prototype
constructor
```

có thể liên quan tới **prototype pollution** khi input được đưa vào các hàm merge/deep assign hoặc setters không an toàn.

Điểm cần phân biệt:

- Bản thân `JSON.parse('{"__proto__":{...}}')` thông thường tạo một **own property** có tên `__proto__`; nó không tự động biến Object.prototype của toàn bộ process thành object mới.
- Nguy cơ thường xuất hiện **sau đó**, khi app/library đưa những keys này qua deep merge/path setter hoặc cập nhật prototype chain.
- Một root schema `additionalProperties: false` không bảo vệ nested map nếu nested schema vẫn nhận arbitrary keys.
- Một số serializers/normalizers dùng object property access theo prototype chain thay vì kiểm tra **own properties**.

Phòng vệ:

1. Dùng typed schemas và **allowed property names** ở mọi cấp.
2. Không deep-merge raw request objects vào cấu hình/defaults có quyền.
3. Nếu cần dictionary key tùy ý, dùng `Map` hoặc object null-prototype với key policy và library đã kiểm tra.
4. Không đọc fields qua prototype chain khi schema yêu cầu own properties.
5. Cập nhật dependencies có lỗ hổng merge/path setters; test trên phiên bản thực tế.
6. Không coi một từ khóa bị cấm là đủ nếu architecture vẫn chấp nhận paths tùy ý.

## 22. NoSQL operator injection ẩn trong nested filter

Một API tìm kiếm có thể nhận:

```json
{
  "filter": {
    "price": {
      "min": 100,
      "max": 500
    }
  }
}
```

Nếu application đưa `req.body.filter` trực tiếp vào MongoDB query, caller có thể thay thế bằng **operator structure** ngoài policy (các keys bắt đầu bằng `$` hoặc một dạng cú pháp query engine):

```javascript
// Anti-pattern:
const products = await collection
  .find(req.body.filter)
  .toArray();
```

Thiết kế tốt: client gửi **DSL/DTO dữ liệu**:

```json
{
  "filter": {
    "minPrice": 100,
    "maxPrice": 500
  }
}
```

Sau validate nested schema, server dựng filter bằng **operator do code sở hữu**:

```javascript
const filter = {
  price: {
    $gte: validated.filter.minPrice,
    $lte: validated.filter.maxPrice
  }
};
```

Dữ liệu `minPrice`/`maxPrice` phải là number trong range; không bao giờ trở thành key/operator.

**“Đã validate `filter` là object” không đủ.** Mọi key và value bên trong phải theo grammar của query DSL do ứng dụng định nghĩa.

## 23. SQL, templates, XSS và prompt injection sau nested validation

Một field như `items[0].options.note` có thể đi qua nhiều interpreter:

```text
JSON note (untrusted string)
    |
    +--> SQL parameter      -> dùng bind/prepared statement
    |
    +--> HTML text          -> context-aware HTML encoding
    |
    +--> PDF/HTML template  -> template source cố định, data binding
    |
    +--> shell argument     -> không ghép shell; argv + operand policy
    |
    +--> URL / redirect     -> URL parse, origin/route allowlist
    |
    +--> LLM tool prompt    -> đánh dấu content không tin cậy,
                                không trao quyền tool từ note
```

Một schema xác nhận `note` là string tối đa 200 ký tự **không loại bỏ cú pháp đặc biệt** đối với những parser sau. Hệ thống phải giữ **data/control separation** tại mỗi sink.

Ví dụ một chuỗi chứa markup không nên bị cấm toàn cục nếu người dùng cần text đó; nó phải được **mã hóa đúng nơi hiển thị**. Ngược lại, trường dùng làm identifier/query operator phải tuân một grammar hẹp hơn.

## 24. JSON Schema $ref và $defs: tái sử dụng nhưng không bỏ giới hạn

`$defs` định nghĩa schema con để dùng lại; `$ref` tham chiếu tới một schema. Ví dụ:

```json
{
  "$defs": {
    "address": {
      "type": "object",
      "properties": {
        "city": {"type": "string"}
      },
      "required": ["city"],
      "additionalProperties": false
    }
  },
  "type": "object",
  "properties": {
    "billing": {"$ref": "#/$defs/address"},
    "shipping": {"$ref": "#/$defs/address"}
  },
  "additionalProperties": false
}
```

Lợi ích:

- Tránh quên validation cho một trong hai nested objects.
- Thống nhất contract giữa endpoint/field.
- Dễ version schema.

Nhưng:

- Một `$ref` có thể trỏ tới schema không có limits phù hợp.
- Recursive `$ref` có thể cho phép độ sâu không giới hạn nếu business schema thiếu depth policy.
- Remote reference resolution cần policy rõ: không cho người dùng yêu cầu validator fetch arbitrary URL (rủi ro SSRF/tài nguyên).
- Kiểm tra dialect/version của validator, cơ chế cache và offline bundle.
- Giữ các schemas đáng tin trong code/package hoặc registry đã kiểm tra integrity.

**Schema reuse giúp nhất quán, không tự bảo đảm bounded parsing hoặc authorization.**

## 25. additionalProperties khi kết hợp allOf/oneOf: bẫy phạm vi

Một schema dùng composition:

```json
{
  "allOf": [
    {
      "type": "object",
      "properties": {
        "id": {"type": "string"}
      }
    },
    {
      "type": "object",
      "properties": {
        "name": {"type": "string"}
      }
    }
  ]
}
```

Nếu đặt `additionalProperties: false` **không đúng chỗ** và giả định mọi properties từ tất cả `allOf` sub-schemas đều được nhìn thấy chung, validator có thể reject field hợp lệ hoặc không enforce như ý. `additionalProperties` chỉ nhìn các properties được định nghĩa/nhận biết theo các quy tắc ở phạm vi schema mà nó được áp dụng, không đơn giản “hợp nhất toàn bộ branches”.

Với **JSON Schema 2019-09/2020-12**, `unevaluatedProperties: false` có thể hỗ trợ policy “không có properties chưa được đánh giá” khi composition; phải dùng validator hỗ trợ chính xác annotation/evaluation semantics và viết regression tests.

Ví dụ khái niệm:

```json
{
  "allOf": [
    {
      "type": "object",
      "properties": {"id": {"type": "string"}},
      "required": ["id"]
    },
    {
      "type": "object",
      "properties": {"name": {"type": "string"}},
      "required": ["name"]
    }
  ],
  "unevaluatedProperties": false
}
```

**Không thay `additionalProperties` bằng `unevaluatedProperties` mọi nơi theo máy móc.** Với object schemas đơn giản, `additionalProperties: false` là rõ ràng; với composition, cần hiểu dialect và chạy tests.

## 26. oneOf/anyOf và phân biệt các biến thể nested object

Một API có thể chấp nhận hai loại phương thức giao hàng:

```json
{"shipping": {"kind": "home", "address": {"city": "Hà Nội"}}}
```

hoặc:

```json
{"shipping": {"kind": "pickup", "pickupPointId": "PICK-42"}}
```

Có thể dùng `oneOf` với discriminator bằng `const`:

```json
{
  "oneOf": [
    {
      "type": "object",
      "properties": {
        "kind": {"const": "home"},
        "address": {"$ref": "#/$defs/address"}
      },
      "required": ["kind", "address"],
      "additionalProperties": false
    },
    {
      "type": "object",
      "properties": {
        "kind": {"const": "pickup"},
        "pickupPointId": {"type": "string", "minLength": 1}
      },
      "required": ["kind", "pickupPointId"],
      "additionalProperties": false
    }
  ]
}
```

Phân biệt:

- `oneOf`: đúng **một** branch phải validate.
- `anyOf`: **ít nhất một** branch validate.
- `allOf`: tất cả branches phải validate.

Các nhánh chồng lấn có thể tạo validation ambiguity, chi phí thử nhiều nhánh, hoặc accept object không được mong đợi nếu thiếu discriminator/unknown-field policy. Dùng một `kind` enum/const rõ ràng giúp code downstream quyết định variant **dựa trên dữ liệu đã validate**.

## 27. Conditional fields: if/then/else, dependencies

Một nested object có thể có quy tắc:

- `kind=home` → bắt buộc có `address`.
- `kind=pickup` → bắt buộc có `pickupPointId`.
- `giftWrap=true` → `giftMessage` có thể được yêu cầu.
- `country=VN` → định dạng mã bưu điện thuộc chính sách VN nếu sản phẩm cần.

JSON Schema có `if`/`then`/`else`, `dependentRequired` và các keywords khác. Nhưng **đừng tạo các conditions khổng lồ khó audit**.

Ví dụ:

```json
{
  "type": "object",
  "properties": {
    "giftWrap": {"type": "boolean"},
    "giftMessage": {"type": "string", "maxLength": 200}
  },
  "if": {
    "properties": {"giftWrap": {"const": true}},
    "required": ["giftWrap"]
  },
  "then": {
    "required": ["giftMessage"]
  },
  "additionalProperties": false
}
```

Ở đây `required` trong nhánh `if` là quan trọng: nếu thiếu `giftWrap`, chỉ có `properties` có thể validate theo semantics vacuous và vô tình kích hoạt `then`.

**Cross-field business rules** cần được test cả khi field missing/null/false; schema conditional keywords không nên được coi là thay thế authorization.

## 28. format, pattern và giới hạn của schema validation

Một nested field có thể là email, URL, timestamp, UUID hoặc product code. JSON Schema có keyword `format`, nhưng **việc nó được enforce thế nào phụ thuộc validator và cấu hình**; ở một số chế độ, `format` chỉ là annotation.

Ví dụ:

```json
{
  "type": "object",
  "properties": {
    "contactEmail": {
      "type": "string",
      "format": "email",
      "maxLength": 254
    }
  },
  "additionalProperties": false
}
```

Đừng kết luận email đã được kiểm tra nếu validator chưa bật **format assertion/plugin** phù hợp. Tương tự:

- `format: "uri"` không kiểm tra URL có trỏ tới origin được phép.
- `format: "date-time"` không xác định timezone/business time semantics.
- Một regex `pattern` thiếu anchors có thể chỉ cần **match substring**, khác yêu cầu match toàn chuỗi.
- Regex kiểm tra pattern có thể bị **ReDoS** nếu dùng backtracking engine với cấu trúc mơ hồ.
- Email format đúng không chứng minh mailbox tồn tại hoặc thuộc về user.
- UUID syntax đúng không chứng minh tài nguyên tồn tại hoặc được phân quyền.

Phân biệt **format**, **business policy** và **authorization**.

## 29. API contract: create và update không dùng chung quyền

Một endpoint create có thể cho client điền toàn bộ `shipping.address`, nhưng endpoint update có thể chỉ cho sửa `recipient` hoặc `city`.

Nếu tái sử dụng một DTO rất rộng cho mọi hành động:

- Field server-owned có thể bị sửa ngoài quyền.
- Nested ID có thể bị thay khi vốn immutable.
- Chế độ null/missing có thể bị hiểu sai.
- Array replacement có thể xóa dữ liệu ngoài ý định.
- Operator-like keys có thể lọt vào update map.

Thiết kế nên có **action-specific input models**:

```text
CreateOrderRequest
UpdateShippingAddressRequest
ChangeLineItemQuantityRequest
CancelOrderRequest
```

Mỗi model có:

1. Tập fields client được quyền điều khiển.
2. Schema nested đủ sâu.
3. Business constraints theo action.
4. Authorization đối với object IDs.
5. Cách chuyển thành domain command rõ ràng.

**Không dùng Entity/ORM model hoặc database document schema làm API request DTO trực tiếp** khi chúng có những trường không được cập nhật từ client.

## 30. PATCH: merge, replace và null semantics

Có nhiều cách cập nhật nested objects:

- **PUT** thường biểu diễn thay thế resource theo contract.
- **JSON Merge Patch** có semantics riêng: `null` thường chỉ định xóa member, arrays được thay như giá trị.
- **JSON Patch** biểu diễn thao tác `add`/`remove`/`replace`/`move`/`copy`/`test` theo path.
- Một API PATCH tự thiết kế có thể khác cả hai chuẩn trên.

Rủi ro:

```json
{
  "shipping": {
    "address": {
      "country": null
    }
  }
}
```

Nếu `null` là xóa country, có được phép không? Nếu chỉ thiếu country thì có giữ giá trị cũ không?

Một lỗi khác là nhận dynamic path:

```json
{"op": "replace", "path": "/ownerId", "value": "other-user"}
```

Cấu trúc operation hợp lệ **không đủ**: `path` phải được allowlist theo role/action, và references phải được authorize.

Với JSON Patch, không dùng arbitrary JSON Pointer thành quyền cập nhật mọi property. Với Merge Patch, không deep-merge raw object vào database entity nếu chưa giới hạn fields ở mọi cấp.

## 31. Python/Pydantic v2: định nghĩa nested DTO strict

Một ví dụ dùng Pydantic v2:

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class AddressInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    street: str = Field(min_length=1, max_length=160)
    city: str = Field(min_length=1, max_length=80)
    country: Literal["VN", "SG"]

class ShippingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    recipient: str = Field(min_length=1, max_length=100)
    address: AddressInput

class ItemOptionsInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    giftWrap: bool = False
    note: str | None = Field(default=None, max_length=200)

class LineItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    productId: str = Field(min_length=1, max_length=64)
    quantity: int = Field(ge=1, le=100)
    options: ItemOptionsInput | None = None

class CreateOrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    clientOrderRef: str = Field(min_length=1, max_length=64)
    shipping: ShippingInput
    items: list[LineItemInput] = Field(
        min_length=1,
        max_length=50
    )
```

Lợi ích:

- Mỗi class nested có `extra="forbid"`; không chỉ root.
- `ShippingInput.address` yêu cầu một `AddressInput`.
- `items` yêu cầu list các `LineItemInput`, mỗi phần tử kiểm tra riêng.
- `quantity` có range.
- `options` chỉ cho `giftWrap` và `note`, từ chối nested `unitPrice`/`isAdmin`.
- `strict=True` giảm coercion ngoài ý định, nhưng cần kiểm tra behavior cụ thể theo Pydantic v2 và `model_validate`/`model_validate_json` đối với từng kiểu.

**Mỗi DTO phải được tạo từ data chưa tin cậy trước khi code nghiệp vụ dùng các trường đó.** Type annotations không tự validate object nếu bạn gọi ORM/update bằng raw input.

## 32. Pydantic v2: explicit null khác missing

Trong model ở trên:

```python
options: ItemOptionsInput | None = None
```

nghĩa là `options` có thể **missing hoặc null**. Nếu nghiệp vụ không muốn nhận `null` khi field hiện diện, cần thay đổi schema/model và default cho phù hợp.

Tương tự:

```python
note: str | None = Field(default=None, max_length=200)
```

cho phép `note` thiếu hoặc null.

Trong API update, có thể cần biết client **có gửi field hay không**:

```python
changes = update.model_dump(exclude_unset=True)
```

`exclude_unset=True` chỉ đưa những field được cung cấp theo model semantics; điều đó khác `exclude_none=True`, vốn có thể xóa cả explicit null khỏi update.

**Không dùng `model_dump(exclude_unset=True)` rồi mass-assign mọi nested property** nếu field-level permissions chưa được kiểm tra. Dumping là thao tác serialization/model state, không phải authorization.

Các phương thức/semantics nêu trên theo Pydantic v2; không tự sao chép sang v1 và giả định giống nhau.

## 33. Pydantic: business rules giữa các nested fields

Một số quy tắc không thể diễn đạt chỉ bằng kiểu/độ dài:

- Khi `giftWrap=true`, `note` phải có text theo yêu cầu sản phẩm.
- `country` quyết định cách validate postal code.
- Một product category không cho phép một option.
- Một item list không được chứa duplicate product IDs.

Pydantic v2 hỗ trợ `model_validator`:

```python
from pydantic import (
    BaseModel, ConfigDict, Field, model_validator
)

class GiftInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    giftWrap: bool = False
    note: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def check_gift_message(self):
        if self.giftWrap and not self.note:
            raise ValueError(
                "Gift note is required when gift wrap is enabled"
            )
        return self
```

**Chỉ validate những invariants nội bộ không gây side effects trong model validators.** Việc tra DB, kiểm tra quyền hoặc tính giá không nên được nhét vào constructor/validator chạy khi parse request; chúng cần một service layer có transaction/cancellation/authorization rõ ràng.

## 34. Pydantic: chạy validation và xử lý lỗi

```python
from pydantic import ValidationError

def parse_order_payload(data: object) -> CreateOrderInput:
    try:
        return CreateOrderInput.model_validate(data)
    except ValidationError as exc:
        # Không tự đưa toàn bộ exc.errors() hoặc raw input
        # vào logs/response nếu có PII.
        raise ValueError("INVALID_ORDER_PAYLOAD") from exc
```

Một số ca phải reject:

```python
bad_order = {
    "clientOrderRef": "web-0042",
    "shipping": {
        "recipient": "Nguyễn An",
        "address": {
            "street": "12 Đường Hoa",
            "city": "Hồ Chí Minh",
            "country": "VN",
            "internalRoute": "priority"
        }
    },
    "items": [
        {"productId": "P-001", "quantity": "2"}
    ]
}

# extra='forbid' và strict typing phải từ chối.
try:
    parse_order_payload(bad_order)
except ValueError:
    pass
```

Với production, test **đúng error type/code**. Đừng bắt mọi exception và coi đó là validation failure: lỗi lập trình, tài nguyên hoặc DB phải được phân loại khác.

## 35. FastAPI: nested model ở request boundary

FastAPI dùng các Pydantic models để validate request bodies:

```python
from fastapi import FastAPI, Depends, HTTPException

app = FastAPI()

@app.post("/orders")
async def create_order_api(
    payload: CreateOrderInput,
    principal = Depends(require_authenticated_user),
):
    # require_authenticated_user là dependency
    # do ứng dụng định nghĩa; ví dụ chỉ minh họa boundary.

    authorized_items = await authorize_products(
        principal=principal,
        product_ids=[x.productId for x in payload.items]
    )

    # Pricing/tenant/ownership do server quyết định.
    order_id = await create_order_transaction(
        principal=principal,
        payload=payload,
        authorized_items=authorized_items
    )

    return {"orderId": order_id}
```

Điểm quan trọng:

- Pydantic nested models được validate trước khi handler dùng `payload`.
- `extra="forbid"` phải áp ở các nested classes.
- FastAPI không tự thực hiện authorization đối với `productId`; các dependencies/services phải làm.
- API cần request body size limit ở edge/server; validation chỉ chạy **sau khi parser đã đọc dữ liệu**.
- Không tự pass `payload.model_dump()` nguyên vẹn vào ORM nếu có fields không được phép ghi.
- Nếu app dùng Pydantic alias/camelCase fields, xác minh schema/JSON serialization contract của khách hàng.

Đây là một ví dụ kiến trúc, không phải endpoint chạy độc lập: `require_authenticated_user` và services phải được định nghĩa trong ứng dụng thật.

## 36. FastAPI: đừng để model ngoài quyền bị cập nhật

Giả sử order entity có fields:

```text
id
ownerId
tenantId
status
totalPrice
shipping
items
createdAt
```

Một lỗi:

```python
# Anti-pattern nếu payload raw hoặc model quá rộng:
await database.update_order(order_id, **payload_dict)
```

Ngay cả khi `payload_dict` đã validate shape, hãy bảo đảm model chỉ có fields thuộc **action permission** và layer persistence mapping rõ:

```python
command = {
    "client_order_ref": payload.clientOrderRef,
    "shipping_recipient": payload.shipping.recipient,
    "shipping_city": payload.shipping.address.city
}

# tenant, owner, status, prices lấy từ server/session.
```

Đối với nested arrays, map từng item:

```python
line_commands = [
    {"product_id": item.productId, "quantity": item.quantity}
    for item in payload.items
]
```

**Đừng để việc DTO có fields hợp lệ bị hiểu thành quyền viết mọi columns.** Schema validation và field-level authorization phải phối hợp.

## 37. JavaScript/Ajv: validate JSON Schema nested

Trong Node.js, **Ajv** có thể compile JSON Schema thành validator. Ví dụ với schema draft 2020-12 ở phần 11:

```javascript
const Ajv2020 = require("ajv/dist/2020").default;

// "orderSchema" là object schema hằng trong source code,
// tương ứng JSON Schema ở phần 11.
const ajv = new Ajv2020({
  strict: true,
  allErrors: false,
  coerceTypes: false,
  removeAdditional: false,
  useDefaults: false
});

const validateOrderSchema = ajv.compile(orderSchema);

function validateOrder(body) {
  if (!validateOrderSchema(body)) {
    throw new Error("INVALID_ORDER_PAYLOAD");
  }
  return body;
}
```

Ý nghĩa các options:

- `strict: true` yêu cầu schema tuân quy tắc compile/validation nghiêm ngặt của Ajv; **không tự bật `additionalProperties: false` ở mọi cấp**.
- `allErrors: false` tránh gom mọi lỗi không cần thiết, giảm một phần chi phí/PII exposure.
- `coerceTypes: false` không âm thầm biến string `"2"` thành number.
- `removeAdditional: false` không đột ngột mutate input bằng cách xóa extra keys.
- `useDefaults: false` không tự thêm field defaults từ schema.
- Compile schema **một lần lúc khởi tạo**, không compile arbitrary schema từ mỗi request.
- Khi dùng `format`, cần plugin/config tương ứng (ví dụ `ajv-formats`); không mặc định `format` luôn được assert.

**Ajv chỉ validate JSON data**; nó không xác thực user, tenant hoặc resource IDs.

## 38. Node.js: body limit và parser boundaries

Express thường parse request JSON bằng middleware:

```javascript
const express = require("express");
const app = express();

app.use(express.json({
  limit: "64kb",
  strict: true,
  inflate: false
}));

app.post("/orders", async (req, res) => {
  try {
    const order = validateOrder(req.body);
    // Authorization và domain mapping sẽ diễn ra sau đây.
    return res.status(202).json({
      status: "VALIDATED_ONLY"
    });
  } catch {
    return res.status(400).json({
      error: "INVALID_ORDER_PAYLOAD"
    });
  }
});
```

Đoạn trên chỉ minh họa **validation stage**, chưa tạo order. Trạng thái `VALIDATED_ONLY` được dùng để tránh gợi ý rằng DB writes đã hoàn tất.

Lưu ý:

- `limit` áp ở body parser; reverse proxy và các routes khác cũng cần limits.
- `inflate:false` từ chối compressed body theo middleware này; nếu sản phẩm cần nén, cần giới hạn output sau giải nén.
- `JSON.parse` có thể tốn RAM/CPU trước Ajv. Với payload lớn hoặc input đối kháng cao, dùng streaming parser/depth/token budgets.
- Không được có route khác bypass middleware và tự `JSON.parse` raw bytes không giới hạn.
- Không gửi raw validation errors kèm toàn request cho client.
- Không dùng raw body làm object cập nhật DB sau khi kiểm tra lỗi mà bỏ qua normalized DTO/mapping.

## 39. Node.js: dựng domain command bằng field allowlist

Sau khi `validateOrderSchema(body)` trả thành công, vẫn nên xây **một object mới có keys đã được code chọn**:

```javascript
function toCreateOrderCommand(body, principal) {
  const order = validateOrder(body);

  return {
    ownerId: principal.userId,
    tenantId: principal.tenantId,
    clientOrderRef: order.clientOrderRef,
    shipping: {
      recipient: order.shipping.recipient,
      address: {
        street: order.shipping.address.street,
        city: order.shipping.address.city,
        country: order.shipping.address.country
      }
    },
    items: order.items.map(item => ({
      productId: item.productId,
      quantity: item.quantity,
      options: item.options
        ? {
            giftWrap: item.options.giftWrap ?? false,
            note: item.options.note ?? null
          }
        : null
    }))
  };
}
```

Những gì code này **chưa làm**:

- Kiểm tra user có quyền tạo order trong tenant.
- Kiểm tra từng `productId` thuộc catalog và được phép mua.
- Tra price/discount/stock ở server.
- Kiểm tra tổng item count across repeated requests.
- Đảm bảo idempotency và transaction.
- Kiểm soát output encoding cho các text fields.

**Object mapping có trường rõ ràng** giảm nguy cơ mass assignment và prototype-sensitive key copying so với `...req.body`. Tuy vậy, authorization và business invariants vẫn là lớp bắt buộc.

## 40. Ajv và prototype pollution: đừng deep-merge raw request

Ví dụ cần review:

```javascript
// Chứa rủi ro nếu hàm merge có xử lý path/keys không an toàn:
const merged = deepMerge(configDefaults, req.body.settings);
```

Nếu `settings` là dictionary lồng nhau do user kiểm soát, một số implementations của deep merge có thể bị prototype pollution.

Phòng vệ:

1. Schema nested giới hạn các keys như `theme`, `language`, `notifications.email`.
2. Reject keys không được khai báo (kể cả ở nested objects).
3. Không spread/deep-merge raw object vào server config.
4. Tạo **config mới từ known fields**.
5. Sử dụng `Object.hasOwn()` khi cần kiểm tra own properties và tránh tin inherited keys.
6. Nếu phải lưu key-value tùy ý, dùng `Map` hoặc null-prototype dictionary và key policy rõ.
7. Test marker `"__proto__"` ở **các cấp**, không chỉ root.
8. Không mặc định JSON.parse sẽ trực tiếp làm ô nhiễm Object.prototype; review **bước sau khi parse**.

Khi kiểm thử, chỉ dùng marker vô hại và xác nhận **không xuất hiện property ngoài ý định**; không cần chỉnh prototype của ứng dụng đang chạy production.

## 41. TypeScript: typings không thay runtime validation

Ví dụ:

```typescript
interface LineItem {
  productId: string;
  quantity: number;
}

interface CreateOrder {
  items: LineItem[];
}

const body = JSON.parse(rawText) as CreateOrder;
```

Dòng `as CreateOrder` chỉ là **type assertion ở compile time**; runtime không tự xác minh `body.items` là array hoặc `quantity` là number.

Thiết kế:

- Parse JSON có body-size/parser limits.
- Validate schema runtime bằng Ajv, Zod, Valibot, io-ts hoặc thư viện phù hợp.
- Dùng `unknown` ở input boundary; narrowing chỉ sau khi validate.
- Dùng inferred/derived types từ runtime schema khi có thể để tránh drift.
- Không pass `any`/unchecked object sang database updates.
- Authorization và business checks sau validation.

**TypeScript interface không tồn tại như security boundary khi request đến từ mạng.**

## 42. Java/Jackson: unknown fields và parser constraints

Java backend có thể dùng Jackson ánh xạ JSON thành DTO. Hai nhóm kiểm soát:

1. **Parser-internal:** giới hạn nesting depth/string length/number length bằng `StreamReadConstraints` theo Jackson version.
2. **DTO mapping:** unknown properties/typing và nested Java Bean Validation.

Ví dụ cấu hình:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(
        StreamReadConstraints.builder()
            .maxNestingDepth(24)
            .maxStringLength(4096)
            .maxNumberLength(48)
            .build()
    )
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
mapper.configure(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
    true
);
```

Lưu ý:

- `FAIL_ON_UNKNOWN_PROPERTIES` quan trọng cho nested POJOs nếu không có annotations/config làm nó bị bỏ qua. Với `Map<String,Object>`, arbitrary keys là dữ liệu map và không tự bị reject.
- Một custom deserializer có thể bypass một số expected behavior; review version/options.
- Parser constraints không thay `@Size` của collections và field-level validation.
- Không bật polymorphic typing cho untrusted type selectors nếu không có type allowlist/threat model.
- Với controller Spring, đảm bảo dùng **đúng ObjectMapper đã cấu hình**, không chỉ tạo instance an toàn trong test.

## 43. Java Jakarta Bean Validation: @Valid cho nested objects

Các annotation như `@NotNull`, `@NotBlank`, `@Size`, `@Min` và `@Max` mô tả constraints. **`@Valid` kích hoạt cascade validation** cho nested objects.

Ví dụ records:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.List;

record AddressInput(
    @NotBlank @Size(max=160) String street,
    @NotBlank @Size(max=80) String city,
    @NotNull String country
) {}

record ShippingInput(
    @NotBlank @Size(max=100) String recipient,
    @NotNull @Valid AddressInput address
) {}

record LineItemInput(
    @NotBlank @Size(max=64) String productId,
    @NotNull @Min(1) @Max(100) Integer quantity
) {}

record CreateOrderInput(
    @NotBlank @Size(max=64) String clientOrderRef,
    @NotNull @Valid ShippingInput shipping,
    @NotEmpty @Size(max=50)
    List<@NotNull @Valid LineItemInput> items
) {}
```

Cần hiểu:

- `@Valid` trên `shipping` và list elements giúp validation **đi xuống** nested structures.
- `@NotNull` cần thiết khi missing/null phải bị reject; chỉ `@Size` không nhất thiết reject null.
- `country` còn cần enum/allowlist; `@NotNull` chỉ kiểm tra có giá trị.
- Java `String` có Unicode/length semantics khác JSON Schema, cần test nếu cần tương thích chặt.
- Bean Validation chạy **sau object mapping**; Jackson parser limits/body limit phải áp trước.
- Nếu chưa có Bean Validation provider/middleware kích hoạt, annotation một mình chưa đủ.

## 44. Spring controller: cascade validation và authorization

Ví dụ Spring MVC với DTO vừa nêu:

```java
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public OrderResponse create(
        @Valid @RequestBody CreateOrderInput input
    ) {
        // Service phải lấy principal/tenant từ
        // authentication context, không từ JSON.
        return service.createAuthorized(input);
    }
}
```

Cần test:

- Controller kích hoạt Bean Validation thật.
- Nếu `items[3].quantity` sai, handler không tiến tới persistence.
- Jackson unknown-field policy đang hoạt động, kể cả nested classes.
- Spring error handler không echo raw nested content hoặc secrets.
- `service.createAuthorized` xác thực action và từng resource ID.
- `@Valid` không thay price/stock/tenant logic.

**Đừng dùng JPA Entity làm `@RequestBody` khi client chỉ được phép sửa subset fields.** Entity thường có associations và server-owned fields khó bảo vệ bằng vài annotations.

## 45. Go encoding/json: strict nested object với struct

Go có `encoding/json` với `DisallowUnknownFields` giúp từ chối unknown JSON object keys khi decode vào struct.

Ví dụ:

```go
package api

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
)

type Address struct {
    Street  string `json:"street"`
    City    string `json:"city"`
    Country string `json:"country"`
}

type Shipping struct {
    Recipient string  `json:"recipient"`
    Address   Address `json:"address"`
}

type LineItem struct {
    ProductID string `json:"productId"`
    Quantity  int    `json:"quantity"`
}

type CreateOrder struct {
    ClientOrderRef string     `json:"clientOrderRef"`
    Shipping       Shipping   `json:"shipping"`
    Items          []LineItem `json:"items"`
}

func DecodeOrder(w http.ResponseWriter, r *http.Request) (CreateOrder, error) {
    var out CreateOrder

    r.Body = http.MaxBytesReader(w, r.Body, 64<<10)
    decoder := json.NewDecoder(r.Body)
    decoder.DisallowUnknownFields()

    if err := decoder.Decode(&out); err != nil {
        return out, err
    }

    var trailing any
    if err := decoder.Decode(&trailing); err != io.EOF {
        return out, errors.New("unexpected trailing JSON")
    }

    // Chưa đủ: cần validate required/ranges/null,
    // nested collections và authorization.
    return out, nil
}
```

Lợi ích: struct nêu rõ fields của API; unknown keys trong nested struct cũng được reject theo option này.

**Giới hạn cần nhớ:**

- `DisallowUnknownFields` không có nghĩa schema validation hoàn chỉnh.
- Một field kiểu `string` nhận null/missing có thể thành zero value mà không báo lỗi; cần check presence/null theo contract.
- `int` có zero value `0` nếu missing; cần validation/`*int` hoặc custom decode cho required semantics.
- Duplicate keys có thể được decoder xử lý mà không báo lỗi; nếu policy là reject duplicates, cần một bước kiểm tra riêng.
- `map[string]any` cho phép arbitrary keys nên không có unknown-field policy như struct.
- Body limit giảm raw bytes nhưng chưa phải max depth/total node budget.

## 46. Go: sau Decode vẫn cần kiểm tra semantic fields

Một validator riêng:

```go
func ValidateOrder(in CreateOrder) error {
    if len(in.ClientOrderRef) == 0 ||
       len(in.ClientOrderRef) > 64 {
        return errors.New("invalid order reference")
    }

    if len(in.Shipping.Recipient) == 0 ||
       len(in.Shipping.Recipient) > 100 ||
       len(in.Shipping.Address.City) == 0 {
        return errors.New("invalid shipping")
    }

    if len(in.Items) == 0 ||
       len(in.Items) > 50 {
        return errors.New("invalid items")
    }

    for _, item := range in.Items {
        if len(item.ProductID) == 0 ||
           len(item.ProductID) > 64 ||
           item.Quantity < 1 ||
           item.Quantity > 100 {
            return errors.New("invalid item")
        }
    }

    return nil
}
```

Đoạn code demo kiểm tra subset, chưa có country enum/Unicode chính xác, item uniqueness, options, nested ownership và nguyên tắc phân biệt null với missing.

Với Go, lựa chọn:

- Struct pointers/`json.RawMessage` hoặc custom `UnmarshalJSON` để phân biệt **missing, null, value**.
- Schema validator phù hợp nếu contract phức tạp.
- Manual validator cho domain constraints, song phải đảm bảo mọi nested paths được kiểm tra.
- Có byte cap trước decoder và tổng công việc trong business layer.

Không tự coi việc decode vào struct là **authorization**.

## 47. Validation ở nhiều service: không để gateway và backend bất đồng

Một hệ thống có thể có API gateway, BFF, service A, queue consumer và service B.

```text
Client JSON
    |
    v
Gateway validator (schema v1)
    |
    v
BFF transforms payload
    |
    v
Service (schema v2)
    |
    v
Queue event
    |
    v
Worker (schema v3)
```

Các rủi ro:

- Gateway bỏ qua unknown nested keys, service lại dùng chúng.
- Một bên coerce `"2"` thành `2`, bên kia dùng giá trị raw.
- Duplicate keys được hiểu khác nhau.
- Null/missing/empty objects được normalize khác.
- Schema version drift cho allowed fields.
- Authorization chỉ chạy ở gateway nhưng worker nhận payload từ nguồn khác.
- Một event đã validate theo v1 được đọc lại bởi code v3 sau migration.

Thiết kế:

1. Chia sẻ/định nghĩa **contract versions rõ ràng**.
2. Validate tại **trust boundary của mỗi service**, không chỉ ở gateway.
3. Domain services kiểm tra authorization từ principal/service identity được tin.
4. Đồng nhất policy về duplicate keys, strict types, unknown properties và error handling.
5. Không tin event cũ chỉ vì nó đã nằm trong queue.
6. Có consumer-driven contract tests và migration/backward compatibility tests.

## 48. Resource limits cho nested validation

Nested objects có thể gây tốn tài nguyên theo nhiều cách:

- Deeply nested arrays/objects.
- Very wide objects nhiều keys.
- Arrays với nhiều elements.
- Strings và numeric literals lớn.
- Recursive schema references.
- `oneOf`/`anyOf` với quá nhiều branches.
- Regex `pattern` bị ReDoS.
- Custom validators gọi DB/HTTP trong một loop.
- Logging toàn bộ nested error details.

Các lớp:

| Stage | Bảo vệ |
|---|---|
| HTTP/network | Body byte limit, read deadline |
| Decompression | Output byte cap, ratio/CPU policy |
| JSON parser | Max nesting depth/tokens/string size khi API hỗ trợ |
| Schema validator | Max items/properties, bounded schema recursion và branches |
| Business | Max operations/DB writes, concurrency |
| Worker | CPU/memory budget, cancellation |
| Logging | Bounded error count, redaction |

**`maxItems` sau JSON.parse có thể quá muộn để ngăn allocation ban đầu**, nên cần body/parser limits trước. Đặc biệt khi input đối kháng có thể chứa nested structures rất sâu, cân nhắc streaming parser.

## 49. JSON Pointer paths và validation errors

Một validator thường báo lỗi vị trí:

```text
/items/1/quantity
/shipping/address/city
/items/0/options/giftWrap
```

Đây là các **JSON Pointer-style paths** theo RFC 6901, với quy tắc escape cho `~` và `/` trong key names. Một vài thư viện dùng dot paths hoặc định dạng riêng.

Error response nên:

- Chỉ công bố field paths cần thiết cho client.
- Dùng mã lỗi ổn định như `INVALID_QUANTITY`.
- Không lộ raw values/PII, stack trace hoặc internal schema paths.
- Giới hạn số lỗi/trường lỗi để tránh response amplification.
- Không gắn raw nested input vào log/metric labels.
- Bảo đảm serializer của lỗi xử lý HTML/JSON context đúng.
- Không đưa error paths do client cung cấp trực tiếp vào SQL/log/template sinks.

Ví dụ:

```json
{
  "error": {
    "code": "INVALID_ORDER_REQUEST",
    "fields": [
      {"path": "/items/1/quantity", "code": "EXPECTED_INTEGER"}
    ]
  }
}
```

**Path trong error là thông tin hỗ trợ người dùng, không phải một quyền thao tác lên object qua JSON Pointer API.**

## 50. Kiểm tra nested resources mà không làm lộ quyền của người khác

Một request có `shipping.addressId` hoặc `items[].productId` không thuộc tenant.

Nếu API báo:

```text
Address ID exists but belongs to another user.
```

có thể cung cấp thông tin tồn tại tài nguyên ngoài quyền.

Chính sách phù hợp có thể là:

- Trả lỗi chung `INVALID_REFERENCE` hoặc `NOT_FOUND` theo threat model.
- Tra resource bằng `id + tenant/account scope` thay vì ID global rồi tiết lộ owner.
- Dùng least-privilege DB/service account.
- Không log raw address/product IDs nếu không cần; redaction theo policy.
- Tránh database lookups không giới hạn do array rất dài.
- Đảm bảo việc xác minh nhiều IDs được batch/cache hữu hạn mà không ảnh hưởng tenant khác.

**Nested object validation giúp kiểm soát số và định dạng references; authorization quyết định chúng có được dùng hay không.**

## 51. Business invariants giữa các items

Một order có thể có yêu cầu:

- Không có duplicate product IDs.
- Tổng quantity không vượt 100.
- Một số option chỉ áp dụng với product category.
- Không thể kết hợp hai loại shipping.
- Giá tính từ server catalog, không từ request.
- Đơn vị tiền/định giá không bị nhầm vì kiểu số.

Ví dụ JavaScript sau khi schema đã validate:

```javascript
function validateOrderBusinessShape(order) {
  const ids = new Set();
  let totalQuantity = 0;

  for (const item of order.items) {
    if (ids.has(item.productId)) {
      throw new Error("DUPLICATE_PRODUCT");
    }
    ids.add(item.productId);

    totalQuantity += item.quantity;
    if (totalQuantity > 100) {
      throw new Error("QUANTITY_LIMIT");
    }
  }
}
```

Hàm này không tra DB hoặc đặt hàng; nó chỉ kiểm tra constraints nội bộ và có độ phức tạp hữu hạn vì `items` đã có limit.

Tiếp theo service phải xác minh **product availability/ownership**, tính giá và transaction. Không cho caller chọn `totalPrice` hoặc `ownerId` trong JSON dù chúng có kiểu hợp lệ.

## 52. Kiểm thử đơn vị: positive và negative cases

Một bộ tests cần có request hợp lệ chuẩn:

```javascript
const validOrder = {
  clientOrderRef: "web-0042",
  shipping: {
    recipient: "Nguyễn An",
    address: {
      street: "12 Đường Hoa",
      city: "Hồ Chí Minh",
      country: "VN"
    }
  },
  items: [
    {
      productId: "P-001",
      quantity: 2,
      options: { giftWrap: false, note: "Giao buổi sáng" }
    }
  ]
};
```

Với Ajv `validateOrder` (đã compile schema):

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("accepts valid nested payload", () => {
  assert.doesNotThrow(() =>
    validateOrder(structuredClone(validOrder))
  );
});

test("rejects nested extra properties", () => {
  const x = structuredClone(validOrder);
  x.shipping.address.internalRoute = "priority";

  assert.throws(() => validateOrder(x));
});

test("rejects invalid item element", () => {
  const x = structuredClone(validOrder);
  x.items[0].quantity = "2";

  assert.throws(() => validateOrder(x));
});

test("rejects unknown price field", () => {
  const x = structuredClone(validOrder);
  x.items[0].unitPrice = 0;

  assert.throws(() => validateOrder(x));
});
```

Ví dụ chạy ở Node versions hỗ trợ `structuredClone` và có `validateOrder`/schema từ các phần trước. Đừng dựa vào test chạy được trên một object cố định để chứng minh cả parser, auth và ORM mapping đã an toàn.

## 53. Pydantic pytest: từ chối nested fields và type coercion

Với `CreateOrderInput` ở phần 31:

```python
from copy import deepcopy
import pytest
from pydantic import ValidationError

VALID = {
    "clientOrderRef": "web-0042",
    "shipping": {
        "recipient": "Nguyễn An",
        "address": {
            "street": "12 Đường Hoa",
            "city": "Hồ Chí Minh",
            "country": "VN"
        }
    },
    "items": [{
        "productId": "P-001",
        "quantity": 2,
        "options": {"giftWrap": False}
    }]
}

def test_valid_nested_request():
    parsed = CreateOrderInput.model_validate(VALID)
    assert parsed.items[0].quantity == 2

def test_nested_unknown_key_rejected():
    body = deepcopy(VALID)
    body["shipping"]["address"]["internalRoute"] = "x"
    with pytest.raises(ValidationError):
        CreateOrderInput.model_validate(body)

def test_wrong_type_rejected():
    body = deepcopy(VALID)
    body["items"][0]["quantity"] = "2"
    with pytest.raises(ValidationError):
        CreateOrderInput.model_validate(body)

def test_null_required_object_rejected():
    body = deepcopy(VALID)
    body["shipping"]["address"] = None
    with pytest.raises(ValidationError):
        CreateOrderInput.model_validate(body)
```

Test thêm `missing`, array empty/too long, true-vs-int, Unicode, nested object as list, invalid enum và property server-owned ở nhiều cấp.

## 54. Property-based tests: sinh cây nhỏ và tìm counterexamples

Property-based testing có thể sinh các biến thể bounded:

- Array có 0, 1, 50, 51 items.
- Quantity = 0, 1, 100, 101, boolean, decimal, string, null.
- Nested object missing/null/array/string.
- Root và mọi nested object có extra key.
- Các property names đặc biệt như `__proto__` trong object.
- Unicode strings sát giới hạn.
- Nhiều product IDs trùng.
- Nested `$`-prefixed keys ở vùng filter.
- JSON có duplicate keys dạng raw text (để test parser).
- Schema references và discriminator branches.

Property quan trọng:

```text
For every accepted request:
  all nested properties belong to allowed schemas
  every array element satisfies item schema
  no server-owned property comes from client input
  reference authorization is checked before side effects
  total business work remains within budget

For every rejected request:
  no DB write / email / job side effect occurs
  error response does not leak raw values
  no fallback parser or raw-object mapping is used
```

Đặt giới hạn số test cases, depth và bytes. **Không dùng unbounded random JSON generator** trên shared service vì chính bộ kiểm thử có thể tạo tải ngoài ý định.

## 55. Integration test: schema đúng nhưng quyền nested ID sai

Một endpoint dùng JSON Schema hoàn chỉnh vẫn cần test **authorization và side effects**.

Bối cảnh:

- User A thuộc tenant T1.
- `ADDR-T1` thuộc T1; `ADDR-T2` thuộc tenant T2.
- API nhận `shipping.addressId`.
- Cả hai IDs có định dạng đúng.

Kịch bản:

```text
Authenticate user A (tenant T1)
        |
        v
POST /orders
  shipping.addressId = ADDR-T2
        |
        v
Nested schema validation: PASS (valid ID string)
        |
        v
Resource authorization: MUST FAIL
        |
        v
No order rows / queue messages / payments
```

Một integration test nên assert:

1. Request đúng format nhưng tham chiếu ID ngoài tenant nhận phản hồi phù hợp, thường `403`/`404` theo policy.
2. Không có DB write.
3. Không có background job hoặc email được enqueue.
4. Không truy cập tài nguyên ngoài scope để hiển thị trong response.
5. Request có nested ID hợp lệ thuộc tenant được xử lý đúng.
6. Error message không tiết lộ owner hoặc thông tin nhạy cảm.
7. Giá và trạng thái order do backend tính, không lấy từ JSON.
8. Batch với nhiều IDs không bỏ kiểm tra quyền chỉ vì phần tử đầu hợp lệ.

**Nested object validation là cổng xác minh cấu trúc; authorization là cổng xác minh quyền cho từng resource được tham chiếu.**

## 56. Unit và integration tests cho duplicate JSON keys

Raw JSON có thể chứa:

```json
{
  "shipping": {
    "address": {
      "country": "VN",
      "country": "SG"
    }
  }
}
```

Một parser có thể chọn **key cuối**, một parser khác có thể chọn **key đầu** hoặc reject. Sau parse, object có thể chỉ còn một `country` và validator không thấy key trùng.

Do đó:

- Nếu policy yêu cầu reject duplicates, **phát hiện trong parser** hoặc streaming token layer trước khi các keys bị gộp.
- Đặt test raw JSON text, không chỉ tạo object trong bộ nhớ vì object literal không giữ các duplicate keys như wire representation.
- Kiểm tra cùng payload tại gateway, BFF và backend.
- Kiểm tra duplicate keys ở root, nested object và trong các phần tử array.
- Không dùng “JSON Schema đã validate” để kết luận duplicate keys được xử lý đúng.
- Kiểm tra các lỗi schema/parser có được chuyển thành response nhẹ và không phát side effects.

Một test fixture nhỏ là đủ để chứng minh **parser discrepancy**; không cần dữ liệu lớn hay payload nguy hiểm.

## 57. Nested object merging: lỗi bảo mật ở bước sau validator

Giả sử form cho user sửa:

```json
{
  "preferences": {
    "language": "vi",
    "notifications": {
      "email": true
    }
  }
}
```

Một implementation có thể validate `preferences` đúng schema, rồi sau đó dùng:

```javascript
// Cần review khi merge với cấu hình server có quyền:
const nextConfig = deepMerge(
  currentServerConfig,
  requestBody.preferences
);
```

Rủi ro có thể gồm:

- Deep merge library có prototype pollution/unsafe path behaviors.
- Mutation làm thay đổi object shared/defaults.
- Phần `notifications.email` bị hiểu theo semantics khác với expectation.
- Key được default hoặc chuyển đổi ở validator nhưng raw body vẫn được dùng.
- Một server-owned field ở sibling object bị ghi đè do merge không giới hạn.
- Nested arrays có merge semantics khác replace semantics, gây bất ngờ.

Cách tốt hơn:

```javascript
const preferences = validatePreferences(requestBody.preferences);

const nextPreferences = {
  language: preferences.language,
  notifications: {
    email: preferences.notifications.email
  }
};
```

Tạo **object mới đúng contract**, rồi persistence layer thực hiện update theo những fields này. Chỉ dùng deep merge với dữ liệu nội bộ tin cậy hoặc implementation/schema đã được kiểm tra phù hợp.

## 58. Kiểm thử mutation, coercion và bản raw object

Một validator có thể:

- Từ chối input sai.
- Coerce `"2"` thành `2`.
- Xóa extra keys.
- Thêm defaults.
- Trim/normalize strings.
- Map aliases thành field names nội bộ.

Nếu hệ thống dùng lại raw object, có thể xảy ra **check/use mismatch**:

```text
Raw request
  |
  v
Validator (tạo normalized copy)
  |
  +--> Validated copy -> dùng cho kiểm tra quyền
  |
  +--> Raw original --> ORM update  (SAI)
```

Một quy tắc an toàn:

1. Định nghĩa rõ validator **mutate hay return copy**.
2. Giữ raw input chỉ trong parsing/telemetry có giới hạn; không dùng làm domain command.
3. Sử dụng **kết quả đã kiểm chứng** ở mọi bước nghiệp vụ sau đó.
4. Không tiếp tục xử lý nếu có validation errors.
5. Với coercion, nhất quán giữa request schema, authorization và DB types.
6. Có tests chứng minh không phát sinh data khác khi input đã normalize.
7. Không dùng deep merge raw object sau khi DTO đã được tạo.

**Thực hiện validation rồi bỏ qua kết quả validation gần như tương đương không validate.**

## 59. Schema versioning và backward compatibility

API phát triển theo thời gian:

```text
OrderCreate v1:
  shipping.address.city
OrderCreate v2:
  shipping.address.city
  shipping.address.postalCode (optional)
OrderCreate v3:
  new delivery variants
```

Nếu thêm field mới:

- Có cần `additionalProperties` ở nested object được cập nhật?
- Client v1 có bị reject do schema server quá chặt?
- Một field v2 có bị backend cũ **ignore** rồi người dùng tưởng đã lưu?
- Cần hỗ trợ version negotiation ở API/route/header không?
- Queue consumer cũ có đọc được event mới?
- Có schema migration cho records đã lưu?
- Có thay đổi semantics của null/missing?
- Có người dùng nào nhận quyền sửa field mới ngoài ý định?

Cách triển khai:

1. Version contract/schema có chủ đích.
2. Viết positive/negative tests theo từng version.
3. Nếu chấp nhận unknown fields vì tương thích, giữ dữ liệu đó **tách biệt**, không forward thành entity updates.
4. Chỉ promote field mới thành business capability sau review authorization.
5. Đồng bộ OpenAPI/JSON Schema/DTO với code thực tế.
6. Test việc deserialize old events trong background jobs.

**Strict validation nên đi cùng versioning rõ ràng**, không phải lý do tắt toàn bộ unknown-field checks khi có thay đổi.

## 60. Case study: nâng quyền qua nested profile update

### 60.1. Bối cảnh

Một API cho phép người dùng cập nhật profile:

```json
{
  "profile": {
    "displayName": "Nguyễn An",
    "preferences": {
      "theme": "dark",
      "language": "vi"
    }
  }
}
```

Entity trong database lại có nhiều fields hơn:

```text
UserEntity
  id
  tenantId
  isAdmin
  profile
    displayName
    preferences
      theme
      language
    verified
```

### 60.2. Lỗi thiết kế

Controller chỉ kiểm tra root `profile` là object, sau đó gọi mapper:

```javascript
await userRepository.update(currentUserId, {
  ...req.body.profile
});
```

Một request có thêm nested field `profile.verified` hoặc `profile.preferences.securityOverride` có thể lọt vào update nếu mapper/ORM hỗ trợ. Không cần CRLF, SQL quoting hoặc template syntax để xảy ra **mass assignment**.

Nếu có deep merge vào object cấu hình còn có rủi ro **prototype pollution** hoặc unauthorized settings changes, tùy implementation.

### 60.3. Thiết kế thay thế

```text
Authenticate session -> currentUserId, tenantId
                  |
                  v
Strict ProfileUpdate schema
  profile.displayName
  profile.preferences.theme
  profile.preferences.language
  no unknown keys at any level
                  |
                  v
Field-level authorization
                  |
                  v
Explicit update command
  displayName
  theme
  language
                  |
                  v
Database update by currentUserId + tenantId
```

Không chấp nhận `verified`/`isAdmin` trong input model; nếu cần workflow thay đổi chúng, tạo một privileged endpoint/command riêng.

### 60.4. Test hồi quy

| Trường hợp | Kỳ vọng |
|---|---|
| Profile hợp lệ | Update đúng fields được phép |
| `profile.verified` xuất hiện | Reject |
| `profile.preferences.securityOverride` | Reject |
| `profile.preferences` là array | Reject |
| `theme` sai enum | Reject |
| `language` là null | Reject nếu contract không nullable |
| `__proto__` ở nested object | Reject; không thay prototype |
| Raw JSON duplicate keys | Reject nếu parser policy yêu cầu |
| User T1 sửa ID của T2 | Reject; không ghi DB |
| Missing profile | Reject |
| Empty profile | Reject hoặc no-op theo contract rõ |
| Ảnh hưởng tới `isAdmin` | Không có thay đổi |
| Lỗi validation | Không có event/email/side effect |

### 60.5. Bài học

**Không chỉ là “schema có đúng không”, mà là dữ liệu nào được phép trở thành thao tác thay đổi trạng thái.** Strict nested validation + explicit field mapping + authorization bảo vệ những lớp khác nhau, và cả ba đều cần.

## 61. Những hiểu nhầm phổ biến

### “Đã parse JSON thành công thì dữ liệu hợp lệ”

Không. JSON parser chỉ xác minh syntax/representation, không bảo đảm nested types, business rules hay quyền truy cập.

### “Đã validate object ở root là đủ”

Không. `additionalProperties: false` và `items` schemas cần được áp dụng đúng ở mọi nested object và array.

### “TypeScript interface đủ để bảo vệ API”

Không. Type assertions không tồn tại như runtime checks khi bytes đến từ mạng.

### “Thư viện schema tự xác thực quyền”

Không. Một product/address ID đúng format vẫn có thể thuộc tenant khác.

### “additionalProperties: false tại root chặn mọi unknown key”

Không. Nó không tự áp cho mọi nested object. Composition với `allOf` còn có semantics cần kiểm tra riêng.

### “Coercion là an toàn vì tiện cho client”

Không luôn đúng. Tự chuyển `"2"` thành `2` có thể tạo khác biệt giữa các services hoặc che giấu malformed data.

### “Reject `__proto__` ở root là đã ngăn prototype pollution”

Không. Nested maps và deep merge/path setters cũng phải được kiểm soát. Bản thân JSON.parse không phải lúc nào cũng là điểm làm nhiễm prototype.

### “Map dữ liệu vào DTO thì không cần business authorization”

Không. DTO xác minh shape, không xác minh người dùng được sử dụng từng resource ID.

### “Nếu maxItems=50 trong JSON Schema thì parser không thể tạo hơn 50 objects”

Không. Nhiều JSON Schema validators chạy sau parser; cần body/parser limits trước.

### “Unknown keys bị ignore cũng giống reject”

Không. Client có thể tưởng đã ghi một field, hoặc code khác forward raw object. Hãy chọn policy tường minh và test.

### “JSON Patch path hợp lệ thì thao tác được phép”

Không. JSON Pointer/patch paths phải được allowlist theo action/role, và referenced resource cần authorization.

### “Kiểm tra item đầu tiên đủ cho array”

Không. Mọi phần tử phải theo cùng schema/variant contract, kể cả phần tử cuối.

### “Một regex pattern trong nested schema sẽ không gây tốn CPU”

Không. Backtracking regex và schema recursion có thể tạo ReDoS/validation cost nếu thiếu giới hạn.

### “Schema hợp lệ nghĩa là dữ liệu an toàn cho HTML/SQL/shell”

Không. Dữ liệu vẫn cần prepared statements, output encoding, argv và các phương pháp tách syntax/data tại sink tương ứng.

## 62. Quy trình review codebase

1. **Inventory entrypoints:** HTTP POST/PUT/PATCH, GraphQL input objects, WebSocket JSON, webhooks, queues, imports, cache/DB records.
2. **Inventory data models:** JSON Schema, Pydantic, Zod/Ajv, Jackson DTOs, Jakarta Bean Validation, Go structs, custom validators.
3. **Inventory downstream sinks:** ORM updates, NoSQL filters, SQL, templates, redirects, commands, outbound APIs.
4. **Xác nhận root type**, required/null/missing semantics.
5. **Đi xuống mọi nested object**: có type, required, property allowlist và constraints chưa?
6. **Đi xuống mọi array**: item type/schema, min/max items, null item handling, duplicate policy.
7. **Kiểm tra variant handling**: `oneOf`/`anyOf`/`allOf`, discriminator và un-evaluated properties.
8. **Kiểm tra coercion/defaults**: validator có mutate object không, có sử dụng bản normalized không?
9. **Kiểm tra strict unknown-field policy** ở parser/DTO và mọi nested levels.
10. **Kiểm tra prototype-sensitive keys** khi object merge/dynamic property setters.
11. **Kiểm tra NoSQL operators**: key/operator có đến từ code hay raw JSON?
12. **Kiểm tra mass assignment**: entity update có copy toàn bộ nested request không?
13. **Kiểm tra authorization** cho action, tenant, nested references và field-level permissions.
14. **Kiểm tra request budgets**: raw bytes, decompression, parser depth, tokens, item counts, validation CPU.
15. **Kiểm tra error paths**: không lộ raw nested data, có trần số lỗi/response bytes.
16. **Kiểm tra service boundaries**: gateway/service/worker dùng cùng contract version, duplicate-key semantics.
17. **Thêm tests** cho nested invalid types, extra keys, null/missing, arrays, cross-field invariants.
18. **Thêm auth/side-effect integration tests** với object IDs thuộc tenant khác.
19. **Đảm bảo domain mapping rõ**, không dùng raw body làm DB update.
20. **Review khi nâng runtime/schema library**, thay đổi default coercion/parser limits cần regression tests.

**Đọc một dòng `validate(req.body)` là chưa đủ.** Phải kiểm tra *validate cái gì, ở mức nào, kết quả đã được dùng ra sao và quyền nào đã được xác minh*.

## 63. Checklist triển khai Nested object validation

- [ ] API nhận đúng content type và có byte/decompression limits.
- [ ] JSON parse không bỏ qua giới hạn depth/tokens khi workload cần.
- [ ] Root type/required fields được xác định.
- [ ] Missing, null và empty có semantics rõ.
- [ ] Mọi nested object có allowed properties, required fields, type constraints.
- [ ] Unknown properties bị reject hoặc có chính sách xử lý nhất quán ở **tất cả cấp**.
- [ ] Mọi array có item schema áp dụng cho **từng phần tử**.
- [ ] Arrays có min/max items và aggregate quota khi cần.
- [ ] Strings có length/format/pattern phù hợp; Unicode semantics đã được xét.
- [ ] Numbers có range, integer/coercion policy và precision policy.
- [ ] Optional fields/nullable được khai báo tường minh.
- [ ] `allOf`/`oneOf`/`anyOf`/`unevaluatedProperties` được test đúng dialect/validator.
- [ ] `$ref`/recursive schemas có loader và resource bounds; không tự fetch arbitrary URL.
- [ ] JSON Schema `format` có assertion/plugin nếu nghiệp vụ dựa vào nó.
- [ ] Regex patterns trong validators tránh ReDoS.
- [ ] TypeScript types không bị dùng thay runtime validation.
- [ ] Python Pydantic strict/extra forbid được áp ở từng nested class.
- [ ] Node Ajv không âm thầm coerce/remove keys ngoài contract.
- [ ] Java Jakarta Bean Validation có `@Valid` cho nested DTOs và list elements.
- [ ] Jackson parser limits/body limits áp trước mapping.
- [ ] Go decoder reject unknown fields; required/null được kiểm tra riêng.
- [ ] Parser duplicate-key semantics phù hợp chính sách.
- [ ] Object path/setters/merge không cho prototype pollution.
- [ ] User-supplied JSON không được dùng trực tiếp làm NoSQL filter/operators.
- [ ] Raw request không được spread/deep-merge vào domain entity có quyền.
- [ ] Create/update/PATCH có schemas và field permissions riêng.
- [ ] JSON Patch paths/operations được allowlist nếu có hỗ trợ.
- [ ] DTO → domain command mapping chỉ lấy known fields.
- [ ] Tenant/user/owner lấy từ authentication/server, không từ input.
- [ ] Nested IDs được authorize, không chỉ validate format.
- [ ] Prices, status, privileges và server-owned data không được tính từ raw request.
- [ ] Cross-field invariants, uniqueness và business quotas được kiểm tra.
- [ ] Schema validation xảy ra trước DB writes, events, emails và external calls.
- [ ] Validation errors được giới hạn, không lộ raw values/stack trace.
- [ ] Unit tests có positive payload và wrong types/null/missing/extra keys ở nhiều cấp.
- [ ] Unit tests cover phần tử array cuối, không chỉ đầu tiên.
- [ ] Integration tests kiểm tra unauthorized references và **không có side effects**.
- [ ] Property-based tests có giới hạn depth/bytes/cases.
- [ ] Contract tests bảo đảm gateway/worker/backend nhất quán khi đổi schema.
- [ ] Có versioning rõ cho schema và DTO migrations.
- [ ] Metrics theo validation code/path có bounded cardinality và redaction.

## 64. Liên hệ với các nhóm injection khác

Nested object validation không phải một phương pháp chung thay thế toàn bộ injection defense; nó là **ranh giới trước khi dữ liệu được đưa vào các interpreters khác**.

| Nhóm | Nested JSON thường tạo rủi ro ở đâu? | Phòng vệ đúng |
|---|---|---|
| **NoSQL injection** | `filter`/`update` nhận arbitrary nested operators | DSL schema, server-built operator keys |
| **Mass assignment** | Nested request cập nhật entity fields ngoài quyền | Field allowlist + action-level authorization |
| **Prototype pollution** | Deep merge/path setter từ unknown nested keys | Strict keys, safe object handling, library review |
| **SQL injection** | Field string ghép vào query | Parameter binding, identifier allowlist |
| **OS command/argument injection** | Nested options biến thành shell syntax | Fixed executable/argv, option/operand policy |
| **LDAP/XPath injection** | Nested string làm filter/expression source | Context-specific builder/binding |
| **Template injection/SSTI** | Nested text được compile làm template | Trusted template source + data binding |
| **XSS/HTML injection** | Nested display text vào HTML/DOM | Contextual encoding, safe DOM APIs |
| **HTTP/email header injection** | Nested filename/subject vào metadata | Structured header APIs, field grammar |
| **XXE/XML/entity injection** | Nested XML payload/embedded strings | XML parser hardening, no external resolution |
| **Regex ReDoS** | Pattern validation trên nested strings | Simple patterns, bounded input, engine policy |
| **Deserialization DoS** | Deep arrays/objects, long strings | Parser depth/token/byte and CPU quotas |
| **CSV formula injection** | Nested data export thành CSV cells | Formula-safe export policy |
| **Prompt injection** | Nested user content thành hướng dẫn cho agent | Source separation, tool authorization |
| **BOLA/IDOR** | Nested resource IDs ngoài tenant | Per-resource authorization, scoped queries |

Một `shipping.address.city` hợp lệ về schema vẫn có thể cần HTML escaping khi hiển thị. Một `productId` hợp lệ về định dạng vẫn có thể thuộc tenant khác. Một `filter` object hợp lệ về JSON syntax vẫn có thể chứa operator không thuộc API contract.

**Nguyên tắc thống nhất:** dữ liệu chỉ được chọn giá trị **trong phạm vi đã cho phép**, không được tự xác định cú pháp truy vấn, quyền cập nhật hoặc quyền truy cập tài nguyên.

## 65. Tổng kết

**Nested object validation** là kiểm tra toàn bộ JSON tree theo một **hợp đồng được xác định trước**, từ root đến mọi nested object, array item và leaf field. Một API an toàn không chỉ hỏi “JSON có hợp lệ không?”, mà còn phải hỏi:

1. **Shape:** Đúng object/array/scalar types, required/null rules, allowed properties và item constraints ở mọi cấp chưa?
2. **Resources:** Parser/validator có byte/depth/node/size budgets đủ sớm để không bị DoS không?
3. **Semantics:** Cross-field invariants và business constraints có được kiểm tra không?
4. **Permissions:** Mỗi nested resource ID và mỗi field cập nhật có thuộc quyền của caller không?
5. **Sinks:** Sau validation, dữ liệu có được map sang known fields, bind vào SQL/NoSQL, encode cho HTML và giữ khỏi template/command syntax không?
6. **Tests:** Invalid nested input có bị reject trước mọi side effect và đúng behavior trên runtime/framework production không?

Chiến lược thực dụng nhất là **bounded parser → strict nested schema/DTO → normalized known-field mapping → business validation → per-resource authorization → transactional side effects**, kết hợp regression tests cho wrong types, null/missing, unknown keys, arrays, duplicate keys, prototype pollution và nested tenant IDs.

**Dữ liệu JSON lồng nhau an toàn khi mọi ranh giới đều có hợp đồng và kiểm soát quyền rõ ràng; độ sâu của dữ liệu không được biến thành độ sâu mà quyền điều khiển của người gửi có thể len vào hệ thống.**


