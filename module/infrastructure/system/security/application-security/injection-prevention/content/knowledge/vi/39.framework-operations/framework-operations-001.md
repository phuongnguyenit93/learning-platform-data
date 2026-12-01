# Framework default parser: hiểu và kiểm soát bộ phân tích dữ liệu mặc định để phòng chống injection

> **Chương:** Framework operations  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** *Framework default parser* — những bộ phân tích cú pháp, giải mã, chuyển kiểu và ánh xạ dữ liệu do web framework/runtime cung cấp hoặc tự động kích hoạt. Trọng tâm là xác định khi nào dữ liệu không tin cậy đi từ **HTTP bytes** tới **object/parameter/domain value**, và cách ngăn dữ liệu đó bị diễn giải thành SQL/NoSQL, OS command, LDAP, XPath, template, HTML/JavaScript hoặc cú pháp thực thi ở bước sau.  
> **Giới hạn:** Các ví dụ minh họa nguyên tắc và API quen thuộc; **giá trị mặc định phụ thuộc framework, phiên bản, middleware, cấu hình, hosting platform và adapter**. Phải xác minh phiên bản thực tế bằng tài liệu, cấu hình, dependency lockfile và integration tests trước khi khẳng định một default là an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **parser mặc định của framework** là gì, nằm ở đâu trong HTTP request/response pipeline, khác **validation**, **authorization**, **serialization** và **output encoding** như thế nào.
2. Liệt kê các mặt rủi ro: Content-Type, charset, JSON body, URL/form encoding, query parameters, multipart upload, route/path, cookies/headers, XML/YAML, HTML templates và data binding.
3. Nhận diện sai khác giữa parser của reverse proxy/WAF/API gateway và application, gồm **duplicate keys**, multiple representations, percent decoding, charset và normalization.
4. Xác định những rủi ro khi parser tạo objects/arrays ngoài dự kiến: type confusion, mass assignment, prototype pollution (ở môi trường phù hợp), unsafe deserialization và NoSQL operator injection.
5. Thiết kế ranh giới **parse → typed schema validation → canonicalization theo field → authorization → safe sink API**.
6. Đối chiếu cách tiếp cận của Express/Fastify/NestJS, Flask/Django/FastAPI/Starlette, Spring MVC/Boot, ASP.NET Core và Rails mà không suy đoán các giá trị mặc định giống nhau.
7. Xây chính sách parser: supported media types, bounded body/depth/field/file limits, malformed encoding rejection, unknown/duplicate field handling, error mapping, log redaction và telemetry.
8. Viết unit/integration/security tests để chứng minh dữ liệu đã parse **không trở thành cú pháp thực thi hoặc quyền truy cập ngoài ý định**, kể cả khi parser mặc định thay đổi qua nâng cấp.
9. Lập checklist vận hành, phương án nâng phiên bản, monitoring và case study lỗi parse khác nhau giữa các tầng.

## 1. Framework default parser là gì?

Một **parser** nhận dữ liệu ở biểu diễn nào đó — bytes, token stream hoặc chuỗi có cú pháp — và chuyển thành cấu trúc mà chương trình hiểu được. Trong web framework, “default parser” có thể là:

- Bộ xử lý HTTP request line, headers, path và query string của HTTP server/adapter.
- Bộ giải mã body theo `Content-Type`: JSON, `application/x-www-form-urlencoded`, `multipart/form-data`, text, XML khi được cấu hình.
- Các APIs đọc cookies, route parameters, form fields.
- Object mapper/deserializer từ JSON/form values sang classes hoặc typed DTOs.
- Framework model binder và converter tạo primitive, enum, list, dates.
- Template parser/renderer cho views khi có hoạt động xuất HTML.

**Không phải framework nào cũng tự parse mọi body format.** Có framework cần middleware hoặc explicit call; có framework parse theo route/annotation/type; cùng một framework dùng adapter khác cũng có semantics khác.

### 1.1. “Default” không có nghĩa “an toàn cho mọi nhu cầu”

Một framework có thể làm đúng việc **phân tích JSON hợp lệ** nhưng vẫn tạo object chứa fields không nên được client quyết định:

```json
{
  "displayName": "Nguyễn Thị Ánh",
  "isAdmin": true
}
```

JSON parser không sai khi tạo field `isAdmin`. Sai lầm là **business layer** lấy mọi fields và cập nhật thẳng account mà không giới hạn quyền. Đây là **mass assignment/over-posting**, không phải “JSON parser bị khai thác”.

Tương tự, parser có thể trả string `"O'Connor"` hoàn toàn chính xác, nhưng ứng dụng vẫn bị SQL injection nếu sau đó nối nó vào SQL source.

### 1.2. Bốn câu hỏi then chốt

1. Parser nào đã **thực sự chạy**, với cấu hình và phiên bản nào?
2. Nó diễn giải **bytes/encoding/duplicate keys/types** ra sao?
3. Giá trị sau parser có được **validate và cấp quyền theo trường/operation** không?
4. Giá trị được đưa vào **sink** bằng safe API hay lại bị diễn giải như cú pháp?

### 1.3. Phân biệt các tầng

| Tầng | Chức năng chính | Không tự bảo đảm |
|---|---|---|
| HTTP server/parser | Phân tách request line, headers, body framing | Không chứng minh business input hợp lệ |
| URL/query decoder | Chuyển percent/form encoding thành keys/values | Không tự chống parameter pollution |
| JSON/XML parser | Tạo cấu trúc dữ liệu theo grammar | Không xác định field được phép sửa |
| Model binding | Ánh xạ vào DTO/class/primitive | Không luôn thay object-level authorization |
| Schema validation | Kiểm tra type, shape, limits, enums | Không tự encode HTML/SQL/shell |
| Canonicalization | Chuẩn hóa representation theo contract | Không phải sanitizer đa ngữ cảnh |
| Authorization | Xác định actor được làm gì với object nào | Không tự vô hiệu injection ở query builder |
| Safe sink APIs | SQL binding, DOM text, fixed argv, template values | Không bù cho quyền và parser mismatch |
| Logging/monitoring | Ghi provenance, errors, anomaly | Không phải prevention control |

**Parser là lớp chuyển biểu diễn; hệ thống an toàn phải kiểm soát cả quá trình sử dụng cấu trúc sau parse.**

## 2. Một request đi qua những parser nào?

```mermaid
flowchart TD
    A["Client HTTP bytes"] --> B["CDN / reverse proxy / WAF"]
    B --> C["HTTP server / framework adapter"]
    C --> D["Routing + URL/query decode"]
    C --> E["Content-Type / body reader"]
    E --> F["JSON / form / multipart / XML parser"]
    D --> G["Model binding / DTO"]
    F --> G
    G --> H["Schema validation + field policy"]
    H --> I["Authn + object/action authorization"]
    I --> J{"Business operation"}
    J --> K["DB value binding"]
    J --> L["Fixed executable + argv"]
    J --> M["Template values / safe DOM"]
    K --> N["Response serializer"]
    L --> N
    M --> N
```

### 2.1. Cùng raw request nhưng nhiều representations

Giả sử client gửi query:

```text
?q=a%26b
```

Một parser đúng có thể trả `q = "a&b"`. Nếu hệ thống **decode thêm lần nữa** hoặc nối vào một URL khác không serialize, dấu `&` có thể trở thành parameter separator ở bước sau.

Khác biệt không nằm ở việc “dấu `&` xấu”, mà ở chỗ **tầng tiếp theo quên rằng đó là data**.

### 2.2. Lỗi “parser một lần, dùng hai lần”

Một lớp security kiểm tra `req.query`, nhưng service khác lại đọc raw URL rồi parse theo thư viện khác. Các tầng có thể khác nhau về:

- Duplicate query keys: lấy phần tử đầu/cuối, array hay reject.
- Dấu `+`: khoảng trắng trong form-style encoding, literal plus ở contexts khác.
- Percent-decoding invalid sequences.
- Encoded slash và route normalization.
- Dấu `;` có được coi query separator hay không.
- Charset/Unicode normalization.
- Array/object notation kiểu `a[]=x` hoặc `a[b]=x`.
- Mixed-case headers và duplicate framing headers.

Đây là **parser differential**. Nếu tầng kiểm tra quyền và tầng thực thi diễn giải khác nhau, kẻ tấn công có thể làm sai business intent. Test phải dùng **đường mạng thực từ ingress đến backend**, không chỉ unit test controller.

### 2.3. Không phải mọi lỗi parse đều là injection

Malformed JSON dẫn tới HTTP 400 có thể là hành vi đúng. Duplicate keys bị từ chối là policy hợp lệ. Một request không đến controller vì vượt body limit không chứng minh downstream SQL/HTML an toàn hay không.

Nên phân loại sự kiện thành **expected rejection**, **value preserved**, **structure/authorization drift**, **unexpected side effect**, **parser crash/resource exhaustion** và **inconclusive**.

## 3. Threat model: parser tạo cấu trúc gì và ai được quyền quyết định?

**Trust boundary** quan trọng: bytes do client gửi → keys/values do framework tạo → quyết định nghiệp vụ.

### 3.1. Dữ liệu hợp lệ vẫn không đáng tin

Ví dụ JSON string được parse thành công:

```json
{"title": "Cà phê & Trà"}
```

Backend phải giữ tiếng Việt có dấu và dấu `&`. Nhưng string này **không tự là SQL-safe** nếu bị nối vào query source, hoặc HTML-safe nếu đưa vào `innerHTML`.

### 3.2. Type confusion

Trường hợp schema cần `userId` là một opaque string:

```json
{"userId": "user_123"}
```

Nếu client gửi:

```json
{"userId": {"unexpected": "object"}}
```

Parser JSON trả object đúng grammar. **Schema layer** phải reject. Không dùng giá trị object này như NoSQL filter hoặc ép thành string bằng formatter mơ hồ.

### 3.3. Mass assignment và over-posting

```text
Body input → generic object binder → ORM entity update
```

Nếu class/entity có các fields nhạy cảm như `role`, `isAdmin`, `ownerId`, `tenantId`, `price`, một parser/binder có thể đưa fields client gửi vào object. Business logic cần giới hạn **editable DTO fields** và dùng **server-trusted context** cho ownership và quyền.

### 3.4. Unsafe deserialization khác JSON parsing thông thường

JSON parsing chuẩn tạo strings/numbers/arrays/objects, thông thường **không tự instantiate arbitrary executable classes**. Nhưng custom polymorphic deserializers, type metadata, unsafe YAML loaders hoặc native object serialization frameworks có thể kích hoạt dynamic class resolution/constructors theo cấu hình.

Kiểm tra:
- Object mapper có dùng polymorphic type hints từ input không?
- Class allowlist và expected DTO types?
- Loader có instantiate object types hoặc custom tags không?
- Đường dữ liệu có chạy constructors/hooks bên ngoài validation không?
- Giới hạn depth/size/recursion?

Không gộp mọi JSON parsing vào “deserialization RCE” nếu framework không có tính năng đó.

### 3.5. Prototype pollution và nested object parsers

Trong JavaScript ecosystems, một số thư viện parse query/form thành nested objects có thể xử lý những key names đặc biệt theo cách ảnh hưởng prototype/property lookup, nhất là ở thư viện cũ hoặc cấu hình không an toàn.

Điểm cần kiểm chứng không phải “mọi Express parser đều dễ bị prototype pollution”. Cần xem **exact parser package/version/options**, object construction và merge code. Dùng:

- Key allowlists/schema, reject unknown/nested structures.
- Tránh recursive merge untrusted objects vào application config/security policy.
- Dependency updates và regression tests cho dangerous property names trong sandbox.
- Own-property checks và immutable server-owned policies nếu phù hợp.

### 3.6. Parser resource exhaustion

Một input có thể không khai thác injection nhưng khiến parser tiêu nhiều memory/CPU:

- JSON depth quá lớn hoặc nhiều keys.
- Form fields/parameters quá nhiều.
- Multipart với file lớn, nhiều parts hoặc nested filenames.
- XML entity expansion/DTD resource loading nếu không cấm.
- YAML aliases/anchors/tags hoặc object construction không kiểm soát.
- Charset conversion bất thường và output bùng nổ.

**Bounded parsing** là điều kiện hỗ trợ availability; không đợi schema validator mới giới hạn toàn bộ raw-body size.

## 4. Không có “default parser” thống nhất cho mọi phiên bản

Một ứng dụng dùng cùng ngôn ngữ nhưng cấu hình khác nhau có thể khác hẳn:

- Express trên Node.js kết hợp `express.json()`, `express.urlencoded()` và query parser setting khác nhau.
- NestJS chạy trên Express hay Fastify adapter.
- FastAPI/Starlette có request parsing và typed validation theo route/dependencies.
- Flask, Django triển khai request form/query/json parsing khác nhau.
- Spring MVC/Boot chọn `HttpMessageConverter` theo media type và binder annotations.
- ASP.NET Core dùng input formatters, route/query/form model binding và validation pipeline.
- Rails dùng Rack request parsing, strong parameters và Active Record conventions.

**Không được lấy kết luận “mặc định framework X là an toàn” mà không nêu exact version, middleware order và route behavior.** Một security feature từng là opt-in có thể thành default, hoặc ngược lại, qua major versions.

### 4.1. Cách kiểm tra default trong dự án thực

1. Ghi framework, adapter/server, middleware/plugin list và versions.
2. Xác định parser được kích hoạt tại route nào, theo Content-Type nào.
3. Tạo integration test đo **actual parsed object, status, error** trên running app.
4. Kiểm tra settings cho body size, nesting/parameter limits, charset, duplicate keys và unknown fields.
5. Test gateway/WAF/cache trước app với cùng request.
6. Khi nâng version, chạy golden regression corpus trước deploy.

### 4.2. Tài liệu framework là bắt đầu, không phải kết thúc

Tài liệu API cho biết ý định; môi trường production có thể bị ảnh hưởng bởi:

- Reverse proxy normalization.
- Framework adapter/plugin.
- Custom middleware gọi `JSON.parse` hoặc form parser thêm lần nữa.
- Auto-binding to domain entities.
- Serializer/sanitizer khác ở downstream.
- Các feature flags hoặc environment defaults.
- Driver/ORM options và DB collation.

