# Coercion kiểu trong framework có thể tạo bypass

## Mục tiêu và phạm vi

API nhận dữ liệu qua nhiều định dạng và framework thường tự chuyển kiểu để thuận tiện cho lập trình. Một query parameter vốn là chuỗi có thể được chuyển thành số; giá trị ``false`` có thể bị coi là truthy trong JavaScript; một field JSON có thể được framework ép từ string sang integer; một parameter xuất hiện nhiều lần có thể trở thành array hoặc bị lấy phần tử đầu/cuối. Nếu validation, authorization và business logic không thống nhất về kiểu dữ liệu, người gửi có thể làm ứng dụng diễn giải cùng một input theo nhiều cách.

Type coercion là quá trình chuyển một giá trị từ kiểu này sang kiểu khác, đôi khi ngầm định. Coercion không phải lúc nào cũng sai: API query thường cần chuyển chuỗi `page=3` thành số nguyên. Rủi ro xuất hiện khi framework tự chuyển đổi trước hoặc sau validation mà ứng dụng không kiểm soát grammar, giá trị biên và cách xử lý kiểu bất ngờ.

Bài học thuộc chương **Dữ liệu API** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Trong API, cần giữ hợp đồng kiểu dữ liệu rõ ràng từ parser đến domain logic, tránh coercion tạo bypass xác thực, phân quyền, validation hoặc giới hạn tài nguyên.

Nguyên tắc cốt lõi:

- Xác định kiểu dữ liệu theo media type và schema của endpoint; không dựa vào truthiness hoặc so sánh lỏng.
- Tắt implicit coercion trong validation framework khi có thể; nếu cần chuyển kiểu, thực hiện tường minh sau khi kiểm tra grammar.
- Phân biệt field bị thiếu, `null`, chuỗi rỗng, số 0, `false`, array và object.
- Quy định cách xử lý duplicate query parameter và duplicate JSON keys.
- Dùng DTO allowlist, strict schema và authorization độc lập với giá trị client gửi.
- Kiểm thử bằng nhiều cách biểu diễn tương đương và bất thường, không chỉ happy path.

## 1. Coercion xảy ra ở đâu trong luồng API?

Một request có thể đi qua nhiều bước trước khi business logic sử dụng giá trị:

```text
HTTP bytes
   │
   ▼
Content-Type / body parser / query parser
   │
   ▼
Framework request object
   │
   ▼
Binding / deserialization / type coercion
   │
   ▼
Schema validation
   │
   ▼
Business rules + authorization
   │
   ▼
Database / cache / downstream API / output sink
```

Coercion có thể xảy ra trong query parser, model binder, JSON deserializer, validation library, ORM hoặc chính code ứng dụng. Nếu một tầng coi giá trị là chuỗi nhưng tầng sau coi nó là boolean/số/array, điều kiện bảo mật có thể bị kiểm tra trên một giá trị và thao tác trên giá trị khác.

Ví dụ, endpoint kiểm tra `isAdmin` bằng một schema chỉ chấp nhận boolean, nhưng sau đó controller lại đọc trực tiếp field gốc từ request. Một giá trị string như `"false"` có thể bị diễn giải truthy trong JavaScript. Kết quả là bước validation và bước sử dụng không cùng một nguồn giá trị đã được xác thực.

### 1.1. Kiểu dữ liệu trên wire

JSON có các kiểu cơ bản: object, array, string, number, boolean và `null`. Trong JSON, `"12"` là string còn `12` là number; `"false"` là string còn `false` là boolean. Không nên coi chúng tương đương chỉ vì ứng dụng có thể chuyển đổi.

Query string và form-urlencoded thường mang giá trị dưới dạng chuỗi. Ví dụ `?limit=12` không tự trở thành số nguyên; framework có thể trả string, array hoặc cấu trúc lồng nhau tùy parser và cấu hình.

| Input trên wire | Kiểu ban đầu | Ý nghĩa không nên tự suy diễn |
| --- | --- | --- |
| JSON `12` | number | Số 12, không phải string `"12"`. |
| JSON `"12"` | string | Chuỗi gồm hai ký tự số. |
| JSON `false` | boolean | Giá trị boolean false. |
| JSON `"false"` | string | Chuỗi chữ, không phải boolean false. |
| JSON `null` | null | Giá trị null được gửi tường minh. |
| Field không xuất hiện | absent/missing | Không giống `null` hoặc chuỗi rỗng. |
| Query `?enabled=false` | string | Parser query thường cung cấp chuỗi `false`. |
| Query `?tag=a&tag=b` | nhiều giá trị | Có thể thành array hoặc được parser chọn một giá trị. |

