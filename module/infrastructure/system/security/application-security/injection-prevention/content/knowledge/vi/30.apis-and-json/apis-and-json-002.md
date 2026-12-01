# Unknown field rejection: từ chối trường JSON ngoài hợp đồng API

Một API nhận JSON thường mô tả request bằng các trường như **itemCode**, **quantity** và **shippingAddress**. Nhưng điều gì xảy ra nếu client gửi thêm **approved**, **tenantId**, **isAdmin** hoặc một trường không hề được mô tả trong hợp đồng? Một số framework im lặng bỏ qua field lạ; một số tự động gán nó vào object; một số khác có thể báo lỗi. Sự khác biệt tưởng nhỏ này ảnh hưởng trực tiếp tới tính nhất quán dữ liệu, khả năng phát hiện request sai và đôi khi cả ranh giới bảo mật.

**Unknown field rejection** là chính sách **từ chối request khi JSON chứa property không được schema của chính endpoint và phiên bản API cho phép**. Đây là một dạng **positive validation/allowlist cho cấu trúc**: client được phép gửi đúng những trường đã công bố, không phải mọi trường mà ứng dụng hoặc ORM có khả năng xử lý.

Bài thuộc chương **API và JSON** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Chủ đề góp phần phòng injection bằng cách giữ dữ liệu không tin cậy trong một cấu trúc được mô tả trước, thay vì cho nó mở rộng đối tượng, override metadata hoặc kích hoạt code path không dự kiến. Tuy nhiên, **reject unknown fields không thay thế authorization, SQL parameterization, NoSQL filter validation, output encoding hoặc các phòng vệ riêng theo sink**.

> **Nguyên tắc:** Xác định input contract từ phía server; reject unknown properties ở **mọi object thuộc contract**, không chỉ cấp root; không merge raw JSON vào entity/config/query; phân biệt property không được phép với property được phép nhưng giá trị sai; và bảo đảm parser, validator, deserializer, business logic cùng nhìn thấy **một biểu diễn dữ liệu nhất quán**.

Các payload minh họa trong bài chỉ là JSON fixture an toàn dùng cho unit/integration tests. Không cần gửi request tới dịch vụ ngoài phạm vi được cấp phép.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa chính xác **known field**, **unknown field**, **required field**, **optional field**, **nullable field**, **read-only field** và **extension field**.
- Phân biệt chính sách **reject**, **ignore**, **strip** và **store extras** với trường chưa khai báo.
- Giải thích vì sao unknown field rejection giúp phát hiện typo, schema drift và hạn chế bề mặt mass assignment.
- Thiết kế schema đóng cho object lồng nhau, arrays và request cập nhật một phần.
- Dùng JSON Schema **additionalProperties: false**, **properties**, **patternProperties** và hiểu **unevaluatedProperties** với các tổ hợp schema.
- Áp dụng strict parsing với Node.js/Ajv, TypeScript/Zod, Python/Pydantic, Java/Jackson và .NET/System.Text.Json.
- Nhận diện **duplicate JSON keys**, khác biệt case/Unicode, parser differential và nguy cơ prototype pollution từ object merge.
- Không coi validation schema là cách cấp quyền sửa những trường nhạy cảm như **role**, **owner**, **tenant**, **approved** hoặc **price**.
- Thiết kế response lỗi có mã ổn định, vị trí field an toàn và không phản chiếu payload nguy hiểm.
- Quản lý tương thích phiên bản API khi thêm hoặc ngừng sử dụng field.
- Kiểm thử request root/nested/array, optional/null, duplicate, media type, policy rollout và downstream injection.

## 2. Unknown field là gì?

Giả sử endpoint:

~~~text
POST /v1/orders
Content-Type: application/json
~~~

chỉ nhận:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2
}
~~~

Contract gồm:

| Property | Kiểu | Bắt buộc | Ràng buộc |
| --- | --- | --- | --- |
| **itemCode** | string | Có | 1–32 ký tự, theo grammar item code |
| **quantity** | integer | Có | 1–100 |
| **note** | string | Không | Tối đa 300 ký tự |

Với contract này:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "approved": true
}
~~~

thì **approved** là **unknown field**: chưa được định nghĩa như một property được phép trong request này. Endpoint nên **reject** payload nếu chính sách là strict.

### 2.1. Unknown khác invalid value

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": "two"
}
~~~

Ở đây **quantity** là **known field**, nhưng có **giá trị sai kiểu**. Lý do phù hợp có thể là **field_type_invalid**, không phải **unknown_field**.

~~~json
{
  "itemCode": "BOOK-42"
}
~~~

Ở đây **quantity** là **missing required field**, không phải unknown.

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "note": null
}
~~~

**note** vẫn là known field, nhưng **null** có được chấp nhận hay không là quyết định **nullability**, không phải unknown field rejection. Nếu contract yêu cầu string khi field hiện diện, **null** phải bị reject.

### 2.2. Known field không mặc nhiên được phép sửa

Một database table có thể có các cột:

~~~text
orderId
itemCode
quantity
unitPrice
createdBy
tenantId
approved
paymentStatus
~~~

Nhưng **input contract của POST /orders** chỉ có itemCode, quantity, note. Các fields còn lại **không được phép client gán**, dù chúng “tồn tại” trong database entity.

Định nghĩa **known** phải phụ thuộc **endpoint + operation + version + quyền liên quan**, không phụ thuộc danh sách properties của ORM/entity hoặc serializer chung.

### 2.3. Bốn chính sách cho field ngoài schema

| Chính sách | Hành vi | Hệ quả |
| --- | --- | --- |
| **Reject** | Từ chối request | Phát hiện typo, schema drift, field không được phép |
| **Ignore** | Tiếp tục, lặng lẽ không dùng field | Có thể che lỗi client/giả định sai |
| **Strip** | Xóa field ngoài schema rồi xử lý | Có thể ổn với một số ingestion mềm, nhưng mất tín hiệu lỗi |
| **Store extras** | Giữ field tùy ý trong map/object | Phù hợp extension có kiểm soát, tăng attack surface |

**Reject** thường hợp với API command nhạy cảm, thay đổi dữ liệu hoặc kiểm soát quyền. **Ignore/strip** có thể có chỗ đứng với một số luồng telemetry/ingestion hoặc tương thích legacy, nhưng phải là quyết định được ghi rõ; không nên phụ thuộc default vô tình của thư viện.

## 3. Vì sao reject unknown fields liên quan injection?

Một request có thể đi qua:

~~~mermaid
flowchart TD
    A["Client JSON bytes<br/>untrusted data"] --> B["Body parser<br/>duplicate, size, depth"]
    B --> C["Schema validator<br/>known fields + strict types"]
    C --> D["Input DTO<br/>only allowed properties"]
    D --> E["Authorization + domain validation"]
    E --> F["Business command<br/>trusted fields composed by server"]
    F --> G["DB / queue / templates / logs"]
    X["Unknown keys, nested extras,<br/>type confusion, prototype keys"] -.-> C
    Y["Raw body merge / spread<br/>không kiểm soát"] -.-> E
    Z["Parameterization / encoding<br/>theo từng sink"] -.-> G
~~~

Vấn đề xuất hiện khi ứng dụng để một property từ request **vượt ranh giới dữ liệu và trở thành quyền điều khiển**:

- Property **role** được gán lên user entity;
- Property **tenantId** ghi đè authenticated tenant;
- Property **approved** bật một trạng thái chỉ workflow nội bộ được đặt;
- Một key tùy ý được dùng làm field của query NoSQL;
- Object nhận các key đặc biệt rồi được deep-merge vào cấu hình;
- Một key được dùng làm tên cột, tên log field, tên file hoặc template variable.

Unknown field rejection **giảm khả năng nhận những cấu trúc ngoài hợp đồng**, nhưng không sửa được bug khi một **known field** bị dùng sai ngữ cảnh. Ví dụ **itemCode** vẫn phải được dùng bằng SQL parameters và kiểm tra quyền truy cập.

### 3.1. Mass assignment/overposting

Một anti-pattern:

~~~javascript
// KHÔNG AN TOÀN: dùng raw request object làm dữ liệu ghi DB.
await orderRepository.create(req.body);
~~~

Nếu entity/ORM có các fields đặc quyền, code có thể vô tình chấp nhận giá trị ngoài API contract.

Hướng đúng:

~~~javascript
// request đã được validate thành DTO của endpoint.
const command = {
  itemCode: validated.itemCode,
  quantity: validated.quantity,
  note: validated.note ?? null,
  tenantId: authContext.tenantId,
  createdBy: authContext.principalId,
  approved: false
};

await orderService.create(command);
~~~

Ở đây **tenantId**, **createdBy**, **approved** do server quyết định. Không merge **req.body** hoặc **validated** vào root entity nếu input DTO còn mang các key không mong muốn.

### 3.2. Prototype pollution không giống mass assignment

Trong JavaScript, **JSON.parse** có thể tạo một own property mang tên **__proto__** như dữ liệu bình thường. Bản thân việc parse chuỗi JSON này **không đồng nghĩa prototype đã bị thay đổi**.

Rủi ro xuất hiện khi code sau đó dùng **unsafe deep merge**, setter hoặc thư viện có hành vi xử lý những tên như **__proto__**, **constructor**, **prototype** làm ảnh hưởng prototype chain hoặc logic cấu hình.

Một fixture:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "__proto__": {
    "isAdmin": true
  }
}
~~~

Nếu API chỉ cho itemCode, quantity, note, property **__proto__** phải bị reject theo allowlist. Tuy nhiên **strict schema chỉ là một lớp**, không phải bảo đảm rằng một hàm merge ở nơi khác sẽ an toàn. Tránh merge raw objects; dùng object creation từ fields đã biết và thư viện đã vá.

### 3.3. Parser differential

Nếu validator và business consumer có cách hiểu JSON khác nhau, có thể xảy ra:

~~~text
Raw JSON
  -> parser A / validator thấy quantity=2
  -> parser B / business dùng quantity=999
~~~

Một nguồn gây khác biệt là **duplicate keys**; nguồn khác gồm case sensitivity, unicode normalization, coercion và cách xử lý unknown fields.

Giải pháp là parse **một lần** bằng một parser đã cấu hình rõ, validate trên chính representation sẽ được dùng và tránh chuyển raw JSON cho một consumer thứ hai với policy khác.

## 4. Đóng schema bằng JSON Schema

JSON Schema là cách phổ biến để mô tả cấu trúc JSON. Ví dụ dưới dùng dialect **2020-12** cho endpoint tạo order:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/create-order-v1.json",
  "title": "CreateOrderRequest",
  "type": "object",
  "properties": {
    "itemCode": {
      "type": "string",
      "pattern": "^[A-Z0-9_-]{1,32}$"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "note": {
      "type": "string",
      "maxLength": 300
    }
  },
  "required": ["itemCode", "quantity"],
  "additionalProperties": false
}
~~~

**$id** trong ví dụ dùng domain **example.invalid** như một định danh minh họa; ứng dụng nên đóng gói schema đáng tin thay vì tự tải schema URL từ request.

### 4.1. additionalProperties: false thực hiện gì?

Trong object có **properties** và **patternProperties** được mô tả, **additionalProperties: false** cấm những property names không được các keyword cùng phạm vi nhận diện.

Với schema mẫu, request:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "approved": true
}
~~~

bị reject vì **approved** không có trong tập properties của schema.

Lưu ý: **additionalProperties** áp dụng cho **object schema chứa nó**. Nó **không tự lan xuống mọi object lồng nhau**.

### 4.2. Required khác additionalProperties

- **required:** chỉ định field phải **hiện diện**;
- **properties:** chỉ định rules cho field được mô tả;
- **additionalProperties: false:** chặn field **ngoài tập mô tả**;
- **type:** kiểm tra JSON type;
- **minimum/maximum/pattern/maxLength:** kiểm tra miền giá trị.

Một API cần đồng thời các rules. Chỉ có **additionalProperties: false** không bắt quantity phải tồn tại. Chỉ có **required** không ngăn approved xuất hiện.

### 4.3. Strictness ở nested objects

Contract mở rộng:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
~~~

Schema nested object cần khai báo **additionalProperties: false** riêng:

~~~json
{
  "type": "object",
  "properties": {
    "itemCode": { "type": "string" },
    "quantity": { "type": "integer" },
    "shippingAddress": {
      "type": "object",
      "properties": {
        "city": { "type": "string", "maxLength": 100 },
        "postalCode": {
          "type": "string",
          "maxLength": 20
        }
      },
      "required": ["city", "postalCode"],
      "additionalProperties": false
    }
  },
  "required": ["itemCode", "quantity"],
  "additionalProperties": false
}
~~~

Một request thêm **shippingAddress.adminZone** phải bị reject. Nếu nested schema quên keyword strict, root validator có thể vẫn coi **shippingAddress** là known field rồi cho qua các nested keys lạ.

### 4.4. Arrays có object elements

~~~json
{
  "lines": [
    {"itemCode": "BOOK-42", "quantity": 2},
    {"itemCode": "PEN-01", "quantity": 3, "approved": true}
  ]
}
~~~

Nếu **lines.items** là object schema, nó cũng cần additionalProperties false:

~~~json
{
  "type": "object",
  "properties": {
    "lines": {
      "type": "array",
      "minItems": 1,
      "maxItems": 100,
      "items": {
        "type": "object",
        "properties": {
          "itemCode": {
            "type": "string",
            "maxLength": 32
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          }
        },
        "required": ["itemCode", "quantity"],
        "additionalProperties": false
      }
    }
  },
  "required": ["lines"],
  "additionalProperties": false
}
~~~

Một schema **chỉ strict ở root** không bảo vệ items trong arrays.

### 4.5. Từ chối unknown properties trong map động

Không phải mọi object đều có tên key cố định. Ví dụ API cho phép **labels** từ một tập tên hữu hạn:

~~~json
{
  "labels": {
    "region": "central",
    "source": "partner"
  }
}
~~~

Có thể mô tả:

~~~json
{
  "type": "object",
  "properties": {
    "labels": {
      "type": "object",
      "properties": {
        "region": {"type": "string", "maxLength": 30},
        "source": {"type": "string", "maxLength": 30}
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
~~~

Nếu nghiệp vụ thực sự cần keys động, dùng **patternProperties** với một grammar/limit và cấm những keys ngoài grammar. Đừng để arbitrary key đi thẳng thành tên property của server configuration hoặc query DSL.

### 4.6. patternProperties là regex theo tên key, không cấp quyền tự động

Ví dụ:

~~~json
{
  "type": "object",
  "patternProperties": {
    "^x_[a-z0-9_]{1,20}$": {
      "type": "string",
      "maxLength": 80
    }
  },
  "additionalProperties": false,
  "maxProperties": 10
}
~~~

Lúc này các key như **x_region** hoặc **x_source** có thể được nhận, nhưng **approved** bị reject. **patternProperties** dùng regular expressions; không có dấu ^ và $ có thể match một phần tên key, nên hãy anchor grammar khi muốn match toàn bộ.

Đây là một **extension bag** có kiểm soát, không phải cho phép client sửa arbitrary server attributes. Những extension keys vẫn là dữ liệu, không được dùng làm class/property path/SQL column name tùy ý.

### 4.7. additionalProperties và allOf/oneOf/anyOf

Một cạm bẫy: **additionalProperties: false** không tự hiểu rằng property được khai báo ở một schema **khác trong allOf** là “known” trong phạm vi của nó.

Ví dụ concept:

~~~json
{
  "allOf": [
    {
      "type": "object",
      "properties": {
        "itemCode": {"type": "string"}
      }
    },
    {
      "type": "object",
      "properties": {
        "quantity": {"type": "integer"}
      }
    }
  ],
  "additionalProperties": false
}
~~~

Keyword **additionalProperties** ở root không “đọc” property declarations bên trong hai subschemas giống trực giác một số người. Mẫu này có thể reject ngay cả các properties hợp lệ vì root không khai báo chúng cùng phạm vi.

Với **JSON Schema 2019-09/2020-12**, keyword **unevaluatedProperties: false** có thể giúp đóng object sau khi các branches hợp lệ đã đánh giá properties, nhưng cần hiểu semantics và kiểm tra validator có hỗ trợ đúng dialect.

Ví dụ nguyên lý:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "allOf": [
    {
      "type": "object",
      "properties": {
        "itemCode": {"type": "string"}
      },
      "required": ["itemCode"]
    },
    {
      "type": "object",
      "properties": {
        "quantity": {"type": "integer"}
      },
      "required": ["quantity"]
    }
  ],
  "unevaluatedProperties": false
}
~~~

Không copy máy móc **unevaluatedProperties** vào validator dùng draft cũ. Test chính xác các cases ở nhiều branches của **oneOf**/**anyOf** và xem field nào thực sự được đánh giá.

### 4.8. JSON Schema không phải authorization schema

Một JSON property có thể **được mô tả** nhưng không có nghĩa người gọi hiện tại có quyền sửa nó. Ví dụ:

- Customer được sửa **displayName**, không sửa **role**.
- Partner được tạo order, nhưng không được đặt **approved**.
- Operator được thay **status** của ticket trong một số transition.
- Billing worker được đặt **paid**, không phải web client.

Có thể tạo schema theo **operation/role** nếu hệ thống cần, nhưng quyền cuối cùng phải được kiểm tra bằng **authorization/business policy**. Schema chỉ ràng buộc hình dạng request.

## 5. Node.js: Ajv và JSON Schema theo hướng không biến đổi đầu vào

**Ajv** là một JSON Schema validator phổ biến trong Node.js. Với một API strict, nên cấu hình để **kiểm tra và từ chối**, không tự xóa hoặc ép kiểu input trong quá trình validation nếu contract không dự kiến.

Mẫu dùng API **Ajv 8 với dialect 2020-12**. Dependency và API import cần pin/test theo phiên bản triển khai.

~~~javascript
import Ajv2020 from "ajv/dist/2020.js";

const createOrderSchema = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  type: "object",
  properties: {
    itemCode: {
      type: "string",
      pattern: "^[A-Z0-9_-]{1,32}$"
    },
    quantity: {
      type: "integer",
      minimum: 1,
      maximum: 100
    },
    note: {
      type: "string",
      maxLength: 300
    },
    shippingAddress: {
      type: "object",
      properties: {
        city: { type: "string", minLength: 1, maxLength: 100 },
        postalCode: { type: "string", maxLength: 20 }
      },
      required: ["city", "postalCode"],
      additionalProperties: false
    }
  },
  required: ["itemCode", "quantity"],
  additionalProperties: false
};

const ajv = new Ajv2020({
  strict: true,
  allErrors: true,
  removeAdditional: false,
  coerceTypes: false,
  useDefaults: false
});

const validateCreateOrder = ajv.compile(createOrderSchema);

export function validateCreateOrderBody(parsedJson) {
  const valid = validateCreateOrder(parsedJson);

  if (!valid) {
    return {
      ok: false,
      errorCode: "request_schema_invalid"
    };
  }

  // validated data có contract được kiểm soát.
  return { ok: true, value: parsedJson };
}
~~~

### 5.1. Các tùy chọn quan trọng

| Tùy chọn | Cách dùng trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| **strict: true** | Bật | Kiểm tra lỗi/cấu hình schema không rõ ràng khi compile |
| **allErrors: true** | Bật | Thu thập nhiều validation errors; cần giới hạn phản hồi/log |
| **removeAdditional: false** | Tắt xóa | Không âm thầm strip unknown fields |
| **coerceTypes: false** | Tắt ép kiểu | String **"2"** không tự thành integer 2 |
| **useDefaults: false** | Tắt auto defaults | Không tự gán dữ liệu vào request khi validate |

**strict: true** của Ajv là cơ chế kiểm tra **schema/configuration**, không đồng nghĩa mọi JSON object tự có **additionalProperties: false**. Cần khai báo closure ở từng object hoặc dùng chiến lược schema generation rõ ràng.

### 5.2. Reject thay vì silently strip

Một cấu hình như:

~~~javascript
const ajv = new Ajv2020({
  removeAdditional: true
});
~~~

có thể làm ứng dụng **xóa các unknown fields** trong quá trình validation, tùy schema/options. Nếu mục tiêu học là **unknown field rejection**, đây không phải behavior mong muốn: request với **approved** có thể bị biến đổi thành request khác trước khi business logic nhìn thấy nó.

Với API có lịch sử tương thích cần strip, hãy gọi đó là chính sách **strip** và test riêng. Không gắn nhãn nó là reject.

### 5.3. Ví dụ tạo command sau validation

~~~javascript
function toCreateOrderCommand(validated, auth) {
  return {
    itemCode: validated.itemCode,
    quantity: validated.quantity,
    note: validated.note ?? null,
    tenantId: auth.tenantId,
    createdBy: auth.principalId,
    approved: false
  };
}

function handleCreateOrder(parsedJson, authContext) {
  const result = validateCreateOrderBody(parsedJson);

  if (!result.ok) {
    return {
      status: 422,
      body: {
        code: "request_schema_invalid",
        message: "Request does not match this endpoint schema"
      }
    };
  }

  // Cần authorization thật trước khi gọi service/DB.
  if (!authContext.permissions.includes("order.create")) {
    return {
      status: 403,
      body: { code: "permission_denied" }
    };
  }

  const command = toCreateOrderCommand(
    result.value,
    authContext
  );

  // return orderService.create(command);
  return { status: 201, command };
}
~~~

Đây là ví dụ về **boundary mapping**, không phải một HTTP handler production hoàn chỉnh. Authentication, schema compilation lifecycle, request byte limit, duplicate key detection, DB transactions, API response format và error logging cần được triển khai ở các lớp tương ứng.

### 5.4. Không để client chọn validator hoặc schema URL

Không làm:

~~~javascript
// KHÔNG NÊN: raw client input quyết định schema resource.
const schema = await fetch(req.body.schemaUrl);
const validate = ajv.compile(schema);
~~~

Một client-controlled URL có thể mở bề mặt SSRF và schema execution/compilation workload không giới hạn. Validator/schema phải do server sở hữu và được pin theo API version, hoặc được lấy từ một allowlist đã được kiểm soát với những giới hạn riêng.

### 5.5. Không tin allErrors vô hạn

Nếu request có một object chứa hàng nghìn fields lạ và **allErrors: true**, validator có thể sinh rất nhiều lỗi. Áp:

- Max request bytes;
- Max object keys/array items/depth;
- Giới hạn số lỗi trả về;
- Bounded log event;
- Rate/concurrency limits.

**allErrors** tốt cho developer experience trong một số API, nhưng không nên biến rejected payload thành công cụ khuếch đại CPU/response/log.

## 6. TypeScript/Zod: strict object ở mọi cấp

**Zod** cho phép định nghĩa schema cùng kiểu TypeScript inference. Tùy phiên bản, các API tạo object có thể mặc định **strip unknown fields**; vì vậy, để yêu cầu reject, phải dùng strict mode tường minh.

Mẫu dưới dùng cú pháp **Zod 4** với **z.strictObject**:

~~~typescript
import * as z from "zod";

const ShippingAddress = z.strictObject({
  city: z.string().min(1).max(100),
  postalCode: z.string().max(20)
});

const CreateOrderRequest = z.strictObject({
  itemCode: z.string().regex(/^[A-Z0-9_-]{1,32}$/),
  quantity: z.number().int().min(1).max(100),
  note: z.string().max(300).optional(),
  shippingAddress: ShippingAddress.optional()
});

type CreateOrderRequestDto =
  z.infer<typeof CreateOrderRequest>;

export function parseCreateOrder(input: unknown) {
  const result = CreateOrderRequest.safeParse(input);

  if (!result.success) {
    return {
      ok: false as const,
      reasonCode: "request_schema_invalid"
    };
  }

  return {
    ok: true as const,
    dto: result.data
  };
}
~~~

### 6.1. Strict root và strict nested

Đoạn trên định nghĩa **strictObject** cho cả request root và shippingAddress. Nếu chỉ root strict, nested object có thể được xử lý theo policy khác (ví dụ stripping) tùy schema.

Test:

~~~typescript
const extraAtRoot = {
  itemCode: "BOOK-42",
  quantity: 2,
  approved: true
};

const extraNested = {
  itemCode: "BOOK-42",
  quantity: 2,
  shippingAddress: {
    city: "Da Nang",
    postalCode: "550000",
    approved: true
  }
};

console.assert(
  CreateOrderRequest.safeParse(extraAtRoot).success === false
);
console.assert(
  CreateOrderRequest.safeParse(extraNested).success === false
);
~~~

### 6.2. Không tin TypeScript static type tại runtime

TypeScript:

~~~typescript
type CreateOrderRequestDto = {
  itemCode: string;
  quantity: number;
};
~~~

chỉ giúp kiểm tra code **trong quá trình biên dịch**. Dữ liệu đến từ HTTP, queue, file hoặc JSON.parse là dữ liệu runtime, không bị runtime tự kiểm tra theo TypeScript type.

Một cast như:

~~~typescript
// KHÔNG AN TOÀN: cast không thực hiện runtime validation.
const dto = rawBody as CreateOrderRequestDto;
~~~

không reject unknown fields. Cần **safeParse/parse hoặc validator runtime** ở ingress.

### 6.3. parse output và raw input

Nếu schema có transforms/defaults/coercions, **result.data** có thể khác raw input. Business logic phải dùng **validated result.data**, không xác thực một object rồi lại dùng **rawBody**.

Với strict schema ở ví dụ, data không bị biến đổi theo chính sách mặc định của các fields đã khai báo. Nhưng nếu bạn thêm **transform** hoặc **coerce**, cần review semantics và kiểm thử riêng.

### 6.4. Khi có schema mở theo phiên bản

Đừng thay strictObject thành loose object chỉ để một client cũ hoạt động. Thay vào đó:

- Có versioned route/schema;
- Có explicit extension field (khi cần);
- Có migration plan;
- Có chỉ số unknown fields để quyết định rollout;
- Có test backward/forward compatibility.

## 7. Duplicate JSON keys: thứ không thể phát hiện sau JSON.parse thông thường

Theo JSON syntax, một object có thể được viết dưới dạng text với **cùng một member name xuất hiện nhiều lần**; tiêu chuẩn JSON kỳ vọng tên thành viên trong object là duy nhất để behavior giữa các implementation có thể tương tác nhất quán. Các parser có thể xử lý duplicate khác nhau.

Ví dụ fixture:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "quantity": 999
}
~~~

Một số parser giữ **last value**, một số giữ **first value**, một số báo lỗi hoặc expose duplicates. Sau khi một parser đã tạo object và làm mất thông tin duplicate, **schema validator nhận object đó không thể khôi phục rằng raw JSON từng có hai quantity keys**.

### 7.1. Đây là vấn đề parser, không chỉ unknown field

Cả hai **quantity** đều là known field. **additionalProperties: false** không tự reject duplicate property names. Nếu một lớp validation thấy quantity=2, nhưng một consumer khác thấy quantity=999, kết quả có thể lệch.

### 7.2. Chính sách đề xuất

Với API command quan trọng:

- **Reject duplicate member names ở JSON parsing boundary** nếu runtime hỗ trợ;
- Không parse lại raw body bằng một JSON parser có behavior khác;
- Không để gateway và app diễn giải duplicate không nhất quán nếu chúng dùng JSON để ra quyết định quyền;
- Có test raw JSON duplicate keys, không chỉ test JS object đã parse;
- Định nghĩa chính xác duplicate theo **decoded Unicode string member name**, không chỉ raw escaped bytes;
- Không nhầm duplicate keys với hai object khác nhau trong một array.

**JSON.parse của JavaScript không cung cấp một chế độ bật reject duplicate keys tiêu chuẩn.** Nếu cần guarantee này, dùng một parser hỗ trợ kiểm tra duplicate trong lúc parse, hoặc một cơ chế streaming/lexical validation đã được kiểm chứng **trước khi dữ liệu bị rút về JS object**. Không cố phát hiện duplicates bằng cách quét regex raw JSON.

### 7.3. Cùng tên sau escaping

Hai JSON keys có thể trông khác ở raw bytes:

~~~json
{
  "role": "viewer",
  "\u0072ole": "admin"
}
~~~

Sau khi JSON escape được giải mã, cả hai là cùng string member name **role**. Một duplicate-aware parser đúng semantics cần xử lý trường hợp này.

Không regex-search raw bytes **"role"** rồi kết luận không có duplicates; parser phải hiểu JSON escaping.

## 8. Case, Unicode và field-name canonicalization

JSON object member names là strings; khi so sánh bằng exact string equality, **role**, **Role** và **ROLE** là ba tên khác nhau. Các framework có thể cấu hình case-insensitive binding hoặc naming policies.

### 8.1. Case-insensitive mapper tạo ambiguity nếu contract không rõ

Giả sử API khai báo:

~~~json
{
  "displayName": "Alice"
}
~~~

Client gửi:

~~~json
{
  "displayName": "Alice",
  "DisplayName": "Bob"
}
~~~

Nếu validation dùng case-sensitive schema nhưng mapper bind case-insensitive, một field ngoài schema có thể ảnh hưởng field hợp lệ.

Để tránh parser/mapper differential:

- Dùng một quy tắc tên field nhất quán;
- Nếu API case-sensitive, reject **DisplayName** như unknown;
- Không map lại sang DTO bằng một binder case-insensitive ngoài policy;
- Nếu có legacy case-insensitive contract, detect collisions sau canonicalization và reject ambiguous values;
- Test cùng key với các biến thể chữ hoa/thường.

### 8.2. Unicode normalization

Tên property cũng là Unicode strings. JSON không bắt buộc các property names phải được Unicode-normalize. Nếu một service normalize field names trước binding nhưng validator không làm như vậy, các tên tương đương sau normalization có thể gây khác biệt.

Hướng an toàn cho một API có tên fields ASCII cố định:

- Chỉ cho chính xác các tên được khai báo trong schema;
- Không tự normalize unknown field name thành known field;
- Nếu có bước canonicalization, thực hiện ở một boundary duy nhất trước validation và reject collisions;
- Không để unknown field name trở thành arbitrary DB column name hoặc object property path;
- Không nhầm việc normalize **field name** với chuẩn hóa **field value**.

### 8.3. Unknown field name trong error messages

Một tên property có thể chứa newline, control characters hoặc chuỗi HTML-like. Không nên ghép raw key vào log text:

~~~javascript
// KHÔNG NÊN với untrusted property name:
logger.warn("Rejected unknown field: " + unknownName);
~~~

Nên ghi:

~~~json
{
  "eventType": "api.input.rejected",
  "reasonCode": "unknown_field",
  "routeId": "orders.create",
  "fieldCategory": "not_in_schema",
  "unknownFieldCount": 1
}
~~~

Nếu thật sự cần trả đường dẫn field cho client, hãy dùng một **bounded, JSON-escaped representation** trong response đúng content-type; không diễn giải thành HTML, không thêm vào header và không dùng làm log field name. Với privacy-sensitive endpoints, có thể chỉ trả reason code mà không liệt kê key.

## 9. Validation order: chặn dữ liệu nguy hiểm trước side effects

Một request nên đi theo một đường pipeline rõ:

~~~mermaid
flowchart LR
    A["HTTP input bytes"] --> B["Size/content-type limit"]
    B --> C["JSON parser<br/>duplicate policy"]
    C --> D["Strict schema<br/>unknown + types"]
    D --> E["Input DTO"]
    E --> F["Authentication/<br/>authorization"]
    F --> G["Business validation"]
    G --> H["Server command<br/>explicit mapping"]
    H --> I["DB/queue"]
    I --> J["Output encoding"]
    X["Reject + audit reason code<br/>without raw payload"] -.-> D
~~~

**Thứ tự thực tế của authentication và parsing** tùy kiến trúc: gateway có thể xác thực trước body parsing, và một số endpoints xử lý auth trước khi parse dữ liệu. Bất biến quan trọng là **không thực hiện mutation hoặc side effects có quyền trước khi input contract, authentication và authorization phù hợp đều PASS**.

### 9.1. Content-Type và body shape

Nếu API nhận JSON, xác định content types được hỗ trợ, ví dụ **application/json** hoặc một vendor media type được công bố. Đừng mặc định:

- Form-urlencoded body là JSON;
- Text/plain chứa JSON cũng được chấp nhận;
- Một JSON array được phép ở endpoint yêu cầu object;
- Root **null** hoặc primitive là object hợp lệ;
- Body parser chấp nhận comments/trailing commas ngoài contract.

Cần kiểm tra root type **object**, không chỉ gọi JSON.parse rồi sử dụng.

### 9.2. Giới hạn tài nguyên trước strict schema

Một payload có hàng chục nghìn unknown fields có thể làm parser và validator tốn CPU, RAM, response/log bytes. Áp:

- Request byte budget;
- JSON depth/object-key/array-item limits nếu cần;
- Parse/validation CPU/time budgets;
- Max validation errors;
- Bounded audit logs;
- Rate/concurrency limits;
- Không phản chiếu raw request body trong response lỗi.

### 9.3. Không validate raw rồi dùng một representation khác

Anti-pattern:

~~~javascript
const valid = validateCreateOrderBody(req.body);

// Sau đó lại dùng req.rawBody đã parse bằng công cụ khác.
if (valid.ok) {
  await orderRepository.create(
    anotherParser(req.rawBody)
  );
}
~~~

Nếu hai parsers không đồng ý về duplicates, case hoặc numeric handling, security decision dựa trên dữ liệu khác với dữ liệu được dùng. **Validate và consume cùng một DTO đã được tạo có kiểm soát**.

### 9.4. Unknown field rejection không được thay authorization

Ngay cả request hoàn toàn chỉ có known fields vẫn có thể không được phép. Ví dụ một **UpdateUserRequest** với **displayName** hợp lệ nhưng caller cố sửa user của tenant khác. Schema hợp lệ không tự cấp quyền.

Cần kiểm tra authenticated actor, tenant scope, resource ownership và per-field permissions tùy nghiệp vụ.

## 10. Python/Pydantic v2: extra="forbid" và kiểu dữ liệu nghiêm ngặt

Trong Python, một cách phổ biến để dựng input DTO là **Pydantic**. Ở Pydantic v2, tùy chọn **ConfigDict(extra="forbid")** yêu cầu reject extra fields. Phải áp nó vào các model lồng nhau, không chỉ model root.

~~~python
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    ValidationError,
)

class ShippingAddress(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: StrictStr = Field(min_length=1, max_length=100)
    postalCode: StrictStr = Field(max_length=20)

class CreateOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    itemCode: StrictStr = Field(
        pattern=r"^[A-Z0-9_-]{1,32}$"
    )
    quantity: StrictInt = Field(ge=1, le=100)
    note: StrictStr = Field(default="", max_length=300)
    shippingAddress: ShippingAddress | None = None

def validate_create_order(parsed_json: object):
    try:
        return CreateOrderRequest.model_validate(parsed_json)
    except ValidationError:
        # Không phản chiếu raw error input hoặc toàn bộ JSON body.
        return None
~~~

### 10.1. Tại sao phải đặt extra="forbid" ở nested model?

Nếu chỉ root model strict còn **ShippingAddress** cho phép extras, payload:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000",
    "approved": true
  }
}
~~~

có thể được xử lý bằng policy khác ở nested object. **Root biết shippingAddress là known field**, nhưng cần validate cấu trúc con.

### 10.2. StrictInt tránh một số ép kiểu ngoài ý muốn

Python có một số tương tác giữa **bool** và **int** vì bool là subclass của int. Nếu contract thực sự cần JSON integer, **StrictInt** giúp giảm nguy cơ nhận bool hoặc string số như integer theo coercion mode không chặt.

~~~python
assert validate_create_order({
    "itemCode": "BOOK-42",
    "quantity": "2"
}) is None

assert validate_create_order({
    "itemCode": "BOOK-42",
    "quantity": True
}) is None
~~~

Chọn **strict type** còn giúp validator và service hiểu cùng một giá trị. Nếu nghiệp vụ có lý do nhận numeric string từ client legacy, điều đó nên là conversion có kiểm soát và được công bố riêng, không tự động xảy ra không nhận biết.

### 10.3. Nullability cần rõ

Trong ví dụ Python, **shippingAddress: ShippingAddress | None = None** cho phép cả missing lẫn explicit **null**. Điều này **khác** JSON Schema mục 4 nếu mục 4 chỉ cho object khi field xuất hiện.

Muốn giữ contract không cho explicit null, cần thêm validation phân biệt field **có mặt** với field **không có mặt**, hoặc định nghĩa một model/policy khác. Tính nhất quán giữa docs, schema và runtime validator phải được kiểm thử.

Cũng vậy, **note** ở mẫu Pydantic có default empty string khi missing. Điều này là quyết định của ứng dụng; không được ngầm coi một field default là dữ liệu client thực sự cung cấp.

### 10.4. Duplicate keys phải kiểm tra trước Pydantic

Nếu code:

~~~python
import json

raw = b'{"itemCode":"BOOK-42","quantity":2,"quantity":999}'
parsed = json.loads(raw)
~~~

thì duplicate member names có thể đã bị mất thông tin trước khi gọi **model_validate**. Một hướng kiểm tra ở bước parsing bằng Python stdlib:

~~~python
import json

def reject_duplicate_pairs(pairs):
    result = {}

    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON member name")
        result[key] = value

    return result

def reject_nonstandard_number(token):
    raise ValueError("Non-standard JSON number")

def parse_json_strict(raw: bytes, max_bytes: int = 16384):
    if not isinstance(raw, bytes):
        raise ValueError("Expected byte input")

    if len(raw) == 0 or len(raw) > max_bytes:
        raise ValueError("Invalid request size")

    parsed = json.loads(
        raw,
        object_pairs_hook=reject_duplicate_pairs,
        parse_constant=reject_nonstandard_number,
    )

    if not isinstance(parsed, dict):
        raise ValueError("Root JSON object required")

    return parsed

request_dict = parse_json_strict(
    b'{"itemCode":"BOOK-42","quantity":2}'
)

dto = CreateOrderRequest.model_validate(request_dict)
~~~

**object_pairs_hook** chạy cho mọi object JSON được parse, nên có thể phát hiện duplicate keys ở cả nested objects. Nó nhận **decoded keys** thay vì raw byte fragments, vì vậy cũng xử lý những cặp trùng nhau sau JSON escaping.

**Lưu ý:** Ví dụ tập trung vào duplicate và size. Python JSON decoder mặc định có những đặc điểm riêng với số, recursion, Unicode và lỗi encoding. Với use case công khai hoặc high-risk, vẫn cần giới hạn depth/key counts/CPU/time và chính sách numeric ranges ở schema, không coi object_pairs_hook là universal JSON firewall.

### 10.5. Không dùng model_dump rồi merge tùy tiện vào entity

Ngay cả một validated DTO có field **note** hoặc **shippingAddress** hợp lệ vẫn không nên được spread trực tiếp vào ORM entity có fields đặc quyền.

~~~python
# KHÔNG NÊN nếu entity có nhiều fields nội bộ:
# entity.__dict__.update(dto.model_dump())

# Đúng hướng: gán tường minh những fields nghiệp vụ cho phép.
entity.item_code = dto.itemCode
entity.quantity = dto.quantity
entity.note = dto.note

# Server context:
entity.tenant_id = auth_context.tenant_id
entity.created_by = auth_context.principal_id
~~~

Chặn unknown fields là tuyến đầu; explicit assignment và authorization là tuyến cuối trước mutation.

## 11. Java/Jackson: reject unknown properties và duplicate keys

Trong Java, **Jackson ObjectMapper** có cấu hình **FAIL_ON_UNKNOWN_PROPERTIES**. Hành vi mặc định có thể khác ở framework wrapper (ví dụ configuration do framework cung cấp), nên **đặt policy tường minh ở mapper được dùng cho request**.

Ví dụ với Jackson 2.x và Java hỗ trợ records:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class StrictJsonOrders {
    public record CreateOrderRequest(
        String itemCode,
        Integer quantity,
        String note
    ) {}

    private final ObjectMapper mapper;

    public StrictJsonOrders() {
        mapper = new ObjectMapper();

        mapper.configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            true
        );

        mapper.configure(
            JsonParser.Feature.STRICT_DUPLICATE_DETECTION,
            true
        );
    }

    public CreateOrderRequest parse(byte[] jsonBytes)
            throws Exception {
        if (jsonBytes == null || jsonBytes.length == 0
                || jsonBytes.length > 16384) {
            throw new IllegalArgumentException(
                "Invalid JSON size"
            );
        }

        CreateOrderRequest dto = mapper.readValue(
            jsonBytes, CreateOrderRequest.class
        );

        if (dto.itemCode() == null ||
            !dto.itemCode().matches("[A-Z0-9_-]{1,32}")) {
            throw new IllegalArgumentException(
                "Invalid itemCode"
            );
        }

        if (dto.quantity() == null ||
            dto.quantity() < 1 ||
            dto.quantity() > 100) {
            throw new IllegalArgumentException(
                "Invalid quantity"
            );
        }

        if (dto.note() != null &&
            dto.note().length() > 300) {
            throw new IllegalArgumentException(
                "Invalid note"
            );
        }

        return dto;
    }
}
~~~

### 11.1. Hai chính sách độc lập

- **FAIL_ON_UNKNOWN_PROPERTIES:** xử lý fields không bind được vào DTO với các điều kiện của Jackson deserialization.
- **STRICT_DUPLICATE_DETECTION:** phát hiện duplicate field names tại parser layer.

**Một trong hai không thay thế cái còn lại.** Một object có quantity lặp lại có thể chỉ gồm known fields nhưng vẫn ambiguous.

### 11.2. Jackson có những cơ chế làm ngoại lệ

Review:

- **@JsonIgnoreProperties(ignoreUnknown=true)** có thể khiến unknown fields được bỏ qua;
- **@JsonAnySetter** có thể thu thập arbitrary unknown fields vào một map, thay vì coi chúng là unknown;
- Mix-ins/custom deserializers có thể đổi mapping semantics;
- Naming strategies và case-insensitive properties có thể đổi cách match names;
- Polymorphic type handling có thể nhận discriminator ngoài business contract;
- Null/default/primitive values có thể làm mất dấu hiệu field bị thiếu;
- Một **Map<String,Object>** có thể chấp nhận mọi key theo cấu trúc của map.

Vì vậy, **FAIL_ON_UNKNOWN_PROPERTIES=true không bảo đảm một DTO có @JsonAnySetter sẽ từ chối mọi field lạ**. Cần kiểm tra annotations, DTO types và behavior thực tế. Nếu dùng Map để giữ metadata mở rộng, hãy có explicit key/value policy.

### 11.3. Không dùng domain entity làm request DTO

~~~java
// KHÔNG NÊN: entity có approved, tenantId, paymentStatus...
// OrderEntity entity = mapper.readValue(body, OrderEntity.class);
~~~

Dùng request DTO riêng, rồi tạo domain command bằng trusted context:

~~~java
public record CreateOrderCommand(
    String itemCode,
    int quantity,
    String tenantId,
    String createdBy
) {}

public CreateOrderCommand toCommand(
    StrictJsonOrders.CreateOrderRequest dto,
    AuthContext auth
) {
    // AuthContext được tạo bởi authentication middleware.
    return new CreateOrderCommand(
        dto.itemCode(),
        dto.quantity(),
        auth.tenantId(),
        auth.principalId()
    );
}
~~~

### 11.4. Field presence và coercion

Với Java class/record, một field kiểu **int** có thể có zero/default khi thiếu, hoặc mapper có các cơ chế coercion giữa strings/numbers. Ví dụ đã chọn **Integer** để nhận ra null/missing và validate range, nhưng nó vẫn có thể cần thêm policy nếu phải phân biệt **missing** với explicit **null**.

Để có contract thật chặt:

- Sử dụng Bean Validation sau binding và cấu hình mapper;
- Kiểm tra coercion policies theo Jackson version;
- Kiểm tra missing/null/default semantics;
- Test **"quantity": "2"**, **"quantity": true** và **"quantity": null**;
- Nếu phải phân biệt missing/null, dùng constructor/record presence checks, JSON Schema validation hoặc một DTO strategy phù hợp.

**Unknown field rejection không phải type strictness**. Cả hai cần cùng được thiết lập.

### 11.5. Spring Boot và framework configuration

Một framework có thể cung cấp ObjectMapper riêng được tạo bởi auto-configuration, không phải mapper ví dụ bạn tự tạo. Do đó:

- Kiểm tra mapper thực tế của HTTP message converter;
- Đặt unknown-field policy tại đúng boundary;
- Review global vs per-endpoint effects;
- Kiểm tra DTO annotations và custom deserializers;
- Viết integration test gọi HTTP endpoint thật;
- Không chỉ unit test một ObjectMapper không được framework dùng.

Đừng tuyên bố “Jackson luôn reject unknown fields” hoặc “Spring luôn ignore” mà không xác minh cấu hình/version đang triển khai.

## 12. .NET/System.Text.Json: UnmappedMemberHandling.Disallow

Từ **.NET 8**, **System.Text.Json** hỗ trợ thiết lập **UnmappedMemberHandling.Disallow** để reject JSON properties không ánh xạ được vào .NET type. Chính sách có thể đặt trong serializer options hoặc attribute trên type.

Ví dụ:

~~~csharp
using System;
using System.Text.Json;
using System.Text.Json.Serialization;

public sealed class CreateOrderDto
{
    [JsonPropertyName("itemCode")]
    public string? ItemCode { get; set; }

    [JsonPropertyName("quantity")]
    public int? Quantity { get; set; }

    [JsonPropertyName("note")]
    public string? Note { get; set; }
}

public static class StrictOrderJson
{
    public static CreateOrderDto Parse(byte[] body)
    {
        if (body is null ||
            body.Length == 0 ||
            body.Length > 16384)
        {
            throw new ArgumentException("Invalid JSON size");
        }

        var options = new JsonSerializerOptions
        {
            UnmappedMemberHandling =
                JsonUnmappedMemberHandling.Disallow,
            PropertyNameCaseInsensitive = false,
            AllowTrailingCommas = false,
            ReadCommentHandling = JsonCommentHandling.Disallow
        };

        var dto = JsonSerializer.Deserialize<CreateOrderDto>(
            body, options
        );

        if (dto?.ItemCode is null ||
            !System.Text.RegularExpressions.Regex.IsMatch(
                dto.ItemCode, @"\A[A-Z0-9_-]{1,32}\z"
            ))
        {
            throw new ArgumentException("Invalid itemCode");
        }

        if (dto.Quantity is null ||
            dto.Quantity < 1 || dto.Quantity > 100)
        {
            throw new ArgumentException("Invalid quantity");
        }

        if (dto.Note is not null && dto.Note.Length > 300)
        {
            throw new ArgumentException("Invalid note");
        }

        return dto;
    }
}
~~~

### 12.1. Unmapped member không phải duplicate-key validator

Một JSON có **quantity** hai lần vẫn có thể bind tới cùng property. **UnmappedMemberHandling.Disallow** chỉ kiểm soát unmapped members; nó không được coi là chế độ phát hiện duplicate member names.

Nếu API yêu cầu reject duplicates, cần bước đọc JSON có **duplicate-aware validation** theo version/API được sử dụng, trước khi deserialization làm mất thông tin. Với System.Text.Json, có thể viết một bước **Utf8JsonReader-based structural check** có theo dõi property names theo từng object scope, hoặc dùng thư viện đã được kiểm chứng; cần tránh cấp phát vô hạn khi theo dõi key sets.

### 12.2. Naming policy và case sensitivity

Kiểm tra:

- **PropertyNameCaseInsensitive** được đặt đúng policy;
- **JsonPropertyName** khớp API contract;
- **JsonNamingPolicy** không biến một field lạ thành property hợp lệ không dự kiến;
- **JsonExtensionData** không gom tùy ý unknown fields nếu strictness là mục tiêu;
- Nested DTO types cũng được cấu hình với strict policy;
- Options dùng bởi MVC/minimal API thực tế có cùng settings với unit test.

Nếu ASP.NET Core binding sử dụng một options instance khác, code tạo một options mới trong helper không chứng minh request pipeline thật đang reject unknown fields.

### 12.3. Value validation và authorization vẫn ở bước riêng

Kiểm tra **quantity** 1–100, nullability, string lengths và quyền sở hữu resource sau deserialization. Một field known có thể có giá trị không hợp lệ; một field hợp lệ có thể yêu cầu quyền mà caller không có.

Không đưa **CreateOrderDto** thẳng vào database entity với kiểu reflection-based property copying. Tạo command từ trusted fields.

## 13. Unknown fields trong nested arrays, maps và patch operations

### 13.1. Mọi object có một contract

Một API có thể nhận:

~~~json
{
  "customer": {
    "name": "Alice",
    "contacts": [
      {"type": "email", "value": "alice@example.invalid"}
    ]
  }
}
~~~

Chính sách strict phải áp vào:

1. Root object;
2. Customer object;
3. Mỗi contact object trong contacts array.

Nếu schema chỉ strict root, **customer.role** hoặc **contacts[0].verified** có thể được bỏ qua hoặc lọt tới mapper tùy framework.

### 13.2. Dynamic maps là một ngoại lệ có hợp đồng

Một **metadata** map có thể chứa arbitrary names, nhưng điều đó phải là một **feature có chủ đích**:

~~~json
{
  "metadata": {
    "x_campaign": "autumn",
    "x_channel": "partner"
  }
}
~~~

Nên áp:

- Pattern allowlist cho keys;
- Cấm key có semantics đặc biệt như object prototype paths khi đi qua JS merge;
- MaxProperties;
- Max key/value length;
- Giới hạn nested objects hoặc chỉ nhận primitive strings;
- Không dùng metadata keys làm DB column, config key hoặc log field tên tùy ý;
- Authorization theo nơi metadata được dùng;
- Output encoding theo từng sink.

**“Cho extras vào metadata map” không tự an toàn nếu downstream code lại dùng map làm quyền điều khiển.**

### 13.3. PATCH khác POST

**PUT**, **PATCH** và **POST** có semantics khác nhau tùy API.

Với JSON Merge Patch:

~~~json
{
  "displayName": "Alice"
}
~~~

client có thể gửi một tập con fields. Nhưng **partial update** không có nghĩa **arbitrary field update**.

Với JSON Patch (RFC 6902), payload có các operation và **path**:

~~~json
[
  {"op": "replace", "path": "/displayName", "value": "Alice"}
]
~~~

Dạng này cần:

- Allowlist **op** values;
- Allowlist **path**/target fields theo operation và quyền;
- Validate **value** theo field được chọn;
- Reject unknown top-level fields trong patch operation object;
- Không cho path tùy ý sửa **/role**, **/tenantId**, **/approved**;
- Giới hạn số operations và path depth;
- Kiểm tra test/copy/move semantics và object state;
- Atomic transaction hoặc rollback phù hợp.

**JSON Patch path là một ngôn ngữ điều hướng trong object**; kiểm tra unknown field ở body root không đủ bảo vệ các path strings.

### 13.4. Read-only và write-only fields

Một API response có thể trả **createdAt**, **orderId** và **status**, nhưng request create/update không được phép đặt chúng. Đừng dùng cùng một DTO schema cho request và response chỉ vì hai phía đều là JSON.

- **Response DTO** có thể chứa server-derived fields;
- **Create DTO** chỉ gồm input fields được phép tạo;
- **Update DTO** chỉ gồm fields được phép sửa;
- **Admin update DTO** có thể khác với user update DTO;
- **Internal event DTO** có thể có các fields không bao giờ thuộc public API.

Các annotation **readOnly/writeOnly** trong OpenAPI có semantics ở documentation/schema context; đừng dựa hoàn toàn vào annotation nếu runtime validator không enforce đúng hướng request/response.

## 14. Unknown field rejection và các tuyến injection khác

### 14.1. SQL injection

JSON schema có thể cho string **searchTerm**, nhưng nếu code:

~~~javascript
// KHÔNG NÊN:
const sql = "SELECT * FROM items WHERE name = '" +
  validated.searchTerm + "'";
~~~

thì một **known field** vẫn có thể gây SQL injection. Dùng prepared statements hoặc query builder với bound parameters.

### 14.2. NoSQL injection

Nếu API nhận object filter hoặc query DSL tự do:

~~~json
{
  "filter": {
    "status": "active"
  }
}
~~~

thì **filter** ở root là known field, nhưng object nested có thể chứa operator keys chưa được phép. Cần define filter grammar/typed fields, không đưa raw object vào database driver.

Ví dụ chỉ cho:

~~~text
status == one of ["active", "inactive"]
pageSize integer 1..100
~~~

rồi tạo query từ các tham số đã validate, không nhận arbitrary nested query operators.

### 14.3. OS command injection

Nếu request có known field **filename**, điều đó không cho phép nội dung filename được ghép vào shell command. Dùng filesystem APIs an toàn, path containment, argument arrays và quyền tối thiểu.

### 14.4. XSS, template và HTML injection

Known field **displayName** có thể chứa ký tự HTML-like. Schema accept nó như data string, nhưng khi render phải dùng text encoding/HTML escaping theo context. Không compile user text như template source.

### 14.5. XPath, LDAP và expression injection

Các fields như **directoryQuery**, **searchPath** hoặc **filterExpression** có thể là known fields nhưng vẫn chứa syntax có quyền theo engine downstream. Không nối raw strings thành LDAP/XPath/DSL queries; dùng parameterization, variable binding hoặc grammar allowlist phù hợp.

### 14.6. Prompt injection

Một known field **comment** hoặc **documentText** có thể chứa chỉ dẫn dành cho AI agent. Unknown field rejection giữ shape API, nhưng **không làm text bên trong một known field trở thành instruction có thẩm quyền**. Khi đưa cho LLM/tools, vẫn phải phân tách data và authority, hạn chế quyền tool và kiểm soát output/side effects.

### 14.7. Log và CSV injection

Không log nguyên rejected JSON để debug nếu body chứa token, PII hoặc control chars. Khi export dữ liệu có nguồn từ known fields sang spreadsheet, vẫn cần cell formula policy; unknown field rejection không bảo vệ CSV consumer.

**Tóm lại:** Strict schema kiểm soát **cấu trúc**, còn injection defenses ở các sink kiểm soát **cách giá trị được diễn giải**.

## 15. Response lỗi khi có unknown field

Một API strict cần trả lỗi đủ rõ cho developer nhưng không phản chiếu dữ liệu không tin cậy theo cách gây rò rỉ thông tin hoặc injection.

Ví dụ một response theo định dạng problem details do hệ thống chọn:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://example.invalid/problems/request-schema-invalid",
  "title": "Request schema validation failed",
  "status": 422,
  "code": "request_schema_invalid",
  "errors": [
    {
      "code": "unknown_field",
      "path": "/approved"
    }
  ],
  "requestId": "server-generated-request-id"
}
~~~

Đây là **một contract minh họa**. Không phải mọi hệ thống phải dùng HTTP 422: **400 Bad Request** cũng thường được dùng cho request không hợp lệ về schema; chính sách cần thống nhất giữa endpoints và được mô tả trong API documentation. Mục đích chính là **không âm thầm nhận field lạ**.

### 15.1. Khi nào dùng 400 và 422?

Một cách phân loại khả thi:

| Trường hợp | Status có thể dùng | Giải thích |
| --- | --- | --- |
| JSON syntax lỗi | **400** | Không parse được request |
| Duplicate JSON keys bị cấm | **400** | JSON representation ngoài parser policy |
| Root không phải object | **400** hoặc **422** | Tùy contract phân loại body shape |
| Unknown field | **400** hoặc **422** | Schema validation error |
| Known field sai kiểu/range | **422** hoặc **400** | Type/semantic validation |
| Không xác thực | **401** | Cần authentication, đúng challenge policy |
| Không có quyền | **403** hoặc outcome phù hợp | Authorization |
| Conflict với trạng thái resource | **409** khi thích hợp | Business conflict |
| Body vượt size | **413** | Request entity/content quá lớn |
| Content type không hỗ trợ | **415** | Unsupported Media Type |

Không để client chọn status code từ raw JSON body. Tạo response theo **server-defined error mapping**.

### 15.2. Có nên trả tên field lạ cho client?

Ưu điểm:

- Developer phát hiện typo nhanh;
- Client biết khác biệt schema/version;
- Hỗ trợ sửa lỗi tích hợp.

Rủi ro:

- Key do client chọn có thể chứa ký tự điều khiển hoặc HTML-like text;
- Key có thể rất dài;
- Log/monitor có thể bị flood;
- Schema/field names được tiết lộ ngoài mức API public cần thiết;
- Trả nhiều errors có thể tốn bandwidth/CPU.

Chính sách có thể là:

- Chỉ trả **bounded number of paths**;
- Encode thành JSON string đúng;
- Không đưa path raw vào HTTP response header;
- Không ghi raw key trong plain-text log;
- Không đưa paths từ client vào template HTML;
- Có thể chỉ trả code **unknown_field** ở API nhạy cảm.

### 15.3. JSON Pointer cần escaping đúng

Trong một số API, lỗi được gắn vào path theo **JSON Pointer**. Trong JSON Pointer, token dùng **~0** biểu diễn ký tự **~** và **~1** biểu diễn ký tự **/**.

Ví dụ field name thật là **a/b**, token pointer tương ứng là **a~1b**. Nếu tự nối raw key vào path bằng dấu **/**, ứng dụng sẽ tạo đường dẫn sai hoặc khó hiểu.

Một helper minh họa:

~~~javascript
function pointerToken(rawKey) {
  return rawKey
    .replaceAll("~", "~0")
    .replaceAll("/", "~1");
}

function pointerForProperty(rawKey) {
  // Cần thêm giới hạn kích thước/field count ở call site.
  return "/" + pointerToken(rawKey);
}

console.assert(pointerForProperty("a/b") === "/a~1b");
console.assert(pointerForProperty("a~b") === "/a~0b");
~~~

JSON Pointer escaping **chỉ bảo vệ cú pháp pointer**, không tự chống HTML/XSS/log/SQL injection. Nếu path được đưa sang nơi khác, vẫn encode theo sink đó.

### 15.4. Không phản chiếu toàn bộ payload

Anti-pattern:

~~~javascript
// KHÔNG NÊN: response có thể chứa token/PII hoặc payload cực lớn.
return {
  error: "Bad fields",
  receivedBody: req.body
};
~~~

Thay bằng code và bounded field path metadata. Nếu cần request correlation, dùng **server-generated requestId**; không echo Authorization header hoặc raw request dump.

### 15.5. Logging rejected fields

Một event được khuyến nghị:

~~~json
{
  "schemaVersion": 1,
  "eventType": "api.request.rejected",
  "routeId": "orders.create",
  "reasonCode": "unknown_field",
  "unknownFieldCount": 1,
  "schemaVersionRef": "create-order-v1",
  "requestId": "server-generated-request-id",
  "outcome": "deny"
}
~~~

Nếu cần diagnostic fields, hãy kiểm tra policy PII, size và output escaping. Không để raw unknown key trở thành:

- Tên log field ở root event;
- Metric label có cardinality vô hạn;
- Log eventType hoặc severity;
- SQL/SIEM query text;
- Tên file hoặc object key.

### 15.6. Lỗi validation cũng phải có giới hạn

Một request với 50.000 unknown properties không nên tạo 50.000 response errors hoặc log events. Nên:

- Giới hạn body size;
- Giới hạn object keys/depth;
- Dừng hoặc cap error collection;
- Trả một **request_schema_invalid** summary;
- Ghi **unknownFieldCount** có giới hạn/bounded;
- Rate limit callers gây lỗi liên tục;
- Không gán nhãn attacker chỉ dựa trên một typo.

## 16. Chính sách API version và tương thích

**Strict unknown field rejection** giúp phát hiện sai contract, nhưng cũng tạo rủi ro tương thích nếu client gửi field mới trước khi server được nâng cấp. Đây là một trade-off cần thiết kế, không phải lý do bỏ strictness.

### 16.1. Ví dụ mở rộng contract

**v1**:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2
}
~~~

**v2**:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "giftWrap": true
}
~~~

