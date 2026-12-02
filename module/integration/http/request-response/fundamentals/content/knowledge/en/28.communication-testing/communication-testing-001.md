# Kiểm thử hợp đồng của phương thức, URL, trường và nội dung

Một client gửi `POST /v1/orders` và nhận `201 Created`. Bài kiểm thử chỉ so sánh status với `201` rồi báo thành công. Sau một đợt cập nhật backend, client bắt đầu lỗi: backend đổi `quantity` từ số nguyên thành chuỗi, đổi `Location` từ URI đơn hàng sang giỏ hàng và trả `Content-Type: text/plain` dù body vẫn là JSON. Status vẫn có thể là `201`, nhưng **hợp đồng giao tiếp đã bị phá vỡ**.

Ở chiều ngược lại, một bài test khẳng định HTTP response phải có `Connection: keep-alive`. Test đó lại thất bại khi frontend chuyển sang HTTP/2, nơi trường kết nối kiểu HTTP/1.1 này **không hợp lệ**. Nó đã biến một chi tiết của tầng truyền tải thành yêu cầu nghiệp vụ.

**Kiểm thử hợp đồng HTTP (*HTTP API contract testing*)** kiểm tra rằng consumer và provider thống nhất về **phương thức, URI (scheme/authority/path/query), request/response fields, body, status và các quy tắc liên quan**. Hợp đồng cần phân biệt điều gì **bắt buộc**, điều gì **tùy chọn**, phản ứng khi nhập sai, và tương thích khi hệ thống thay đổi.

Bài thuộc chương **Kiểm thử giao tiếp**, module **HTTP request–response fundamentals**. Ta sẽ nối các thành phần URL, method, status code, header, body với **cache, redirect, content negotiation, HTTP versions và transport errors** để phát hiện breaking changes trước khi client nhận lỗi ở production. Các hostname `api.example.test`, tài khoản và số ID dưới đây chỉ là ví dụ; chỉ kiểm thử endpoints do bạn sở hữu hoặc có quyền kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết contract thành assertions riêng cho **method, URL, query, headers, body và response**.
2. Phân biệt provider tests, consumer-driven contract tests, integration tests và end-to-end tests.
3. Kiểm thử safe/idempotent semantics của `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`.
4. Kiểm tra scheme/authority/path/query, URL encoding, query lặp, default values và path routing.
5. Kiểm tra `Content-Type`, `Accept`, `Accept-Language`, `Accept-Encoding`, authorization và HTTP validators.
6. Mô tả request/response bằng OpenAPI 3.1/JSON Schema, bao gồm required, types, ranges, enum, null, nested objects.
7. Kiểm tra **status + headers + response representation + domain invariant** như một tổ hợp.
8. Phân biệt response HTTP `4xx`/`5xx` với DNS/TLS/connect/timeout/reset chưa có HTTP response.
9. Viết positive/negative/boundary/compatibility/security-focused cases mà không khóa cứng dữ liệu ngẫu nhiên.
10. Sử dụng `curl`, Java 17 `HttpClient`, JUnit 5 và Spring MockMvc đúng phạm vi.
11. Kiểm tra cache revalidation, redirect, conditional requests và idempotency khi retry.
12. Thiết lập consumer/provider verification và compatibility gates trong CI.

## 2. Hợp đồng HTTP có những thành phần nào?

```mermaid
flowchart TB
    C["Consumer: browser/mobile/service"] -->|"HTTP request"| P["Provider: gateway/origin"]
    P -->|"HTTP response"| C
    Q["Request contract"] --> M["Method + target URI"]
    Q --> H["Request fields + body"]
    R["Response contract"] --> S["Status + response fields"]
    R --> B["Representation body/error model"]
    C --- Q
    P --- R
    X["Cross-cutting: auth, cache, redirect, retry, versioning"] --> Q
    X --> R
```

| Thành phần | Ví dụ | Cần kiểm tra |
| --- | --- | --- |
| Method | `GET`, `POST` | Được phép không? Tác động/idempotency ra sao? |
| Scheme | `https` | Chính sách TLS/trust có đúng? |
| Authority | `api.example.test:443` | Đúng origin/virtual host? |
| Path | `/v1/products/42` | Route/ID/type/canonicalization? |
| Query | `?locale=vi&page=2` | Default, range, order, duplicates? |
| Request fields | `Accept`, `Content-Type`, `Authorization` | Required/allowed/value syntax? |
| Request body | `productId`, `quantity` | JSON syntax/schema/business validation? |
| Status | `200`, `201`, `404`, `409` | Đúng với từng kết quả? |
| Response fields | `Content-Type`, `Location`, `ETag` | Có/matches đúng semantics? |
| Response content | JSON product/order/error | Schema, content, invariants? |
| Cache | `Cache-Control`, `Vary`, `304` | Freshness/revalidation/variants? |
| Redirect | `3xx` + `Location` | URI mới, method/credential scope? |
| Failure | Reset/timeout vs `4xx`/`5xx` | Có HTTP response thật không? |
| Evolution | `/v1`, optional field | Consumer cũ còn hoạt động? |

Hợp đồng chỉ bao gồm những cam kết đã công bố/được thống nhất, **không phải mọi chi tiết xuất hiện tình cờ**. Chẳng hạn thứ tự JSON object properties, ephemeral port, internal trace ID hoặc `Date` chính xác đến giây thường không nên bị assert bằng một giá trị hardcoded.

## 3. Hợp đồng API mẫu xuyên suốt bài

Ta thống nhất một API bán hàng **minh họa**, không phải chuẩn bắt buộc cho mọi hệ thống:

- `GET /v1/products/{id}`: lấy sản phẩm, có `ETag` và cache metadata.
- `HEAD /v1/products/{id}`: lấy metadata, không response content.
- `POST /v1/orders`: tạo đơn, trả `201`/`Location`, hỗ trợ `Idempotency-Key`.
- `GET /v1/orders/{id}`: lấy đơn với authorization đúng.
- `DELETE /v1/orders/{id}`: hủy nếu business state cho phép.

### 3.1. GET sản phẩm

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Language: vi
Cache-Control: public, max-age=60
ETag: "p42-v3"
Vary: Accept-Language

{"id":42,"name":"Bút bi","priceMinor":15000,"currency":"VND","available":true}
```

Hợp đồng ví dụ: `id` integer dương, `name` string không rỗng, `priceMinor` integer không âm, `currency` mã tiền tệ được provider hỗ trợ, `available` boolean. `locale` optional; chính sách precedence giữa `locale` và `Accept-Language` phải được nêu rõ. Trong mẫu này, `locale` có thể override language selection theo policy, còn `Vary: Accept-Language` được dùng khi representation phụ thuộc request field đó.

### 3.2. POST tạo đơn

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-demo-001

{"productId":42,"quantity":2}
```

Response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/9001
Content-Type: application/json
Cache-Control: no-store

{"id":9001,"productId":42,"quantity":2,"status":"CREATED"}
```

Hợp đồng mẫu:

- Request body có `productId` integer dương, `quantity` integer từ 1 đến 99.
- `Content-Type: application/json` được yêu cầu.
- `201` và `Location` tham chiếu đơn hàng được tạo.
- `Idempotency-Key` chỉ có ý nghĩa **vì API này công bố và triển khai** cơ chế chống trùng trong scope/time window nhất định; HTTP không tự cung cấp exactly-once chỉ nhờ header.
- Response không chứa bí mật hoặc PII ngoài contract.
- Khi validation fail, provider trả error status/model được công bố; không được ngầm trả `500` cho mọi lỗi input.

### 3.3. Bảng endpoint

| Method + URI | Success | Negative cases quan trọng |
| --- | --- | --- |
| `GET /v1/products/{id}` | `200` + JSON/ETag | Invalid ID, `404`, `406` |
| `HEAD /v1/products/{id}` | `200` + metadata, không body | `404`, content rules |
| `POST /v1/orders` | `201` + `Location` + body | `400` syntax, `415` media type, `422` validation, `409` conflict |
| `GET /v1/orders/{id}` | `200` + private order | `401`/`403`/`404` theo security policy |
| `DELETE /v1/orders/{id}` | `204` nếu hủy thành công theo contract | `404`, `409`, authorization |
| `PUT /v1/orders` không được phép | `405` + `Allow` | Không tự chuyển thành `500` |

`400`, `422`, `409`... là **lựa chọn cụ thể của hợp đồng mẫu** khi mô tả từng kịch bản; không mặc định mọi API phải trả cùng code cho cùng một kiểu business validation.

## 4. Contract tests khác gì unit/integration/E2E tests?

| Loại | Xác nhận | Không bảo đảm |
| --- | --- | --- |
| Unit test | Hàm/validator/controller/mapper | HTTP serialization/proxy/network |
| Provider contract test | Provider runtime đáp ứng method/URL/status/schema | Mọi giả định riêng của tất cả consumers |
| Consumer-driven contract | Interactions consumer cần và provider verify | Toàn bộ business workflows hoặc load |
| Integration test | HTTP server + filters + DB/external dependencies phối hợp | Mọi hành trình người dùng |
| End-to-end | Hành trình xuyên các hệ thống thật | Debug nhanh, ổn định khi số lượng quá lớn |
| OpenAPI lint/schema validation | Tài liệu/spec hợp lệ về cấu trúc | Runtime tuân theo |
| Security/robustness test | Auth/invalid/malformed/boundary traffic | Thay thế đầy đủ HTTP semantics tests |

```mermaid
flowchart LR
    S["OpenAPI/JSON Schema"] --> C["Consumer-side tests/stub"]
    S --> P["Provider-side verification"]
    C --> CI["CI compatibility gate"]
    P --> CI
    CI --> D["Deploy/monitor/canary"]
```

### 4.1. Mock pass nhưng provider sai

Stub consumer trả `{"quantity":2}`, trong khi provider runtime trả `{"quantity":"2"}`. Consumer stub-only test pass; provider conformance test phải phát hiện lỗi. **Mock không phải bằng chứng provider thật tương thích**.

### 4.2. Consumer-driven contract không được khóa cứng mọi field

Consumer chỉ cần `id` và `status`; nó có thể chấp nhận provider bổ sung optional `shippingEstimate`. Một contract test không nên cấm field mới tùy tiện nếu policy là **tolerant response reader**. Ngược lại, request input có thể strict để phát hiện typo.

## 5. HTTP method: đúng hành động và semantics

| Method | Safe | Idempotent | Điều quan trọng cần thử |
| --- | --- | --- | --- |
| `GET` | Có | Có | Không chủ đích gây business mutation, status/cache |
| `HEAD` | Có | Có | Metadata tương ứng GET, **không response content** |
| `OPTIONS` | Có | Có | Capabilities/`Allow`/CORS theo policy |
| `POST` | Không mặc định | Không mặc định | Create/process, idempotency nếu hỗ trợ |
| `PUT` | Không | Có | Cùng representation lặp lại có cùng intended effect |
| `DELETE` | Không | Có | Kết quả lần hai có thể status khác |
| `PATCH` | Không mặc định | Không mặc định | Patch format, preconditions, conflicts |
| `CONNECT` | Tunnel | Theo contract tunnel | Không test như GET thông thường |

**Safe** không nghĩa không ghi access logs/metrics; nó nghĩa method không yêu cầu state-changing effect. **Idempotent** là intended state effect không đổi khi lặp lại, không bắt status code của hai lần phải bằng nhau.

### 5.1. GET không được tạo đơn

```http
GET /v1/orders/create?productId=42&quantity=2 HTTP/1.1
Host: api.example.test