Schema của endpoint phải định nghĩa rõ chấp nhận kiểu nào. Nếu API nhận JSON, một field boolean nên là JSON boolean. Nếu API nhận query parameter, contract có thể quy định chuỗi chính xác `true` hoặc `false`, rồi chuyển thành boolean sau khi parse.

## 2. Coercion trong JavaScript

JavaScript có nhiều quy tắc chuyển kiểu ngầm. Những quy tắc này thuận tiện trong UI nhưng dễ tạo điều kiện sai trong kiểm soát bảo mật.

### 2.1. Truthiness không phải boolean parsing

Trong JavaScript, chuỗi không rỗng là truthy, kể cả chuỗi `"false"` và `"0"`. Mảng và object cũng truthy, kể cả mảng rỗng và object rỗng.

```js
Boolean("false"); // true
Boolean("0");     // true
Boolean(0);        // false
Boolean([]);       // true
Boolean({});       // true
```

Do đó, không dùng:

```js
// Sai: chuỗi "false" vẫn truthy.
if (req.body.enabled) {
  enableFeature();
}
```

Thay vào đó, schema phải yêu cầu boolean thật:

```ts
if (typeof input.enabled !== "boolean") {
  throw validationError("enabled_must_be_boolean");
}

if (input.enabled === true) {
  enableFeature();
}
```

Nếu endpoint nhận query string, parse một tập biểu diễn được quy định:

```ts
function parseBooleanQuery(value: string | null): boolean | undefined {
  if (value === null) return undefined;
  if (value === "true") return true;
  if (value === "false") return false;
  throw validationError("invalid_boolean");
}
```

Không tự chấp nhận `yes`, `1`, `on`, `TRUE`, chuỗi rỗng hoặc các biến thể khác nếu contract không cho phép. Nếu muốn hỗ trợ nhiều biểu diễn, liệt kê rõ và chuẩn hóa chúng thành một boolean duy nhất trước khi business logic chạy.

### 2.2. So sánh lỏng và phép chuyển số

Toán tử `==` có thể ép kiểu trước khi so sánh. Các biểu thức như `"1" == 1` hoặc `0 == false` có thể cho kết quả true. Dùng so sánh nghiêm ngặt `===` sau khi validation đã xác nhận kiểu.

Các hàm chuyển số cũng có hành vi khác nhau:

```js
Number("");       // 0
Number("  ");     // 0
Number(null);     // 0
parseInt("12abc", 10); // 12
parseInt("1e3", 10);   // 1
```

Nếu endpoint cần số nguyên dương, đừng chỉ gọi `parseInt()` rồi chấp nhận kết quả. Hãy kiểm tra grammar đầy đủ trước:

```ts
function parsePositiveInteger(value: string): number {
  if (!/^[1-9][0-9]*$/.test(value)) {
    throw validationError("invalid_integer");
  }

  const parsed = Number(value);
  if (!Number.isSafeInteger(parsed) || parsed > 1000) {
    throw validationError("integer_out_of_range");
  }
  return parsed;
}
```

Regex xác nhận toàn bộ chuỗi là dạng thập phân đã chọn; `Number.isSafeInteger` tránh nhận số nguyên vượt phạm vi chính xác của JavaScript; giới hạn nghiệp vụ chặn giá trị quá lớn. Nếu cần số lớn hoặc tiền tệ, dùng biểu diễn decimal/string và thư viện số chính xác thay vì `Number` nhị phân.

### 2.3. Null, missing, empty và zero

Không dùng `value || defaultValue` khi `0`, `false` hoặc chuỗi rỗng có ý nghĩa hợp lệ:

```js
// Có thể thay cả 0 hoặc false bằng default.
const pageSize = req.query.pageSize || 20;

// Phân biệt missing/null với giá trị falsy.
const pageSize = req.query.pageSize ?? 20;
```

`??` chỉ phân biệt null/undefined với các giá trị khác; nó không thay thế validation. Nếu query parser có thể trả array hoặc object, vẫn phải kiểm tra kiểu trước.

Với PATCH, cần quy định:

- Field bị thiếu: không thay đổi field hiện tại.
- `null`: xóa giá trị hay không được phép, tùy contract.
- Chuỗi rỗng: có thể là giá trị rỗng hợp lệ hoặc validation error.
- `0` và `false`: giá trị thực, không được coi như missing.