Nếu server v1 strict, request v2 chứa **giftWrap** sẽ bị từ chối. Đó là hành vi đúng theo v1 contract, nhưng có thể gây lỗi khi client/server rollout lệch.

### 16.2. Chiến lược triển khai

- Versioned routes/media types hoặc contract negotiation rõ;
- Client chỉ gửi fields được version server hỗ trợ;
- Server bổ sung field ở phiên bản mới với policy và test riêng;
- Cập nhật OpenAPI/JSON Schema/Pydantic/Jackson DTO cùng nhau;
- Dùng feature flags khi cần, nhưng flag không mở các fields ngoài quyền;
- Có compatibility tests giữa client releases và server versions;
- Có deprecation window/telemetry cho clients cũ.

### 16.3. Observe → warn → reject

Nếu một hệ thống legacy đang ignore extras, chuyển ngay sang reject có thể ảnh hưởng người dùng thật. Một quá trình rollout có thể là:

1. **Inventory:** Đếm các route dùng implicit ignore/strip;
2. **Observe:** Ghi metric bounded **unknown_field_total** theo route/schema version, không chứa raw key;
3. **Investigate:** Phân biệt typo, client gửi field mới, extensions hợp lệ và field đặc quyền;
4. **Document:** Công bố schema và error contract;
5. **Warn:** Trong giai đoạn chuyển tiếp, response có thể báo deprecated/invalid behavior theo hợp đồng;
6. **Enforce:** Bật strict rejection theo endpoint/tenant cohort phù hợp;
7. **Monitor:** Theo dõi tăng 4xx, support tickets, client version;
8. **Remove legacy:** Đừng giữ ignore forever chỉ vì migration chưa có chủ sở hữu.

