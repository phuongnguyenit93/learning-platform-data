# Cross-service contract: giữ ranh giới dữ liệu và quyền giữa các dịch vụ

## 1. Cross-service contract là gì, vì sao liên quan đến injection?

**Cross-service contract** là tập các cam kết được kiểm chứng giữa **bên gửi** (*producer/client*) và **bên nhận** (*consumer/server*) khi trao đổi yêu cầu, phản hồi hoặc sự kiện. Một hợp đồng tốt không chỉ mô tả tên trường và kiểu dữ liệu, mà còn xác định **ý nghĩa, quyền điều khiển, độ tin cậy, giới hạn, phiên bản, cách giải mã, cách xử lý lỗi và ngữ cảnh sử dụng ở downstream sink**.

Ví dụ một API công khai nhận yêu cầu tạo hóa đơn, rồi chuyển sang một service nội bộ:

```text
Browser → API gateway → Invoice API → Pricing Service → Database
                            └────────→ Notification Worker → HTML email
```

Ngay cả khi gateway đã xác thực người dùng và gọi HTTP tới địa chỉ nội bộ, **dữ liệu do browser cung cấp vẫn có nguồn gốc chưa tin cậy**. Nếu Invoice API chuyển raw `description` cho worker và worker nối nó vào HTML email, lỗi XSS/HTML injection hoặc lỗi hiển thị có thể xảy ra tại **service khác**, không nhất thiết nơi nhận request đầu tiên.

Tương tự, một trường `sortBy` được service A coi là chuỗi vô hại nhưng service B ghép thành `ORDER BY` sẽ phá ranh giới **dữ liệu → SQL syntax**. Một trường `path` truyền sang C worker có thể làm đường dẫn file bị diễn giải khác. Hợp đồng liên service phải **ghi rõ ai sở hữu cấu trúc lệnh/truy vấn/template, ai chỉ cung cấp giá trị**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hợp đồng **vận chuyển**, **schema**, **ngữ nghĩa**, **trust/provenance**, **quyền** và **đầu ra**.
2. Xác định injection risks khi dữ liệu đi qua HTTP/gRPC, message broker, queue, cache, database và batch worker.
3. Thiết kế input/output DTO rõ ràng, reject hoặc xử lý unknown fields theo contract và tránh mass assignment.
4. Quy định chỗ decode, normalize, validate, sanitize và output-encode để tránh **double decode**, **double encoding** hoặc parser mismatch.
5. Phân biệt service authentication với **user/tenant authorization**, ngăn confused deputy.
6. Kiểm thử consumer-driven contracts, versioning, retries, partial failures và những boundary an toàn trước các injection sinks.
7. Quan sát sự cố qua trace/schema versions mà không làm lộ secrets hoặc payload độc hại.

## 2. Sáu lớp của một hợp đồng liên dịch vụ

Một JSON Schema chỉ trả lời được **một phần** câu hỏi. Ví dụ một endpoint nhận:

```json
{
  "orderId": "ord_203",
  "customerNote": "Giao ở quầy lễ tân",
  "deliveryMethod": "STANDARD"
}
```

Một hợp đồng có thể được chia thành sáu lớp:

| Lớp | Phải thống nhất điều gì? | Ví dụ |
| --- | --- | --- |
| **Transport / representation** | HTTP/gRPC/message format, Content-Type, charset, frame size, compression | `application/json; charset=utf-8`, tối đa 32 KiB |
| **Structural schema** | Những field nào, type, nullability, ranges, unknown fields, collection limits | `orderId` là opaque ID; `customerNote` tối đa 500 ký tự |
| **Semantic contract** | Ý nghĩa fields, đơn vị, trạng thái, business invariants | `priceCents` tính theo đơn vị nhỏ của tiền tệ, chỉ Pricing Service xác định |
| **Security / provenance** | Ai được gửi, ai xác thực, dữ liệu từ user hay system, hành động nào được phép | `tenantId` lấy từ principal được xác minh |
| **Sink / interpretation** | Field nào chỉ là data, có được làm SQL identifier/HTML/CLI expression không | `customerNote` luôn là plain text; không phải HTML |
| **Evolution / failure** | Versioning, retries, compatibility, error codes, idempotency, DLQ | `v1` không hỗ trợ field `discountPolicy`; reject nếu không rõ |

**Điểm mấu chốt:** “Field này có type `string`” chưa nói nó có thể được ghép vào **HTML, SQL, shell, LDAP, URL, template hoặc prompt** như cú pháp hay không. Type checking cần song hành với **data-versus-instruction** và **authorization contracts**.

### Ví dụ hợp đồng cho một trường

```text
field: customerNote
type: Unicode plain text, không phải HTML/Markdown/template
source: end user của tenant được xác minh
size: tối đa 500 Unicode code points; request bytes có quota riêng
storage: giữ giá trị logic theo data contract, không lưu HTML entities
output: HTML email dùng escaped text; JSON API dùng JSON serializer
permissions: chỉ owner/order-editor được sửa khi order còn editable
forbidden: dùng làm SQL fragments, shell args không kiểm soát, prompt instruction
```

Đây là phần ngữ nghĩa **mà một schema máy đọc đơn giản không thể suy đầy đủ**.

## 3. Mỗi service boundary là một trust boundary mới

Một anti-pattern phổ biến là “đã validate ở gateway rồi, các service bên trong không cần kiểm tra nữa”. Validation ở gateway có ích, nhưng consumer không được mặc định:

- Không có client khác gọi thẳng tới service nội bộ.
- Các producer khác luôn dùng cùng phiên bản schema/decoder.
- Không có queue message cũ, bản ghi DB cũ hoặc replay.
- Không có trường bị đổi nghĩa từ `text` sang `HTML` hay `SQL fragment`.
- Gateway đã kiểm tra **quyền trên tài nguyên**, không chỉ chữ ký JWT.
- Một service bị xâm nhập không thể phát sự kiện với quyền lớn hơn thực tế.

```mermaid
flowchart TD
    A["Browser/External API: untrusted input"] --> G["Gateway: auth, quota, protocol"]
    G --> S["Service A: schema + business authorization"]
    S --> M["Service B: consumer contract + provenance"]
    S --> Q["Broker / durable queue"]
    Q --> W["Worker: revalidate schema/policy"]
    M --> X{"Sink của Service B"}
    W --> Y{"Sink của worker"}
    X -->|"SQL"| D["Bound values + fixed SQL structure"]
    X -->|"External URL"| U["URL policy + SSRF defenses"]
    Y -->|"HTML"| H["Contextual escaping hoặc HTML sanitizer"]
    Y -->|"CLI/File"| C["argv + filesystem confinement"]
    S -.-> Z["Bên trong mạng ≠ dữ liệu tự đáng tin"]
```

### Phân biệt bảo mật transport với bảo mật dữ liệu

**mTLS**, network policy, service identity hoặc signed messages có thể chứng minh **ai kết nối/ai phát message** ở một tầng. Chúng **không tự chứng minh** rằng người dùng gốc được phép thay `role`, rằng một HTML fragment đã sanitize, hoặc rằng message không chứa string có ý nghĩa nguy hiểm ở một sink khác.

### “Zero trust” trong thực hành

Không nhất thiết mỗi service phải tái kiểm tra **toàn bộ** mọi điều kiện mà service trước đã kiểm tra bằng cùng một DB call. Nhưng mỗi consumer phải có **trust assumptions tường minh, cơ chế xác nhận những assumptions đó và kiểm soát tại sink của chính mình**. Có thể dùng trusted internal claims/token để mang thông tin đã xác minh, miễn nguồn phát, scope, audience, expiry và khả năng giả mạo được kiểm soát.

## 4. Source-to-sink contract: dữ liệu đến từ đâu, dùng ở đâu?

Để review injection, hãy lập bản đồ:

```text
Source → parser/decoder → schema → principal/authorization
      → serialize → transport → deserialize → consumer validation
      → transformation → sink
```

| Source ban đầu | Consumer | Sink sau cùng | Cần kiểm tra |
| --- | --- | --- | --- |
| Form ghi chú đơn hàng | Email Worker | HTML email | Plain text escape tại HTML text sink |
| Query `sort` | Reporting Service | SQL `ORDER BY` | Enum mapping; không ghép raw identifier |
| User-supplied URL | Preview Service | HTTP fetch | Scheme/host/IP/redirect policy; SSRF |
| Upload filename | Media Worker | Filesystem/CLI | Server-owned storage key, path policy, argv |
| User profile | Search Indexer | Search query/DSL | Structured query, tránh raw search expression |
| Customer message | AI Summarizer | LLM prompt | Message role/trust separation, tool authorization |
| CMS-rich text | Web Renderer | DOM `innerHTML` | Sanitizer theo HTML policy trước sink |
| Event từ broker | Accounting Worker | DB mutation | Producer identity, signature/ACL, idempotency, business authorization |

### Dữ liệu có thể an toàn ở một sink nhưng không an toàn ở sink khác

String `"<strong>Lan</strong>"` là dữ liệu text hợp lệ trong JSON response. Nó không được coi là safe HTML chỉ vì JSON đã parse thành công. Nếu Notification Service render nó như **HTML text**, cần contextual escaping; nếu CMS Service cho phép **rich HTML**, cần sanitizer policy trước HTML sink.

**Không cấp nhãn “safe” chung chung.** Nếu cần type-level wrappers, tên phải nêu **context** và nơi cấp quyền tạo value: `PlainText`, `ValidatedOrderId`, `ApprovedExternalUrl`, `SanitizedHtml`. Những wrapper chỉ là guardrail khi runtime validation và sink vẫn enforce đúng.

## 5. Mô hình hợp đồng đầy đủ cho một event

Một event có thể là:

```json
{
  "eventId": "evt_9bf0",
  "eventType": "orders.note-updated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T09:00:00Z",
  "orderId": "ord_203",
  "tenantId": "ten_17",
  "actorId": "usr_42",
  "noteText": "Giao trước 17 giờ"
}
```

**Từng trường có ownership khác nhau**:

| Trường | Ai quyết định? | Consumer có thể tin điều gì? |
| --- | --- | --- |
| `eventId` | Trusted event publisher | Dùng để de-duplicate trong scope publisher/operation |
| `eventType` | Publisher/application code | Chỉ các event types đã đăng ký |
| `schemaVersion` | Publisher contract | Chọn parser/schema phiên bản hỗ trợ |
| `occurredAt` | Trusted publisher clock | Thông tin event time, không mặc định làm bằng chứng freshness duy nhất |
| `orderId` | Business domain service | Resource reference; consumer vẫn cần scope của operation |
| `tenantId` | Domain service dựa trên authorized context | Không lấy nguyên raw body từ client |
| `actorId` | Trusted identity propagation | Là claim cần provenance; không tự là authentication token |
| `noteText` | Người dùng cuối, được publisher validate length/type | **Vẫn là untrusted plain text** khi render HTML |

Một consumer có thể tin rằng **publisher được xác thực đã quyết định tenant/order**, nhưng không vì vậy cho `noteText` trở thành SQL/HTML/template syntax. **Trust provenance không phải universal output encoding**.

### Những thuộc tính vận hành cũng cần có hợp đồng

Event cần giới hạn bytes, số lần retry, tối đa thời gian sống nếu có, thứ tự xử lý trên từng aggregate, idempotency key, retention, quyền đọc DLQ và schema compatibility. Broker có thể deliver **ít nhất một lần**; consumer không được giả định mỗi event chỉ xuất hiện đúng một lần.

## 6. Sự khác nhau giữa “đúng schema” và “được quyền thực hiện”

JSON payload sau có thể đúng type và format:

```json
{
  "orderId": "ord_other_tenant",
  "tenantId": "ten_other",
  "newStatus": "PAID"
}
```