**Runtime behavior phải được quan sát và kiểm chứng bằng tests.**


## 5. Content-Type dispatch: chọn parser nào cho body?

### 5.1. Một body, nhiều cách hiểu

HTTP request body là bytes; header `Content-Type` thường cho framework biết parser tương ứng. Ví dụ:

| Content-Type | Parser thường dùng | Những điều phải kiểm tra |
|---|---|---|
| `application/json` | JSON parser/message converter | Kiểu JSON, depth, size, duplicate keys, object mapping |
| `application/x-www-form-urlencoded` | Form/query decoder | `+`, percent encoding, duplicate fields, nested notation |
| `multipart/form-data` | Multipart parser | Boundary, parts/files count, filename, temp storage |
| `text/plain` | Text decoder | Charset, Unicode validity, giới hạn bytes |
| `application/xml` / `text/xml` | XML parser khi hỗ trợ/cấu hình | DTD/XXE, entity expansion, namespaces, size |
| `application/yaml` hoặc YAML theo API | YAML loader do app cấu hình | Safe loader, type tags/aliases, parser limits |
| `application/octet-stream` | Binary stream | Quota, MIME/content mismatch, magic bytes, storage policy |
| Unknown/unsupported type | Không parse hoặc reject theo route | Không silent reinterpretation thành “bất kỳ object nào” |

“Thường dùng” không có nghĩa framework mặc định hỗ trợ mọi loại trên. **Nhiều framework không tự parse XML/YAML nếu không có plugin/explicit serializer.**

### 5.2. Parser selection phải theo hợp đồng endpoint

Một API `POST /profiles` chỉ nhận JSON nên yêu cầu Content-Type hợp lệ tương ứng và có thể trả `415 Unsupported Media Type` khi body type không hỗ trợ. Nếu JSON malformed, thường trả 400; nếu schema sai type, nhiều hệ thống trả 400/422 tùy framework và contract.

**Đừng chấp nhận một fallback parser “thử JSON rồi nếu lỗi thì thử YAML/XML”** cho cùng route nếu nghiệp vụ không yêu cầu. Fallback làm tăng grammar ambiguity và attack surface.

### 5.3. Charset mismatch

Một request có bytes UTF-8 nhưng tự khai charset khác có thể bị giải mã sai; hoặc parser bỏ qua/không hỗ trợ charset. Chính sách cần thống nhất:

- Media types và charset được hỗ trợ.
- Strict decoding khi yêu cầu Unicode scalar text/identity.
- Không chuyển bytes không hợp lệ thành replacement characters ở secrets/IDs.
- Không tin rằng HTTP bytes thuần ASCII đồng nghĩa các JSON strings không có Unicode (do `\u` escapes).
- Không normalize raw signed webhook body trước verify.

### 5.4. Content-Type không chứng minh payload an toàn

`Content-Type: application/json` nói về **biểu diễn**, không nói user được quyền gửi `role`, `tenantId` hoặc query object. Dữ liệu parse ra luôn phải đi qua schema validation và authorization.

### 5.5. Content sniffing và response headers

Response serialization là một ranh giới khác:

- JSON API phải dùng serializer và Content-Type phù hợp.
- HTML page phải encode text/attribute/URL/JS contexts.
- `X-Content-Type-Options: nosniff` có thể giảm rủi ro trình duyệt suy đoán type ở một số contexts.
- MIME type download/upload phải theo chính sách, không chỉ extension hoặc client header.

**Body parser đúng không tự tạo output an toàn.**

## 6. URL, query và form parser: duplicate keys, arrays, nesting

### 6.1. Một giá trị khác nhiều giá trị

Ví dụ:

```text
GET /users?role=user&role=admin
```

Các framework/parsers có thể biểu diễn `role` thành:

- First value.
- Last value.
- Array/multi-value collection.
- Validation error nếu route cấm duplicates.

Không có một xử lý “đúng” cho mọi route, nhưng **các lớp security và business phải đồng thuận**.

Với key liên quan authorization, callback URLs, signature hoặc transaction amount, nên **quy định rõ duplicate-key policy**, thường từ chối những keys yêu cầu duy nhất. Tránh dùng first value để kiểm tra quyền, nhưng last value để thực thi.

### 6.2. Nested form/query notation phụ thuộc parser

```text
user[name]=Alice&user[role]=admin
```

Một số parsers xem đây là nested object, một số chỉ là tên key literal, một số tùy option. Nếu controller mong nhận flat string nhưng middleware lại tạo nested object, có thể phát sinh type confusion và mass assignment.

**Không đánh đồng URL encoding với nested-object parsing**. Đây là cơ chế của thư viện/framework cụ thể.

### 6.3. Dấu `+` và percent encoding

Trong `application/x-www-form-urlencoded`, plus thường biểu diễn space. Trong URL path hay JSON string, `+` có thể là ký tự literal. Test cần xác định parser nào đang chạy:

```javascript
const query = new URLSearchParams();
query.set("q", "C++ & Java");

if (query.get("q") !== "C++ & Java") {
  throw new Error("QUERY_ROUND_TRIP_FAILED");
}
```

URLSearchParams giữ semantic value theo form-style encoding; nó **không thay validate full destination URL, host/scheme hoặc HTML attribute safety**.

### 6.4. Framework có thể lưu multi-value APIs

Một route query parser có thể trả:

```text
?tag=blue&tag=green
```

như list; nhưng code `request.args.get("tag")` trong một framework có thể chọn một giá trị. Nếu nghiệp vụ cho nhiều tags, dùng API lấy **tất cả values** và validate số phần tử. Nếu chỉ cho một, kiểm số lượng rồi reject duplicates; không ngẫu nhiên lấy giá trị đầu/cuối.

### 6.5. Query parameters không bao giờ là authorization truth

Không lấy `?tenantId=...` làm tenant context đáng tin. Cùng tên key có thể được parser xử lý nhiều cách, nhưng rủi ro gốc là **tin client về quyền**. Tenant/user identity phải lấy từ authenticated server context; route params/resource IDs vẫn phải được object-level authorize.

## 7. JSON parser: cú pháp hợp lệ không đồng nghĩa schema hợp lệ

### 7.1. JSON value types

JSON có `object`, `array`, `string`, `number`, `boolean` và `null`. Một typed API có thể chỉ cho:

```json
{
  "displayName": "Nguyễn Thị Ánh",
  "newsletterEnabled": false
}
```

Các JSON bodies sau đều có cú pháp hợp lệ nhưng sai schema nếu `displayName` phải là string:

```json
{"displayName": {"unexpected": "object"}}
```

```json
{"displayName": ["Alice", "Bob"]}
```

**Parser chỉ chứng minh syntax.** Validation cần kiểm tra type, required/optional fields, unknown keys, length và constraints.

### 7.2. Duplicate object keys

Ví dụ:

```json
{"isAdmin": false, "isAdmin": true}
```

Nhiều JSON implementations chấp nhận duplicate names và chọn một giá trị, nhưng việc chọn first/last/error khác nhau theo parser và cấu hình. Nếu một security gateway dùng parser khác backend, security decision có thể không đồng nhất.

Lựa chọn vững chắc: **định nghĩa rõ duplicate-key policy**, đặc biệt cho signed payloads và security-sensitive keys. Dùng JSON parser/streaming hooks hoặc middleware hỗ trợ phát hiện duplicates nếu contract yêu cầu reject; không giả định `JSON.parse` trong JavaScript tự phát hiện duplicate keys.

### 7.3. Số lớn và precision

```json
{"quantity": 9007199254740993}
```

Trong JavaScript, numbers thông thường theo IEEE-754 double và **không biểu diễn chính xác mọi integer lớn**. Parser còn có thể xử lý large/exponential numbers khác theo runtime hoặc target type.

Đối với money, IDs hoặc exact counters:

- Chọn schema phù hợp (`string`, decimal type, bounded integer) theo contract.
- Validate range trước business actions.
- Không chuyển silently float thành integer cho permissions/resource IDs.
- Test cross-language serialization/deserialization.
- Không lấy JSON parser mặc định làm bảo đảm exact arithmetic.

### 7.4. Nested depth, object count và memory

Một JSON body nhỏ về bytes nhưng có nhiều nested arrays có thể gây parsing/validation cost lớn. Giới hạn:

- HTTP body bytes.
- Object/array depth và element counts khi parser/schema hỗ trợ.
- Field lengths và aggregate resource limits.
- CPU/timeouts, concurrency và backpressure.
- Error responses không echo toàn bộ body.

Giới hạn ở load balancer **không** thay giới hạn tại app/parser nếu bypass route hoặc ingress config khác.

### 7.5. Strict UTF-8 và Unicode escapes

Body là bytes, nhưng JSON string có thể chứa Unicode qua `\u` escapes. Một parser có thể trả string chứa lone surrogate escape trong một số runtimes dù raw HTTP bytes đều ASCII.

Field policy có thể yêu cầu **Unicode scalar text** và reject invalid representation sau parse. Dùng strict decoding/encoding behavior tương ứng; không dùng `errors="ignore"` với credentials, exact IDs hoặc signed content.

### 7.6. Parse một lần, không đánh thức ngữ pháp thứ hai tùy ý

```js
// RỦI RO: body.search là text nhưng được parse thành query object.
const filter = JSON.parse(req.body.search);

// AN TOÀN HƠN: ứng dụng xác định query structure.
const filter = { title: validatedSearchString };
```

Đối với NoSQL database, check rằng user string không thành operator/field path hoặc raw filter document. Với SQL, bind value, không nối vào query string. Với template, không dùng raw text làm source.

## 8. Form body parsing và model binding

### 8.1. Form parser không tự hiểu business permissions

Một request:

```text
displayName=Alice&role=owner
```

có thể parse thành hai fields. Nếu UI form chỉ hiển thị `displayName`, attacker vẫn có thể tự gửi `role` bằng HTTP client; không được tin rằng “field không có trong form” nghĩa server sẽ không thấy.

Backend cần xác định **editable fields** và kiểm tra action/resource authorization.

### 8.2. Multi-valued fields

Form inputs có thể có repeated fields `hobby=music&hobby=books`. Hãy xác định:

- Field này single hay multi-valued?
- Mọi phần tử có được validate không?
- Giới hạn số values?
- Có các alias/nested key names không?
- Framework chọn first/last/list ở API nào?
- Có dùng cùng parser behavior ở CSRF/security middleware và handler không?

### 8.3. Checkbox/boolean coercion

Một số form binders chuyển strings `"true"`, `"on"`, `"1"` thành boolean theo conventions. Cần test **exact tokens framework nhận**, không tự giả định mọi string không rỗng thành true.

Nếu `isAdmin` hoặc `approved` là privileged field, nó **không được set từ public input** dù converter parse boolean thành công.

### 8.4. Arrays, nested fields và recursion

Một số form parsing libraries hỗ trợ nested notation và configurable depth/parameter limits. Nếu bật depth lớn, input có thể tạo objects phức tạp và resource exhaustion. Với CRUD endpoint bình thường, ưu tiên schema phẳng/typed rõ ràng; chỉ bật nested parsing nếu nghiệp vụ cần và có giới hạn.

### 8.5. Model binder có thể bỏ qua hoặc nhận unknown fields

Frameworks khác nhau về default handling của unrecognized fields:

- Có thể silently ignore.
- Có thể gắn vào generic dictionary.
- Có thể reject theo strict schema.
- Có thể map vào entity/class property.

Chính sách bảo mật cần rõ **unknown-field rejection** cho public write endpoints, đặc biệt nơi mass assignment có hậu quả. Nếu backward compatibility yêu cầu ignore, vẫn phải đảm bảo **không field nhạy cảm nào được bind**.

## 9. Multipart parser và upload boundary

### 9.1. Multipart là cấu trúc nhiều phần

Body `multipart/form-data` chứa một `boundary` trong header, nhiều parts với headers riêng, filenames và content streams. Parser chuyển chúng thành form fields/files.

Rủi ro không chỉ là “file có đuôi lạ”:

- Quá nhiều parts hoặc header fields gây resource pressure.
- Part/file vượt size/quota.
- Filename chứa separators, Unicode, control chars hoặc normalized path variants.
- MIME type do client khai không phản ánh nội dung.
- Temp file storage và cleanup.
- Upload streaming, disk fill, malware/file-format parser.
- Multipart field names trùng nhau và duplicate semantics.
- Nested payloads (SVG/XML/Office archive) với parser khác ở downstream.

### 9.2. Filename là metadata chưa tin cậy

Ví dụ:

```text
filename="invoice 2026 & report.pdf"
```

Đây là dữ liệu để hiển thị, **không nên** là file path vật lý do client quyết định. Lưu object theo **server-generated opaque ID**, kiểm quyền, khi download dùng safe Content-Disposition serialization và HTML-safe output.

Không chỉ xóa `../` rồi cho filename tham gia path join: còn symlink/hardlink, race conditions, percent-decoding, path platform differences và object authorization.

### 9.3. Media type và file content

`Content-Type: image/png` của multipart part có thể do client giả mạo. Nếu nghiệp vụ cần ảnh:

- Validate file size và declared/content format.
- Dùng thư viện decode an toàn, resource limits.
- Xử lý SVG/HTML/XML theo threat model riêng; đừng inline tùy ý.
- Cô lập file processing workload với quyền thấp.
- Kiểm tra output links/download headers theo context.

### 9.4. Limits phải chạy sớm

Body parser đọc toàn bộ upload vào memory trước validation có thể gây DoS. Cần streaming/quota ở ingress/parser trước khi lưu. “Framework có default file size limit” chỉ có ý nghĩa khi xác minh chính xác giá trị và behavior trên version triển khai.

### 9.5. Test multipart parser

| Fixture | Expected outcome |
|---|---|
| Một file hợp lệ trong quota | Stored bằng server object ID |
| File thiếu/malformed boundary | Controlled parse error, không partial side effect |
| Nhiều parts hơn giới hạn | Early rejection/cleanup |
| Repeated filename fields | Chính sách duplicate rõ |
| Filename có `'`/`&`/Unicode | Metadata round-trip, không thành path/HTML source |
| Filename có path separators | Không ảnh hưởng storage path |
| Fake MIME | Content inspection/decoder policy |
| Very large declared/streamed file | Abort/cleanup, không disk fill |
| Interrupted upload | Temp resources được giải phóng |
| SVG/XML embedded | Format-specific secure parser policy |