**Không dùng chế độ observe-only cho những field có nguy cơ mass assignment nghiêm trọng.** Với những mutation paths nhạy cảm, cần giảm nguy cơ ngay bằng explicit mapping và authorization, dù rollout strict error semantics cần thận trọng.

### 16.4. Backward và forward compatibility

- **Backward compatibility:** Client cũ vẫn hoạt động với server mới theo contract đã hứa.
- **Forward compatibility:** Client mới gửi dữ liệu mà server cũ chưa hiểu có được chấp nhận hay không.

Strict rejection thường **không forward-compatible với unknown new input fields**. Nhưng trong các API command thay đổi trạng thái, silently ignore một field mà client nghĩ server sẽ xử lý còn nguy hiểm: client có thể tưởng rằng **giftWrap=true** đã được thực hiện dù server bỏ qua.

Chính sách tốt cần rõ: **Nếu server không hiểu instruction của client, nên thông báo thay vì giả vờ thành công**.

### 16.5. JSON response khác JSON request

Một client khi đọc JSON response từ server có thể cần **tolerate unknown output fields** để tương thích với các trường mở rộng chỉ dành cho hiển thị. Đây là chính sách khác với **server nhận command input**.

Không khái quát rằng mọi JSON trong mọi hướng đều phải reject mọi unknown field. Phụ thuộc vào hướng dữ liệu, quyền và semantic contract.