Nếu framework model binder biến missing thành default value, ứng dụng có thể vô tình ghi đè dữ liệu. Dùng DTO hỗ trợ presence tracking hoặc kiểm tra field presence trước khi mapping.

## 3. Query parser và duplicate parameter

Query string là nguồn phổ biến của kiểu dữ liệu không ổn định. Tùy framework/parser, query parameter có thể là string, array, object lồng nhau hoặc giá trị đầu/cuối khi key xuất hiện nhiều lần.

Ví dụ:

```text
/api/items?limit=10&limit=1000
/api/report?admin=false&admin=true
/api/search?filter[status]=active
```

Một proxy có thể ghi nhận giá trị đầu tiên trong khi backend dùng giá trị cuối cùng. Một parser có thể trả `"10"`, parser khác trả `["10", "1000"]`. Nếu validation chỉ xem một giá trị nhưng business logic dùng giá trị khác, có thể xảy ra bypass.

### 3.1. Quy định cardinality

Với mỗi query parameter, định nghĩa nó là:

- **Single-valued**: chỉ được xuất hiện đúng một lần hoặc tối đa một lần.
- **Multi-valued**: được lặp, và ứng dụng xử lý toàn bộ danh sách theo schema.
- **Optional**: có thể vắng mặt, nhưng nếu xuất hiện phải đúng kiểu.

Với field nhạy cảm như `tenant`, `role`, `accountId`, `redirect`, `price`, `limit` hoặc `sort`, thường nên từ chối duplicate thay vì để framework tự chọn first/last.

```ts
const params = new URL(request.url).searchParams;
const limits = params.getAll("limit");

if (limits.length > 1) {
  throw validationError("duplicate_limit");
}

const limit = limits.length === 0
  ? 20
  : parsePositiveInteger(limits[0]);
```

`URLSearchParams.get()` trả giá trị đầu tiên; `getAll()` giúp kiểm tra cardinality. Nếu framework đã parse query trước đó, cần xác minh hành vi parser và dùng API tương đương để phát hiện duplicate.

### 3.2. Nested query và parser configuration

Một số query parser hỗ trợ cú pháp bracket/dot để tạo object hoặc array. Ví dụ `filter[role]=...` có thể trở thành object lồng nhau. Nếu endpoint chỉ mong đợi chuỗi đơn giản, không bật parser mở rộng không cần thiết.

Kiểm tra cấu hình:

- Parser nào được dùng trong production và phiên bản cụ thể?
- Có hỗ trợ nested object, array, prototype-related property hoặc dot notation không?
- Giới hạn depth, parameter count và array length là bao nhiêu?
- Unknown parameter có bị bỏ qua hay từ chối?
- Duplicate key được giữ, gộp, lấy first hay last?

Không dựa vào cấu trúc object do parser tạo ra nếu endpoint không có schema tương ứng. Validate kiểu và cấu trúc sau parse; tốt nhất tắt tính năng parser không cần.

## 4. Coercion trong JSON deserialization và model binding

Framework thường bind JSON vào DTO/class để thuận tiện. Một số thư viện có thể chuyển scalar string thành number/boolean hoặc xử lý enum/date theo quy tắc riêng; một số thư viện strict hơn. Hành vi phụ thuộc framework, phiên bản và cấu hình, nên phải kiểm tra đúng runtime đang triển khai.

### 4.1. Không giả định mọi JSON parser giống nhau

Các khác biệt cần xác minh:

- String số như `"42"` có được bind vào field integer không?
- Số thập phân như `42.7` có bị làm tròn, cắt phần thập phân hay từ chối?
- Boolean string `"false"` có được chuyển thành `false` không?
- `null` vào field non-nullable bị từ chối hay thành default?
- Field unknown bị bỏ qua hay gây lỗi?
- Duplicate JSON object key được từ chối hay giá trị đầu/cuối được giữ?
- Enum có phân biệt hoa/thường hoặc chấp nhận numeric ordinal không?
- Date parser chấp nhận timezone thiếu, format mơ hồ hoặc locale không?

Không dựa vào mặc định của framework mà không có test. Nâng cấp framework hoặc đổi parser có thể thay đổi coercion behavior.

### 4.2. Strict mode và schema

Ưu tiên cấu hình strict parsing/validation:

- Chỉ chấp nhận đúng JSON type đã khai báo.
- Từ chối scalar coercion nếu endpoint không yêu cầu.
- Từ chối field không biết ở DTO nhạy cảm để phát hiện typo và mass assignment.
- Từ chối duplicate keys nếu parser hỗ trợ; nếu không, chọn parser có hành vi rõ ràng hoặc phát hiện duplicate ở tầng token.
- Giới hạn nesting depth, number length, string length, array length và tổng body size.
- Cố định quy tắc date/time, decimal, enum và Unicode.

Ví dụ với Zod trong TypeScript:

```ts
import { z } from "zod";

const updateSchema = z.object({
  displayName: z.string().min(1).max(80),
  enabled: z.boolean(),
  pageSize: z.number().int().min(1).max(100)
}).strict();

const parsed = updateSchema.safeParse(req.body);
if (!parsed.success) {
  throw validationError("invalid_request");
}

const input = parsed.data;
```

Schema trên yêu cầu `enabled` là JSON boolean và `pageSize` là JSON number nguyên. Không dùng `z.coerce.boolean()` nếu contract yêu cầu boolean thật; JavaScript truthiness có thể biến string `"false"` thành `true`. Sau khi parse thành công, chỉ dùng `parsed.data`, không quay lại đọc `req.body`.

### 4.3. Unknown fields và mass assignment

Nếu DTO hoặc ORM model được bind trực tiếp từ request, client có thể gửi thêm field mà UI không hiển thị, ví dụ `isAdmin`, `ownerId`, `tenantId`, `balance` hoặc `approvalStatus`. Nếu framework bind các field đó hoặc coercion biến chúng thành kiểu được chấp nhận, đây là mass assignment/property injection risk.

Biện pháp:

- Dùng request DTO riêng, chỉ chứa field mà client được phép cập nhật.
- Bật strict/forbid unknown fields ở endpoint nhạy cảm.
- Map từng field đã validate sang domain model; không `Object.assign(entity, req.body)`.
- Không nhận role, owner, tenant hoặc quyền từ client làm nguồn có thẩm quyền.
- Tính các field đặc quyền từ principal và policy phía server.

Unknown field có thể được bỏ qua ở một số API để tương thích; nếu chọn vậy, phải bảo đảm chúng không được bind vào model hoặc ảnh hưởng side effect. Với endpoint thay đổi quyền hoặc tiền, từ chối field dư thường dễ kiểm toán hơn.

## 5. Coercion trong các hệ sinh thái phổ biến

Không có quy tắc chung rằng một framework luôn strict hoặc luôn coercive. Cần đọc cấu hình runtime cụ thể và khóa hành vi bằng test.

| Hệ sinh thái | Hành vi cần chú ý | Biện pháp kiểm soát |
| --- | --- | --- |
| JavaScript/Node.js | Truthiness, `==`, `Number()`, `parseInt()`, query parser trả string/array/object | Strict equality, kiểm tra `typeof`, schema strict và parse tường minh. |
| PHP | Request values thường là string/array; truthiness và `empty()` có quy tắc riêng, ví dụ chuỗi `"0"` được coi empty | Dùng filter/parser tường minh, phân biệt missing/null/empty và kiểm tra array/scalar. |
| Python | `bool("false")` là true; Pydantic hoặc model layer có thể coercive tùy mode/version | Strict field types hoặc strict mode; không dùng `bool()` để parse input text. |
| Java/Jackson/Spring | Scalar coercion, enum/date binding và unknown property behavior phụ thuộc cấu hình/version | Cấu hình coercion rõ, DTO riêng, bean validation và integration tests. |
| .NET model binding | Query/form binding chuyển string sang kiểu đích theo binder; JSON formatter có quy tắc riêng | Kiểm tra ModelState, format/range, custom binder khi cần và DTO allowlist. |
| Go `encoding/json` | Kiểu JSON không khớp field thường gây lỗi; unknown fields mặc định có thể bị bỏ qua nếu không bật strict option | `DisallowUnknownFields`, giới hạn body và kiểm tra trailing data. |

### 5.1. PHP: empty và scalar/array

Trong PHP, `empty()` không tương đương kiểm tra field có tồn tại hay có giá trị boolean false. Chuỗi `"0"` cũng được coi là empty. Request parameter có thể là string hoặc array nếu client gửi nhiều giá trị/cú pháp bracket.

Không dùng:

```php
if (empty($_POST['enabled'])) {
    // Không thể phân biệt đầy đủ missing, "0", false và các dạng khác.
}
```

Thay vào đó, kiểm tra presence, kiểu và grammar:

```php
if (!array_key_exists('enabled', $_POST) ||
    !is_string($_POST['enabled'])) {
    throw new InvalidArgumentException('enabled is required');
}

if ($_POST['enabled'] !== 'true' && $_POST['enabled'] !== 'false') {
    throw new InvalidArgumentException('invalid enabled');
}

$enabled = $_POST['enabled'] === 'true';
```

Ví dụ dành cho form-urlencoded; JSON endpoint cần parse JSON và yêu cầu boolean JSON thật.

### 5.2. Python: bool không phải boolean parser

Trong Python, `bool("false")` là `True` vì chuỗi không rỗng. Nếu dùng Pydantic hoặc thư viện model binding, kiểm tra strict mode của phiên bản đang triển khai. Với API cần boolean thật, schema phải từ chối string và số thay vì tự ép kiểu.

Ví dụ logic tường minh:

```python
def require_json_bool(value):
    if type(value) is not bool:
        raise ValueError("expected JSON boolean")
    return value
```

Dùng `type(value) is bool` ở đây để tránh coi integer `0`/`1` là boolean do quan hệ kiểu trong Python. Với model library, cấu hình strict field và test cả `true`, `false`, `"false"`, `0`, `1`, `null`.

### 5.3. Go: strict decoding và unknown fields

Với Go `encoding/json`, có thể dùng decoder để từ chối field không có trong struct:

```go
decoder := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBodyBytes))
decoder.DisallowUnknownFields()

var input UpdateRequest
if err := decoder.Decode(&input); err != nil {
    writeBadRequest(w)
    return
}

if err := decoder.Decode(&struct{}{}); err != io.EOF {
    writeBadRequest(w)
    return
}
```

Đoạn thứ hai kiểm tra không còn JSON value thứ hai/trailing content sau object đầu. `DisallowUnknownFields` không tự giải quyết duplicate object keys; cần biết parser behavior và bổ sung kiểm tra nếu duplicate key nằm trong threat model. Với `interface{}`/`any`, cân nhắc `UseNumber()` để tránh tự chuyển mọi JSON number thành `float64` khi cần giữ chính xác số.

## 6. Canonicalization trước validation

Input có thể có nhiều biểu diễn cùng ý nghĩa: khoảng trắng quanh số, chữ hoa/thường trong enum, Unicode dạng composed/decomposed, percent encoding trong URL hoặc dấu phân cách locale. Nếu validation và business logic canonicalize khác nhau, có thể tạo bypass.

Quy trình nên là:

1. Parse theo media type bằng parser chuẩn.
2. Xác định kiểu thô và cấu trúc theo schema.
3. Canonicalize theo quy tắc field đã công bố, nếu cần.
4. Validate kiểu, grammar, miền giá trị và quan hệ nghiệp vụ trên giá trị canonical.
5. Dùng đúng giá trị validated/canonical cho authorization và business logic.

Không canonicalize tùy tiện mọi field. Ví dụ không tự trim password, không lower-case mọi identifier nếu hệ thống phân biệt hoa/thường, không normalize một token có chữ ký hoặc mã opaque nếu contract yêu cầu byte-exact.

### 6.1. Numeric values

Với số, định nghĩa:

- Có cho phép dấu `+` hay chỉ số dương không?
- Có cho phép dấu âm, số thập phân, exponent hoặc leading zero không?
- Có chấp nhận khoảng trắng trước/sau không?
- Đơn vị là integer, decimal, currency minor units hay floating point?
- Min/max và độ chính xác tối đa là bao nhiêu?

Với tiền tệ, thường dùng decimal fixed precision hoặc integer minor units. Không dùng float binary để quyết định số dư, giá hoặc quyền hạn.

### 6.2. Date/time

Ngày giờ có thể mơ hồ nếu thiếu timezone hoặc format phụ thuộc locale. Dùng format API rõ, thường ISO 8601/RFC 3339 theo contract, quy định timezone và từ chối ngày không hợp lệ. Không để server locale quyết định `01/02/2026` là ngày 1 tháng 2 hay ngày 2 tháng 1.

### 6.3. Enum và identifier

Enum nên dùng tập giá trị allowlist và quy tắc case rõ. Identifier nên có grammar/độ dài cụ thể; nếu hệ thống phân biệt case thì không tự lower-case. Unicode normalization chỉ áp dụng khi định danh có hợp đồng normalization và mọi hệ thống downstream dùng cùng quy tắc.

## 7. Coercion có thể bypass những kiểm soát nào?

### 7.1. Boolean authorization flag

