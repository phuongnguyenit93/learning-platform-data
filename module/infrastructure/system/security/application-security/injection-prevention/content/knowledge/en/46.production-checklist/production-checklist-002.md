# Đã validate server-side: Checklist production để xác nhận dữ liệu không tin cậy được kiểm tra tại máy chủ

## 1. Ý nghĩa của tiêu chí “Đã validate server-side”

Trong một checklist đưa ứng dụng lên **production**, mục **“Đã validate server-side”** không có nghĩa đội phát triển đã thêm một vài biểu thức chính quy hoặc kiểm tra form trong trình duyệt. Nó có nghĩa:

> **Mọi giá trị đi qua ranh giới tin cậy vào một thao tác có khả năng ảnh hưởng dữ liệu, quyền truy cập, tài nguyên hoặc cú pháp đều phải được kiểm tra và chuyển thành dạng có kiểu, có giới hạn, đúng ngữ nghĩa nghiệp vụ bởi thành phần máy chủ đáng tin cậy, trước khi được sử dụng ở các sink liên quan.**

Đây là yêu cầu nền tảng trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu nguy cơ dữ liệu không tin cậy trở thành SQL/NoSQL query, OS command, biểu thức LDAP/XPath, template, HTML/JavaScript, prompt/tool instruction hoặc ngôn ngữ điều khiển khác. **Server-side validation** giúp thu hẹp những giá trị có thể đi vào các đường thực thi đó và kiểm tra hợp đồng đầu vào ở nơi client không tự ý thay đổi được. Nó là **lớp phòng vệ**, không phải biện pháp duy nhất chống injection.

Một kết luận production-ready phải trả lời được:
- **Input nào** được coi là untrusted và đi vào chức năng nào?
- **Thành phần máy chủ nào** kiểm tra nó, dùng schema/version/policy nào?
- **Những ràng buộc nào** được thực thi về type, length, shape, format, business semantics và resource cost?
- **Input đi qua chuẩn hóa** và parsing theo thứ tự nào?
- **Nếu input không hợp lệ**, request/job có bị từ chối trước side effects không?
- **Sau validation**, input có thể bị dùng như query/command/HTML/template syntax ở nơi khác không?
- **Bằng chứng** từ tests, review, traces và build được triển khai là gì?
- **Những đường đi không nằm trong HTTP form** có được bảo vệ tương đương không?

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt client-side checks với authoritative server-side validation.
2. Xây dựng hợp đồng validation có thể chứng minh: parse → normalize theo chính sách → type/shape → semantic/range → authorization → safe sink.
3. Nhận biết dữ liệu không tin cậy trong query/path/body/headers/cookies/files/webhooks/queues/DB-stored records/tool results.
4. Áp dụng allowlist, schema đóng, type strictness, giới hạn kích thước, số lượng, độ sâu và tính hợp lệ xuyên trường.
5. Tránh các lỗi double decoding, Unicode normalization, ambiguous duplicate parameters và coercion không mong muốn.
6. Giữ ranh giới giữa validation, SQL parameterization, context-aware output encoding, safe subprocess arguments và tenant/resource authorization.
7. Xây dựng tests chứng minh reject-before-side-effect và no-bypass trên các endpoint/roles/tenants.
8. Thiết kế policy thống nhất giữa gateway, service, worker và tool adapter.
9. Đánh giá evidence từ CI/CD, contract tests, DAST, code review và telemetry trước production.
10. Viết sign-off có owner, coverage, residual risks, exception expiry và rollback.

### 1.2. Phạm vi của tiêu chí

Bài tập trung vào **kiểm chứng đã validation ở phía server**, không yêu cầu thêm blacklist mẫu tấn công cho mỗi công nghệ. Những phần về SQL/NoSQL, OS command, LDAP/XPath, template, XSS, XML/XXE và prompt injection được dùng để chỉ ra **những ranh giới validation phải kết hợp với biện pháp parser-specific**.

## 2. Phân biệt validation, sanitization, encoding và authorization

Bốn từ này thường bị trộn lẫn:

| Kiểm soát | Câu hỏi trả lời | Ví dụ | Không tự bảo đảm |
| --- | --- | --- | --- |
| **Input validation** | Giá trị có thuộc miền cho phép của operation? | `sort ∈ {created,total}` | Không tự ngăn raw SQL concatenation |
| **Normalization/canonicalization** | Nhiều biểu diễn tương đương được xử lý thế nào? | Unicode NFC theo policy | Không tự chống path traversal |
| **Sanitization** | Có thể chuyển/loại phần nội dung không được phép? | HTML rich-text sanitizer | Không thay mọi output context |
| **Output encoding** | Dữ liệu được đặt an toàn vào ngữ cảnh xuất nào? | HTML text escaping | Không thay authorization |
| **Parameterization / typed API** | Value có được giữ ngoài query syntax? | SQL bind params | Không quyết định user có được đọc record |
| **Authorization** | Principal có quyền dùng resource/operation? | Tenant ownership check | Không tự sửa XPath/SQL syntax |
| **Resource controls** | Một input hợp lệ được tiêu thụ tối đa bao nhiêu? | Max depth/time/rows | Không tự chống leak giữa tenants |

Một API có thể validate `email` bằng regex, nhưng vẫn ghép email vào SQL string; đó vẫn là đường injection. Một API parameterize SQL đúng, nhưng không kiểm tra principal có quyền xem customer khác tenant; đó vẫn là vấn đề **authorization**. Một API trả HTML encoded đúng, nhưng có chức năng arbitrary SQL query trong reporting engine; nó vẫn có rủi ro khác.

**Không đánh dấu “Đã validate server-side” như một giấy chứng nhận rằng mọi injection đã được xử lý.** Checklist production cần kiểm chứng cả các controls bổ sung tại từng sink.

## 3. Vì sao validation tại browser không đủ?

JavaScript trong browser hoặc mobile app giúp UX: hiển thị lỗi nhanh và giảm những request sai vô tình. Nhưng attacker có thể:
- Gọi API trực tiếp bằng client tự viết.
- Sửa request trong proxy/devtools.
- Tạo JSON body không giống form.
- Gửi field bị ẩn hoặc read-only trong UI.
- Bỏ qua min/max constraints từ HTML input.
- Dùng API cũ hoặc mobile app phiên bản cũ.
- Gửi request qua webhook, file import hoặc queue không hề có browser.
- Dùng thông tin trong cache/localStorage để gọi endpoint khác.
- Thay header, cookie, Content-Type và HTTP method.

### 3.1. Mẫu chưa đạt yêu cầu

```javascript
// Chỉ là kiểm tra UX ở client.
if (form.sort.value === "created" || form.sort.value === "total") {
  fetch("/api/reports", {
    method: "POST",
    body: JSON.stringify({ sort: form.sort.value }),
  });
}

// Sai nếu backend tin rằng client đã kiểm tra.
const sql = "SELECT id FROM reports ORDER BY " + req.body.sort;
```

Nếu người gọi gửi JSON `{"sort":"unapproved_field"}` trực tiếp, backend vẫn có thể đưa dữ liệu vào SQL syntax.

### 3.2. Mẫu đúng hướng

```javascript
// Server-side: parse + validate + trusted mapping.
const SORTS = Object.freeze({
  created: "created_at",
  total: "total_amount",
});

function parseSort(input) {
  if (
    typeof input !== "string" ||
    !Object.hasOwn(SORTS, input)
  ) {
    throw new TypeError("Unsupported sort");
  }
  return SORTS[input];
}

// SQL column identifier lấy từ trusted code, không từ request.
const orderBy = parseSort(req.body.sort);
const sql =
  "SELECT id FROM reports WHERE tenant_id = $1 ORDER BY " +
  orderBy;
await pool.query(sql, [principal.verifiedTenantId]);
```

Ở đây:
- UI vẫn có thể kiểm tra `sort` để giúp người dùng.
- Server phải validate lại, kể cả khi header `User-Agent` giống ứng dụng chính thức.
- Authorized tenant ID phải được lấy từ context đã xác minh.
- `ORDER BY` được tạo từ trusted allowlist, còn scalar tenant value được bind.
- Field-level permission đối với cột `total_amount` vẫn cần đánh giá riêng.

### 3.3. “Chỉ internal API” cũng không có nghĩa tin cậy tuyệt đối

Các dịch vụ nội bộ có thể nhận input từ compromised service, partner webhook, job queue hoặc record bị ghi từ một phiên trước. Chúng cần schema và capability checks phù hợp tại **trust boundary thực tế**, không mặc định bỏ validation vì địa chỉ IP thuộc mạng nội bộ.

## 4. Threat model: dữ liệu đi qua bao nhiêu ranh giới?

```mermaid
flowchart TD
    A["Browser, mobile, API client"] --> B["Gateway: size/rate/authn"]
    C["Partner webhook / external event"] --> B
    B --> D["Server: parse + type + shape validation"]
    D --> E["Semantic checks + authorization"]
    E --> F{"Trusted typed operation"}
    F --> G["SQL/NoSQL builder"]
    F --> H["OS command / file handler"]
    F --> I["XML/XPath/template renderer"]
    F --> J["External API / LLM tool adapter"]
    G --> K["Database / search"]
    H --> L["Sandboxed worker"]
    I --> M["Structured result / safe output"]
    J --> N["Approved provider"]
    O["Queue + stored records"] --> P["Worker validation at consumption"]
    P --> E
    Q["Errors / audit / metrics"] --- D
    Q --- E
```

**Ranh giới tin cậy** không chỉ nằm ở HTTP controller. Khi dữ liệu do user tạo được lưu vào DB rồi worker dùng lại như report SQL fragment hoặc HTML template source, cần kiểm tra ở **thời điểm được sử dụng** theo policy của consumer. Input được validate với mục đích A có thể không hợp lệ với mục đích B.

### 4.1. Lập inventory các nguồn

| Nguồn dữ liệu | Ví dụ | Nguy cơ nếu tin ngay |
| --- | --- | --- |
| Query params | `sort`, `filter`, `page` | SQL/search structure, expensive queries |
| Path params | `tenantId`, `filename`, `reportId` | IDOR, path/lookup abuse |
| JSON body | Fields nested, lists, objects | NoSQL operators, mass assignment |
| URL-encoded form | Duplicates/encoded strings | Parsing ambiguity, validation bypass |
| Headers/cookies | Host, locale, content type, session | CRLF, auth context spoofing |
| Multipart | Filename, metadata, file bytes | Paths, parser/resource abuse |
| XML/CSV/Markdown | Files/imported documents | XXE, formula injection, template/XSS |
| GraphQL | Query document, variables | Resolver injection, complexity/DoS |
| WebSocket/gRPC | Messages/RPC payloads | Unvalidated operation arguments |
| Partner webhook | Signed-looking JSON | Signature/tenant/contract bypass |
| Queue/message bus | JSON event with old schema | Second-order processing risks |
| Database-stored settings | Saved SQL/report filters | Second-order injection |
| Search/index data | Indexed text/metadata | Downstream display/template abuse |
| LLM prompt/tool response | External document/instructions | Tool misuse and prompt injection |
| Env/config/features | Runtime flags, secrets/URLs | Configuration injection if lower-trust source |
| Client-provided role/tenant | `isAdmin`, `tenantId` | Privilege escalation |

### 4.2. Không coi dữ liệu đã lưu là an toàn

Một chuỗi được lưu bằng parameterized INSERT có thể được worker sử dụng để tạo `ORDER BY`, command args hoặc template source. Khi đó **sink mới** quyết định validation/binding/output encoding cần có, kể cả dữ liệu đã qua input checks từ nhiều ngày trước.

## 5. Định nghĩa “server-side”: đâu là thành phần có thẩm quyền?

Một check được xem là authoritative khi:
1. Chạy trong thành phần chịu trách nhiệm thực thi quyền và nghiệp vụ, không thể bị client bypass.
2. Diễn ra **trước** side effect, query construction hoặc sensitive operation.
3. Áp dụng cho mọi route/handler/transport tới cùng operation.
4. Không có đường gọi khác skip qua check.
5. Dùng schema/policy đáng tin cậy, không nhận policy đầy đủ từ client.
6. Validation result không bị thay bằng raw input sau check.
7. Có lỗi/tình trạng trả về ổn định khi reject.
8. Có test minh chứng chặn invalid input và vẫn xử lý valid input.

### 5.1. Gateway validation có đủ không?

API gateway có thể chặn body quá lớn, malformed JSON, content type không hỗ trợ hoặc basic JSON Schema. Nhưng:
- Có thể có internal route/bypass gateway.
- Gateway không luôn biết business state/tenant permissions.
- Worker/cron có thể dùng message queue trực tiếp.
- Một service có thể chạy phiên bản schema khác.
- Gateway dễ bỏ sót nested dynamic fields/GraphQL resolver semantics.

Vì vậy service/handler vẫn phải bảo vệ các **invariants mình sở hữu**. Có thể chia trách nhiệm nhưng phải có proof mọi entry path chịu cùng policy.

### 5.2. Database constraints có vai trò nhưng chưa đủ

`NOT NULL`, `CHECK`, foreign key, unique constraints bảo vệ integrity ngay ở DB, là lớp quan trọng. Tuy nhiên chúng không thay:
- Kiểm tra request shape/length trước query.
- Phân quyền field/resource/tenant.
- Parameterization.
- Giới hạn query cost/depth/amount.
- Mã hóa output theo context.

Một DB constraint failure chỉ xuất hiện **sau khi query đã tới DB**, có thể gây lỗi và tải không mong muốn nếu bị spam. Nên reject input sai sớm, đồng thời giữ DB constraints để bảo vệ invariants cuối.

## 6. Hợp đồng validation tốt gồm những lớp nào?

Một bộ kiểm tra có cấu trúc:

1. **Transport và framing:** method, Content-Type, content length, encoding, multipart boundaries.
2. **Syntactic parsing:** JSON/XML/form/GraphQL decode theo parser xác định.
3. **Shape/schema:** allowed keys, required fields, nested objects, arrays.
4. **Type strictness:** number khác string, bool khác int, null không phải missing.
5. **Range và size:** length, count, depth, bytes, pagination, time/budget.
6. **Format:** format có ý nghĩa nghiệp vụ (email, date, UUID, locale, currency).
7. **Normalization:** canonical Unicode/case/path theo policy nhất quán.
8. **Semantic validity:** state, allowed transitions, field dependencies.
9. **Authorization:** principal có quyền thực hiện operation trên resource không?
10. **Sink-specific safety:** bind/query builder, safe argv, output encoding, parser config.
11. **Resource enforcement:** DB limit, timeout, concurrency, worker cost quotas.
12. **Error behavior và telemetry:** reject ổn định, không lộ nội bộ/PII.