Tuy nhiên, type-checking không chứng minh người gọi được cập nhật order đó, hoặc một actor có thẩm quyền chuyển `newStatus` thành `PAID`.

### Các lớp kiểm tra độc lập

1. **Authentication:** peer/producer là ai?
2. **Request shape validation:** message có đúng format, enum, type, length?
3. **Object authorization:** caller/producer có quyền trên `orderId` và `tenantId` không?
4. **Action/field authorization:** role/workflow có được thay `newStatus` không?
5. **Business invariant:** trạng thái mới có hợp lệ tại thời điểm commit không?
6. **Sink safety:** trường nào được đưa vào SQL/HTML/shell/prompt dưới dạng dữ liệu?

Nếu Notification Service nhận sự kiện `orders.note-updated`, nó **không được tự cho phép sửa `paymentStatus`** chỉ vì message có một field mới cùng type string. Consumer nên sử dụng **event-type-specific handler** và explicit mapping, không gọi generic `updateOrder(event.payload)`.

## 7. Một giao thức an toàn nên ưu tiên data model, không chuyển source code

Hợp đồng không nên cho caller tùy ý gửi một trường kiểu:

```json
{
  "whereSql": "status = 'OPEN'",
  "sortExpression": "created_at DESC",
  "templateBody": "<p>{{ user }}</p>",
  "command": "process --input file"
}
```

Các fields ấy chứa **cú pháp cho interpreter**, nên consumer phải **phân tích/kiểm soát ngôn ngữ thực thi**, hoặc tốt hơn là không nhận chúng.

### Hợp đồng thay thế dựa trên key/enum

```json
{
  "statusFilter": "OPEN",
  "sortKey": "NEWEST",
  "templateId": "ORDER_CONFIRMATION",
  "assetId": "asset_42"
}
```

Consumer map các key hợp lệ tới **query/template/command do code sở hữu**; các giá trị data khác được bind/encode theo sink.

```ts
const SORT_BY = {
  NEWEST: "created_at DESC",
  OLDEST: "created_at ASC",
} as const;

type SortKey = keyof typeof SORT_BY;

function selectOrderBy(validatedKey: SortKey): string {
  return SORT_BY[validatedKey];
}
```

**Lưu ý:** TypeScript `SortKey` không validate JSON ở runtime. Producer/consumer phải kiểm tra key thực tế thuộc danh sách khi deserialize. `SORT_BY` chỉ chứa literal SQL do code quản lý; các SQL values vẫn phải parameterize.

## 8. Quyết định decode, normalize và validate ở đâu?

Một message có thể đi qua:

```text
HTTP bytes → HTTP parser → JSON parser → app DTO
           → JSON serializer → broker → JSON parser → consumer DTO
```

Hợp đồng phải định nghĩa **representation** ở từng ranh giới. Nếu một field `customerNote` là **JSON string đã parse**, consumer không được tùy tiện `decodeURIComponent` hoặc `html.unescape` nó chỉ vì có ký tự `%` hoặc `&amp;`. Các chuỗi này có thể là dữ liệu hợp lệ do người dùng nhập.

### Decode một tầng theo giao thức sở hữu

| Tầng | Được giải mã gì? | Điều không được tự động làm |
| --- | --- | --- |
| HTTP query parser | Percent encoding của URL query theo framework | Decode thêm vòng nữa vì thấy `%25` |
| JSON parser | JSON escapes thành string | HTML-unescape hoặc URL-decode mọi field |
| Protobuf decoder | Wire fields theo message schema | Xem `bytes` là HTML, SQL, CLI source |
| Message broker | Frame/envelope/compression theo contract | Ngầm đổi kiểu field hoặc tenant identity |
| HTML parser ở browser | HTML entities trong HTML source | Dùng raw text đã parse làm HTML source lần nữa |
| URL/HTML sanitizer | Syntax thuộc format theo parser riêng | Biến thành token “trusted mọi context” |

### Decode-after-validation

Ví dụ có hai service không cùng hiểu `resourceKey`:

```text
Service A kiểm tra:    "%252e%252e%252f" là literal không chứa ../
Service B decode thêm: "%2e%2e%2f"
Service C decode tiếp: "../"
```

Nếu service C dùng value cuối làm filesystem path, **một contract về resource key đã bị phá**. Cách sửa là quy định **một canonical representation**, kiểm tra trên value thực sự được dùng và tránh cho client chọn raw path. Không cố biến một blacklist các chuỗi percent-encoding thành policy đầy đủ.

### Unicode canonicalization có tác động identity

Trong identifiers và tên tài khoản, NFC/case folding/compatibility normalization có thể ảnh hưởng uniqueness, route selection, lookup và authorization. Không để producer và consumer dùng chính sách khác nhau cho **cùng identity**. Với tên người, Unicode text thông thường không nên bị ép thành ASCII chỉ để “chống injection”.

### Đầu ra cuối cùng vẫn cần encoding

Sau khi JSON parser và schema đều đúng, `customerNote` vẫn cần HTML escaping tại HTML email, JSON serialization khi trả API, CSV formula policy khi xuất bảng tính hoặc structured logging nếu ghi logs. **Input validation không thay output encoding theo sink**.

## 9. Content-Type, charset và parser selection phải thống nhất

Service A có thể gửi body JSON hợp lệ nhưng `Content-Type` sai, hoặc consumer có fallback tự đoán format. Điều này dễ mở **parser confusion** và làm schema checks bị bỏ qua.

### HTTP contract ví dụ

```http
POST /internal/v2/notes HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <service-token>
Idempotency-Key: evt_9bf0

{"orderId":"ord_203","noteText":"Giao trước 17 giờ"}
```

Đây là request minh họa; `<service-token>` không phải một token thực. Server cần giới hạn bytes **trước khi parse**, kiểm tra media type, charset theo hợp đồng và reject định dạng không hỗ trợ. Không cố deserialize native Java object stream nếu JSON parser báo lỗi.

### Quy tắc thực hành

1. Đặt **media type chính thức**; `application/json` cho JSON, `application/grpc` hoặc content-type tương ứng cho RPC, không đánh đồng.
2. Định nghĩa **character encoding** và error policy; JSON giao tiếp giữa hệ thống hiện đại thường dùng UTF-8.
3. Giới hạn **compressed và decompressed size**, nested depth và số lượng phần tử.
4. Không tự sniff parser bằng “nếu parse JSON thất bại thì thử YAML/pickle/native deserialization”.
5. Với polymorphic formats, chỉ cho phép **message types/subtypes được khai báo**, không nhận tên class tùy ý từ message.
6. Response `Content-Type` phải đúng, tránh browser/intermediate coi JSON thành HTML.

### Parser mismatch giữa gateway và consumer

Gateway có thể validate payload theo một JSON Schema và consumer parse bằng library khác. Những khác biệt cần kiểm chứng: duplicate keys, số lớn/precision, null vs missing, enum coercion, unknown fields, field aliases, depth limits và invalid UTF-8 handling. **Không kết luận an toàn từ test của riêng gateway**.

## 10. OpenAPI, JSON Schema và validation ở hai đầu

Với HTTP APIs, OpenAPI kết hợp JSON Schema có thể mô tả request/response media types, required fields, formats, limits và status responses. Một schema ví dụ:

```yaml
type: object
additionalProperties: false
required:
  - orderId
  - noteText
properties:
  orderId:
    type: string
    pattern: '^ord_[A-Za-z0-9_-]{1,64}$'
  noteText:
    type: string
    minLength: 1
    maxLength: 500
```

**`additionalProperties: false`** giúp consumer reject keys ngoài hợp đồng cho object ở **mức được khai báo**. Với nested objects phải đặt policy tại mỗi nhánh phù hợp; một setting ở top level không tự cấm unknown fields bên trong.

### “Đúng JSON Schema” không tự chống injection

Một `noteText` có type string và length hợp lệ vẫn có thể chứa `<`, `&` hoặc chuỗi trông như SQL. **Đó không tự là lỗi** — text tự do cần được giữ nguyên như dữ liệu. Khi xuất HTML, escape tại render. Khi dùng làm SQL value, bind parameter. Nếu nghiệp vụ cần một identifier hoặc enum, dùng **grammar hẹp** thay vì raw text tự do.

### Ví dụ TypeScript với Zod

```ts
import { z } from "zod";

export const UpdateNoteCommand = z.object({
  orderId: z.string().regex(/^ord_[A-Za-z0-9_-]{1,64}$/),
  noteText: z.string().min(1).max(500),
}).strict();

export type UpdateNoteCommand =
  z.infer<typeof UpdateNoteCommand>;

export function parseUpdateNote(input: unknown): UpdateNoteCommand {
  return UpdateNoteCommand.parse(input);
}
```

Đây là runtime validation theo shape của ví dụ. Consumer phải **gọi `parseUpdateNote` trên raw parsed JSON trước khi dùng** và kiểm tra quyền trên `orderId`. Không dựa vào TypeScript type declarations vì types bị loại bỏ lúc runtime.

### Producer validation và consumer validation

Producer nên validate **để không phát message sai**; consumer nên validate **để không dùng dữ liệu không đúng hợp đồng**. Chúng có thể dùng chung định nghĩa schema/version, nhưng không nên chia sẻ một mutable domain entity rộng với mọi service khiến fields mới bất ngờ trở thành writable.

## 11. Unknown fields và versioning: không có một mặc định phù hợp mọi tình huống

Hợp đồng có hai nhu cầu tưởng mâu thuẫn:

- **Strict write boundary:** không chấp nhận field không được khai báo để chống mass assignment và lộ quyền.
- **Forward compatibility:** một consumer version cũ có thể cần bỏ qua trường mới không nhạy cảm của một event.

Giải pháp là **phân biệt loại message và mức độ tin cậy**, không chọn bỏ qua tất cả hoặc từ chối tất cả một cách mù quáng.

| Message | Policy gợi ý | Lý do |
| --- | --- | --- |
| Command sửa user/role/balance | Strict allowlist, reject unknown privileged keys | Field mới không tự thành quyền ghi |
| Event notification có schema version | Chính sách version-compatible được review | Cho phép consumer cũ bỏ qua metadata bổ sung an toàn |
| Webhook nhận từ bên thứ ba | Validate cấu trúc/type/signature; map các fields dùng thực | Đối tác có thể thêm field, không được map vào entity trực tiếp |
| Administrative operation | Strict schema + function authorization + audit | Quyền cao, cần explicit contract |
| AI/LLM tool output | Strict structured schema + tool authorization | Model không tự có quyền quyết định field đặc quyền |

### “Ignore unknown” không được dùng với generic entity update

Một parser có thể bỏ qua unknown field `newFeatureFlag` mà không sao. Nhưng nếu service sau đó làm `Object.assign(entity, rawBody)` hoặc `repository.save(rawMessage)`, các keys ngoài schema vẫn có thể được ghi. Chỉ dùng **validated DTO** hoặc explicit mapping, không dùng lại raw payload đã được “kiểm tra một lần”.

### Tránh silently coercing

Nếu một consumer mong đợi `quantity: integer` nhưng producer gửi `"10"`, tự chuyển string thành number có thể làm hai service khác nhau về policy, đặc biệt với số lớn, leading zeros, dấu âm và timestamps. Hợp đồng nên quy định **coercion có được phép không**, và test behavior ở tất cả runtimes.

## 12. Null, missing, empty và default là ngữ nghĩa bảo mật

Những JSON objects dưới đây khác nhau:

```json
{}
```

```json
{"noteText":null}
```

```json
{"noteText":""}
```

```json
{"noteText":" "}
```