## 10. Khung policy: những default phải kiểm tra và cấu hình tường minh

Một policy tốt không chỉ ghi “dùng framework parser mặc định”. Nó nên nêu:

| Thuộc tính | Câu hỏi/chính sách mẫu |
|---|---|
| Endpoint + owner | Route nào được phép nhận body? Ai chịu trách nhiệm? |
| Accepted media types | JSON-only, form-only, multipart upload, XML legacy? |
| Charset | UTF-8 theo hợp đồng, hành vi với invalid bytes? |
| Max body bytes | Giới hạn tại gateway và app; khi nào chặn? |
| Max fields/parts/files | Giới hạn count và size multipart/form |
| Max nesting/depth | JSON/XML/nested form/GraphQL complexity? |
| Duplicate keys | Reject, preserve list hay chọn theo documented policy? |
| Unknown fields | Reject, ignore hay extension object riêng? |
| Type coercion | Có cho string-to-number/boolean/date không? |
| DTO allowlist | Những trường nào client được sửa? |
| Normalization | NFC/NFKC, URL decode, path canonicalization ở tầng nào? |
| Error mapping | 400/413/415/422 theo contract; không stacktrace? |
| Downstream sinks | SQL/NoSQL, process, template/DOM, LDAP/XPath, file? |
| Authorization | Actor/tenant/resource lấy từ trusted context nào? |
| Audit/telemetry | Parse errors, rejected fields, rate, privacy controls? |
| Versioning | Framework/adapter/parser version, tests, migration? |

### 10.1. Chặn sớm nhưng không cấm dữ liệu hợp lệ

Một display name có `Nguyễn`, `O'Connor` và `&` vẫn có thể hợp lệ. Chặn ký tự đặc biệt toàn cục thường gây **data loss** mà không khắc phục query/source concatenation. Nếu field là opaque ID cần strict grammar, phải ghi rõ lý do và phản hồi hợp lệ.

### 10.2. Validation chỉ chạy sau khi biết type

Không dùng thao tác `String(input)` đối với object/array chưa validate để ép thành “một giá trị”; một số runtimes sẽ sinh `[object Object]` hoặc dùng custom conversion behavior.

Đúng trình tự:

```text
parse request media type
  → validate object shape
  → validate field primitive types
  → apply field-specific canonicalization
  → validate length/range/enum
  → authorize operation and resource
  → use safe sink API
```

Một số field cần normalize **trước** kiểm tra grammar nếu contract của field dùng canonical representation; các bước chi tiết phải được xác định sao cho **giá trị đã validate chính là giá trị được sử dụng**.

### 10.3. Fail closed khi parser hoặc schema báo lỗi

- Unsupported type → reject với mã lỗi chuẩn.
- Malformed encoding/JSON → reject, không tự chạy parser khác.
- Unknown privileged field → reject/ignore theo documented policy, tuyệt đối không gán vào entity.
- Duplicate sensitive key → reject theo contract.
- Oversize body → stop reading/cleanup.
- Authorization fail → không ghi DB/queue/file/process.
- Parse failure → không echo raw body hoặc secrets trong log.

**Fail closed ở đây không có nghĩa trả 500 hoặc crash.** Có thể trả 4xx có cấu trúc mà không cung cấp chi tiết parser nội bộ.

## 11. Express.js, Fastify và NestJS: parser là cấu hình/adapter

### 11.1. Express: route phải bật đúng middleware

Trong Express, `express.json()` và `express.urlencoded()` là middleware cung cấp body parsing cho media types tương ứng. Việc route có `req.body` với cấu trúc nào phụ thuộc **middleware được gắn, thứ tự và options**.

Ví dụ API JSON nhỏ:

```js
import express from "express";

const app = express();

app.use(express.json({
  limit: "32kb",
  strict: true,
  type: "application/json",
}));

app.post("/profile", (req, res) => {
  const body = req.body;

  if (!body || typeof body !== "object" ||
      Array.isArray(body)) {
    return res.status(400).json({ error: "INVALID_BODY" });
  }

  // Strict field allowlist — không lấy nguyên object để update entity.
  const allowed = new Set(["displayName"]);
  if (Object.keys(body).some(key => !allowed.has(key))) {
    return res.status(400).json({ error: "UNKNOWN_FIELD" });
  }

  if (typeof body.displayName !== "string" ||
      body.displayName.length === 0 ||
      Buffer.byteLength(body.displayName, "utf8") > 256) {
    return res.status(400).json({ error: "INVALID_NAME" });
  }

  // Production: actor/profile authorization + DB bound parameters.
  return res.json({ displayName: body.displayName });
});
```

**Điều code làm được:**

- Bật JSON body parser và đặt body byte limit.
- Check root object không phải array/null.
- Chỉ chấp nhận field `displayName`.
- Không tự copy `isAdmin` hay `tenantId` vào entity.

**Điều code chưa làm:** authn/authz, persistence, Unicode scalar validity cho escaped surrogates, CSRF strategy nếu dùng cookie sessions, generic rate limits, duplicate JSON-key rejection, HTTP gateway consistency, output HTML encoding. Không gọi ví dụ này là giải pháp production hoàn chỉnh.

### 11.2. `extended` form parser và nested objects

Với `express.urlencoded({ extended: ... })`, cách parse nested form fields **phụ thuộc option/parser implementation**. Không giả định `user[role]=admin` luôn thành object hoặc luôn là literal key. Hãy test trên đúng Express version và config.

Khi route không cần nested forms, chọn flat schema, giới hạn parameter count/depth theo capabilities thực của middleware và reject unknown fields.

### 11.3. Query parser defaults có thể đổi theo version

Express query parsing và các settings liên quan có thể khác giữa major versions hoặc qua custom query parser. Một code như:

```js
const userId = req.query.userId;
```

không đảm bảo `userId` là string duy nhất. Nó có thể vắng, lặp hoặc là structure tùy parser. Kiểm kiểu rõ:

```js
if (typeof req.query.userId !== "string") {
  return res.status(400).json({ error: "INVALID_USER_ID" });
}
```

Kiểm tra thêm duplicate-key policy bằng cách nhìn raw query/URL parser đáng tin **nếu endpoint yêu cầu duy nhất**. Một runtime đã biến duplicates thành last value có thể làm mất bằng chứng số lần xuất hiện, nên chọn parser/settings hoặc request validation đúng tầng.

### 11.4. Prototype pollution là vấn đề tổ hợp

Một số nested-object parsing/merge code có thể xử lý keys như `__proto__`, `constructor` hoặc `prototype` không an toàn. Rủi ro phụ thuộc libraries, versions và việc sử dụng objects/merge về sau.

Cách phòng thủ:

- Không gộp `req.body` trực tiếp vào global config/authorization options.
- Validate keys và types, reject unknown fields.
- Dùng parser versions đã vá và dependency auditing.
- Dùng object shape rõ, own-properties khi phù hợp.
- Test nested key handling trong sandbox, không tự công bố framework nào mặc định vulnerable.

### 11.5. Fastify: body parsing và schema validation

Fastify có content-type parsing tích hợp cho những types thông dụng và hỗ trợ route schemas/validation. Tuy vậy, **schema chỉ bảo vệ các trường được định nghĩa đúng**; route có thể custom content-type parser hoặc bypass validation bằng cách lấy raw body.

Ví dụ khái niệm:

```js
const createProfileSchema = {
  body: {
    type: "object",
    required: ["displayName"],
    additionalProperties: false,
    properties: {
      displayName: { type: "string", minLength: 1, maxLength: 100 },
    },
  },
};

// Route registered with the schema; authz/persistence omitted.
// fastify.post("/profiles", { schema: createProfileSchema }, handler);
```

Lưu ý schemas và validation/coercion/unknown-properties behavior có thể phụ thuộc **Fastify/Ajv options**; hãy xác minh actual runtime, không giả định `additionalProperties:false` sẽ có cùng error shape trong mọi config.

### 11.6. NestJS adapter và DTO validation

NestJS có thể sử dụng Express hoặc Fastify adapter, nên raw parser/body/query semantics có thể khác. ValidationPipe với `whitelist`/`forbidNonWhitelisted` và transform settings có thể giúp enforce DTO policy **khi được cấu hình**, nhưng không thay object-level authorization.

Ví dụ khái niệm:

```ts
// Cấu hình tùy ứng dụng, không phải mặc định của mọi project.
app.useGlobalPipes(new ValidationPipe({
  whitelist: true,
  forbidNonWhitelisted: true,
  transform: true,
}));
```

`transform:true` không có nghĩa mọi conversion đều an toàn; cần explicit DTO validators, primitive/array validation, strict options cho security-sensitive fields.

### 11.7. Test cần có trên Node.js frameworks

- JSON root array/null vs object.
- Wrong/missing Content-Type.
- Duplicate JSON keys và duplicate query params.
- Nested form keys và dangerous property names.
- Unknown fields như `role`, `tenantId`.
- Boolean/number/string coercion.
- Unicode/lone surrogate, body size/depth.
- Malformed JSON có structured 4xx.
- Route handler chỉ dùng authenticated context.
- XSS output và SQL/NoSQL sinks dùng APIs an toàn.

## 12. Flask, Django và FastAPI: parsed values và schema là hai tầng

### 12.1. Flask: `request.get_json` và `request.args`

Flask/Werkzeug cung cấp APIs đọc query, form và JSON. `request.get_json()` parse body dưới JSON media type theo những hành vi/config cụ thể; việc lỗi dẫn đến status nào phụ thuộc phiên bản và options như silent/force. **Không nên dùng `force=True` làm mặc định** trên public endpoints nếu nghiệp vụ yêu cầu Content-Type đúng, vì nó bỏ qua media-type check.

`request.args` là multi-value collection; có thể cần API `getlist` để kiểm số giá trị trùng.

Ví dụ:

```python
from flask import Flask, jsonify, request

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024

@app.get("/search")
def search():
    values = request.args.getlist("q")

    if len(values) != 1:
        return jsonify(error="INVALID_Q_COUNT"), 400

    query = values[0]
    if not query or len(query.encode("utf-8")) > 256:
        return jsonify(error="INVALID_Q"), 400

    # Production: bound SQL parameters, authz, safe HTML rendering.
    return jsonify(query=query)
```

**Chưa xử lý trong ví dụ:** whitespace/Unicode normalization theo field, access control, canonical ID, huge number of unknown query keys, gateway parser differential. Response JSON không đồng nghĩa an toàn nếu frontend lấy data rồi gán vào `innerHTML`.

### 12.2. Django: `QueryDict` và JSON body

Django `request.GET` / `request.POST` dùng cấu trúc multi-value như `QueryDict`. `getlist` cho phép xem tất cả giá trị của một key; lấy một value bằng `get` có thể làm mất thông tin duplicates khi contract yêu cầu singleton.

`request.POST` chủ yếu cho form data; JSON body thường được parse bằng `json.loads(request.body)` hoặc layer của Django REST Framework — không suy rằng Django core auto-populate JSON vào `request.POST`.

Ví dụ conceptual Django view:

```python
import json
from django.http import JsonResponse

def profile_preview(request):
    if request.method != "POST":
        return JsonResponse({"error": "METHOD_NOT_ALLOWED"}, status=405)

    content_type = request.content_type
    if content_type != "application/json":
        return JsonResponse({"error": "UNSUPPORTED_TYPE"}, status=415)

    try:
        body = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "INVALID_JSON"}, status=400)

    if not isinstance(body, dict) or set(body) != {"displayName"}:
        return JsonResponse({"error": "INVALID_FIELDS"}, status=400)

    name = body["displayName"]
    if not isinstance(name, str) or not (1 <= len(name) <= 100):
        return JsonResponse({"error": "INVALID_NAME"}, status=400)

    return JsonResponse({"displayName": name})
```

Code minh họa cần thêm **body size limits** ở web server/Django settings trước `request.body`, authn/CSRF theo application contract, Unicode scalar validation và object authorization. Exact Content-Type matching trong route có thể điều chỉnh để chấp nhận supported parameters như charset theo policy.

### 12.3. Django templates autoescaping không phải XML/URL/JS sanitizer

Django template escaping phù hợp nhiều HTML text contexts khi cấu hình đúng; `safe`/`mark_safe` là đường vượt bảo vệ. Một body parser an toàn không sửa XSS nếu template cho raw HTML, hoặc SQL injection nếu code ghép raw SQL.

### 12.4. FastAPI và Starlette

FastAPI sử dụng Starlette cho HTTP/request handling và Pydantic cho dữ liệu typed theo route. Nó có thể tự parse JSON/body và trả lỗi validation có cấu trúc. Nhưng độ nghiêm ngặt phụ thuộc:

- Kiểu model/field.
- Pydantic major version và mode.
- Type coercion rules.
- `extra` policy cho unknown fields.
- Validation dependencies và những đường code lấy trực tiếp `Request`/`request.json()`.
- Content-Type behavior của route/version.

Ví dụ model theo Pydantic v2-style:

```python
from pydantic import BaseModel, ConfigDict, Field, StrictStr

class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: StrictStr = Field(min_length=1, max_length=100)
```

Model này từ chối unknown fields và đòi string cho `display_name`. Nó chưa tự xác minh **Unicode scalar text**, object-level authorization, storage rules hoặc HTML-safe output. Nếu một project dùng Pydantic v1, cú pháp config khác.

### 12.5. Starlette multipart form APIs cần quota

Request form parsing có những options/capabilities về số fields/files, part size tùy Starlette version. Khi nhận uploads, phải kiểm tra **limit mặc định và cách giới hạn hiệu lực ở actual runtime**; không chỉ dựa vào model validator chạy sau khi toàn file đã được đọc.

### 12.6. Python-specific pitfalls