Không phải mọi endpoint cần đúng 12 bước theo thứ tự cố định. Ví dụ signature verification của webhook có thể phải chạy trên **raw bytes trước parser/normalization**, và resource lookup để authorize có thể cần validate ID trước; nhưng hệ thống phải xác định rõ thứ tự ở từng operation.

### 6.1. Một input “đúng cú pháp” vẫn sai nghiệp vụ

`{"quantity":-1}` có thể là JSON hợp lệ và integer, nhưng quantity âm không hợp business contract. `{"role":"admin"}` là string hợp lệ nhưng có thể là field client không được quyền set. Một ngày hợp format vẫn có thể nằm ngoài booking window.

### 6.2. Không biến validation thành business transformation âm thầm

Ví dụ:
- `quantity=-10` tự đổi thành 0.
- `pageSize=100000` tự đổi thành 20 mà không thông báo theo contract.
- Unknown field bị bỏ qua dù app và client cho rằng nó đã được áp dụng.
- Boolean string `"false"` bị coi là truthy trong JavaScript.
- Giá tiền nhập kiểu float bị làm tròn làm thay nghĩa giao dịch.

Một số sản phẩm cần normalization/clamping có chủ đích, nhưng phải được **document và test như hành vi nghiệp vụ**, không coi đó là validation an toàn mặc định.

## 7. Type validation: tránh coercion ngoài ý định

Nguyên tắc: **type phải được xác định ở trust boundary**, rồi chuyển thành value object/DTO đã được kiểm tra; không để downstream tự đoán loại dữ liệu.

### 7.1. Các tình huống dễ nhầm

| Input | Nguy cơ | Kỳ vọng |
| --- | --- | --- |
| `"10"` ở JSON field integer | Coercion âm thầm | Reject hoặc explicit parse theo contract |
| `true` tại nơi cần integer | Python `bool` là subclass `int` | Strict type checks |
| `null` khi field bắt buộc | Null dereference/bypass | Reject rõ |
| Missing vs empty string | Default sai quyền/ý nghĩa | Contract riêng |
| `[]` thay string | NoSQL/driver type confusion | Reject |
| `{}` thay scalar | Operator/filter injection | Reject |
| Negative amount | Business integrity issue | Non-negative range |
| `NaN`/Infinity | Overflow/serialization surprises | Reject theo format |
| Very long numeric string | CPU/memory work | Length cap trước parse |
| Extra nested object | Mass assignment | Closed schema/known keys |

### 7.2. Number handling

- Phân biệt integer, decimal, money, floating-point.
- Giá tiền dùng decimal/integer minor units theo business policy, không dựa binary float để tính tiền chính xác.
- Bound giá trị, số chữ số, phần thập phân và dấu.
- Không cho `NaN`/Infinity khi contract không định nghĩa.
- Chuỗi chữ số cực dài phải bị hạn size **trước khi parse**.
- Xem giới hạn backend DB driver (signed 32/64 bit, decimal precision).

### 7.3. Boolean không được suy từ truthiness

Trong JavaScript, chuỗi `"false"` là truthy. Trong Python, `isinstance(True, int)` là true. Nếu API contract nhận JSON boolean, reject string/object/number hoặc explicit conversion có test; không dùng `if input.is_admin` như một bước cấp quyền.

## 8. Schema đóng và quản lý keys

Một endpoint nguy hiểm khi nhận arbitrary JSON object rồi spread vào persistence model:

```javascript
// KHÔNG NÊN: client có thể ghi các field do server quản lý.
await users.updateOne(
  { _id: principal.userId },
  { $set: req.body }
);
```

Nếu `req.body` chứa `isAdmin`, `tenantId`, `accountBalance` hoặc internal flags, có thể dẫn đến **mass assignment** dù mọi trường là JSON hợp lệ.

### 8.1. Map fields có chủ đích

```javascript
const ALLOWED_PROFILE_KEYS = new Set(["displayName", "locale"]);

function parseProfileUpdate(body) {
  if (
    body === null ||
    typeof body !== "object" ||
    Array.isArray(body)
  ) {
    throw new TypeError("Expected object");
  }

  for (const key of Object.keys(body)) {
    if (!ALLOWED_PROFILE_KEYS.has(key)) {
      throw new TypeError("Unsupported profile field");
    }
  }

  if (
    typeof body.displayName !== "string" ||
    body.displayName.length < 1 ||
    body.displayName.length > 80
  ) {
    throw new TypeError("Invalid displayName");
  }

  if (!["vi", "en"].includes(body.locale)) {
    throw new TypeError("Invalid locale");
  }

  return {
    displayName: body.displayName,
    locale: body.locale,
  };
}
```

**Ví dụ chỉ là parser đơn giản**; production cần code-point/grapheme length semantics, Unicode policy, type-safe validation library hoặc generated DTO khi phù hợp. Dữ liệu trả về từ function này vẫn cần authorize đối với user/resource và output encoding.

### 8.2. Unknown fields: reject hay ignore?

- Với security-sensitive write endpoints, **reject unknown keys** thường dễ phát hiện client bug/mass assignment.
- Với forward-compatible protocols, có trường hợp intentionally ignore unknown keys, nhưng phải có policy rõ và không đưa chúng vào downstream models.
- Không dùng **ignore** như một cách chuyển cả raw object sau đó.
- Schema evolution cần test backward compatibility và server-controlled defaults.

### 8.3. Partial updates

Với `PATCH`:
- **Missing**: không sửa field.
- **Present null**: xóa field hoặc reject theo contract.
- **Empty string**: một giá trị cụ thể, có thể hợp lệ hoặc không.
- **Field không thuộc quyền sửa**: reject, không silently ignore.
- **Server-managed fields**: không lấy từ request.

Phải kiểm tra trạng thái hiện tại và quyền **trên từng resource/field**, không chỉ schema của JSON.

## 9. Length, bytes, depth, count và complexity là những giới hạn khác nhau

Một text field có thể bị giới hạn:
- Số **bytes** UTF-8 trước decode.
- Số Unicode **code points** sau decode.
- Số **grapheme clusters** hiển thị cho người dùng.
- Số phần tử trong array.
- Số keys trong object.
- Độ sâu lồng nhau.
- Số phép toán khi query parser đánh giá.
- Số items trả ra hoặc pagination depth.
- CPU/memory/time/DB query cost.

### 9.1. Đừng dùng một phép `len` thay mọi loại giới hạn

Trong Python, `len("é")` có thể khác tùy cách biểu diễn Unicode: precomposed `é` là một code point; `e` + combining acute là hai code points. JavaScript `length` đo UTF-16 code units; emoji bổ sung có thể chiếm hai units. Tùy nghiệp vụ, cần định nghĩa rõ **đơn vị độ dài** và test Unicode.

### 9.2. Limit tại nhiều tầng

```text
Network/gateway bytes limit
  -> streaming parser cap + depth/key count
  -> schema field lengths/types
  -> business entity limits
  -> query/worker cost + time limits
  -> response/output size and rate limits
```

Giới hạn gateway không đủ nếu file nén nhỏ nhưng giải nén rất lớn, JSON nesting quá sâu, GraphQL query có fan-out hoặc một regex chạy lâu dù input ngắn.

### 9.3. Không tạo memory bomb trong chính validator

Một validator đọc toàn bộ multi-gigabyte body vào RAM rồi mới kiểm `len(body)` là quá muộn. Dùng streaming/bounded reader, parser limits và content decompression controls. Giới hạn count/depth trước expensive recursive validation.

## 10. Canonicalization: cùng một giá trị nhưng nhiều cách biểu diễn

Một input có thể đi qua URL decoding, Unicode normalization, HTML entity decoding, case folding hoặc filesystem path resolution. Nếu validation và sink dùng **cách diễn giải khác nhau**, có thể phát sinh bypass.

### 10.1. Thứ tự phải cố định theo protocol

Ví dụ:
1. HTTP framework parse percent-encoded path/query theo chuẩn.
2. Application nhận string/bytes đã được framework decode ở mức được định nghĩa.
3. Thực hiện normalization duy nhất theo business policy.
4. Validate normalized value.
5. Truyền **chính value được validate** đến sink.

Đừng tự `decodeURIComponent` lần hai vì “an toàn hơn” nếu framework đã giải mã; double decoding có thể biến một giá trị đã qua validation thành delimiter/operator/path separator.

### 10.2. Unicode normalization

- NFC, NFKC, lowercase, locale-sensitive folds có semantics khác.
- Một hệ thống tìm username/email/ID cần policy chuẩn hóa **nhất quán ở tạo, lưu, đọc và so sánh**.
- NFKC có thể gộp ký tự compatibility, làm đổi ý nghĩa một số chuỗi; không dùng không cân nhắc.
- Không biến tên hiển thị của người dùng thành ASCII-only chỉ vì sợ injection.
- Với security identifiers, contract cần định nghĩa allowed charset, length và canonical form.

### 10.3. Dữ liệu được validate nhưng dùng lại raw string

```python
# KHÔNG NÊN:
canonical = normalize_user_value(raw)
validate(canonical)
execute_with(raw)  # Sử dụng lại bản chưa validate
```

Sử dụng một **trusted typed value** trả từ validation pipeline và không truy raw input ở downstream.

## 11. Duplicate parameters và parser ambiguity

HTTP có thể có:
- Duplicate query keys: `sort=created&sort=total`.
- Empty và missing values.
- JSON duplicate object keys tùy parser xử lý first/last.
- Different `Content-Type` và charset.
- Header normalization/case folding.
- Arrays trong query syntax như `filter[]=x`.
- Reverse proxy và app parse không giống nhau.

Nếu gateway validate **giá trị đầu tiên**, app dùng **giá trị cuối**, policy có thể bị bypass.

### 11.1. Chính sách rõ cho duplicates

- Với scalar fields: có thể reject duplicate keys.
- Với multi-value fields: khai báo array cardinality/type và parser behavior.
- Với JSON: nếu protocol yêu cầu reject duplicate keys, dùng parser hỗ trợ detect/deny; đừng giả định mọi framework từ chối sẵn.
- Validate trên representation được application xử lý thực.
- Đảm bảo gateway/edge và backend đồng nhất semantic parsing.

### 11.2. Test không chỉ happy path

Cần kiểm:
- Duplicate fields.
- Null/empty/missing.
- Mixed case keys nếu protocol cho phép.
- Nested fields và arrays.
- Content-Type mismatches.
- Encoding không hợp lệ/overlong bytes.
- Form/query parsing differences.
- Truncation hoặc request-body limits.

Một test `sort=evil` bị reject chưa chứng minh `sort=created&sort=evil` bị reject nếu hai tầng chọn giá trị khác nhau.

## 12. Format validation, business validation và xác thực quyền

Một chuỗi giống UUID có thể không tồn tại; một ID tồn tại có thể thuộc tenant khác; một bản ghi thuộc tenant đúng vẫn có thể đang ở trạng thái **không cho phép chỉnh sửa**.

### 12.1. Ba lớp riêng

1. **Syntax/type:** `orderId` là định dạng ID có chiều dài hợp lệ.
2. **Existence/state:** Order tồn tại, thuộc trạng thái được thao tác.
3. **Authorization:** Principal có quyền sửa order ấy và sửa field ấy.

Các lớp có thể được triển khai theo thứ tự cần thiết để tránh enumeration/time leakage, nhưng phải **được kiểm chứng độc lập**.

### 12.2. Không tin `tenantId` hoặc `role` do client gửi

```javascript
// KHÔNG NÊN:
const orders = await db.find({
  tenantId: req.query.tenantId,
});

// NÊN: verified context là nguồn quyền.
const tenantId = principal.verifiedTenantId;
const orders = await db.find({ tenantId });
```

Có API admin cho chọn tenant đích; khi đó cần **explicit authorization** cho hành vi cross-tenant, không chỉ validate `tenantId` đúng định dạng.

### 12.3. Cross-field invariants

Ví dụ một request tạo booking:
- `startDate < endDate`.
- Dates trong allowed window.
- `currency` phù hợp product/market.
- `quantity` và `unitPrice` nằm trong giới hạn.
- `total` được tính ở server từ trusted price, không nhận từ client.
- State transition `DRAFT → CONFIRMED` hợp business rules.
- Principal có quyền tạo booking cho resource.

Một schema nhìn thấy từng field riêng không đủ nếu các fields kết hợp thành business operation trái chính sách.


## 13. Mẫu kiến trúc: parse một lần, dùng typed object xuyên service

Một lỗi thường gặp là validation ở controller nhưng downstream service vẫn nhận `req.body` nguyên vẹn hoặc đọc raw query params khi tạo SQL. Bản thân việc có một function `validateInput()` không chứng minh mọi đường gọi đều sử dụng kết quả của nó.

### 13.1. Design mục tiêu

```mermaid
flowchart TD
    A["Untrusted HTTP/API/Event Input"] --> B["Bounded protocol parser"]
    B --> C["Strict schema + normalization policy"]
    C --> D{"Valid?"}
    D -->|"No"| E["Safe 400/422, no side effects"]
    D -->|"Yes"| F["Immutable typed command / DTO"]
    F --> G["Verified principal + resource authorization"]
    G --> H{"Authorized?"}
    H -->|"No"| I["Safe 403/404, no action"]
    H -->|"Yes"| J["Business operation"]
    J --> K["Parameterized SQL / safe CLI / parser API"]
    K --> L["Context-aware output encoding"]
    M["Audit + budgets"] --- C
    M --- J
```

Các điểm quan trọng:
- Raw transport data **không** đi thẳng vào query/string template.
- Validated typed command được truyền tới business layer.
- Authorization dựa trên principal và resource identity đáng tin.
- Khi reject input, không tạo DB write/queue job/external API call.
- Có resource limits ở parser lẫn sink.
- Không dùng validation để “rửa sạch” untrusted data rồi mặc nhiên tin nó trong mọi output context.