Đối với cập nhật một phần, **missing** có thể nghĩa là “không thay đổi”, còn `null` là “xóa giá trị” hoặc “không hợp lệ”. Với event, một field missing có thể phải bị reject vì nó là required. Không cho consumer tự bù default làm thay semantics an ninh.

### Sai lệch có thể dẫn tới gì?

- Producer coi `null` là “chưa xác thực”, consumer coi là “bỏ qua kiểm tra”.
- Producer gửi enum mới, consumer fallback thành `ADMIN` hoặc trạng thái quyền rộng.
- Consumer dùng `tenantId ?? defaultTenant` khi tenant ID thiếu, vô tình chạy trong tenant khác.
- Queue retry deserialize một message cũ thiếu `actorId`, consumer tự ghi `actorId="system"`.

**Fail closed với identity và quyền:** thiếu principal/tenant/authorization claim phải từ chối hoặc chuyển xử lý riêng đã được phê duyệt, không tự gán identity đặc quyền.

## 13. Identity propagation và bài toán confused deputy

**Confused deputy** xảy ra khi service có quyền mạnh hơn vô tình thực thi một yêu cầu thay mặt caller không đủ quyền, do không phân biệt **quyền của service** với **quyền của người dùng gốc**.

Ví dụ:

```text
User A → Export API (chỉ được xem tenant A)
Export API → Report Service (service account có quyền đọc nhiều tenants)
Report Service → DB toàn cục
```

Nếu Report Service chỉ thấy “request đến từ Export API đã xác thực” rồi tin `tenantId=B` do caller chọn, nó có thể xuất dữ liệu tenant B.

### Hai lớp quyền cần có

1. **Service-to-service authentication:** Export API có quyền gọi Report Service hay không?
2. **End-user/workload authorization:** User A hoặc workload identity có quyền xem resource/tenant B qua action này hay không?

Một signed internal token có audience `report-service`, expiry ngắn, tenant/action scope và issuer đáng tin có thể giúp chuyển **claims đã được xác minh**. Nhưng token phải được xác thực đúng, không phải một HTTP header tự đặt `X-User-Id: admin`.

### Không tự nhận `actorId` làm sự thật

Nếu event từ queue có `actorId`, consumer phải biết **producer nào được quyền phát event đó** và actor claim được tạo từ đâu. Một producer đã xác thực nhưng được phép phát **user-input text** không được tự tạo event `users.role-promoted` với arbitrary actor.

### Quyền phải có hiệu lực tại thời điểm side effect

Một command có thể được queue nhiều giờ trước. Khi worker thực thi, người dùng đã mất quyền, order đã chuyển tenant hoặc trạng thái đã thay đổi. Tùy nghiệp vụ, worker phải **re-authorize theo state hiện tại** hoặc dùng một **capability được ủy quyền có hạn/giới hạn phạm vi** với expiration/revocation contract rõ. Không tự xem actorId trong event là quyền vĩnh viễn.

## 14. Cross-service command khác domain event

**Command** yêu cầu thực hiện hành động; **event** mô tả điều đã xảy ra. Khi dùng event như một lệnh chung, consumer dễ chấp nhận fields không thuộc quyền và tạo side effects ngoài ý muốn.

| Thuộc tính | Command | Domain event |
| --- | --- | --- |
| Ngữ nghĩa | “Xin thực hiện X” | “X đã xảy ra tại service sở hữu domain” |
| Quyền | Phải xác minh caller/action/resource | Phải xác minh producer và quyền phát biểu sự kiện |
| Idempotency | Tránh chạy cùng lệnh nhiều lần | Tránh áp cùng event nhiều lần |
| Versioning | Thường strict input/operation contract | Có thể event evolution theo consumer compatibility |
| Side effects | Chỉ thực hiện sau preconditions | Phụ thuộc event type và subscriber policy |

### Anti-pattern: event chứa raw entity patch

```json
{
  "eventType": "user.updated",
  "payload": {
    "displayName": "Lan",
    "role": "admin",
    "tenantId": "ten_other"
  }
}
```

Nếu consumer `Object.assign(user, payload)` và ghi DB, nó có thể mở mass assignment. Một hợp đồng tốt hơn là **event type chuyên biệt**, chỉ chứa data event cần thiết; mỗi consumer dùng **explicit mapping**, không “phát lại mọi field” vào persistence model.

### Data owner và authority

Pricing Service nên là **nguồn có thẩm quyền** cho calculated price/discount; Payment Service cho payment outcome sau xác minh provider; Identity Service cho user role/verification; Order Service cho order state transition. Một service khác có thể gửi **yêu cầu** nhưng không thể tự ghi trường do domain owner kiểm soát chỉ vì field có mặt trong JSON.

## 15. Node.js/TypeScript: producer và consumer kiểm tra độc lập

Xét một luồng **Order API** phát command cho **Note Service**. Producer và consumer dùng cùng khái niệm `UpdateNoteCommand`, nhưng consumer không tin rằng mọi message nhận được đã qua chính HTTP controller của producer.

### Producer: xác thực, authorize, build payload tường minh

```ts
import { z } from "zod";

const PublicNoteInput = z.object({
  orderId: z.string().regex(/^ord_[A-Za-z0-9_-]{1,64}$/),
  noteText: z.string().min(1).max(500),
}).strict();

type Principal = { userId: string; tenantId: string };

async function createNoteCommand(
  rawBody: unknown,
  principal: Principal,
  policy: {
    canEditOrder(p: Principal, orderId: string): Promise<boolean>;
  },
) {
  const input = PublicNoteInput.parse(rawBody);
  if (!await policy.canEditOrder(principal, input.orderId)) {
    throw new Error("ORDER_NOT_ALLOWED");
  }

  return {
    orderId: input.orderId,
    noteText: input.noteText,
    tenantId: principal.tenantId,
    actorId: principal.userId,
    schemaVersion: 2 as const,
  };
}
```

Đối tượng gửi đi được **xây tường minh**. `tenantId` và `actorId` không được lấy từ client body. Policy phải kiểm tra principal thuộc tenant và có quyền sửa order ở trạng thái hiện tại. Đây là một đoạn service-layer demo, không tự bao gồm authentication, transaction hoặc message publisher.

### Consumer: kiểm tra message riêng

```ts
import { z } from "zod";

const InternalNoteCommand = z.object({
  schemaVersion: z.literal(2),
  orderId: z.string().regex(/^ord_[A-Za-z0-9_-]{1,64}$/),
  noteText: z.string().min(1).max(500),
  tenantId: z.string().regex(/^ten_[A-Za-z0-9_-]{1,64}$/),
  actorId: z.string().regex(/^usr_[A-Za-z0-9_-]{1,64}$/),
}).strict();

async function handleNoteCommand(
  rawMessage: unknown,
  verifiedPeer: { serviceId: string },
  dependencies: {
    authorizeProducer(id: string, action: string): boolean;
    saveAuthorizedNote(data: {
      orderId: string;
      tenantId: string;
      actorId: string;
      noteText: string;
    }): Promise<void>;
  },
) {
  if (!dependencies.authorizeProducer(
    verifiedPeer.serviceId, "orders.note-update"
  )) {
    throw new Error("PRODUCER_NOT_ALLOWED");
  }

  const cmd = InternalNoteCommand.parse(rawMessage);
  await dependencies.saveAuthorizedNote({
    orderId: cmd.orderId,
    tenantId: cmd.tenantId,
    actorId: cmd.actorId,
    noteText: cmd.noteText,
  });
}
```

**Quan trọng:** `authorizeProducer` kiểm tra khả năng gửi **loại command**, nhưng `saveAuthorizedNote` vẫn phải xác minh `orderId` thuộc `tenantId`, actor được phép thực hiện thao tác (hoặc verified capability còn hiệu lực), workflow preconditions và transactional integrity. Một JWT/peer identity được xác minh không thay domain policy.

### Không truyền `rawBody` tiếp sau khi validate

```ts
// Không an toàn nếu body có field vượt schema:
// await noteService.send({ ...req.body, tenantId: principal.tenantId });

// Dùng object được tạo từ validated values/claims.
const cmd = await createNoteCommand(
  req.body, principal, accessPolicy
);
await noteService.send(cmd);
```

Nếu `req.body` có `isApproved`, `role`, `sqlFragment` hoặc `markup`, chúng không được tự trở thành data fields của command.

## 16. Service-to-service HTTP client: đúng bytes, media type và deadline

Một client nội bộ không nên là wrapper chung chấp nhận mọi HTTP method/path/JSON body do user gửi. Nó nên cung cấp **domain operation** rõ:

```ts
async function sendUpdateNote(
  baseUrl: string,
  token: string,
  command: UpdateNoteCommand,
  signal: AbortSignal,
) {
  const body = UpdateNoteCommand.parse(command);

  const response = await fetch(
    new URL("/internal/v2/order-notes", baseUrl),
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": "Bearer " + token,
      },
      body: JSON.stringify(body),
      signal,
      redirect: "error",
    },
  );

  if (response.status !== 202) {
    throw new Error("DOWNSTREAM_REJECTED_COMMAND");
  }
}
```

`baseUrl` phải là **service endpoint do cấu hình đáng tin quyết định**, không chọn theo raw `req.query.url`. Token phải do credential provider cấp với audience/scope phù hợp; không truyền token của caller sang mọi service một cách tùy tiện. `signal` được cấp theo deadline từ caller; retries chỉ áp cho lỗi có thể retry và nếu command có idempotency semantics.

### Vì sao HTTP status không phải security proof?

`202 Accepted` có thể chỉ nghĩa là consumer đã đưa message vào queue; nó chưa chứng minh thay đổi DB hoàn thành. Một API muốn đồng bộ hóa workflow phải có **acknowledgment semantics**, correlation ID và trạng thái cuối, không suy “đã thanh toán” từ `202`.

### Không chuyển HTTP error của downstream nguyên xi ra client

Downstream response có thể mang stack trace, nội bộ URL, SQL text, headers hoặc PII. Gateway/API nên map lỗi thành **public error codes ổn định**, log correlation metadata riêng. Không để một trường `message` từ downstream trở thành raw HTML trên frontend.

## 17. Python/Pydantic: validator nhận dữ liệu liên service, không tin raw dict

Ví dụ dùng Pydantic v2 với strict field policy:

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class OrderNoteEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    event_type: Literal["orders.note-updated"]
    schema_version: Literal[2]
    order_id: str = Field(pattern=r"^ord_[A-Za-z0-9_-]{1,64}$")
    tenant_id: str = Field(pattern=r"^ten_[A-Za-z0-9_-]{1,64}$")
    note_text: str = Field(min_length=1, max_length=500)

def parse_event(raw: object) -> OrderNoteEvent:
    return OrderNoteEvent.model_validate(raw)
```

Schema này chặn unknown fields và kiểm tra shape; nó **chưa** kiểm chứng producer identity hay quyền của tenant/order. Trong một service thật:

```python
def consume_note_event(raw, authenticated_producer, repo):
    if authenticated_producer not in {"order-service"}:
        raise PermissionError("PRODUCER_NOT_ALLOWED")

    event = parse_event(raw)
    # Repo kiểm tra dữ liệu nghiệp vụ và authority của sự kiện.
    order = repo.get_order_for_tenant(event.order_id, event.tenant_id)
    if order is None:
        raise PermissionError("ORDER_NOT_ALLOWED")

    # Output qua email service phải là plain text, không raw HTML source.
    return {
        "order_id": event.order_id,
        "note_plain_text": event.note_text,
    }