Nếu code dùng truthiness hoặc coercive comparison, string `"false"`, number `1`, array hoặc object có thể làm nhánh điều kiện chạy khác dự kiến. Tuy nhiên field `isAdmin` hoặc `canApprove` từ client vốn không được dùng làm nguồn quyền.

Thiết kế đúng:

- Client chỉ gửi yêu cầu nghiệp vụ, ví dụ `action=approve` nếu được phép yêu cầu hành động đó.
- Server lấy principal từ session/token đã xác minh.
- Server kiểm tra permission trên tài nguyên và tenant.
- Nếu request có field quyền như `isAdmin`, `role` hoặc `ownerId`, từ chối hoặc bỏ qua theo contract; không dùng để cấp quyền.

Strict boolean validation không thay thế authorization. Một boolean JSON thật `true` vẫn không chứng minh người gửi có quyền.

### 7.2. Numeric limit và quota

Nếu endpoint nhận `limit`, `amount`, `quantity` hoặc `pageSize`, coercion lỏng có thể biến chuỗi rỗng thành 0, cắt phần thập phân hoặc chấp nhận prefix số. Điều này có thể làm bypass giới hạn, tạo số lượng ngoài dự kiến hoặc gây lỗi tính toán.

Kiểm tra grammar đầy đủ, kiểu number/int, range, precision và overflow. Với quota, tính bằng integer/decimal chính xác; không tin giá trị đã được framework tự ép mà chưa kiểm tra.

### 7.3. Duplicate key và parser disagreement

Nếu gateway, validation layer và business handler chọn các duplicate parameter khác nhau, attacker có thể khiến tầng kiểm tra thấy một giá trị còn tầng thực thi dùng giá trị khác. Tình huống tương tự có thể xuất hiện với duplicate JSON keys nếu parser không thống nhất.

Chọn một parser boundary có thẩm quyền, từ chối duplicate cho field đơn trị và không parse raw request lần nữa bằng thư viện khác ở tầng sau.

### 7.4. Null và PATCH semantics

Nếu missing và null bị gộp thành default, một PATCH có thể vô tình xóa hoặc thay đổi field. Ngược lại, nếu validation coi null là absent nhưng persistence layer coi null là giá trị xóa, policy có thể bị bypass.

Định nghĩa rõ semantics từng field và test ba trạng thái: missing, null và value. Dùng DTO có presence tracking hoặc explicit patch operations.

### 7.5. Mass assignment và field dư

Framework có thể bind các field không hiển thị trong form nếu DTO/entity có thuộc tính tương ứng. Coercion có thể giúp field dư đi vào kiểu đích mà developer không dự kiến. Dùng DTO riêng, strict unknown-field policy và mapping tường minh.

## 8. Xây dựng pipeline validation strict

Một endpoint nên có contract rõ ràng cho media type, schema, coercion và lỗi.

Ví dụ JSON request:

```json
{
  "displayName": "An",
  "enabled": false,
  "pageSize": 25
}
```

Contract:

- `displayName`: string, 1–80 ký tự theo quy tắc Unicode đã chọn.
- `enabled`: JSON boolean, không chấp nhận string hoặc integer.
- `pageSize`: JSON number nguyên, từ 1 đến 100.
- Unknown fields: từ chối.
- Duplicate object keys: từ chối nếu parser có khả năng phát hiện.
- `null`: không hợp lệ cho các field này trừ khi schema quy định.

Ví dụ xử lý:

```ts
const parsed = updateSchema.safeParse(req.body);
if (!parsed.success) {
  return res.status(422).json({ code: "validation_failed" });
}

const input = parsed.data;
await updateProfile({
  displayName: input.displayName,
  enabled: input.enabled,
  pageSize: input.pageSize
});
```

Điểm quan trọng là mọi bước sau dùng `input` đã parse/validate. Không validate `parsed.data` rồi đọc lại `req.body` hoặc merge request object vào entity.

### 8.1. Schema strict không tự kiểm tra nghiệp vụ

Schema có thể xác nhận `pageSize` là integer trong khoảng 1–100, nhưng không xác nhận người dùng có quyền xem dữ liệu đó. Sau schema validation vẫn cần:

- Kiểm tra resource ownership/tenant.
- Kiểm tra quota và rate limit.
- Kiểm tra trạng thái workflow.
- Kiểm tra quan hệ giữa các field.
- Kiểm tra quyền thay đổi từng field.

### 8.2. Không dùng coercion làm tiện ích toàn cục