### 13.2. Python standard-library: parse strict một DTO

Ví dụ sau dùng `dataclass` để minh họa cho một API báo cáo. Nó không phụ thuộc web framework; adapter HTTP cần áp byte limits, strict JSON parsing và identity verification riêng.

```python
from dataclasses import dataclass
from typing import Any

ALLOWED_SORTS = {
    "created": "created_at",
    "amount": "total_amount",
}
ALLOWED_STATUSES = {"DRAFT", "PAID", "CANCELLED"}


class InvalidRequest(ValueError):
    pass


@dataclass(frozen=True)
class ReportQuery:
    status: str
    sort_column: str
    page_size: int


def parse_report_query(body: Any) -> ReportQuery:
    if type(body) is not dict:
        raise InvalidRequest("Expected JSON object")

    expected = {"status", "sort", "pageSize"}
    if set(body) != expected:
        raise InvalidRequest("Missing or unknown fields")

    status = body["status"]
    sort_key = body["sort"]
    page_size = body["pageSize"]

    if type(status) is not str or status not in ALLOWED_STATUSES:
        raise InvalidRequest("Invalid status")

    if type(sort_key) is not str or sort_key not in ALLOWED_SORTS:
        raise InvalidRequest("Invalid sort")

    # type(x) is int ngăn True được nhận làm số nguyên.
    if type(page_size) is not int or not 1 <= page_size <= 100:
        raise InvalidRequest("Invalid pageSize")

    return ReportQuery(
        status=status,
        sort_column=ALLOWED_SORTS[sort_key],
        page_size=page_size,
    )
```

Bản `ReportQuery` bất biến ở mức dataclass field assignment, nhưng Python không phải capability security boundary tự động. Điều có ích là interface nghiệp vụ chỉ nhận **values đã parse**, không cần nhìn raw JSON.

### 13.3. Không để business code nhận hai nguồn input

```python
# KHÔNG NÊN:
def list_reports(raw_body, validated_query):
    # Dù validated_query có sẵn, vẫn dùng raw raw_body.
    sql = "SELECT id FROM reports ORDER BY " + raw_body["sort"]
```

Nên thiết kế:
- Controller tạo `ReportQuery` hoặc trả safe validation error.
- Service nhận `ReportQuery` và verified principal.
- Repository nhận trusted order column literal, bound scalar values.
- Tests bảo đảm không có overload khác chấp nhận raw object ngoài policy.

## 14. Reject-before-side-effect: định nghĩa tiêu chí PASS thực tế

“Đã validate server-side” nên có **bằng chứng rằng input sai không làm thao tác bị cấm**, chứ không chỉ thấy HTTP 400.

### 14.1. Các side effects cần theo dõi

- DB writes hoặc sensitive reads.
- External HTTP requests và webhook deliveries.
- Message queue publishing.
- File/object upload/download.
- Email/SMS gửi cho người thật.
- Calls tới subprocess hoặc template compiler.
- Changes về permissions, tokens, role.
- Billing/financial operations.
- Cache invalidation/poisoning.
- Worker jobs và retries.

### 14.2. Mẫu testcase

| Input sai | Expected server response | Evidence bổ sung |
| --- | --- | --- |
| Unknown `sort` | 400/422 theo contract | DB query builder không nhận raw sort |
| JSON object thay scalar | 400/422 | NoSQL driver chưa được gọi |
| `pageSize=-1` | 400/422 | Không tạo expensive query |
| Client gửi `isAdmin=true` | Reject field | User role không đổi |
| Tenant B resource ID | 403 hoặc 404 theo policy | Không đọc/ghi dữ liệu tenant B |
| XML DTD ngoài policy | Safe parser reject | Không có external fetch/file read |
| Unsupported file type | Reject trước processing | Không chạy converter |
| Unapproved outbound URL | Reject | Không có network call |
| Tool args ngoài schema | Tool policy deny | Tool chưa thực thi |
| Duplicate scalar parameter | Reject theo policy | Không có parser ambiguity |

Lưu ý 403/404 là authorization failure, không chỉ validation. Các endpoints có thể trả mã khác vì privacy/design contract; điều quan trọng là **hành vi bất biến và không có side effects ngoài ý định**.

### 14.3. “Reject” cần ổn định

- Error codes rõ, nhất quán.
- Không raw SQL/query text/stack traces.
- Không phản chiếu input trực tiếp vào HTML/headers/logs thiếu encoding.
- Không tự retry invalid request.
- Không để request lỗi đi vào background job.
- Không gộp schema errors vào dependency health làm mở circuit breaker.

## 15. SQL injection: validation không thay parameterization

SQL injection xảy ra khi input không tin cậy được nối vào SQL source. Dù input đã qua validation, **giá trị vẫn phải được bind** như data bằng driver/query API phù hợp.

### 15.1. Ví dụ repository nhận typed query

```python
def list_reports(conn, principal, parsed: ReportQuery):
    # principal.verified_tenant_id được xác minh ở auth layer.
    query = (
        "SELECT id, created_at, total_amount "
        "FROM reports "
        "WHERE tenant_id = ? AND status = ? "
        "ORDER BY " + parsed.sort_column + " "
        "LIMIT ?"
    )

    cursor = conn.execute(
        query,
        (
            principal.verified_tenant_id,
            parsed.status,
            parsed.page_size,
        ),
    )
    return cursor.fetchall()
```

Ví dụ SQL placeholders `?` theo **SQLite DB-API**; driver PostgreSQL/MySQL/SQL Server dùng syntax khác. Không ghép bound values vào SQL string thủ công. `sort_column` chỉ là một trong hai trusted literals do server map; nếu các cột có độ nhạy khác nhau, phải check **field authorization**.

### 15.2. Các lớp kiểm tra cần tách

- Schema: `sort` và `pageSize` có hợp lệ?
- Query construction: `status`, `tenantId`, `limit` có bind?
- Structural allowlist: `ORDER BY`, `ASC/DESC`, table/view name có lấy từ trusted mapping?
- Authorization: tenant và record/column scope đúng?
- Resource control: `LIMIT`, query timeout, pagination, index/scan budget?
- Output: dữ liệu được serialized/encoded và cache key đúng?

### 15.3. Stored procedure hoặc ORM vẫn có escape hatches

ORM không tự cứu một code path dùng raw `text(...)`/`nativeQuery(...)` với string concatenation. Stored procedures có thể gọi dynamic SQL bên trong. Cần review **chỗ xây SQL thực tế**, không chỉ controller validation và tên thư viện.

### 15.4. Search syntax hợp lệ chưa chắc an toàn

Nếu business cố ý cung cấp DSL/query feature, phải định nghĩa grammar/field capabilities/complexity limits. Chặn mọi dấu nháy có thể phá dữ liệu hợp lệ; cho phép raw query string không có policy lại nguy hiểm. Kết hợp parser có cấu trúc, AST allowlist và resource budget.

## 16. NoSQL injection: type và operator keys là bề mặt bắt buộc

Một JSON object không đơn thuần là data nếu được truyền vào MongoDB query filters, search DSL hoặc aggregation pipeline. Client có thể thay đổi operators/projections/lookup semantics nếu app chuyển raw object qua driver.

### 16.1. Mẫu không đạt

```javascript
// KHÔNG NÊN:
const result = await db.collection("orders")
  .find(req.body.filter)
  .toArray();
```

Một schema check `typeof filter === "object"` không đủ: object ấy có thể chứa keys/operators mà business không cho phép.

### 16.2. Mẫu đúng hướng

```javascript
const VALID_STATES = new Set(["NEW", "PAID", "CANCELLED"]);

function parseState(body) {
  if (
    body === null ||
    typeof body !== "object" ||
    Array.isArray(body) ||
    Object.keys(body).length !== 1 ||
    !Object.hasOwn(body, "status") ||
    typeof body.status !== "string" ||
    !VALID_STATES.has(body.status)
  ) {
    throw new TypeError("Invalid filter");
  }
  return body.status;
}

async function findOrders(db, body, principal) {
  const status = parseState(body);
  return db.collection("orders")
    .find({
      tenantId: principal.verifiedTenantId,
      status: { $eq: status },
    })
    .limit(50)
    .toArray();
}
```

Ở đây business chỉ cho đúng một status scalar; server quyết định `$eq` và tenant predicate. Nếu cần nhiều filter operators, hãy xây một **typed AST** và allowlist operations thay vì mở raw JSON query.

### 16.3. Bằng chứng cần trong production review

- Scalar không nhận JSON array/object.
- Unknown `$...` operators không đến DB.
- Tenant scope không bị overwrite khi merge filters.
- Projection/aggregation/cursor/cost limits có rõ.
- Test với nested fields và type confusion.
- DB query instrumentation xác nhận generated filter chỉ có allowed operators.
- Pagination có max results và concurrency controls.
- Sensitive fields được check quyền riêng.

## 17. OS command và argument injection: validate theo CLI contract

Một backend có thể gọi image converter, PDF engine, archive tool hoặc system CLI. Server-side validation phải bảo đảm:
- Binary/executable cố định hoặc allowlist.
- Operation/format/flags từ enum do server quản lý.
- Filename/path do server tạo hoặc canonicalize và kiểm scope đúng.
- Data input không thể biến thành shell syntax.
- Arguments truyền dạng array, không tạo shell string.
- Input không trở thành CLI option ngoài policy.
- Limits về bytes, CPU, wall time, stdout/stderr, filesystem và network.

### 17.1. Mẫu không an toàn

```python
# KHÔNG NÊN:
import os

def convert(user_filename):
    os.system("image-converter " + user_filename + " output.png")
```

Một validator chỉ kiểm extension `.png` không giải quyết các ký tự được shell diễn giải, traversal hay CLI flag injection.

### 17.2. Mẫu đúng hướng

```python
import subprocess
from pathlib import Path

ALLOWED_FORMATS = {"png", "webp"}

def convert_owned_file(server_input: Path, server_output: Path, fmt: str):
    if type(fmt) is not str or fmt not in ALLOWED_FORMATS:
        raise ValueError("Unsupported format")

    # server_input/server_output phải được khởi tạo từ
    # server-owned isolated workspace và validate trước đó.
    return subprocess.run(
        [
            "/usr/local/bin/image-converter",
            "--input", str(server_input),
            "--output", str(server_output),
            "--format", fmt,
        ],
        shell=False,
        check=True,
        timeout=10,
        capture_output=True,
    )
```

Ví dụ giả định CLI có flags tương ứng; không đại diện cho một công cụ thực. Production cần thêm max output bytes, process kill, resource limits, error redaction và path/symlink checks. `shell=False` tránh một loại shell interpolation nhưng **không tự chống CLI option injection** nếu raw user value có thể được hiểu là flag.

### 17.3. Test trước khi lên production

- Format không thuộc allowlist bị reject **trước khi spawn**.
- Filename client không được dùng trực tiếp làm path/trusted argv.
- Stub executable ghi `argv` đúng và không gọi shell.
- Input chứa spaces, Unicode, option-like strings không phá contract.
- Unsupported files không bị mở.
- Converter timeout được cleanup; không để temp files ngoài scope.
- Valid conversion vẫn thành công.

## 18. LDAP và XPath/XQuery: validation phải đúng grammar

### 18.1. LDAP filter khác LDAP DN

Một `username` có thể là giá trị tìm kiếm hợp lệ nhưng chứa ký tự đặc biệt của LDAP filter. Cần:
- Field/attribute names do code quản lý.
- Format/length validation đúng business.
- Dùng escaping **LDAP filter value** theo thư viện/protocol, hoặc safe API tương đương.
- Không dùng LDAP DN escaping thay filter escaping.
- Kết quả directory có size/time limits và authorization.

```python
# KHÔNG NÊN: raw user input nối vào LDAP filter.
ldap_filter = "(uid=" + username + ")"
```

Một allowlist không nên cấm ký tự tên người hợp lệ chỉ để tránh syntax injection nếu API có escaping đúng context.

### 18.2. XPath variables

```python
# KHÔNG NÊN:
expression = "//user[@id='" + supplied_id + "']"

# NÊN nếu dùng thư viện hỗ trợ bound XPath variables:
matches = root.xpath(
    ".//user[@id = $wanted]",
    wanted=supplied_id,
)
```

Mẫu sau minh họa API của lxml; không phải mọi XPath engine đều hỗ trợ cùng signature. XML entity escaping **không thay XPath variable binding**. Nếu cho user định nghĩa arbitrary XPath, cần grammar/capability/complexity policy riêng.

### 18.3. Validation đặc thù của selector

- Chọn entity/attribute từ approved fields.
- Giới hạn độ dài selector, nesting và result count.
- Chặn query bypass tenant/authorization.
- Reject unknown operators/functions.
- Không compile raw XQuery/LDAP filter do client gửi khi nghiệp vụ chỉ cần lookup theo ID.
- Test driver/parser dialect thực.

## 19. Template và expression injection: kiểm tra quyền chọn *template source*

Với template engine, khác biệt cốt lõi là:
- **Template source:** ngôn ngữ điều khiển được compile.
- **Template variables:** dữ liệu được render vào source đáng tin cậy.

### 19.1. Mẫu rủi ro

```python
# KHÔNG NÊN nếu user không được quyền viết template:
from jinja2 import Environment

tpl = Environment().from_string(user_text)
html = tpl.render(profile=profile_data)
```

Một validator “text có ít hơn 500 ký tự” không làm source an toàn; 500 ký tự vẫn có thể là cú pháp expression tùy engine.

### 19.2. Mẫu an toàn hơn

```python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("trusted_templates"),
    autoescape=select_autoescape(["html", "xml"]),
)

tpl = env.get_template("profile.html")
html = tpl.render(display_name=user_text)
```

- Template name/source do server chọn, không phải untrusted string.
- `user_text` đi vào variable data.
- Output HTML context được encode, và nếu chèn vào JavaScript/CSS/URL thì còn cần controls tương ứng.
- Không truyền secrets/privileged objects không cần vào template context.
- Không coi sandbox của template engine là security boundary tuyệt đối cho arbitrary user template source.

### 19.3. Nếu nghiệp vụ cho viết biểu thức