```

`repo` và producer authentication là dependencies giả định, phải được triển khai/kiểm thử. `authenticated_producer` là identity **được xác minh bởi transport/message security layer**, không phải raw field `producerName` trong event.

### Khi cần tương thích nhiều event versions

Không nên viết một DTO với mọi field `Optional` rồi dùng chung cho mọi version và lặng lẽ default các fields nhạy cảm. Tốt hơn: có **version-specific parser/mapping** và kiểm thử từng đường nâng cấp:

```text
v1 event → parse V1 → migrate sang internal canonical command
v2 event → parse V2 → migrate sang cùng internal canonical command
unknown version → reject/quarantine; không tự thử parser khác
```

Với sự kiện nghiệp vụ quan trọng, hãy ghi rõ **thời hạn hỗ trợ v1**, khả năng replay cũ và policy tính quyền tại thời điểm xử lý.

## 18. Java/Spring: request DTO, validated service command và persistence

Một Spring service nhận JSON nên tránh bind trực tiếp vào JPA entity:

```java
// Anti-pattern: gửi toàn entity đến downstream service.
// @RequestBody UserEntity entity → repository.save(entity)
```

Định nghĩa DTO theo operation:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateNoteRequest(
    @NotBlank String orderId,
    @NotBlank @Size(max = 500) String noteText
) {}
```

```java
import jakarta.validation.Valid;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
public final class NoteController {
    private final NoteService service;

    public NoteController(NoteService service) {
        this.service = service;
    }

    @PostMapping("/api/v2/order-notes")
    public void update(
            @Valid @RequestBody UpdateNoteRequest request,
            @AuthenticationPrincipal AppPrincipal principal) {
        service.updateAuthorizedNote(
            principal, request.orderId(), request.noteText()
        );
    }
}
```

`AppPrincipal` và `NoteService` là lớp ứng dụng; ví dụ đã import annotation `@AuthenticationPrincipal` của Spring Security. `@Valid` áp các Bean Validation constraints của DTO, nhưng không tự xác minh **order ownership, tenant và business state**.

### Tại sao Jackson config cũng là hợp đồng?

Jackson có thể bỏ qua hoặc từ chối unknown properties tùy cấu hình/annotations. Nếu consumer yêu cầu strict write schema, cấu hình/kiểm thử `FAIL_ON_UNKNOWN_PROPERTIES` hoặc validated mapping phù hợp. Tránh bật polymorphic default typing cho JSON từ nguồn ngoài và không cho raw `@class`/`@type` chọn arbitrary Java classes.

### Tách DTO khỏi domain update

```java
// Pseudocode trong service sau khi đã kiểm tra auth & order policy:
Order order = orderRepo.findForTenant(
    principal.tenantId(), request.orderId()
);
if (order == null || !policy.canEdit(principal, order)) {
    throw new ForbiddenException();
}
order.updateCustomerNote(request.noteText());
// Không copy request fields vào toàn JPA entity.
```

Lỗi mass assignment có thể xảy ra dù SQL đã parameterized. **Các field server-owned như `tenantId`, `role`, `paidAt` phải được quyết định bởi service có thẩm quyền**.

## 19. Protobuf/gRPC: schema rõ không đồng nghĩa quyền rõ

Protocol Buffers và gRPC có schema mạnh hơn nhiều JSON APIs ở mức **field types/wire format**, nhưng vẫn có rủi ro khi consumer dùng fields làm SQL/source code hoặc tin arbitrary tenant IDs.

```proto
syntax = "proto3";
package example.orders.v2;

message UpdateNoteRequest {
  string order_id = 1;
  string note_text = 2;
}

message UpdateNoteResponse {
  string event_id = 1;
}

service OrderNotes {
  rpc UpdateNote(UpdateNoteRequest) returns (UpdateNoteResponse);
}
```

**Những điều proto schema không nói hết:**

- `order_id` phải thuộc tenant nào, caller có quyền sửa hay không.
- `note_text` là plain text hay sanitized HTML.
- Trường string nào có maximum length và Unicode normalization policy.
- Có cho đổi trạng thái order khi đã đóng hay không.
- Service có thể gọi DB/file/HTTP endpoint nào với quyền của mình.

### Unknown fields và evolution

Protobuf thường thiết kế forward/backward evolution dựa vào field numbers và tương thích wire types. Nhưng unknown fields có thể bị giữ lại/bỏ qua/phát lại tùy API/language/runtime. **Không dùng việc “parser không báo lỗi” như chứng cứ field không thể gây side effect** nếu code copy toàn message/any payload sang domain object.

### `Any` và dynamic type selection

`google.protobuf.Any` hoặc cơ chế dynamic dispatch có thể là công cụ hợp lệ, nhưng một consumer không nên cho arbitrary type URL chọn class/handler có quyền rộng. Định nghĩa allowlist message types và mapping theo operation; tránh biến type names thành code loading hoặc unrestricted parser selection.

### gRPC authn/authz vẫn cần tách

mTLS có thể nhận diện workload; metadata/delegated user identity và resource-level authorization vẫn cần xác minh ở service. gRPC method name là action surface, không được gọi bất kỳ method đặc quyền nào chỉ vì peer là một service nội bộ.

## 20. Webhook và chữ ký: verify trên bytes nào?

Webhooks thường dùng MAC/chữ ký số để bảo đảm payload đến từ publisher có bí mật/khóa hợp lệ. **Một lỗi thứ tự parse** có thể khiến producer ký bytes A còn consumer verify trên bytes B đã được re-serialize:

```text
Raw HTTP request bytes ──> verify MAC/signature theo provider contract
                       └─> decode JSON → validate event schema → authorize action
```

Nhiều webhook protocols yêu cầu xác minh signature trên **raw request body đúng byte sequence** và metadata được định nghĩa bởi provider. Nếu consumer parse JSON rồi `JSON.stringify` lại trước khi verify, whitespace, key ordering, Unicode escaping hoặc number representation có thể thay đổi bytes.

### Ví dụ Node.js: HMAC sau khi lấy raw body

```js
import { createHmac, timingSafeEqual } from "node:crypto";

function verifySignature(rawBody, receivedHex, secret) {
  if (!Buffer.isBuffer(rawBody) ||
      typeof receivedHex !== "string" ||
      !/^[0-9a-f]{64}$/i.test(receivedHex)) {
    return false;
  }

  const expected = createHmac("sha256", secret)
    .update(rawBody)
    .digest();
  const received = Buffer.from(receivedHex, "hex");
  return received.length === expected.length &&
    timingSafeEqual(received, expected);
}
```

**Đây là minh họa thuật toán, không phải verifier hoàn chỉnh cho một provider cụ thể.** Mỗi provider có canonical string riêng, timestamp/event ID, scheme version và headers. Production phải kiểm tra freshness/replay window, key rotation, endpoint identity, compressed body semantics và đúng signing contract. Không in raw secret hoặc raw webhook body vào logs.

### Sau verify vẫn phải kiểm tra quyền/ngữ nghĩa

Một webhook đã ký đúng có thể chứa field không liên quan, sai event type hoặc một reference tới order không thuộc account mà bạn quản lý. Chỉ dispatch **event types được cho phép**, map fields cụ thể, kiểm tra object mapping và idempotency. Signature chứng minh publisher/authenticity, không biến arbitrary string thành SQL/HTML-safe.

## 21. Khi có nhiều parser: duplicate keys, số lớn và path aliases

Hai services có thể dùng khác JSON parsers. Một bên đọc:

```json
{"role":"member","role":"admin"}
```

Theo JSON interoperability guidance, member names **nên duy nhất**; behavior với duplicates không đồng nhất giữa parsers. Một service có thể thấy `member`, service khác thấy `admin`. **Không dùng JSON với duplicate security-sensitive keys làm input hợp lệ**; khi cần, bật parser-level duplicate detection và test đúng libraries đang triển khai.

### Các khác biệt cần test

| Khác biệt | Rủi ro |
| --- | --- |
| Duplicate object keys | Validator và consumer chọn giá trị khác nhau |
| Integer precision giữa JS/Java/Python | ID/money/sequence bị làm tròn hoặc đổi nghĩa |
| Boolean/string coercion | `"false"` trở thành truthy trong code JS |
| Null/missing/default | Unknown tenant fallback thành system tenant |
| Enum casing/aliases | Một consumer chấp nhận action mà producer từ chối |
| Unicode normalization/case | Authn lookup và resource lookup dùng identity khác |
| URL/path decoding | Producer kiểm tra path nhưng consumer dùng path đã đổi |
| Timestamp/date parser | Expiry/replay handling khác múi giờ hoặc precision |
| Compressed payload limits | Đọc object lớn trước khi enforce quota |

### Không dùng JS Number cho IDs có thể vượt safe integer range

Nếu một giao thức đưa identifier hoặc integer 64-bit qua JSON, hai bên phải thống nhất cách biểu diễn. Một cách là **opaque string ID** hoặc decimal string có grammar hẹp; không tự ép số lớn vào JavaScript Number rồi dùng làm resource ID.

### “Validate trước, decode sau” là sai ranh giới

Nếu A validate một raw representation nhưng B decode/unescape thêm trước khi sử dụng, hai bên không còn kiểm tra cùng dữ liệu. Chọn canonicalization/encoding contract, test end-to-end trên **value thật ở sink** và tránh repeated decoding do convenience helpers.

## 22. SQL/NoSQL contract: values là dữ liệu, query structure do code sở hữu

Một service báo cáo có thể nhận `filterText`, `sortKey` và `tenantId`. Hợp đồng phải phân biệt **query values** với **SQL structure**:

```json
{
  "status": "OPEN",
  "sortKey": "NEWEST",
  "pageSize": 20
}
```

### Ví dụ Node.js với PostgreSQL

```js
const SORT = Object.freeze({
  NEWEST: "created_at DESC",
  OLDEST: "created_at ASC",
});

async function listOrders(db, principal, command) {
  if (!["OPEN", "CLOSED"].includes(command.status) ||
      !Object.hasOwn(SORT, command.sortKey) ||
      !Number.isInteger(command.pageSize) ||
      command.pageSize < 1 || command.pageSize > 100) {
    throw new Error("INVALID_QUERY_CONTRACT");
  }

  const orderBy = SORT[command.sortKey];
  const sql =
    "SELECT id, status FROM orders " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + orderBy + " LIMIT $3";
  return db.query(sql, [
    principal.tenantId,
    command.status,
    command.pageSize,
  ]);
}
```

**Chú ý:** `principal.tenantId` phải là tenant đã được xác minh. `orderBy` là **literal nằm trong allowlist do code định nghĩa**, không phải value lấy từ JSON. `status`, `pageSize` và tenant ID được bind. Với dynamic columns/tables, cần mapping/identifier quoting theo thư viện DB, không coi `$1` là tên cột.

### NoSQL operator injection

```js
// Anti-pattern: user có thể quyết định query operator/structure.
// await collection.find(rawMessage.filters).toArray();

// Cấu trúc được ứng dụng chọn; chỉ bind field values đã validate.
const docs = await collection
  .find({ tenantId: principal.tenantId, status: command.status })
  .limit(command.pageSize)
  .toArray();
```

Nếu API nhận arbitrary `$ne`, `$where`, regex expression hoặc field path từ producer, đây là **query structure control** cần policy riêng; HTML escaping không giải quyết NoSQL injection.

### Service account và blast radius

Prepared statements là phòng vệ chính cho value-based SQL injection, nhưng service DB account vẫn phải có **least privilege**: không dùng migration/superuser credentials cho runtime. Một lỗi query ở service nội bộ có thể có tác động lớn hơn nếu service đó có quyền toàn bộ database/tenant. RLS và tenant scoping có ích, nhưng không thay authorization ở ứng dụng.

## 23. HTML/DOM contract: plain text không được âm thầm thành markup

Ví dụ Notification Service nhận `noteText` và xây HTML email:

```js
// Sai: noteText được giữ là dữ liệu người dùng, không phải HTML source.
const html = "<p>" + noteText + "</p>";
```