- `bool("false")` là `True` trong Python, nếu code tự ép boolean theo truthiness: đừng dùng thay type validation.
- `isinstance(True, int)` trả `True` vì bool là subclass của int: validators cho exact integer có thể cần loại bool.
- `json.loads` có các behaviors như duplicate names/number parsing; nếu contract cần strict duplicate rejection, phải cấu hình/parser hook.
- Unicode `\u` escapes có thể cần scalar validation sau parse.
- Dictionary unpack `entity.__dict__.update(input)` có thể gây mass assignment.
- Jinja2 `Template(user_input).render()` có thể biến dữ liệu thành template source.


## 13. Spring MVC/Boot: HTTP message converters và data binding

### 13.1. `@RequestBody` khác `@RequestParam` và `@ModelAttribute`

Trong Spring MVC, request data có thể đến controller theo nhiều đường:

- `@RequestBody`: body được chuyển qua `HttpMessageConverter` phù hợp (thường JSON qua Jackson khi dependency/config có).
- `@RequestParam`: query/form parameters được bind vào method parameter.
- `@PathVariable`: route-matched path variables.
- `@ModelAttribute`: data binder map request parameters vào object properties, thường hữu ích cho forms.
- Multipart APIs cho files/parts tùy setup.

**Không mặc định mọi request đều đi qua Jackson/JSON.** Một endpoint nhận form binder có thể có policy khác DTO nhận JSON.

### 13.2. DTO tách entity là lớp bảo vệ quan trọng

Ví dụ Java (minh họa Spring MVC + Bean Validation khi dependency/validation được bật):

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record ProfilePatch(
    @NotBlank @Size(max = 100) String displayName
) {}

@RestController
@RequestMapping("/api/profiles")
class ProfileController {

    @PatchMapping("/{id}")
    ResponseEntity<?> update(
        @PathVariable String id,
        @Valid @RequestBody ProfilePatch patch
    ) {
        // TODO production:
        // identify current actor, authorize profile id,
        // update only displayName using ORM/SQL bound parameters.
        return ResponseEntity.ok(
            java.util.Map.of("displayName", patch.displayName())
        );
    }
}
```

Đoạn code không tự ngăn việc app cho role trái quyền nếu controller làm sai. **DTO chỉ chứa `displayName` giúp thu hẹp surface**, nhưng unknown JSON properties được ignore hay reject là **Jackson/deserializer configuration-dependent**. Nếu cần strict unknown-field rejection, phải cấu hình/test.

### 13.3. `@ModelAttribute` và property binding

Một form có thể chứa keys không hiển thị trên UI, ví dụ `isAdmin`. Nếu binder gắn trực tiếp request parameters vào full domain entity, đó là nguy cơ **mass assignment**.

Biện pháp:

- Dùng dedicated form DTO với only editable properties.
- Hạn chế allowed/disallowed fields hoặc explicit binding policy khi phù hợp.
- Kiểm conversion errors và data validation.
- Authz luôn dựa server-side principal/resource lookup.
- Không dùng domain entity với security-sensitive setters làm public input type trừ khi có kiểm soát rõ.

### 13.4. Jackson type handling

Jackson là thư viện mạnh, cho nhiều kiểu JSON→Java objects và có hỗ trợ polymorphic deserialization theo cấu hình. Không bật default typing/class name từ untrusted input tùy tiện. Dùng explicit DTO types và subtype allowlist khi thật sự cần polymorphism.

Test:

- Root array vs object.
- Numeric overflow, enum coercion và string-to-number.
- Unknown fields/aliases.
- Duplicate JSON property handling theo policy.
- Polymorphic type tags nếu được dùng.
- Deep/large JSON quotas.
- Unicode/text round-trip.
- Error response không chứa internal stacktrace.

**Không khẳng định một Jackson version/config cụ thể an toàn hay không khi chưa kiểm deployment.**

### 13.5. Spring Expression Language (SpEL) và template injection

Spring có khả năng đánh giá expressions phục vụ cấu hình/ứng dụng. Một string bình thường sau JSON parse **không nên được đưa thành raw expression source**. Nếu ứng dụng gọi expression parser với dữ liệu người dùng, parser đã chuyển từ “data” sang **code-like language**.

Đúng hướng: cố định expression/template, bind variables theo API nếu engine hỗ trợ, giới hạn operations/classes và kiểm authorization. **JSON parser không có nhiệm vụ chặn SpEL injection ở bước sau.**

### 13.6. Spring MVC integration test matrix

| Test | Điều cần xác minh |
|---|---|
| JSON Content-Type + valid DTO | Chấp nhận, đúng typed value |
| Unsupported media type | Controlled 415 theo route contract |
| Unknown `isAdmin` | Reject/ignore đúng policy, entity không đổi quyền |
| Duplicate keys | Theo parser config; không ambiguous authz |
| Invalid boolean/integer | Validation/conversion error rõ |
| Multipart/form endpoint | Binder không gán privileged fields |
| SQL operations | JPA/driver value binding, tenant scope |
| Template render | Plaintext không thành expression/HTML source |
| JSON polymorphic metadata | Không instantiate unapproved classes |
| Body/depth vượt limit | Rejection + resource safety |

## 14. ASP.NET Core: input formatters, model binding và validation

### 14.1. Những nguồn model binding

ASP.NET Core có model binding từ route, query, form, headers và body/input formatters, tùy MVC/minimal API/endpoint type và annotations. JSON serialization thường dùng `System.Text.Json` trong cấu hình hiện đại, nhưng options hoặc serializer thay thế có thể làm khác behavior.

**Không coi tất cả sources tương đương**. Một `id` lấy từ route phải được authorize; một `tenantId` lấy từ body không được thay principal context.

### 14.2. Tách request model khỏi entity

Ví dụ controller conceptual:

```csharp
using System.ComponentModel.DataAnnotations;
using Microsoft.AspNetCore.Mvc;

public sealed class UpdateProfileRequest
{
    [Required]
    [StringLength(100, MinimumLength = 1)]
    public string DisplayName { get; init; } = "";
}

[ApiController]
[Route("api/profiles")]
public sealed class ProfilesController : ControllerBase
{
    [HttpPatch("{id}")]
    public IActionResult Patch(
        string id, [FromBody] UpdateProfileRequest request)
    {
        // Production: resolve authenticated actor and authorize id.
        // Update only editable DisplayName on server-loaded entity.
        return Ok(new { displayName = request.DisplayName });
    }
}
```

`[ApiController]` có conventions hỗ trợ validation responses khi model state invalid, nhưng exact behavior phụ thuộc setup. Đây **không** phải bằng chứng runtime auto-reject mọi unknown JSON property. Nếu app cần `Disallow` unknown members, kiểm serializer options và test.

### 14.3. Mass assignment ở ASP.NET

Nếu request model cũng chứa `IsAdmin`, `OwnerId`, `TenantId` và controller gán toàn bộ values sang entity, framework không thể đoán field nào user không có quyền sửa.

Cách tốt hơn:

- Input DTO chỉ gồm editable fields.
- Explicit field mapping vào domain entity đã được load/authorize.
- Object/action-level authorization tách khỏi model validation.
- Không bind full entity trực tiếp trên public update endpoint.
- Test gửi thêm security-sensitive keys và xác minh **server-managed fields không đổi**.

### 14.4. JSON number/string/date conversion

Kiểm parser options cho:

- Unknown properties.
- Case-insensitive property names hoặc naming policies.
- Type coercion/number handling.
- Nullability/required fields.
- Dates/timezones/enum representations.
- Collection depth/body limits.
- Unicode escaping và invalid representations.

Điều từng đúng với một `System.Text.Json` version không được tự áp cho version khác. Nếu application chọn Newtonsoft.Json hoặc custom converters, review các settings như type metadata và custom deserialization.

### 14.5. Razor và HTML output

Razor thường có HTML encoding cho interpolated strings theo context, nhưng helper/markup APIs cho raw HTML như `Html.Raw` có thể bỏ qua escaping.

**Body parse ra đúng string không tự làm nó an toàn khi đưa vào `Html.Raw` hoặc JavaScript source.** Dùng safe template binding, URL validation và context-specific serialization; kiểm browser behavior với text chứa `<`, `"`, `&`, Unicode.

### 14.6. ASP.NET Core test matrix

- JSON body vs form/query/route model binding.
- Unknown security-sensitive keys và duplicate names.
- Validation of nullable/required/enum fields.
- Exact numeric representations cho IDs/money.
- Antiforgery/CSRF khi dùng cookie-authenticated forms theo app design.
- Upload/file size quotas và content inspection.
- HTML/Razor output encoding.
- Authenticated user vs request-supplied tenant/role.
- Serializer update behavior, unknown property policies.
- Middleware order, exception handling và safe error responses.

## 15. Rails: Rack parsing, Strong Parameters và Active Record

### 15.1. Request parameters và nested structures

Trong Rails, Rack và ActionController xử lý query/form/body params theo stack được cấu hình. Nested params thường rất tiện cho forms, nhưng làm tăng khả năng body chứa properties mà UI không hiển thị.

Chính sách:

- Allowed attributes được định nghĩa ở controller/service layer.
- Strong Parameters được dùng đúng nơi để permit những fields có quyền sửa.
- Không gán nguyên `params` vào model hoặc gọi `permit!` trên untrusted request chỉ để tránh validation error.
- Object/tenant authorization phải chạy trước update.

### 15.2. Ví dụ Strong Parameters

```ruby
class ProfilesController < ApplicationController
  def update
    profile = current_user.profiles.find(params[:id])

    if profile.update(profile_params)
      render json: { displayName: profile.display_name }
    else
      render json: { error: "INVALID_PROFILE" },
             status: :unprocessable_entity
    end
  end

  private

  def profile_params
    params.require(:profile).permit(:display_name)
  end
end
```

Ví dụ chỉ cho `display_name`, lấy profile qua relationship với user đã xác thực. Trong production cần policy chi tiết, CSRF/authn, validations, error disclosure control, nil/missing params handling và tenancy setup.

**Strong Parameters không tự là SQL escaping.** Active Record query APIs an toàn cần được dùng đúng, đặc biệt không gắn raw user strings vào `order`/`where`/raw SQL fragments.

### 15.3. Rails templates và HTML-safe strings

Rails view helpers thường HTML-escape ordinary values theo ngữ cảnh, nhưng các cơ chế đánh dấu string là HTML-safe/raw có thể bypass lớp đó. Kiểm review:

- `raw` và `html_safe` trên input chưa tin cậy.
- User-provided `href` hoặc image URL destinations.
- Markdown/rich HTML sanitize policy.
- JavaScript embedding.
- Admin/support dashboards và email templates.

### 15.4. Rails parser/parameter limits

Rack/Rails có giới hạn liên quan nesting/parameters/bytes tùy phiên bản, cấu hình và server. Không khẳng định những giới hạn mặc định là đủ cho public uploads hoặc GraphQL/JSON inputs; test thực tế.

### 15.5. Các bài test Rails nên có

- Nested form keys và unknown attributes.
- Mass assignment test với `role`/`owner_id`.
- Query params lặp và parameter order.
- Active Record query structure với quotes/semicolon.
- Route/path normalization và redirect URL validation.
- Multipart filename/size constraints.
- ERB rich-text output với literal `<b>`.
- Strict/known model fields sau framework upgrades.

## 16. So sánh các framework: không đánh đồng parsing và bảo mật

| Ecosystem | Entry point điển hình | Điểm cần tự kiểm |
|---|---|---|
| Express | JSON/urlencoded/query middleware | Middleware order, nested parser, body limits, DTO allowlist |
| Fastify | Content-type parser + route schema | Schema validator/coercion, body limit, custom plugins |
| NestJS | Express/Fastify adapter + pipes | Adapter semantics, ValidationPipe options, DTO transforms |
| Flask | `request.get_json`, `args`, `form` | Multi-values, media type, size quota, schema ngoài core |
| Django | `QueryDict`, request body, DRF parser nếu dùng | JSON/form distinction, duplicate values, model/form field policy |
| FastAPI | Starlette request + Pydantic | Type coercion, extras, file/form limits, direct Request bypass |
| Spring | `HttpMessageConverter`, `@ModelAttribute` | Jackson settings, data binding, DTO fields, SpEL escapes |
| ASP.NET Core | Input formatters/model binding | Serializer options, attribute sources, validation and over-posting |
| Rails | Rack params + Strong Parameters | Nested params, `permit` scope, raw SQL/HTML helpers |

**Đọc bảng như danh sách điểm phải kiểm chứng, không phải bảng chấm framework nào “an toàn hơn”.** Một hệ thống với explicit schema, code review và defense-in-depth có thể an toàn hơn một ứng dụng dùng framework có nhiều bảo vệ mặc định nhưng bị bypass qua custom code.


## 17. XML default parser: DTD, external entities và resource access

### 17.1. XML parser có nhiều tính năng không phải ứng dụng nào cũng cần

XML parsers có thể hỗ trợ DTD, general/parameter entities, external subsets, XInclude, XML Schema, XSLT và namespace processing. **Nếu một tính năng cho phép truy cập tài nguyên ngoài ý muốn**, dữ liệu XML chưa tin cậy có thể dẫn tới XXE, SSRF, file disclosure hoặc resource exhaustion.

Không có quy tắc chung “XML parser mặc định luôn tắt external entities”. Việc này phụ thuộc **thư viện, phiên bản, cách tạo parser, options và bộ xử lý phụ trợ**.

### 17.2. Plain XML không đòi external DTD

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message>Xin chào &amp; cảm ơn</message>
```

`&amp;` là predefined XML entity. Nếu ứng dụng chỉ nhận một tài liệu `message` đơn giản thì thường không cần DTD/external entities.

Chính sách nên có:

- Cấm DOCTYPE/external entity resolution khi không cần.
- Resolver **deny by default**, không tải file/HTTP URL.
- Limit bytes, depth, entity expansion và time.
- Kiểm tra separate XSLT/XInclude/schema imports nếu workflow dùng chúng.
- Bắt parse errors có kiểm soát, không echo raw XML hay file paths.
- Test trên parser/runtime thật.

### 17.3. Python minh họa với `defusedxml`

```python
from defusedxml import ElementTree

def parse_message(xml_bytes: bytes) -> str:
    root = ElementTree.fromstring(
        xml_bytes,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )
    if root.tag != "message":
        raise ValueError("INVALID_ROOT")
    return root.text or ""