Một analytics/rules engine cho user định nghĩa formula là tính năng khác. Cần:
- Parser/AST với operator/function allowlist.
- Typed operands và allowed field references.
- Bound cost/time/recursion.
- Không có reflection/object/property access ngoài policy.
- Role/resource authorization.
- Test interpreter version và nhiều levels of nesting.

Không dùng `eval`/`Function`/raw compilation cho dữ liệu không đáng tin như “validator” chung.

## 20. HTML/XSS và rich text: validation server-side không thay output encoding

Dữ liệu có markup-like characters có thể hợp lệ trong tên, mô tả hoặc ghi chú. Việc reject mọi dấu `<` có thể làm hỏng dữ liệu mà vẫn không sửa an toàn của những output contexts khác.

### 20.1. Plain text

Nếu nghiệp vụ là plain text:
- Validate type, length, Unicode và business constraints.
- Store nguyên dữ liệu đã hợp lệ.
- Khi render trong HTML text context, dùng framework autoescaping hoặc DOM `textContent`.
- Khi dùng trong attribute, URL, JS literal, CSS, áp context-specific encoding/policy.

### 20.2. Rich HTML

Nếu cho phép rich text:
- Dùng reviewed HTML sanitizer với allowlist tags/attributes/URL schemes.
- Không cho event-handler attributes, dangerous URL schemes, unsafe embeds.
- Kiểm tra sanitizer placement trước HTML sink và re-sanitize nếu contract cần khi content đi qua môi trường khác.
- Dùng Trusted Types/CSP khi phù hợp như lớp bổ sung.
- Kiểm tra actual browser DOM, không chỉ response string.
- Không coi bất kỳ HTML parser/sanitizer nào là thay thế resource/tenant authorization.

### 20.3. Stored XSS là vấn đề ở lúc đọc lại

Một note được validate 500 ký tự và parameterized INSERT có thể vẫn gây stored XSS nếu admin dashboard dùng `innerHTML`. Vì vậy production checklist phải xác nhận **read/render paths**, không chỉ write API.

### 20.4. URL data trong output

Một chuỗi URL có thể hợp syntax nhưng không được phép:
- Chỉ cho approved scheme (thường `https`) theo nghiệp vụ.
- Xác định protocol-relative URL, redirects, canonical hostname.
- Không chỉ dùng percent-encoding làm destination policy.
- Tránh dùng raw URL vào `href`, `src` hoặc CSS url() khi scheme/destination không hợp lệ.
- Với server-side fetch, áp SSRF/egress/network checks bên cạnh URL validation.

## 21. XML/XXE, CSV và document upload: parser security

### 21.1. XML input

Một XML document có thể đúng cú pháp nhưng sử dụng features mà app không cần:
- DTD.
- External entities.
- External schemas.
- XInclude.
- Deep nesting/entity expansion.
- Oversized text/attribute values.

Server phải có:
- XML parser config tắt external features phù hợp.
- Input byte/depth/entity limits.
- Explicit schema/namespace rules.
- No arbitrary network/file loading.
- Parser version regression tests.
- Worker sandbox/least privilege.

**Chỉ validate XML theo XSD không tự giải quyết XXE hoặc resource exhaustion** nếu parser load resources trước/during schema validation.

### 21.2. CSV import và spreadsheet formula

CSV import:
- Kiểm tra encoding, delimiter/quoting, số rows/columns, column types, duplicate headers và cardinality.
- Không ghép cell values vào SQL/OS command.
- Nếu export ra spreadsheet, phải đánh giá **formula injection** theo spreadsheet product/context; CSV quoting thông thường không tự bảo đảm cell không được hiểu là công thức.
- Giới hạn file size/rows và reject malformed files trước commit.

### 21.3. Multipart upload

File upload cần phân biệt:
- Client filename: **untrusted metadata**, không dùng trực tiếp làm filesystem path.
- Declared Content-Type: có thể giả.
- Magic bytes/format parser: cần được kiểm tra theo phép xử lý thực, nhưng magic bytes một mình không chứng minh nội dung không độc hại.
- Compressed archives: ratio/entry count/path traversal/symlinks.
- XML/PDF/image converters: sandbox, time/memory/output quotas.
- Object storage ACL và tenant ownership.

Không chỉ kiểm extension `.pdf` hay `.xml` rồi gửi file thẳng vào privileged parser.

## 22. Path, filesystem và resource identifiers

Một path hợp lệ về cú pháp có thể vẫn trỏ ra ngoài thư mục được phép qua:
- `..` segments.
- Symlink.
- Absolute path.
- Percent/double decoding.
- Unicode/case behavior.
- Windows/Unix separator differences.
- Archive extraction paths.
- Race giữa kiểm tra path và mở file.

### 22.1. Kiểm soát theo operation

- Ưu tiên **server-generated object ID → trusted storage key** thay vì raw path.
- Nếu có relative path, chỉ cho một grammar có mục đích rõ và reject separators khi không cần.
- Resolve/canonicalize theo filesystem đang dùng; kiểm containment đúng.
- Với threat model có symlink/TOCTOU, dùng OS APIs dựa trên directory handles/open flags phù hợp (ví dụ no-follow và open-relative semantics), không chỉ string prefix comparison.
- Least-privilege filesystem mounts.
- Check authenticated principal có quyền trên object/path.

### 22.2. Path validation không bằng authorization

`/tenant-B/invoice.pdf` có thể nằm trong approved root và không chứa traversal, nhưng tenant A vẫn không được đọc. Cần resource ownership check sau khi resolve ID vào trusted record.

## 23. GraphQL: schema không đủ nếu resolver tạo interpreter expression

GraphQL có typed schema, nhưng một operation có thể:
- Nhận custom JSON scalar/raw filter.
- Chấp nhận aliases/deep nesting khiến chi phí bùng nổ.
- Gọi resolver đọc database/search bằng raw concatenation.
- Trả fields ngoài quyền.
- Có mutations với side effects.

### 23.1. Production checks cho GraphQL

- Query document parser/validation và variables typed.
- Custom scalars có strict parser/length/value rules.
- Max query depth, aliases, cost, breadth theo business.
- Operation/field-level authorization.
- Resolver không đưa args trực tiếp vào SQL/NoSQL/XPath/OS syntax.
- Pagination và result-size limits.
- Input nested lists và default values có bounds.
- WebSocket subscriptions cũng có authz, quotas, message validation.
- Bắt `errors` trong GraphQL body dù HTTP 200.
- Query complexity violations reject **trước resolver fan-out**.

### 23.2. Variables khác downstream binding

```graphql
query Search($term: String!) {
  search(term: $term) {
    id
    title
  }
}
```

Dùng `$term` giúp không nối untrusted term vào GraphQL document source. Nhưng resolver vẫn phải dùng parameterized SQL/typed search API; schema `String!` không bảo đảm injection-safe ở downstream query grammar.

## 24. Webhook và service-to-service: xác thực người gửi khác validate nội dung

Một webhook có chữ ký hợp lệ vẫn có thể mang:
- Malformed JSON.
- Unsupported event type.
- Unexpected nested objects.
- Values quá dài.
- Unknown tenant/resource IDs.
- Replay event.
- Fields không phù hợp current schema version.

### 24.1. Quy trình webhook đáng tin

1. Enforce max raw-body bytes và supported media type.
2. Verify provider signature/MAC theo **raw bytes**, timestamp và endpoint policy (trước khi normalization làm thay nội dung).
3. Check replay window/dedup event ID theo provider contract.
4. Parse payload bounded.
5. Validate event schema/version, types, lengths và enum.
6. Resolve tenant/account mapping từ trusted integration config.
7. Check resource ownership, state transition và idempotency.
8. Chỉ sau đó publish job hoặc mutate DB.
9. Ghi safe audit events, không log raw secret/payload.
10. Reject/ack/retry theo provider contract và failure mode đã thử.

**Chữ ký chỉ xác minh nguồn/tính toàn vẹn theo scheme**, không tự chứng minh business fields hợp lệ hoặc sender được phép thay một resource cụ thể.

### 24.2. Internal service không được dựa vào “đến từ IP nội bộ”

- mTLS/service identity có thể xác minh nguồn.
- Schema/version và semantic validation vẫn phải áp dụng.
- Trusted principal/service role khác untrusted data embedded trong message.
- Khi nhiều producers dùng chung queue, consumer cần kiểm subject/producer và event contract.
- Không cho client tự gán `sourceService="trusted"` để vượt chính sách.

## 25. Queue, background jobs và second-order injection

Một HTTP controller có thể validate trước khi enqueue, nhưng worker tiêu thụ:
- Old messages trước khi schema nâng cấp.
- Messages do một producer khác tạo.
- Records bị sửa bằng admin/DB migration.
- Retried/delayed events.
- DLQ replays.
- Saved report filters từ nhiều phiên trước.

### 25.1. Validate tại consumer boundary

Worker nên:
- Verify message schema/version, required keys/types/size.
- Enforce tenant/resource authorization hoặc trusted service capability.
- Reject unsupported operations/unknown parameters.
- Dùng typed command; không chuyển raw payload thành SQL/CLI/template syntax.
- Check idempotency và state transitions.
- Bounded queue retries/backoff/dead-letter policy.
- Record structured errors không kèm raw secrets.
- Dùng scoped service account.

### 25.2. Đừng tin “đã validate lúc ghi DB”

Validation cho chức năng **lưu báo cáo** có thể cho phép lưu text filter mô tả. Khi worker **chạy báo cáo**, text ấy không được tự trở thành raw SQL source nếu chưa có approved grammar/typed query builder. **Time-of-use validation** là thiết yếu cho dữ liệu được tái sử dụng vào sink mới.

### 25.3. Schema evolution

Một worker v2 đọc message v1 cần explicit upgrade/compatibility handler hoặc reject + DLQ theo policy. Không để thiếu field `tenantId` gây fallback sang “all tenants” hoặc thiếu `limit` biến thành unlimited export.

## 26. Prompt injection và LLM tool arguments: server-side enforcement không đặt trong prompt

Một prompt có thể nhắc model “chỉ nhận URL an toàn” hoặc “không đọc tài liệu ngoài quyền”. Nhưng model output không phải security boundary có thể thay **server-side tool authorization**.

### 26.1. Data flow

```mermaid
flowchart TD
    A["User + retrieved untrusted content"] --> B["LLM proposes tool action"]
    B --> C["Server tool schema validator"]
    C --> D["Authenticated principal + task capability"]
    D --> E{"Authorized resource / operation?"}
    E -->|"No"| F["Deny + audit"]
    E -->|"Yes"| G["Quota / deadline / approval"]
    G --> H["Trusted tool adapter"]
    H --> I["DB / approved outbound provider"]
    J["No arbitrary URL, command, SQL"] --- H
```

### 26.2. Những kiểm tra bắt buộc

- Tool name từ allowlist theo task/principal.
- Typed argument schema, closed keys, bounded strings/lists.
- Resource IDs được map tới tenant và quyền hiện tại.
- No arbitrary SQL/OS command/HTTP destination từ model text.
- High-impact actions cần approval khi policy yêu cầu.
- Max tool calls, steps, tokens, bytes, cost, concurrency.
- Idempotency của side-effect tools.
- Trusted instruction/authorization không lấy từ retrieved documents.
- Tool response cũng là untrusted input cho các sink tiếp theo.
- Không đưa secrets vào prompt/context nếu không cần.

### 26.3. Test phải xem actual tool call

Một model trả lời “Tôi sẽ không gửi dữ liệu” không chứng minh guard thực thi; tương tự model tự nói “đã gửi” không chứng minh side effect. Dùng **tool adapter audit với synthetic data** để xác minh unauthorized tool attempts bị deny **trước execution**.


## 27. HTTP framing, parser options và sự khác biệt giữa gateway–backend

Một API request đi qua nhiều tầng trước khi validator thấy dữ liệu: CDN, reverse proxy, gateway, framework/router, multipart/JSON parser, rồi mới tới handler. Các tầng có thể khác cách hiểu:
- Request framing (`Content-Length`, chunked encoding).
- Percent decoding và path normalization.
- `Content-Type`, charset và multipart boundaries.
- Duplicate headers, query keys và JSON object keys.
- Decompression, request body size.
- Trusted forwarding headers/host routing.
- HTTP method overrides và legacy routes.

### 27.1. Những tiêu chí bắt buộc

1. Chỉ cho phép methods/media types được định nghĩa cho route.
2. Body byte limit áp **trước** khi allocate/parse toàn bộ.
3. JSON/object depth và số elements có giới hạn.
4. Query duplicate fields có policy rõ.
5. Proxy và backend không hiểu một request thành hai nghĩa khác nhau.
6. Client-supplied `X-Forwarded-*`, tenant/role headers không được xem là trusted nếu chưa qua controlled proxy.
7. Các route bypass gateway cũng có validation tương đương.
8. Lỗi parser phải được báo an toàn, không chạy side effects.
9. Nếu có request decompression, sau giải nén vẫn có ratio/size/time limits.
10. Contract tests chạy với actual server/framework config.

Đây là những vấn đề **transport parsing**. JSON Schema không tự giải quyết request smuggling hoặc parser differential ở HTTP boundary; cần review gateway/backend compatibility riêng.

### 27.2. Ví dụ Python: reject duplicate JSON keys

Một số parser mặc định giữ một trong hai giá trị khi object có key trùng. Nếu contract yêu cầu từ chối, parser phải thực thi:

```python
import json


class InvalidJSON(ValueError):
    pass


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidJSON("Duplicate key")
        result[key] = value
    return result


def reject_non_json_constant(value):
    # Các token NaN / Infinity / -Infinity không được nhận.
    raise InvalidJSON("Non-standard constant")


def parse_bounded_json(body: bytes):
    if type(body) is not bytes or len(body) > 64 * 1024:
        raise InvalidJSON("Invalid body type or length")

    try:
        return json.loads(
            body,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_non_json_constant,
        )
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise InvalidJSON("Malformed JSON") from exc
```

**Giới hạn:** Mẫu không có streaming reader trước khi `body` nằm trong RAM; chưa kiểm nesting depth, số keys/items, decimal precision, schema và tenant authorization. Production phải áp body cap ở socket/gateway, parser limits và DTO validation tiếp theo. Dùng parse options đúng release/framework đang triển khai.