Mặc dù event đến từ Order Service có authentication và schema hợp lệ, `noteText` vẫn chưa được HTML-encode cho email HTML sink.

### Xây HTML email bằng template autoescape

Nếu sử dụng một template engine:

```jinja2
<p>Ghi chú của khách hàng:</p>
<div>{{ note_text }}</div>
```

Trong cấu hình autoescaping phù hợp, template engine giữ `note_text` như HTML text. Không cho người gửi message chọn template source hay cú pháp `|safe`. Nếu email muốn render rich HTML, phải dùng sanitizer có policy tags/attributes/URLs riêng; một field plain text không được ngầm đổi thành HTML qua deployment mới.

### Contract gợi ý

```text
field: noteText
contentKind: plain-text
sanitizeAtProducer: not needed for HTML syntax; validate length/type
transport: UTF-8 JSON string, not HTML entities
HTML rendering: HTML text escape at notification service
DOM rendering: textContent / framework text binding
log: structured logger with redaction/control-character policy
```

Không dùng một field `isSafe=true` do producer tự điền để tắt escaping. Nếu có một loại `SanitizedHtml`, consumer phải biết **sanitizer policy, nguồn, version, context và tính toàn vẹn**; không đưa một sanitized HTML fragment vào JavaScript code hoặc CSS và gọi nó “an toàn”.

### Dữ liệu đổi sink trong tương lai

Một note ban đầu chỉ đi vào JSON API có thể được thêm vào email, PDF, CSV và trang quản trị trong các release sau. Contract phải nêu **content kind** là plain text, để mỗi consumer mới tự bảo vệ theo sink; đừng encode HTML sẵn trong event khiến consumers khác phải decode ngược.

## 24. URL/SSRF contract: service nội bộ không được fetch bất kỳ URL nào

Giả sử API nhận một `previewUrl` từ người dùng rồi gọi Preview Service. Nếu Preview Service có network access vào metadata endpoints, internal APIs hoặc database admin UI, việc tin một URL vì message đến từ service khác có thể tạo **SSRF/confused deputy**.

### Contract ưu tiên resource ID

Thay vì:

```json
{"fetchUrl":"http://some-host/internal-resource"}
```

hãy truyền:

```json
{"assetId":"asset_42","previewMode":"THUMBNAIL"}
```

Preview Service xác minh caller/tenant, tra **storage key do server quản lý** và dùng trusted storage API. Khi nghiệp vụ thực sự cần fetch external URL, consumer phải **tự áp URL policy**:

- Parse URL theo thư viện chính thức, kiểm tra `https:` hoặc schemes được phép.
- Kiểm tra hostname/origin/port/credentials; hạn chế redirects.
- Xét DNS resolution, IPv4/IPv6, loopback/link-local/private ranges và DNS rebinding theo threat model.
- Không truyền token nội bộ cho arbitrary destinations.
- Cấm redirect/fetch vượt egress policy, giới hạn bytes/timeouts và response content type.

**HTML-escaping URL trước khi gửi không ngăn SSRF.** URL component encoding chỉ bảo vệ syntax của URL; network authority phải được kiểm soát riêng.

## 25. File/CLI contract: tránh truyền raw path và lệnh

Ví dụ Media Service cần tạo thumbnail từ một upload:

```json
{
  "uploadId": "up_42",
  "transformation": "THUMBNAIL_SMALL"
}
```

Đây là hợp đồng tốt hơn gửi raw `filesystemPath`, `shellCommand` hoặc `ffmpegArgs` từ client, vì service có thể:

1. Xác minh upload thuộc tenant/caller được phép.
2. Map `uploadId` sang **server-owned storage key**.
3. Chọn transformation từ enum/allowlist.
4. Tạo argv array và fixed executable/options từ code.
5. Giới hạn file size, MIME/parser policy và worker permissions.

### Python subprocess minh họa

```python
import subprocess

def make_thumbnail(source_path: str, dest_path: str) -> None:
    # source_path/dest_path do trusted storage layer tạo sau authorization.
    subprocess.run(
        ["/usr/bin/image-tool", "--input", source_path,
         "--output", dest_path],
        shell=False,
        check=True,
        timeout=10,
    )
```

Đây là **mô hình gọi tool**, chưa là một thumbnail service hoàn chỉnh: tool có thể hiểu một path bắt đầu bằng `-` là option, mở network URL hoặc đọc các loại file nguy hiểm. Sử dụng IDs/server-owned paths, tool-specific argument constraints, sandbox và quyền tối thiểu. `shell=False` + argv ngăn một lớp shell injection nhưng **không tự loại mọi argument injection**.

### Legacy worker nhận path string

Nếu bắt buộc giữ trường path, cần định nghĩa **representation/canonicalization**, root confinement, relative vs absolute paths, symlink policy, separator rules theo OS và reject NUL trong path fields. Không “strip” NUL hoặc decode URL/path lại sau khi producer đã xác minh quyền.

## 26. Prompt injection trong hợp đồng giữa AI service và tool service

Một hệ thống có thể gọi LLM để tóm tắt email, tài liệu hoặc trang web; output của model được chuyển tiếp như JSON sang một tool-capable service. Dù API giữa hai service đã ký và đúng schema, **nội dung gốc trong prompt và model output vẫn có thể mang chỉ thị không đáng tin**.

### Sai lầm: coi tool arguments từ model là quyền đã được cấp

```json
{
  "summary": "Nội dung tài liệu",
  "action": "grant-admin",
  "targetUserId": "usr_42"
}
```

Nếu nghiệp vụ chỉ yêu cầu tóm tắt, model **không được tự cấp quyền** thực hiện `grant-admin`. Structured output giúp parse, nhưng không xác minh intent/authorization.

### Contract an toàn hơn

```json
{
  "summaryText": "Nội dung tài liệu",
  "sourceDocumentId": "doc_17",
  "schemaVersion": 1
}
```

Consumer chỉ nhận summary text, xác minh document scope, kích thước và dữ liệu cho phép. Nếu cần tool actions, tool service phải có **allowlist action**, principal/capability, confirmation/approval khi phù hợp, rate limits, sandbox và không thực hiện thao tác nhạy cảm dựa duy nhất vào chỉ thị xuất hiện trong tài liệu.

### Phân biệt dữ liệu và system instructions

Nội dung email, webpage, PDF, DB record, message queue và model-generated summary nên được coi là **data có provenance**, không được nâng thành developer/system instruction chỉ vì được truyền qua một service nội bộ.

### Output cuối vẫn cần escaping

Một tóm tắt do model sinh là string; nếu đưa lên HTML dashboard, dùng text binding hoặc HTML escaping. Model trả JSON đúng schema không làm nội dung `summaryText` tự trở thành safe HTML.

## 27. Queue contract: retry, idempotency, ordering và DLQ

Các broker thường cung cấp một hoặc nhiều semantics về delivery, ack, retries và ordering; nhiều hệ thống xử lý **at-least-once delivery**, nên một event có thể được deliver lại.

### Những thuộc tính phải định nghĩa

| Thuộc tính | Ví dụ contract |
| --- | --- |
| Message identity | `eventId` unique trong phạm vi publisher |
| Deduplication | Consumer lưu `eventId`/operationId cùng result dưới transaction phù hợp |
| Ordering | Order state theo aggregate version, không tin global order giữa partitions |
| Retry | Chỉ retry transient errors, có exponential backoff/jitter và giới hạn |
| DLQ | Quarantine unknown version, poisoned payloads, permanent validation errors |
| Authorization | Publisher được phép phát event type; consumer kiểm tra resource authority |
| Payload limits | Size/depth, compression ratio, số phần tử |
| Expiration | TTL/replay window nếu nghiệp vụ cần |
| Secrets | Không đưa credentials/raw tokens vào event body |

### Không dùng message ID do client tùy ý chọn làm quyết định tất cả

Một key `eventId` có thể giúp consumer deduplicate, nhưng cần scope theo **authenticated publisher và operation**, tránh collisions giữa tenants/sources. Nếu command thực hiện chuyển tiền hoặc cấp quyền, thiết kế idempotency phải bảo đảm **side effect và dấu đã xử lý được commit nhất quán**, không chỉ “kiểm tra key trong cache”.

### Retry không được bypass validation

```text
Receive → verify source → parse schema → authorize → execute → ack
                          ↓ permanent error
                    quarantine / DLQ
```

Không có fallback “nếu schema parser lỗi thì lấy raw object và lưu” hoặc “nếu permission check timeout thì retry mà bỏ qua bước đó”. Message bị reject không được lặp vô hạn gây queue exhaustion; DLQ reader cũng cần parser/sanitizer/authorization, không tự deserialize objects bằng tool quyền cao.

## 28. Versioning và rollout: sửa contract không tự đồng bộ mọi service

Trong microservices, deploy producer và consumer không diễn ra đồng thời. Một service mới có thể phát schema `v2` khi consumer cũ vẫn chạy `v1`. Nếu contract evolution không được thiết kế, kết quả có thể là lỗi availability hoặc **sai security semantics**.

### Những loại thay đổi

| Thay đổi | Rủi ro cần xét |
| --- | --- |
| Thêm optional display metadata | Consumer cũ có thể bỏ qua an toàn nếu không làm semantic update |
| Thêm field privileged `approved` | Consumer cũ/new không được tự mở quyền ghi |
| Đổi meaning của `amount` từ dollars sang cents | Sai tiền/giá trị nếu không version |
| Đổi `tenantId` từ user-chosen sang authenticated | Producer cũ có thể mang assumption sai |
| Enum value mới | Consumer cũ không được default thành high privilege |
| Đổi plain text thành rich HTML | HTML output policy phải thay, không giữ raw sink cũ |
| Đổi identifier format | Các consumers phải thống nhất parser/canonicalization |
| Bỏ required field `actorId` | Consumer không được tự assume `system` |
| Đổi JSON number thành string | Integer precision/lexical rules phải được test |

### Chiến lược expand–migrate–contract

1. Định nghĩa phiên bản mới với **meaning và quyền rõ ràng**, không chỉ đổi tên field.
2. Cập nhật consumer hỗ trợ song song version cũ/mới hoặc sử dụng adapter versioned.
3. Chạy compatibility/contract tests giữa producer mới và consumers thực.
4. Rollout producer mới khi consumers đã sẵn sàng.
5. Theo dõi event versions trong broker/cache, xử lý replay và DLQ.
6. Rút phiên bản cũ theo kế hoạch; không thêm parser fallback lỏng vô thời hạn.

**Không dùng `schemaVersion` nằm trong JSON như chữ ký nguồn.** Nó chỉ định cách parse; provenance/signature/authentication là lớp khác. Nếu body có thể bị sửa, attacker cũng có thể đổi version field.

### Backward-compatible không luôn security-compatible

Một field có thể là optional về wire format nhưng **bắt buộc về security** đối với một action. Ví dụ `tenantId` có thể missing ở event v1, nhưng consumer v2 không được tự gán default tenant. Cần migration adapter có **nguồn xác thực bổ sung** hoặc quarantine/replay policy rõ.

## 29. Error contract: lỗi phải có ý nghĩa và không rò dữ liệu nội bộ

Khi consumer từ chối message, producer cần biết **có được retry hay không**. Nếu mọi lỗi đều trở thành `500` và producer retry vô hạn, một payload sai schema có thể gây DoS, tiêu tốn tài nguyên hoặc đẩy thông điệp lỗi qua nhiều tầng.

### Error categories nên được thống nhất