```

`defusedxml` là dependency riêng, không phải toàn bộ API của `xml.etree.ElementTree` chuẩn. Các options/API cần được xác minh trên phiên bản cài đặt. Đoạn code minh họa policy “không cần DTD”; còn thiếu size/DTD quota, schema, authz và downstream output safety.

### 17.4. Java JAXP/.NET/Node XML

Java DOM/SAX/StAX, XSLT và Schema factories có các features khác nhau để ngăn external DTD/entities/resource loading. .NET `XmlReaderSettings`/`DtdProcessing`/`XmlResolver` có policy riêng. Node.js thường dùng thư viện XML do project chọn; không thể suy một parser default cho mọi Node project.

**Test “không có file/network access ngoài ý định”** bằng mock resolver/blocked egress trong sandbox; không cần cho parser truy cập secrets thật.

## 18. YAML default loader và unsafe object construction

### 18.1. YAML có tags, anchors và aliases

YAML ngoài scalars/list/map còn có tags và alias constructs. Tùy thư viện/loader, các features có thể tạo custom objects hoặc làm tăng resource usage.

Nếu dữ liệu YAML đến từ nguồn không tin cậy, chọn **safe loader** và **typed schema**. Không dùng object-constructing loader chỉ vì nó tiện cho internal configuration.

### 18.2. PyYAML ví dụ

```python
import yaml

def parse_public_config(raw: str) -> dict:
    config = yaml.safe_load(raw)

    if not isinstance(config, dict):
        raise ValueError("INVALID_ROOT")

    if set(config) != {"name", "enabled"}:
        raise ValueError("INVALID_FIELDS")

    if not isinstance(config["name"], str):
        raise ValueError("INVALID_NAME")

    if type(config["enabled"]) is not bool:
        raise ValueError("INVALID_ENABLED")

    return config
```

**Safe loader không có nghĩa mọi thứ đều đã an toàn:**

- Alias/nesting/size có thể cần resource limits.
- Implicit scalar type resolution khác nhau theo YAML parser/version.
- Duplicate mapping keys có thể bị lấy last/first hoặc reject tùy thư viện.
- Business validation và authorization vẫn bắt buộc.
- Không tự merge các keys từ YAML vào sensitive server settings.
- Không tự fallback JSON→YAML nếu API chỉ hỗ trợ JSON.

### 18.3. Test YAML parser policy

| Fixture | Kỳ vọng |
|---|---|
| Cấu trúc map hợp lệ | Typed DTO, chỉ editable keys |
| Unknown key như `role` | Reject |
| Unknown YAML tag | Safe loader không instantiate class |
| Duplicate mapping keys | Theo strict duplicate policy |
| Very deep aliases/objects | Resource limit hoặc controlled rejection |
| String nhìn giống boolean/date | Value theo documented scalar policy |
| Extra trailing document | Reject nếu endpoint chỉ cho một document |
| Invalid UTF-8 | Decode error theo charset policy |

## 19. Route/path parser: normalized value và object authorization

### 19.1. Route parameter là structure

Trong route `/files/{fileId}`, slash phân tách segments. Percent-encoded slash `%2F` hoặc `%252F` có thể được decode/reject khác nhau giữa reverse proxy và backend router. Một số stacks còn xử lý backslash, duplicate slash, semicolon path parameters hoặc dot segments theo cách riêng.

Cần kiểm soát:

- Một canonical parsing representation cho route ID.
- Opaque ID grammar rõ ràng, không arbitrary filesystem path.
- Validate sau những normalization mà application thực sự sử dụng.
- Map ID tới server-managed storage.
- Object/tenant authz trước khi trả/tạo file.
- Test ingress + router + downstream lookup.

### 19.2. ID validator mẫu

```python
import re

FILE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

def validate_file_id(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("INVALID_FILE_ID")
    if FILE_ID.fullmatch(value) is None:
        raise ValueError("INVALID_FILE_ID")
    return value
```

Một encoded slash có thể bị route/parser reject trước khi đến validator. Điều này là parser rejection; đừng từ đó kết luận filesystem containment hoặc authorization đã được thử.

### 19.3. Path canonicalization không giải quyết symlink/race

Ngay cả khi input không có `..`, storage mapping có thể trỏ tới file ngoài quyền, symlink hoặc object ID đoán được. Dùng server-managed resource IDs, permission checks, filesystem isolation và cơ chế mở file hạn chế race khi phù hợp.

### 19.4. Cache keys cũng phải nhất quán

Edge cache/router và app phải hiểu canonical route/query tương thích với authorization context. Không cache private responses dựa trên raw URL mà bỏ qua authenticated principal hoặc các normalized keys ảnh hưởng tài nguyên.

## 20. Headers, cookies và trusted proxy settings

### 20.1. HTTP request framing là parser boundary

Nếu reverse proxy và backend diễn giải request framing không đồng nhất, có thể có request smuggling/desynchronization. Cần:

- HTTP servers/proxies được vá, cấu hình nhất quán.
- Reject malformed/ambiguous framing.
- Giới hạn header size/count.
- Test interoperability an toàn trên staging.
- Không đoán tính an toàn từ một middleware đơn lẻ.

### 20.2. `X-Forwarded-*` không phải dữ liệu tin cậy tự thân

Proxy metadata như `X-Forwarded-For`, `X-Forwarded-Proto` và `X-Forwarded-Host` chỉ nên được tin khi nguồn là **trusted proxy** và ingress strip/overwrite headers do client tự gửi.

Nếu cấu hình trust proxy sai, ứng dụng có thể:

- Ghi nhầm client IP, áp rate limit sai.
- Sinh absolute redirect/reset URLs có host ngoài chính sách.
- Đánh giá HTTPS/origin sai.
- Ghi security audit với actor/location giả.

**Đừng lấy raw Host/Forwarded header làm trusted application origin** cho password reset, OAuth callback hoặc signed links; dùng configured trusted origins.

### 20.3. Cookies và session identity

Cookie parser đọc names/values, **không tự chứng minh session được xác thực**. Cookie-authenticated endpoints cần signed/encrypted/session-store token handling phù hợp, expiry/rotation và CSRF controls theo threat model.

Test duplicate cookie names/malformed values theo parser behavior; không log session secrets trong parse errors. `Secure`/`HttpOnly`/`SameSite` attributes là chính sách cookie layer, không phải JSON body parser behavior.

### 20.4. Response header injection

Không tạo header source bằng concatenation với newline hoặc raw user strings. Dùng framework header-setting APIs và value constraints; log header parse errors dưới dạng structured/redacted events.

## 21. Security gateway, signatures và parser consistency

### 21.1. Gateway/WAF vs backend

WAF có thể inspect một representation còn backend parse representation khác. Cần test:

- Duplicate parameters và JSON keys.
- Encoded delimiter/decode count.
- Content-Type/charset variants.
- Route canonicalization và headers.
- Different nested form object parsers.
- Actual business authorization outcome.

**WAF “pass” không chứng minh backend input an toàn.** Backend vẫn phải có typed validation, authz và safe sink APIs.

### 21.2. Webhook signatures và raw bytes

Nhiều webhook providers ký raw HTTP body. Nếu ứng dụng parse/normalize/serialize lại trước verify, bytes đã đổi.

```mermaid
flowchart TD
    A["Bounded raw request bytes"] --> B["Verify provider signature contract"]
    B -->|"Invalid"| X["Reject without side effect"]
    B -->|"Verified"| C["Parse Content-Type"]
    C --> D["Strict typed schema"]
    D --> E["Authz/ownership + idempotency"]
    E --> F["Business action"]
```

Nếu provider ký **canonical JSON** thay raw bytes, phải tuân đúng canonicalization algorithm. Không suy một thứ tự duy nhất cho mọi provider; nguyên tắc là **verify representation được protocol quy định**.

### 21.3. Middleware order và resource limits

Nếu parser chạy trước authn, server vẫn có thể bị ép dùng nhiều memory/CPU trên unauthenticated requests. Đặt ingress/body/part limits sớm, không tạo side effects trong parser và có rate control phù hợp.

### 21.4. Error handling là một boundary

- Malformed JSON/XML → structured 4xx, không internal stack traces.
- Oversized body → reject/cleanup, tránh partial file writes.
- Unsupported Content-Type → reject, không parser fallback bất ngờ.
- Duplicate sensitive keys → deterministic policy.
- Logs ghi error code, route và safe metadata; không raw credentials/body/PII.

## 22. Parser output vẫn có thể bị injection ở các sinks

| Downstream sink | Lỗi sau parse | Cơ chế phòng vệ |
|---|---|---|
| SQL/ORM | Nối string value vào SQL source | Prepared statements/value binding; identifiers allowlist |
| NoSQL | Dùng raw parsed object làm filter/operator | Explicit fixed query shape, typed values |
| Shell/process | Nối text vào shell command string | Fixed executable, argv tách biệt, options allowlist |
| LDAP | Ghép raw username vào filter grammar | LDAP filter encoding/SDK theo RFC |
| XPath/XQuery | Ghép untrusted text vào expression | Variable/parameter binding |
| Template | Compile untrusted string như template source | Fixed template, values bound, escape output |
| HTML/DOM | Dùng `innerHTML`/raw helper | `textContent`, template autoescape, rich sanitizer |
| URL | Dùng user string làm full `href`/redirect | URL parser, scheme/host/port policy |
| File path | Dùng route value làm filesystem path | Server-managed ID, containment, authz |
| AI/tool executor | Tin văn bản giả role/tool commands | Structured roles, tool argument authorization |

**Không dùng parser validation làm substitute cho các protections này.** Một body có string `"O'Connor"` hợp lệ vẫn có thể gây SQL injection nếu code dựng SQL bằng concat. Một string `"<b>Hi</b>"` hợp lệ vẫn có thể tạo HTML node nếu app gán vào `innerHTML`.

### 22.1. SQL minh họa

```python
# KHÔNG NÊN:
sql = "SELECT id FROM users WHERE name = '" + user_name + "'"

# NÊN:
sql = "SELECT id FROM users WHERE tenant_id = ? AND name = ?"
params = (trusted_tenant_id, validated_user_name)
```

### 22.2. DOM minh họa

```javascript
// KHÔNG NÊN:
element.innerHTML = userText;

// NÊN với plaintext:
element.textContent = userText;
```

### 22.3. Process minh họa

```python
# NÊN: executable cố định, tách arguments; validate tool-specific options.
argv = [
    "/opt/approved/bin/converter",
    "--input-id", validated_internal_id,
]
# Chạy trong sandbox/quota khi business thật sự cần; không nối shell text.
```

### 22.4. Authorization tách parser và serializer

Client gửi `tenantId` trong JSON không có quyền thay authenticated tenant. Các route/body values chỉ là **candidates**. Server phải load resource và check ownership/action ở backend. Nếu parser/security filter đọc khác handler, có thể xảy ra bypass dù mỗi parser riêng lẻ hoạt động đúng grammar.


## 23. Case study 1: duplicate query keys khiến authz và business handler hiểu khác

### 23.1. Tình huống

Một API nội bộ có route:

```text
GET /api/reports?scope=own
```

Policy cho caller chỉ xem báo cáo thuộc bản thân. Giả sử một middleware kiểm `scope` theo **first value**, còn handler chọn **last value** từ same query; request có duplicate key có thể làm hai tầng hiểu khác nhau.

Đây là **parser differential/authorization issue**, không tự kết luận có một exploit trên hệ thống cụ thể.

### 23.2. Sai lầm về kiến trúc

```text
HTTP query with duplicate keys
  → security middleware: sees first scope
  → application handler: sees last scope
  → DB query selection using handler value
```

Nếu middleware xác nhận `own` nhưng handler chọn phạm vi rộng hơn, policy có thể bị bypass.

### 23.3. Giải pháp

- Định nghĩa `scope` là **single-value enum**.
- Reject duplicate occurrences trước business routing.
- Dùng cùng parsed canonical representation trong security check và handler.
- Dùng trusted principal/owner filter ở DB, không chỉ tin `scope` client.
- Test qua ingress/proxy + framework route + DB fixture.
- Đo/log duplicate-key rejections bằng safe error code, không log raw secrets.

### 23.4. Test oracle

| Test | Expected |
|---|---|
| `scope=own` | Chấp nhận nếu caller có quyền |
| `scope=all` | Chỉ chấp nhận với quyền tương ứng |
| Duplicate `scope` | Reject theo explicit singleton policy |
| Unknown `scope` | Reject |
| Missing `scope` | Default được công bố, không privilege escalation |
| Encoded key name | Canonical key interpretation nhất quán |
| Authenticated tenant A + requested tenant B | Không trả tài nguyên B |
| Gateway/parser version change | Same accepted/rejected semantics |

**Bất biến:** authorization không phụ thuộc parser “first wins” hay “last wins”, mà dựa vào một input contract duy nhất và server-trusted identity.

## 24. Case study 2: JSON parser đúng nhưng auto-binding cho sửa quyền

### 24.1. Tình huống

Một API cho user cập nhật tên hiển thị:

```http
PATCH /api/profile/me
Content-Type: application/json
```

Body hợp lệ:

```json
{
  "displayName": "Nguyễn Thị Ánh",
  "role": "admin"
}
```

JSON parser parse đầy đủ cả hai fields. Nếu code dùng:

```javascript
// KHÔNG NÊN: giao mọi field từ user cho ORM/entity update.
await user.update(req.body);
```

và ORM/entity cho ghi `role`, người dùng có thể thay privilege. Đây là **mass assignment**, không phải parser JSON syntax bug.

### 24.2. Sửa bằng editable DTO và authz

```javascript
function parseDisplayNamePatch(body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new Error("INVALID_BODY");
  }

  const keys = Object.keys(body);
  if (keys.length !== 1 || keys[0] !== "displayName") {
    throw new Error("UNSUPPORTED_FIELD");
  }

  if (typeof body.displayName !== "string" ||
      body.displayName.length === 0 ||
      body.displayName.length > 100) {
    throw new Error("INVALID_NAME");
  }

  return { displayName: body.displayName };
}
```

Sau đó ứng dụng xác minh authenticated actor, load user record và chỉ cập nhật `displayName` qua explicit ORM mapping. Ví dụ chưa xử lý Unicode scalar/byte/grapheme quota; đó là field-policy chi tiết.

### 24.3. Test matrix

- Chỉ `displayName` hợp lệ → update đúng field.
- Kèm `role`/`isAdmin`/`tenantId` → reject hoặc ignore đúng documented policy; **privileged fields không đổi**.
- Root JSON array/null → reject.
- Unknown nested object trong displayName → reject.
- Duplicate JSON key → xử lý theo parser policy, không mơ hồ.
- Unauthorized user ID → không update.
- Dấu nháy/Unicode trong name → preserve text; SQL prepared binding.
- Validation fail → không DB write, queue publish hoặc email.

### 24.4. Nguy cơ second-order

Display name lưu đúng có thể xuất trong admin dashboard tooltip; nếu dùng raw HTML, có XSS. Do đó sửa mass assignment không thay output encoding.

## 25. Case study 3: route encoded delimiter qua hai tầng

### 25.1. Bối cảnh

Một API tải file:

```text
GET /api/files/{fileId}
```

Gateway/router và backend framework có thể khác cách decode encoded slash. Nếu security check dựa raw path, còn file lookup dựa decoded value, ứng dụng có thể dùng **hai identities khác nhau** cho cùng request.

### 25.2. Các test representations

```text
approved ID:       invoice_001
contains slash:    a/b
encoded slash:     a%2Fb
double encoded:    a%252Fb
dot segments:      ../
unicode fullwidth: ／
```

Không gửi các trường hợp này tới file store thật. Trong **sandbox test tenant**, xác minh route handling và opaque ID grammar.

### 25.3. Correct design

1. Server chọn file ID grammar và canonicalization policy.
2. Router/parser hoặc reject malformed/ambiguous route, hoặc chuyển đúng canonical ID.
3. Controller validate chính ID đã được dùng ở storage lookup.
4. Authz kiểm caller trên **server-loaded file object**, không chỉ tên file.
5. Storage mapping không nhận arbitrary client file path.
6. Regression tests chạy trên same proxy/router stack như production.

### 25.4. Không nhầm dấu hiệu với khai thác

Nếu framework trả 404 cho `%2F`, đó có thể là behavior bình thường. Không kết luận path traversal vulnerability nếu chưa chứng minh có đọc tài nguyên ngoài policy.

## 26. Case study 4: nâng cấp middleware thay đổi kiểu query field

### 26.1. Tình huống

Một service trước đây đọc:

```javascript
const filter = req.query.filter;
// Code mong luôn là string.
```

Sau một thay đổi query parser hoặc middleware config, input với bracket notation có thể thành object/array trong một số parser modes.

Nếu app tiếp tục gọi string APIs hoặc merge `filter` vào NoSQL query, có thể xảy ra crash/type confusion hoặc query-shape changes.

### 26.2. Phòng tránh

- Schema validation typed tại controller/service.
- Chỉ bật nested parsing nếu route thực sự cần.
- Test first/last/array/object semantics cho duplicates.
- Không merge raw query data vào query options/config.
- Update dependency/adapter có test corpus cho các giá trị đặc biệt.
- Rollback/canary theo observed behavior, không chỉ chạy unit tests của business function.

### 26.3. Golden requests cho nâng cấp

```text
?filter=active
?filter=active&filter=inactive
?filter[status]=active
?filter[]=active
?filter=%7Bstatus%7D
?filter=a%26b
```

Mỗi request có một expected parser result/rejection do tổ chức quyết định. Tránh “nếu HTTP trả 200 thì mọi thứ đúng”; assert data shape và authorization side effects.

## 27. Thiết kế test matrix cho Framework default parser

Ma trận dưới đây là **kế hoạch kiểm thử**, không phải kết quả chạy trên framework thật.

| Boundary | Fixture | Expected outcome |
|---|---|---|
| Content-Type | JSON body đúng type | JSON parser được chọn |
| Content-Type | Unsupported media type | Controlled rejection |
| Content-Type | Không có header, body tồn tại | Theo contract, không fallback ngoài ý định |
| Content-Type | JSON với charset variant | Parse/reject theo supported charset |
| Raw bytes | Invalid UTF-8 | Strict reject nếu contract yêu cầu UTF-8 |
| Raw bytes | Body vượt quota | Early reject; không partial side effect |
| JSON syntax | Thiếu `}` | Controlled 4xx |
| JSON syntax | Trailing comma | Theo parser grammar, không tự “repair” trái policy |
| JSON root | Array trong object-only endpoint | Reject |
| JSON root | `null` | Reject nếu object required |
| JSON type | Object thay string | Reject, không biến thành NoSQL query |
| JSON type | String thay boolean | Reject hoặc explicit conversion |
| JSON number | Exceeds exact integer range | Reject/preserve theo schema |
| JSON duplicate | `role` hai lần | Duplicate policy rõ |
| JSON unknown | `isAdmin` ngoài DTO | Reject/ignore đúng policy, không update |
| JSON Unicode | Decomposed/precomposed text | Field normalization contract |
| JSON Unicode | Escaped lone surrogate | Scalar validity policy |
| Form | Repeated checkbox/key | Multi-value policy đúng |
| Form | Bracket nesting | Flat/nested behavior đã xác minh |
| Form | Very many parameters | Quota rejection |
| Query | Duplicate `scope` | Singleton policy reject |
| Query | Literal plus vs space | Decoder contract rõ |
| Query | Encoded ampersand | Vẫn là một value |
| Query | Percent error | Controlled rejection/error policy |
| Query | Missing key | Default/reject đúng contract |
| Multipart | Boundary thiếu/sai | Controlled parse error |
| Multipart | Nhiều files/parts | Limits, cleanup |
| Multipart | Filename Unicode/quotes | Metadata preserved, no path injection |
| Multipart | Fake MIME | Content validation policy |
| Multipart | Large upload | Streaming quota, không disk fill |
| Path | Encoded slash | Consistent routing/ID rejection |
| Path | Dot segments | Canonical path policy |
| Path | Backslash variant | Platform-specific behavior test |
| Header | Duplicate framing header | Proxy/backend consistency, reject ambiguity |
| Header | Forwarded from untrusted client | Ignore/reject theo trusted proxy policy |
| Host | Unapproved host | Không sinh reset/redirect tới host lạ |
| Cookie | Invalid session | Không authenticate |
| Cookie | Duplicate names | Consistent cookie parser/session policy |
| XML | DTD/external entity | Denied unless explicit approved use |
| XML | Entity expansion | Bounded parser behavior |
| YAML | Unknown object tag | Safe loader reject/no object construction |
| YAML | Duplicate mapping keys | Strict documented policy |
| YAML | Deep aliases | Resource limits |
| Binding | Extra privileged fields | Không mutate server-managed fields |
| Binding | Null/empty/false values | Typed semantics rõ |
| Binding | Date/number coercion | Không silent identity change |
| Downstream SQL | Apostrophe in name | Bound value, SQL shape unchanged |
| Downstream NoSQL | Nested object from body | Fixed filter structure |
| Downstream process | Separator in filename | Fixed executable/argv/option policy |
| Downstream HTML | `<b>` in display name | Literal text, no unexpected element |
| Downstream URL | Full `javascript:` link | Scheme policy reject |
| Downstream template | Expression-looking string | Not compiled as template source |
| Authz | Client-supplied tenant ID | Ignored/validated; server context enforced |
| Webhook | Signed bytes vs reserialization | Verify prescribed representation |
| Monitoring | Parser error with secret in input | No raw secret leak |
| Middleware | Version/adapter change | Golden fixtures same semantics |
| E2E | Input rejected before sink | Mark validation PASS, sink not exercised |
| E2E | Mock not called unexpectedly | No side effect proof |
| CI | Parser crash/time/resource overrun | Fail with reproducible input |

### 27.1. Test matrix phải có cùng contract với route

Một public JSON endpoint không cần đồng thời hỗ trợ XML và YAML chỉ để test; **nó phải từ chối những media types đó**. Tương tự, một route form có thể cần repeated fields, trong khi `scope` là singleton.

**Không biến test matrix thành yêu cầu framework chấp nhận mọi input.** Hãy kiểm đúng những input phải được chấp nhận, và đúng những input phải được từ chối.

### 27.2. Không chỉ assert HTTP status

Mỗi test nên kiểm tra tối thiểu:

- Parser đã chọn và data shape ở controller.
- Trường hợp invalid có error code đúng, không stack trace.
- Có/không có business side effects.
- Resource/tenant authorization.
- Nếu tới sink: SQL template, HTML DOM, process argv hoặc query filter structure.
- Traces/logs không chứa secrets.

### 27.3. Test raw HTTP framing có thể cần harness riêng

Một HTTP client library có thể tự normalize headers/path trước khi gửi. Để test HTTP framing/parser differential, cần **test infrastructure có kiểm soát** và compliance/security test suite phù hợp. Không tự gửi malformed desync requests vào production hoặc traffic của bên thứ ba.


## 28. Python test harness: duplicate JSON keys và Unicode text

### 28.1. `json.loads` chuẩn không tự bảo đảm duplicate-key rejection

Nếu API yêu cầu object JSON **không có duplicate keys**, có thể dùng `object_pairs_hook` để từ chối rõ ràng ở bước parse. Ví dụ thuần Python:

```python
import json