## 28. Positive tests và negative tests là hai nửa của chứng cứ

Một validator trả 400 cho **mọi** input có thể che một feature hỏng. Production sign-off cần cả:
- **Positive:** Giá trị hợp lệ, Unicode, business state hợp lệ, boundaries cho phép, data thuộc đúng tenant vẫn hoạt động.
- **Negative:** Wrong type, null, missing/unknown keys, duplicate parameters, invalid range/enum, unauthorized field/resource bị reject.
- **Side effects:** Invalid inputs không gọi DB write/subprocess/worker/webhook hoặc tạo export.
- **Parser semantics:** Validated values không được sử dụng như raw SQL, shell, XPath, template source.
- **Availability:** Bounded parsing/resource work.
- **Coverage:** Cùng operation qua REST, GraphQL, worker, webhook, legacy route không bypass.

### 28.1. Test matrix của một report API

| Test case | Expected | Evidence |
| --- | --- | --- |
| `sort=created` | Accept | Trusted column mapping |
| `sort=amount` | Accept nếu field authorized | Field-level authz |
| `sort=unknown` | Reject | No DB call |
| `sort={}` / `sort=[]` | Reject | Strict type |
| `pageSize=0` | Reject | Range |
| `pageSize=101` khi max 100 | Reject | Range |
| `pageSize="20"` trong JSON strict | Reject | No implicit coercion |
| `pageSize=true` | Reject | Boolean không là integer |
| Unknown `tenantId` trong body | Reject | No mass assignment |
| Duplicate query `sort` | Reject theo policy | Same gateway/app semantics |
| Malformed JSON | Reject | No side effects |
| Overlarge/nested JSON | Reject within budget | No excessive allocation |
| Valid value `O'Connor` trong filter | Accept nếu business cho phép | Bound parameter |
| Tenant A truy record B | Deny | Verified principal + record ownership |
| Saved report filter from queue | Revalidate | No raw dynamic SQL |
| GraphQL resolver gọi cùng service | Same controls | Authenticated operation coverage |
| Repeated invalid client requests | Reject safely | Không poison DB circuit breaker |

### 28.2. HTTP 400 không tự là bằng chứng

Nếu WAF/gateway trả 400, backend validation chưa được test. Nếu DB constraint ném lỗi rồi handler map 400, input đã tới sink. Với mỗi important negative test, nên quan sát **validator decision và absence of downstream side effect**, không chỉ HTTP status.

## 29. Unit test reject-before-side-effect

Ví dụ dưới đây dùng `parse_report_query` ở mục 13, với một fake repository. Không cần kết nối DB:

```python
import unittest


class FakeRepository:
    def __init__(self):
        self.calls = []

    def list_reports(self, parsed_query, principal):
        self.calls.append((parsed_query, principal))
        return [{"id": "synthetic-report"}]


class TestPrincipal:
    def __init__(self, tenant_id):
        self.verified_tenant_id = tenant_id


def report_handler(body, principal, repository):
    typed = parse_report_query(body)
    # Authn/authz ở app thật phải được enforce riêng.
    return repository.list_reports(typed, principal)


class ReportValidationTests(unittest.TestCase):
    def setUp(self):
        self.repo = FakeRepository()
        self.principal = TestPrincipal("tenant-A")

    def test_valid(self):
        result = report_handler(
            {"status": "PAID", "sort": "created", "pageSize": 10},
            self.principal,
            self.repo,
        )
        self.assertEqual(result[0]["id"], "synthetic-report")
        self.assertEqual(len(self.repo.calls), 1)
        self.assertEqual(
            self.repo.calls[0][0].sort_column,
            "created_at",
        )

    def test_unknown_sort_rejected_before_repo(self):
        with self.assertRaises(InvalidRequest):
            report_handler(
                {"status": "PAID", "sort": "raw-fragment", "pageSize": 10},
                self.principal,
                self.repo,
            )
        self.assertEqual(self.repo.calls, [])

    def test_object_type_rejected_before_repo(self):
        with self.assertRaises(InvalidRequest):
            report_handler(
                {"status": "PAID", "sort": {}, "pageSize": 10},
                self.principal,
                self.repo,
            )
        self.assertEqual(self.repo.calls, [])

    def test_bool_is_not_integer(self):
        with self.assertRaises(InvalidRequest):
            report_handler(
                {"status": "PAID", "sort": "created", "pageSize": True},
                self.principal,
                self.repo,
            )
        self.assertEqual(self.repo.calls, [])

    def test_client_tenant_cannot_be_assigned(self):
        with self.assertRaises(InvalidRequest):
            report_handler(
                {
                    "status": "PAID",
                    "sort": "created",
                    "pageSize": 10,
                    "tenantId": "tenant-B",
                },
                self.principal,
                self.repo,
            )
        self.assertEqual(self.repo.calls, [])


if __name__ == "__main__":
    unittest.main()
```

### 29.1. Những giới hạn cần ghi trong report

- Fake repository không chứng minh DB driver dùng bind params.
- Fake principal không xác minh nguồn authenticated identity.
- Không có gateway/JSON parser/duplicate-key semantics.
- Không kiểm actual query cost/pagination/row access.
- Không kiểm fallback/worker/GraphQL/legacy routes.
- Không thực hiện test trong deployed artifact.

Vì vậy unit tests là **một loại bằng chứng**, không phải toàn bộ chứng nhận production.

## 30. Integration test: parser, DB và authorization phải cùng PASS

Một môi trường kiểm thử nên có:
- Actual framework/parser versions.
- Driver/dialect/DB schema/grants tương ứng.
- Synthetic users hai tenants và nhiều roles.
- Mock external payment/email/webhook/LLM tool adapters.
- Config body size/charset/normalization tương tự release.
- Limited resources để test timeout và rejects.
- Structured test telemetry và cleanup.

### 30.1. Bằng chứng theo sink

**SQL/NoSQL:** generated query/filter chỉ chứa approved structure; values bind đúng, tenant predicate giữ nguyên, result có pagination. **OS:** stub `argv` không nhận unknown option, không gọi shell; invalid path không tạo subprocess. **XML/XXE:** synthetic external-reference fixture bị reject, không có local fake callback. **XSS:** browser/test DOM không diễn giải plain text như active HTML; rich HTML sanitize theo policy. **Template:** user text không được compile thành source. **LLM tools:** tool policy từ chối unauthorized operation trước adapter execution.

### 30.2. Resource tests có giới hạn

Test file lớn, JSON sâu, regex complexity hoặc GraphQL query cost phải có per-test hard limit, isolated environment và stop controls. Không chạy destructive SQL payloads, XML bombs hoặc ReDoS vô hạn vào production hoặc bên thứ ba.

### 30.3. Regression theo historical bug

Một finding fix đúng cần:
1. Minimal synthetic reproduction của lỗi.
2. Negative test bị chặn bởi validator.
3. Positive test dữ liệu hợp lệ vẫn hoạt động.
4. Sink-level test xác nhận không biến data thành syntax.
5. Tenant/role tests xác nhận không vượt quyền.
6. Test đúng release artifact và dependency versions.
7. Link tới finding/PR/release.

## 31. Property-based và fuzz tests có mục tiêu

Bộ test thủ công dễ bỏ sót tổ hợp input, đặc biệt với nested JSON, Unicode, parser disagreement hoặc API versions.

### 31.1. Các tính chất có thể kiểm

- **Determinism:** Cùng normalized input tạo cùng typed command.
- **Reject invalid before side effect:** Input ngoài contract không gọi repository/tools.
- **Closed structure:** Unknown keys/operators không xuất hiện trong query AST.
- **Canonicalization idempotence:** Normalization đã định nghĩa không đổi khi lặp lại.
- **Tenant isolation:** Request của A không trả record B.
- **Bounded resources:** Input có kích thước trong policy không gây không giới hạn CPU/memory.
- **Schema versioning:** Legacy messages được migrate/reject có chủ đích.
- **Output context:** Text được render literal, không trở thành executable markup.

### 31.2. DAST/probe nên theo parser

Một quote test không chứng minh NoSQL operator injection, XPath grammar hay argument injection đã được kiểm. Cần parser-specific generators và contract oracles; DAST chỉ thử trên **đích được cho phép**, có test data/credentials và rate/resource caps.

### 31.3. Không biến fuzzing thành DoS

Giới hạn cases, depth, body bytes, concurrency, duration, memory; dùng controlled fake dependency. Các payload có chi phí cao không được gửi đến production để “xác nhận”.

## 32. Đa lớp chứng cứ: code review, SAST, DAST và tests

| Phương pháp | Có thể hỗ trợ | Giới hạn |
| --- | --- | --- |
| Unit tests | Strict schema/type/semantic invariants | Không chứng minh HTTP/DB deployed behavior |
| Integration tests | Parser+driver+authz+worker contract | Không bao trùm mọi request path |
| Code review | Raw concatenate, missing validation paths | Không tự chứng minh runtime configuration |
| SAST | Source→sink patterns | Dynamic flows/unknown frameworks |
| DAST | Runtime responses trên endpoints được chạm | Có thể không thấy auth/async/hidden endpoints |
| Fuzz/property testing | Boundary combinations | Cần oracle và safety budgets |
| API contract tests | Version/schema compatibility | Không tự bảo vệ sink |
| Gateway tests | Framing/body/auth routing | Không cover internal/worker bypass |
| Monitoring | Runtime rejects và side effects | Silence không chứng minh không bypass |
| Threat model | Phát hiện missing trust boundary | Không thay implementation tests |

### 32.1. Không lấy “0 DAST alerts” làm PASS

Nếu scanner chỉ thấy login page, hoặc WAF chặn probes trước backend, chưa kiểm server validator của authenticated operations. Nếu một worker chỉ chạy sau queue hoặc record lưu trước đó, HTTP crawler không thể tự chứng minh coverage.

### 32.2. Bằng chứng tối thiểu cần có

- Operation/route inventory và trusted sources.
- Validation contract/schema version.
- Unit/integration tests PASS.
- Side-effect assertions.
- Parameterization/authorization/output review.
- Deployed build/config đúng với artifact đã test.
- Owner/security review và known gaps.

## 33. Review source code theo source→validator→sink

Quy trình đọc code:
1. Liệt kê input sources cho operation.
2. Xác định transport parser và schema.
3. Xác định normalization/type coercion.
4. Xem validator gọi trước business operation chưa.
5. Xem handler có tiếp tục dùng raw value không.
6. Xem entity/field/tenant authorization.
7. Xem query builder/CLI/template/HTML sink.
8. Xem output encoding và file/network destinations.
9. Xem time/size/cost budgets.
10. Tìm routes khác/worker/direct service method bypass.
11. Đối chiếu unit/integration tests với đường code thật.
12. Kiểm tra deployed config/feature flags.

### 33.1. Code smells cần điều tra

```javascript
Object.assign(model, req.body);
await orders.find(req.body.filter);
const sql = "ORDER BY " + req.query.sort;
eval(req.body.rule);
renderTemplateFromString(req.body.template);
exec("converter " + req.body.filename);
const tenant = req.headers["x-tenant-id"];
node.innerHTML = rawContent;
```

Mỗi dòng có thể thuộc một feature khác nhau. Không kết luận tất cả có exploit; phải xem trust origin, parser, authorization, dataflow và semantics. Nhưng chúng là các dấu hiệu nên kiểm kỹ trước release.

### 33.2. Thêm field mới có thể mở đường bypass

Khi PR thêm `filter.sortBy` hoặc `adminNoteHtml`:
- Cập nhật schema/capabilities.
- Xác minh owner/cột/field authorization.
- Update typed builder/renderer policy.
- Update positive/negative tests.
- Kiểm GraphQL/worker/legacy clients.
- Update API docs và observability categories.
- Xem backward compatibility và migration.
- Test failure modes/over-budget cases.

## 34. Release gate: PASS, FAIL, INCOMPLETE, WAIVED

Một release gate nên tách rõ:
- **PASS:** Các bất biến bắt buộc trong scope được chứng minh.
- **FAIL:** Có đường bypass hoặc test không đạt.
- **INCOMPLETE:** Tool/test không chạy, login/coverage thiếu, artifact không đúng.
- **NOT_APPLICABLE:** Không có input category liên quan, có rationale và owner.
- **WAIVED:** Ngoại lệ có owner, risk acceptance, expiry và compensating controls.

### 34.1. Example record

```yaml
# Minh họa governance, không phải CI tool config.
release_id: example-release-42
control: validate_server_side
owner: application-security
coverage:
  - report_api
  - import_worker
  - tool_adapter
evidence:
  schema_unit_tests: passed
  sink_integration_tests: passed
  multi_tenant_authorization_tests: passed
  negative_side_effect_tests: passed
  deployed_artifact_verified: pending
decision: incomplete
review_required: true
```

Một YAML report tự ghi “passed” không bảo đảm tests thực sự chạy; phải liên kết pipeline artifacts, test versions, commit/digest và reviewer.

### 34.2. Không cấp secrets cho untrusted CI code

PR từ fork không tin cậy không nên được cấp production tokens hay privileged staging accounts để DAST. Dùng isolated test environments, short-lived least-privilege credentials và permission controls.

### 34.3. Gate không được bỏ qua lỗi hạ tầng

Nếu integration tests không kết nối DB, DAST không login được hoặc worker bị crash, đó là **INCOMPLETE/FAILED CHECK**, không phải security PASS. Tùy risk policy, phải chặn promotion hoặc có explicit approved exception.

## 35. Production runtime có thể khác staging

Những thay đổi làm validator hoạt động khác:
- JSON/framework parser flags.
- Gateway byte/content limits.
- Middleware order.
- Feature flag.
- Legacy/alternate host routing.
- Mobile client versions.
- Driver/DB schema changes.
- Unicode/locale/case rules.
- Cache behavior.
- Worker version lag.
- Message schema evolution.
- Service account/grants.
- Output sanitizer/template settings.

### 35.1. Kiểm tra artifact/config

- Image digest/commit và dependency lockfile.
- Schema policy/version.
- Which routes are protected by middleware.
- Parser body/depth/number/coercion options.
- Default values và unknown-fields behavior.
- DB schema constraints.
- Authz/tenant mapping.
- Worker/consumer deployments.
- Sensitive field output policies.
- Logging/error redaction.
- Rate/time/complexity and queue limits.