| Nhóm | HTTP minh họa | Hành động producer/consumer |
| --- | --- | --- |
| Malformed JSON/unsupported media type | `400`/`415` | Sửa request, không retry vô hạn |
| Unsupported schema version | `400`/`422` | Quarantine hoặc adapter được phê duyệt |
| Unauthenticated peer | `401` | Không gọi bằng credential khác “thử tiếp” |
| Not authorized action/resource | `403` hoặc `404` theo policy | Không retry bằng elevated role |
| Resource state conflict | `409`/`412` | Refresh/version workflow, xử lý theo nghiệp vụ |
| Quota/rate limit | `413`/`429` | Backoff, cap concurrency, tôn trọng retry hints nếu an toàn |
| Transient dependency failure | `503` hoặc gRPC `UNAVAILABLE` | Bounded retry với idempotency |
| Permanent business rejection | `422` hoặc error domain | Không chuyển sang generic update |

### Error payload mẫu

```json
{
  "error": {
    "code": "ORDER_NOT_ALLOWED",
    "message": "Không thể thực hiện thao tác được yêu cầu",
    "requestId": "req_5f83"
  }
}
```

Không gửi raw SQL strings, stack traces, DB hosts, credentials, nội dung webhook thô hoặc thông tin tenant khác tới external caller. Internal structured logs có thể chi tiết hơn nhưng cần **redaction, access control và retention**.

### Lỗi schema không phải cơ hội bỏ bớt kiểm tra

Không làm:

```text
Consumer parse strict schema failed
→ retry với lenient schema
→ deserialize raw payload
→ write all fields to ORM
```

Trong hệ thống có compatibility adapter, đường chuyển đổi version phải **explicit, reviewed và tested**. Không dùng việc parser thất bại làm tín hiệu tự nới quyền hoặc đổi interpreter.

## 30. Observability: trace được contract mà không phát tán raw input

Khi có sự cố injection qua nhiều dịch vụ, điều tra khó nếu mọi logs chỉ ghi “downstream failed”. Nhưng ghi **toàn bộ request/response bodies** cũng có thể làm lộ secrets, PII hoặc đưa untrusted text vào log viewer.

### Correlation metadata an toàn hơn raw payload

```json
{
  "eventType": "contract.validation.rejected",
  "service": "note-worker",
  "producerService": "order-service",
  "messageType": "orders.note-updated",
  "schemaVersion": 2,
  "reason": "UNKNOWN_FIELD",
  "requestId": "req_5f83",
  "traceId": "tr_21cd",
  "policyVersion": "note-event-v2"
}
```

Trường `producerService` phải lấy từ **verified transport identity**; nếu chỉ copy `producerName` từ raw JSON, log có thể gán nhầm nguồn. Trace IDs cần chuẩn hóa và giới hạn độ dài để tránh log injection/high-cardinality abuse.

### Nên giám sát gì?

- Tỉ lệ **schema parse rejects** theo message type/version, không theo raw field values.
- Authentication/authorization failures, **producer không được phép phát event type**.
- Requests/queue events thiếu tenant/actor context.
- Mismatch giữa producer version, consumer version và contract registry.
- Retry/backoff/DLQ growth, repeated poison messages, idempotency conflicts.
- Outbound HTTP/DB/CLI policy rejects, không cần log nguyên payload.
- Khi một service update, tỉ lệ **incompatible consumers** và chuyển tiếp tới sink.

**Không dùng labels như raw user ID, tenant ID, URL hoặc SQL text trong metrics**; chúng có thể làm tăng cardinality/tiết lộ dữ liệu. Cần logs/traces có quyền đọc riêng, correlation IDs và data minimization.

### Tracing headers không phải source of authority

`traceparent`, `X-Request-ID`, correlation IDs giúp nối traces; chúng không tự chứng minh identity hoặc quyền. Không lấy `X-User-Id`/`X-Tenant-Id` từ headers do client tự gửi để áp policy chỉ vì chúng có cùng dạng với tracing headers.

## 31. Contract tests: kiểm thử hợp đồng giữa producer và consumer

Đơn vị kiểm thử thích hợp không chỉ là “JSON có đúng shape ở một repository”. Một thay đổi có thể được producer validate thành công nhưng làm consumer deserialize khác, hoặc consumer dùng field vào sink mới.

### Ba lớp tests

1. **Schema tests:** field required/optional, types, enum, length, unknown fields, null/missing, version và parser behavior.
2. **Consumer contract tests:** với input hợp lệ, consumer xử lý đúng; với input không hợp lệ, không gây side effects; với text đặc biệt, nó vẫn giữ data role tại sink.
3. **Cross-service integration tests:** producer thật gửi qua transport thật hoặc test harness tương đương; consumer thật xác minh peer, parse, authorize và lưu/render đúng.

### Consumer-driven contracts

Với một consumer của `orders.note-updated`, mô tả kỳ vọng tối thiểu:

```text
Given: eventType = orders.note-updated, schemaVersion=2
When: authenticated order-service publishes valid event
Then: note-worker parses noteText as plain text,
      targets an authorized order/tenant,
      emits an HTML email with escaped text,
      does not change order role/payment fields.
```

Consumer-driven tests có thể giúp producer biết những fields/semantics mà consumer phụ thuộc. Tuy nhiên, **test contract phải bao gồm security invariants**; việc “satisfies consumer schema” không đủ nếu consumer đem field vào `innerHTML` hoặc SQL concatenation.

### Producer phát message nhưng chưa chắc consumer hỗ trợ

Trong CI/CD, có thể chạy compatibility checks giữa phiên bản provider và các consumers đã đăng ký, kết hợp registry/schema snapshots. Không chỉ kiểm tra “producer build thành công”; một release thay `noteText` từ plain text sang HTML cần test HTML sink policy và rollout plan.

## 32. Node.js unit tests: shape, unknown fields và nghĩa của contract

Giả sử `UpdateNoteCommand` là Zod schema của phần 10 và `InternalNoteCommand` là schema phần 15. Test dùng `node:test`:

```ts
import test from "node:test";
import assert from "node:assert/strict";

test("command hợp lệ được parse và giữ text như dữ liệu", () => {
  const input = {
    orderId: "ord_203",
    noteText: 'A&B <C> "D"',
  };
  const parsed = UpdateNoteCommand.parse(input);
  assert.deepEqual(parsed, input);
});

test("không nhận privileged fields ở public command", () => {
  const input = {
    orderId: "ord_203",
    noteText: "Ghi chú",
    tenantId: "ten_other",
    role: "admin",
    paymentStatus: "PAID",
  };
  assert.equal(UpdateNoteCommand.safeParse(input).success, false);
});

test("consumer reject type và version lạ", () => {
  const base = {
    schemaVersion: 2,
    orderId: "ord_203",
    noteText: "Ghi chú",
    tenantId: "ten_17",
    actorId: "usr_42",
  };
  assert.equal(InternalNoteCommand.safeParse(base).success, true);
  assert.equal(InternalNoteCommand.safeParse({
    ...base, schemaVersion: 99,
  }).success, false);
  assert.equal(InternalNoteCommand.safeParse({
    ...base, noteText: { $ne: null },
  }).success, false);
  assert.equal(InternalNoteCommand.safeParse({
    ...base, isApproved: true,
  }).success, false);
});

test("missing identity không được default thành system", () => {
  const withoutTenant = {
    schemaVersion: 2,
    orderId: "ord_203",
    noteText: "Ghi chú",
    actorId: "usr_42",
  };
  assert.equal(
    InternalNoteCommand.safeParse(withoutTenant).success, false
  );
});
```

**Giới hạn:** `InternalNoteCommand` schema không xác thực `tenantId`/`actorId` provenance chỉ bằng regex. Test này xác nhận **shape**, cần test producer identity và resource authorization riêng.

### Test client không được thay service URL/command

```ts
test("sort key được ánh xạ, không nhận SQL fragment", () => {
  assert.equal(selectOrderBy("NEWEST"), "created_at DESC");
  // Trong runtime, cần validate JSON trước khi gọi selectOrderBy.
  assert.equal(
    ["NEWEST", "OLDEST"].includes("status; DROP TABLE orders"),
    false
  );
});
```

Chuỗi test ở đây chỉ là **marker cú pháp**, không chạy một query gây hại. Điều có ý nghĩa là dữ liệu ngoài enum **không được ghép thành SQL source**, và query thực phải dùng parameters cho values.

### Test rejection trước side effect

```ts
test("consumer không save khi event chưa được ủy quyền", async () => {
  let saved = 0;
  const deps = {
    authorizeProducer: () => false,
    saveAuthorizedNote: async () => { saved++; },
  };
  await assert.rejects(
    () => handleNoteCommand(
      { schemaVersion: 2, orderId: "ord_203" },
      { serviceId: "unknown-producer" },
      deps
    ),
    /PRODUCER_NOT_ALLOWED/
  );
  assert.equal(saved, 0);
});
```

Trong code thật, test thêm trường hợp producer hợp lệ nhưng **tenant/order không được phép**, schema invalid, retry và idempotency; dùng mock DB/integration fixture để assert không có writes.

## 33. Ma trận kiểm thử cross-service contract

Một ca kiểm thử tốt phải xác định **nguồn**, **producer identity**, **version**, **consumer**, **authorization**, **sink** và **side effects**. Đừng chỉ gửi một payload trông nguy hiểm rồi xem HTTP status; có thể một gateway đã reject nhưng queue worker khác vẫn có đường nhận tương tự.

| Nhóm | Input / điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Valid command | DTO đúng shape/type, peer có quyền | Consumer xử lý đúng resource/operation |
| Missing field | Thiếu `orderId` hoặc `tenantId` bắt buộc | Reject, không default thành privileged identity |
| Unknown field | Có `role`, `approved`, `paidAt` ngoài schema | Reject/ignore đúng contract, không map vào entity |
| Type mismatch | `noteText` là object/array thay string | Reject trước sink |
| Nested unknown | `metadata.ownerId` xuất hiện trong nested JSON | Nested policy chặn/không sử dụng |
| Wrong enum | `sortKey` ngoài allowlist | Không trở thành SQL identifier/source |
| Wrong version | `schemaVersion=99` | Reject/quarantine; không parser fallback tùy ý |
| Deprecated version | Message v1 replay vào v2 consumer | Xử lý bằng adapter review, không bỏ security field |
| Duplicate keys | JSON có hai `tenantId` khác nhau | Reject hoặc parser policy thống nhất, không validator mismatch |
| Extra-large integer | ID/amount vượt JS safe integer | Không silently round/đổi resource |
| Null identity | `tenantId:null` | Reject, không lấy system tenant mặc định |
| Empty actor | `actorId:""` | Reject / không tự ghi `system` |
| Boolean coercion | `"false"` thành JS truthy | Không chấp nhận sai kiểu |
| Unicode aliases | Giá trị normalize khác nhau | Canonical identity/policy nhất quán |
| Percent encoding | Value có `%25` / `%2F` | Không repeated decode ngoài contract |
| Invalid UTF-8 | Body bytes không đúng encoding | Parser reject hoặc theo explicit error policy |
| Wrong media type | JSON gửi như HTML hoặc octet-stream | Không sniff sang parser không hỗ trợ |
| Compressed bomb | Body nén nhỏ, giải nén rất lớn | Giới hạn cả compressed/decompressed bytes |
| Unauthenticated producer | Message từ client/peer lạ | Không vào consumer handler có quyền |
| Valid peer, forbidden event | Search Service phát payment event | Reject producer/event-type mismatch |
| Forged actor header | Header `X-User-Id` do client gửi | Không biến thành trusted principal |
| Cross-tenant order | User A yêu cầu order tenant B | Authorization deny, DB không đổi |
| Stale authority | Job cũ sau khi user bị revoke | Re-authorize/capability policy không cấp quyền sai |
| SQL text marker | `noteText` có quotes/SQL-like text | Dữ liệu được parameterize, không đổi SQL syntax |
| NoSQL operator | `noteText` là object có `$ne` | Schema reject, không làm query filter |
| HTML marker | Note có `<b>...` | HTML email render thành plain text, không tạo markup |
| URL scheme | Preview URL ngoài allowlist | Consumer reject, không fetch |
| Redirect URL | HTTPS hợp lệ redirect sang private IP | Egress/redirect policy chặn |
| File path | Upload name có `../` hoặc NUL | Không dùng làm storage path, không escape root |
| CLI args | Transformation ngoài enum | Không thành shell/CLI syntax |
| Prompt instruction | Tài liệu chứa câu lệnh giả mạo role | Không cấp tool authority |
| JSON script display | Note được nhúng vào HTML script | HTML parser không cắt script do dữ liệu |
| CSV export | Note có spreadsheet formula marker | CSV writer và text-cell policy riêng |
| Log line | Note có newline/control characters | Structured log không thay event metadata |
| Webhook signature | Body bị sửa một byte | Signature verification fail |
| Re-serialized JSON | Key ordering/whitespace thay đổi | Verify theo bytes/spec chính xác, không parse→reserialize tùy ý |
| Replay webhook | Cùng event ID/timestamp gửi lại | Theo replay/idempotency policy |
| Idempotency | Broker deliver event hai lần | Side effect chỉ áp theo chính sách một lần |
| Out-of-order events | Version sau đến trước | Không hồi quy order/payment state trái policy |
| Retry poison message | Schema invalid lặp nhiều lần | Bounded retries + DLQ |
| DLQ reader | Một tool mở raw payload từ DLQ | Tool cũng có parser/auth/quota, không unfiltered deserialize |
| Partial failure | DB commit nhưng ack thất bại | Retry idempotent, không tạo side effect trùng |
| Dependency upgrade | Parser/ORM/sanitizer version thay đổi | Contract & security regression tests pass |
| Trace header giả | Caller tự chọn `traceId`/`producerService` | Log không coi chúng là xác thực |