### 16.6. Event schemas và API schemas

Một internal event bus có thể tiến hóa schema theo quy tắc compatibility riêng (versioned event types, required fields, unknown-field tolerance), không nhất thiết giống public HTTP POST.

Tuy nhiên, **một event nội bộ vẫn có thể tới từ nguồn không tin cậy** hoặc bị producer khác gửi ngoài hợp đồng. Cần producer authentication, schema registry, per-consumer validation và field ownership; không coi “internal” là quyền tự động.

## 17. Schema drift, observability và ranh giới giữa các team

Một API contract có thể hiện diện tại nhiều nơi:

~~~text
OpenAPI
  -> JSON Schema
  -> HTTP validation middleware
  -> Language DTO
  -> Business mapping
  -> Database entity
  -> Client SDK
  -> API tests
~~~

Nếu các lớp này khác nhau, unknown field rejection có thể chỉ tồn tại trên giấy.

### 17.1. Contract là nguồn nào?

Một kiến trúc có thể chọn:

- Schema source-of-truth rồi generate DTO/OpenAPI;
- Code-first DTO rồi generate schema;
- OpenAPI-first rồi generate validators;
- Contract tests xuyên client/server.

Quan trọng không phải một công cụ cụ thể mà là:

- Một **owner** rõ;
- Schema/version được pin;
- Validator thật ở runtime;
- Không xuất hiện các fields mới mà không qua review;
- Test chính sách root/nested/array;
- Không để framework request binder bypass validation.

### 17.2. Những dạng drift thường gặp

| Drift | Kết quả |
| --- | --- |
| OpenAPI ghi additionalProperties=false, runtime ignore extras | API không thực thi contract |
| Root strict, nested DTO loose | Field lạ ở nested lọt qua |
| TypeScript type chặt, runtime không validate | JSON raw đi thẳng tới service |
| Jackson unit mapper strict, Spring converter loose | HTTP endpoint vẫn nhận unknown |
| Pydantic root forbid, nested model default ignore | Nested extras bị nuốt |
| .NET DTO strict, minimal API options khác | Test helper pass, endpoint fail |
| Backend schema mới, SDK cũ sinh field legacy | Tăng 4xx khi rollout |
| Request DTO dùng lại response DTO | Client có thể ghi server-owned fields |
| Parser A và B khác duplicate policy | Có dữ liệu mâu thuẫn |
| Client gửi snake_case, server chờ camelCase | Unknown fields hoặc silent ignore |

### 17.3. Metrics hữu ích

| Metric | Vai trò |
| --- | --- |
| **api_unknown_field_rejected_total** | Theo dõi số request bị reject vì unknown field |
| **api_schema_validation_failed_total** | Tổng lỗi schema theo reason |
| **api_request_body_too_large_total** | Quá byte limit |
| **api_json_duplicate_key_rejected_total** | Duplicate member names |
| **api_unsupported_media_type_total** | Content-Type sai |
| **api_validation_error_truncated_total** | Bị giới hạn số lỗi trả về |
| **api_schema_version_usage_total** | Mức độ sử dụng từng schema version |
| **api_legacy_unknown_field_total** | Thống kê trong giai đoạn observe-only |
| **api_authorization_denied_total** | Phân biệt denial với schema rejection |
| **api_validation_latency_ms** | Chi phí parser/schema |
| **api_validation_cpu_budget_exceeded_total** | Dấu hiệu abuse/performance issues |

Metric labels nên low-cardinality: route template, schema version, reason code, client cohort đã phân loại. **Không dùng raw unknown key, email, URL, requestId hoặc raw body** làm metrics labels vì có thể gây cardinality explosion và lộ thông tin.

### 17.4. Phân biệt lỗi client và dấu hiệu lạm dụng

Một unknown field có thể đến từ:

- Client dùng schema cũ;
- SDK sinh field không còn được hỗ trợ;
- Typo khi tích hợp;
- Client đang thử feature mới;
- Một request bất thường/cố ý probing.

**Một unknown field không tự chứng minh có tấn công.** Alert cần correlation, tần suất, hành động nhạy cảm, authentication context và evidence khác.

### 17.5. Audit rejection đúng cách

Ghi code như **unknown_field**, routeId, schemaVersion, timestamp do server tạo, requestId, principal class hoặc tenant reference theo privacy policy.

Không cần ghi toàn bộ payload bị từ chối. Nếu điều tra buộc giữ raw body, dùng một evidence flow riêng có encryption, access controls, retention và phê duyệt rõ.

## 18. Thực hành thiết kế endpoint cập nhật người dùng

Giả sử API có endpoint:

~~~text
PATCH /v1/users/{userId}/profile
~~~

Người dùng được sửa:

~~~json
{
  "displayName": "Alice",
  "timezone": "Asia/Ho_Chi_Minh"
}
~~~

Nhưng không được sửa **role**, **tenantId**, **emailVerified**, **billingStatus**.

### 18.1. Một request vượt contract

~~~json
{
  "displayName": "Alice",
  "role": "admin"
}
~~~

Kết quả kỳ vọng:

- API strict reject với reason **unknown_field** hoặc **field_not_writable** theo policy;
- Không sửa role;
- Không gọi ORM.update với raw request body;
- Audit ghi decision/reason, không raw payload;
- Không trả thông tin quyền nội bộ vượt mức cần thiết.

### 18.2. Validation và authorization tách biệt

Một request chỉ chứa:

~~~json
{
  "displayName": "Alice"
}
~~~

vẫn cần:

- Authentication;
- Kiểm tra target userId có thuộc quyền caller;
- Kiểm tra rate/quota;
- Validate displayName length/characters theo use case;
- Chống concurrent lost updates nếu cần;
- Gán field tường minh;
- Commit transaction;
- Trả response được encode đúng.

**Schema hợp lệ không tương đương được phép cập nhật bất kỳ user nào**.

### 18.3. Dùng field allowlist khi update

Một API PATCH có thể chấp nhận dynamic subset fields:

~~~python
ALLOWED_PROFILE_FIELDS = {"displayName", "timezone"}

def update_profile(validated_data, target_user, auth_context):
    authorize_profile_update(auth_context, target_user)

    for name in validated_data:
        if name not in ALLOWED_PROFILE_FIELDS:
            raise ValueError("Field not writable")

    if "displayName" in validated_data:
        target_user.display_name = validated_data["displayName"]

    if "timezone" in validated_data:
        target_user.timezone = validated_data["timezone"]

    return target_user
~~~

Đây là **ví dụ minh họa** về per-field write allowlist; hàm **authorize_profile_update** phải được ứng dụng cài đặt thực sự, không phải một hàm tự có trong Python. DTO/schema validation cần chạy trước hàm này và kiểm tra value types/ranges.

### 18.4. Vì sao không dùng database column allowlist làm API contract?

Cột **role** hoặc **tenantId** có thể tồn tại trong database nhưng không thuộc patch profile. Những cột này vẫn phải được thay đổi bởi một business action khác có authorization riêng, không bởi một endpoint profile thông thường.

Tập **các cột DB hợp lệ** thường rộng hơn nhiều so với tập **các field client được sửa**. Đừng dùng metadata của ORM để tự mở API write surface.

## 19. Kiểm thử unknown field rejection một cách có hệ thống

Không chỉ thử một JSON có **approved** ở root. Một implementation có thể reject root extras nhưng lại ignore fields trong arrays, bind case-insensitive hoặc parse duplicate keys theo cách khác.

Một bộ test tốt cần phân biệt:

1. **Parser policy:** raw bytes, duplicate keys, JSON syntax, content type và size.
2. **Schema policy:** known/unknown, required/optional/null, nested/array, validation combinators.
3. **Mapper policy:** DTO, coercion, naming strategies, extras handling.
4. **Authorization:** actor/tenant/resource và field-level permissions.
5. **Downstream:** DB mapping, NoSQL filters, logs, report/HTML và queue.
6. **Operations:** schema version, logging privacy, performance, rollout.

### 19.1. Test oracle cơ bản

Với một API create-order strict, oracle:

~~~text
Input with allowed fields only:
  -> schema PASS
  -> DTO with exactly declared properties
  -> authorization/validation continue

Input with any undeclared property:
  -> schema FAIL
  -> reasonCode = unknown_field hoặc request_schema_invalid
  -> no business mutation
  -> no implicit strip-and-success
  -> no raw payload leak
  -> log/event count bounded
~~~

Trường hợp hợp lệ vẫn phải qua authorization. Unknown field rejection là bước **trước business command**, không phải bằng chứng rằng mọi side effect đã được phép.

### 19.2. Dùng raw JSON để kiểm tra duplicate

Không tạo fixture duplicate như:

~~~javascript
const body = {
  quantity: 2,
  quantity: 999
};
~~~

vì JavaScript object literal đã bị xử lý trước khi test nhận được dữ liệu. Hãy gửi **raw JSON bytes/string** tới parser thực của ứng dụng:

~~~javascript
const rawJson =
  '{"itemCode":"BOOK-42","quantity":2,"quantity":999}';
~~~

Kỳ vọng **reject duplicate member** ở parse boundary nếu policy yêu cầu, không chỉ validate object sau khi JSON.parse.

### 19.3. Test unknown field ở nhiều độ sâu

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000",
    "adminZone": true
  }
}
~~~

Nếu **adminZone** không thuộc shippingAddress schema, response phải reject. Với arrays, một element có extra property cũng phải làm request fail nếu contract yêu cầu tất cả items strict.

### 19.4. Test parser và business cùng một representation

Một integration test nên đi qua:

~~~text
Raw HTTP JSON body
  -> actual middleware/body parser
  -> actual strict validator
  -> request DTO
  -> authorization
  -> service/business command
  -> test DB/queue
  -> audit/response
~~~

Khi test endpoint thật, cần assert **không có mutation** và **không có privileged field update**, không chỉ response HTTP 4xx.

## 20. Ma trận kiểm thử chi tiết