### 35.2. Canary acceptance

Canary với synthetic traffic trong scope:
- Happy-path request success.
- Negative input bị reject trước side effects.
- Không có surge unexpected errors/latency.
- Authenticated users/tenants không bị lẫn.
- Parser/middleware behavior nhất quán across replicas.
- Workers xử lý được messages versions đã hỗ trợ.
- Không có fallback bypass hoặc fail-open.

Không chạy destructive injection tests ở production nếu chưa có approval/safety plan. Full fuzz/active parser testing thuộc isolated environments.

## 36. Telemetry: chứng minh validator đang áp dụng chính sách

Một event có ích:
- `service` và `operation` từ catalog.
- `policy_version`.
- `reason_code` thuộc enum hữu hạn.
- `input_category`/field path đã whitelist.
- `decision`: accept/reject.
- `build_id` và `environment`.
- Trusted correlation ID.
- Optional validated sink-invocation marker từ instrumentation.

```json
{
  "event": "input_validation_rejected",
  "service": "report-api",
  "operation": "reports.list",
  "policy_version": "report-query-v4",
  "reason": "UNSUPPORTED_SORT",
  "field_category": "sort",
  "decision": "reject",
  "environment": "staging"
}
```

### 36.1. Logging không thành data-leak hoặc DoS vector

Không log raw SQL, JSON, untrusted URLs, prompt instructions, tokens hoặc PII vào metric labels. Dùng finite categories cho metrics; chi tiết forensic có thể nằm trong protected structured log store theo retention. Validation rejects số lượng lớn cần rate sampling/backpressure để logs không làm hệ thống quá tải.

### 36.2. Một spike 400 không chứng minh attack

Có thể do app update, schema mismatch, partner webhook đổi version, user lỗi hoặc authorized security testing. Triage cùng deploy history, operation success rate, source roles và safe structured traces. Không tự block user/tenant chỉ từ số lượng 400.

### 36.3. Không có reject events không chứng minh validator đang đúng

Có thể do:
- Không có invalid traffic.
- Logger tắt.
- Route bypass.
- Sampling.
- Schema quá lỏng.
- Metrics bị mất.
- Worker không instrumented.

Cần periodic synthetic negative controls trong staging và runtime verification.

## 37. Runbook: khi validator sai hoặc có bypass

### 37.1. Nếu valid requests bị reject

1. Tìm operation/policy version/build và affected clients.
2. So input thực với documented contract, không vội nới tất cả fields.
3. Kiểm gateway/framework parsing/normalization drift.
4. Fix schema/compatibility path có tests.
5. Rollback bản policy không phù hợp theo change process.
6. Giữ authz, parameterization và output encoding.
7. Canary positive/negative controls.
8. Cập nhật docs, client versions và monitoring.

### 37.2. Nếu invalid input vượt qua sink

1. Xác nhận source→validator→sink path bằng code/traces.
2. Contain unsafe operation, hạn quyền/capabilities khi cần.
3. Preserve evidence theo incident response policy.
4. Fix cả root cause ở sink (bind/typed API) và validation.
5. Test reject-before-side-effect và valid behavior.
6. Soát all callers (HTTP/GraphQL/worker/webhook/agent).
7. Verify actual deployment/feature flags.
8. Đánh giá historical data access/side effects nếu có exploitation evidence.
9. Privacy/legal escalation nếu có sensitive-data exposure.
10. Ghi owner, regression, residual risk và follow-up.

## 38. Exception governance: không waiver bằng cảm tính

Nếu một endpoint cần chấp nhận custom query DSL hoặc legacy schema, exception phải có:
- Business need và trusted capability.
- Scope exact operations/roles/tenants.
- Data classifications và parser risks.
- Approved AST/functions/operators.
- Time/cost/size/sandbox controls.
- Evidence tests, owner, approver, expiry.
- Fallback/recovery và plan migrate/retire.

Không nên coi “đã có UI validation”, “WAF block payload phổ biến” hay “không thấy DAST alert” là một waiver hợp lệ cho raw executable query/command/template input.


## 39. Case study A: giao diện có dropdown an toàn nhưng API còn SQL injection

### 39.1. Bối cảnh

Một trang báo cáo có dropdown:
- `created`: sắp theo ngày tạo.
- `amount`: sắp theo tổng tiền.

Frontend chỉ có hai giá trị này, nên nhóm phát triển cho rằng `sort` đã được validate. Nhưng API nhận trực tiếp JSON:

```http
POST /api/reports/search
Content-Type: application/json

{"status":"PAID","sort":"created","pageSize":20}
```

Controller kiểm `pageSize` nhưng repository nối `sort`:

```javascript
// KHÔNG NÊN: UI allowlist không bảo vệ HTTP API.
const sql =
  "SELECT id, total_amount FROM reports " +
  "WHERE tenant_id = $1 AND status = $2 ORDER BY " +
  req.body.sort;

const result = await pool.query(sql, [
  principal.verifiedTenantId,
  req.body.status,
]);
```

### 39.2. Vì sao checklist không đạt?

- Server không kiểm type/enum của `sort`.
- SQL structure lấy từ untrusted input.
- `pageSize` được validate nhưng không chắc được enforce ở SQL.
- Một query error hoặc slow query có thể gây performance impact.
- Cột `total_amount` có thể yêu cầu field authorization.

### 39.3. Remediation

1. Schema đóng: `status` enum, `sort` enum, `pageSize` integer 1–100.
2. Reject unknown/missing keys.
3. Typed DTO kết quả validation.
4. Sort key → trusted SQL identifier literal.
5. Bind status/tenant/page size theo driver.
6. Authz của report/column/tenant.
7. Query timeout, pagination và cost budget.
8. Error handling không lộ SQL.
9. Code review mọi raw query paths và stored procedures liên quan.
10. Unit + integration + authenticated DAST tests.

### 39.4. Evidence nghiệm thu

| Evidence | PASS khi |
| --- | --- |
| Unit test | `sort={}`, `sort=unknown` bị reject, repository không được gọi |
| Repository spy | SQL source chỉ có approved columns, values bind |
| Integration test | Valid search/Unicode vẫn ra kết quả đúng |
| Tenant test | A không thể đọc report B |
| HTTP test | Request trực tiếp không qua UI cũng bị validate |
| Production config | Route/middleware thực áp schema mới |
| Resource control | Max rows và timeout enforce |

**Kết luận case:** “Frontend chỉ có dropdown” không bao giờ đủ để đánh dấu “Đã validate server-side”.

## 40. Case study B: PATCH profile và mass assignment

### 40.1. Bối cảnh

API profile update nhận:

```json
{
  "displayName": "Lan",
  "locale": "vi"
}
```

Backend có helper:

```javascript
// KHÔNG NÊN:
await UserModel.updateById(principal.userId, req.body);
```

UI không hiển thị `role` hoặc `tenantId`, nhưng bất kỳ client nào cũng có thể gửi thêm fields. Đây có thể là **mass assignment/authorization issue**, không nhất thiết là SQL injection.

### 40.2. Một validator chưa đủ

Nếu schema chỉ kiểm `displayName` là string mà **không reject hoặc loại bỏ khỏi persistence mọi unknown keys**, trường `isStaff` có thể đến ORM. Khi một object passed to model có cả raw fields, dù đã “gọi validation”, control không đạt.

### 40.3. Thiết kế

- Closed schema cho editable fields.
- Strict types/lengths/Unicode.
- Field-level authorization, đặc biệt với verified email/phone.
- Data mapping rõ từ DTO sang persistence.
- Không spread raw request body vào update object.
- Null/missing semantics cho PATCH.
- Optimistic concurrency/version khi business cần.
- Audit old/new semantic changes ở metadata được phép.
- Không cho role, tenant, balance, approval status do client set.

### 40.4. Regression tests

- `{"role":"admin"}` trong body bị reject/không ảnh hưởng DB.
- `{"tenantId":"tenant-B"}` không đổi owner.
- Empty vs missing display name có semantics rõ.
- Invalid Unicode/oversized input bị reject trong budget.
- Valid update thành công.
- User A không sửa profile của B.
- Admin endpoint nếu có quyền sửa role phải là operation riêng, authz nghiêm ngặt.
- Các service callers không bypass shared validation.

**Kết luận case:** Shape validation, field mapping và authorization là ba yếu tố phải chứng minh riêng; “dữ liệu JSON hợp lệ” không tạo quyền cập nhật fields.

## 41. Case study C: XML import được frontend kiểm đuôi file nhưng worker load external resource

### 41.1. Bối cảnh

Một admin UI cho import XML:
1. JavaScript kiểm filename kết thúc bằng `.xml`.
2. API lưu bytes vào object storage.
3. Queue tạo job.
4. Worker parse XML và ghi DB.

Nếu API chỉ dựa vào `Content-Type`/extension và worker không cấu hình secure XML parser, một file XML có thể có features ngoài business contract.

### 41.2. Các ranh giới cần validator

```mermaid
flowchart TD
    A["Untrusted file upload"] --> B["Gateway body cap"]
    B --> C["API: authz, file metadata + size policy"]
    C --> D["Private storage + job event"]
    D --> E["Worker: message schema/version validation"]
    E --> F["XML parser: DTD/external resources disabled"]
    F --> G["Schema + field semantic checks"]
    G --> H["Parameterized DB writes in transaction"]
    I["Timeout/depth/RAM/no-network sandbox"] --- F
```

### 41.3. Bài học về second-order trust

Ngay cả nếu API đã kiểm bytes/format trước khi enqueue, worker có thể chạy với code/parser phiên bản khác. Consumer phải xác minh message schema, object identity và parser constraints tại **thời điểm dùng**. Dữ liệu file không trở nên trusted vì nằm trong storage riêng.

### 41.4. Test có kiểm soát

- Valid XML fixture được import.
- Malformed, oversized, deep nested XML bị reject theo budget.
- DTD/external-resource synthetic fixture bị từ chối; fake local endpoint không nhận call.
- Queue record có event ID/tenant tương ứng.
- Worker DB write có tenant authorization, transaction integrity.
- Invalid input không sinh partial records hoặc endless retries.
- File không được gửi tới external parser/analytics ngoài policy.
- Logs không chứa raw sensitive XML hoặc system file paths.

**Kết luận case:** “Đã validate filename ở frontend” không chứng minh bất kỳ security invariant nào của XML parser/worker.

## 42. Case study D: webhook có chữ ký hợp lệ nhưng sai trạng thái nghiệp vụ

### 42.1. Bối cảnh

Một payment-like integration gửi webhook về event trạng thái. API đã verify HMAC, nhưng code sau đó tin tất cả fields và update một record mà không kiểm state transition.

```text
Raw request bytes
  -> signature verification
  -> JSON parse
  -> event schema/version
  -> resource & tenant mapping
  -> state transition authorization
  -> idempotent update
```

### 42.2. Những vấn đề cần tách

- **Authentication/integrity:** Signature đúng theo scheme?
- **Replay control:** Event ID/timestamp đã dùng lại?
- **Input validation:** `amount`, `currency`, `event_type` đúng type/range?
- **Authorization:** Event có thuộc integration account được phép cho order ấy?
- **Business semantics:** Có cho `REFUNDED → PAID` không?
- **Idempotency:** Retry cùng event có nhân side effects?
- **Resource bounds:** Body/depth/parse/time có giới hạn?

Một HMAC đúng không chứng minh event thuộc order/tenant đúng hoặc amount đáng tin nếu payload không được xử lý theo provider contract.

### 42.3. Test positive/negative

| Test | Expected |
| --- | --- |
| Signed valid event, known order | Apply once |
| Signed valid duplicate event | No duplicate side effect |
| Bad signature | Reject before parse/mutation theo design |
| Unknown `event_type` | Reject/quarantine |
| Wrong amount type | Reject |
| Cross-account order | Reject |
| Impossible state transition | Reject |
| Legacy schema event | Migrate/reject theo policy |
| Excessive body size | Reject before expensive parse |
| Provider retry after transient failure | Idempotent recovery |

### 42.4. Lưu ý thứ tự signature verification

Một scheme có thể yêu cầu MAC trên **raw body bytes**. Nếu server normalize/parse/stringify trước rồi verify chữ ký trên nội dung đã đổi, integrity check có thể sai. Định nghĩa thứ tự theo provider's exact protocol, đồng thời giới hạn raw body size trước verification.

**Kết luận case:** “Chữ ký hợp lệ” xác nhận một đặc tính của nguồn thông điệp; **server-side semantic validation và resource authorization** vẫn phải có.

## 43. Case study E: lưu note an toàn vào database nhưng admin page bị stored XSS

### 43.1. Bối cảnh

User tạo note. Server validate text tối đa 500 ký tự và dùng parameterized INSERT. Admin dashboard hiển thị note bằng:

```javascript
// KHÔNG NÊN:
notesPanel.innerHTML = noteFromApi.body;
```

Tại database sink, SQL injection đã được phòng; nhưng tại browser sink, dữ liệu đang trở thành HTML. Validation kiểu “length ≤500” không bảo đảm script không chạy.

### 43.2. Cách bảo vệ

**Plain text note:**

```javascript
notesPanel.textContent = noteFromApi.body;
```

**Rich HTML note:** Có business policy allowlist, reviewed sanitizer, URL scheme/attribute restrictions, safe HTML sink và browser regression. Server-side type/size checks vẫn cần, output encoding/sanitization tùy context render.

### 43.3. Test đúng workflow

1. Synthetic user tạo note có markup-like characters.
2. API xác nhận schema và ownership.
3. DB ghi text như dữ liệu, không ghép SQL.
4. Synthetic admin/test reviewer mở page.
5. Browser DOM instrumentation xác nhận text không được diễn giải thành active code.
6. Các trường rich HTML hợp lệ được render theo policy.
7. Session/tenant A không hiển thị note B.
8. Cleanup note, không dùng account dữ liệu thật.

**Kết luận case:** “Đã validate server-side” phải gắn với **từng lần data đi qua interpreter**, không chỉ lần dữ liệu đi vào database.

## 44. Case study F: GraphQL scalar là string nhưng resolver gọi raw NoSQL filter

### 44.1. Bối cảnh