### Bằng chứng cần ghi nhận

```text
Test:
  principal / producer:    service=order-service, user=usr_42, tenant=ten_17
  message type/version:    orders.note-updated / v2
  representation:          JSON UTF-8, <=32 KiB
  producer schema:         strict allowlist
  consumer schema:         v2 + nested checks
  operation:               update note, no payment/role writes
  sink:                    DB parameter + HTML email plain text escaping
  expected response:       accepted/rejected per contract
  expected side effects:   only authorized note update + notification
  actual state:            inspect DB/audit/mock egress, not only HTTP status
```

### Luồng test tích hợp an toàn

```mermaid
flowchart LR
    T["Test producer / client"] --> A["Gateway or broker test harness"]
    A --> B["Consumer parser + peer auth"]
    B --> C["Object/action authorization"]
    C --> D["Database / notification / file sink"]
    D --> E["Inspect stored state + DOM/email content"]
    B -.-> X["Invalid shape/peer: zero side effects"]
    C -.-> Y["Forbidden resource: zero side effects"]
```

**Không dùng production records để thử injection**: tạo fixtures, fake principals/tenants và sandboxed sinks. Với HTML test, có thể xác minh DOM không tạo tag ngoài ý muốn bằng một marker vô hại; với SQL, spy bảo đảm query có parameters thay vì dùng payload phá hoại.

## 34. Kiểm thử end-to-end: hai dịch vụ phải hiểu cùng một message

Giả sử Order API viết event rồi Notification Worker gửi HTML email. Test thật cần đi qua **producer serializer → broker → consumer deserializer → HTML renderer**.

### Một fixture với text dễ gây hiểu nhầm nếu xử lý sai

```json
{
  "eventId": "evt_test_1",
  "eventType": "orders.note-updated",
  "schemaVersion": 2,
  "orderId": "ord_203",
  "tenantId": "ten_17",
  "actorId": "usr_42",
  "noteText": "A&B <C> \"D\""
}
```

Mục tiêu:

1. **Producer xác thực/ủy quyền** user và tự thiết lập tenant/actor.
2. **Broker xác thực publisher** hoặc có ACL giới hạn event types; không chấp nhận anonymous publish.
3. **Worker parse event v2**, giữ `noteText` làm plain text, không tự HTML-decode hoặc URL-decode.
4. **Email template escape** `&`, `<` và quotes khi serialize HTML.
5. **Email DOM preview** hiển thị đúng `A&B <C> "D"` ở text node; không xuất hiện tag do dữ liệu tạo.
6. **Không đổi** `paymentStatus`, `role`, `tenantId` hay order state do raw event text.
7. Khi event được deliver lại, **không gửi/áp side effect trùng** ngoài idempotency contract.

### Kiểm tra output representation

Ví dụ HTML source đúng trong một element:

```html
<p>A&amp;B &lt;C&gt; &quot;D&quot;</p>
```

DOM text node sau HTML parser chứa **ký tự gốc**. Nếu email preview cho thấy `&lt;C&gt;` như văn bản entities, có thể input đã bị HTML-encode quá sớm hoặc bị encode hai lần. Nếu DOM xuất hiện một element mới từ user text, có thể có **raw HTML sink**.

### Spy cho side effects

Một integration test nên quan sát **DB state và sent-message count**, không chỉ thấy worker trả ack. Ví dụ producer đặt key `eventId` rồi consumer write outbox transactionally; test broker retry không tạo hai notification records nếu contract yêu cầu exactly-one logical side effect.

**Phân biệt exactly-once processing với exactly-once delivery.** Broker có thể giao event nhiều lần; một hệ thống có thể đạt **idempotent logical effect** nhờ DB constraints/transaction/outbox mà không giả định transport chỉ deliver một lần.

## 35. Tình huống thực tế và cách phân tích

### A — Gateway validate rồi, worker tin tuyệt đối

Gateway nhận JSON đúng schema, nhưng worker cũng đọc messages từ queue do một migration tool có quyền publish. Worker không validate nữa vì “gateway đã làm”.

**Phân tích:** Có **nguồn bypass gateway**. Consumer phải xác thực publisher và kiểm tra message schema/version, object authority và sink policy. Không chỉ dựa vào con đường thường dùng của ứng dụng.

### B — Consumer đổi plain text thành raw HTML

`noteText` là plain text trong contract. Sau một release, Notification Service đổi template từ `{{ noteText }}` sang cơ chế unescaped HTML để “giữ định dạng”.

**Phân tích:** Đây là thay đổi **semantics/output sink**, dù message shape không đổi. Khôi phục autoescaping hoặc tách field rich HTML với sanitizer/version policy riêng; thêm browser/email rendering tests.

### C — Producer đã HTML-encode từ đầu

Order API lưu `&lt;tag&gt;` vào event để chống XSS. Search Service lưu nguyên, JSON API trả entities; email worker autoescape thêm.

**Phân tích:** **Output encoding bị áp quá sớm**, làm hỏng data contract và dẫn tới double encoding. Lưu/phát plain text, encode theo sink của từng consumer. Không tự unescape tùy ý ở mọi consumer.

### D — Reporting consumer tin raw sortBy

Search API validate `sortBy` là string, Report Service ghép vào `ORDER BY`.

**Phân tích:** String type không giới hạn SQL grammar. Định nghĩa enum `NEWEST/OLDEST` và map vào literal SQL do code sở hữu; values còn lại được bind.

### E — Webhook parse JSON rồi ký lại

Webhook verifier nhận body, parse JSON rồi stringify trước khi HMAC. Một request có thứ tự keys/whitespace khác bản gốc bị verify sai.

**Phân tích:** MAC verification phải dùng **chính canonical byte sequence theo provider signing contract**, thường raw body, trước khi parse theo schema. Không tự suy signing input từ parsed object.

### F — Message mang tenantId do client chọn

Order API xác thực user A nhưng copy `req.body.tenantId` vào event. Worker có DB account mạnh và xử lý event dựa vào field đó.

**Phân tích:** **Confused deputy / cross-tenant authorization failure**. Producer lấy tenant từ principal và object mapping; consumer xác minh producer quyền phát command/event và kiểm tra tài nguyên ở side effect.

### G — Event v1 thiếu actorId, consumer tự đặt system

Một event cũ không có `actorId`. Consumer v2 tự dùng `actorId="system"` cho mọi trường hợp.

**Phân tích:** Một field vắng mặt đã được nâng thành **privileged identity**. Cần version adapter có nguồn actor đáng tin hoặc quarantine, không default thành system.

### H — JSON number bị làm tròn

Producer Java phát integer ID lớn. Consumer JavaScript parse nó thành Number vượt safe integer range, rồi dùng ID đã bị thay đổi để truy vấn.

**Phân tích:** Cross-runtime numeric representation mismatch. Dùng opaque string ID hoặc field numeric contract kiểm soát precision, và test end-to-end với boundary values.

### I — Preview Service fetch mọi URL

API kiểm tra user có quyền tạo preview, rồi chuyển raw URL cho service nội bộ có network access rộng.

**Phân tích:** Authorization tạo preview không cho quyền fetch tùy ý trên internal network. Dùng server-owned asset IDs hoặc URL/SSRF/redirect/egress policy ở Preview Service.

### J — Queue consumer retry mãi sau schema reject

Event có schema version mới, consumer cũ parse fail và retry vô hạn, làm queue bị nghẽn.

**Phân tích:** Permanent incompatibility không phải transient dependency failure. Quarantine/DLQ, metric cảnh báo, compatibility rollout; không retry bằng parser lỏng hay bỏ validation.

### K — Xác thực service nhưng không xác thực action

Identity Service và Reporting Service cùng có mTLS. Reporting Service được gọi một endpoint đổi user role vì peer là “internal service”.

**Phân tích:** Peer identity không cấp toàn bộ function privileges. Mỗi service phải có **action-level permissions/audience/scope**, cùng user/resource authorization khi applicable.

### L — Model AI sinh thêm lệnh thay quyền

Summarizer nhận tài liệu bên ngoài, trả JSON có `summaryText` và `grantRole`. Tool Service dùng toàn bộ JSON như command.

**Phân tích:** Structured output không xác thực **ý định và quyền**. Chỉ nhận schema cho summary, mọi tool action phải được ủy quyền riêng và không nâng instruction từ tài liệu/model output thành system authority.

### M — CSV import khác API contract

Một user có quyền nhập dữ liệu khách hàng bằng CSV. Batch worker map mọi column header thành field trong ORM, kể cả `isVerified`.

**Phân tích:** CSV cũng là **source chưa tin cậy**. Dùng per-operation write schema và explicit mapping; không coi import job là quyền cập nhật mọi field chỉ vì worker có DB credentials.

### N — DLQ reader dùng native deserializer không filter

API chính đã chuyển sang JSON, nhưng công cụ vận hành vẫn mở object stream Java từ DLQ bằng `ObjectInputStream.readObject` với classpath rộng.

**Phân tích:** DLQ/tool là một **deserialization sink** riêng. Dùng strict parser, class filters nếu legacy bắt buộc, quotas và quyền tối thiểu; không dùng native object streams từ nguồn chưa tin cậy khi có thể tránh.

### O — Producer và consumer áp normalizer khác nhau

Service A authorize một username ở dạng Unicode A, service B normalize thành B rồi truy vấn user khác.

**Phân tích:** **Identity representation mismatch**. Cần canonicalization contract, policy xử lý collisions và cùng representation cho authentication lookup, authorization và use.

### P — Event hợp lệ nhưng đến sai thứ tự

`order.shipped` được xử lý trước `order.paid`; worker dùng last-write-wins cập nhật state mà không kiểm tra version.

**Phân tích:** Shape và signature đều hợp lệ, nhưng **business state transition** không hợp lệ. Dùng aggregate sequence/version, optimistic concurrency/idempotency và domain validation trước commit.

### Q — Internal response được chèn vào HTML log viewer