```

Nếu endpoint này tạo đơn hàng, crawler/browser prefetch/retry có thể phát sinh side effect. Contract test phải kiểm **trạng thái nghiệp vụ trước/sau**, không chỉ `200`.

### 5.2. Method không được phép: 405 + Allow

```http
PUT /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":42,"quantity":2}
```

Provider có thể trả:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, POST
Content-Type: application/problem+json

{"type":"about:blank","title":"Method Not Allowed","status":405}
```

**`405` phải có `Allow` field** với methods được phép tại target resource theo semantics. `501 Not Implemented` khác `405`: 501 liên quan method server không có khả năng hỗ trợ nói chung, 405 là method không được phép cho resource.

### 5.3. HEAD không chứa response body

- Status và các metadata liên quan có thể tương ứng GET trong hoàn cảnh giống nhau.
- `HEAD` không có response content, dù `Content-Length` có thể cho biết độ dài content như GET tương đương theo rules.
- Không assert body phải là `"{}"`.
- Một số content-related fields có thể khác/được bỏ theo HTTP rules.

### 5.4. Idempotency không đồng nghĩa response giống hệt

`PUT` tạo resource lần đầu có thể trả `201`, lần sau `200`/`204`; intended final resource state vẫn idempotent. Test nên verify **final state** và preconditions thay vì chỉ snapshot status.

## 6. URL: scheme, authority, path, query và encoding

```text
https://api.example.test:8443/v1/products/42?locale=vi&page=2

scheme:   https
host:     api.example.test
port:     8443
path:     /v1/products/42
query:    locale=vi&page=2
fragment: không có
```

URI fragment `#section` không phải một phần request-target được gửi trong HTTP request.

### 6.1. Path variables và routing

| Path | Contract mẫu |
| --- | --- |
| `/v1/products/42` | `200` nếu fixture tồn tại |
| `/v1/products/999999` | `404` nếu không tồn tại |
| `/v1/products/abc` | `400` nếu contract reject ID sai kiểu |
| `/v1/products/0` | `400`/`404` theo policy đã công bố |
| `/v1/products/-1` | Validation theo contract |
| `/v1/products/42/` | Redirect, alias hay 404? Phải định nghĩa |
| `/V1/products/42` | Không tự coi path case-insensitive |
| `/v1/products/42?unknown=x` | Unknown-param policy |

HTTP không bắt buộc mọi malformed ID trả `400`; cần giữ đúng policy đã thống nhất.

### 6.2. Percent-encoding và normalization

Kiểm thử đường dẫn với:

- Unicode và dấu tiếng Việt trong path segments.
- Reserved `/`, `?`, `#` khi là dữ liệu cần escape.
- Encoded slash `%2F`, encoded percent `%25`, double encoding.
- Invalid percent escape `%GZ`.
- Dot segments `.`, `..`, duplicate slashes, trailing slash.
- Normalization qua gateway/proxy và origin.

Chú ý URI encoding là **bytes + percent-encoding**; không dùng string replacement làm parser. Mismatch giữa proxy và origin có thể gây routing/security bugs. Chỉ thử payload edge cases ở lab/các endpoint được phép.

### 6.3. Query parameters

```text
GET /v1/products?category=pen&page=2&pageSize=20
GET /v1/products?tag=a&tag=b
GET /v1/products?tag=
GET /v1/products
```

Cần định nghĩa required/optional, default, min/max, repeated parameter policy, unknown keys, `tag=` khác absent không, case sensitivity, query order significance và cách decode `+`/`%20` trong form-style query. Không mặc định query luôn là dictionary một-key-một-value.

### 6.4. API version không phải HTTP version

`/v1` là API version trong path. Nó vẫn có thể chạy qua HTTP/1.1, HTTP/2 hoặc HTTP/3. Test business contract không được gắn cứng negotiated ALPN nếu API không cam kết transport version cụ thể.

## 7. HTTP request fields: tên và giá trị khác nhau

HTTP field names case-insensitive về semantics; H2/H3 khi encode yêu cầu lowercase field names. **Không test raw text field name casing là hợp đồng end-to-end.**

| Field | Điều cần kiểm | Sai lầm phổ biến |
| --- | --- | --- |
| `Host` / `:authority` | Target origin đúng | Routing confusion/spoofing |
| `Accept` | Media types được phép nhận | Nhầm với request Content-Type |
| `Content-Type` | Type của content thật | Đòi JSON dù server trả bytes khác |
| `Accept-Language` | Client language preference | Nghĩ server bắt buộc trả đúng language |
| `Content-Language` | Ngôn ngữ representation | Không khớp variant |
| `Accept-Encoding` | Compressions client chấp nhận | Cho phép gzip ≠ bắt buộc gzip |
| `Content-Encoding` | Compression thực của representation | Nhầm với Transfer-Encoding |
| `Authorization` | Token/scheme/scope | Log secrets, unauthorized forwarding |
| `Idempotency-Key` | Scope/replay handling nếu API hỗ trợ | Header tự bảo đảm exactly-once |
| `If-Match`/`If-None-Match` | HTTP preconditions/validators | Sai conditional semantics |
| `Cache-Control`/`Vary` | Caching and variants | Dùng cache freshness làm socket TTL |
| `Location` | Resource mới/redirect | Xác nhận chỉ với status |
| `Retry-After` | Delay hint theo response | Parse chỉ integer, bỏ HTTP-date |
| `Set-Cookie` | Cookie attributes/scope | Gộp sai bằng dấu phẩy |
| `Origin` | Browser CORS context | CORS thay authentication |
| `traceparent` | Request correlation | Trace ID là identity |