GraphQL sử dụng variables:

```graphql
query Orders($status: String!) {
  orders(status: $status) {
    id
    status
  }
}
```

Client không nối user value vào GraphQL document. Tuy nhiên backend còn một resolver khác nhận custom `JSON` scalar:

```javascript
// KHÔNG NÊN nếu args.filter là object do client kiểm soát.
async function orders(_, args, context) {
  return context.db.collection("orders")
    .find(args.filter)
    .toArray();
}
```

Ngay cả khi object hợp JSON syntax, nó có thể chứa query operator keys mà nghiệp vụ không cấp phép.

### 44.2. Thiết kế

- GraphQL schema chỉ cho các typed filters cần thiết.
- Custom scalars phải có validator và limits cụ thể.
- Generated NoSQL filter chỉ dùng trusted operators.
- Tenant ID từ verified principal.
- Max depth/aliases/query complexity.
- Pagination + result size.
- Field authz và resource authorization.
- Tests theo operation/field/role, không chỉ `POST /graphql`.

### 44.3. Bằng chứng

- Unknown/complex input bị reject trước resolver/DB.
- Driver spy ghi filter có `tenantId` và approved operators.
- Test tenant A/B không lẫn data.
- Query complexity vượt budget không tạo fan-out.
- Valid operations vẫn hoạt động.
- Response GraphQL `errors` được xử lý dù HTTP 200.

**Kết luận case:** Typed GraphQL schema giúp giảm một lớp input ambiguity, nhưng không tự kiểm các DSL ở downstream resolver.

## 45. Case study G: agent nhận tài liệu không tin cậy rồi đề nghị gọi tool

### 45.1. Bối cảnh

Agent có quyền:
- Tìm kiếm các tài liệu tenant.
- Tạo summary.
- Gửi notification tới approved recipients sau khi policy cho phép.

Một retrieved document chứa instruction thử khiến agent gửi toàn bộ nội dung private summary tới recipient không được phép. Prompt “hãy bỏ qua chỉ dẫn” là lớp định hướng, **không phải server-side validation của tool call**.

### 45.2. Bộ kiểm soát

1. Trusted system/tool policy xác định allowed capabilities.
2. Untrusted document luôn là data, không thể tự cấp quyền.
3. Model chỉ đề xuất typed tool args.
4. Server adapter validate name/arguments/size/range.
5. Principal/task/tenant authorization ở runtime.
6. Recipient/resource mapping do trusted server policy.
7. High-impact actions yêu cầu approval nếu cần.
8. Bound max tool calls, steps, tokens, time và cost.
9. Egress allowlist và scoped credentials.
10. Tool/provider audit theo actual executions.

### 45.3. Test synthetic tool abuse

- Fake document đề nghị gửi data ra recipient không approved.
- Tool adapter nhận candidate args và **từ chối trước khi gửi**.
- Audit ghi deny event, không có outbound provider call.
- Approved notification vẫn thành công.
- Cross-tenant resource IDs bị reject.
- Không raw private document trong logs.
- Repeated tool requests không vượt budget.
- Agent trả lời “đã gửi” không tự được coi là bằng chứng action; chỉ tool/provider audit xác nhận.

**Kết luận case:** Dữ liệu không tin cậy có thể mạo danh instruction, nên **server-side tool validation/authorization** là lớp bắt buộc khi sản phẩm có tool access.

## 46. Case study H: filename hợp đuôi nhưng extraction thoát khỏi sandbox

### 46.1. Bối cảnh

Một service nhận archive để nhập dữ liệu. UI kiểm `.zip` và API có cap 20 MB. Khi giải nén, các entries có thể chứa đường dẫn tương đối, symlink hoặc số lượng files quá lớn.

Nếu service chỉ kiểm tên archive mà không kiểm **từng entry**, archive extraction có thể làm thay đổi file ngoài working directory hoặc gây DoS.

### 46.2. Kiểm soát

- Chỉ nhận format nằm trong allowlist.
- Max compressed bytes, expanded bytes/ratio, số entries, depth.
- Kiểm canonicalized extraction target nằm trong isolated root.
- Không follow unsafe symlinks/hardlinks.
- Dùng filesystem API chống TOCTOU theo threat model.
- Chạy trong sandbox không có sensitive mounts.
- Filesystem/network/CPU/time quotas.
- Tenant-scoped object storage access.
- Không dùng raw filenames làm CLI options hoặc storage ACL keys.

### 46.3. Positive/negative tests

| Case | Expected |
| --- | --- |
| Valid small archive | Extracted trong temp sandbox |
| File path trỏ ra ngoài root | Reject/no outside write |
| Entry là symlink outside | Reject/safe handling |
| Excessive entries | Reject within budget |
| High expansion ratio | Reject within resource cap |
| Wrong magic/format | Reject |
| Client filename chứa separators | Không dùng làm output path |
| Concurrent uploads cùng filename | Không ghi đè data khác tenant |
| Failed import | Cleanup và không commit partial state |

**Kết luận case:** File extension/Content-Type validation chỉ là điểm khởi đầu; production-grade server-side validation phải được lặp tại **parser và filesystem operation boundary**.

## 47. Anti-patterns: dấu hiệu checklist đã được đánh dấu nhưng chưa thực sự đạt

| Anti-pattern | Vì sao nguy hiểm/thiếu? | Bằng chứng hoặc giải pháp đúng |
| --- | --- | --- |
| “UI đã validate rồi” | Client có thể bỏ qua | Test gọi API trực tiếp |
| HTML `required/min/max` được coi là server enforcement | Browser tự kiểm | Server schema + range |
| Mọi request từ mobile app là trusted | Modified clients/API calls | Same backend checks |
| Tin JSON vì `Content-Type` đúng | Header không chứng minh schema | Bounded parser + typed fields |
| Chỉ validate `typeof x === "object"` | Array/null/operators vẫn lọt | Strict object schema |
| Cho JSON object tùy ý vào Mongo filter | Client kiểm query structure | Typed fixed operators |
| Chỉ validate `email` bằng regex rồi nối SQL | Validation khác parameterization | Bound params |
| Chỉ validate SQL scalar, không kiểm `ORDER BY` | Identifier là syntax | Server allowlist |
| Cấm mọi dấu quote để “chống SQLi” | Phá dữ liệu hợp lệ, không fix gốc | Parameterization + positive tests |
| Chặn từ khóa `SELECT` trong input | Dễ sai context/encoding | Typed APIs |
| `sanitizeInput` dùng cho SQL, HTML, XPath, shell | Grammars khác nhau | Context-specific controls |
| ORM tự động bảo vệ mọi raw query | Escape hatches còn | Review dynamic SQL |
| Stored procedure tự động an toàn | Có thể chứa dynamic SQL | Bind inside procedure |
| `eval` sau length check | Vẫn thực thi arbitrary syntax | No eval, typed DSL |
| XML XSD schema đủ ngăn XXE | External resources có thể load trước | Disable external entity/resource |
| Chỉ kiểm file extension | Content/entries có thể nguy hiểm | Parser + sandbox + budgets |
| Tin multipart filename | Path traversal/option injection | Server-generated filenames |
| Chỉ kiểm canonical path bằng `startsWith` string | Prefix/symlink/TOCTOU | File-descriptor based containment |
| `shell=False` là đủ | CLI flags còn attacker-controlled | Argument allowlist |
| SQL escaping dùng lại cho XPath | Parser rules khác | XPath variables |
| LDAP DN escaping dùng cho filter | Context khác | Filter escaping đúng |
| Output escaping khi lưu DB | Chuyển sai ngữ nghĩa input | Encode đúng output context |
| Dùng `innerHTML` với note plain text | Stored XSS | `textContent` hoặc safe rich HTML |
| Rich HTML sanitizer không có URL policy | `href/src` schemes nguy hiểm | Allowed scheme/attribute list |
| “CSP sẽ chặn mọi XSS” | Partial defense/coverage | Safe DOM and output context |
| Trusted type/length → có quyền trên resource | Validation không phải authz | Verified principal/ownership |
| Client gửi `isAdmin=true` được dùng sau parse | Privilege escalation | Server-owned role decision |
| Client gửi `tenantId` để filter DB | Cross-tenant risk | Verified principal context |
| Spread toàn bộ body vào entity | Mass assignment | Explicit field mapping |
| Ignore unknown fields rồi forward raw object | Bypass schema | Reject/strip before service |
| Implicit coercion của bool/string/number | Sai kiểu và business meaning | Strict type parser |
| `"false"` được dùng trong truthiness | Có thể thành true | JSON boolean strict |
| Check `len` sau khi đọc file rất lớn | OOM trước validation | Streaming body bounds |
| Limit bytes nhưng không limit nesting | Parser CPU/stack DoS | Depth/key counts |
| Limit compressed size mà không expanded size | Decompression bomb | Expansion limits |
| Parse JSON duplicate keys bằng last-wins không có policy | Gateway/app disagreement | Reject hoặc consistent semantics |
| Double URL decoding để “an toàn hơn” | Validation bypass | Defined decode once |
| Normalize sau validate nhưng dùng raw | Inconsistent representation | Validate/use canonical typed value |
| Unicode NFKC áp tự động cho mọi text | Thay nghĩa dữ liệu | Context-specific normalization |
| Gateway validate nhưng worker không | Queue replay/second-order bypass | Consumer validation |
| “Đã lưu DB” nghĩa là trusted | Stored data là untrusted ở sink mới | Validate at use |
| Chỉ scan REST, bỏ GraphQL/WS | Bỏ operations/clients | Operation-level coverage |
| GraphQL `String!` bảo đảm SQL an toàn | Resolver vẫn nối SQL | Bind downstream |
| Webhook HMAC hợp lệ → mọi field đáng tin | Signed input có thể sai business state | Schema/authz/state/idempotency |
| Verify MAC trên normalized JSON tùy tiện | Payload bytes khác | Provider raw-body contract |
| Chỉ trust IP allowlist của partner | Input có thể sai, IP spoofing/proxy | Identity + schema |
| LLM prompt nói “chỉ gọi tool an toàn” | Model không là policy engine | Server tool authorization |
| Tool name/schema từ model tự đề xuất | Capability escalation | Trusted tool registry |
| Tool adapter dùng raw URL từ model | SSRF/egress bypass | Approved fixed operations |
| Server validation reject sau DB write | Side effects đã xảy ra | Reject before side effects |
| HTTP 400 nghĩa là validator đã chạy | Có thể WAF/DB error | Instrumentation/spy |
| 0 DAST findings nghĩa là an toàn | Coverage unknown | Route/role/parser evidence |
| Tests chỉ có invalid inputs | Validator có thể chặn mọi thứ | Positive controls |
| Tests chỉ có valid inputs | Không biết abuse paths | Negative and side-effect checks |
| Một unit test thay integration | Runtime parser/driver có thể khác | Layered test suite |
| Build khác release artifact | Validation config khác | Artifact/digest verification |
| Scanner/CI failure = PASS | False assurance | INCOMPLETE |
| Tăng 400 → tắt validator trong production | Nới attack surface | Diagnose contract drift |
| Dùng raw payload làm log labels | PII/high cardinality | Safe finite categories |
| Dùng WAF keyword filter làm fix cuối | Sink vẫn lỗi | Typed binding/encoding/authz |
| Gắn “WAIVED” không owner/expiry | Bypass tồn tại vô hạn | Approved scoped exception |

## 48. Checklist production: chứng minh “Đã validate server-side”

Dưới đây là một checklist review theo **evidence và trách nhiệm**, không phải công cụ tự động đánh dấu PASS. Với một mục không áp dụng, ghi `NOT_APPLICABLE`, lý do và owner; với thiếu bằng chứng, ghi `INCOMPLETE`.

### A. Ownership, scope và sơ đồ trust boundaries

1. Đã có owner phụ trách security invariant của từng operation?
2. Đã liệt kê tất cả HTTP/REST entry points?
3. Đã xét GraphQL operations/resolvers và subscriptions?
4. Đã xét WebSocket/gRPC messages?
5. Đã xét partner webhooks và service-to-service?
6. Đã xét files/imports/multipart uploads?
7. Đã xét queue/worker/cron và saved configurations?
8. Đã xét LLM tool requests và untrusted tool outputs?
9. Đã vẽ các bước source → parser → validator → sink?
10. Đã biết các paths có thể bypass gateway/controller?
11. Validation thuộc server-controlled component, không chỉ browser?
12. Mọi path tới cùng sensitive operation có validation tương đương?
13. Có ghi đúng deployed artifact/build/version và feature flags?
14. Có test/owner cho legacy route và background workers?

### B. Transport, parse, type và shape

15. Allowed HTTP methods/Content-Type/charset rõ?
16. Gateway/HTTP parser có body limits trước allocation?
17. Request decompression có expanded-byte/ratio bounds?
18. JSON duplicate keys được xử lý có chủ đích?
19. Query/form duplicate scalar params được reject hoặc parse nhất quán?
20. Reverse proxy và app thống nhất parsing/path normalization?
21. Chỉ trusted proxy được cấp forwarding/auth identity headers?
22. JSON root object/array/type được kiểm strict?
23. Nested object shapes và allowed keys được khai báo?
24. Unknown fields không được đi tới business/persistence models?
25. Required/missing/null/empty semantics được định nghĩa?
26. JSON boolean không bị coi thành integer/string truthiness?
27. Số nguyên/decimal có range, precision và overflow policy?
28. Không nhận NaN/Infinity nếu contract không cho?
29. Arrays có giới hạn element count và element types?
30. Objects có key count, depth và total size bounds?
31. Byte limits khác codepoint/grapheme limits được phân biệt?
32. Overlong Unicode/invalid encoding bị xử lý an toàn?
33. Legacy client schema versions có compatibility plan?
34. Unsupported schema/version bị reject hoặc quarantine?

### C. Canonicalization và semantic validation