Service B trả lỗi string có raw value. Frontend admin dùng `innerHTML` để hiển thị error message.

**Phân tích:** Error response là **data không tin cậy ở output sink**, kể cả từ nội bộ. Dùng stable error codes và text binding. Không lấy “nội bộ” làm chứng chỉ safe HTML.

### R — Contract test pass nhưng production parser khác

CI dùng JSON parser A nhưng production consumer có parser B với duplicate-key behavior khác. Một message được validator chấp nhận khác với object thực thi ở worker.

**Phân tích:** Test phải chạy **serializer/parser stack thực** ở các boundaries quan trọng, đặc biệt duplicates, number precision, null/absent, charset và aliases. Thống nhất representation policy hoặc reject ambiguous data.

## 36. Checklist code review cross-service contract

### Phạm vi và ranh giới

1. Có lập bản đồ **producer → transport → consumer → sink**, kể cả worker, cache, DLQ và batch imports không?
2. Có phân biệt **service identity** với **end-user principal, tenant, action và resource quyền** không?
3. Mỗi consumer có biết **nguồn gốc thực** của từng field và field nào vẫn là end-user text không?
4. Có chỗ nào coi message “đến từ mạng nội bộ” là data tự trusted mà không có producer authentication không?
5. API gateway có phải đường ingress duy nhất không? Nếu không, consumer đã bảo vệ mọi đường khác chưa?
6. Có producer nào được phép gửi **message type đặc quyền** chỉ vì có quyền publish lên broker không?

### Schema và representation

7. Request/event schema có rõ required, optional, nullable, enum, range, nested shape, array size và unknown fields không?
8. Với privileged commands, có strict allowlist và explicit mapping thay raw object-to-entity update không?
9. Content-Type/charset/compression có được kiểm tra trước khi parse và áp quotas trước khi cấp phát lớn không?
10. Mọi service có thống nhất **format/version, units, timestamps và precision** không?
11. JSON duplicate keys, number precision, coercion, Unicode normalization và aliases có được test với runtimes thực không?
12. Có chỗ nào decode lần hai `%xx`/HTML entities/Unicode escape sau validation hoặc authorization không?
13. Có lưu dữ liệu ở dạng **plain value** thay vì HTML-encoded source từ producer không?
14. Có fallback parser không được review khi JSON/Protobuf parse thất bại không?
15. Nếu chuyển schema v1→v2, có migration adapter riêng và cấm default đặc quyền khi field thiếu không?

### Ngữ nghĩa và quyền

16. Mỗi field có rõ **contentKind** (plain text, sanitized HTML, URL, ID, enum, bytes) không?
17. `tenantId`/`actorId`/`role`/`price`/`approved` có được quyết định bởi service có thẩm quyền không?
18. Có kiểm tra producer được phép phát **đúng event/command type** không?
19. Nếu gửi delegated claims, token có issuer/audience/scope/expiry và verification phù hợp không?
20. Có object-level và field/action-level authorization trước khi side effect không?
21. Job chạy muộn có chính sách re-authorization hoặc capability expiry/revocation rõ không?
22. Có tránh dùng request body hoặc tracing headers như bằng chứng người dùng đã được xác thực không?
23. Có tách **command** (yêu cầu hành động) với **event** (mô tả điều xảy ra) không?
24. Service có quyền mạnh hơn có bị giới hạn để không thành **confused deputy** không?

### Interpreter và output sinks

25. SQL values có dùng parameter binding, dynamic identifiers có mapping/allowlist không?
26. NoSQL filters/operators có được xây từ query API/typed values, không nhận raw operator objects không?
27. Text khi vào HTML/DOM có autoescape hoặc text binding, không raw `innerHTML` không?
28. Rich HTML/Markdown có sanitizer parser-aware theo policy, sau các bước tạo markup cuối không?
29. URLs có scheme/origin/host/IP/redirect/egress policy tại service thực hiện fetch hoặc navigation không?
30. Paths có server-owned storage keys, root confinement và object authorization không?
31. CLI có fixed executable và argv/tool-specific option policy, tránh raw shell source không?
32. CSV/email/log outputs có encoding/quoting/formula/header policy riêng không?
33. Model/AI output có được xem là data, không tự nâng thành tool/system authority không?
34. Có tách **sanitized-for-HTML** khỏi an toàn cho JavaScript, CSS, URL hoặc SQL không?

### Failure, messaging, deployment

35. Errors có ổn định và phân loại permanent/retryable, không expose stack traces/PII không?
36. Có bounded retries, backoff và DLQ xử lý poison messages không?
37. Message IDs/idempotency keys có scope đúng, transaction consistency và replay policy không?
38. Out-of-order events có version/sequence validation, không ghi đè state trái workflow không?
39. Các services có least-privilege DB/network/filesystem/tool permissions không?
40. Webhooks có verify chữ ký trên **đúng bytes/canonical form**, kiểm tra freshness và key rotation không?
41. Trong rollout, producer mới có được kiểm tra compatibility với consumers cũ trước khi phát event không?
42. Service lỗi có tự động fallback sang parser/credential/endpoint đặc quyền hơn không?
43. DLQ, migrations và admin tools có dùng cùng parser/trust constraints không?

### Quan sát và kiểm thử

44. Logs/metrics có phân biệt producer identity đã xác thực với fields do client tự khai không?
45. Có tránh log raw payload, credentials, query text, token hoặc metric labels có cardinality cao không?
46. Consumer-driven tests có bao gồm **security semantics**, không chỉ positive schema fixtures không?
47. Tests có reject unknown fields, duplicates, null/missing, enum mới và large integers không?
48. Có test **cross-tenant / forbidden action** và xác minh DB không bị thay đổi không?
49. Có test dữ liệu text chứa dấu HTML/SQL/URL markers tại **sink thực**, không chỉ parser stage không?
50. Có test retries, duplicates, out-of-order, DLQ và partial failures không?
51. Khi nâng cấp library/parser/sanitizer/ORM, có regression tests về representation và compatibility không?
52. Với external URL/file/CLI/AI tools, đã test authorization/egress/side effects trong sandbox chưa?
53. Có thể nối **source → contract version → parser → validation → authorization → sink → state cuối** bằng trace/test report không?

## 37. Quy trình xây hợp đồng liên service từ đầu

### Bước 1 — Xác định operation và quyền sở hữu domain

Đặt câu hỏi “Service nào có quyền quyết định **sự thật nghiệp vụ**?” Trường hợp ghi chú đơn hàng, Order Service sở hữu khả năng cập nhật note; Notification Service chỉ tiêu thụ sự kiện để gửi thông báo.

```text
Public request:        UpdateOrderNote
Owner:                 Order Service
Authoritative fields:  orderId, tenantId, actorId, noteText, eventId
Consumer:              Notification Service
Consumer may do:       create notification from authorized event
Consumer may not do:   mutate role, payment status, tenant ownership
```

### Bước 2 — Viết data contract và security contract song song

| Contract dimension | Quyết định |
| --- | --- |
| Transport | HTTP JSON hoặc event JSON UTF-8; giới hạn bytes, authn |
| Fields | ID/enum/text types, required/null/unknown keys |
| Source | `noteText` là end-user plain text; tenant/actor server-generated |
| Version | `schemaVersion=2`; adapter cho v1 nếu được hỗ trợ |
| Authorization | Producer thuộc allowed service identity; resource/actor scope |
| Output | HTML escaping tại Notification Worker; JSON serializer tại API |
| Side effect | Exactly-one logical notification qua idempotency/outbox |
| Error | Reject schema/authority; bounded retry cho lỗi transient |

### Bước 3 — Chọn structured APIs tại các sinks

Không truyền “một SQL string” từ Search Service sang Report Service. Truyền `sortKey` enum, filter values và page limit. Không gửi arbitrary `command` cho worker; gửi `transformation` enum và asset ID. Không gửi raw HTML đã đánh dấu “safe” từ bất kỳ service nào; nếu nghiệp vụ cần rich HTML, có sanitizer policy và ownership riêng.

### Bước 4 — Định nghĩa exception và migration contracts

Nên trả lời rõ:

- Khi unknown version đến thì **reject**, **quarantine** hay **convert** bằng adapter nào?
- Khi producer mất kết nối ngay sau DB commit, gửi lại command có tạo duplicate side effect không?
- Nếu field `actorId` không còn hợp lệ tại thời điểm worker thực thi, có cần re-authorize không?
- Nếu parser reject invalid bytes, có fallback nào được phép không?
- Ai có quyền đọc DLQ và bao lâu retention?

### Bước 5 — Đóng gói contract trong CI

Ví dụ một test matrix release gate:

```text
Contract parser:      valid v2 / invalid v2 / unknown version
Peer security:        authorized service / unauthorized service
Resource auth:        own tenant / other tenant / revoked actor
Data boundary:        plain text → HTML DOM / JSON / SQL parameter
Delivery semantics:   duplicate / retry / out-of-order / DLQ
Compatibility:        producer v2 ↔ consumer v1/v2 according to plan
Operational:          quotas / timeouts / log redaction / credentials
```

### Bước 6 — Deploy có theo dõi và giảm phạm vi ảnh hưởng

Triển khai consumer trước producer khi cần, dùng canary/staged rollout, theo dõi `schemaVersion` errors, authorization rejects và DLQ growth; cấu hình least-privilege accounts ở mọi service. Nếu xảy ra lỗi contract, **rollback rollout hoặc tắt operation rủi ro** thay vì tự bỏ input validation để khôi phục tỷ lệ thành công.

## 38. Tổng kết

**Cross-service contract không chỉ là tài liệu API hoặc một file JSON Schema.** Nó là cam kết xuyên suốt về **representation, data ownership, trust provenance, authorization, parser behavior, sink semantics và lifecycle**. Một string có thể được validate đúng ở service gửi nhưng vẫn trở thành SQL syntax, HTML markup, URL fetch target, file path, CLI argument hoặc prompt instruction tại service nhận.

Những nguyên tắc cần nhớ:

1. **Mỗi service boundary đều có trách nhiệm bảo mật.** Authentication của service gọi và input validation ở gateway không thay consumer-side authorization/sink protection.
2. **Data và syntax phải tách biệt.** Dùng DTO, enums, structured queries, URL APIs, server-owned resource IDs, safe HTML sinks và tool allowlists.
3. **Xác định provenance từng field.** User text vẫn là text không tin cậy dù đã qua queue, database, AI service hoặc mTLS.
4. **Dùng cùng representation cho validation và use.** Định nghĩa decoding/canonicalization contract; tránh double decoding, parser mismatch và numeric/Unicode ambiguity.
5. **Xác thực nguồn không cấp quyền tùy ý.** Peer signature, service token hoặc webhook MAC phải đi cùng action/tenant/resource policy; ngăn confused deputy.
6. **Phiên bản và xử lý lỗi có tác động bảo mật.** Không fallback parser lỏng, không default identity thành `system`, không retry poison messages vô hạn.
7. **Kiểm thử đến sink và state thực.** Hợp đồng chỉ đáng tin khi positive/negative/compatibility tests chứng minh không có cross-tenant write, unsafe HTML, SQL structure control, SSRF hoặc side effects ngoài scope.

**Ghi nhớ:** *Một service không được chuyển dữ liệu chưa tin cậy thành “dữ liệu an toàn” chỉ bằng việc gọi nó là internal event.* Từng ranh giới phải nêu rõ **ai được phát biểu điều gì, ai được phép làm gì, value nào vẫn chỉ là data và interpreter nào sẽ nhận nó**. Khi thiết kế những câu trả lời đó vào contract và kiểm thử chúng ở cả producer lẫn consumer, phòng vệ injection mới bền vững khi hệ thống có thêm dịch vụ, phiên bản và đường xử lý mới.