### 7.1. Content-Type vs Accept

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"productId":42,"quantity":2}
```

`Content-Type` nói content **được gửi** là gì; `Accept` nói representation **mong nhận**. Unsupported request media type có thể gây `415`. Khi không tìm được representation phù hợp mà provider chọn từ chối, `406` thích hợp.

### 7.2. Duplicate/invalid headers cần negative tests

Kiểm duplicate `Content-Length` mâu thuẫn, `Host`/`Authorization` bất thường, mixed casing, invalid characters, CR/LF injection và list-valued fields theo HTTP parsing rules. Không gộp `Set-Cookie` tùy tiện; không đưa `Connection`/`Keep-Alive`/`Transfer-Encoding` nguyên xi qua H2/H3.

## 8. Content negotiation: media type, language, coding

| Request | Kỳ vọng nếu hợp đồng mẫu áp dụng |
| --- | --- |
| `Accept: application/json` | `200` + JSON content type |
| `Accept: application/xml` | `406` nếu chỉ JSON và chọn từ chối |
| `Accept: */*` | Có thể JSON theo default |
| `Accept-Language: vi` | `Content-Language: vi` và tên tiếng Việt |
| `Accept-Language: en` | English variant nếu API hỗ trợ |
| `Accept-Encoding: gzip` | Có thể gzip; không bắt buộc |
| `Content-Type: text/plain` với POST JSON | `415` |
| `Content-Type: application/json` nhưng JSON syntax sai | `400` theo contract |

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json;q=1, application/*;q=0.8
Accept-Language: vi;q=1, en;q=0.6
Accept-Encoding: gzip, identity;q=0.5

```

Kiểm `q` values, wildcards, defaults, fallback, `Vary` và content codings. `gzip`/`br` nén representation body, khác HPACK/QPACK của H2/H3. **Không khẳng định có `Accept-Encoding: gzip` thì response bắt buộc `Content-Encoding: gzip`.**

## 9. JSON contract: missing, null, empty, type và precision

Ba objects sau khác nhau:

```json
{"productId":42,"quantity":2}
```

```json
{"productId":42,"quantity":null}
```

```json
{"productId":42}
```

Nếu `quantity` là required integer, chỉ trường hợp đầu hợp lệ. `"2"` (string) khác `2` (number); nếu mapper tự ép kiểu, cần quyết định có cho phép không trong contract.

| Nhóm | Cases |
| --- | --- |
| Presence | Missing/null/empty string |
| Types | Integer, decimal, string, boolean, object, array |
| Range | 0/1/99/100, negative, large overflow |
| String | Whitespace, Unicode, max length, control chars |
| Enum | Supported/unknown/mixed case |
| Arrays | Empty, max count, duplicates, nested errors |
| Dates | ISO 8601, UTC/offset, invalid and timezone boundary |
| Body | Empty, truncated, oversized, wrong Content-Length |

### 9.1. JSON object property order không phải contract

```json
{"productId":42,"quantity":2}
```

```json
{"quantity":2,"productId":42}
```

Không so raw JSON strings mà fail chỉ vì key order/whitespace khác; **parse JSON rồi validate type/value/invariants**. Array order có thể có ý nghĩa nếu API quy định.

### 9.2. Content-Encoding và độ dài

Với `Content-Encoding: gzip`, body trên wire là compressed bytes. Thư viện có thể decode trước khi ứng dụng thấy JSON string. `Content-Length` nếu gửi phản ánh số bytes phù hợp với encoded content theo HTTP semantics, không đơn giản là `JavaString.length()` sau giải nén.

## 10. JSON Schema: biến kỳ vọng thành rules

Schema **Draft 2020-12** cho request tạo đơn:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/order-create-request",
  "title": "CreateOrderRequest",
  "type": "object",
  "required": ["productId", "quantity"],
  "properties": {
    "productId": {"type": "integer", "minimum": 1},
    "quantity": {"type": "integer", "minimum": 1, "maximum": 99}
  },
  "additionalProperties": false
}
```

- `required` phân biệt field thiếu.
- `type` bắt mismatch kiểu.
- `minimum`/`maximum` bắt boundary.
- `additionalProperties: false` là **lựa chọn strict request** để bắt typo; không bắt buộc mọi API.
- Với **response**, policy có thể chấp nhận thêm optional fields để giữ forward compatibility.

JSON Schema **không** kiểm được HTTP status, `Location`, auth, body completeness hoặc order bị tạo trùng nếu không kết hợp exchange/business assertions.

## 11. Status + fields + body phải thống nhất

```mermaid
flowchart TD
    R["HTTP response"] --> S["Status hợp lệ cho scenario"]
    R --> H["Headers/fields đúng semantics"]
    R --> B["Body schema và business invariants"]
    S --> P["Pass chỉ khi các ràng buộc cần thiết đều đúng"]
    H --> P
    B --> P
```

| Status | Cách kiểm |
| --- | --- |
| `200 OK` | Response schema/content/metadata đúng |
| `201 Created` | Resource tạo, `Location`/response theo contract |
| `202 Accepted` | Async operation, polling/status contract |
| `204 No Content` | **Không response content** |
| `206 Partial Content` | Range/`Content-Range`/body đúng |
| `304 Not Modified` | **Không response content**, validator/cache rules |
| `400 Bad Request` | Syntax/parameter error theo contract |
| `401 Unauthorized` | Authentication challenge; `WWW-Authenticate` khi thích hợp |
| `403 Forbidden` | Auth có nhưng không được phép |
| `404 Not Found` | Resource không có/không tiết lộ theo policy |
| `405 Method Not Allowed` | `Allow` phản ánh methods được phép |
| `406 Not Acceptable` | Negotiation không chọn được representation phù hợp |
| `409 Conflict` | Resource state conflict |
| `412 Precondition Failed` | ETag/conditional write thất bại |
| `413 Content Too Large` | Payload size rule |
| `415 Unsupported Media Type` | Unsupported request content type |
| `422 Unprocessable Content` | Semantically invalid content theo API design |
| `429 Too Many Requests` | Rate policy, `Retry-After` nếu API dùng |
| `500/502/503/504` | Server/gateway failures; status và origin cần phân biệt |

`400` hay `422` cho validation là quyết định **contract-specific**, không tự gán quy tắc cứng cho mọi provider.

### 11.1. Problem Details error representation

Có thể dùng `application/problem+json` theo RFC 9457:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "detail": "quantity must be between 1 and 99",
  "instance": "/v1/orders"
}
```

Test HTTP status thật và body `status` nhất quán; validate `type`/`title`/`detail`/`instance` theo semantics. `detail` có thể được localize, nên ưu tiên stable `type`/application error code thay vì exact English message nếu không công bố sự bất biến. Không lộ stack trace/SQL/token.

## 12. Negative tests cần state isolation

| Trường hợp | Kỳ vọng |
| --- | --- |
| Unsupported method | `405` + `Allow` |
| Path ID sai | `400`/`404` theo API |
| Query pageSize=0 hoặc quá max | Validation failure |
| Request `Content-Type: text/plain` | `415` |
| `Accept: application/xml` khi chỉ JSON | `406` nếu từ chối negotiation |
| Broken JSON syntax | `400` + no commit |
| Thiếu required property | Validation failure + no commit |
| `quantity=0`/`100` | Boundary failure |
| `quantity="2"` | Type error nếu strict |
| Unauthorized user | `401`/`403` theo case |
| Stale `If-Match` | `412`, no overwrite |
| Body quá lớn | `413` nếu kích hoạt |
| Unknown JSON key | Reject/ignore theo policy |
| Duplicate idempotency key | Một logical operation theo chính sách |

Không dùng production data để thử POST/DELETE, không chạy fuzzing hoặc rate-limit storms trên hệ thống không có quyền. Seed/cleanup fixtures hoặc dùng tenant test cô lập.

## 13. Boundary values và invariants

Với `quantity∈[1,99]`, thử:

```text
valid boundaries:      1, 99
near-invalid:          0, 100
typical:               2, 50
type-invalid:          "2", 2.5, null, [], {}
overflow candidates:   số quá lớn so với parser/schema
```

Test invariants hơn snapshot random:

- Order ID dương, không buộc bằng 9001.
- `productId` và `quantity` trong response khớp request.
- `status` là enum API cho phép.
- `Location` tới tài nguyên đúng; truy vấn lại nếu contract cam kết.
- Không phát sinh hai đơn với cùng idempotency key trong scope mà provider hỗ trợ.
- Nếu list endpoint công bố sort, kiểm tie-breaker và pagination ổn định.
- Không assert thứ tự JSON object keys.

## 14. Fixture và môi trường kiểm thử

```text
Given:
  Product P tồn tại và available.
  Product Q không tồn tại.
  User A có quyền tạo đơn.
  User B không có quyền đọc đơn của A.
  Database/test state được reset trước scenario.

When:
  POST /v1/orders với JSON hợp lệ.

Then:
  HTTP 201, Location, response schema,
  một operation logic với idempotency key đã công bố.
```

- Không giả định product ID minh họa tồn tại trong môi trường thật.
- Muốn test origin handler, cần tránh CDN cache che request.
- Muốn test cache, chạy riêng các trường hợp HIT/MISS/revalidation.
- MockMvc xác minh controller/filter/serialization tại mức test, **không thay thế** test TLS/gateway/CDN.
- Tất cả tests cần dữ liệu có thể tái lập, deterministic clocks hoặc timestamp tolerance, isolation và cleanup.


## 15. OpenAPI 3.1: mô tả contract ở mức HTTP exchange

**OpenAPI** giúp quản lý operation paths/methods, parameters, request bodies, response statuses, headers và schemas ở một nơi. Một trích đoạn **OpenAPI 3.1** cho hợp đồng đơn hàng mẫu:

```yaml
openapi: 3.1.0
info:
  title: Orders API (minh họa)
  version: 1.0.0
servers:
  - url: https://api.example.test
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Tạo đơn hàng
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrderRequest"
      responses:
        "201":
          description: Đơn hàng đã được tạo
          headers:
            Location:
              required: true
              description: URI tham chiếu đơn hàng mới
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400":
          description: JSON syntax sai
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "415":
          description: Request media type không được hỗ trợ
        "422":
          description: Dữ liệu đơn hàng không hợp lệ
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [productId, quantity]
      properties:
        productId:
          type: integer
          minimum: 1
        quantity:
          type: integer
          minimum: 1
          maximum: 99
      additionalProperties: false
    Order:
      type: object
      required: [id, productId, quantity, status]
      properties:
        id:
          type: integer
          minimum: 1
        productId:
          type: integer
          minimum: 1
        quantity:
          type: integer
          minimum: 1
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELED]
    Problem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
```

### 15.1. OpenAPI không tự đảm bảo runtime đúng

Một file spec hợp lệ vẫn có thể đi cùng implementation trả `quantity` dạng string. Kiểm thử cần:

1. Lint/validate OpenAPI syntax và references.
2. Sinh/generate các trường hợp kiểm HTTP operations.
3. Gọi **provider runtime** hoặc test harness.
4. Validate HTTP status, headers, schemas và domain invariants.
5. Đối chiếu interactions consumer thật dùng.
6. Gate breaking changes trong CI.

### 15.2. Phân biệt schema cho request với response

Trong ví dụ, `CreateOrderRequest` strict với `additionalProperties: false` để tránh typo. `Order` không áp cấm unknown properties, giúp consumer có thể nhận thêm optional response fields nếu policy forward-compatible.

Nếu API muốn `Idempotency-Key` optional, cần đổi spec và test; ở ví dụ **required** là lựa chọn minh họa. Header giới hạn `minLength`/`maxLength` không định nghĩa toàn bộ replay/expiry semantics; các quy tắc đó cần documentation và integration tests.

### 15.3. Không biến ví dụ thành “test snapshot tĩnh”

`Location` có thể chứa ID được sinh ngẫu nhiên. Test nên parse URI, xác nhận path/authority hợp lệ và query lại resource theo contract, chứ không assert luôn `/v1/orders/9001`.

## 16. Thiết kế ma trận kịch bản trước khi viết code

Bộ test tốt có **preconditions → request → expected status/fields/body → side effects → cleanup**:

| Case | Given | When | Then |
| --- | --- | --- | --- |
| Product tồn tại | ID hợp lệ đã seed | GET + Accept JSON | `200`, schema, ETag |
| Product không tồn tại | ID chưa seed | GET | `404`, error model |
| Invalid path ID | Path không parse được | GET | `400`/`404` theo contract |
| Không chấp nhận representation | Chỉ XML | GET | `406` nếu API chọn từ chối |
| Tạo đơn | Product hợp lệ | POST JSON + key mới | `201`, Location, đúng record |
| Tạo với JSON lỗi | State chưa đổi | POST invalid JSON | `400`, no new order |
| Quantity ngoài range | State chưa đổi | POST quantity=0 | `422` mẫu, no order |
| Media type sai | State chưa đổi | POST text/plain | `415` |
| Duplicate key | Order đã tạo | POST cùng key/payload | Không tạo thêm đơn trong scope |
| Key reuse payload khác | Key đã sử dụng | POST khác payload | Conflict/error theo idempotency policy |
| Không được phép | User B không sở hữu order | GET/DELETE order của A | `403`/`404` theo security policy |
| Stale ETag | Resource đã được cập nhật | If-Match ETag cũ | `412`, no mutation |
| Revalidation | Representation chưa đổi | If-None-Match đúng | `304`, no body |
| Method không hỗ trợ | Route hiện diện | PUT vào POST-only route | `405` + `Allow` |

### 16.1. Mỗi test phải biết nó đo tầng nào

- Unit validator test đo schema/range logic.
- HTTP handler/provider test đo request mapping và serialization.
- Gateway test đo routing và header normalization.
- Consumer contract test đo assumptions trong SDK/client.
- Real-network test đo TLS/ALPN/transport và timeouts.

Một **contract-test pass** trên MockMvc không có nghĩa CDN cache key hay HTTP/3 QPACK đúng; cần đặt đúng trách nhiệm của mỗi test.

## 17. Thực hành curl: đọc request và response như một hợp đồng

### 17.1. Kiểm tra HTTP GET với headers

```bash
curl --silent --show-error --include \
  --header 'Accept: application/json' \
  --header 'Accept-Language: vi' \
  'https://api.example.test/v1/products/42?locale=vi'
```

Kiểm: HTTP status, `Content-Type`, `Content-Language`, JSON schema, `Cache-Control`, `ETag`. `--include` hiển thị response headers; terminal không phải schema validator.

### 17.2. In rõ status và actual HTTP version

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'http_status=%{http_code} http_version=%{http_version}\n' \
  --http2 \
  'https://api.example.test/v1/products/42'
```

`%{http_version}` là protocol **curl thực dùng trên hop của transfer**. `--http2` có thể không đạt H2 nếu không có negotiation hỗ trợ; đừng coi flag là bằng chứng H2. API `/v1` trong path không phải protocol HTTP/1.1.

### 17.3. Gửi POST JSON và đọc Location

```bash
curl --silent --show-error --include \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --header 'Idempotency-Key: create-order-demo-002' \
  --data '{"productId":42,"quantity":2}' \
  'https://api.example.test/v1/orders'
```

Các xác nhận:

1. Status `201` đúng.
2. Response `Location` tồn tại và trỏ đúng resource (theo hợp đồng).
3. Response `Content-Type` phù hợp JSON.
4. Body parse được, `id` integer dương, `quantity=2`, `productId=42`.
5. Không có order duplicate khi thử key lặp theo policy.
6. Không hardcode order ID nếu runtime sinh ID động.

### 17.4. Kiểm lỗi media type và JSON syntax

```bash
# Gửi body trông như JSON nhưng khai báo text/plain.
curl --silent --show-error --include \
  --request POST \
  --header 'Content-Type: text/plain' \
  --data '{"productId":42,"quantity":2}' \
  'https://api.example.test/v1/orders'

# Content-Type JSON nhưng payload sai cú pháp JSON.
curl --silent --show-error --include \
  --request POST \
  --header 'Content-Type: application/json' \
  --data '{"productId":42,"quantity":' \
  'https://api.example.test/v1/orders'
```

Trong contract mẫu, kỳ vọng tương ứng `415` và `400`; provider khác có thể định nghĩa cách phân loại khác. Nếu có security requirements, thiếu Authorization có thể khiến request bị chặn **trước** parsing; setup credentials hợp lệ khi test validation.

### 17.5. Kiểm 405/Allow

```bash
curl --silent --show-error --include \
  --request PUT \
  --header 'Content-Type: application/json' \
  --data '{"productId":42,"quantity":2}' \
  'https://api.example.test/v1/orders'
```

Nếu `405` được trả, phải kiểm `Allow`. Tuy nhiên reverse proxy/auth layer có thể chặn trước routing; test cần được thiết kế với environment/authorization phù hợp để xem đúng provider method handling.

### 17.6. curl exit code khác HTTP status

Mặc định, `curl` có thể thoát exit code **0 ngay cả khi HTTP response là `404`/`422`**, vì transfer thành công về mặt transport. Tùy chọn `--fail-with-body` (khi build hỗ trợ) giúp coi status từ 400 trở lên là failure theo curl exit semantics nhưng vẫn giữ response body.

Không ghi automation chỉ dựa vào shell exit code mà bỏ qua HTTP status. Và một lỗi DNS/TLS/connect có thể không tạo HTTP status nào.

### 17.7. Hạn chế log thông tin nhạy cảm

`--verbose`/`--trace` có thể lộ `Authorization`, cookies, query tokens và PII. Chỉ test endpoints được phép; redaction trước khi share logs.

## 18. Viết shell smoke test nhỏ nhưng không nhầm status

Một ví dụ POSIX shell cho endpoint read-only có sẵn fixture (không chạy trên production nếu chưa có quyền):

```bash
#!/bin/sh
set -eu

URL='https://api.example.test/v1/products/42'

# curl trả HTTP status; lưu body vào file tạm theo script test.
BODY_FILE="$(mktemp)"
trap 'rm -f "$BODY_FILE"' EXIT HUP INT TERM

STATUS="$(curl --silent --show-error \
  --output "$BODY_FILE" \
  --write-out '%{http_code}' \
  --header 'Accept: application/json' \
  "$URL")"

if [ "$STATUS" != '200' ]; then
  echo "FAIL: expected 200, actual=$STATUS" >&2
  exit 1
fi

# Đây mới là HTTP status smoke test; JSON/schema phải validate riêng.
echo "PASS: GET 200"
```

**Giới hạn:** script này không chứng minh body hợp lệ hay Content-Type đúng. Thêm schema validator/HTTP tests của language phù hợp để có **full contract verification**. Không dùng temp file để lưu response chứa PII mà không có chính sách bảo vệ.

## 19. Java 17 HttpClient: verify method/URI/status/headers

JDK 17 có `java.net.http.HttpClient` để gửi HTTP/1.1 hoặc HTTP/2. Nó không có HTTP/3 trong standard API JDK 17.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class HttpContractSmokeDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42?locale=vi"))
            .timeout(Duration.ofSeconds(6))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> res = client.send(
            req,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (res.statusCode() != 200) {
            throw new AssertionError(
                "Expected 200; actual=" + res.statusCode());
        }

        String contentType = res.headers()
            .firstValue("Content-Type")
            .orElseThrow(() -> new AssertionError(
                "Missing Content-Type"));

        if (!contentType.toLowerCase(java.util.Locale.ROOT)
                .startsWith("application/json")) {
            throw new AssertionError(
                "Unexpected Content-Type: " + contentType);
        }

        if (res.headers().firstValue("ETag").isEmpty()) {
            throw new AssertionError("Missing ETag");
        }

        System.out.println("HTTP version used: " + res.version());
        System.out.println("Status, Content-Type and ETag: PASS");
    }
}
```

### 19.1. Java code này xác minh được gì?

- HTTP client gửi đúng GET đến URI đã tạo.
- Kết quả có `200`, `Content-Type` compatible prefix và `ETag` theo hợp đồng mẫu.
- `res.version()` báo **actual transfer version**, không phải API version.
- Redirect `3xx` sẽ không tự follow, nhờ `Redirect.NEVER`.
- Cần thêm JSON parser/schema validator để thực sự kiểm `id`, `priceMinor`, `name`, `available`.

### 19.2. Không parse JSON bằng contains/regex

Ý tưởng yếu:

```java
// Không đủ để kiểm contract:
boolean looksOkay = res.body().contains("\"quantity\":2");
```

Nó phụ thuộc serialization whitespace/order, có thể trùng trong nested text và không xác minh JSON syntax. Dùng Jackson, JSON-B hoặc JSON Schema validator tương thích để parse thành tree/model, rồi assert type/value.

### 19.3. BodyHandlers.ofString có giới hạn

Dùng `ofString()` cho body nhỏ. Với response lớn/streaming, dùng handler phù hợp, giới hạn bytes và **đọc/đóng body đúng cách**; HTTP status đã đến không chứng minh body nhận hoàn chỉnh.

## 20. Java + Jackson: kiểm schema bằng typed assertions

Ví dụ với **Jackson Databind** (dependency ngoài JDK: `com.fasterxml.jackson.core:jackson-databind`, version phù hợp môi trường):

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class ProductJsonContract {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static void assertProductJson(String json) throws Exception {
        JsonNode root = MAPPER.readTree(json);

        if (!root.isObject()) {
            throw new AssertionError("Expected JSON object");
        }
        if (!root.path("id").isIntegralNumber()
                || root.path("id").longValue() < 1) {
            throw new AssertionError("id must be positive integer");
        }
        if (!root.path("name").isTextual()
                || root.path("name").textValue().isBlank()) {
            throw new AssertionError("name must be nonempty string");
        }
        if (!root.path("priceMinor").isIntegralNumber()
                || root.path("priceMinor").longValue() < 0) {
            throw new AssertionError("priceMinor must be nonnegative");
        }
        if (!root.path("currency").isTextual()) {
            throw new AssertionError("currency must be a string");
        }
        if (!root.path("available").isBoolean()) {
            throw new AssertionError("available must be boolean");
        }
    }
}
```

Code này là **một phần của conformance test**, không thay toàn bộ JSON Schema: nó chưa kiểm currency enum, required unknown field policy, numeric overflow ngoài Java long hoặc media type. Hãy dùng validator tương thích JSON Schema draft đã chọn khi muốn enforce schemas đầy đủ.

## 21. Spring Boot: kiểm thử provider qua MockMvc

Một ví dụ Spring MVC tối giản, có validation. Để chạy, cần dependencies **Spring Web**, **Bean Validation** và **Spring Test/JUnit 5**, tương thích version framework:

```java
package example.contract;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.URI;

@RestController
@RequestMapping("/v1/orders")
public class OrdersController {
    public record CreateOrder(
        @Min(1) long productId,
        @Min(1) @Max(99) int quantity
    ) {}

    public record Order(
        long id,
        long productId,
        int quantity,
        String status
    ) {}

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<Order> create(
            @Valid @RequestBody CreateOrder input) {

        // Demo: ID cố định chỉ để dễ minh họa, không phải production.
        Order order = new Order(
            9001L,
            input.productId(),
            input.quantity(),
            "CREATED"
        );

        return ResponseEntity
            .created(URI.create("/v1/orders/" + order.id()))
            .body(order);
    }
}
```

Với controller này:

- `@PostMapping` chọn method/path/consumes/produces.
- `@Valid` cần validation infrastructure.
- `@Min`/`@Max` kiểm range nhưng primitive `long/int` không diễn đạt missing-vs-zero-vs-null tốt; API production nên dùng boxed types với `@NotNull` hoặc input model thích hợp.
- Demo **không thực sự triển khai idempotency**, authorization, persistence hay error envelope theo hợp đồng mẫu.
- Vì vậy test phải đánh dấu rõ phạm vi **controller-only** và không tuyên bố toàn bộ order contract đã triển khai.

### 21.1. MockMvc test method/status/Location/JSON

```java
package example.contract;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class OrdersControllerContractTest {
    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new OrdersController())
        .build();

    @Test
    void createReturns201LocationAndBody() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42,\"quantity\":2}"))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                "Location", "/v1/orders/9001"))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value(9001))
            .andExpect(jsonPath("$.productId").value(42))
            .andExpect(jsonPath("$.quantity").value(2))
            .andExpect(jsonPath("$.status").value("CREATED"));
    }

    @Test
    void wrongMediaTypeIsRejected() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType(MediaType.TEXT_PLAIN)
                .content("not-json"))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void unsupportedMethodIsRejected() throws Exception {
        mvc.perform(put("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
            .andExpect(status().isMethodNotAllowed())
            .andExpect(header().exists("Allow"));
    }
}
```

### 21.2. Những giới hạn phải công khai

- `standaloneSetup` là test của **controller/mapping/serialization tại scope được cấu hình**, không chạy tất cả filters/security/exception handlers như production.
- `jsonPath` thường cần các dependencies hỗ trợ JSONPath do Spring Test cung cấp trong project; verify version/dependency.
- Test `405`/`Allow` được kỳ vọng bởi HTTP/Spring handler mapping nhưng controller advice, security filter hoặc proxy có thể thay response.
- Đoạn controller không hiện thực duplicate-idempotency-key behavior; **không viết test pass cho điều chưa triển khai**.
- Nếu muốn kiểm error model/validation thật, cần thêm `ControllerAdvice`, validator và `@WebMvcTest`/`@SpringBootTest` phù hợp.
- Không coi MockMvc là phép kiểm tra ALPN, TCP keep-alive hay actual HTTP/2/H3 wire protocol.

## 22. Consumer contract tests: điều client thực sự dựa vào

Một consumer có thể khai báo tương tác:

```text
Given: Product #42 exists
When:
  GET /v1/products/42
  Accept: application/json

Then:
  HTTP status = 200
  Content-Type compatible with application/json
  JSON.id is integer
  JSON.name is nonempty string
  JSON.priceMinor is integer >=0
  JSON.currency is supported code
```

Consumer tests dùng stub để phát triển song song, sau đó **provider verification** phải chạy cùng interactions với implementation thật. Công cụ như Pact có thể quản lý interactions/provider states, nhưng không bắt buộc phải dùng một công cụ cụ thể mới gọi là contract testing.

### 22.1. Provider states cần kiểm soát

- Product #42 exists.
- Product #99 has been deleted.
- User A has permission; User B does not.
- Order state is CREATED vs CONFIRMED.
- ETag old/new states tồn tại khi test concurrency.

Provider phải setup các states đó trong môi trường test; không gắn vào data production tình cờ.

### 22.2. Không overfit dynamic values

Với `Location: /v1/orders/{id}`, consumer matcher nên kiểm URI shape và ID hợp lệ thay vì giá trị ID cố định. Với response JSON, kiểm fields consumer cần nhưng chấp nhận optional fields theo policy.

## 23. Kiểm thử cache contract: GET, ETag, 304, Vary

`GET` có thể được cache theo HTTP rules. Một hợp đồng read API nên kiểm **validator semantics**, không chỉ field presence.

### 23.1. First GET

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-v3"
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bút bi"}
```

### 23.2. Conditional GET

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v3"
Accept-Language: vi

```

Nếu representation tương ứng chưa thay đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v3"
Vary: Accept-Language

```

**`304` không có response content.** Test nên xác minh:

1. Resource không thay đổi theo fixture.
2. Status `304` khi validator match và conditions phù hợp.
3. Không có response content.
4. Metadata validators/cache fields phù hợp.
5. Khi resource đổi, request có validator cũ phải trả representation mới theo rules.
6. Nếu representation thay đổi theo `Accept-Language`, `Vary` phải phản ánh điều ấy để cache không trộn variants.

### 23.3. Cache-Control no-cache khác no-store

- `no-store`: không lưu response theo caching semantics.
- `no-cache`: response có thể lưu nhưng phải validate trước reuse theo rules.
- `max-age`: freshness lifetime của representation.
- `ETag`: validator, không phải socket ID.
- `Vary`: cache variant selection.
- Browser memory cache HIT có thể không tạo **network request**; test origin behavior cần tránh kết quả bị cache che.

### 23.4. Cache 304 không cần body nhưng vẫn có request

Một CDN revalidation `If-None-Match` có thể tạo upstream request và nhận `304`; fresh cache HIT có thể không tạo upstream request. Khi đọc logs, phân biệt hai tình huống và actual protocol theo hop.

## 24. Conditional write: If-Match và chống lost update

Hai clients đọc cùng sản phẩm và cùng muốn cập nhật. Không kiểm preconditions có thể khiến client B ghi đè thay đổi của client A.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Provider

    A->>S: GET /products/42
    S-->>A: 200, ETag "p42-v3"
    B->>S: GET /products/42
    S-->>B: 200, ETag "p42-v3"
    A->>S: PUT /products/42, If-Match "p42-v3"
    S-->>A: 200/204, new ETag "p42-v4"
    B->>S: PUT /products/42, If-Match "p42-v3"
    S-->>B: 412 Precondition Failed
```

Provider contract khi dùng optimistic concurrency:

- `If-Match` phải được kiểm trước khi thay đổi resource theo HTTP conditional semantics.
- Stale validator trả `412`, business state không bị ghi đè.
- Nếu API yêu cầu conditional request mà client không gửi, có thể trả `428 Precondition Required` theo policy.
- `ETag` là opaque validator; không parse `v3` từ chuỗi rồi coi là version number chuẩn.
- Strong vs weak validators có semantics khác; `If-Match` sử dụng strong comparison theo HTTP rules.

`409 Conflict` dành cho conflict theo resource state; `412` cho precondition thất bại. Không dùng hai mã này tùy tiện trong test mà bỏ qua nguyên nhân.

## 25. Redirect contract: 3xx Location và method semantics

Một provider có thể redirect endpoint đã đổi:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42
Content-Length: 0

```

Cần kiểm:

| Status | Theo redirect thường có gì cần nhớ? |
| --- | --- |
| `301`/`302` | Legacy behavior có thể đổi POST thành GET ở nhiều clients |
| `303` | Client thường follow bằng GET, trừ HEAD theo rules |
| `307`/`308` | Nếu follow, **giữ method và body** |
| `304` | Không phải Location redirect; là cache revalidation |

Contract test nên tắt auto-follow khi cần kiểm response trung gian, hoặc ghi nhận toàn redirect chain khi follow. Nếu Location đổi authority, kiểm credential scope, TLS certificate, cookies và URL allowlist.

### 25.1. Redirect tạo request khác

`GET /v1/products/42` trả `308` rồi client gọi `GET /v2/products/42` là **hai HTTP requests**. Có thể dùng hai connections/ALPN khác nhau. Test không gộp mọi status thành final `200` rồi bỏ qua việc redirect sai Location.

## 26. Idempotency và retries: kiểm transaction, không chỉ header

Một request `POST` có thể đã commit thành công ở origin nhưng response bị mất:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant G as Gateway
    participant O as Order Service
    participant DB as Database

    C->>G: POST /v1/orders + Idempotency-Key K
    G->>O: Forward POST
    O->>DB: COMMIT order #9001
    DB-->>O: COMMITTED
    Note over C,G: Connection reset / response không tới
    O-->>G: 201 Created + Location
    Note over C: Không chắc operation đã hoàn thành
```

Nếu client gửi POST lần nữa mà không có idempotency, có thể tạo **hai orders**.

### 26.1. Tests idempotency phải kiểm server-backed semantics

1. Gửi POST với key `K` và payload `P`.
2. Xác nhận một order logic được tạo.
3. Gửi lại `K` + `P` trong scope/time window API hỗ trợ.
4. Provider không tạo order logic thứ hai; response có thể theo replay policy đã công bố.
5. Gửi lại `K` với payload `Q` khác và kiểm conflict/rejection policy.
6. Thử các requests đồng thời với cùng key để phát hiện race.
7. Xác nhận expiry/scope của key theo contract, không giả định vĩnh viễn.
8. Không log idempotency keys có thể liên kết PII nếu policy cấm.

`Idempotency-Key` là một field theo API contract; **chỉ có header không đảm bảo exactly-once**. Thư viện retry, gateway và service adapter cũng cần **bounded attempts/backoff/jitter/total deadline** để không khuếch đại tải.

### 26.2. Retry safe/idempotent methods cũng cần giới hạn

- `GET`/`HEAD` có thể retry có kiểm soát nếu endpoint thật sự tuân safe semantics.
- `PUT`/`DELETE` idempotent theo intended effect nhưng cần xét preconditions và response/status sau attempt đầu.
- `POST`/`PATCH` không idempotent mặc định, cần idempotency contract nếu retry.
- Mất response **không chứng minh** request chưa tới origin.
- `425 Too Early` liên quan early-data/replay policy; không phải HTTP connection timeout chung.

## 27. Authentication/authorization là một phần contract, không phải CORS

Một test suite cần tách:

| Tình huống | Kỳ vọng |
| --- | --- |
| Thiếu credential vào protected endpoint | `401` với challenge thích hợp |
| Credential invalid/expired | `401` theo policy |
| Credential hợp lệ nhưng thiếu scope | `403` hoặc obfuscated `404` theo policy |
| User A đọc order của B | Không rò representation hoặc existence ngoài policy |
| Token expired trên pooled HTTP connection | Authorization vẫn bị kiểm tra; connection reuse không giữ auth hợp lệ |
| Browser CORS preflight | `OPTIONS` + CORS fields nếu policy hỗ trợ |
| Credential sang redirect origin mới | Không tự forward token/cookie trái scope |

### 27.1. CORS không phải authorization

`Access-Control-Allow-Origin` và preflight `OPTIONS` là cơ chế browser cross-origin access, **không thay quyền của backend**. Postman/curl có thể gọi API ngoài CORS restriction; server vẫn phải kiểm auth trên mọi request thực cần bảo vệ.

### 27.2. Cookie/Set-Cookie

Nếu API dựa vào cookies, test attributes theo contract/policy: `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, expiry. Không gộp nhiều `Set-Cookie` bằng dấu phẩy; không coi TCP connection identity là user session.

### 27.3. Error body không lộ secrets

`401`/`403`/`404`/`500` problem details không được vô tình lộ JWT, stack trace, SQL, credentials hay nội bộ topology. Test nên dùng pattern/invariant redaction hơn snapshot raw secrets.

## 28. HTTP/1.1, HTTP/2 và HTTP/3: contract giống ngữ nghĩa, khác wire

```mermaid
flowchart LR
    B["Browser"] -->|"H3 / QUIC"| E["CDN"]
    E -->|"H2 / TLS TCP"| G["Gateway"]
    G -->|"H1 / TCP/TLS"| O["Java Origin"]
```

Một request có thể mang cùng method/URI/headers/representation semantics qua ba hops nhưng:

- H1 có request line, `Host`, status line, `Content-Length`/chunked framing, `Connection` hop-by-hop.
- H2 dùng `:method`, `:scheme`, `:authority`, `:path`/`:status`, HPACK/DATA/`END_STREAM`.
- H3 dùng pseudo-headers, QPACK/DATA và QUIC stream FIN.
- `Connection`, `Keep-Alive`, `Transfer-Encoding`, `Upgrade`, `Proxy-Connection` và connection-nominated fields **không được forward nguyên** trong H2/H3.
- `TE: trailers` có ngoại lệ **request field** giá trị đúng `trailers`.
- API `/v1` không đồng nghĩa HTTP/1.1; ALPN `h2`/`h3` của từng connection không quyết định API route.

**Đừng viết hợp đồng end-to-end yêu cầu H2/H3 có `Connection: keep-alive`.** Test field mapping/connection-specific rules ở L7 gateway bằng suite chuyên biệt; HTTP semantics ở consumer/provider tests.

### 28.1. Response 200 chưa chắc body hoàn chỉnh

Nếu stream bị reset/QUIC connection đóng sau `:status=200` nhưng trước `END_STREAM`/FIN, transfer có thể không hoàn chỉnh. Contract/integration tests cho streaming/download cần kiểm byte count/checksum/completion, không chỉ status headers.

### 28.2. Protocol/version không phải hợp đồng tài nguyên trừ khi công bố

Một Java 17 client yêu cầu HTTP/2 có thể nhận HTTP/1.1 khi không thương lượng được. Nếu API chỉ cam kết HTTPS và semantics tương đương, test không nên fail chỉ vì actual version khác. Nếu h3 là requirement deployment, test riêng **transport capability/ALPN/QUIC**, không lẫn JSON schema.


## 29. Phân biệt HTTP status, application failure và transport failure

Một HTTP API contract test phải biết **khi nào có response HTTP** và khi nào không có.

| Quan sát | Có HTTP response status thực? | Nên test/log thế nào? |
| --- | --- | --- |
| `200` + body hoàn chỉnh | Có | Status + schema + invariants |
| `400`/`404`/`415`/`422` | Có | Error model, no unwanted mutation |
| `304` | Có | Không content, validator/cache semantics |
| `429 Too Many Requests` | Có | Rate policy, optional `Retry-After` |
| `503 Service Unavailable` | Có | Availability/error contract |
| `502`/`504` từ gateway | Có nếu gateway đã gửi | Phân biệt upstream cause với downstream status |
| DNS resolution error | Không | Client/network error separate category |
| TCP connect refused/timeout | Không | Transport connect failure |
| TLS certificate/ALPN mismatch | Không | TLS/protocol handshake failure |
| HTTP/2 `RST_STREAM` | Không tự là status | Stream-level protocol error |
| QUIC `CONNECTION_CLOSE` | Không tự là status | Transport-level close |
| Response headers `200` rồi body truncated | Có headers, **chưa hoàn chỉnh** | Transfer failure, integrity/length |
| Pool acquire timeout trước send | Không nhất thiết | Client resource/queue failure |

### 29.1. Không coi status=0 là HTTP status chuẩn

Một SDK/browser có thể biểu diễn network failure bằng `status=0` theo quy ước. HTTP **không định nghĩa status code 0**. Contract tests và dashboard nên tách `HTTP_ERROR_RESPONSE` khỏi `NETWORK_FAILURE`/`TIMEOUT`/`PROTOCOL_ERROR`.

### 29.2. Lỗi có thể sinh ở chặng khác

Nếu browser→CDN dùng H3, CDN→gateway H2 và gateway→origin H1, lỗi `504` có thể do gateway chờ origin, dù browser thấy response H3. Cần correlation ID và logs **theo hop** để biết ai tạo response.

### 29.3. Thời gian và retries có thể che lỗi

Một HTTP client có thể tự retry GET sau connection reset, khiến test thấy chỉ final `200`. Nếu bài test cần xác minh resilience, phải ghi **attempt count**, prior errors và elapsed budget; không chỉ assert final body. Với POST, retry không kiểm soát có thể tạo side effect trùng.

## 30. Payload format ngoài JSON: XML, form, multipart, binary

Không phải mọi HTTP content đều là JSON. Một contract có thể hỗ trợ:

| Media type | Kiểu dữ liệu | Điều cần xác nhận |
| --- | --- | --- |
| `application/json` | JSON document | Schema, Unicode, numeric precision |
| `application/problem+json` | Error details | Stable error type/code và HTTP status |
| `application/x-www-form-urlencoded` | Form fields | Percent/form encoding, repeated keys |
| `multipart/form-data` | Upload files + form parts | Boundary/part names/content types/sizes |
| `application/octet-stream` | Binary payload | Length/checksum/magic bytes |
| `text/csv` | CSV | Charset, delimiter, quoting, header semantics |
| `text/event-stream` | SSE streaming | Event framing, heartbeat, stream termination |
| `application/pdf` | Document | Media type, integrity/ranges/metadata nếu công bố |

### 30.1. Multipart boundary không cố định

Một HTTP client gửi multipart thường tạo random boundary. Test **không** nên assert boundary string đúng một hằng số, trừ khi API contract cụ thể cam kết nó. Cần parse MIME parts và kiểm phần dữ liệu theo tên/type/length.

### 30.2. JSON streaming không đồng nghĩa mỗi TCP frame là một record

HTTP/2 DATA frames và HTTP/3 DATA frames không tương ứng 1:1 với JSON objects hoặc business events. Với NDJSON/SSE, phải dùng **application-level framing/parser**. Test chunk boundaries ngẫu nhiên để bảo đảm client parser vẫn đúng.

### 30.3. Bytes được mã hóa không giống ký tự

Với UTF-8, tiếng Việt có ký tự nhiều bytes. Một test không được so `Content-Length` với số ký tự Java `String.length()`. Khi cần độ dài representation, đếm octets đúng encoding và content coding.

## 31. Compatibility contract: thế nào là breaking change?

Một API có thể muốn thay đổi mà không làm consumer cũ hỏng. Hãy so sánh **contract trước/sau**, không chỉ git diff của controller.

### 31.1. Ví dụ thay đổi

| Thay đổi provider | Mức rủi ro | Vì sao |
| --- | --- | --- |
| Thêm optional response field `shippingEstimate` | Thường tương thích nếu consumer bỏ qua unknown fields | Strict response parser có thể vẫn lỗi |
| Bỏ response field `priceMinor` mà consumer cần | **Breaking** | Required contract bị thiếu |
| Đổi `priceMinor` integer → string | **Breaking** | Schema/type khác |
| Đổi `status` từ enum `CREATED` → `NEW` | Có thể breaking | Consumer enum mapping |
| Thêm required request field `warehouseId` | **Breaking** | Client cũ không gửi |
| Nới request accepted range `quantity≤99` → 199 | Thường không phá client cũ | Nhưng consumer assumptions cần xem |
| Thắt range `quantity≤99` → 10 | **Breaking** với client gửi 11..99 | Trước hợp lệ nay bị reject |
| Đổi method `POST` → `PUT` | **Breaking** | Method semantics và request mapping |
| Đổi path `/v1/orders` → `/v2/orders` mà xóa old | **Breaking** | URI của client cũ không còn |
| Đổi `201` → `200` ở create | Breaking nếu status là contract | Client có thể cần Location/201 |
| Xóa `Location` của `201` được cam kết | **Breaking** | Không thể discover new resource như trước |
| Bỏ `ETag` hoặc `Vary` đang cam kết | Có thể breaking | Conditional requests/cache variants |
| Đổi auth scope/credential requirements | Có thể breaking/security significant | Client cũ không còn truy cập |
| Thêm field chỉ có trong error response | Tùy response parser | Strict clients có thể fail |
| Thay wording `detail`, giữ stable error type | Thường tương thích nếu detail không cam kết cố định | Test snapshot quá strict vẫn fail |
| Thay HTTP/1.1 → HTTP/2 mà giữ semantics | Không tự phá HTTP business contract | Transport/client capability cần kiểm riêng |

**Tương thích có điều kiện**, tùy consumer thật và compatibility policy. Một thay đổi “additive” vẫn có thể phá client có parser strict hoặc code dựa vào enum exhaustive switch.

### 31.2. Versioning không tự sửa breaking change

`/v2` giúp mở đường nâng cấp nhưng cần chiến lược migration: bảo trì `/v1` đủ lâu, contract version rõ, deprecation notice/process, đo clients còn dùng version cũ và test song song.

HTTP version `HTTP/2` và API path version `/v2` là **hai hệ thống version khác nhau**. Không đổi path chỉ vì transport từ h1 lên h2.

### 31.3. Consumer expectation phải thực tế

Nếu consumer dùng `id` và `name` nhưng không đọc `warehouseCode`, contract riêng của consumer có thể chỉ yêu cầu hai fields. Provider public contract vẫn có thể công bố nhiều fields hơn. **Consumer-driven tests không thay provider's full public API spec**.

## 32. Schema evolution: nullability, unknown fields, enums, số lớn

### 32.1. Optional khác nullable

Nếu thêm response field:

```json
{"id":42,"name":"Bút bi","discountPercent":null}
```

Có ít nhất ba trạng thái:

- Field không có.
- Field có với `null`.
- Field có với một số hợp lệ.

Một client model primitive/strict parser có thể không xử lý giống nhau. Contract/versioning cần định nghĩa optional/nullable, default và khi nào field xuất hiện.

### 32.2. Enum cần policy cho unknown values

Consumer có thể nhận `status` mới `ON_HOLD`. Nếu client switch chỉ hỗ trợ `CREATED`/`CONFIRMED`/`CANCELED` và throw exception, provider thêm enum value có thể là breaking change. Xem xét schema enum/open enum và fallback handling theo policy đã thống nhất.

### 32.3. Numeric precision

JSON number có thể vượt JavaScript safe integer range; client JS có nguy cơ mất precision nếu số ID quá lớn. Nếu public API dùng 64-bit IDs, cần quyết định representation integer/string và test multi-platform consumers. **Đừng âm thầm đổi integer → string mà không version/contract agreement.**

### 32.4. Timestamp timezone

Nếu response công bố `createdAt` theo RFC 3339 với offset, test parser chấp nhận `Z` và offset được phép, không phụ thuộc timezone host CI. Không assert timestamp bằng thời điểm system clock ±0 ms; dùng controllable clock hoặc tolerance phù hợp.

## 33. Contract test coverage: cả positive lẫn negative

Một ma trận thực dụng:

| Chiều | Positive | Negative/boundary |
| --- | --- | --- |
| Method | GET/POST đúng route | Unsupported method, `Allow` |
| URL path | Existing ID | Missing/malformed/encoded/trailing slash |
| Query | Valid filters/page | Missing/duplicate/out-of-range/unknown |
| Content-Type | application/json | text/plain, missing when required, unsupported charset |
| Accept | Supported media type | Unsupported media type, q=0, wildcard |
| Headers | Valid auth/validator/key | Missing/expired/duplicate/malformed |
| JSON | Valid required/type/range | null, extra fields, overflow, invalid encoding |
| Status | `200`/`201`/`204` | `4xx`/`5xx` scenarios defined |
| Location | Valid created URI | Wrong resource/origin |
| Cache | ETag + matching 304 | Stale validator, variant mismatch |
| Redirect | 307/308 preserve method | Loop, unsafe credential forwarding |
| Retry | Safe GET, supported idempotency key | Duplicate POST/race/replay |
| Compatibility | Old consumer with new provider | Removed required field/type/enum change |
| Transport | H1/H2/H3 equivalence if supported | Reset/truncation/timeout and no status |

### 33.1. Đừng đếm coverage bằng số HTTP status đơn thuần

Hai tests đều trả `200` nhưng một test kiểm đúng JSON/ETag và test kia chỉ kiểm status không có cùng giá trị. Ngược lại, một test có 20 assertions nhưng chỉ một fixture happy path vẫn có thể bỏ sót lỗi boundary.

Coverage nên xét **contract dimensions × scenarios × consumer/provider combinations**.

## 34. CI pipeline: contract là một cổng tương thích

```mermaid
flowchart TD
    A["Pull request: spec hoặc provider code thay đổi"] --> L["Lint OpenAPI/JSON Schema"]
    L --> S["Static spec breaking-change diff"]
    S --> U["Unit + schema validation tests"]
    U --> P["Provider contract tests/runtime"]
    P --> C["Verify consumer interactions"]
    C --> I["Integration/gateway negative and cache tests"]
    I --> G{"Có regression/breaking change?"}
    G -->|"Có"| F["Fail PR hoặc yêu cầu migration/version plan"]
    G -->|"Không"| D["Stage/canary + monitoring"]
```

### 34.1. Một quy trình đề xuất

1. **Spec-as-code**: version-control OpenAPI/JSON Schemas.
2. Validate syntax, references, unique operation IDs, documented errors.
3. Tạo examples/fixtures hợp lệ cho mỗi required schema và boundary.
4. Run provider tests với test DB/state isolation.
5. Run consumer interaction tests hoặc verify against provider build.
6. Test proxy/gateway mapping nơi có thể thay header/framing.
7. So API spec cũ/mới, chặn changes đã được phân loại breaking.
8. Kiểm thử compatibility matrix với SDK/clients còn được hỗ trợ.
9. Deploy staged/canary, đo HTTP status và error-model regression.
10. Chỉ xóa deprecated fields/endpoints khi đã có migration contract.

### 34.2. Đừng làm CI flaky vì dynamic data

- Không dựa vào network public internet để seed product #42.
- Không dùng wall clock chính xác trong assertion nếu có thể inject/test clock.
- Tránh test order phụ thuộc thứ tự chạy suite.
- Không reuse idempotency keys giữa test runs/parallel workers nếu scope có thể va chạm.
- Làm sạch DB/cache state hoặc chạy isolated tenant.
- Không snapshot `Date`, request IDs hay random IDs như hằng bất biến.
- Retry test case flaky **không** tự sửa root cause; phải phân tích async/concurrency/timeouts.

### 34.3. Nếu consumer và provider deploy độc lập

Consumer-driven contracts có ích khi các teams deploy không cùng lúc. Cần quản lý contract versions, environment/branch state, provider verification results và quy tắc release. Không nên pass “mock của consumer” rồi deploy provider khi chưa từng verify với các interactions được hỗ trợ.

## 35. Observability: khi contract tests vẫn pass nhưng production khác

Một gateway hoặc CDN có thể thay đổi response so với direct-origin tests. Hãy log **đủ thông tin để truy dấu** nhưng không lộ bí mật.

```text
trace_id:         8ab... (đã rút gọn)
operation:        GET /v1/products/{id}
method:           GET
request_origin:   https://api.example.test
client_protocol:  HTTP/3
edge_cache:       MISS
upstream_protocol:HTTP/2
response_status:  200
response_mime:    application/json
schema_version:   product-response-v1
response_complete:true
contract_check:   PASS
```

Đây là tên trường log **gợi ý**, không phải chuẩn bắt buộc của proxy.

### 35.1. Cần phân biệt các lớp lỗi

- Client input mismatch → `400`/`415`/`422` theo API contract.
- Gateway routing mismatch → `404`/`502`/`504` hoặc protocol errors tùy nơi.
- Provider schema regression → `200` nhưng body sai type.
- Browser cached response → có thể không có origin call.
- H3→H2→H1 translation → HTTP version khác per hop, semantics vẫn phải đúng.
- Body truncated → status headers có thể đã đến, response chưa complete.
- Client auth token expired → `401` dù TCP connection vẫn reusable.

### 35.2. Thông tin nhạy cảm cần redaction

Không log Authorization tokens, passwords, payment payloads, cookies, user email hoặc raw problem details chứa PII chỉ để debug contract. Dùng contract-check result, hashed/correlated identifiers theo policy và các metrics tổng hợp.

## 36. Một playbook khi API trả 200 mà client vẫn lỗi

Ví dụ consumer báo “`GET /v1/products/42` trả 200 nhưng parse thất bại”:

1. Xác nhận **request URI, method, query** và actual endpoint.
2. Có redirect chain hoặc cached response nào không?
3. Xem `Content-Type`/`Content-Encoding`; body có thật JSON hay đã nén?
4. Response status có thực sự 200 ở hop client và **body complete** không?
5. Parse body bằng JSON parser; loại syntax/type mismatch.
6. So JSON với schema: required/nullability/enums/numeric precision.
7. Xem consumer SDK version và unknown-field handling.
8. Đối chiếu provider runtime build với OpenAPI version đã publish.
9. Kiểm `Accept`/`Accept-Language` và `Vary`; client đang nhận variant khác?
10. Xem gateway/CDN có transform `Content-Encoding`/`Content-Length`/headers sai?
11. Đối chiếu trace IDs theo từng hop, không gộp ALPN/browser và origin.
12. Reproduce trong test fixture, thêm regression contract test và root-cause fix.

### 36.1. Decision tree

```mermaid
flowchart TD
    A["Consumer báo API lỗi"] --> B{"Có HTTP response status?"}
    B -->|"Không"| N["Network/TLS/connect/timeout/stream protocol error"]
    B -->|"Có"| C{"HTTP status theo contract?"}
    C -->|"Không"| S["Method/URL/auth/routing/status regression"]
    C -->|"Có"| D{"Response fields hợp lệ?"}
    D -->|"Không"| H["Content-Type/Location/ETag/Vary/encoding"]
    D -->|"Có"| E{"Body hoàn chỉnh và parse được?"}
    E -->|"Không"| T["Framing, compression, truncation"]
    E -->|"Có"| F{"Schema/invariants/consumer expectations?"}
    F -->|"Không"| V["Provider/consumer compatibility regression"]
    F -->|"Có"| G["Kiểm cache/redirect/state/timing và business logic"]
```

## 37. Những ngộ nhận phổ biến

- **“Contract test chỉ cần HTTP 200.”** Sai. Cần method/URL/fields/body/schema/status.
- **“HTTP 201 luôn nghĩa response JSON hợp lệ.”** Sai. Phải kiểm Content-Type/body/Location theo contract.
- **“Snapshot một response là đủ.”** Sai. Dynamic values/boundaries/negative paths rất quan trọng.
- **“Mock pass chứng minh provider runtime đúng.”** Sai.
- **“Provider tests thay được mọi consumer expectations.”** Sai.
- **“GET được phép tạo đơn miễn trả 200.”** Sai về safe semantics.
- **“PUT/DELETE idempotent nghĩa response hai lần giống hệt.”** Sai.
- **“HEAD phải trả `{}` như GET.”** Sai. HEAD không có response content.
- **“Method không được hỗ trợ luôn phải trả 500.”** Sai, có 405/501 semantics.
- **“405 không cần Allow.”** Sai.
- **“API /v1 là HTTP/1.1.”** Sai. API version khác HTTP transport version.
- **“Path và query luôn case-insensitive.”** Sai, cần đúng URI/parameter contract.
- **“Query key không thể lặp.”** Sai.
- **“Percent-encoded slash luôn được mọi proxy xử lý như nhau.”** Sai.
- **“Field name Content-Type phải luôn viết đúng hoa/thường trên wire.”** Sai.
- **“Content-Type và Accept cùng có nghĩa.”** Sai.
- **“Accept-Encoding: gzip buộc server nén mọi response.”** Sai.
- **“Content-Length bằng Java String.length().”** Sai.
- **“JSON null giống field absent.”** Sai.
- **“JSON string `"2"` giống integer `2`.”** Sai.
- **“JSON object property order là contract.”** Thường sai.
- **“Schema additionalProperties:false luôn tốt cho response.”** Không chắc, ảnh hưởng forward compatibility.
- **“422 là status bắt buộc cho mọi validation error.”** Sai, tùy contract.
- **“400 là status bắt buộc cho mọi business conflict.”** Sai.
- **“204/304 phải có JSON body để validate.”** Sai.
- **“ETag là số version cần parser phân tích.”** Sai, ETag opaque validator.
- **“`Cache-Control: no-cache` nghĩa không lưu response.”** Sai.
- **“`Vary` không cần khi representation phụ thuộc Accept-Language.”** Có thể gây cache variant bug.
- **“307/308 redirect có thể tùy ý đổi POST thành GET.”** Sai khi follow theo semantics.
- **“Idempotency-Key tự bảo đảm exactly-once.”** Sai.
- **“POST timeout chứng minh server chưa commit.”** Sai.
- **“401 và 403 là hai status tùy tiện thay nhau.”** Sai, auth semantics khác.
- **“CORS thay thế API authorization.”** Sai.
- **“Response 200 headers chứng minh body hoàn chỉnh.”** Sai.
- **“H2/H3 phải mang Connection: keep-alive như H1.”** Sai.
- **“ALPN h3 có thể suy ra từ /v3 API path.”** Sai.
- **“TCP reset luôn kèm HTTP 502.”** Sai, có thể không có HTTP response.
- **“Thêm optional response field luôn tương thích mọi consumer.”** Không chắc với strict parsers.
- **“Đổi integer thành string không ảnh hưởng client.”** Sai.
- **“Tăng số assertions tức coverage chắc chắn tốt.”** Không đủ.
- **“CI test pass nghĩa production CDN/gateway cũng đúng.”** Cần test/monitor đúng tier.

## 38. Checklist trước khi merge/deploy API change

1. Hợp đồng operation/method/path/query đã được cập nhật có chủ đích?
2. Path parameters có type/range, encoding/canonicalization policy?
3. Request fields required/optional/duplicates/accepted media types được định nghĩa?
4. Request body schema kiểm missing/null/type/range/unknown keys?
5. Response status list và `Location`/`Allow`/`WWW-Authenticate` đúng semantics?
6. Response representation schema, content encoding, size, charset đúng?
7. Error model chuẩn/ổn định, không leak stack traces/credentials?
8. Headers case/normalization phù hợp H1/H2/H3, không forward hop-by-hop fields?
9. Content negotiation có `Accept`/`Accept-Language`/`Vary` consistency?
10. Cache `ETag`/`If-None-Match`/`304` và freshness rules được test?
11. Conditional writes `If-Match`/`412` tránh lost updates nếu API hỗ trợ?
12. Redirect `3xx Location` không leak credentials, method semantics đúng?
13. Auth/security policy và unauthorized access tests có?
14. Idempotency key scope, duplicate/race and changed payload behavior có?
15. Retry budgets/transport failure classification có?
16. Content body completeness/truncation được xử lý?
17. OpenAPI/JSON Schema hợp lệ, version/required fields đồng bộ?
18. Consumer-driven tests đã verify trên provider build mới?
19. Compatibility diff đã chỉ ra breaking changes và migration plan?
20. CI fixtures độc lập, không hardcode dynamic IDs/time?
21. Gateway/CDN behavior test đúng khi thay đổi routing/caching?
22. Logs/metrics tách HTTP response failures khỏi network errors?
23. Có staged rollout/rollback và đo error/schema regression?
24. Không chạy negative/security tests gây ảnh hưởng bên ngoài môi trường được phép?

## 39. Bài tập tự kiểm tra

**Tình huống A.** Một provider trả `201` khi POST nhưng thiếu `Location` dù public API công bố field đó là required. Test có pass không?

**Tình huống B.** Response là `201` với body `{"quantity":"2"}`, trong khi contract nói integer. Lỗi gì?

**Tình huống C.** Consumer test dùng mock trả số nguyên đúng nhưng provider thật trả string. Vì sao consumer test vẫn pass?

**Tình huống D.** HTTP response `200` chứa `Content-Type: text/plain` nhưng body là JSON và contract yêu cầu JSON content type. Có pass không?

**Tình huống E.** `GET /v1/orders/create` vô tình tạo order. Nó vi phạm property nào?

**Tình huống F.** `PUT` hai lần làm final resource giống nhau nhưng lần đầu `201`, lần hai `204`. Có thể vẫn idempotent không?

**Tình huống G.** `HEAD /v1/products/42` có body JSON. Có phù hợp HEAD semantics không?

**Tình huống H.** `PUT /v1/orders` không được phép và server trả `405` nhưng không có `Allow`. Thiếu gì?

**Tình huống I.** Client gửi `/v1/products/abc`, API công bố malformed IDs → `400` nhưng provider trả `500`. Test nên phát hiện gì?

**Tình huống J.** Query `tag=a&tag=b` được proxy chỉ giữ `tag=b`, trong khi contract yêu cầu list cả hai. Sai ở đâu?

**Tình huống K.** Path segment chứa Unicode được percent-encoded; gateway và origin decode khác nhau. Nhóm test nào cần thêm?

**Tình huống L.** `Content-Type: application/json` và `Accept: application/pdf` có giống ý nghĩa nhau không?

**Tình huống M.** Client gửi `Accept: application/xml`, chỉ JSON được hỗ trợ và contract công bố trả `406`. Provider trả JSON `200`. Kết luận?

**Tình huống N.** Request có `Accept-Encoding: gzip` nhưng response uncompressed JSON. Có tự vi phạm HTTP contract không?

**Tình huống O.** Response H2 hiển thị `content-type` lowercase. Test yêu cầu literal `Content-Type` hoa chữ C/T. Test nào sai?

**Tình huống P.** Request JSON `quantity:null` nhưng schema `type: integer`, required. Hợp lệ không?

**Tình huống Q.** `{"quantity":2}` và `{"quantity":"2"}` có cùng type không?

**Tình huống R.** Hai JSON objects chỉ khác thứ tự keys. Có nên fail contract test không?

**Tình huống S.** Contract response cho phép optional fields, provider thêm `shippingEstimate`. Khi nào vẫn có thể break?

**Tình huống T.** Schema request có `additionalProperties:false` và client gửi field `quantitiy` sai chính tả. Kỳ vọng gì?

**Tình huống U.** Response có `204 No Content` nhưng body `{}`. Test nên xử lý thế nào?

**Tình huống V.** Response `304` có JSON body 100 bytes. Hợp lệ không?

**Tình huống W.** Conditional GET `If-None-Match` match ETag hiện tại. Vì sao `304` có ích?

**Tình huống X.** Cache trả tên tiếng Anh cho request `Accept-Language: vi` do không phân biệt variants. Nên kiểm field nào?

**Tình huống Y.** `If-Match` với stale ETag trên update trả `200` và ghi đè tài nguyên. Sai ở đâu?

**Tình huống Z.** `307` redirect sau POST làm client gửi GET. Có tuân redirect semantics không?

**Tình huống AA.** `308 Location` trỏ sang host khác và client forward Authorization token tùy tiện. Nguy cơ gì?

**Tình huống AB.** POST đã commit nhưng response bị mất, client retry không có idempotency. Hệ quả?

**Tình huống AC.** Gửi cùng idempotency key và cùng payload hai lần. Hợp đồng chống trùng phải kiểm điều gì?

**Tình huống AD.** Dùng lại idempotency key với payload khác. Provider nên có hành vi gì?

**Tình huống AE.** Provider thêm một required request field. Vì sao breaking cho consumer cũ?

**Tình huống AF.** Đổi response `priceMinor` từ integer sang string. Có thể phá consumer như thế nào?

**Tình huống AG.** JSON ID 64-bit được consumer JavaScript parse bằng number rồi sai giá trị. Contract cần quyết định gì?

**Tình huống AH.** `401 Unauthorized` và `403 Forbidden` phân biệt như thế nào?

**Tình huống AI.** Browser không thể gọi API do CORS, nhưng curl gọi được. Có nghĩa backend authorization đã đúng không?

**Tình huống AJ.** Một H3 client nhận HTTP status `200` qua CDN, origin Java log H1. Có thể cùng đúng không?

**Tình huống AK.** Test yêu cầu HTTP/2 HEADERS có `Connection: keep-alive`. Nên sửa test thế nào?

**Tình huống AL.** Java 17 HttpClient được cấu hình HTTP_2 nhưng response.version() HTTP_1_1. Contract JSON có tự sai không?

**Tình huống AM.** TCP reset trước khi nhận response, SDK ghi status=0. Có phải HTTP status 0 không?

**Tình huống AN.** Client thấy `:status=200` nhưng QUIC stream reset trước FIN và body thiếu. Thành công không?

**Tình huống AO.** Shell script chỉ nhìn curl exit code 0 cho response `422`. Vì sao có thể kết luận sai?

**Tình huống AP.** Một API test hardcode order ID=9001 và fail khi ID được sinh 9002. Có phải provider phá contract không?

**Tình huống AQ.** Product list không có sorting contract nhưng test assert thứ tự chính xác. Tại sao test dễ flaky?

**Tình huống AR.** Provider OpenAPI đã cập nhật nhưng runtime trả field khác schema. Gate nào sẽ phát hiện?

**Tình huống AS.** Provider contract pass trực tiếp origin, nhưng CDN cache trả wrong-language variant. Thiếu test gì?

**Tình huống AT.** Một regression `POST` chỉ xuất hiện dưới concurrency cùng idempotency key. Nên thêm test nào?

### Gợi ý đáp án

1. **A:** Không. `Location` required theo contract nhưng bị thiếu.
2. **B:** Schema/type mismatch integer→string dù status `201` đúng.
3. **C:** Stub-only test không verify provider runtime; cần provider verification.
4. **D:** Không. Content-Type là một phần contract.
5. **E:** Safe semantics của GET; crawler/prefetch có thể gây side effect.
6. **F:** Có. Idempotency về intended effect, không đòi status giống nhau.
7. **G:** Không. HEAD không có response content.
8. **H:** `405` phải có `Allow` field.
9. **I:** Provider vi phạm documented status/error mapping.
10. **J:** Query parsing/normalization không giữ repeated parameters đúng contract.
11. **K:** URI percent-encoding/path normalization và proxy-origin integration tests.
12. **L:** Không. Content-Type là representation gửi; Accept là response mong nhận.
13. **M:** Provider vi phạm negotiation policy đã công bố.
14. **N:** Không tự sai. Accept-Encoding cho phép, không bắt buộc gzip.
15. **O:** Test sai. H2/H3 encode lowercase field names; semantics case-insensitive.
16. **P:** Không. Null không phải integer.
17. **Q:** Không. Number/integer khác string.
18. **R:** Không, nếu object semantics giống nhau và contract không khóa order.
19. **S:** Consumer strict parser có thể reject unknown field; cần compatibility policy.
20. **T:** Reject/validation error theo strict input contract.
21. **U:** `204` không được có response content; contract test phải phát hiện.
22. **V:** Không. `304` không có response content.
23. **W:** Revalidation cho phép cache reuse representation đã lưu, giảm bytes.
24. **X:** `Vary: Accept-Language` và actual representation selection/cache key.
25. **Y:** Vi phạm conditional update/`If-Match`; stale precondition thường `412` theo rules.
26. **Z:** Không. `307`/`308` giữ method và body khi follow.
27. **AA:** Credential leak/cross-origin authorization policy violation.
28. **AB:** Có thể tạo order duplicate; cần server-backed idempotency/đối soát.
29. **AC:** Không tạo thêm logical order trong scope/time window; replay behavior đúng contract.
30. **AD:** Reject/conflict theo documented idempotency policy, không trộn hai operations.
31. **AE:** Client cũ không gửi field required mới nên requests trước hợp lệ nay bị reject.
32. **AF:** Strongly typed consumers/validators/serialization không còn khớp type.
33. **AG:** Representation/string-vs-number precision và multi-platform compatibility.
34. **AH:** 401 là authentication/challenge context; 403 là access forbidden theo semantics.
35. **AI:** Không. CORS là browser access policy, auth vẫn phải kiểm riêng.
36. **AJ:** Có. HTTP version theo từng hop qua proxy.
37. **AK:** Bỏ assertion forbidden field; test connection semantics qua H2 stack/controls nếu cần.
38. **AL:** Không tự sai. HTTP version preference/negotiation khác business content contract.
39. **AM:** Không. `status=0` là SDK convention, không phải HTTP status.
40. **AN:** Không. Transfer chưa complete dù headers từng có `200`.
41. **AO:** curl có thể exit 0 cho HTTP 422 vì transport thành công; phải đọc http_code.
42. **AP:** Không nhất thiết; test overfit dynamic ID, nên kiểm shape và query resource.
43. **AQ:** Thứ tự không cam kết; backend paging/DB ordering có thể khác hợp lệ.
44. **AR:** Runtime provider conformance/contract tests, không chỉ OpenAPI lint.
45. **AS:** Gateway/CDN cache variant integration test với `Vary`/content negotiation.
46. **AT:** Concurrent duplicate-key/replay integration test với kiểm business state.

## 40. Tài liệu chuẩn và thực hành tiếp

| Tham khảo | Nội dung cần đối chiếu |
| --- | --- |
| [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) | Methods, status, fields, preconditions, content negotiation, redirects |
| [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) | Cache-Control, Vary, validators, freshness |
| [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) | Request/response framing, connection fields |
| [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) | Pseudo-headers, streams, header restrictions |
| [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) | QUIC request streams, protocol semantics |
| [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) | `application/problem+json` error representation |
| [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) | Scheme/authority/path/query/fragment |
| [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html) | Operation/schema/requestBody/response/headers |
| [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) | Types, required, ranges, composition, validation |
| [RFC 3339 — Date/Time Format](https://www.rfc-editor.org/rfc/rfc3339) | Date-time interoperability khi schema dùng timestamps |

Các tài liệu trên là nguồn khái niệm/chuẩn; test setup, Spring/Java/curl options và behavior thật phải đối chiếu **version đang chạy**. Tránh lấy số dòng/ảnh chụp màn hình thành bằng chứng protocol wire nếu chưa có trace chính xác.

---

**Ghi nhớ:** **Một API contract test không chỉ assert status 200/201, mà phải kiểm đủ method, URL/route/query, request/response fields, body schema, status, HTTP semantics và business invariants.** Hãy ghi rõ positive/negative/boundary cases, dùng JSON Schema/OpenAPI để mô tả required/types/ranges, nhưng **luôn verify provider runtime**: mock consumer tự nó không chứng minh provider đúng. Kiểm `Content-Type` khác `Accept`, `401` khác `403`, `204`/`304` **không có response content**, `405` cần `Allow`, `201`/`Location` theo hợp đồng công bố, `ETag`/`Vary` cho cache và `If-Match` cho concurrency. **Không khóa cứng IDs/timestamps/thứ tự JSON object keys**, không nhầm API `/v1` với HTTP/1.1, không đòi HTTP/2/3 mang `Connection: keep-alive`. Khi response mất, tách **network error** khỏi HTTP status, xác minh **body hoàn chỉnh**, và **không retry POST mù quáng** nếu transaction có thể đã commit. Kết nối OpenAPI/JSON Schema, consumer-driven interactions, provider verification và compatibility gates vào CI để phát hiện breaking changes trước deploy.