Tránh bật một chế độ coercion toàn cục khiến mọi string tự chuyển thành number/boolean/date. Các endpoint có hợp đồng khác nhau; một field có thể là ID dạng chuỗi ở endpoint này và number ở endpoint khác.

Nếu cần conversion cho query string, làm ở adapter/DTO biên của endpoint đó, kiểm tra đầy đủ rồi tạo kiểu domain rõ. Không sửa giá trị gốc toàn cục hoặc để middleware chuyển kiểu không phân biệt route.

## 9. Error handling và logging

Validation error nên cho client biết field nào sai và mã lỗi ổn định, nhưng không tiết lộ parser internals hoặc dữ liệu nhạy cảm.

Ví dụ:

```json
{
  "code": "validation_failed",
  "errors": [
    { "field": "pageSize", "reason": "integer_out_of_range" },
    { "field": "enabled", "reason": "boolean_required" }
  ]
}
```

Không trả stack trace, tên class, binder internals, SQL, raw payload hoặc giá trị secret. Log nội bộ có thể ghi parser/version, endpoint, request ID, error code và metadata đã redacted. Không ghi password, token hoặc toàn bộ request body chỉ để debug coercion.

Status code cần theo API contract: `400` cho cú pháp/request không thể parse, `415` cho media type không hỗ trợ, `413` cho body quá lớn, `422` nếu contract dùng cho dữ liệu đã parse nhưng không thỏa schema/validation. Dùng nhất quán; không trả 500 cho input không hợp lệ.

## 10. Kiểm thử coercion và parser behavior

Test cần khóa hành vi thực tế của framework đang deploy. Đừng chỉ unit test helper conversion; phải gửi HTTP request qua parser, middleware, model binder và controller thật.

### 10.1. Ma trận boolean

| Input | Nếu field yêu cầu JSON boolean | Nếu query contract nhận `true`/`false` |
| --- | --- | --- |
| `true` | Chấp nhận boolean true | Chuỗi `true` chấp nhận |
| `false` | Chấp nhận boolean false | Chuỗi `false` chấp nhận |
| `"true"` | Từ chối vì là string | Chấp nhận nếu query string đúng grammar |
| `"false"` | Từ chối vì là string | Chấp nhận nếu query string đúng grammar |
| `1` / `0` | Từ chối vì là number | Từ chối nếu contract chỉ nhận chữ true/false |
| `"1"` / `"0"` | Từ chối vì là string | Từ chối nếu contract chỉ nhận chữ true/false |
| `null` | Từ chối nếu field non-nullable | Không áp dụng; query có thể vắng mặt hoặc có chuỗi rỗng |
| `""` | Từ chối vì là string | Từ chối; không tự coi là false |
| `[]` / `{}` | Từ chối vì sai kiểu | Từ chối nếu parser tạo array/object |

### 10.2. Ma trận số

Kiểm tra:

- `0`, số âm, số nguyên dương, decimal và exponent.
- `"12"`, `"12abc"`, `" 12 "`, `""`, `"+12"`, `"01"`.
- Số vượt `Number.MAX_SAFE_INTEGER` hoặc giới hạn domain.
- `null`, boolean, array và object.
- Giá trị lặp query parameter và nested object.
- Decimal precision với tiền tệ hoặc quota.

Test phải xác minh cả kiểu sau parser, kết quả schema và giá trị thực sự được business logic dùng.

### 10.3. Ma trận object và parameter

- Field bị thiếu, null, empty và default.
- Unknown field như `isAdmin`, `ownerId`, `tenantId` hoặc field nội bộ.
- Duplicate query keys và duplicate JSON object keys.
- Query nested bracket/dot notation.
- Array gửi vào field single-valued và scalar gửi vào field array.
- Enum khác case, numeric ordinal và giá trị ngoài allowlist.
- Date không timezone, format locale và ngày không tồn tại.
- JSON trailing data, body sai Content-Type và malformed JSON.

### 10.4. Integration và regression tests

Với mỗi endpoint nhạy cảm:

1. Gửi payload đúng contract và xác nhận thành công.
2. Gửi cùng ý nghĩa dưới kiểu khác và xác nhận bị từ chối nếu contract strict.
3. Gửi duplicate field và xác nhận không có parser disagreement.
4. Gửi unknown privileged field và xác nhận không thay đổi domain state.
5. Kiểm tra audit/log không chứa secret hoặc raw body.
6. Nâng cấp framework/parser trong test matrix và xác nhận hành vi coercion không thay đổi ngoài dự kiến.