| ID | Nhóm | Fixture/tình huống | Kết quả mong đợi |
| --- | --- | --- | --- |
| UF-01 | Baseline | Chỉ itemCode, quantity hợp lệ | PASS schema |
| UF-02 | Baseline | Có note tùy chọn hợp lệ | PASS schema |
| UF-03 | Root extra | Có approved=true | Reject unknown |
| UF-04 | Root extra | Có tenantId lạ | Reject unknown |
| UF-05 | Root extra | Có isAdmin=true | Reject unknown |
| UF-06 | Root extra | Có property rỗng tên "" | Reject nếu không khai báo |
| UF-07 | Root extra | Có key rất dài | Reject, bounded error |
| UF-08 | Root extra | Có 1000 unknown fields | Reject, không log flood |
| UF-09 | Missing | Thiếu quantity | Required-field error |
| UF-10 | Missing | Thiếu itemCode | Required-field error |
| UF-11 | Optional | Không có note | Hợp lệ nếu optional |
| UF-12 | Null | note=null | Theo nullability; schema mẫu reject |
| UF-13 | Null | quantity=null | Reject type/required constraint |
| UF-14 | Type | quantity="2" | Reject nếu không coercion |
| UF-15 | Type | quantity=true | Reject, không nhầm boolean/integer |
| UF-16 | Type | quantity=2.5 | Reject integer |
| UF-17 | Range | quantity=0 | Reject minimum |
| UF-18 | Range | quantity=101 | Reject maximum |
| UF-19 | Type | itemCode là array | Reject |
| UF-20 | String | itemCode vượt 32 ký tự | Reject |
| UF-21 | String | itemCode chứa ký tự ngoài pattern | Reject |
| UF-22 | Root type | JSON array ở root | Reject nếu root object |
| UF-23 | Root type | JSON null ở root | Reject |
| UF-24 | Root type | JSON number/string ở root | Reject |
| UF-25 | Nested | shippingAddress có adminZone | Reject nested unknown |
| UF-26 | Nested | shippingAddress thiếu city | Required-field error |
| UF-27 | Nested | shippingAddress là string | Reject type |
| UF-28 | Nested | shippingAddress có property case khác | Reject nếu case-sensitive |
| UF-29 | Array | Một line item có extra approved | Reject nested array item |
| UF-30 | Array | Một item thiếu required field | Reject |
| UF-31 | Array | Array vượt maxItems | Reject quota |
| UF-32 | Array | Array có null item ngoài contract | Reject |
| UF-33 | Dynamic map | Key không khớp patternProperties | Reject |
| UF-34 | Dynamic map | Đúng pattern nhưng value sai type | Reject |
| UF-35 | Dynamic map | Vượt maxProperties | Reject |
| UF-36 | Prototype | JSON key __proto__ ở root | Reject unknown |
| UF-37 | Prototype | Key constructor ở nested metadata | Reject nếu ngoài grammar |
| UF-38 | Prototype | Deep merge raw object | Không dùng unsafe merge |
| UF-39 | Duplicate | quantity lặp trong raw JSON | Reject theo parser policy |
| UF-40 | Duplicate | Cùng key sau \u escape | Reject duplicate |
| UF-41 | Duplicate | Nested object có key lặp | Reject |
| UF-42 | Duplicate | Same key trong hai object array khác nhau | Không coi là duplicate toàn cục |
| UF-43 | Case | itemCode + ItemCode | Reject extra/collision |
| UF-44 | Case | ITEMCODE thay itemCode | Reject nếu case-sensitive |
| UF-45 | Unicode | Key bị biến đổi sau normalization | Reject collision |
| UF-46 | JSON syntax | Comment ngoài JSON spec | Reject theo parser strict |
| UF-47 | JSON syntax | Trailing comma | Reject nếu contract không cho |
| UF-48 | JSON syntax | Raw body malformed | 400, không gọi business service |
| UF-49 | JSON number | NaN/Infinity theo extension parser | Reject ngoài standard JSON |
| UF-50 | Body size | Vượt max request bytes | Reject trước expensive parse |
| UF-51 | Resource | JSON nested quá sâu | Giới hạn depth/time |
| UF-52 | Resource | Nhiều array items | Bounded |
| UF-53 | Resource | allErrors tạo quá nhiều errors | Error cap, không log flood |
| UF-54 | Content-Type | text/plain gửi JSON | 415 hoặc policy đã công bố |
| UF-55 | Content-Type | application/json hợp lệ | Parser JSON đúng |
| UF-56 | Encoding | UTF-8 malformed | Reject theo encoding policy |
| UF-57 | Ajv | additionalProperties=false root | Reject root unknown |
| UF-58 | Ajv | Nested schema thiếu closure | Test phát hiện gap |
| UF-59 | Ajv | removeAdditional=true ngoài ý định | Test phát hiện silent stripping |
| UF-60 | Ajv | coerceTypes=true ngoài ý định | Test phát hiện coercion |
| UF-61 | Ajv | allOf + additionalProperties sai scope | Test phát hiện contract mismatch |
| UF-62 | JSON Schema | unevaluatedProperties ở 2020-12 | Tính đúng evaluated properties |
| UF-63 | Zod | strictObject ở root | Reject extra |
| UF-64 | Zod | Nested object không strict | Test phát hiện strip/ignore |
| UF-65 | TypeScript | Cast raw input as DTO | Không được coi là runtime validation |
| UF-66 | Pydantic | extra="forbid" root | Reject unknown |
| UF-67 | Pydantic | Nested model extra="forbid" | Reject nested unknown |
| UF-68 | Pydantic | StrictInt nhận true hoặc "2" | Reject |
| UF-69 | Pydantic | object_pairs_hook duplicate keys | Reject trước model_validate |
| UF-70 | Jackson | FAIL_ON_UNKNOWN_PROPERTIES true | Reject unmapped |
| UF-71 | Jackson | @JsonAnySetter thu unknown | Review/reject theo policy |
| UF-72 | Jackson | Ignore unknown annotation | Không vô tình bypass |
| UF-73 | Jackson | STRICT_DUPLICATE_DETECTION | Reject raw duplicate |
| UF-74 | Jackson | Framework ObjectMapper khác unit mapper | HTTP integration test PASS |
| UF-75 | .NET | UnmappedMemberHandling.Disallow | Reject unknown |
| UF-76 | .NET | JsonExtensionData trên DTO | Không phá strict policy |
| UF-77 | .NET | PropertyNameCaseInsensitive ngoài contract | Không nhận alias ngoài ý định |
| UF-78 | .NET | Raw duplicate keys | Có duplicate policy độc lập |
| UF-79 | Mass assignment | raw body chứa approved | Entity không thay approved |
| UF-80 | Authz | Request fields hợp lệ nhưng user không có quyền | 403/deny, không mutation |
| UF-81 | Tenant | Request chứa tenantId khác | Không override auth tenant |
| UF-82 | PATCH | Path /role ngoài allowlist | Reject |
| UF-83 | PATCH | op ngoài allowed operations | Reject |
| UF-84 | PATCH | Known field nhưng không writable | Reject theo field-level auth |
| UF-85 | Versioning | v2 client gửi field mới tới v1 | Strict v1 reject đúng contract |
| UF-86 | Versioning | Client cũ gửi field deprecated | Theo migration/version policy |
| UF-87 | Logging | Key chứa CRLF | Không phá log record framing |
| UF-88 | Logging | Raw input chứa credential | Không ghi token/password |
| UF-89 | Response | Error path có slash hoặc tilde | JSON Pointer escape đúng |
| UF-90 | Response | Key rất dài/HTML-like | Bounded, JSON-encoded, no HTML |
| UF-91 | Metrics | Raw field name thay đổi liên tục | Không tạo cardinality vô hạn |
| UF-92 | SQL | Known searchTerm chứa quote | Query dùng parameters |
| UF-93 | NoSQL | Known filter object có operator lạ | Filter grammar reject |
| UF-94 | HTML | Known displayName chứa markup | Encode theo HTML sink |
| UF-95 | CSV | Known note bắt đầu = | Spreadsheet cell policy |
| UF-96 | Queue | Request validation PASS nhưng queue consumer đọc raw body khác | Consume cùng typed representation |
| UF-97 | Security | 1000 unknown requests | Rate limiting/telemetry ổn |
| UF-98 | Rollout | Observe→reject theo route | Đo metric, không mất kiểm soát nhạy cảm |
| UF-99 | Upgrade | Ajv/Zod/Jackson/.NET được nâng version | Regression về strictness PASS |
| UF-100 | Privacy | Analyst export validation logs | Access controls/retention phù hợp |

### 20.1. Cần có test cho “unknown at all levels”

Mẫu nguyên tắc:

~~~text
Given strict CreateOrder schema:
  root unknown field -> reject
  shippingAddress unknown field -> reject
  lines[i] unknown field -> reject
  dynamic map unknown key -> reject unless matches explicit grammar
  JSON Patch path outside writable set -> reject
~~~

Nếu một object intentional dynamic, nó cần **hợp đồng riêng** thay vì ngầm bỏ strictness.

### 20.2. Cần test “false assurance” khi framework âm thầm strip

Một test rất hữu ích:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "approved": true
}
~~~

Nếu API trả 201 và tạo order như thể **approved** không tồn tại, thì policy đang là **ignore/strip**, không phải **unknown field rejection**, dù entity có thể vẫn an toàn do explicit mapping.

Đó có thể là một compatibility choice, nhưng kết quả test phải gọi đúng tên chính sách. Nếu yêu cầu là reject, test phải FAIL.

### 20.3. Cần test business side effects

Với mọi invalid/unknown request:

- Không tạo order;
- Không đổi trạng thái approved/paid;
- Không ghi tài nguyên sang tenant khác;
- Không gửi job ra queue;
- Không cập nhật cache/session quyền cao;
- Không tạo audit event giả;
- Không trả 2xx thành công.

Một response lỗi sau khi đã ghi dữ liệu là dấu hiệu validation/authorization chạy **quá muộn**.

### 20.4. Cần test API contract đúng phiên bản

Một endpoint v1 có thể reject **giftWrap** là unknown, trong khi v2 cho phép. Test phải chỉ rõ version và schema của request. Không sửa v1 contract chỉ vì một SDK v2 đã ra mắt.

### 20.5. Kiểm tra cả nguồn dữ liệu ngoài HTTP

Cùng cấu trúc JSON có thể đến từ:

- API gateway;
- Message queue;
- Kafka/event bus;
- Config import;
- Webhook;
- Stored JSON trong database;
- File upload;
- Background task;
- Partner API.

Đừng giả định dữ liệu “internal” được miễn schema validation nếu producer có thể là một hệ thống khác hoặc object có thể bị lưu/đổi dạng trước khi consumer đọc.

## 21. Những sai lầm phổ biến

### “TypeScript interface đã định nghĩa fields nên API không nhận extras”

Sai. TypeScript kiểm tra tĩnh, không validate HTTP JSON ở runtime. Cần parser và runtime validator.

### “additionalProperties: false ở root là strict toàn bộ JSON”

Không. Nested objects và array item objects có schema riêng. Cần closure đúng từng cấp.

### “Schema chỉ cần required là đủ”

Không. Required bắt fields phải hiện diện, không ngăn client gửi thêm role, tenantId hoặc key lạ.

### “Ignore unknown fields có cùng nghĩa với reject”

Không. Ignore/strip có thể dẫn tới 2xx và che lỗi. Reject phải báo request không hợp lệ và không thực hiện action.

### “Validation đã xóa extras nên không cần biết client gửi gì”

Đó là chính sách strip. Nó có thể là lựa chọn được phép cho một số ingestion, nhưng không đáp ứng yêu cầu strict rejection và có thể che sự khác biệt hợp đồng.

### “Biết DB column nào tồn tại là biết API field nào được sửa”

Không. Database entity có nhiều fields do server quản lý. Public API write allowlist phải hẹp theo operation và quyền.

### “JSON.parse tự reject duplicate property names”

Không có guarantee như vậy. Duplicate cần chính sách ở parser boundary; sau parse có thể đã mất thông tin.

### “AJV strict=true tự đóng mọi object”

Không. Strict mode của Ajv chủ yếu liên quan kiểm tra schema/options. Phải khai báo additionalProperties/unevaluatedProperties đúng phạm vi.

### “Một schema allOf với additionalProperties=false ở root tự hiểu các properties con”

Không luôn đúng. Cần hiểu scope của keyword; 2020-12 unevaluatedProperties có semantics khác và cần validator hỗ trợ.

### “Pydantic root extra=forbid làm nested model cũng strict”

Không tự động nếu nested model có policy khác. Cấu hình mỗi model hoặc tạo base model/convention có kiểm thử.

### “Jackson FAIL_ON_UNKNOWN_PROPERTIES bật thì @JsonAnySetter cũng không nhận extras”

Không nên giả định. Một custom setter/any setter có thể thu các properties, khiến chúng không bị xem là unmapped theo cách trực giác. Test DTO thực tế.