class DuplicateKeyError(ValueError):
    pass

def reject_duplicate_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise DuplicateKeyError(f"DUPLICATE_KEY:{key}")
        obj[key] = value
    return obj

def reject_nonfinite_constant(token):
    # Python json.loads có thể chấp nhận NaN/Infinity theo mặc định,
    # dù chúng không thuộc JSON chuẩn. Contract này từ chối chúng.
    raise ValueError("INVALID_NONFINITE_NUMBER")

def strict_json_object(raw_bytes: bytes):
    # Protocol contract: UTF-8 text và object root.
    text = raw_bytes.decode("utf-8", errors="strict")

    obj = json.loads(
        text,
        object_pairs_hook=reject_duplicate_pairs,
        parse_constant=reject_nonfinite_constant,
    )

    if not isinstance(obj, dict):
        raise ValueError("JSON_ROOT_MUST_BE_OBJECT")

    return obj

def test_duplicate_keys_rejected():
    raw = b'{"scope":"own","scope":"all"}'
    try:
        strict_json_object(raw)
    except DuplicateKeyError:
        pass
    else:
        raise AssertionError("Expected duplicate-key rejection")

def test_single_value_preserved():
    raw = '{"name":"Nguyễn & Co."}'.encode("utf-8")
    assert strict_json_object(raw)["name"] == "Nguyễn & Co."
```

### 28.2. Parser hook chỉ là một thành phần

Đoạn code trên:

- Reject duplicates trong JSON objects (kể cả nested objects vì hook được gọi khi tạo object).
- Chọn root object.
- Dùng strict UTF-8 decoding.

Nhưng vẫn cần:

- **Body byte cap trước decode**; snippet không tự giới hạn size/depth.
- Field allowlist/type/schema.
- Unicode scalar validation nếu cần (ví dụ escaped lone surrogate).
- Number range policy (`json.loads` có thể trả arbitrary precision Python integers trong phạm vi parser limits).
- Các token `NaN`/`Infinity` không thuộc JSON chuẩn; ví dụ dùng `parse_constant` để reject thay vì chấp nhận behavior mặc định của `json.loads`.
- Error mapping 4xx và no-side-effect.
- Không log tên key nếu key chứa secrets/PII trong errors.
- Driver/response output controls.

Trong code production nên dùng framework parser hooks hoặc serializer/schema mechanisms đã được review; tránh tự thêm một parser song song ở tầng security rồi để controller tiếp tục dùng parser khác.

### 28.3. Scalar validity sau JSON parse

Một field text có thể chứa JSON escape chỉ định **lone surrogate**, tùy runtime parser:

```python
def is_utf8_scalar_text(value: str) -> bool:
    if not isinstance(value, str):
        return False
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        return False
    return True

def test_escaped_surrogate_field_rejected_by_policy():
    parsed = strict_json_object(b'{"name":"\\ud800"}')
    assert is_utf8_scalar_text(parsed["name"]) is False
```

Nếu field cần byte-preserving arbitrary binary, không nhét nó vào Unicode string mà nên dùng một **binary/base64 contract** riêng. Không dùng lỗi UTF-8 như bằng chứng SQL injection.

## 29. Flask integration test: query single-value policy

Giả sử Flask route sử dụng `request.args.getlist("q")` ở mục 12 và chỉ cho đúng một `q`.

```python
import pytest

@pytest.mark.parametrize(
    ("query", "expected_status"),
    [
        ("q=Alice", 200),
        ("q=O%27Connor", 200),
        ("q=Nguy%E1%BB%85n", 200),
        ("q=A%26B", 200),
        ("q=A&q=B", 400),
        ("q=", 400),
        ("", 400),
    ],
)
def test_query_contract(flask_client, query, expected_status):
    response = flask_client.get("/search?" + query)
    assert response.status_code == expected_status
```

`flask_client` ở đây là fixture test-client cần được dự án cung cấp; không phải một global có sẵn. Test nên còn assert JSON semantic value chính xác và không có extra keys/unauthorized access.

### 29.1. Positive checks cho semantic value

```python
def test_query_ampersand_is_one_value(flask_client):
    response = flask_client.get("/search?q=A%26B")
    assert response.status_code == 200
    assert response.json["query"] == "A&B"