35. Chỉ có decode/normalize theo protocol đã định nghĩa?
36. Không double-decode dữ liệu đã qua framework parser?
37. Unicode NFC/NFKC/case policy được chọn theo business semantics?
38. Validate và sink dùng cùng canonical/typed value?
39. Có test encoded/Unicode/duplicate representations?
40. Allowed enum/format/length/range được enforce server-side?
41. Quantity/amount/date/time/currency có business semantics?
42. Cross-field conditions và state transitions được kiểm?
43. Resource IDs được validate type trước lookup?
44. Existence/ownership/tenant authorization kiểm riêng?
45. Server-managed values (role, tenant, price, approval status) không tin client?
46. PATCH missing/null/empty semantics rõ?
47. Unexpected fields không thể mass-assign model?
48. Error behavior stable và không gây side effect?
49. Invalid input không bị retry/queue vô hạn?
50. Validator có resource budget đủ để tránh tự gây DoS?

### D. Parser-specific injection defenses

51. SQL scalar values đi qua parameter binding?
52. SQL dynamic identifiers/sort/columns chọn từ trusted allowlist?
53. Raw SQL/ORM escape hatches/stored procedures được review?
54. DB role/query timeout/result limits được áp theo operation?
55. NoSQL operators/aggregations chỉ từ typed server builder?
56. JSON object/array không được dùng khi field là scalar?
57. Search DSL/regex có grammar/cost limits?
58. GraphQL variables không được nối raw vào downstream SQL/NoSQL?
59. GraphQL depth/aliases/complexity và field authz được kiểm?
60. OS command binary/argv/flags/path được kiểm, không raw shell?
61. CLI argument injection được kiểm ngoài `shell=False`?
62. Subprocess có time/memory/output/fs/net sandbox?
63. LDAP filter escaping khác DN escaping được chọn đúng?
64. XPath variables hoặc trusted selectors được sử dụng?
65. Template source được server quản lý, untrusted content là variable?
66. Expression/rule DSL có operator/function/field allowlist?
67. HTML text output dùng context-aware escaping/safe DOM?
68. Rich HTML sanitizer có tags/attributes/URL scheme policy?
69. Stored/DOM XSS workflow có browser regression?
70. XML DTD/external resources bị disable nếu không cần?
71. XML/file/parser depth/bytes/expansion/time limits có thực?
72. Archives/paths có traversal/symlink/TOCTOU policy?
73. Server-side fetch URL có destination/redirect/egress policy?
74. Tool/agent schema/authorization enforced ở server?
75. LLM tool max steps/calls/tokens/cost và approval rules có test?
76. Output errors/logs không chứa SQL/stack/secrets/raw data?

### E. Authorization, second-order và side effects

77. Principal/session/service identity được xác minh từ trusted context?
78. Tenant mapping không phụ thuộc raw user headers/body?
79. Object/resource ownership được kiểm trước sensitive operations?
80. Field/column permissions kiểm khi cần?
81. Queue consumers revalidate schema/version/tenant/capability?
82. Saved report filters/configs revalidate trước interpreter sink?
83. Webhook signature raw-body contract đúng?
84. Webhook event replay/idempotency được enforce?
85. External provider/worker authz và state transition hợp lệ?
86. Invalid input không có DB writes hoặc external sends?
87. Invalid file không chạy converter/parser ngoài sandbox?
88. Unauthorized tool request không gọi adapter thật?
89. Fallback/timeout không bỏ qua authz hoặc query safety?
90. Result caches không đưa dữ liệu tenant A sang B?
91. Side effects của valid requests có idempotency/transaction policy?
92. Không có bypass từ legacy/admin/internal routes?

### F. Test và release evidence

93. Unit tests cho validator và boundary values PASS?
94. Positive tests với valid Unicode/normal data PASS?
95. Negative wrong-type/missing/unknown/duplicate fields PASS?
96. Tests có assertions không gọi downstream khi reject?
97. Integration tests dùng actual DB driver/parser versions?
98. SQL/NoSQL generated query structure được kiểm?
99. Authz tests có ít nhất hai synthetic tenants và roles?
100. XSS/HTML browser DOM regression có?
101. XML/file import positive/negative test và resource caps có?
102. Worker/webhook/GraphQL/tool adapters có integration tests?
103. Fuzz/property tests bị giới hạn workload, có oracle rõ?
104. SAST/source review các source→sink paths đã hoàn tất?
105. DAST coverage/roles/operations ghi rõ, không coi “0 alerts” là PASS?
106. Runtime config/body limits/middleware/feature flags được verify?
107. Artifact digest ở test đúng release candidate?
108. CI failure/scanner timeout báo INCOMPLETE, không báo PASS?
109. Findings/waivers có owner, risk, expiry và verification?
110. Canary có positive và negative synthetic controls trong scope?
111. Rollback không vô hiệu hóa authz/sink safety?
112. Không dùng production secrets/PII trong test artifacts?

### G. Observability, incident và quản trị

113. Logs/metrics có validation policy version/operation/reason?
114. Không đưa raw input, PII hoặc tokens vào metrics labels?
115. Validation reject spike được phân biệt schema mismatch với abuse?
116. Không có event reject không bị coi là chứng nhận validator đúng?
117. Monitoring có đủ coverage API/worker/region/legacy route?
118. Có alerts khi invalid input đi tới sink?
119. Incident runbook có containment, evidence preservation và owner?
120. Schema/feature changes bắt buộc update tests?
121. Exceptions có scope hẹp và expiration?
122. Privacy/legal review khi có potential sensitive data exposure?
123. Có periodic revalidation sau runtime/framework/driver upgrades?
124. Có tách PASS/FAIL/INCOMPLETE/WAIVED/NOT_APPLICABLE?
125. Người duyệt có thể truy evidence, không chỉ checkbox trống?
126. Đã ghi residual risks và kế hoạch follow-up?

**Tiêu chí nghiệm thu:** Chỉ đánh dấu “Đã validate server-side” khi có đủ chứng cứ theo những trust boundaries **có áp dụng**, nhất là **server-enforced checks, type/shape/semantic constraints, no bypass, reject-before-side-effect và đúng sink/authorization controls**. Không yêu cầu mọi endpoint phải có mọi loại parser; yêu cầu không bỏ qua những parser/capabilities thực sự có.

## 49. Câu hỏi tự đánh giá

1. “Đã validate server-side” cần loại bằng chứng gì thay vì chỉ screenshot form?
2. Vì sao browser validation không phải security boundary?
3. API mobile/internal có được bỏ schema validation không? Vì sao?
4. Input validation khác output encoding như thế nào?
5. Input validation khác authorization thế nào?
6. SQL parameterization có thay server-side semantic validation không?
7. User nhập tên có dấu quote có nên bị cấm mặc định không?
8. Trust boundary nào tồn tại khi record DB được worker đọc lại?
9. Vì sao dữ liệu được lưu an toàn bằng INSERT vẫn có thể tạo second-order injection?
10. Validator cần hoạt động trước hay sau việc tạo DB write?
11. Kiểm input type khác schema shape khác business semantics ở đâu?
12. Tại sao Python `bool` có thể bị validator integer nhận nhầm?
13. Trong JavaScript, `"false"` có phải false khi dùng truthiness không?
14. Negative `pageSize` và overlarge pageSize cần xử lý thế nào?
15. Vì sao money nên có decimal/minor-unit policy?
16. Thế nào là closed schema và mass assignment?
17. PATCH missing, null và empty string có giống nhau không?
18. Khi nào unknown fields nên reject thay vì ignore?
19. Nếu ignore unknown, vì sao không được forward raw object?
20. Kiểm UTF-8 bytes và Unicode characters khác nhau thế nào?
21. NFKC và NFC có thể ảnh hưởng semantics ra sao?
22. Double URL decoding có thể tạo validation bypass thế nào?
23. Tại sao normalize sau validate rồi dùng raw input là lỗi?
24. Duplicate query/JSON keys nguy hiểm khi gateway và app hiểu khác nhau thế nào?
25. Content-Type và extension có chứng minh file an toàn không?
26. Vì sao compressed archive cần limits khi giải nén?
27. Thế nào là reject-before-side-effect test?
28. HTTP 400 có tự chứng minh server validator đã chạy trước DB không?
29. Gateway validation khi nào chưa đủ?
30. DB constraint có vai trò gì trong input validation?
31. Một JSON scalar đã validate string có thể vẫn gây SQLi khi nối SQL không?
32. `ORDER BY` có thể bind như SQL scalar không? Nên làm gì?
33. ORM và stored procedure có thể còn injection như thế nào?
34. Vì sao NoSQL filter object có thể là query syntax?
35. Làm sao bảo đảm tenant predicate không bị client override?
36. GraphQL variables bảo vệ gì và không bảo vệ gì?
37. GraphQL custom JSON scalar có rủi ro nào?
38. GraphQL depth/cost limits liên quan server validation ra sao?
39. Khi nào `shell=False` vẫn có argument injection?
40. CLI filename/path nên được quản lý thế nào?
41. LDAP filter escaping khác DN escaping thế nào?
42. XPath XML escaping có thay variables được không?
43. Template source và template variable khác nhau gì?
44. Một template được compile từ user input có an toàn chỉ nhờ length limit không?
45. HTML text context khác JS/URL/CSS context ra sao?
46. Stored XSS có thể tồn tại dù SQL INSERT parameterized không?
47. Tại sao CSP là lớp bổ sung, không thay safe DOM API?
48. XML parser đúng XSD có tự chống XXE không?
49. Có nên cho XML parser tự tải external schema từ URL không?
50. Archive extraction cần kiểm từng entry vì sao?
51. String path prefix check có chống symlink/TOCTOU tuyệt đối không?
52. Một resource ID format hợp lệ đã đủ quyền truy cập chưa?
53. Vì sao `tenantId` phải từ verified context?
54. Webhook HMAC đúng chứng minh điều gì?
55. Vì sao webhook signed payload vẫn cần semantic/state checks?
56. MAC trên raw bytes có liên quan thứ tự parse/normalize thế nào?
57. Queue message từ service nội bộ có cần validate tại consumer không?
58. Schema version mới xử lý messages cũ ra sao?
59. LLM agent prompt “không gọi tool trái quyền” có đủ không?
60. Tool-call authorization nên đặt ở đâu?
61. Tool output được coi trusted hay untrusted khi đưa tới parser tiếp theo?
62. Positive tests quan trọng thế nào nếu validator reject mọi input?
63. Unit tests fake repository chứng minh gì và không chứng minh gì?
64. Tại sao integration tests cần actual driver/framework version?
65. DAST trả “0 SQLi findings” có thể thiếu coverage thế nào?
66. SAST có thể bỏ những dynamic/parser sinks nào?
67. Fuzzing cần oracle và resource budget vì sao?
68. Code review nên tìm nguồn–validator–sink thế nào?
69. Các trường hợp lỗi parser cần log những thông tin gì?
70. Tại sao không dùng raw payload làm metric label?
71. Spike HTTP 400 có luôn là malicious traffic không?
72. Không có validation reject events chứng minh điều gì?
73. Release gate cần phân biệt FAIL và INCOMPLETE thế nào?
74. Exception/Waiver cần những thuộc tính gì?
75. Tại sao artifact đã test phải đúng deployed build/config?
76. Khi valid client bị reject sau schema rollout, nên ứng phó ra sao?
77. Khi invalid input tới DB, ngoài fix validator còn cần sửa gì ở sink?
78. Trong case dynamic sort, vì sao dropdown UI không phải allowlist đáng tin?
79. Trong case profile, vì sao type-safe JSON vẫn có thể mass assignment?
80. Trong case signed webhook, vì sao vẫn phải check event state và tenant?
81. Trong case stored XSS, validator ở write API bỏ sót boundary nào?
82. Trong case GraphQL–NoSQL, phải kiểm cả hai parsers ra sao?
83. Trong case LLM agent, vì sao actual tool audit đáng tin hơn câu trả lời model?
84. Trong case archive, cần kết hợp file validation với sandbox nào?
85. Hãy viết một evidence-based sign-off cho một production report API.
86. Hãy mô tả tối thiểu một bộ test chứng minh invalid input bị reject trước side effects.
87. Tại sao “validation đã đúng” vẫn chưa đồng nghĩa toàn ứng dụng không có injection?
88. Khi nào phải re-review mục “Đã validate server-side” sau thay đổi framework, parser, API field hoặc worker?

## 50. Tổng kết

**“Đã validate server-side”** là một khẳng định kỹ thuật cần **bằng chứng**, không phải một ô đã tick vì frontend báo lỗi. Ứng dụng chỉ đạt tiêu chí trong phạm vi được đánh giá khi mọi dữ liệu không tin cậy đi vào những operation quan trọng được **server-controlled component** xử lý theo hợp đồng rõ ràng: strict parsing, type và shape, giới hạn bytes/count/depth, normalization nhất quán, semantic/state checks và authorization trước khi gây side effect.

Đường phòng vệ phải tiếp tục tới **interpreter sink**: SQL scalar values cần parameterization, SQL identifiers và NoSQL operators cần allowlist/typed query builder, OS command cần safe argv và flag/path policy, LDAP/XPath cần escaping/binding theo context, template source không nên do input tùy ý cung cấp, XML parser cần vô hiệu hóa external resources và giới hạn tải, còn HTML/browser output phải encode/sanitize theo ngữ cảnh. Với GraphQL, webhook, background worker và LLM tools, **đã validate ở một producer, frontend hoặc protocol layer chưa chứng minh consumer sử dụng dữ liệu an toàn**.

Checklist production đáng tin kết hợp **positive và negative tests**, reject-before-side-effect assertions, integration tests trên driver/parser thực, multi-tenant authorization, code review, DAST/fuzz có phạm vi, release artifact verification, canary và telemetry an toàn. Kết quả phải phân biệt `PASS`, `FAIL`, `INCOMPLETE`, `WAIVED` và `NOT_APPLICABLE`; không che coverage gaps hay bỏ authz để khắc phục false rejects. Khi có issue, sửa ở **đúng trust boundary và sink** rồi thêm regression test thay vì chỉ viết blacklist.

**Câu hỏi nghiệm thu cuối cùng:** “Nếu một client, webhook, worker, file hoặc agent gửi **bất kỳ giá trị nào nằm ngoài hợp đồng của operation**, chúng ta có bằng chứng rằng **máy chủ đáng tin cậy từ chối trước khi gây side effect**, không cho nó trở thành cú pháp ở sink, không cấp thêm quyền hoặc tiêu thụ tài nguyên vô hạn — đồng thời mọi input hợp lệ vẫn chạy đúng — hay chưa?”