### “.NET UnmappedMemberHandling.Disallow cũng reject duplicate keys”

Không. Unknown/unmapped và duplicate keys là hai vấn đề riêng cần test/parse policy riêng.

### “Đổi case/Unicode name thành known field giúp API dễ dùng mà không có rủi ro”

Việc canonicalize không nhất quán giữa validator và mapper có thể gây collisions. Cần một naming policy rõ, reject ambiguities.

### “Một known field luôn an toàn khi chuyển sang SQL/HTML/XPath”

Không. Schema biết **tên/kiểu**, còn sink vẫn cần parameterization/encoding và validation theo ngữ cảnh.

### “Chỉ cần schema validation, không cần authorization”

Không. Input có đúng shape vẫn có thể sửa resource sai tenant hoặc hành động vượt quyền.

### “Client gửi field mới thì server cũ cứ ignore để tương thích”

Có thể khiến client tưởng server đã thực hiện một yêu cầu thực ra bị bỏ qua. Phải có version/compatibility policy rõ, nhất là API command.

### “Trả raw field name trong mọi error/log không sao”

Field name là input do client chọn và có thể dài/chứa controls hoặc HTML. Cần bounded encoding, JSON Pointer handling và privacy policy.

### “Unknown field nghĩa là chắc chắn có tấn công”

Không. Một typo hoặc lệch SDK version cũng có thể tạo unknown. Theo dõi trend/correlation thay vì quy kết từ một event.

### “Chỉ cần unit test validator object, không cần HTTP integration test”

Framework có thể dùng parser, body binder hoặc serializer settings khác. Test phải chạy qua endpoint thực tế.

### “Đã chuyển qua DTO thì có thể merge tất cả fields vào entity”

Một DTO vẫn có thể chứa metadata hoặc fields không dành cho entity mutation. Dùng explicit mapping và business authorization.

## 22. Checklist review pull request

- [ ] Xác định operation, version và chiều dữ liệu (request/response/event).
- [ ] Có JSON input contract và một owner/source-of-truth rõ.
- [ ] Định nghĩa unknown-field policy: reject, ignore, strip hay extension map.
- [ ] Với API command nhạy cảm, unknown fields bị reject thay vì im lặng bỏ qua.
- [ ] Runtime validator thực sự được gọi, không chỉ TypeScript interface.
- [ ] Strictness áp ở root, nested object, arrays và patch operation objects.
- [ ] additionalProperties/unevaluatedProperties đúng draft/scope của JSON Schema.
- [ ] required, optional, nullability, default, type và range đều có test.
- [ ] Khi dùng allOf/oneOf/anyOf, field closure có behavior đúng.
- [ ] Dynamic metadata map chỉ có grammar/limits được công bố.
- [ ] JSON parser có chính sách duplicate member names rõ.
- [ ] Không parse lại raw JSON bằng consumer có duplicate/case semantics khác.
- [ ] Không regex-search raw JSON để tự phát hiện duplicate keys.
- [ ] Naming/case/Unicode normalization nhất quán giữa validation và binding.
- [ ] Body size, depth, key count, array size và validation error count bị giới hạn.
- [ ] Content-Type, encoding và root type được kiểm tra.
- [ ] Ajv removeAdditional/coerceTypes/useDefaults phù hợp reject policy.
- [ ] Zod dùng strict object ở tất cả các nested models cần strict.
- [ ] Pydantic extra=forbid ở root và nested models.
- [ ] Jackson FAIL_ON_UNKNOWN_PROPERTIES/duplicate detection được cấu hình ở HTTP converter thật.
- [ ] Jackson AnySetter/IgnoreProperties/custom deserializers không vô tình bypass policy.
- [ ] .NET UnmappedMemberHandling.Disallow áp vào đúng serializer options/DTO.
- [ ] Các annotation extension data/naming policies đã được review.
- [ ] Không dùng raw request JSON làm ORM entity hoặc config object.
- [ ] Không merge raw objects vào security-sensitive settings.
- [ ] Không cho client gán role, tenantId, approved, paid, createdBy hoặc server-generated ID.
- [ ] DTO của create, update, admin và response được tách theo quyền.
- [ ] Update/PATCH có allowlist fields/paths/ops và authorization.
- [ ] Authentication và authorization chạy trước business mutation.
- [ ] SQL/NoSQL/OS/HTML/XPath/template/CSV sinks vẫn được bảo vệ theo context.
- [ ] Response lỗi dùng code ổn định, status theo hợp đồng API.
- [ ] Không phản chiếu toàn bộ raw request body hoặc secrets.
- [ ] Error paths được JSON Pointer escaped/size bounded khi trả cho client.
- [ ] Logging không dùng raw unknown key làm event field/metric label.
- [ ] Có telemetry phát hiện schema drift nhưng không làm nổ cardinality.
- [ ] Rollout strictness có compatibility/deprecation plan khi cần.
- [ ] Có unit tests raw duplicate JSON, key escapes và nested extras.
- [ ] Có integration tests qua real HTTP parser, validation, service và DB.
- [ ] Invalid/unknown request không tạo business side effects.
- [ ] Khi nâng runtime/serializer/framework, regression strictness PASS.
- [ ] Step 4 readback/status và QA nội dung Step 6 được phân biệt đúng quy trình.

## 23. Câu hỏi tự đánh giá

**Câu 1.** Unknown field rejection là gì?

**Trả lời:** Chính sách từ chối JSON khi một object chứa property chưa được định nghĩa hoặc cho phép trong contract của endpoint và API version đó.

**Câu 2.** Unknown field khác invalid value như thế nào?

**Trả lời:** Unknown là tên property không thuộc schema; invalid value là field đã biết nhưng sai kiểu/miền giá trị. Cả hai cần validation nhưng có reason codes khác.

**Câu 3.** additionalProperties:false ở root có đóng toàn bộ nested objects không?

**Trả lời:** Không. Nó áp trong phạm vi object schema đó; nested object/array item schemas cần chính sách tương ứng.

**Câu 4.** Required và additionalProperties khác nhau thế nào?

**Trả lời:** Required bắt fields phải hiện diện, additionalProperties kiểm soát fields ngoài tập được mô tả; chúng giải quyết hai chiều khác nhau.

**Câu 5.** Vì sao ignore và strip không thỏa unknown field rejection?

**Trả lời:** Chúng tiếp tục xử lý request thay vì báo lỗi. Client có thể tưởng một instruction đã được thực thi dù server bỏ qua nó.

**Câu 6.** Vì sao input DTO không nên dùng lại domain entity?

**Trả lời:** Domain entity thường có fields nội bộ như role, tenantId, approved, paymentStatus. Dùng DTO riêng giảm overposting và giúp phân biệt quyền của client với quyền server.

**Câu 7.** Strict schema có thay SQL parameterization không?

**Trả lời:** Không. Một known string field vẫn có thể chứa dấu nháy hoặc cú pháp query; phải parameterize/encode ở sink tương ứng.

**Câu 8.** Ajv strict:true có tự ngăn mọi unknown field không?

**Trả lời:** Không. Nó kiểm tra strictness của schema/config; cần khai báo additionalProperties/unevaluatedProperties đúng chỗ.

**Câu 9.** Tại sao không bật removeAdditional nếu yêu cầu reject?

**Trả lời:** Nó có thể xóa unknown fields rồi tiếp tục, khiến request ngoài contract được chấp nhận sau biến đổi.

**Câu 10.** TypeScript type assertion có validate JSON không?

**Trả lời:** Không. Nó chỉ tác động tới compiler; runtime vẫn phải dùng validator.

**Câu 11.** Duplicate JSON keys có được additionalProperties:false xử lý không?

**Trả lời:** Không. Cả hai key cùng tên có thể đều là known. Phải phát hiện duplicate khi parse raw JSON trước khi mất thông tin.

**Câu 12.** Vì sao raw JSON với hai quantity keys cần test riêng?

**Trả lời:** Parser/validator/consumer có thể chọn first hoặc last value khác nhau, tạo parser differential và quyết định sai.

**Câu 13.** JSON.parse có làm prototype pollution ngay khi gặp __proto__ không?

**Trả lời:** Không tự động. Rủi ro có thể xuất hiện khi một object chứa key đặc biệt được merge/assign vào object cấu hình qua code không an toàn.

**Câu 14.** Pydantic extra=forbid ở root có đủ cho ShippingAddress không?

**Trả lời:** Không nếu nested model có policy khác. Phải cấu hình và test từng model thuộc contract.

**Câu 15.** Jackson FAIL_ON_UNKNOWN_PROPERTIES có thay duplicate detection không?

**Trả lời:** Không. Hai cơ chế giải quyết hai rủi ro khác nhau; còn phải kiểm tra AnySetter, annotations và mapper được framework thật dùng.

**Câu 16.** .NET UnmappedMemberHandling.Disallow có ngăn duplicate member names không?

**Trả lời:** Không nên coi đó là duplicate validator; cần một policy/parser check riêng nếu API yêu cầu reject duplicate.

**Câu 17.** Vì sao JSON Patch phải kiểm tra path/op thay vì chỉ reject unknown root fields?

**Trả lời:** Vì JSON Patch diễn tả thao tác qua op và path; client có thể chọn một path không được phép như /role dù object operation đúng schema root.

**Câu 18.** Khi nào có thể có extension map?

**Trả lời:** Khi nghiệp vụ thật sự cần metadata key động, với key/value grammar, count/size/depth limits và không cho key điều khiển quyền/cấu hình bên ngoài.

**Câu 19.** Unknown field rejection có gây khó khăn khi server/client khác version không?

**Trả lời:** Có. Client mới gửi field mới tới server cũ strict sẽ bị reject. Cần version negotiation, compatibility tests và rollout plan, không âm thầm ignore nếu field mang ý nghĩa command.

**Câu 20.** Tại sao không nên log raw unknown key?

**Trả lời:** Key là untrusted, có thể chứa controls, HTML-like text, PII hoặc rất dài, gây log injection, rò rỉ dữ liệu hay metric cardinality cao.

**Câu 21.** Một unknown-field error nên trả những gì?

**Trả lời:** Status nhất quán (400/422 theo API), reason code, path bounded/escaped khi cần và server requestId; tránh phản chiếu raw body.

**Câu 22.** Vì sao schema hợp lệ vẫn cần authorization?

**Trả lời:** Schema chỉ mô tả hình dạng dữ liệu. Một request đúng shape vẫn có thể nhắm resource/tenant mà caller không được phép thay đổi.

**Câu 23.** Tại sao phải test endpoint thật thay vì chỉ model validator?

**Trả lời:** Middleware, serializer settings và body parser thực tế có thể khác unit-test helper, dẫn tới unknown fields lọt qua hoặc coercion không dự kiến.

**Câu 24.** Những bất biến cốt lõi của unknown field rejection là gì?

**Trả lời:** Mọi object được nhận theo contract; mọi field ngoài allowlist bị reject theo policy; duplicate/case ambiguity không làm thay đổi dữ liệu được dùng; không mutation trước validation/authorization; fields server-owned không thể bị client ghi đè; mọi downstream sink có phòng vệ riêng.

## Kết luận

**Unknown field rejection biến JSON request contract thành một ranh giới được thực thi thay vì chỉ là tài liệu tham khảo.** Nó phát hiện typo và schema drift, giảm nguy cơ nhận những field ngoài ý định, đồng thời hỗ trợ chống mass assignment và một số kiểu object-mapping abuse. Nhưng nó chỉ có tác dụng khi parser, validator, deserializer và business code cùng hiểu và sử dụng **đúng một cấu trúc dữ liệu đã được kiểm soát**.

Một triển khai vững chắc phải **đóng schema ở root/nested/array, tách input DTO khỏi domain entity, reject duplicate/case ambiguities theo policy, giới hạn tài nguyên, trả lỗi bounded, quản lý API versions và chỉ thực hiện side effects sau authorization**. Đừng nhầm **additionalProperties:false** hoặc **extra=forbid** với một giải pháp chống mọi injection: các giá trị của known fields vẫn cần SQL/NoSQL parameterization, HTML encoding, path/URL safety và các biện pháp theo từng sink. Khi các lớp này phối hợp, JSON chỉ còn cung cấp **những trường dữ liệu mà endpoint đã cho phép**, không thể tự mở rộng quyền thay đổi hành vi ứng dụng.