```

Test này chứng minh parser giữ đúng query value qua route. Nó **chưa** kiểm backend SQL binding hoặc HTML output: phải thêm các tests tương ứng khi route thực sự sử dụng các sinks đó.

### 29.2. Parser rejection khác sink safety

Nếu một malformed query trả 400 trước controller, đó là behavior có thể đúng của parser. Nhưng không thể ghi “HTML/XSS PASS” nếu value chưa từng được render, hoặc “SQL PASS” nếu database adapter chưa được gọi.

**Đặt tên test theo boundary đã kiểm:** `rejects_duplicate_q`, `retains_ampersand_as_query_data`, `uses_bound_search_value`, `renders_search_term_as_text`.

## 30. JavaScript test harness: parser shape và model allowlist

### 30.1. Validate parsed object bằng explicit mapping

```js
function parseDisplayNamePatch(body) {
  if (body === null || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new Error("INVALID_BODY");
  }

  const keys = Object.keys(body);
  if (keys.length !== 1 || keys[0] !== "displayName") {
    throw new Error("INVALID_FIELDS");
  }

  const name = body.displayName;
  if (typeof name !== "string" ||
      name.length < 1 ||
      Buffer.byteLength(name, "utf8") > 256) {
    throw new Error("INVALID_NAME");
  }

  return { displayName: name };
}
```

**Giới hạn:** test không tự giải quyết lone surrogate (TextEncoder/Buffer conversions có thể thay malformed UTF-16), Unicode grapheme count, trimming/normalization policy, concurrency/authz. Đây là một explicit allowlist demo, không phải general validator.

### 30.2. Test extra fields và object types

```js
import assert from "node:assert/strict";

const good = parseDisplayNamePatch({
  displayName: "O'Connor & Nguyễn",
});
assert.equal(good.displayName, "O'Connor & Nguyễn");

for (const bad of [
  null,
  [],
  { displayName: ["Alice"] },
  { displayName: { nested: "Alice" } },
  { displayName: "Alice", role: "admin" },
  { displayName: "" },
]) {
  assert.throws(() => parseDisplayNamePatch(bad));
}
```

Nên thêm E2E test rằng request chứa `role` bị từ chối/không cập nhật role trong DB, chứ không chỉ test validator return.

### 30.3. Query duplicates phải test ngay trước khi mất thông tin

Ví dụ built-in `URLSearchParams` cho URL query:

```js
import assert from "node:assert/strict";

const params = new URLSearchParams(
  "scope=own&scope=all"
);

if (params.getAll("scope").length !== 2) {
  throw new Error("TEST_SETUP_FAILED");
}

// Route security policy: require exactly one value.
function oneParam(params, key) {
  const values = params.getAll(key);
  if (values.length !== 1) {
    throw new Error("INVALID_PARAMETER_COUNT");
  }
  return values[0];
}

