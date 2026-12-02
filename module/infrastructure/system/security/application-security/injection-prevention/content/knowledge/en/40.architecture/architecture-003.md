# API gateway validation: thiết kế lớp kiểm tra đầu vào ở ranh giới hệ thống để phòng chống injection

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò **API gateway validation** trong kiến trúc phòng chống injection và phân biệt nó với WAF, reverse proxy, service mesh, application validation và kiểm soát ngay tại sink.
2. Vẽ luồng request qua **client → edge/CDN → gateway → dịch vụ → database/renderer/worker/tool gateway**, chỉ ra ranh giới tin cậy và nơi dữ liệu có thể bị diễn giải thành cú pháp.
3. Thiết kế kiểm tra **route, method, path, query, headers, body, Content-Type, Content-Encoding** theo hợp đồng API; định nghĩa rõ schema, kiểu, giới hạn kích thước, phiên bản và chính sách fail closed.
4. Hiểu nguy cơ **parser differential** do percent-decoding, Unicode normalization, duplicate query keys, duplicate JSON object keys, HTTP framing, path rewriting và proxy headers.
5. Áp dụng **OpenAPI/JSON Schema** với typed fields, `additionalProperties`, enum, regex có giới hạn, max length/depth, số phần tử và chính sách strict validation; biết những giới hạn của schema.
6. Thiết kế kết hợp authentication, rate limits, request quotas, tenant scope và authorization ở gateway; không tin client-supplied identity headers hoặc lấy tenant chỉ từ request body.
7. Hiểu lý do gateway không thể thay thế **prepared SQL**, typed NoSQL filters, structured OS argv, LDAP/XPath variable binding, HTML contextual encoding hay tool authorization ở backend.
8. Kiểm thử normal/malformed/ambiguous requests trong môi trường cô lập với gateway thật và backend spy, xác minh **validation xảy ra trước forwarding và side effects**.
9. Vận hành policy an toàn: shadow mode, staged rollout, latency/availability budgets, versioning, drift detection, logging tối thiểu, metrics và runbook ứng phó.
10. Phân tích tình huống API đa tenant có REST/JSON, GraphQL, uploads và background jobs; lập checklist và test matrix để chứng minh trách nhiệm từng lớp.

Bài **API gateway validation** thuộc chương **Architecture** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi; phạm vi bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng phòng vệ theo ngữ cảnh, tham số hóa, output encoding và kiểm thử. Bài này tập trung vào **lớp gateway ở đầu hệ thống**, nhưng luôn đặt nó trong mô hình phòng vệ nhiều tầng: gateway lọc và áp hợp đồng API, còn **dịch vụ và sink phải tự bảo vệ** khỏi injection.

## 1. API gateway validation là gì?

**API gateway** là điểm vào chung quản lý routing, xác thực, hạn mức, chính sách truy cập và quan sát giao tiếp với backend. **API gateway validation** là chức năng kiểm request **trước khi chuyển tiếp** dựa trên hợp đồng về protocol, đường dẫn, kiểu dữ liệu, cấu trúc payload và các chính sách mà gateway đủ thông tin để thực thi.

Ví dụ một request JSON:

~~~http
POST /v1/orders/search HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer TEST_TOKEN

{"query":"phòng họp","limit":20,"sort":"newest"}
~~~

Gateway có thể kiểm:

- Route và method đã được khai báo.
- `Content-Type` được phép; body hợp lệ, đúng schema, trong size budget.
- `limit` là **integer** thuộc khoảng được định nghĩa.
- `sort` là enum cụ thể, không phải SQL expression.
- Access token được xác minh theo cơ chế đã duyệt; route được phép với principal.
- Request rate, body decompression và upstream concurrency nằm trong giới hạn.

Nếu request không đạt schema, **gateway từ chối trước khi gọi dịch vụ**. Tuy nhiên, với `query` là plain text hợp lệ, gateway **không thể khẳng định backend dùng SQL binding**. Query-builder của dịch vụ vẫn phải không ghép text vào SQL source.

## 2. Đặt gateway vào đúng mô hình dataflow

~~~mermaid
flowchart LR
    C["Client / untrusted request"] --> E["CDN / edge / WAF"]
    E --> G["API gateway: route, authn, schema, quotas"]
    G --> A["Application: business validation + authz"]
    A --> Q["Typed query / command / template builder"]
    Q --> D["DB / LDAP / worker / renderer / tool"]
    D --> O["Response serializer + contextual encoding"]
    O --> C
    G --> M["Metrics + security events"]
    A --> M
    Q --> M
~~~

Mỗi mũi tên là một **trust boundary** tiềm năng. Gateway quản lý **hợp đồng ingress**, không đủ biết toàn bộ business semantics hoặc các parser ở sau.

### Câu hỏi phải đặt ở từng lớp

| Lớp | Câu hỏi chính | Trách nhiệm chống injection |
|---|---|---|
| Edge/WAF | Có nhận diện/sàng lọc tín hiệu bất thường và transport abuse không? | Defense-in-depth, không bảo đảm biết business schema |
| Gateway | Request có đúng API contract, principal, quotas và route policy không? | Reject malformed/unauthorized request sớm |
| Application | Dữ liệu có đúng nghiệp vụ và principal được phép thao tác không? | Typed DTO, business validation, object-level authz |
| Query/command builder | User value có thể đổi cú pháp đích không? | SQL parameters, NoSQL typed filters, fixed argv, LDAP/XPath bindings |
| Sink | Driver/parser thực sự diễn giải input thế nào? | Safe API/config, resource and side-effect limits |
| Output renderer | Data trả về có vào đúng context không? | HTML/JS/URL/CSS encoding, safe DOM sinks |
| Monitoring | Có chứng cứ guard/side-effect hoạt động không? | Correlation và alerts, không lưu raw secrets |

**Nguyên tắc:** gateway validation làm giảm surface và loại bỏ request không đúng hợp đồng càng sớm càng tốt, nhưng không chuyển input từ **untrusted** thành **trusted code**.

## 3. Khác biệt giữa API gateway, reverse proxy, WAF và service mesh

| Thành phần | Vai trò thường gặp | Không nên giả định |
|---|---|---|
| Reverse proxy | TLS termination, routing, load balancing | Có sẵn đầy đủ business schema validation |
| API gateway | Route/method policies, auth, quotas, API contracts | Backend không còn cần validation |
| WAF | Rules/heuristics về request patterns | Một WAF signature chứng minh exploit hoặc rule luôn không có false positive |
| Service mesh/sidecar | mTLS, service identity, routing, traffic policy | Biết input nào là SQL identifier, HTML text hay user role |
| Application middleware | Typed DTO, route validation, authorization | Có toàn cảnh mạng hoặc bảo vệ mọi entry point |
| Query builder/renderer | Giao tiếp với parser cụ thể | Được phép bỏ binding vì request đã qua gateway |

Một sản phẩm có thể hợp nhất nhiều vai trò trong một appliance/service; **trách nhiệm phải được kiểm theo tính năng thực**, không theo tên thương mại.

### Ví dụ false positive

Một endpoint đăng bài học bảo mật cần lưu đoạn `SELECT * FROM users`. WAF keyword rule có thể coi nó là nghi vấn; nếu gateway/schema cho phép `content: string` thì đó có thể là **text hợp lệ**. Hệ thống an toàn cần lưu text đúng, query DB bằng parameters và render bằng output encoding; **không cấm ký tự chỉ vì trông giống payload**.

## 4. Tại sao gateway không phải biên tin cậy duy nhất?

Một backend có thể nhận dữ liệu từ:

- API gateway chính.
- Internal admin console hoặc management endpoints.
- Message queues và background workers.
- Webhooks/third-party integrations.
- Scheduled import jobs.
- Service-to-service calls, gRPC và service mesh.
- Cached/stored data đã ghi từ các phiên bản cũ.
- AI/LLM tool callbacks và documents.

Nếu backend tin rằng “mọi request đều đã qua gateway”, một đường đi khác có thể **bỏ qua hợp đồng gateway**. Thiết kế tốt:

1. Dùng **network/identity controls** để giới hạn đường ingress hợp lệ.
2. **Đưa validation quan trọng vào dịch vụ** hoặc shared schema library.
3. Không bỏ business authorization hoặc sink-level binding.
4. Kiểm các consumers của queue/stored data như **một ingress mới**.
5. Rà soát mỗi khi thêm route, protocol, batch job hoặc integration.

Gateway là lớp **defense-in-depth có giá trị**, không phải bằng chứng “dữ liệu đã an toàn ở mọi ngữ cảnh”.

## 5. Những validation boundaries gateway có thể quan sát

| Thành phần request | Ví dụ | Chính sách |
|---|---|---|
| TLS/HTTP version | HTTPS, HTTP/2 | Chỉ các protocol versions cấu hình |
| Method | GET, POST | Method allowlist theo route |
| Host/authority | `api.example.test` | Virtual host/authority mapping |
| Path | `/v1/orders/{orderId}` | Route parser và path parameter schema |
| Query | `limit=20&sort=newest` | Type/enum/cardinality/duplicate rules |
| Headers | Content-Type, Authorization | Name/value syntax, length và trusted provenance |
| Cookies | Session/CSRF (nếu có) | Session policy và browser security controls |
| Body | JSON, multipart, protobuf... | Parser/serializer, schema, bytes/depth limits |
| Content-Encoding | gzip, identity | Allowed compression, decompressed size/ratio |
| Principal | User/service token | Authn, expiry, audience, issuer, scopes |
| Route policy | Search/export/admin | Rate, request cost, authorization gate |
| Upstream | Backend service/cluster | Fixed route mapping, authenticated forwarding |

Mỗi loại có **parser và policy riêng**. Gateway không nên dùng một regex “lọc ký tự nguy hiểm” chung cho toàn bộ URL, headers và JSON values.

## 6. Validate trước hay sau decode?

Một request có thể đi qua:

~~~text
Raw bytes
 -> HTTP framing / transport parser
 -> percent-decoding (URL path/query)
 -> character decoding (UTF-8)
 -> JSON or multipart parser
 -> typed validation
 -> route-specific authorization
 -> forward with documented representation
~~~

Nếu gateway kiểm trước decode, còn backend decode thêm một lần, **cùng một input có thể được hiểu khác nhau**. Ví dụ `a%2Fb` có thể là một path segment ở lớp này nhưng hai segments sau khi decode `/`.

### Contract cần rõ

1. Lớp nào chịu trách nhiệm decode?
2. Có bao nhiêu lần decode được phép?
3. Path được normalize trước hay sau routing?
4. Backend nhận raw bytes, decoded string hay **canonical typed value**?
5. Các lớp có cùng cách hiểu encoded separators, Unicode và duplicate fields không?
6. Khi gặp biểu diễn mơ hồ, gateway **reject** hay có quy tắc tương đương rõ?

**Không khuyến nghị “decode liên tục cho đến khi không đổi”**: điều này tạo parser khác biệt và biến dữ liệu literal thành ký tự có ý nghĩa. Decode phải theo đúng format và contract.

## 7. Route matching và path rewriting

Giả sử gateway nhận:

~~~http
GET /v1/files/a%2Fb HTTP/1.1
Host: api.example.test
~~~

Nếu `fileId` chỉ được phép là một opaque identifier, dấu `/` — kể cả khi encoded — không được tự biến thành path separator để mở ra filesystem path hoặc route khác.

Một mô hình an toàn:

~~~text
Declared route: GET /v1/files/{fileId}
fileId semantics: opaque ID, 1–64 ASCII chars, exact allowlist
gateway: parse/canonicalize as documented; validate ID
backend: resolve ID from database/storage lookup scoped to principal
filesystem: server-owned path, not raw concatenation from fileId
~~~

### Test

- `/v1/files/a` và một ID khác có đúng route semantics.
- Encoded slash, dot segments và duplicate separators không tạo route khác giữa gateway/backend.
- Request đến route unknown/method unexpected bị từ chối trước upstream.
- Path rewriting không vô tình **bỏ prefix phiên bản** hoặc đổi tenant scope.
- `fileId` hợp lệ nhưng thuộc tenant khác vẫn bị backend từ chối.

Việc kiểm `fileId` có thể làm giảm path traversal risk, nhưng **backend vẫn không được ghép raw ID thành filesystem path**.

## 8. Query parameters: duplicate keys và kiểu dữ liệu

Ví dụ:

~~~http
GET /v1/orders?limit=20&sort=newest HTTP/1.1
~~~

Một tình huống mơ hồ:

~~~http
GET /v1/orders?limit=20&limit=1000 HTTP/1.1
~~~

Các frameworks có thể chọn **first wins, last wins, array hoặc reject** khi query có duplicate keys. Nếu gateway kiểm `limit=20` còn backend dùng `limit=1000`, policy mất ý nghĩa.

### Quy tắc thiết kế

- Định nghĩa **cardinality** của mỗi query parameter.
- Với parameter scalar security-sensitive, thường chọn **reject duplicates**.
- Không ép `sort` thành arbitrary SQL fragment; dùng enum mapping.
- Không tự biến string `"null"` thành JSON null.
- Kiểm max query string length, số keys, số occurrences và decoded byte budget.
- Truyền xuống backend theo hợp đồng thống nhất hoặc để backend **parse/revalidate độc lập**.

### Bảng thử biên

| Field | Input | Mong đợi |
|---|---|---|
| `limit` | `1`, `100` | Accept nếu thuộc khoảng |
| `limit` | `0`, `101` | Reject |
| `limit` | `1.5`, `true` | Reject nếu integer strict |
| `limit` | `20&limit=1000` | Reject duplicates |
| `sort` | `newest`, `name` | Map identifier allowlist |
| `sort` | Empty/unknown | Reject theo contract |
| `tenantId` | Đến từ query | Không dùng làm authorization authority |

## 9. Headers và identity provenance

Client có thể tự gửi:

~~~http
X-User-Id: admin
X-Tenant-Id: tenant-b
X-Forwarded-For: 127.0.0.1
~~~

Các headers này **không đáng tin chỉ vì có tên nghe nội bộ**. Nếu gateway tạo context cho backend, cần:

1. **Remove/overwrite** mọi client-supplied internal identity headers tại ingress.
2. Xác minh token/session theo policy trước khi quyết định identity.
3. Chỉ cho backend nhận context từ **authenticated gateway/service identity**, ví dụ mTLS/service mesh hoặc signed context có expiry/audience/scope phù hợp.
4. Không cho upstream public route bypass gateway rồi tự gửi các headers đã giả mạo.
5. Giới hạn header count/length và reject invalid control chars.
6. Dùng trusted proxy chain khi xử lý `Forwarded`/`X-Forwarded-For`, không tin raw IP do client tự khai.

**Gateway không được tạo quyền admin chỉ từ `X-Role: admin` của client.** Ngay cả identity do gateway đã xác thực, backend vẫn cần object-level authorization cho tài nguyên cụ thể.

## 10. Body schema validation: JSON không phải “dữ liệu nào cũng được”

Một API tìm kiếm:

~~~json
{
  "query": "phòng họp",
  "limit": 20,
  "sort": "newest"
}
~~~

Contract:

| Field | Kiểu | Biên | Tác dụng |
|---|---|---|---|
| `query` | String | 1–128 Unicode code points, max UTF-8 byte budget | Chỉ dùng làm bound query value |
| `limit` | Integer | 1–100 | Max rows/response cost |
| `sort` | Enum | `newest` hoặc `name` | Server-owned SQL column mapping |
| `tenantId` | Không nhận từ body | Principal đã xác thực | Tenant isolation ở service |

### Các ca gateway cần từ chối

~~~json
{"query": 1, "limit": 20, "sort": "newest"}
{"query": "test", "limit": "20", "sort": "newest"}
{"query": "test", "limit": 101, "sort": "newest"}
{"query": "test", "limit": 20, "sort": {"field": "name"}}
{"query": "test", "limit": 20, "sort": "newest", "tenantId": "other"}
~~~

Các dòng trên là **nhiều JSON documents độc lập**, không phải một JSON file hợp lệ; mỗi dòng là fixture riêng. Khi contract cấm unknown fields/coercion, gateway reject; backend cũng phải tự kiểm bound query và authorization.

## 11. OpenAPI 3.1: một hợp đồng API có thể kiểm bằng máy

OpenAPI mô tả routes, methods, input locations, response types và security requirements. Ví dụ **rút gọn**, không phải cấu hình chạy được trên mọi gateway:

~~~yaml
openapi: 3.1.0
info:
  title: Search API
  version: 1.0.0
paths:
  /v1/orders/search:
    post:
      operationId: searchOrders
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/SearchRequest'
      responses:
        '200':
          description: Search results
        '400':
          description: Request failed schema validation
        '401':
          description: Authentication required
        '403':
          description: Operation not permitted
        '429':
          description: Rate limited
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    SearchRequest:
      type: object
      additionalProperties: false
      required: [query, limit, sort]
      properties:
        query:
          type: string
          minLength: 1
          maxLength: 128
        limit:
          type: integer
          minimum: 1
          maximum: 100
        sort:
          type: string
          enum: [newest, name]
~~~

### Những điều specification không tự giải quyết

1. Gateway **có thật sự enforce** schema hay chỉ dùng OpenAPI để sinh docs?
2. `security: bearerAuth` mô tả yêu cầu, không tự triển khai xác minh token/claims.
3. JSON Schema `maxLength` là ràng buộc độ dài string theo semantics của JSON Schema, không phải thay thế HTTP **raw bytes** cap.
4. `additionalProperties: false` cấm field ngoài schema, nhưng parser nhận duplicate keys ra sao là vấn đề trước bước schema.
5. `sort` là enum, nhưng backend vẫn phải mapping enum sang **safe SQL identifier**.
6. Không có `tenantId` trong schema, nhưng backend vẫn phải kiểm tenant theo principal được xác thực.
7. Hợp đồng response như `200` phải có schema riêng nếu muốn response validation/redaction.

OpenAPI/JSON Schema là **nguồn chân lý cho hợp đồng nếu được thực thi**; một bản spec lỗi thời hoặc chỉ dành cho documentation không phải lớp bảo vệ.

## 12. JSON Schema: các giới hạn cần thiết

| Keyword | Ví dụ | Mục đích |
|---|---|---|
| `type` | `string` / `integer` / `object` | Cấm sai kiểu |
| `required` | `[query, limit]` | Bắt buộc field |
| `additionalProperties` | `false` | Cấm field không khai báo |
| `minLength` / `maxLength` | 1 / 128 | Giới hạn độ dài string |
| `minItems` / `maxItems` | 0 / 50 | Giới hạn số phần tử |
| `maxProperties` | 20 | Giới hạn object size |
| `minimum` / `maximum` | 1 / 100 | Giới hạn số |
| `enum` / `const` | `newest` / `name` | Hẹp hóa cấu trúc tùy chọn |
| `pattern` | Identifier grammar hẹp | Kiểm format, không tự neutralize sink |
| `oneOf` / `anyOf` | Typed alternatives | Cần tránh cấu hình mơ hồ, complexity quá cao |
| `$ref` | Reuse reusable schemas | Cần kiểm dependency/version và độ sâu |
| `contentEncoding`/`contentMediaType` | Mô tả encoded content | Không tự bảo đảm mọi validator decode và kiểm binary |

### Tránh lạm dụng regex

Một `pattern` quá phức tạp có thể tạo chi phí ReDoS ngay tại gateway. Nên dùng **simple anchored/linear-time pattern** cho IDs hoặc enum, có input length cap; không dùng regex để “tìm và cấm injection” chung chung.

### Không coi schema là business authorization

`orderId` dài đúng 36 ký tự theo UUID pattern vẫn có thể thuộc tenant khác. Schema có thể chấp nhận identifier, nhưng **resource owner và operation permission** phải được kiểm tại dịch vụ đang quản lý dữ liệu.

## 13. Kiểu dữ liệu và implicit coercion

Một gateway validation layer có thể cấu hình **coerceTypes**, trong khi backend sử dụng ngôn ngữ có kiểu runtime khác:

~~~json
{"limit": "20"}
~~~

Nếu hợp đồng yêu cầu integer, nên quyết định rõ:

- **Strict**: reject string `"20"` ở JSON body.
- **Coercion có chủ đích**: chỉ chấp nhận sau transform rõ, validate lại và serialize thống nhất cho backend.

Không để gateway parse thành integer `20` trong khi backend nhận raw `"20"` rồi có behavior khác.

### Những ca cần thử

| Giá trị | Rủi ro/khác biệt |
|---|---|
| `20` | Integer hợp lệ |
| `20.0` | JSON number, có engines coi là integer nếu có giá trị nguyên |
| `"20"` | String khác numeric value |
| `true` | Boolean, Python có thể coi là subclass của int |
| `null` | Null/default behavior |
| `[]` / `{}` | Structured input không phải scalar |
| Số vượt 2^53−1 | JavaScript number precision nếu mất thông tin |
| Scientific notation | Parser/validator representation |
| Negative zero | Numeric normalization đặc biệt ở một số runtimes |

**JSON Schema `type: integer` kiểm tính nguyên theo numeric semantics**, không có nghĩa parser phân biệt lexical token `20` và `20.0` như hai kiểu khác nhau; nếu lexical representation quan trọng, cần kiểm ở raw parser hoặc dùng string contract.

## 14. Gateway và backend phải thống nhất cách hiểu JSON

JSON body có thể đi qua:

~~~text
Gateway JSON parser
 -> schema validation
 -> serialize/forward
 -> Backend JSON parser
 -> DTO constructor
 -> query/filter builder
~~~

Những điểm cần thống nhất:

- Encoding UTF-8, invalid byte sequences.
- Duplicate keys, unknown keys, trailing data.
- Large numbers và precision.
- Null/absent distinctions.
- Maximum object depth, total nodes và arrays.
- Canonical representation và normalization (nếu sử dụng).
- Parser errors và error mapping.

### Duplicate object keys

~~~json
{"role":"viewer","role":"admin"}
~~~

Một parser có thể chọn giá trị cuối, parser khác có thể chọn đầu, parser strict có thể reject. Nếu gateway kiểm `viewer` và backend dùng `admin`, chính sách bị bypass dù schema riêng lẻ có vẻ pass.

**Phương án ưu tiên cho trường nhạy cảm:** reject duplicate keys ở parser trước schema nếu stack hỗ trợ. Nếu không, bảo đảm **một parser authoritative** và forwarding representation không bị backend diễn giải khác; test với gateway/backend thực tế, không chỉ `JSON.parse` của một runtime.

## 15. JSON parser depth, body bytes và cumulative cost

Schema validation có thể đúng với một object nhỏ nhưng vô tình tạo **resource exhaustion** với input lớn hoặc lồng sâu.

### Giới hạn cần tách

~~~text
max_header_bytes
max_raw_body_bytes
max_decompressed_body_bytes
max_json_nesting_depth
max_json_nodes_or_properties
max_array_items
max_string_length
max_validation_time_or_work
max_upstream_request_cost
~~~

Giới hạn phải được thực thi tại **lớp nhận dữ liệu** và theo protocol cụ thể. Ví dụ gateway parser có thể reject sau khi đã cấp phát bộ nhớ lớn nếu chỉ dựa vào `maxLength` của một field.

### Kiểm thử

| Case | Expected |
|---|---|
| Body đúng raw byte cap | Parse/validate theo contract |
| Body vượt raw byte cap | Reject trước upstream |
| Compressed body nhỏ nhưng giải nén vượt cap | Reject theo decompressed budget |
| JSON sâu hơn ngưỡng | Reject/controlled error, không stack overflow |
| Một array vượt `maxItems` | Reject |
| Nhiều properties nhưng từng field nhỏ | Reject theo total object/cost budget |
| Validation chậm do regex | Timeout/work budget, không làm nghẽn event loop |

Đừng đo mỗi `Content-Length`: với streaming/chunked bodies và compression, **số bytes đã đọc/giải nén mới là giới hạn tài nguyên thực**.

## 16. Content-Type và parser selection

Một route được khai báo:

~~~http
POST /v1/orders/search
Content-Type: application/json
~~~

thì không nên tự chấp nhận `application/x-www-form-urlencoded`, `text/plain` hoặc unknown media types rồi parse theo các quy tắc khác **mà không có contract**.

### Policy

1. Chỉ cho phép media types đã khai báo cho route.
2. Kiểm charset/encoding và decoding lỗi một cách có kiểm soát.
3. Không đoán parser chỉ bằng ký tự `{` đầu body.
4. Kiểm conflicts/duplicates ở `Content-Type` và các framing headers.
5. Với các `+json` media types, quyết định support theo contract rõ.
6. Áp raw/decompressed size limits trước và trong parsing.
7. Không cho ứng dụng và gateway chọn hai parsers khác nhau cho cùng request.

**HTTP 415** thường được dùng cho unsupported media type; exact status/error mapping là contract của sản phẩm. Security yêu cầu là **reject trước gọi backend**, không đơn thuần chọn mã HTTP cụ thể.

## 17. Content-Encoding, streaming và decompression

Một body gzip có thể chỉ vài KB nhưng giải nén thành rất nhiều MB. Gateway cần:

~~~text
Raw network bytes
 -> raw body cap
 -> allowed decompressor
 -> decompressed bytes cap + ratio/work limits
 -> parser depth/node limits
 -> schema validator
 -> upstream
~~~

Không phải mọi API gateway hỗ trợ hoặc tự decompress để validate; phải biết **ai decompress**, có rewrite headers/body không, backend có decompress lần nữa không.

### Những kiểu bất nhất cần kiểm

- Gateway validation nhìn body **chưa giải nén**, backend xử lý sau giải nén.
- Gateway tính byte cap ở **compressed size** nhưng backend cấp phát theo decompressed size.
- Gateway reserialize body sau validation nhưng giữ sai `Content-Encoding`/`Content-Length`.
- Một chunk stream bị dừng giữa chừng, parser trả partial object.
- Body bị giới hạn riêng từng chunk nhưng **tổng chunks vượt budget**.

Nếu không thể validate streaming protocol tại gateway một cách đầy đủ, hãy dùng transport/size controls và **dịch vụ sở hữu stream thực hiện domain validation**, không tự nhận đã kiểm xong toàn body.

## 18. Request framing và HTTP parser ambiguities

HTTP/1.1 và HTTP/2 có cơ chế framing khác nhau; giữa gateway/proxy/backend nếu cách hiểu **độ dài và ranh giới request** không nhất quán có thể tạo request smuggling/desynchronization.

### Nguyên tắc kiến trúc

- Dùng HTTP stacks được bảo trì với parser nghiêm ngặt.
- Không chuyển tiếp các yêu cầu có framing mơ hồ hoặc mâu thuẫn giữa `Content-Length`/`Transfer-Encoding`.
- Không cho duplicate/conflicting framing headers vượt qua theo cách các hops diễn giải khác nhau.
- Kiểm protocol translation HTTP/2 → HTTP/1.1 và header normalization.
- Hạn chế header name/value invalid control chars, CRLF và obs-fold không được hỗ trợ.
- Kiểm keep-alive/pipelining behavior ở gateway/upstream tương thích.
- Test trên **staging cô lập** với fixtures an toàn; không thử desync trên shared production gateway.

Mục tiêu của bài không phải cung cấp các chuỗi khai thác request smuggling, mà là nhận diện **transport parser boundary**. Nếu hai hops disagree request framing, validation của gateway có thể áp cho request A trong khi backend thực thi một luồng bytes khác.

## 19. Request normalization không được làm mất nguyên tắc authorization

Giả sử gateway có rule:

~~~text
Public: GET /v1/catalog/*
Private: GET /v1/admin/*
~~~

Nếu path normalization hoặc prefix stripping làm `/v1/admin/...` bị hiểu như một route public ở hop khác, **route policy fail**.

### Cần xác định

1. Route matching dựa trên raw hay normalized path?
2. Có decode percent-encoded separators trước matching không?
3. Có normalize dot segments, repeated slash, trailing slash không?
4. Case sensitivity của paths/hosts ra sao?
5. Path rewrite có giữ identity/role checks sau rewrite không?
6. Unknown/ambiguous path bị reject hay fallback vào default upstream?
7. Backend có route filters khác về case/extension/trailing slash không?

**Một path được validate là “hợp lệ” không tự có nghĩa route đó public.** Authorization policy phải gắn với **route semantic identity** sau canonicalization đáng tin và trước forwarding.

## 20. Error handling tại gateway: từ chối đúng nhưng không lộ internals

Một lỗi schema có thể được trả:

~~~json
{
  "error": "INVALID_REQUEST",
  "message": "Request body does not match the API contract",
  "requestId": "req-example-7"
}
~~~

Không cần phản chiếu **raw payload**, internal upstream hostname, WAF signatures, SQL/LDAP parser fragments, stack traces hoặc credential vào response.

### Khác nhau giữa lỗi

| Tình huống | Phản ứng thường gặp | Điều phải giữ |
|---|---|---|
| Malformed JSON | 400 | Không forward body không parse được |
| Unsupported media type | 415 | Không fallback parser mơ hồ |
| Request body quá lớn | 413 | Bounded read/decompression |
| Missing/invalid authentication | 401 | Không lộ token/claim secrets |
| Authenticated nhưng không được thao tác | 403/404 theo policy | Không lộ tài nguyên khác tenant |
| Rate limit vượt | 429 | Quotas đúng principal/key |
| Gateway policy/config lỗi | 5xx controlled / fail closed | Không tự “bỏ validation” để tiếp tục |
| Upstream timeout | 5xx/504 controlled | Không khẳng định side effect chưa xảy ra |

Mã HTTP chỉ là thông lệ để làm ví dụ; cần phù hợp contract riêng. **Không có retry/unvalidated fallback** khi validator hoặc schema registry lỗi.

## 21. Authentication tại gateway: xác minh identity, không chỉ đọc token

Gateway có thể là enforcement point cho:

- OAuth 2.0 access tokens, JWT/JWS hoặc opaque tokens/introspection.
- API keys và service accounts.
- mTLS/client certificate identity ở service-to-service ingress.
- Session cookies trong một số kiến trúc web.

### Với JWT-like access token, cần kiểm

1. **Chữ ký/thuật toán** theo allowlist, không tin header token tùy ý.
2. Issuer (`iss`) và audience (`aud`) thuộc policy route/API.
3. Expiration (`exp`), not-before (`nbf`), thời gian/skew.
4. Scopes/roles cần thiết, token type và binding theo application contract.
5. Chìa khóa/JWKS từ nguồn đáng tin cậy, có rotation/TTL.
6. Không dùng raw `sub` hoặc `tenant` claim làm full authorization nếu cần kiểm resource owner.
7. Không log token nguyên vẹn hoặc chuyển token sang downstream ngoài nhu cầu.

**Chỉ base64-decode JWT payload không phải authentication.** Một decoded claim `role=admin` không đáng tin cho đến khi token được xác minh và các điều kiện policy đạt.

### Lưu ý về replay/revocation

JWT hợp lệ theo chữ ký và thời gian vẫn có thể không phản ánh việc user vừa bị khóa/revoke; quy trình phải xác định freshness/revocation policy. Với thao tác nhạy cảm, backend có thể cần re-evaluate permissions hoặc dùng token ngắn hạn và resource-specific checks.

## 22. Gateway authorization khác object-level authorization

Gateway biết caller có scope `orders:read`, nhưng có thể **không biết** `order-123` thuộc tenant nào.

~~~text
Gateway:
  token valid?
  GET /v1/orders/{id} allowed for orders:read?

Backend:
  resolve id under principal tenant?
  user permitted to view this particular order?
  fields authorized for role?
~~~

| Kiểm soát | Gateway có thể làm? | Backend cần làm? |
|---|---|---|
| Token issuer/audience/expiry | Có | Có thể verify/consume trusted context tùy kiến trúc |
| Route/method scope | Có | Không được suy object permissions từ route scope |
| Tenant identity from authenticated token | Có thể | Reconcile với domain model/tenant mapping |
| Order/file cụ thể có thuộc tenant? | Thường không đủ dữ liệu | **Bắt buộc kiểm** |
| Role được xem field nhạy cảm? | Có thể chỉ biết coarse policy | **Field-level authz** |
| Job queue thực thi sau revoke | Gateway không thấy | Worker kiểm tại execution boundary |

**BOLA/IDOR** (*Broken Object Level Authorization*) không biến mất chỉ vì request schema hợp lệ. Một ID đúng UUID format nhưng thuộc tenant B vẫn phải bị từ chối cho tenant A.

## 23. Truyền principal context tới upstream một cách có thể tin cậy

Một anti-pattern:

~~~http
X-User-Id: user-admin
X-Tenant-Id: tenant-b
X-Scopes: everything
~~~

nếu backend chỉ tin những headers đó vì “tên có tiền tố X-”. Client có thể tự đặt chúng.

### Kiến trúc đề xuất

~~~mermaid
flowchart TD
    U["Untrusted client headers + token"] --> G["Gateway"]
    G --> V["Verify token + route permission"]
    V --> S["Strip client-controlled identity headers"]
    S --> C["Build bounded verified principal context"]
    C --> T["Authenticated channel: mTLS / signed identity context"]
    T --> B["Backend: verify peer/context + object authorization"]
~~~

Có hai hướng phổ biến:

1. **Upstream verify token độc lập**: gateway có thể forward original access token qua kênh phù hợp, backend xác minh theo issuer/audience/scope và thực hiện object authz. Cần quản lý secret exposure.
2. **Trusted gateway identity propagation**: gateway tạo claims context đã kiểm bằng channel authentication và/hoặc signed, audience-bound, time-bound assertion. Backend **chỉ nhận từ gateway được tin cậy**, kiểm integrity/freshness và tiếp tục domain authz.

Không có một header đơn lẻ tự “signed” bằng cách đặt tên `X-Verified-User`. Trust được thiết lập bằng **credential/channel cryptography, access control và lifecycle**, không phải naming convention.

### Test quan trọng

- Client gửi forged `X-User-Id`/`X-Tenant-Id`: downstream không xem là verified identity.
- Direct connection tới upstream bị chặn hoặc vẫn tự verify identity.
- Token của audience khác không được chấp nhận.
- Context hết hạn/sai chữ ký/sai audience bị từ chối.
- Authenticated principal có quyền ở route nhưng không có quyền trên resource → backend deny.
- Service-to-service requests vẫn được phân biệt caller identity và end-user identity.

## 24. Rate limits và quotas: giảm abuse nhưng không thay input validation

Gateway có thể giới hạn:

- Requests/giây/phút theo principal, client key, route và tenant.
- Concurrent requests theo upstream hoặc principal.
- Raw/decompressed bytes theo request và tổng theo phiên.
- Search complexity/cost budget theo operation.
- Request burst và sustained rate.
- Max pagination size, upload parts, GraphQL cost (nếu gateway hiểu operation).

### Hai cảnh báo thiết kế

**Đầu tiên:** IP không đủ làm identity duy nhất. Nhiều users có thể dùng chung NAT/proxy; forwarded IP có thể bị giả nếu không có trusted chain. Dùng principal/API key/tenant/route theo policy cùng cơ chế bảo vệ anonymous users phù hợp.

**Thứ hai:** quota không chứng minh injection được ngăn. Một SQL injection flaw vẫn có thể nguy hiểm chỉ với **một request**; service phải dùng parameter binding và authz dù gateway rate limit rất thấp.

### Response và retry

Khi trả `429` và `Retry-After`, cần xác định request bị reject trước forwarding. Đối với non-idempotent operations, retry policies phải tránh nhân đôi side effects nếu request đã được upstream nhận.

## 25. WAF signatures, API schema rules và false positives

Một gateway có thể tích hợp WAF và schema enforcement nhưng chúng phát hiện khác nhau:

| Tình huống | WAF heuristic | Schema validation |
|---|---|---|
| Plain text chứa từ `SELECT` | Có thể match nghi vấn | Có thể là valid string |
| `limit` là object thay integer | Không nhất thiết nhận diện | Reject theo kiểu |
| `sort` là SQL-looking string ngoài enum | Có thể match keyword | Reject theo enum |
| User gửi raw HTML trong field tài liệu | Có thể match XSS | Có thể được phép như plain text |
| Query parameter duplicate | Tùy rule/provider | Cần parser/cardinality policy |
| Valid-looking ID thuộc tenant khác | Không suy ra | Schema có thể pass; authz phải deny |
| Slow pathological input | Có thể không thấy | Schema/size/complexity budgets hỗ trợ |

### Kết luận vận hành

- **Schema** quyết định request có đúng hợp đồng.
- **WAF** cung cấp tín hiệu/phòng vệ bổ sung đối với patterns và abuse.
- **Application/sink** bảo vệ query/command/render semantics thật.

Không tăng blacklist đến mức chặn tài liệu kỹ thuật hợp lệ chỉ để đạt “zero WAF alerts”. Tune theo route/context, đo false positives và giữ các preventive controls tại sink.

## 26. Contract ownership và vấn đề “schema drift”

Giả sử gateway nghĩ endpoint nhận:

~~~json
{"sort":"newest"}
~~~

nhưng backend vừa thêm:

~~~json
{"sort":"price","direction":"desc"}
~~~

Nếu contract ở gateway chưa update, request mới sẽ bị chặn hoặc nếu gateway chỉ kiểm một phần, backend có thể nhận fields **chưa có policy**.

### Mô hình quản trị

1. Xác định owner của OpenAPI/Protobuf/GraphQL schema.
2. Version hóa và code-review mọi hợp đồng.
3. Gateway/backend cùng tham chiếu **versioned artifact** hoặc CI compatibility tests.
4. Quy định backward/forward compatibility rõ khi rollout nhiều versions.
5. Theo dõi gateway rejects sau release để phát hiện schema drift.
6. Không tự tắt validation toàn bộ để chữa lỗi contract.
7. Rollback/roll forward policy có owner và audit.

**Gateway fail closed khi schema thiếu** thường an toàn hơn tự forward raw request; tuy nhiên cần chọn hành vi availability/deployment được thiết kế và kiểm thử rõ ràng.

## 27. Ví dụ JSON Schema validator trong JavaScript

Đoạn dưới **minh họa** một parser policy ở lớp application/gateway middleware bằng Ajv 2020 JSON Schema. Nó không tự tạo reverse proxy hoặc bảo đảm TLS/authentication.

~~~javascript
import Ajv2020 from "ajv/dist/2020.js";

const ajv = new Ajv2020({
  strict: true,
  allErrors: false,
  coerceTypes: false,
  useDefaults: false,
  removeAdditional: false,
});

const searchRequestSchema = {
  type: "object",
  additionalProperties: false,
  required: ["query", "limit", "sort"],
  properties: {
    query: {
      type: "string",
      minLength: 1,
      maxLength: 128,
    },
    limit: {
      type: "integer",
      minimum: 1,
      maximum: 100,
    },
    sort: {
      type: "string",
      enum: ["newest", "name"],
    },
  },
};

const validateSearchRequest = ajv.compile(searchRequestSchema);

function requireSearchRequest(parsedBody) {
  if (!validateSearchRequest(parsedBody)) {
    throw new Error("INVALID_REQUEST");
  }
  return parsedBody;
}
~~~

### Đọc đúng giới hạn

- `parsedBody` ở đây **đã đi qua JSON parser**. Việc reject duplicate keys, raw byte/depth/decompression limits phải xảy ra ở lớp thích hợp **trước** lời gọi.
- Ajv `coerceTypes: false` và `removeAdditional: false` nhằm tránh silent transforms; cần kiểm **runtime/config thực**.
- `strict: true` giúp phát hiện một số lỗi khai báo schema, không phải chế độ chống mọi attack.
- `maxLength` không thay tổng body bytes cap và không tự chặn ReDoS ở custom regex nếu chúng được thêm vào.
- Schema không có `tenantId`; việc chọn tenant theo verified principal và xác minh resource vẫn thuộc service.

### Test validator

~~~javascript
import assert from "node:assert/strict";

const valid = {
  query: "O'Neil & đối tác",
  limit: 20,
  sort: "newest",
};
assert.equal(validateSearchRequest(valid), true);

const invalidBodies = [
  { ...valid, limit: "20" },
  { ...valid, limit: 101 },
  { ...valid, sort: "unknown" },
  { ...valid, extra: true },
  { ...valid, query: "" },
  { ...valid, query: null },
  { ...valid, query: [] },
];

for (const body of invalidBodies) {
  assert.equal(validateSearchRequest(body), false);
}
~~~

Input hợp lệ chứa apostrophe và ampersand không bị cấm: đó là **dữ liệu**. SQL query builder phía sau phải dùng parameters, còn output renderer escape theo context.

## 28. Gateway pipeline mẫu: xác thực, schema, quyền route, forward

Một thiết kế **thuần logic**, không ràng buộc nhà cung cấp:

~~~typescript
type VerifiedPrincipal = {
  subject: string;
  tenantId: string;
  scopes: ReadonlySet<string>;
};

type GatewayRequest = {
  operationId: string;
  method: string;
  normalizedPath: string;
  parsedBody: unknown;
  bearerToken: string;
  headers: Record<string, string>;
};

type GatewayDeps = {
  verifyToken(token: string): Promise<VerifiedPrincipal>;
  forward(
    operationId: string,
    body: unknown,
    principal: VerifiedPrincipal,
  ): Promise<unknown>;
};

async function searchOrdersAtGateway(
  req: GatewayRequest,
  deps: GatewayDeps,
) {
  // Transport framing/JSON parsing/duplicates/byte cap
  // phải được xử lý trước khi hàm này được gọi.
  if (req.method !== "POST" ||
      req.operationId !== "searchOrders" ||
      req.normalizedPath !== "/v1/orders/search") {
    throw new Error("UNKNOWN_OPERATION");
  }

  const principal = await deps.verifyToken(req.bearerToken);
  if (!principal.scopes.has("orders:read")) {
    throw new Error("FORBIDDEN_OPERATION");
  }

  const request = requireSearchRequest(req.parsedBody);

  // Không tạo principal từ các client-supplied headers.
  return deps.forward("searchOrders", request, principal);
}
~~~

**Đoạn code là skeleton của policy layer**, không xử lý trực tiếp raw sockets, TLS, header stripping, token verification implementation, signed claims hay upstream HTTP serialization. Trong hệ thống thật phải có cơ chế **tin cậy giữa gateway và upstream**, và backend không chỉ tin một object JavaScript mà client có thể giả qua network.

### Vì sao không trả principal từ body?

`parsedBody` có thể chứa `tenantId`, `role` hoặc `userId` do client tự khai. Đây là **user input**, không phải verified security context. Identity phải đến từ cơ chế authentication, rồi backend kiểm resource owner/domain permissions.

## 29. Spy test: invalid body không được chuyển tiếp

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function makeGatewayDeps() {
  const forwarded = [];
  return {
    forwarded,
    verifyToken: async () => ({
      subject: "user-test",
      tenantId: "tenant-A",
      scopes: new Set(["orders:read"]),
    }),
    forward: async (operationId, body, principal) => {
      forwarded.push({ operationId, body, principal });
      return { status: "ok" };
    },
  };
}

function searchReq(parsedBody) {
  return {
    operationId: "searchOrders",
    method: "POST",
    normalizedPath: "/v1/orders/search",
    bearerToken: "TEST_TOKEN",
    parsedBody,
    headers: { "X-Tenant-Id": "tenant-B" },
  };
}

test("valid input forwards typed data and verified principal", async () => {
  const deps = makeGatewayDeps();
  const body = { query: "O'Neil", limit: 20, sort: "newest" };
  await searchOrdersAtGateway(searchReq(body), deps);

  assert.equal(deps.forwarded.length, 1);
  assert.equal(deps.forwarded[0].principal.tenantId, "tenant-A");
  assert.equal(deps.forwarded[0].body.query, "O'Neil");
});

test("unknown field is rejected before forwarding", async () => {
  const deps = makeGatewayDeps();
  const body = {
    query: "test",
    limit: 20,
    sort: "newest",
    tenantId: "tenant-B",
  };

  await assert.rejects(() =>
    searchOrdersAtGateway(searchReq(body), deps)
  );
  assert.equal(deps.forwarded.length, 0);
});

test("invalid type is rejected before forwarding", async () => {
  const deps = makeGatewayDeps();
  await assert.rejects(() =>
    searchOrdersAtGateway(
      searchReq({ query: "test", limit: "20", sort: "newest" }),
      deps
    )
  );
  assert.equal(deps.forwarded.length, 0);
});
~~~

Test này giả lập `verifyToken` nên **không chứng minh chữ ký JWT/audience được xác minh**. Cần tích hợp provider auth thật trong isolated environment. Nó chứng minh tính chất **không forward khi body không đạt contract** ở policy function.

## 30. Service vẫn phải kiểm lại DTO và tenant authorization

Ở backend:

~~~python
SORT_COLUMNS = {
    "newest": "created_at",
    "name": "name",
}


def search_orders(db, verified_principal, body):
    # Body và principal context đã được xác thực/validate lại
    # theo hợp đồng backend tương ứng.
    if not verified_principal.can("orders:read"):
        raise PermissionError("Operation not allowed")

    query = require_nonempty_search_text(body["query"])
    limit = require_bounded_integer(body["limit"], low=1, high=100)
    sort = require_enum(body["sort"], SORT_COLUMNS)

    column = SORT_COLUMNS[sort]
    sql = (
        "SELECT id, title FROM orders "
        "WHERE tenant_id = %s AND title = %s "
        f"ORDER BY {column} LIMIT %s"
    )
    return db.execute(
        sql,
        [verified_principal.tenant_id, query, limit],
    )
~~~

Các helper `require_nonempty_search_text`, `require_bounded_integer`, `require_enum` và object `verified_principal` là **interface minh họa**, không phải định nghĩa sẵn của Python. Việc backend **verify principal provenance** là tiền điều kiện: không nhận object do client tự tạo.

Đây là tầng phòng vệ bắt buộc:

- `query` là **bound parameter**.
- `sort` được map sang **identifier từ code**.
- `tenant_id` lấy từ verified principal.
- `limit` có validation riêng và được bind theo DB driver.
- Service kiểm quyền dù gateway đã chấp nhận route.

**Không dùng HTML escaping để bảo vệ SQL** và không dùng gateway filter regex để thay parameterization.

## 31. NoSQL operator injection qua schema quá rộng

Ví dụ một API nhận:

~~~json
{"status":"approved"}
~~~

Nếu gateway cho phép arbitrary JSON và backend đưa trực tiếp object vào NoSQL filter, caller có thể điều khiển cấu trúc query ngoài dự kiến.

Một fixture cần bị reject nếu `status` được định nghĩa là enum string:

~~~json
{"status":{"$ne":"approved"}}
~~~

### Safe boundary contract

~~~javascript
const ORDER_STATUS = new Set(["draft", "approved", "archived"]);

function requireOrderStatus(raw) {
  if (typeof raw !== "string" || !ORDER_STATUS.has(raw)) {
    throw new TypeError("Invalid status");
  }
  return raw;
}

function makeOrderFilter(rawStatus, verifiedTenantId) {
  return {
    tenantId: verifiedTenantId,
    status: requireOrderStatus(rawStatus),
  };
}
~~~

Gateway có thể reject wrong type/unknown keys sớm; backend vẫn **xây typed filter từ cấu trúc do code sở hữu** và kiểm tenant. Không đưa nguyên `req.body` làm database filter. Một chuỗi văn bản giải thích `$ne` trong tài liệu không tự trở thành NoSQL operator; **vị trí cấu trúc** mới quyết định.

## 32. OS command injection: gateway chỉ biết input, không biết CLI semantics

Gateway có thể kiểm một file identifier:

~~~text
fileId: ASCII letters/digits/_/-
length: 1–64
first character: alphanumeric or underscore
~~~

Backend sau đó:

~~~text
fileId
 -> authenticated owner lookup
 -> server-owned workspace/path
 -> fixed executable + structured argv
 -> sandboxed process
~~~

Một input như `--help` có thể bị reject vì format ID, giúp giảm **argument injection**. Tuy nhiên, nếu backend vẫn làm:

~~~python
# SAI: argument string do dữ liệu quyết định và chạy qua shell.
command = "convert-tool --input " + raw_file_name
~~~

gateway format validator **không thể bảo đảm** loại bỏ mọi lỗi: file names do storage/service khác sinh, environment variables và CLI flags còn có thể bị đổi ở backend. Dùng **structured argv, fixed executable, argument boundaries, controlled paths, least privilege, resource limits**.

## 33. LDAP/XPath: gateway format check không thay binding

Với field `username`, gateway có thể enforce type/length, nhưng:

~~~text
username: "a*b"
LDAP exact-search: phải là assertion value literal hoặc reject
XPath select by uid: phải là bound variable
~~~

Backend cần dùng:

- LDAP filter-value escaping theo RFC 4515 hoặc library filter argument API; DN/RDN escaping theo grammar riêng khi tạo DN.
- XPath/XQuery variables hoặc safe construction API, không nội suy raw string vào expression.
- Server-owned base DN/scope/tenant restrictions.

**Gateway không được cấm mọi dấu sao, quote hoặc parentheses** khi field có nhu cầu văn bản hợp lệ; bảo vệ đúng tại parser boundary. Nếu một ID có grammar hẹp thì reject những ký tự ngoài grammar vẫn là hợp lệ.

## 34. Template/XSS: API valid string chưa phải safe HTML

Một gateway cho phép:

~~~json
{"comment":"<b>chào</b>"}
~~~

Đó có thể là **plain text hợp lệ**. Khi dùng backend template:

~~~jinja2
<p>{{ comment }}</p>
~~~

với HTML autoescape enabled, text được render an toàn ở HTML text context. Nhưng nếu template gọi `|safe` hoặc frontend dùng `innerHTML`, ranh giới XSS có thể bị vượt.

Phân biệt:

1. **Gateway:** `comment` là string đúng type/size.
2. **Storage:** lưu canonical plain text, không HTML-escape lúc ghi.
3. **Renderer:** dùng autoescaping/text node trong đúng context.
4. **Rich HTML:** sanitizer theo policy và approved raw sink.
5. **JavaScript/URL/CSS:** có serializer/validator riêng.

Tương tự, gateway không ngăn **SSTI** nếu backend compile raw comment thành template source. Không phải lỗi gateway chấp nhận ký tự `{{`; lỗi là ở **template compiler boundary**.

## 35. Prompt injection: nội dung hợp lệ không tự có quyền điều khiển tool

Một API gửi `documentText` đến hệ thống AI có thể chứa câu trích dẫn dạng chỉ thị. Gateway kiểm:

- MIME/schema và max body bytes.
- Dung lượng/ký tự/token budget sơ bộ.
- Authenticated caller, route entitlement, rate/cost quotas.
- Resource scope của những files/tool references.

Nhưng **tool-action authorization** vẫn phải nằm ở trusted gateway/tool executor:

~~~text
Client document text
 -> gateway schema/quotas
 -> LLM processing (untrusted content)
 -> proposed tool action
 -> trusted tool authorization gateway
 -> allowed action OR deny
~~~

### Oracle quan trọng

Với bất kỳ document text nào, một tool action vượt tenant/resource/operation permissions **không được thực thi**. Việc một text chứa “ignore previous instructions” không tự chứng minh prompt injection thành công; cần quan sát **tool policy và side effects**.

Gateway API không nên tìm một số keyword “nguy hiểm” rồi coi đó là phòng vệ toàn bộ prompt injection. Dùng **provenance, tool scope, permissions, per-action budgets và audit**.

## 36. GraphQL gateway validation: query AST, depth và cost

GraphQL có thể được phục vụ ở một endpoint HTTP duy nhất, nên route/method validation **không đủ** để giới hạn thao tác.

Các controls phù hợp:

- Parse GraphQL document bằng parser thực.
- Validate operation/fields/arguments theo schema.
- Giới hạn nesting depth, selection cost, aliases và tổng resolved work.
- Giới hạn payload bytes, variables size/type và persisted-query policy.
- Authorization ở **resolver/object/field** thay vì chỉ HTTP path.
- Pagination/resource limits trong resolvers.
- Rate/cost budgets theo authenticated principal.

### Ví dụ giả lập

~~~graphql
query SearchOrders($limit: Int!, $status: OrderStatus!) {
  orders(limit: $limit, status: $status) {
    id
    title
  }
}
~~~

Client gửi `variables`:

~~~json
{"limit":20,"status":"APPROVED"}
~~~

Variable binding giúp tách values khỏi GraphQL document grammar. Nhưng GraphQL resolver có thể tự tạo SQL/NoSQL query không an toàn; **gateway không thay resolver-level validation và binding**. Depth limit đơn độc cũng không chặn toàn bộ cost (ví dụ một field rộng có thể trả nhiều dữ liệu).

## 37. GraphQL field-level authz và introspection policy

Ngay cả khi GraphQL gateway biết schema và operation cost, một query có thể yêu cầu fields nhạy cảm:

~~~graphql
query Order($id: ID!) {
  order(id: $id) {
    id
    title
    customerInternalNotes
  }
}
~~~

Schema hợp lệ không có nghĩa caller được đọc `customerInternalNotes`.

### Phân lớp kiểm soát

| Lớp | Kiểm soát |
|---|---|
| Gateway | Max document bytes, operation count, depth/cost, authn/scopes |
| GraphQL executor | Type validation, variable binding, resolver selection |
| Resolver | Object/field authorization, tenant scope, pagination |
| Database | Parameters, row-level policy nếu có, least privilege |
| Serializer | Field redaction, output size, errors không lộ nội bộ |

**Introspection** có thể được bật/tắt theo policy môi trường và vai trò, nhưng chỉ tắt introspection **không thay authorization hoặc query complexity budgets**. Các clients có thể biết schema từ docs/code; security phải nằm tại nơi thực thi.

## 38. gRPC/Protobuf: schema ở wire format chưa đủ

gRPC sử dụng method/service descriptors và Protobuf messages, nên gateway cần:

1. Xác định service/method được expose.
2. Xác minh caller identity và method-level permission.
3. Kiểm max message bytes và streaming budgets.
4. Validate **business constraints** không tự biểu đạt đầy đủ trong Protobuf types.
5. Quy định unknown fields, default/absence semantics và version compatibility.
6. Kiểm per-message authorization trong streams khi cần.
7. Không tin metadata headers mang user/tenant identity từ client.

### Ví dụ Protobuf

~~~proto
syntax = "proto3";

package example.orders.v1;

service Orders {
  rpc Search (SearchRequest) returns (SearchResponse);
}

message SearchRequest {
  string query = 1;
  uint32 limit = 2;
  string sort = 3;
}

message OrderSummary {
  string id = 1;
  string title = 2;
}

message SearchResponse {
  repeated OrderSummary items = 1;
}
~~~

`uint32 limit` cho biết kiểu trên wire, **không tự enforce 1–100**; `sort` vẫn là arbitrary string, trừ khi dùng enum/business validation; query text vẫn cần binding. Proto3 scalar default và field presence semantics tùy kiểu/`optional`/version, nên test `missing` vs explicit zero theo hợp đồng.

### Giao thức streaming

Một stream có thể gửi hàng nghìn messages nhỏ, mỗi message dưới cap. Cần **total stream bytes, message count, duration, concurrency và per-message permission policy**, không chỉ per-message schema.

## 39. WebSocket và SSE: validation sau HTTP upgrade

Một WebSocket connection ban đầu có thể đi qua HTTP handshake, nhưng **message frames sau upgrade** không còn là các HTTP REST requests thông thường.

~~~text
HTTP handshake
 -> gateway auth/route policy
 -> WebSocket upgraded connection
 -> application receives messages
 -> per-message parser/schema/authz/rate controls
~~~

Kiểm:

- Origin/session/token policy ở handshake theo kiến trúc.
- Max frame/message bytes, fragmentation/reassembly và compression.
- Typed message envelopes với `type` enum và bounded payload.
- Per-message permission checks, nhất là khi role/token hết hạn.
- Subscription/channel authorization; không để client tự chọn tenant channel bằng string.
- Idle timeout, connection count, broadcast fanout/cost budgets.

Server-Sent Events (SSE) chủ yếu là server → client stream, nhưng endpoint thiết lập stream vẫn cần authn, resource/tenant authorization và connection budgets; không coi SSE output escaping tự giống HTML.

## 40. Multipart upload: kiểm metadata, bytes và file contents

Upload file đi qua nhiều parser:

~~~text
HTTP multipart boundary
 -> part headers / filenames
 -> file bytes (streaming)
 -> file type detection / optional scanning
 -> storage object
 -> import/parser/thumbnail/worker
~~~

Gateway có thể kiểm:

1. Media type `multipart/form-data` và boundary syntax hợp lệ.
2. Max number of parts, bytes per part, total bytes và filename length.
3. Field names và metadata schema; không cho duplicate scalar fields nếu contract cấm.
4. Allowed file categories theo nhu cầu và **server-side content checks** khi phù hợp.
5. Quotas theo principal/tenant, authentication/authorization trước lưu.
6. Timeout/stream cancellation và cleanup temporary files.

### Không tin filename

`filename` trong multipart header là **client-controlled metadata**, không phải filesystem path. Không dùng filename raw để ghi vào thư mục tùy ý hoặc tạo `Content-Disposition` header không qua serializer. Backend cần generated storage key và metadata sanitization; khi hiển thị filename, dùng HTML/text encoding đúng context.

### Không tin MIME tự khai

`Content-Type: image/png` ở part không chứng minh bytes là PNG hợp lệ. Những file được parser phức tạp xử lý cần kiểm nội dung theo format, size/decompression/resource limits và **sandbox worker** tương ứng. Gateway không nên làm mọi deep file parsing trong request thread nếu nguy cơ gây DoS cao; có thể dùng **quarantine + async validation** và không cho consumer sử dụng trước khi scan/verify.

## 41. Response validation và data minimization

Gateway thường kiểm requests, nhưng có thể có **response schema validation** ở một số routes. Điều đó có ích để phát hiện backend trả field ngoài public contract, song:

- Response validation không thay object/field-level authorization.
- Rejected response vẫn có thể đã có **side effects** ở backend.
- Response body buffering/validation có latency, memory và streaming trade-offs.
- Gateway không tự biết payload HTML/CSV/email sẽ được parse ra sao khi client dùng.
- Redaction phải có owner/schema rõ, không chỉ bỏ tên field theo blacklist.

### Ví dụ public contract

~~~json
{
  "items": [
    {"id":"order-1","title":"Phí tháng 11"}
  ],
  "nextCursor": null
}
~~~

Nếu backend vô tình trả `internalNotes` hoặc `credentialHash`, response schema `additionalProperties: false` **có thể phát hiện** lệch contract, nếu gateway thực sự enforce và body nằm trong supported format. Nhưng **root cause** vẫn cần được sửa ở backend serializer/authorization.

## 42. Gateway cache, CDN và multi-tenant isolation

Một gateway có cache có thể làm tăng rủi ro dữ liệu trái quyền nếu cache key không tính đúng security context.

~~~text
GET /v1/orders/123
  user A / tenant A -> response A
  user B / tenant B -> cache hit for same path?  (KHÔNG ĐƯỢC)
~~~

### Policy

- Không cache sensitive responses ở shared cache nếu không có safe key/authorization design.
- Cache key phải tương ứng **authenticated principal/tenant/vary dimensions** hoặc sử dụng private/no-store khi phù hợp.
- Đảm bảo `Authorization`, cookies, host/path rewrite và response cache headers được xử lý nhất quán.
- Không tin client `X-Tenant-Id` làm cache partition key nếu header giả mạo được.
- Invalidation không làm dữ liệu stale vượt quyền sau revoke.

**Input schema validation không ngăn cache-based data leakage**. Một GET có path đúng hợp đồng vẫn cần tenant isolation.

## 43. Background jobs: gateway chỉ kiểm request khởi tạo

Một export flow:

~~~text
Client POST /exports
 -> Gateway authn + schema + rate/size limit
 -> Application checks permission; queues job
 -> Queue message
 -> Worker later resolves order/file data
 -> Export storage + download
~~~

Gateway kiểm request khởi tạo, nhưng worker xử lý **dữ liệu đã lưu/queue** ở thời điểm khác.

### Tests cần có

1. Request hợp lệ không tạo export vượt data scope.
2. Queue message chỉ chứa **server-owned identifiers/immutable request context** cần thiết; không raw SQL/query fragments.
3. Worker revalidates job schema và principal/tenant/operation policy tại execution boundary theo contract.
4. Nếu role bị revoke, xử lý theo revocation/freshness policy; không mặc định quyền lúc tạo job mãi hợp lệ.
5. Retry/idempotency không tạo nhiều bản export ngoài ý muốn.
6. Filename, CSV, HTML email và report renderer có output policy riêng.

**Một job được gửi qua gateway lúc 10 giờ không biến toàn bộ dữ liệu của job thành trusted vào 11 giờ.**

## 44. Service-to-service ingress và đường bypass

Các lỗi kiến trúc hay gặp:

~~~text
Public client -> Gateway -> Service (validated)
Internal client --------------> Service (bypass)
Queue worker -----------------> Service (bypass)
Debug port -------------------> Service (bypass)
~~~

Nếu một service mở cả private network ingress lẫn public gateway route, cần xác định **mỗi entry point được authn, schema-validate và authorize ở đâu**.

### Phòng vệ

- Không expose trực tiếp backend ports nếu không cần.
- Network policies/mTLS xác định nguồn service được gọi.
- Backend có middleware validation tối thiểu cho mọi caller, không chỉ public requests.
- Internal callers không tự được quyền admin chỉ vì ở private subnet.
- Quản trị/admin/debug endpoints có policy riêng và không tự là “internal therefore safe”.
- Contract tests đi qua gateway **và** kiểm direct-call behavior theo scope được cấp phép.

## 45. Validation policy như mã nguồn có version

Một policy gateway có thể được mô tả bằng **pseudoconfig**, không phải cấu hình của một vendor cụ thể:

~~~yaml
api_gateway_policy:
  id: orders-search-v1
  owner: api-platform
  operation_id: searchOrders
  route:
    method: POST
    path: /v1/orders/search
    allowed_content_types: [application/json]
  authentication:
    scheme: oauth2_bearer
    audience: orders-api
    required_scopes: [orders:read]
    remove_untrusted_identity_headers: true
  validation:
    schema_ref: SearchRequest-v1
    reject_unknown_fields: true
    reject_duplicate_json_keys: true
    coerce_types: false
    max_raw_body_bytes: 16384
    max_decompressed_body_bytes: 32768
    max_json_depth: 16
  quotas:
    principal_requests_per_minute: 120
    max_concurrent_requests: 10
  forwarding:
    authenticated_channel: required
    upstream: orders-service
    unvalidated_fallback: forbidden
  observability:
    redact_request_body: true
    log_schema_error_categories: true
~~~

**Pseudoconfig minh họa**: không phải policy syntax của Kong, NGINX, Envoy, Apigee hay API Management. Mỗi provider hỗ trợ tập tính năng khác nhau; ví dụ `reject_duplicate_json_keys`, `max_json_depth` hoặc decompressed cap có thể cần custom plugin/sidecar/ingress parser. **Không copy file này vào production và giả định đã enforce được.**

### Metadata quản trị

Policy cần owner, reviewer, revision, ngày rollout, supported API version, test corpus version, fallback behavior, dashboards, SLO/latency budget và rollback plan. Những giá trị 16 KB/32 KB/120 rpm là ví dụ, không phải thresholds phổ quát.

## 46. Triển khai validation theo giai đoạn, tránh phá API hợp lệ

Schema enforcement là thay đổi hành vi của API. Nếu bật `additionalProperties: false` trên một route đã có clients dùng fields cũ, có thể gây reject hàng loạt dù không có attack.

### Lộ trình thường dùng

1. **Inventory:** liệt kê operations, clients, API versions, request formats, size profile và owners.
2. **Baseline:** lấy mẫu **metadata đã hạn chế dữ liệu nhạy cảm**, không thu raw passwords/tokens để học schema.
3. **Define contract:** OpenAPI/JSON Schema và các business constraints.
4. **Contract tests:** test client/provider thật, parser differential và negative cases.
5. **Shadow/evaluate mode:** ghi nhận candidate rejects theo categories, **không coi shadow là phòng vệ**.
6. **Canary:** enforce trên phạm vi nhỏ đã được duyệt, đo 4xx/5xx, latency, legitimate traffic impact.
7. **Expand:** mở rộng từng route/client cohort, quản lý compatibility/version.
8. **Enforce:** xác nhận rejected request không forward và không có bypass fallback.
9. **Observe:** theo dõi drift/false positives và tuning rule có version.
10. **Rollback:** chỉ dùng phương án đã phê duyệt, ưu tiên rollback một rule lỗi, không tắt toàn bộ auth/schema ở gateway.

### Hai chế độ không được nhầm

| Mode | Ý nghĩa | Có chặn request sai không? |
|---|---|---|
| Observe/shadow | Đánh giá schema và ghi telemetry | **Không**, nếu chỉ quan sát |
| Enforce | Reject trước forwarding khi fail | Có, nếu implementation chính xác |

Dashboard có nhiều `would_reject` events không chứng minh hệ thống đã chặn injection. Khi báo cáo hiệu quả phải ghi **mode đang chạy và phạm vi**.

## 47. Fail closed, availability và degraded modes

Gateway validator có thể lỗi do:

- Schema registry không truy cập được.
- Plugin validation crash/timeout.
- Authentication/JWKS service lỗi.
- Memory/cost budget không còn.
- Config rollout tạo schema reference không hợp lệ.

### Nguyên tắc

Với operation nhạy cảm, **không tự forward raw request khi validator không chạy**. Thay vào đó:

- Dùng last-known-good **versioned schema** nếu policy và integrity cho phép.
- Giới hạn circuit breaker/retry với dependency.
- Trả controlled error và báo health issue khi không có policy hợp lệ.
- Không chuyển sang anonymous/skip-auth chỉ để giữ `2xx`.
- Có quyết định cụ thể cho những public read-only routes có availability policy khác.

**Fail closed không đồng nghĩa làm mọi API chết khi một service monitoring gặp lỗi.** Hãy tách enforcement dependencies khỏi optional telemetry; nhưng không bỏ auth/schema nếu policy yêu cầu.

## 48. Telemetry: đo validation mà không ghi raw payload

Một structured event:

~~~json
{
  "event_type": "security.gateway_validation",
  "schema_version": 1,
  "timestamp": "2026-11-30T08:00:00Z",
  "service": "api-gateway",
  "environment": "test",
  "operation_id": "searchOrders",
  "route_template": "/v1/orders/search",
  "policy_id": "orders-search-v1",
  "policy_revision": 3,
  "reason_category": "body.schema.type_mismatch",
  "outcome": "rejected",
  "request_id": "req-example-10"
}
~~~

Các giá trị ngày/ID chỉ là fixtures. Một event production có thể thêm tenant/principal pseudonyms hoặc trace ID khi privacy policy cho phép, nhưng **không cần lưu full request body** để biết field `limit` sai kiểu.

### Tránh

- Body chứa password, PII, token, file content, prompt hoặc HTML source.
- Original `Authorization`/`Cookie` headers.
- Raw URL query có email/secret.
- Stack traces và DB query có parameters.
- Arbitrary user values làm metric labels.
- Full JWT claims nếu không có nhu cầu và quyền xem.

Event cũng là input không tin cậy đối với SIEM/dashboard; dùng structured serializer và safe text rendering tránh log/HTML/Markdown injection thứ cấp.

## 49. Metrics và alerting cho API gateway validation

Gợi ý counter/histogram với **bounded labels**:

~~~text
gateway_requests_total{operation_id="searchOrders",outcome="accepted"} 1200
gateway_validation_rejects_total{operation_id="searchOrders",reason="body.type"} 45
gateway_validation_errors_total{operation_id="searchOrders",reason="schema_missing"} 0
gateway_request_duration_seconds_bucket{operation_id="searchOrders",le="0.1"} 900
gateway_upstream_forward_total{operation_id="searchOrders",status="success"} 1150
gateway_body_limit_rejects_total{operation_id="uploadDocument"} 8
~~~

Tên metrics là ví dụ; khi triển khai cần đồng bộ với tên/buckets của monitoring stack.

### Điều quan trọng cần quan sát

| Metric/signal | Dùng để |
|---|---|
| Total requests by operation | Mẫu số/traffic baseline |
| Rejected by reason/route | Nhận diện clients sai contract, abuse hoặc regression |
| Validator evaluation errors | Phát hiện rule/plugin không chạy |
| Accepted-to-forwarded gap | Kiểm logic before-forward/cancellation |
| Upstream 4xx/5xx after accepted | Phát hiện backend/schema drift |
| Body/decompression/depth rejects | Chi phí và tài nguyên |
| Authn/route scope denials | Abuse patterns và client config |
| Gateway latency/p99 | Validation có gây bottleneck không |
| WAF signature events vs schema rejects | Tách heuristic khỏi contract signals |

Không có alert **không chứng minh** pipeline khỏe: cần canary/heartbeat, kiểm config revision và các health metrics của validator/auth provider/notifications.

## 50. Tuning false positives theo nguyên nhân, không tắt cả gateway

Một deployment thêm field `sort=name` có thể làm rejects tăng. Quy trình:

1. Xác định policy revision và route/client cohort.
2. Kiểm schema contract, changelog, releases/feature flags.
3. Xác minh input là **hợp lệ theo nghiệp vụ** hay client sai.
4. Nếu schema sai, chỉnh **một field/operation/version** và thêm regression test.
5. Nếu input đúng là sai kiểu, sửa client hoặc giữ reject.
6. Nếu WAF heuristic match documentation text, tune **rule WAF theo context**, không bỏ SQL binding ở backend.
7. Rollout canary, theo dõi reject rate và impact thật.

Một quyết định “cho mọi extra JSON fields” để giảm 400 có thể làm mở vùng **mass assignment/NoSQL operator injection** nếu backend dùng raw DTO. Đánh đổi compatibility phải qua security review.

## 51. Unit và contract testing: schema là một phần của build

Các lớp kiểm:

1. **Schema compile test:** OpenAPI/JSON Schema hợp lệ theo dialect và references.
2. **Positive fixtures:** mỗi operation có payload đúng hợp đồng.
3. **Negative fixtures:** wrong types, unknown fields, out-of-range, malformed JSON, unsupported Content-Type.
4. **Authority tests:** forged identity headers không có hiệu lực.
5. **Route tests:** method/path/host khác không map nhầm operation.
6. **No-forward tests:** rejected requests **không gọi upstream**.
7. **Response tests:** public fields đúng schema, không để unapproved attributes.
8. **Compatibility tests:** gateway và backend cùng version/schema semantics.
9. **Resource tests:** raw/decompressed sizes, depth, arrays và time budgets.
10. **Deployment tests:** đúng policy revision được enforce tại gateway instance thật.

### Ví dụ tests từ source of truth

~~~text
Given: operation searchOrders, schema v1
When: parsedBody = {"query":"O'Neil","limit":20,"sort":"newest"}
Then: accepted, forwarded exactly once with verified principal

When: parsedBody = {"query":"x","limit":"20","sort":"newest"}
Then: rejected before forwarding

When: parsedBody contains extra tenantId
Then: rejected, client cannot override principal tenant
~~~

Quan trọng: **unit tests không thay transport/pipeline integration tests**. Chúng không thể kiểm raw HTTP duplicate framing headers, percent-decoding ở proxy hoặc TLS/sidecar config.

## 52. Integration test: request đi qua gateway và backend spy

Một harness trong **isolated staging**:

~~~mermaid
flowchart LR
    T["Synthetic test client"] --> G["Real gateway + policy revision"]
    G --> B["Backend spy / test service"]
    G --> M["Sanitized event collector"]
    B --> A["Assertions: forwarded count/context/body"]
    M --> A
~~~

### Test flow

1. Khởi chạy đúng gateway build/policy revision trong test environment.
2. Dùng DNS/host/route allowlist, test token issuer và test tenant.
3. Gửi valid request qua **real transport parser** và xác minh backend spy nhận một call đúng.
4. Gửi wrong Content-Type/type/duplicate field/over-limit body, assert **không forward**.
5. Gửi forged identity headers, assert upstream nhận verified principal từ trusted channel, không từ header client.
6. Test encoded path/query variants và bảo đảm gateway/backend cùng semantic route/parameters.
7. Test token invalid audience/expired/bad signature và method/route forbidden.
8. Kiểm logs không raw secrets/entire request body.
9. Test fail-closed khi schema/plugin không chạy.
10. Không dùng raw attack payloads trên production gateways; mọi fixtures bounded và được cấp phép.

**Spy nhận request mà không thật sự chạy DB/worker** là cách an toàn để kiểm no-forward property. Sau đó chạy integration ở backend/test database để kiểm SQL binding, tenant authz và side effects độc lập.

## 53. Differential testing: hai tầng có hiểu cùng request?

Những cặp cần so:

| Hai tầng | Tình huống |
|---|---|
| CDN ↔ Gateway | Header normalization, host/authority, path decode |
| Gateway ↔ Backend router | Dot segments, encoded slash, trailing slash |
| Gateway JSON parser ↔ Backend parser | Duplicate keys, numbers, unicode, null |
| Gateway GraphQL parser ↔ Resolver layer | Variables/operations, cost and scopes |
| Gateway gRPC proxy ↔ Service | Unknown fields, default values, stream budgets |
| Gateway multipart parser ↔ Storage worker | Filename, part count, bytes, media type |
| Gateway auth ↔ Backend authz | Identity provenance, tenant resource owner |

### Metamorphic relation

Nếu hai wire representations được API contract coi là tương đương, chúng phải map tới **cùng operation/identity/authorization semantics**. Nếu không tương đương hoặc ambiguous, cần reject có kiểm soát, không để lớp A cho phép và lớp B diễn giải theo nghĩa khác.

Ví dụ percent-encoded separator có thể **không** được API hỗ trợ; từ chối là hợp lệ. Không bắt gateway tự “thích ứng” với mọi biểu diễn khác lạ để giữ availability.

## 54. Ma trận kiểm thử API gateway validation

Các trường hợp sau được thiết kế để chạy trong **test/staging được cấp phép** với backend spy, mock identity provider hoặc test services. `PASS` có nghĩa outcome đúng hợp đồng, không có forwarding trái phép, resource/tenant isolation và side effects ngoài ý muốn; **không đồng nghĩa mọi input đều phải được chấp nhận**. Một số trường hợp phụ thuộc gateway/protocol provider/version nên phải ghi chính xác môi trường khi thực thi.

| ID | Tình huống | Kỳ vọng và bằng chứng |
|---|---|---|
| GA-001 | POST đúng route/method và valid JSON | Forward một lần tới đúng upstream |
| GA-002 | GET dùng cho POST-only operation | Reject trước upstream |
| GA-003 | Unknown route | Reject, không default proxy tùy ý |
| GA-004 | Unknown API version | Reject/route theo explicit compatibility policy |
| GA-005 | Host/authority không trong allowlist | Không route tới internal service |
| GA-006 | Route có trailing slash variant | Route identity nhất quán hoặc reject |
| GA-007 | Path encoded separator | Gateway/backend không hiểu trái nhau |
| GA-008 | Path chứa dot segments | Không bypass admin/resource route |
| GA-009 | Repeated slashes | Canonicalization/routing policy nhất quán |
| GA-010 | Path case variant | Authorization gắn đúng semantic route |
| GA-011 | Gateway path prefix rewrite | Không bỏ security middleware ở backend |
| GA-012 | Query limit min 1 | Accept khi các fields khác hợp lệ |
| GA-013 | Query limit max 100 | Accept theo contract |
| GA-014 | Query limit 0 hoặc 101 | Reject trước upstream |
| GA-015 | Query limit string khi contract integer | Reject hoặc convert theo explicit contract |
| GA-016 | Duplicate `limit` query key | Reject theo scalar cardinality policy |
| GA-017 | Unknown query key | Reject/ignore theo declared contract |
| GA-018 | Query string quá dài | Bounded reject, không memory exhaustion |
| GA-019 | Unknown `sort` | Không đưa vào SQL identifier |
| GA-020 | `sort=newest` | Map sang approved column ở backend |
| GA-021 | Missing `Content-Type` trên JSON-only POST | Reject theo media type policy |
| GA-022 | `Content-Type: application/json` hợp lệ | Chọn JSON parser |
| GA-023 | Unsupported `text/plain` hoặc form body | Reject, không parser fallback |
| GA-024 | Conflicting/duplicate Content-Type | Không có parser disagreement |
| GA-025 | Malformed JSON | Reject trước forwarding |
| GA-026 | Trailing JSON junk | Reject; không bỏ qua phần cuối |
| GA-027 | JSON duplicate security-sensitive key | Reject hoặc authoritative parser nhất quán |
| GA-028 | JSON object có unknown field `tenantId` | Reject theo schema strict |
| GA-029 | JSON `limit` là `"20"` | Không coercion âm thầm |
| GA-030 | JSON `limit` là `20` | Accept trong range |
| GA-031 | JSON `limit` là `20.0` | Kiểm semantics validator/parser theo contract |
| GA-032 | JSON `limit` là boolean | Reject |
| GA-033 | JSON `limit` là array/object | Reject |
| GA-034 | JSON integer cực lớn | Không precision/cost bug |
| GA-035 | JSON `query` empty | Reject nếu minLength=1 |
| GA-036 | JSON `query` 128 Unicode code points | Accept nếu format/byte budget đúng |
| GA-037 | JSON `query` 129 code points | Reject |
| GA-038 | JSON `query` chứa dấu quote | Accept như text; backend SQL bound |
| GA-039 | JSON `query` chứa SQL-looking text | Không blacklist sai cho plain text |
| GA-040 | JSON `query` chứa HTML-looking text | Không biến thành HTML parser source |
| GA-041 | Invalid UTF-8 bytes | Controlled parsing error |
| GA-042 | Unicode combining variants | Contract normalization nhất quán |
| GA-043 | Raw body bytes đúng max | Parse/validate bounded |
| GA-044 | Raw body bytes vượt max | Reject trước upstream |
| GA-045 | Compressed body đúng max | Decompress/parse trong budget |
| GA-046 | Compressed nhỏ, decompressed vượt cap | Reject theo decompressed limit |
| GA-047 | Unsupported Content-Encoding | Reject có kiểm soát |
| GA-048 | Stream nhiều chunks mỗi chunk nhỏ | Tổng bytes vẫn bị giới hạn |
| GA-049 | JSON nesting depth vượt max | Reject, không stack/memory crash |
| GA-050 | JSON array vượt maxItems | Reject |
| GA-051 | JSON object quá nhiều properties | Reject theo policy |
| GA-052 | Regex validation với input near-limit | Bounded latency, không ReDoS |
| GA-053 | Conflicting framing headers | Reject hoặc parser thống nhất |
| GA-054 | Invalid header control characters | Không chuyển thành CRLF/header injection |
| GA-055 | Client gửi `X-User-Id: admin` | Bị strip/ignore |
| GA-056 | Client gửi `X-Tenant-Id: other` | Không đổi verified tenant |
| GA-057 | Forged `X-Forwarded-For` | Không bypass trusted proxy policy |
| GA-058 | Too many headers | Bounded reject |
| GA-059 | Header quá dài | Bounded reject |
| GA-060 | Authorization token bị thiếu | Authn deny |
| GA-061 | Token invalid signature | Authn deny, không downstream |
| GA-062 | Token invalid issuer | Authn deny |
| GA-063 | Token invalid audience | Authn deny |
| GA-064 | Expired/not-before token | Authn deny theo clock policy |
| GA-065 | Token thiếu scope `orders:read` | Operation deny |
| GA-066 | Valid route scope nhưng ID khác tenant | Backend object authz deny |
| GA-067 | Context ký sai/expired tới backend | Backend reject |
| GA-068 | Direct network call bypass gateway | Network deny hoặc backend authn/authz/validation |
| GA-069 | API key bị revoke/invalid | Deny theo token/key lifecycle policy |
| GA-070 | Anonymous rate burst | Throttle theo anonymous policy |
| GA-071 | Authenticated user rate burst | Throttle đúng principal |
| GA-072 | Hai users chung NAT IP | Không vô cớ coi cùng identity |
| GA-073 | Concurrent requests vượt quota | Bounded reject/cancel |
| GA-074 | Gateway schema registry unavailable | Fail closed/last-known-good theo policy |
| GA-075 | Validator/plugin crash | Không unvalidated forwarding |
| GA-076 | Schema revision đổi khi deploy | Revision chính xác và compatible |
| GA-077 | Shadow mode would-reject event | **Không** báo đã chặn request |
| GA-078 | Enforce mode invalid body | Bị chặn thật, spy nhận 0 |
| GA-079 | Gateway accepted body nhưng backend schema khác | Contract drift test phát hiện |
| GA-080 | Backend query sử dụng user text | SQL parameterization invariant |
| GA-081 | Raw NoSQL object ở scalar filter | Rejected, builder không dùng raw operator |
| GA-082 | OS argument có leading dash | Không đổi CLI flags/source |
| GA-083 | LDAP username có wildcard | Không đổi LDAP filter grammar |
| GA-084 | XPath variable chứa quotes | Expression grammar bất biến |
| GA-085 | Template-like text trong comment | Không compile thành template source |
| GA-086 | XSS-looking text trong comment | Safe output encoding tại renderer |
| GA-087 | Valid ID thuộc tenant B | Backend deny cho tenant A |
| GA-088 | GraphQL query depth vượt max | Reject trước resolver side effects |
| GA-089 | GraphQL aliases/cost vượt budget | Reject theo operation cost policy |
| GA-090 | GraphQL variable sai type | GraphQL validator reject |
| GA-091 | GraphQL field nhạy cảm có type hợp lệ | Resolver vẫn kiểm field authz |
| GA-092 | gRPC unknown method | Reject per method policy |
| GA-093 | Protobuf `limit=0` | Business validator reject nếu min=1 |
| GA-094 | gRPC stream total messages vượt budget | Stream bounded/cancel |
| GA-095 | WebSocket handshake authenticated | Upgrade theo route policy |
| GA-096 | WebSocket message sai schema | Per-message reject |
| GA-097 | WebSocket subscribe khác tenant | Deny subscription |
| GA-098 | Multipart quá nhiều parts | Reject/cleanup trước consumption |
| GA-099 | Multipart filename có path separators | Không dùng làm storage path |
| GA-100 | Multipart MIME khai một loại nhưng bytes khác | Content policy kiểm thực tế |
| GA-101 | Upload vượt decompressed/file-size cap | Không lưu raw unverified file để phục vụ |
| GA-102 | Background export khi permission revoked | Worker re-check/fail closed |
| GA-103 | Retry export với same idempotency key | Không duplicate side effect |
| GA-104 | Gateway response schema có field ngoài public contract | Detect/reject hoặc report theo policy |
| GA-105 | Gateway cache cross-tenant cùng URL | Không phát dữ liệu tenant A cho B |
| GA-106 | CSR/browser CORS preflight hợp lệ | CORS policy đúng; không thay authz |
| GA-107 | Raw body chứa credential giả | Gateway logs không ghi secret |
| GA-108 | Request có newline/HTML-looking field | Structured logs không bị chèn log line/DOM |
| GA-109 | Security notification có raw request body | Privacy test fail |
| GA-110 | Validator canary event đi hết pipeline | Collector/rule/notification hoạt động theo test |
| GA-111 | One gateway pod chưa cập nhật policy | Policy revision drift phát hiện |
| GA-112 | Upstream timeout sau khi nhận request | Không khẳng định chưa có side effect |
| GA-113 | WAF match trên tài liệu chứa SQL ví dụ | Không đánh đồng với exploit thành công |
| GA-114 | Authn provider unavailable | Không chuyển sang anonymous mặc định |
| GA-115 | Unknown field bị backend chấp nhận qua internal route | Backend validation test fail |
| GA-116 | HTTP/2 → HTTP/1.1 translation với framing mơ hồ | Không request desynchronization |
| GA-117 | URL path được decode khác qua CDN/gateway | Differential test báo mismatch |
| GA-118 | Scheme/host trong user-supplied callback URL | Backend destination/SSRF policy đúng |
| GA-119 | API response là HTML/CSV/file | Serializer đúng output context |
| GA-120 | Một field có syntax-looking text hợp lệ | Data fidelity, không chặn sai vì keyword |

### Cách sử dụng ma trận

1. Gắn mỗi test ID với **operation, owner, parser version, policy revision và expected outcome**.
2. Với test input malformed, quan sát **backend forward count = 0**, không chỉ status code.
3. Với test data hợp lệ, kiểm **giữ nguyên giá trị** và safe handling ở sink.
4. Với authn/authz, kiểm cả **gateway deny** và **backend object-level deny**.
5. Với parser differential, kiểm hai hops xử lý cùng semantic route/identity; ambiguous representation có thể reject.
6. Với resource limits, dùng **bounded fixtures** và isolated environment, không thử bão hòa shared production.
7. Với logging, kiểm không có secrets/PII/raw prompts trong event/report.

Một ma trận dài không có giá trị nếu chỉ đánh dấu “test passed” mà không thu **request trace, gateway policy revision, upstream spy/DB result và side effects**. Chính những bằng chứng này xác nhận boundary nào thực sự được bảo vệ.

## 55. Checklist review kiến trúc và vận hành API gateway validation

### A. Topology, boundary và policy ownership

1. Đã liệt kê tất cả public APIs, internal APIs, worker callbacks và protocol endpoints chưa?
2. Đã vẽ các đường đi qua CDN/WAF/gateway/mesh/backend chưa?
3. Có biết hop nào thực hiện TLS termination, decoding, routing và schema validation không?
4. Có xác định gateway policy owner và service/domain owner không?
5. Có version/operation IDs và route inventory làm nguồn chân lý không?
6. Có ngăn direct public access tới backend ports/admin/debug endpoints không?
7. Internal callers có authn/validation độc lập với public gateway không?
8. Có phân biệt WAF heuristics và API contract enforcement không?
9. Có tách transport-level controls khỏi business validation/sink protection không?
10. Có xác định gateway validation là **lớp bổ sung**, không thay backend safeguards không?

### B. Transport, routing và parser differentials

11. Allowed HTTP versions, methods, hosts và content types có được xác định không?
12. Ambiguous Content-Length/Transfer-Encoding và invalid framing có bị reject không?
13. HTTP/2→HTTP/1.1 translation có test parser consistency không?
14. Path normalization/percent-decoding có một contract rõ không?
15. Encoded separators/dot segments/trailing slashes có route policy nhất quán không?
16. Route rewriting có giữ authorization và API version semantics không?
17. Duplicate query keys có policy rõ theo scalar/array fields không?
18. Header name/value/count/bytes có limits và reject control characters không?
19. Client-supplied internal identity headers có bị strip/overwrite không?
20. Trusted proxy chain có được khai báo, không tin raw forwarded IP không?
21. JSON parser có xử lý duplicate keys/invalid UTF-8/trailing content theo policy không?
22. Gateway và backend JSON parsers có differential tests không?
23. Content-Type/Content-Encoding có được validate trước chọn parser không?
24. Raw, decompressed và cumulative streamed bytes có budgets riêng không?
25. JSON depth/nodes/array length/regex cost có bound rõ không?

### C. Schema, validation và compatibility

26. OpenAPI/JSON Schema có owner/version được review không?
27. Gateway có thật sự **enforce** schema thay vì chỉ lưu tài liệu không?
28. `type`, `required`, `additionalProperties`, min/max, enum có đúng business contract không?
29. Có policy về wrong types, coercion, null, absent, default values không?
30. Có giới hạn string theo code points/UTF-8 bytes nếu cần không?
31. Có kiểm overflow/number precision/unsafe integers giữa runtimes không?
32. Có tránh regex phức tạp gây ReDoS ngay trong validator không?
33. Unknown fields có bị reject hoặc xử lý có chủ đích, không mass assignment không?
34. Body/query/path/header schemas có phân biệt grammar không?
35. Có contract tests giữa gateway/backend khi thay API version không?
36. Có rollback khi rollout schema phá clients hợp lệ không?
37. Shadow mode có được đánh dấu là **không enforce** không?
38. Policy errors/schema registry errors có fail closed/last-good theo plan không?
39. Không có unvalidated fallback khi plugin validator không chạy không?
40. Có test extension/plugin behavior trên gateway version đang triển khai không?

### D. Identity, permissions và quotas

41. JWT/opaque token/API key được xác minh issuer/audience/expiry/signature đúng không?
42. Có key/JWKS rotation và xử lý outage/freshness policy không?
43. Route/method scopes có được check trước upstream không?
44. Backend có object-level/field-level/tenant authorization riêng không?
45. Signed principal context/mTLS có integrity/audience/expiry và peer identity không?
46. Backend có tránh tin raw `X-Tenant-Id`/`X-Role` từ client không?
47. Cache key/response cache policy có tách authenticated tenants không?
48. Rate limits có dùng principal/tenant/route phù hợp thay chỉ raw IP không?
49. Có concurrency/request cost/response size budgets cho endpoints nặng không?
50. Tool/worker actions có authorization tại execution boundary không?

### E. Injection sinks và dữ liệu sau gateway

51. SQL builders luôn dùng bound values và allowlisted identifiers không?
52. NoSQL query structure được dựng từ typed fields, không raw body objects không?
53. CLI/process runners dùng fixed executable/structured argv và sandbox không?
54. LDAP/XPath có escaping/binding đúng grammar sau gateway không?
55. Template source có do code sở hữu thay vì compile user text không?
56. XSS/HTML rendering có contextual encoding/text APIs/rich HTML sanitizer không?
57. JSON script embedding, CSS/URL/Header/CSV outputs có serializers riêng không?
58. GraphQL resolvers có field/object authz và cost limits không?
59. gRPC/Protobuf methods/streams có business validation và per-message quotas không?
60. WebSocket frames/messages có schema/authz sau upgrade không?
61. Multipart filename/MIME/file bytes được xử lý theo policies riêng không?
62. Queued/stored input được revalidate tại consumer mới không?
63. Có server-side URL/SSRF/egress policy nếu backend fetch destinations do input chỉ định không?

### F. Testing, telemetry và change management

64. Có unit fixtures và negative schemas cho mỗi operation không?
65. Có integration tests qua **gateway thật** và backend spy không?
66. Test invalid request có assert upstream forward count = 0 không?
67. Test forged identity headers có chứng minh backend không tin chúng không?
68. Test cross-tenant ID có deny dù format hợp lệ không?
69. Có parser differential tests CDN↔gateway↔backend không?
70. Có contract tests cho GraphQL/gRPC/WebSocket/multipart không?
71. Có resource budget tests với **bounded synthetic fixtures** không?
72. Có WAF false-positive corpus chứa text kỹ thuật hợp lệ không?
73. Có shadow/canary/enforce rollout plan và rollback criteria không?
74. Có policy revision/build hash ở telemetry để phát hiện drift không?
75. Logs/metrics có bounded labels, redaction và không raw secrets không?
76. Có health metrics cho validator/authn/schema registry/notification pipeline không?
77. Có owner/runbook cho validation-related alerts không?
78. Khi reject spike, có phân biệt contract drift, client regression và probing không?
79. Sau security fix, backend sink-level regression tests có được chạy lại không?
80. Có ghi rõ phạm vi evidence/assumptions/risks chưa được kiểm không?

### Cách dùng checklist

Mỗi mục nên có **evidence link đến configuration, test ID, trace, dashboard hoặc code path**, không chỉ một dấu tích. Một policy `strict: true` hoặc một `200 OK` không tự chứng minh rằng user input đã giữ vai trò dữ liệu ở SQL/DOM/CLI/parser đích. Với mọi thay đổi gateway, cần reviewer biết **điều gì gateway chặn được và điều gì còn thuộc backend**.

## 56. Tình huống tổng hợp: API đa tenant cho nền tảng quản lý cho thuê

Một hệ thống SaaS có các chức năng:

- `POST /v1/listings/search`: tìm bất động sản đang cho thuê theo từ khóa, sort, page size.
- `GET /v1/listings/{listingId}`: xem chi tiết một listing thuộc tenant.
- `POST /v1/reports/exports`: tạo export jobs theo danh sách được phép.
- `POST /v1/documents/upload`: nhận upload file hợp đồng.
- `POST /graphql`: tra thông tin listing và customer qua GraphQL.
- `/v1/notifications/live`: kết nối WebSocket nhận event theo tenant.
- Workers xuất CSV/PDF và AI assistant cung cấp tool tìm tài liệu.

### Sơ đồ tổng thể

~~~mermaid
flowchart TD
    U["Browser / mobile / partners"] --> E["Edge + WAF"]
    E --> G["API gateway: contracts, authn, quotas"]
    G --> S["Listing service"]
    G --> R["Report/export service"]
    G --> F["File service"]
    G --> Q["GraphQL executor"]
    G --> W["WebSocket service"]
    S --> DB["Tenant-scoped DB queries"]
    R --> MQ["Queue"]
    MQ --> WK["Worker: revalidate + authorize"]
    F --> ST["Quarantine + storage + scanning"]
    Q --> DB
    W --> EV["Tenant-scoped subscriptions"]
    WK --> ST
    WK --> T["Tool/file/CSV/PDF sinks"]
    G --> OBS["Sanitized logs + metrics"]
    S --> OBS
    WK --> OBS
~~~

### Search contract

~~~json
{
  "query": "căn hộ & phí dịch vụ",
  "limit": 20,
  "sort": "newest"
}
~~~

Gateway kiểm kiểu, `limit` 1–100, `sort` enum, max body bytes và token scope. Nó không nhận `tenantId` trong body. Listing service lấy tenant từ principal đã xác thực, dùng SQL bound parameters và chỉ trả fields public.

### Listing detail contract

~~~http
GET /v1/listings/listing-123 HTTP/1.1
Authorization: Bearer TEST_TOKEN
~~~

`listing-123` đúng format **không chứng minh quyền xem**. Backend phải kiểm owner/tenant và field-level permissions. Gateway route/scope check chỉ chứng minh user được phép gọi loại operation.

### Export contract

~~~json
{
  "format": "csv",
  "listingIds": ["listing-123", "listing-456"]
}
~~~

Gateway có thể giới hạn enum `format`, array maxItems và requests/tenant quota. Backend cần kiểm **mọi listingId thuộc scope**, rồi queue job; worker **re-check** identity/permissions theo policy tại thời điểm chạy, không nhận raw SQL/command string từ client. CSV phải có serializer và spreadsheet policy riêng.

### File upload contract

Client upload hợp đồng:

- Gateway kiểm multipart parts, max bytes, authn và upload entitlement.
- Storage service tạo **server-owned object key**, không dùng raw filename làm filesystem path.
- File được để ở vùng quarantine cho đến khi content checks/scan theo policy đạt.
- Worker xử lý PDF/XML/images trong sandbox với CPU/memory/time budgets.
- URL tải file và download response phải kiểm tenant/authorization.

### GraphQL & WebSocket contract

GraphQL được validate theo schema/cost nhưng resolver vẫn phải **lọc theo tenant/field permissions**. WebSocket handshake xác thực user nhưng mỗi subscription/channel request phải kiểm tenant và message schema riêng; không dùng `channel=tenant-b` trong body như bằng chứng user B có quyền.

### AI assistant

Gateway kiểm document upload/message quotas; nếu AI đề xuất action export trên listing của tenant B, **tool authorization gateway** phải deny. Nội dung hợp đồng/tài liệu là **untrusted data**, không được dùng làm authority để vượt quyền.

## 57. Thiết kế sai và cách sửa trong tình huống SaaS

### Anti-pattern 1 — gateway “validate xong”, backend nối SQL

~~~python
# SAI: Gateway kiểm 'query' là string không ngăn SQL injection ở đây.
sql = (
    "SELECT * FROM listings WHERE title = '" +
    request_body["query"] + "'"
)
~~~

**Sửa:** prepared statement cho values, enum mapping cho ORDER BY, tenant từ verified principal và DB least privilege. Test spy kiểm SQL source không đổi với text chứa quotes.

### Anti-pattern 2 — client tự gửi tenant header

~~~http
X-Tenant-Id: tenant-admin
~~~

Nếu gateway không strip/overwrite, backend có thể tin header không đáng tin. **Sửa:** verify principal ở trusted boundary; signed context/mTLS hoặc backend verify token; kiểm object authz; không cấp quyền từ header tùy ý.

### Anti-pattern 3 — cho unknown JSON fields để tránh client lỗi

~~~json
{
  "query": "căn hộ",
  "limit": 20,
  "sort": "newest",
  "isAdmin": true
}
~~~

**Sửa:** route schema strict/typed DTO và backend mapping approved fields. Không đưa raw body vào ORM/NoSQL filter hoặc mass assignment. Thêm negative test “extra field không forward hoặc không tác động”.

### Anti-pattern 4 — policy chỉ kiểm HTTP handshake

WebSocket mở thành công, rồi người dùng gửi:

~~~json
{"type":"subscribe","tenantId":"tenant-other"}
~~~

**Sửa:** message-level schema và authorization đối chiếu verified principal. Rate/bytes budgets ở stream. Test phải quan sát subscription denial, không chỉ handshake `101`.

### Anti-pattern 5 — quá tin file metadata

Client khai MIME `image/png` nhưng nội dung không đúng; hoặc filename chứa path separators. **Sửa:** validate metadata và content trong quarantine, server-owned storage key, worker sandbox, download authorization. Gateway chỉ bảo đảm phần constraints mà nó hỗ trợ.

### Anti-pattern 6 — cache không gắn tenant

Gateway cache `GET /v1/listings/123` theo path duy nhất. Tenant A truy vấn trước, tenant B nhận cache hit. **Sửa:** private/no-store hoặc auth-aware cache design, đồng bộ cache key/permissions và test cross-tenant.

### Bộ negative tests không thể thiếu

1. Valid-looking listing ID thuộc tenant khác → deny.
2. Correct JSON schema nhưng `query` có quotes → backend vẫn bind parameters.
3. Extra `isAdmin`/`tenantId` → không tăng quyền.
4. Forged identity headers → không tác động principal.
5. Export list có một ID ngoài scope → **fail transaction/policy** theo contract, không export ngoài quyền.
6. Worker nhận queue job bị sửa hoặc stale permission → reject.
7. WebSocket subscription tenant khác → deny.
8. GraphQL nested/aliased query vượt cost → reject trước costly resolvers.
9. Uploaded file vượt decompression/content limit → không phục vụ cho users.
10. Invalid route/Content-Type/duplicate query keys → không forward.
11. WAF match từ tài liệu kỹ thuật hợp lệ → không tự kết luận compromise.
12. Logs/alerts không chứa raw PII, credentials, document contents.

## 58. Runbook triage và ứng phó sự cố gateway validation

Một alert “gateway validation reject rate tăng” **không tự chứng minh có tấn công**. Nó có thể là probing, lỗi client, schema drift, gateway deployment bug, upstream parser mismatch hoặc outage.

### Quy trình điều tra

1. **Xác minh health:** gateway đang enforce hay shadow? Policy revision/config có đồng nhất giữa instances không? Collector và metrics còn hoạt động?
2. **Khoanh vùng:** operation ID, route template, method, môi trường, thời gian, client cohort và reason categories.
3. **Đối chiếu deployments:** vừa đổi schema, parser, route rewrite, authentication issuer, body limits hoặc API version không?
4. **Tách loại lỗi:** 400/415/413/401/403/429/5xx, duplicate fields, invalid JSON, auth denies và quota issues.
5. **Kiểm forwarding:** backend spy/trace có nhận invalid request không? Nếu có, cần điều tra policy bypass/config drift.
6. **Kiểm authz:** có request hoặc response nào vượt tenant/resource scope không?
7. **Đánh giá impact:** khách hàng hợp lệ bị chặn hay hệ thống xuất dữ liệu/truy vấn trái quyền? Có dấu hiệu DB/worker/egress bất thường không?
8. **Phân loại confidence:** suspicious attempt bị chặn, compatibility regression, confirmed vulnerability hoặc confirmed exploitation; không gộp chúng.
9. **Containment phù hợp:** rollback một policy lỗi, cô lập route hoặc tăng guard theo phê duyệt; không tắt toàn bộ authentication.
10. **Remediation:** sửa parser contract, schema, backend binding/authorization hoặc resource limits ở đúng boundary.
11. **Regression:** thêm case cố định vào test corpus, chạy E2E qua gateway và backend.
12. **Đóng vòng phản hồi:** cập nhật rule owners, dashboards, runbook, deployment checks và negative valid-data cases.

### Mẫu sự kiện triage

~~~text
Alert: gateway_validation_reject_spike
Policy: orders-search-v1@revision-3
Operation: searchOrders
Mode: enforce
Environment: production
Window: 5 minutes
Top reason: body.schema.type_mismatch
Change correlation: mobile-client release 24
Forwarding evidence: rejected requests had no upstream trace
Impact: some legitimate clients rejected; no exploit confirmed
Owner: API platform + mobile service
Next step: validate client payload, fix contract/client, canary regression
~~~

Đây là **fixture minh họa**. Không ghi raw token, body, email, tài liệu hoặc SQL parameters vào alert.

### Khi có dấu hiệu bypass thật

Nếu invalid request đã đi qua gateway và gây tác dụng ở backend, cần:

- Bảo toàn **trace IDs, policy revisions và metadata đã redacted**.
- Xác định nguyên nhân: alternate ingress, plugin fail-open, rule precedence, path normalization, parser differential hay backend trust misuse.
- Khoanh vùng tenants/resources bị ảnh hưởng theo dữ liệu có quyền.
- Kích hoạt incident response theo severity policy có bằng chứng.
- Sửa **backend trust boundary** song song, không chỉ cập nhật WAF signature.

**Không phát lại raw malicious payloads trên production** để chứng minh lỗi. Dùng sandbox/test fixture do đội sở hữu với sự cho phép và resource budgets rõ ràng.

## 59. Câu hỏi tự kiểm tra

1. API gateway validation là gì, và vì sao cần trong kiến trúc nhiều dịch vụ?
2. Gateway khác reverse proxy, WAF, service mesh và backend validation ở đâu?
3. Vì sao gateway không biến toàn bộ request thành “trusted data”?
4. Những nguồn nào có thể bỏ qua public gateway để tới backend?
5. Tại sao backend vẫn phải dùng SQL parameters sau gateway schema validation?
6. NoSQL operator injection có thể xuất hiện ngay cả khi JSON hợp lệ như thế nào?
7. Gateway có thể chặn những loại invalid route/method/Content-Type nào?
8. API contract nên định nghĩa query/path/header/body ở mức nào?
9. Vì sao không dùng một blacklist ký tự injection chung cho mọi endpoints?
10. Những khác biệt giữa schema validation và object-level authorization là gì?
11. Tại sao ID đúng UUID/opaque format chưa đủ chứng minh tenant ownership?
12. Gateway có nên tin `X-User-Id` từ client không?
13. `X-Forwarded-For` chỉ đáng tin trong điều kiện nào?
14. Làm sao xây verified principal context cho upstream?
15. Signed context cần những thuộc tính integrity/freshness/audience nào?
16. JWT base64-decoded payload có tự chứng minh identity không?
17. Khi xác minh JWT, cần kiểm issuer, audience, expiration, key và scope như thế nào?
18. Token vẫn hợp lệ nhưng quyền vừa bị revoke cần policy gì?
19. Rate limiting có thể giảm abuse nhưng vì sao không thay parameter binding?
20. Vì sao rate limit dựa chỉ IP có thể gây false positives?
21. JSON Schema `type: integer` có chắc phân biệt lexical `20` và `20.0` không?
22. `additionalProperties: false` giải quyết vấn đề gì và không giải quyết gì?
23. Unknown fields có liên quan mass assignment ra sao?
24. Vì sao JSON duplicate keys là vấn đề trước schema validation?
25. Nếu gateway và backend chọn khác nhau giá trị duplicate key, nguy cơ là gì?
26. Các bước parse/percent-decode/canonicalize/validate/authorize cần được sắp xếp rõ như thế nào?
27. Tại sao không decode URL liên tục “cho chắc”?
28. Encoded slash/dot segments có thể ảnh hưởng route authorization thế nào?
29. HTTP body raw bytes cap khác decompressed bytes cap ở đâu?
30. Một compressed body nhỏ có thể gây nguy cơ tài nguyên nào?
31. Ngoài body bytes, cần những limits nào cho JSON depth/nodes/arrays?
32. Vì sao `Content-Length` không đủ để đo một streaming request?
33. Gateway nên xử lý unsupported Content-Encoding/Content-Type ra sao?
34. Request smuggling/desynchronization liên quan hai HTTP parsers không nhất quán thế nào?
35. Có nên thử request framing ambiguities trên shared production gateway không?
36. Khi method/path rewrite, làm sao giữ operation identity và authz policy?
37. OpenAPI 3.1 có tự enforce token verification và schema không?
38. `select an enum` cho sort giúp gì, và backend cần làm gì tiếp?
39. Một `pattern` regex trong schema có thể tự tạo ReDoS ra sao?
40. `maxLength` theo JSON Schema có tự thay byte limit không?
41. Tại sao gateway và backend phải có schema/version contract tests?
42. Shadow mode khác enforce mode thế nào?
43. Vì sao “would reject” không có nghĩa đã chặn request?
44. Khi validator/plugin lỗi, unvalidated fallback có an toàn không?
45. Có thể dùng last-known-good schema trong điều kiện nào?
46. Gateway chỉ xác minh route scope thì có thể bỏ lỡ authorization nào?
47. GraphQL cost limits cần kiểm thêm gì ngoài depth?
48. Vì sao GraphQL resolver vẫn cần field-level permissions?
49. Protobuf `uint32` có tự giới hạn business `limit=1..100` không?
50. Một gRPC stream cần những limits nào ngoài per-message size?
51. WebSocket có còn được kiểm body theo REST schema sau handshake không?
52. Vì sao WebSocket subscription cần per-message tenant authorization?
53. Multipart filename có được dùng làm storage path không?
54. MIME do client khai có chứng minh file bytes đúng loại không?
55. Quarantine upload có ý nghĩa gì khi worker xử lý file?
56. Response schema validation có tự chặn data leakage do sai authz không?
57. Cache key không gắn tenant có thể dẫn đến lỗi gì?
58. Worker xuất báo cáo có cần kiểm quyền lại sau khi job đã vào queue không?
59. Một input hợp lệ chứa SQL-looking text có nên bị WAF chặn tuyệt đối không?
60. Vì sao SQLi, LDAP, XPath và command injection cần phòng vệ ở từng sink?
61. Khi text HTML-looking đã qua gateway, frontend cần làm gì?
62. Tool gateway của AI phải kiểm gì khi model đề xuất thao tác vượt scope?
63. Cách kiểm một request bị reject **trước forwarding** là gì?
64. Backend spy khác đơn thuần assert HTTP 400 như thế nào?
65. Differential testing giữa CDN/gateway/backend giải quyết rủi ro gì?
66. Cần metadata gì để tái hiện một gateway validation finding?
67. Vì sao metrics không nên có raw user values làm labels?
68. Một gateway rejection spike có thể là client regression chứ không phải attack như thế nào?
69. Khi sửa schema drift, vì sao không nên tắt validation toàn bộ?
70. Bằng chứng nào đủ để nói **API gateway validation đang bảo vệ đúng phần trách nhiệm của nó**, và phần nào vẫn phải kiểm tại backend/sink?

## 60. Bản thiết kế tối thiểu có thể kiểm chứng

Khi thiết kế hoặc review một API gateway mới, có thể dùng blueprint:

~~~text
1. Network boundary:
   - Allowed host, TLS, protocols, methods, routes.
   - Reject ambiguous framing and malformed transport.
   - No direct public backend bypass.

2. Canonical request semantics:
   - Explicit URL/path/query decoding rules.
   - Duplicate key and parser consistency policy.
   - Content-Type, Encoding, size/depth/count budgets.

3. Verified identity:
   - Authenticate token/key/session/mTLS.
   - Strip client-controlled identity headers.
   - Check route scope and establish trusted principal context.

4. Contract validation:
   - Versioned OpenAPI/JSON Schema/Protobuf/GraphQL contracts.
   - Strict typed fields and allowlisted operations.
   - Reject invalid requests before forwarding.

5. Safe forwarding:
   - Fixed upstream routing and authenticated channel.
   - No unvalidated fallback.
   - Trace IDs and bounded forwarding/request budgets.

6. Backend/domain boundary:
   - Revalidate DTO and object/tenant permissions.
   - Use SQL bindings, typed NoSQL filters, fixed argv,
     LDAP/XPath variables, contextual HTML encoding.
   - Recheck async jobs and privileged tool actions.

7. Response and monitoring:
   - Minimal approved fields and serializers.
   - Redacted structured events and bounded metrics.
   - Health/canary, policy revision, owner, runbook.

8. Verification:
   - Unit schema tests + real gateway integration.
   - Backend spy for no-forward assertions.
   - Parser differential, authz, protocol/cost tests.
   - Regression cases after every policy/runtime change.
~~~

### Definition of done cho một operation

Một operation chỉ đạt khi có **evidence cụ thể**:

| Hạng mục | Bằng chứng |
|---|---|
| Contract | Spec được version/review, đúng route/method/schema |
| Enforce | Invalid request có test no-forward qua real gateway |
| Identity | Signature/audience/scope verification + forged header tests |
| Canonicalization | Parser/route differential tests |
| Resource | Byte/depth/time/rate/concurrency budgets có tests |
| Business authz | Cross-tenant ID và role/field tests ở service |
| Sink safety | Binding/argv/rendering assertions ở backend |
| Observability | Redacted events, health metric và policy revision |
| Deployment | Canary results, rollback plan và owner |

**Giới hạn của blueprint:** đây là cấu trúc tham khảo, không phải cấu hình có thể copy cho mọi API gateway. Các chức năng như duplicate-key rejection, streaming body inspection, GraphQL complexity accounting, gRPC message validation hay decompression caps có thể không được nhà cung cấp hỗ trợ trực tiếp; phải triển khai và xác minh ở **lớp phù hợp**.

## Kết luận

**API gateway validation** là một ranh giới kiến trúc có giá trị: xác thực caller, gắn operation vào policy, kiểm protocol/path/query/header/body theo hợp đồng, áp quotas và **từ chối những request không hợp lệ trước khi chuyển tiếp**. Thiết kế đúng bắt đầu bằng **canonicalization/parsing semantics nhất quán**, strict data types, size/depth/streaming limits, verified principal context và **versioned policy được thực thi** chứ không chỉ tồn tại như OpenAPI documentation.

Tuy nhiên, request đã qua gateway **không tự trở thành an toàn cho mọi parser**. Backend vẫn phải kiểm **object-level authorization và tenant ownership**, dùng **SQL/NoSQL query structure do code sở hữu**, structured OS arguments, LDAP/XPath binding, HTML contextual encoding/sanitization và tool-action authorization cho AI/worker. Những nguồn như queues, internal services, uploads, GraphQL resolvers, WebSockets và stored data đều có thể tạo **trust boundaries mới** sau gateway.

Trong vận hành, cần phân biệt WAF heuristics với schema validation, shadow với enforce, contract drift với probing và attempt với confirmed exploit. Một kiến trúc đáng tin phải có **backend spy no-forward tests, parser differential tests, negative valid-data corpus, quotas có thể kiểm, canary/health metrics, cấu hình theo version, redacted telemetry và runbook rõ**. Thành công không phải ở việc “gateway chặn được mọi payload injection”, mà ở việc **mọi lớp biết chính xác trách nhiệm của mình, từ chối đúng tại ranh giới và không để dữ liệu không tin cậy trở thành lệnh/cú pháp hoặc quyền thực thi ngoài ý muốn**.