Không chỉ assert status code. Kiểm tra database state, authorization decision, event phát ra và downstream request để chắc chắn input không hợp lệ không tạo side effect.

## 11. Lỗi triển khai thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Dùng truthiness để đọc boolean | Chuỗi `"false"` hoặc object có thể thành true. | Yêu cầu boolean thật hoặc parse grammar rõ. |
| Dùng `==` trong điều kiện quyền | Runtime tự ép kiểu trước khi so sánh. | Strict equality sau schema validation. |
| Dùng `parseInt()` không kiểm tra toàn chuỗi | Prefix số được chấp nhận dù phần còn lại sai. | Validate grammar đầy đủ, range và safe integer. |
| Bật coercion toàn cục | Các endpoint có thể nhận biểu diễn ngoài contract. | Conversion tường minh theo từng field/endpoint. |
| Không phân biệt missing, null, empty và zero | PATCH/default có thể ghi đè hoặc xóa dữ liệu ngoài ý muốn. | Presence tracking và semantics rõ cho từng field. |
| Không xử lý duplicate query key | Proxy và backend có thể dùng giá trị khác nhau. | Cardinality rõ, từ chối duplicate cho field đơn trị. |
| Không kiểm tra duplicate JSON key | Parser khác nhau có thể chọn giá trị khác nhau. | Parser có chính sách rõ hoặc phát hiện duplicate. |
| Bind request trực tiếp vào ORM entity | Mass assignment và field đặc quyền bị cập nhật. | DTO allowlist và mapping thủ công. |
| Validate một object nhưng dùng object gốc | Coercion/transform khác nhau giữa hai object. | Chỉ dùng parsed/validated result sau validation. |
| Tin enum/date parser mặc định | Case, locale hoặc timezone có thể tạo diễn giải khác. | Format và allowlist tường minh. |
| Chỉ test unit conversion helper | Bỏ sót parser, middleware và binder behavior thực tế. | Integration tests qua toàn bộ HTTP stack. |
| Dùng output encoding để sửa input type | HTML escape không giải quyết coercion hoặc authorization. | Parse, canonicalize, validate và authorize riêng. |

## 12. Checklist review

- [ ] Endpoint quy định rõ media type, JSON/query/form contract và kiểu từng field.
- [ ] Framework/parser version và cấu hình coercion được biết, kiểm soát và có test.
- [ ] Boolean không được suy ra bằng truthiness; JSON boolean và query string boolean được phân biệt.
- [ ] Number được kiểm tra grammar, integer/decimal, range, precision và overflow.
- [ ] Không dùng loose equality hoặc parse prefix số trong điều kiện bảo mật.
- [ ] Missing, null, empty, zero và false có semantics riêng, đặc biệt với PATCH.
- [ ] Query parameter có cardinality rõ; duplicate key của field đơn trị bị từ chối.
- [ ] Nested query parser chỉ bật tính năng cần thiết và có depth/parameter limits.
- [ ] JSON deserializer có strict type behavior; unknown field và duplicate key có policy rõ.
- [ ] DTO chỉ chứa field client được phép; không bind trực tiếp request vào entity/domain model.
- [ ] Authorization lấy principal từ credential đã xác minh và policy server, không lấy role/owner/tenant từ request.
- [ ] Sau validation, code chỉ dùng parsed/validated object, không quay lại request object gốc.
- [ ] Canonicalization được định nghĩa theo field và chạy nhất quán trước validation/business logic.
- [ ] Date/time, enum, Unicode và decimal có format/normalization contract rõ.
- [ ] Error response không lộ stack trace, raw payload hoặc dữ liệu nhạy cảm.
- [ ] Có integration tests cho coercion, duplicate keys, unknown fields, null/missing và framework upgrade.

## Kết luận

Coercion trong framework có thể làm cùng một input được diễn giải thành string, number, boolean, array hoặc default value khác nhau giữa parser, validator và business logic. Hãy định nghĩa kiểu dữ liệu trên wire, dùng strict schema và DTO allowlist, từ chối duplicate/unknown fields ở endpoint nhạy cảm, đồng thời phân biệt missing, null, empty, zero và false. Nếu query cần chuyển từ string sang kiểu domain, kiểm tra grammar đầy đủ rồi convert tường minh; sau validation chỉ dùng object đã được xác thực. Authorization luôn dựa trên principal và policy phía server. Integration tests qua HTTP stack thật giúp khóa hành vi coercion khi framework hoặc parser được nâng cấp.