assert.throws(() => oneParam(params, "scope"));
```

Đây là **parser demonstration**, không chứng minh `req.query` trong mọi Express/Fastify version dùng cùng semantics. Test against actual route/config và gateway.

### 30.4. Query parser nested keys

Fixtures:

```text
?filter=name
?filter[]=name
?filter[name]=Alice
?filter=name&filter=other
?filter=%7Bname%7D
```

Expected depends on route contract, nhưng **không được** dùng object/array raw như một NoSQL query. Nếu route chỉ cần string `filter` trong allowlist, reject những structures và unknown values.

## 31. Testing typed DTOs và coercion

### 31.1. Exact types quan trọng với security fields

Một `limit` là bounded integer, một `isAdmin` là server-managed flag, một `tenantId` là opaque ID. Parser/model binder có thể coerce giá trị:

| Field | Input | Rủi ro cần tránh |
|---|---|---|
| `limit` | String `"10"` | Silent conversion nếu contract yêu cầu number |
| `limit` | `10.5` hoặc cực lớn | Rounding/overflow |
| `enabled` | String `"false"` | Truthiness khác intended false |
| `userId` | Object/array thay string | Type confusion |
| `role` | Field do client tự thêm | Mass assignment |
| `createdAt` | Locale-specific date string | Timezone ambiguity |
| `amount` | Decimal number | Precision/rounding rules |
| `displayName` | Unicode escapes | Scalar validity và round-trip |

### 31.2. Không tự dùng truthiness để parse boolean

```python
# Sai nếu nhận string "false":
assert bool("false") is True
```

Một typed schema có thể cho phép một số conversions, nhưng phải test **exact lexical values** được chấp nhận và cách map. Khi field là security-sensitive, ưu tiên explicit boolean representation.

### 31.3. Type coercion và inheritance trong Python

```python
assert isinstance(True, int) is True
assert type(True) is not int
```

Nếu validator cần integer không cho boolean, `isinstance(x, int)` chưa đủ. Bài học là **framework model binding và manual validation phải thống nhất semantics**, không phải mọi runtime tự sai.

### 31.4. JSON numeric precision

Trong JavaScript number, integer có giới hạn safe integer. Với payment/account IDs, xác định string/decimal/bigint representation theo wire protocol. Một route không được tự parse một số quá lớn thành một account ID khác vì làm tròn.

### 31.5. Test expected rejection không phải abuse testing

Dùng test values nhỏ/có quota để kiểm shape/overflow; không cần tạo JSON hàng gigabytes. Nếu cần DoS/stack-depth testing, chạy trong sandbox có memory/time caps và approved scope.


## 32. Các anti-pattern khi tin vào framework default parser

### 32.1. “JSON parser đã chạy nên không còn SQL injection”

Sai. JSON parser chỉ tạo string/object. Nếu dữ liệu bị nối vào SQL source, injection vẫn có thể xảy ra. Dùng prepared statements và allowlist cấu trúc truy vấn động.

### 32.2. “JSON hợp lệ nghĩa là mọi field đều được phép cập nhật”

Sai. `{"isAdmin":true}` là JSON hợp lệ; public profile update không được phép nhận field này. Dùng dedicated DTO, explicit mapping, reject/ignore unknown fields theo policy, và object/action authorization.

### 32.3. “UI không gửi field `role` thì backend không nhận”

Sai. Client có thể tự gửi HTTP requests. Validate server-side editable fields, không bind raw body vào full domain entity.

### 32.4. “Duplicate query keys luôn lấy first value”

Không đúng giữa mọi parser/version. Một tầng có thể dùng first, tầng khác last hoặc array. Defining singleton rule và test gateway/backend consistency.

### 32.5. “Encoded path delimiter đã được gateway decode đúng”

Chưa chắc backend dùng cùng canonical representation. Test route/percent-decoding qua ingress→framework→resource lookup; authorization trên chính server-loaded object.

### 32.6. “400 do malformed JSON chứng minh SQL/HTML sink an toàn”

Sai. Input chưa tới sink. Phân biệt parser rejection PASS và downstream sink **not exercised**.

### 32.7. “Body limits mặc định đủ cho mọi route”

Không nên đoán. Xác minh raw body bytes, JSON depth, form field count, multipart part/file quotas và cleanup trên version triển khai.

### 32.8. “Schema validation tự xác nhận user có quyền”

Sai. Type/shape không phải permission. Authenticated actor, tenant, owner và operation authorization cần kiểm riêng.

### 32.9. “Nested query parsing luôn tốt hơn”

Nó tăng expressiveness và có thể thêm object-type ambiguity. Chỉ bật nếu nghiệp vụ cần; reject unknown keys, kiểm depth/field quotas và library versions.

### 32.10. “Framework autoescape bảo vệ JavaScript và mọi URL”

Không. HTML text/attribute, inline JS, CSS và full URLs có grammars khác nhau. Dùng context-specific encoder/serializer và URL scheme/host validation.

### 32.11. “YAML safe loader là sandbox đầy đủ”

Nó giảm arbitrary object construction, không tự chặn mọi alias/resource exhaustion, duplicate keys và business authorization bugs.

### 32.12. “XML parser không bao giờ dùng network”

Một số XML features có external DTD/entities, XSLT/schema imports hoặc XInclude. Deny external resolution khi không cần, kiểm runtime policy và egress.

### 32.13. “Parser file upload sẽ tự ngăn path traversal”

Filename là metadata do client kiểm soát. Dùng server-generated object ID, size quotas, content validation, path isolation và authz.

### 32.14. “Content-Type/Host/X-Forwarded-Host là thông tin trusted”

Đây là client-controlled fields trừ khi gateway trusted rewrite/validation policy. Đừng dùng raw Host/Forwarded để sinh password reset/OAuth callback.

### 32.15. “Đã normalise Unicode thì cứ ASCII-strip cho an toàn”

Sai. Tên tiếng Việt, emoji và combining marks có thể hợp lệ. Dùng strict decode, field-specific canonicalization và safe sink APIs; không làm mất data.

### 32.16. “Parser errors phải log toàn request để debug”

Có thể lộ tokens, cookies, PII hoặc signed URLs. Log error category, route, request ID và bounded/redacted metadata; restricted forensics khi cần.

### 32.17. “Một version test PASS là đủ cho các upgrades”

Không. Adapter/framework/parser/ORM/sanitizer upgrades có thể thay defaults. Golden integration tests, diff parser results và canary rollout cần chạy lại.

### 32.18. “Prototype pollution là lỗi của mọi object parser”

Không. Nó phụ thuộc nested parse/merge implementation và package version. Review actual code path và dependency vulnerabilities, không suy exploit từ một property name.

### 32.19. “Cấm quote, ampersand, brackets là phòng injection”

Không. Dữ liệu hợp lệ có punctuation. Giữ business value, dùng DB binding, argv tách biệt, HTML text APIs, URL component serializers.

### 32.20. “Parser đã lưu dữ liệu nên DB data trở thành trusted”

Sai. Stored data có thể trở thành XSS ở admin view hoặc command/template injection ở background worker. Mỗi downstream sink cần controls riêng.

### 32.21. “Một JSON parser chặn prompt injection”

Không. Nội dung document/tool response được parse là data, không có quyền system/developer. LLM tool actions phải được server-authorized, typed và constrained.

## 33. Bài tập tự đánh giá có đáp án

### Bài A — JSON trùng key

```json
{"scope":"own","scope":"all"}
```

**Đáp án:** Nếu `scope` là singleton security-sensitive field, phải có policy reject/handle duplicates nhất quán. Authorization dựa server-trusted principal và resource permissions, không chỉ chọn first/last.

### Bài B — Form gửi thêm quyền

Body form chứa `displayName=Alice&role=admin`, UI chỉ hiện displayName.

**Đáp án:** UI fields không là security boundary. Parser có thể đọc role; update controller chỉ nhận editable fields, authz kiểm quyền, role không được đổi.

### Bài C — Apostrophe hợp lệ trong JSON string

`"O'Connor"` parse đúng nhưng SQL báo syntax error.

**Đáp án:** Lỗi ở SQL source concatenation. Dùng prepared statements, giữ apostrophe trong bound value.

### Bài D — JSON root array

Body `[]` hợp cú pháp nhưng route yêu cầu object DTO.

**Đáp án:** Parser thành công, schema validator phải reject đúng shape; không làm side effect.

### Bài E — Số định danh cực lớn

User ID trong JSON number bị làm tròn qua JavaScript.

**Đáp án:** Numeric precision/identity integrity risk. Dùng string/decimal/bounded integer representation theo contract, test cross-language roundtrip.

### Bài F — Boolean string trong Python

`bool("false")` trả true.

**Đáp án:** Không dùng truthiness để parse string boolean. Dùng schema parser với exact accepted tokens hoặc explicit conversion; ưu tiên JSON native boolean khi phù hợp.

### Bài G — JSON malformed bị 400

Tester kết luận không SQL injection vì request malformed bị reject.

**Đáp án:** Chỉ parser error handling được test. Cần JSON hợp lệ chứa delimiter để đến SQL binding boundary.

### Bài H — XML có external DTD

Parser được phép tải tài nguyên ngoài từ XML chưa tin cậy.

**Đáp án:** Cần XXE/SSRF hardening: deny DOCTYPE/external entities khi không cần, resolver deny-by-default, quotas và egress test.

### Bài I — YAML arbitrary type tag

User YAML kích hoạt tạo custom application object.

**Đáp án:** Không dùng unsafe object loader; safe loader + type/field schema + resource limits. Không gán arbitrary config keys.

### Bài J — Encoded slash qua hai tầng

Ingress thấy encoded slash, backend decode thành path segment khác.

**Đáp án:** Parser differential cần integration test. Validate canonical ID và enforce object authorization; không suy chắc path traversal chỉ từ decoding.

### Bài K — Fake forwarded host

Client tự gửi `X-Forwarded-Host`, app dùng làm origin của reset link.

**Đáp án:** Trusted proxy/host configuration phải được áp; dùng fixed approved origin hoặc allowlist, không raw header.

### Bài L — Multipart filename có slash

Upload metadata `filename="../draft.pdf"`.

**Đáp án:** Không dùng raw filename như storage path. Lưu object ID do server tạo, giới hạn size/parts, authz và escape filename khi xuất.

### Bài M — Spring `@Valid` và raw map

Controller có DTO validation ở route A nhưng route B update trực tiếp từ untyped map.

**Đáp án:** B là bypass validation boundary. Đồng nhất typed DTO trên mọi write routes và test business side effects.

### Bài N — Raw HTML output helper

Application dùng `Html.Raw`/`raw`/`mark_safe` trên parsed JSON string.

**Đáp án:** JSON parser không giải quyết XSS. Dùng autoescape/text APIs; rich HTML phải qua sanitizer theo ngữ cảnh.

### Bài O — Query parser đổi sau nâng version

`filter[name]=Alice` từ literal key thành object.

**Đáp án:** Schema/shape regression. Không merge raw query vào DB filter; test/parser settings trước deploy và rollback nếu phá contract.

### Bài P — Webhook HMAC từ reserialized JSON

Provider ký raw bytes, nhưng service parse rồi serialize lại trước verify.

**Đáp án:** Sai signing representation. Verify theo provider protocol trên raw bytes trước transforms; giới hạn body và side effects.

### Bài Q — Multipart upload bị abort

Parser giữ temporary file sau khi client ngắt kết nối.

**Đáp án:** Resource cleanup bug. Thêm test streaming cancellations, disk quotas, temp file lifecycle và idempotent cleanup.

### Bài R — Nested object key lạ

User body có key `__proto__` hoặc `constructor`, app deep merges vào config.

**Đáp án:** Có potential prototype pollution tùy parser/merge code. Reject unknown keys, tránh merge vào sensitive config, cập nhật dependency, test isolated harness.

### Bài S — HTML-looking string trong display name

`"<script>"` là một phần của tài liệu bài học.

**Đáp án:** Nếu field là plaintext, text được giữ và HTML-escaped tại output sink, không tự xóa. Parser JSON không ngăn DOM `innerHTML` bug.

### Bài T — `tenantId` đúng kiểu

Client gửi `tenantId` là string và backend query theo nó.

**Đáp án:** Type đúng không tạo quyền. Tenant identity phải lấy từ authenticated server context hoặc object permission checks.

### Bài U — Query duplicates thành array

`userId=a&userId=b` làm parser trả array, controller tự ép string.

**Đáp án:** Reject duplicates/sai type theo contract; không dựa `String(array)` để hợp thức hóa.

### Bài V — Parser log raw credentials

Một JSON parse error log nguyên raw body có token.

**Đáp án:** Secret exposure. Structured/redacted logging, access controls, retention và restricted evidence khi cần.

### Bài W — CSP chặn script

View dùng raw HTML sink, nhưng CSP chặn event handler.

**Đáp án:** Output injection vẫn tồn tại. Test DOM structure và sửa sink; CSP chỉ là defense-in-depth.

### Bài X — Endpoint JSON-only nhận XML

Route trả 415 cho XML.

**Đáp án:** Hợp lý nếu contract chỉ nhận JSON. Không dùng fallback sang XML/YAML để “hỗ trợ thêm” trái policy.


## 34. Checklist code review: Framework default parser

### Inventory và version

- [ ] Xác định framework, web server/adapter, body/query/form parsers và versions từ project/runtime thực.
- [ ] Xác định parser nào active trên từng route/method/Content-Type.
- [ ] Ghi rõ middleware/plugin order, custom parser hooks và model binder configuration.
- [ ] Không tự khẳng định “mặc định an toàn” mà thiếu integration test và version reference.
- [ ] Có plan kiểm tra breaking changes và security fixes khi nâng parser/framework/dependencies.
- [ ] WAF/proxy/gateway và backend có canonical request contract nhất quán.

### Content-Type, encoding và limits

- [ ] Supported media types được allowlist theo route.
- [ ] Unsupported type được reject, không tự fallback parser khác.
- [ ] Charset/UTF-8 decoding behavior được xác định; invalid bytes được xử lý theo field protocol.
- [ ] Signed webhook/credential raw representation không bị rewrite trước verify.
- [ ] Body byte quota áp trước parse/large allocations.
- [ ] JSON depth, form field count, nested object depth, multipart parts/files limits được thiết lập.
- [ ] Interrupted/failed upload có cleanup, không để temp files/disk fill.
- [ ] Không log raw body, query secrets hoặc file contents trong parse errors.
- [ ] Parser error mapping rõ 400/413/415/422 theo contract, không internal stack traces.

### JSON/form/query semantics

- [ ] Root type object/array/null được validate theo API schema.
- [ ] Unknown fields và privileged keys (`role`, `isAdmin`, `ownerId`, `tenantId`) không được mass-assigned.
- [ ] Single-valued keys có duplicate policy; các tầng cùng hiểu first/last/list/reject.
- [ ] Nested form/query syntax chỉ bật khi cần và có depth/key allowlist.
- [ ] Type coercion (boolean, number, date, enum, array) được test theo exact lexical semantics.
- [ ] JSON numeric precision, overflow và non-integer IDs được kiểm soát.
- [ ] Unicode scalar validity/normalization được xử lý theo field, không ASCII-strip data hợp lệ.
- [ ] Dangerous property names không bị deep-merge vào server security config; phụ thuộc parser được cập nhật.
- [ ] DTO chỉ cho editable fields; route không lấy raw map/body làm domain entity.

### Route, headers, cookies, file

- [ ] Encoded slash/dot segments/backslash/path normalization được test trên ingress→router.
- [ ] Resource ID grammar và object authorization được áp trên representation dùng ở lookup.
- [ ] Không dùng raw client filename làm filesystem path.
- [ ] Multipart MIME, content, size và storage rights đều được kiểm soát.
- [ ] Trusted proxy settings chỉ tin headers do ingress đã kiểm soát.
- [ ] Host/forwarded metadata không tự trở thành password-reset/redirect origin.
- [ ] Duplicate/malformed HTTP headers và request framing được reject nhất quán.
- [ ] Session cookies được xác thực/rotate, không dựa plain text cookie IDs.
- [ ] Cookie-based state-changing endpoints có CSRF strategy theo threat model.
- [ ] Headers/logs không được concatenate raw control characters từ user.

### XML/YAML và object construction

- [ ] XML parser không đọc external DTD/entities nếu không cần.
- [ ] XInclude/XSLT/XSD/schema imports có external resource policy riêng.
- [ ] XML/YAML parser có size/depth/alias/resource limits.
- [ ] YAML dùng safe loader và strict schema cho untrusted content.
- [ ] Polymorphic object deserialization/unknown type tags được allowlist/reject.
- [ ] Parser regression tests có file/network mock để xác minh không có I/O ngoài ý muốn.

### Authorization và downstream injection

- [ ] Authenticated principal, tenant, resource owner lấy từ trusted server context.
- [ ] Controller/action-level authorization không chỉ dựa typed validation.
- [ ] SQL/NoSQL query structure cố định, values được bind; dynamic identifiers chỉ qua allowlist.
- [ ] OS process invocations dùng fixed executable/argv, không shell concatenation.
- [ ] LDAP filter/XPath expression dùng SDK escaping/variable binding theo context.
- [ ] Template source do app kiểm soát, user text chỉ là bound values.
- [ ] HTML text/attributes/JS/CSS/URL output có context-specific serialization.
- [ ] Rich HTML sanitize allowlisted tags/attrs/schemes; CSP/Trusted Types chỉ bổ sung.
- [ ] Prompt/tool workflow giữ role hierarchy và server-side tool authorization.
- [ ] Không lấy parser PASS làm bằng chứng “không có injection ở bất kỳ sink nào”.

### Kiểm thử và vận hành

- [ ] Có golden corpus cho JSON/form/query/route/multipart/parser errors.
- [ ] Unit tests và framework integration tests đều chạy trên actual adapter/version.
- [ ] Các case valid input có positive assertion đã tới expected sink.
- [ ] Invalid input không tạo DB/queue/file/process/network side effects.
- [ ] Duplicate sensitive fields, unknown fields, type confusion và coercion được test.
- [ ] Unicode/delimiters và nested objects được test nhưng có quota.
- [ ] Parser differential được test qua gateway/proxy/backend nếu liên quan.
- [ ] E2E test authz trên test tenant/roles, không đụng dữ liệu thật.
- [ ] Test HTTP response đúng Content-Type, output encoding và download security.
- [ ] Test framework/adapter/library upgrades chạy cùng corpus, lưu diff và rollback path.
- [ ] Logging/monitoring quan sát parse rejections, 4xx rates, dropped events, quota exhaustion mà không lộ secrets.
- [ ] Security test artifacts có owner, retention, redaction và CI gating.
- [ ] Không tuyên bố đã chạy test thực tế chỉ vì tài liệu có code minh họa.

## 35. Quy trình triển khai an toàn trong hệ thống hiện có

### Giai đoạn 1 — Lập bản đồ parser theo route

1. Inventory web frameworks, adapters, body parsers và middleware order.
2. Gắn route với accepted Content-Type/charset.
3. Liệt kê actual JSON/form/query/route/multipart parser outputs.
4. Phân biệt framework defaults và custom overrides.
5. Đánh dấu routes dùng object binding trực tiếp vào entities hoặc raw parsing.
6. Ưu tiên web-facing write routes, privileged actions, external webhooks và file uploads.

### Giai đoạn 2 — Chốt input contracts

1. Định nghĩa schema cho JSON/body/query/form fields.
2. Single vs multi-value policy cho mỗi parameter.
3. Strict typing/coercion và unknown-fields policy.
4. Field normalization, size/depth/field limits.
5. Server-controlled editable fields vs read-only/security fields.
6. Error response và log redaction.
7. Version policy cho Unicode/JSON/XML/YAML parser changes.

### Giai đoạn 3 — Tách schema validation khỏi authorization

1. Parse data theo media type đã cho phép.
2. Validate types/shape bằng typed DTOs.
3. Canonicalize fields có contract rõ, validate representation được sử dụng.
4. Authn actor bằng trusted session/token.
5. Load resource ID qua server-managed mapping.
6. Authorize operation/tenant/owner.
7. Only then perform DB/file/queue/process actions.

Không cho một parser/middleware chạy side effects trước khi quyền được xác minh, trừ khi đó là operation bị giới hạn rõ ràng như authentication/verification với resource quotas.

### Giai đoạn 4 — Hardening high-risk parser features

- Tắt XML DTD/external entities nếu không cần.
- Chọn YAML safe loader.
- Hạn chế polymorphic class/type metadata.
- Giới hạn multipart file/part count và cleanup.
- Cấm dynamic object merge vào app config từ raw parsed input.
- Thiết lập body/depth/parameter limits tại gateway và application.
- Làm rõ trust proxy, host origin và request framing policies.
- Kiểm soát rate, timeouts và monitoring cho malformed/oversized requests.

### Giai đoạn 5 — Kiểm các sinks

- DB: value binding, dynamic structure allowlist, tenant predicates.
- NoSQL: query operator/field path do server quyết định.
- Process: fixed executable/argv, option grammar, sandbox.
- Template: source cố định, values qua engine autoescape đúng context.
- DOM: text-safe APIs, no raw HTML escape hatch cho plaintext.
- File/URL: ID/host/scheme policy và authorization.
- AI/tool: untrusted content không được nâng thành tool authority.

### Giai đoạn 6 — Chạy regression suite và triển khai

1. Unit parser/schema tests.
2. Integration tests trên actual runtime/gateway.
3. Browser E2E cho stored/DOM output.
4. Test tenant/resource authorization.
5. Fault/error cases với no-side-effects.
6. Canary deploy và diff golden parser outputs.
7. Monitor error rates, memory usage và parser rejection spikes.
8. Rollback khi actual semantics không phù hợp contract.

### Giai đoạn 7 — Bảo trì và observability

- Record parser/framework/adapter versions trong change review.
- Monitor malformed/unsupported Content-Type attempts dưới dạng aggregate metrics.
- Theo dõi quota-exceeded errors, multipart cleanup, latency và memory usage.
- Audit unknown/duplicate field rejections theo ngưỡng, tránh log raw secrets.
- Triage parser differential findings với security/platform/app owner.
- Update regression corpus khi phát hiện bug.
- Giữ strong typing/field allowlists và source-to-sink checks dù framework đã vá.

## 36. Monitoring: đo độ tin cậy của parser policy, không chỉ HTTP 4xx

### 36.1. Metrics có ý nghĩa

| Metric minh họa | Ý nghĩa |
|---|---|
| `http_unsupported_media_type_total` | Số requests có Content-Type ngoài contract |
| `body_parse_errors_total` | JSON/form/XML malformed requests |
| `body_limit_rejections_total` | Bị chặn bởi body/quota |
| `unknown_field_rejections_total` | Unknown fields theo DTO policy |
| `duplicate_param_rejections_total` | Duplicate singleton keys |
| `multipart_cleanup_failures_total` | Temp file/resource lifecycle issue |
| `parser_ingest_latency_seconds` | Thời gian xử lý parser stage |
| `parser_schema_validation_failures_total` | Sai type/shape/range |
| `gateway_backend_parse_mismatch_total` | Synthetic/comparison tests tìm parser drift |
| `parser_regression_last_pass` | Golden tests gần nhất PASS hay không |

Các tên metrics trên là **minh họa**, không tự có trong mọi framework. Không đưa raw body/URL/PII vào metric labels.

### 36.2. Những câu hỏi cần trả lời khi có spike

- Một client cũ đang gửi media type sai hay có request probing?
- Có deploy thay framework parser options không?
- WAF/gateway change gây reject hợp lệ?
- Có input hợp lệ bị mất Unicode/quotes sau một nâng cấp?
- Resource quota bị chạm do traffic hợp lệ hay ác ý?
- Error logging có vô tình ghi raw credentials?
- Parser health sensor có dữ liệu, hay metrics series biến mất?

**Không gán động cơ tấn công chỉ từ một malformed request**. Triage bằng context, source provenance và business behavior.

### 36.3. Alerting và defense in depth

Một ứng dụng có thể cần alert khi tăng bất thường:

- Repeated oversized multipart uploads.
- Nhiều duplicate security-sensitive keys.
- XML external resource attempts bị deny.
- JSON parser errors lan rộng ngay sau deploy.
- Parser latency/memory spike hoặc sensor health degraded.

Nhưng alert **không thay parser/schema controls** và không cho phép tiếp tục bind raw objects vào privileged fields.

## Ghi nhớ

**Framework default parser là điểm bắt đầu, không phải ranh giới bảo mật hoàn chỉnh.** Nó chuyển HTTP bytes/query/form/multipart/JSON/XML/YAML thành cấu trúc hoặc values, nhưng không tự quyết định field nào người dùng được sửa, resource nào được phép truy cập, hoặc dữ liệu có an toàn ở SQL/HTML/shell/template sinks hay không.

Trọng tâm là **hợp đồng rõ ràng tại từng boundary**: chọn Content-Type/charset đúng, giới hạn body/depth/parts sớm, thống nhất duplicate-key và percent-decoding behavior, validate typed DTOs/unknown fields, canonicalize theo field, authorize bằng server-trusted context, rồi dùng **safe sink APIs**. XML phải được harden chống external resource loading; YAML cần safe loader và resource limits; multipart filenames không được thành server filesystem paths; signed raw bytes phải giữ đúng provider protocol.

Các giá trị mặc định thay đổi theo framework, adapter, middleware, thư viện và version. Không dựa vào một bảng mặc định chung để kết luận an toàn. **Golden integration tests trên deploy stack**, parser differential tests qua gateway, case studies, monitoring và upgrade regression chính là cách xác minh ứng dụng thực sự làm điều được thiết kế.

**Bất biến cuối cùng:** mọi dữ liệu chưa tin cậy phải được parse theo đúng media type và representation đã định, kiểm tra schema/quyền một cách nhất quán, không tạo side effects trước authorization, và không được trở thành query/command/template/DOM syntax hoặc resource identity ngoài chính sách — kể cả khi framework thay đổi parser mặc định qua nâng cấp.















