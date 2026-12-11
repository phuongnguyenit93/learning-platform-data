# Kiểm tra method, path, query, header và request body

## 1. Vì sao phải kiểm thử **request mà HTTP client thực sự gửi**?

Bài thuộc chương **Kiểm thử client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng tới xây dựng HTTP client tin cậy cho ứng dụng tích hợp: tạo URI, header, phương thức, body, đọc response, xác thực, timeout, retry, quản lý kết nối và xử lý tình huống mạng bất thường.

Giả sử Order Service gọi Partner Inventory API để giữ một mặt hàng:

```http
POST /v1/reservations?channel=WEB HTTP/1.1
Host: inventory.partner.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: idem-001

{
  "order_id": "ord-42",
  "sku": "SKU A/B",
  "quantity": 2
}
```

Một unit test chỉ mock `InventoryGateway.reserve()` và kiểm tra phương thức trả về `ReservationResult` có thể đều xanh ngay cả khi mã HTTP phía dưới:

- Dùng nhầm `GET` thay vì `POST`.
- Bỏ tiền tố `/v1` hoặc tạo double slash trong path.
- Gửi `sku` như một path fragment không được encode đúng, khiến `/` thành dấu phân đoạn.
- Gửi `channel=WEB` trong body thay vì query theo API contract.
- Bỏ `Authorization`, `Content-Type` hoặc `Idempotency-Key`.
- Dùng field `orderId` thay vì `order_id`.
- Encode một JSON string trong JSON object hai lần hoặc gửi sai quantity.
- Tạo request đúng ở attempt đầu nhưng bỏ header idempotency ở attempt retry.

**Điểm cần kiểm thử là HTTP request ở ranh giới integration — method, request target, query, headers và body mà downstream có thể quan sát — chứ không chỉ logic Java trước khi serialize.**

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **contract test của outbound HTTP request** với unit test business, test server/controller và end-to-end test.
2. Xác nhận chính xác HTTP method, path, query parameters, request headers và request body.
3. Kiểm tra URI encoding, Unicode, space, dấu `+`, `/`, `?`, `&`, repeated query parameters và giá trị rỗng.
4. Kiểm tra header case-insensitivity, required/forbidden headers, Bearer authentication và idempotency mà không rò secrets.
5. So sánh JSON body **theo cấu trúc/semantics** hoặc **theo byte** tùy hợp đồng, kể cả null/missing và unknown fields.
6. Dùng `MockRestServiceServer` cho Spring `RestClient` và HTTP server cục bộ (ví dụ OkHttp MockWebServer) cho JDK `HttpClient` và Spring `WebClient`.
7. Kiểm tra retries, timeout, redirects và streaming khi chúng làm thay đổi request đã gửi.
8. Xây test matrix positive/negative, assert chính xác số requests và chứng minh request sai **không** bị gửi.
9. Tránh test dễ vỡ vì header tự động, cổng động, thứ tự query không quan trọng hoặc formatting JSON.

**Bối cảnh kỹ thuật:** Java 17+, Spring Framework 6.1+ cho `RestClient` và `MockRestServiceServer.bindTo(RestClient.Builder)`, Spring WebFlux cho `WebClient`, JUnit 5 và ví dụ MockWebServer theo package `okhttp3.mockwebserver` của OkHttp 4.x. Với OkHttp 5.x hoặc phiên bản Spring khác, package/API và test dependency có thể khác; điều chỉnh theo BOM dự án. Đoạn mã minh họa được đánh dấu rõ nơi cần bổ sung import/configuration.

## 2. “Request đúng” nghĩa là gì?

Trước khi viết test code, biến hợp đồng của Partner API thành một bảng **đầu vào → HTTP wire contract**.

| Thành phần | Hợp đồng ví dụ | Cần assert |
|---|---|---|
| Method | `POST` | Chính xác `POST`, không phải `PUT` hay `GET` |
| Scheme/authority | `https://inventory.partner.example` | Đúng origin/host đã cho phép; không chuyển sang host ngoài allowlist |
| Path | `/v1/reservations` | Đúng prefix, segment, encoding, không có query lẫn vào path |
| Query | `channel=WEB` | Có key `channel` và value `WEB`, không duplicate ngoài contract |
| Header `Authorization` | `Bearer <token>` | Header có đúng scheme và token giả trong test; không lộ token trong log |
| Header `Content-Type` | `application/json` | Body được gửi dưới representation JSON |
| Header `Accept` | `application/json` | Client yêu cầu định dạng response phù hợp |
| Header `Idempotency-Key` | Key ổn định cho cùng business intent | Được gửi ở request có side effect, giữ nguyên qua retry |
| Request body | JSON object có `order_id`, `sku`, `quantity` | Mapping đúng field name, type, value, required/null |
| Số requests | 1 khi thành công; có policy retry rõ | Không phát sinh duplicate ngoài retry contract |
| Header bị cấm | Cookie/user token không thuộc audience | Không vô tình forward dữ liệu nhạy cảm |

### 2.1. Năm góc nhìn của một request

```mermaid
flowchart LR
    A[Input nghiệp vụ] --> B[Gateway method]
    B --> C[URI builder + headers + body serializer]
    C --> D[HTTP client transport]
    D --> E[Mock server / Partner API]
    E --> F[Test asserts observed request]
```

Đặt test ở nhiều ranh giới là hợp lý:

- **Unit test thuần:** kiểm tra validation và ánh xạ các giá trị business → request DTO.
- **Client contract test:** bắt HTTP request qua fake transport hoặc mock HTTP server, xác minh method/path/query/header/body.
- **Integration test:** dùng codec/request factory/connector gần với production, verify request trên local HTTP server.
- **Consumer-driven contract:** dùng OpenAPI/fixtures hoặc contract do bên sở hữu API công bố để tránh tự kiểm thử theo một giả định sai.

**Không nên mock chính gateway method đang được test.** Nếu test `reserve()` mà lập `when(gateway.reserve(...)).thenReturn(...)`, bạn chỉ kiểm tra mock, không kiểm tra HTTP request.

### 2.2. Phân biệt application contract và chi tiết transport

Một HTTP client có thể tự thêm `Host`, `Content-Length`, `User-Agent`, `Accept-Encoding`, `Connection` hoặc HTTP/2 pseudo-headers. Không nên viết test “chỉ có đúng 5 header, không có header nào khác” trừ khi downstream thật sự yêu cầu.

Nên phân biệt:

- **Bắt buộc về contract:** method, route, query, auth, content type, idempotency, body schema.
- **Chi tiết có thể do transport quyết định:** chunked transfer, content length khi stream, header ordering, header name casing, HTTP/1.1 vs HTTP/2 nếu upstream hỗ trợ cả hai.
- **Thông tin không được phép rò:** cookie/token/correlation của caller khác, raw user data không thuộc hợp đồng.

Test nên **chặt ở hành vi**, nhưng **ít phụ thuộc vào formatting không có ý nghĩa nghiệp vụ**.

## 3. Kiểm tra HTTP method và số request

### 3.1. Method là một phần của semantics

| Method | Mục đích thường gặp | Cần chú ý khi test |
|---|---|---|
| `GET` | Lấy resource | Không tự gửi body ngoài contract; query và conditional headers |
| `HEAD` | Metadata/headers | Body response không được dùng như GET; assert method |
| `POST` | Tạo/thực thi thao tác | Body đúng; idempotency key nếu có; kết quả không rõ khi timeout |
| `PUT` | Tạo/thay thế representation theo URI | Idempotent semantics phụ thuộc operation; cần path/body/ETag |
| `PATCH` | Cập nhật một phần | Media type và missing/null/operation semantics |
| `DELETE` | Xóa | Path, conditional header, request body chỉ khi contract cho phép |
| `OPTIONS` | Capability hoặc CORS preflight ở browser | Java client phía máy chủ không tự tạo browser CORS preflight |

**Không kiểm thử method bằng việc thấy response 200.** Fake server có thể trả 200 cho mọi method nên test vẫn xanh nếu thiếu `method` assertion.

### 3.2. Assert method phải đặt gần HTTP boundary

Ví dụ fake server ghi nhận:

```text
RecordedRequest.method = POST
RecordedRequest.path   = /v1/reservations?channel=WEB
```

Test cần assert:

```java
assertEquals("POST", recorded.getMethod());
assertEquals("/v1/reservations?channel=WEB",
             recorded.getPath());
```

`recorded` ở đây là request từ MockWebServer (OkHttp 4.x). Nếu query parameter order không thuộc contract, **không** nên so sánh `getPath()` theo chuỗi tuyệt đối mà nên parse query thành key/values rồi assert; mục 4 sẽ trình bày chi tiết.

### 3.3. Kiểm tra số requests và thứ tự

Một test có thể assert request đầu `POST /reservations`, request sau `GET /reservations/{id}` nếu workflow yêu cầu. Với server test có hàng đợi request:

- `takeRequest(timeout)` phải có timeout để test không treo vô hạn khi client không gửi.
- Sau expectation cuối, assert **không có request bất ngờ** theo giới hạn thời gian thích hợp.
- Với retry, assert số attempts chính xác và key/body không thay đổi không chủ ý.
- Với concurrent/async calls, đừng phụ thuộc thứ tự requests nếu contract không quy định; match theo operation/correlation an toàn.

Một fake server trả response đúng mà test không kiểm tra số calls sẽ không phát hiện client đã vô tình gửi thao tác hai lần.

## 4. Kiểm tra path: segment, base URL, encoding và boundary

Một path không phải một chuỗi tùy ý. Nó gồm các **path segments**; dấu `/` phân chia segments, vì vậy các giá trị động chứa slash phải được xử lý theo hợp đồng.

### 4.1. Chỉ kiểm tra route template thôi chưa đủ

Giả sử API dự kiến:

```text
GET /v1/items/{sku}
```

Với `sku = "SKU A/B"`, server có thể mong một segment có ký tự slash được percent-encode hoặc từ chối SKU chứa slash. Nếu client nối chuỗi:

```java
// Không dùng raw string concatenation với input chưa kiểm soát.
String path = "/v1/items/" + sku;
```

thì `SKU A/B` có thể thành nhiều path segments hoặc gây lỗi khi URI được tạo. Cần URI builder và contract rõ về cách mã hóa `/` nằm trong identifier; một số proxies/server có chính sách giải mã hoặc từ chối encoded slash.

**Không mặc định encoded slash luôn đi qua mọi reverse proxy.** Nếu upstream không hỗ trợ, dùng query parameter/opaque identifier khác theo contract; không “double encode” để lách proxy.

### 4.2. Test các trường hợp gây lỗi phổ biến

| Giá trị đầu vào | Rủi ro | Cần assert |
|---|---|---|
| `"ABC 123"` | Space bị giữ raw/encode sai | Request target hợp lệ, server nhận đúng value |
| `"A+B"` | `+` bị diễn giải thành space ở query-form decoding | Khi decode, giá trị vẫn là `A+B` |
| `"A/B"` | Slash thành separator của path | Theo policy encode/reject phù hợp |
| `"A?B"` | Dấu `?` bắt đầu query ngoài ý muốn | Server nhận đúng identifier |
| `"A#B"` | Dấu `#` biểu thị URI fragment (không gửi lên HTTP) | Identifier được encode đúng, không mất hậu tố |
| `"A&B"` | `&` phá cấu trúc query | Không tạo query param bất ngờ |
| `"đèn bàn"` | Unicode bị encode sai | UTF-8 round-trip đúng |
| `"../admin"` | Path traversal hoặc normalization | Reject/encode theo contract, không thoát resource scope |
| `""` hoặc null | Segment rỗng/missing | Validate trước khi gửi nếu ID bắt buộc |

### 4.3. Dùng pathSegment khi muốn một segment

Trong Spring URI builder:

```java
URI uri = UriComponentsBuilder
        .fromUriString("https://inventory.partner.example")
        .path("/v1/items")
        .pathSegment("{sku}")
        .encode()
        .buildAndExpand(sku)
        .toUri();
```

`UriComponentsBuilder` thuộc package `org.springframework.web.util`. `encode()` trước `buildAndExpand` thể hiện mong muốn mã hóa template variables; chi tiết encoded slash và xử lý reverse proxy vẫn cần integration test với upstream contract. Đừng ghép path vào URL bằng `String.format` với raw user input.

Với `RestClient` và `WebClient`, có thể dùng URI templates:

```java
client.get()
      .uri("/v1/items/{sku}", sku)
      .retrieve()
      .body(ItemResponse.class);
```

**Kiểm thử target thật** khi `sku` có reserved characters, không suy kết quả wire encoding chỉ từ việc code gọi `uri(...)`.

### 4.4. Base URL, trailing slash, prefix và redirect

Các lỗi rất thực tế:

- Base URL `https://partner.example/api`, method thêm `/v1/items` nhưng client làm mất `/api`.
- Base URL kết thúc `/` và path bắt đầu `/`, tạo `//` ngoài contract.
- Path có trailing slash `/orders/` thay vì `/orders` nhưng upstream không chấp nhận.
- Request dùng `http://` thay vì `https://` do env config.
- Client follow redirect tới host khác làm forward Authorization.
- URI normalization biến `..` thành path ngoài phạm vi.

Test cần assert URI/host/protocol và redirect policy trên server cục bộ hoặc fake transport, chứ không chỉ kiểm tra HTTP status của response cuối. Khi dùng mock server cục bộ HTTP (không TLS), một test HTTP-local **không tự xác minh TLS production**; TLS/mTLS cần test cấu hình riêng.

## 5. Kiểm tra query: tham số hiện diện, lặp, rỗng và percent-encoding

Query là tập các **tên → một hoặc nhiều giá trị**, không phải lúc nào cũng là một `Map<String,String>`.

Ví dụ:

```http
GET /v1/items?status=ACTIVE&status=RESERVED&limit=50&cursor=C%2B1 HTTP/1.1
Host: inventory.partner.example
```

Ý nghĩa theo hợp đồng:

- `status` có **hai giá trị**: `ACTIVE` và `RESERVED`.
- `limit` là số nguyên dương, gửi dạng chữ số `50`.
- `cursor` là opaque token. Sau khi decode một lần, giá trị phải đúng `C+1`, không bị đổi thành `C 1`.
- Không có `page` hoặc `offset` nếu contract chỉ dùng cursor.

### 5.1. So sánh query theo ngữ nghĩa hay byte?

Nếu hợp đồng **không quan tâm thứ tự**, hai URL này có thể tương đương:

```text
/v1/items?limit=50&status=ACTIVE
/v1/items?status=ACTIVE&limit=50
```

Vì vậy test có thể đọc URI thành multi-map và assert key/values; đừng để refactor thứ tự `queryParam()` làm test đỏ vô ích.

Nhưng khi signature/HMAC dựa trên canonical query string, khi upstream dùng cursor opaque mã hóa hoặc API quy định thứ tự giá trị lặp là quan trọng, **wire bytes, thứ tự và encoding trở thành một phần của hợp đồng**. Khi đó cần assert canonicalization chính xác.

### 5.2. Những giá trị phải được phân biệt

| Query trên dây | Ý nghĩa có thể khác nhau |
|---|---|
| Không có `filter` | Tham số missing |
| `?filter` | Có key, không có dấu `=` |
| `?filter=` | Có key với giá trị rỗng |
| `?filter=null` | Chuỗi chữ `"null"`, không phải JSON null |
| `?flag=false` | Chuỗi biểu diễn boolean false |
| `?status=A&status=B` | Hai values hoặc list, tùy contract |
| `?status=A,B` | Một value chứa dấu phẩy; chỉ là list khi API quy định |
| `?cursor=C%2B1` | Sau decode, cursor `C+1` |
| `?q=A%26B` | Sau decode, q là `A&B` |
| `?q=A+B` | Với query form decoding, `+` có thể thành space |

Không tự coi missing, empty và chuỗi `"null"` tương đương. Với cursor, **không decode rồi tự chỉnh nội dung token**, chỉ encode để truyền nguyên giá trị.

### 5.3. Một test nên assert những gì?

- Có đủ required keys và không có keys bất ngờ thuộc contract.
- Đúng giá trị từng key **sau một lần decode phù hợp**.
- Repeated parameters giữ nguyên cardinality.
- Không gửi hai `limit` do middleware thêm chồng.
- Không vô tình gửi query chứa `access_token` nếu policy chỉ cho token ở Authorization.
- Với `q = "C++ & Java"`, round-trip vẫn là giá trị gốc.
- Với UTF-8, ví dụ `q = "cà phê"`, server decode đúng.
- Nếu API có query signing, kiểm tra raw canonical query chứ không chỉ multi-map.

### 5.4. Không tự nối query string

```java
// Dễ lỗi khi cursor có dấu +, &, ?, = hoặc Unicode.
String url = "/v1/items?cursor=" + cursor + "&limit=50";
```

Dùng `UriBuilder.queryParam(...)` theo contract:

```java
client.get()
      .uri(builder -> builder
              .path("/v1/items")
              .queryParam("limit", 50)
              .queryParam("cursor", cursor)
              .build())
      .retrieve()
      .body(ItemPage.class);
```

Điểm cần kiểm thử là **URI phía server nhận được**, đặc biệt với chuỗi reserved characters. Đối với giá trị opaque, một số API gateway/URI builder có thể có semantics encoding khác nhau; test round-trip với local server để xác nhận thực tế. Tránh double encoding: `C%2B1` không tương đương `C+1` nếu bị encode thêm thành `C%252B1`.

## 6. Header: tên không phân biệt hoa/thường, giá trị vẫn có semantics

Theo HTTP, header field names là **case-insensitive**:

```http
Content-Type: application/json
content-type: application/json
CONTENT-TYPE: application/json
```

Một test không nên thất bại chỉ vì transport chọn cách viết hoa tên header khác. Ngược lại, **header values** như Bearer token, idempotency key, ETag hoặc custom signature có thể là chuỗi phân biệt hoa/thường theo contract.

### 6.1. Nhóm headers quan trọng cho outbound client

| Header | Kiểm tra gì? | Lưu ý |
|---|---|---|
| `Authorization` | Scheme `Bearer`, token đúng scope/audience theo test fixture | Không log token thật |
| `Content-Type` | Media type đúng với body | `application/json`, `application/merge-patch+json`, multipart boundary |
| `Accept` | Client mong muốn response representation | Tránh assert formatting không quan trọng |
| `Idempotency-Key` | Có khi tạo side effect và giữ nguyên qua retry | Không dùng key mới cho cùng intent |
| `If-Match` | ETag cho optimistic concurrency | ETag là opaque, phải giữ dấu ngoặc/ký tự theo chuẩn |
| `If-None-Match` | Conditional GET | Xem response 304, body behavior |
| `X-Request-Id` / `traceparent` | Correlation hợp lệ, không lẫn requests | Tracing context không phải authorization |
| `Accept-Encoding` | Compression codec nếu cần | Có thể do transport tự gắn |
| `Cookie` | Thường không được forward từ caller sang Partner | Kiểm tra **absence** khi không thuộc contract |
| `Host` | Authority đúng | Có thể do transport đặt; HTTP/2 dùng `:authority` |
| `User-Agent` | Client ID nếu provider yêu cầu | Không khóa một chuỗi version nếu không cần |

### 6.2. Header có thể lặp hoặc được gộp

HTTP cho phép một số field có nhiều giá trị hoặc được gộp theo semantics của từng header, nhưng **không phải header nào cũng có thể gộp bằng dấu phẩy**. Đặc biệt, đừng coi `Set-Cookie` là một value list đơn giản hoặc merge tùy tiện. Với `Authorization`, không được gửi hai credentials cạnh tranh.

Kiểm tra:

- Header bắt buộc có đúng giá trị, không bị overwrite bởi interceptor khác.
- Header nhạy cảm không lặp hoặc không bị forward không chủ ý.
- Không dựa trên thứ tự headers.
- Nếu cần đúng một value, assert cardinality theo API test server.
- Không gửi `Authorization` của Partner A tới Partner B qua redirect.
- Đừng assert `Content-Length` cố định với streaming body, vì transport có thể dùng chunked transfer.

### 6.3. Cookie/session khác service token

Trong outbound Java integration, `Authorization: Bearer ...` thường lấy từ token provider có scope/audience riêng. Không lấy cookie từ inbound browser và chuyển tiếp sang Partner, trừ khi một delegated-auth contract minh bạch yêu cầu.

Một test an toàn phải dùng **token giả** và xác minh token đi đúng request/host:

```java
assertEquals(
        "Bearer fixture-token-for-inventory",
        recorded.getHeader("Authorization"));

assertNull(recorded.getHeader("Cookie"));
assertNull(recorded.getHeader("Proxy-Authorization"));
```

Không viết test in toàn bộ request nếu assertion fail: lỗi JUnit có thể đưa expected/actual token giả vào output (được phép trong test fixture, nhưng không bao giờ dùng credential production). Khi kiểm tra production logs, chỉ assert scheme/presence hoặc dùng secret scanning trên output đã sanitized.

### 6.4. Content-Type cần kiểm tra linh hoạt đúng chỗ

`application/json` có thể có parameter như `charset=UTF-8` theo client/provider. Media type comparison nên xét contract: nếu server chấp nhận cùng type/subtype với các parameters hợp lệ, đừng assert chuỗi cố định không cần thiết. Với `multipart/form-data`, **boundary** do client tạo phải khớp body; không đặt tay Content-Type thiếu boundary.

Với `application/merge-patch+json`, Content-Type quyết định semantics missing/null; một request PATCH gửi `application/json` có thể bị server diễn giải sai hoặc reject. Vì vậy Content-Type đôi khi là **field nghiệp vụ quan trọng**, không phải metadata trang trí.

## 7. Kiểm tra request body theo loại representation

### 7.1. JSON object: so sánh theo cấu trúc khi whitespace/key order không quan trọng

Hai body có thể tương đương về JSON object:

```json
{"order_id":"ord-42","quantity":2,"sku":"A-01"}
```

```json
{
  "sku": "A-01",
  "order_id": "ord-42",
  "quantity": 2
}
```

So sánh byte-for-byte sẽ làm test đỏ vì whitespace và thứ tự field dù semantics tương đương. Với JSON object contract bình thường, parse thành `JsonNode` hoặc dùng JSON-aware matchers.

Ví dụ Jackson:

```java
ObjectMapper mapper = new ObjectMapper();

JsonNode expected = mapper.readTree(
        """
        {
          "order_id": "ord-42",
          "sku": "A-01",
          "quantity": 2
        }
        """);

JsonNode actual = mapper.readTree(recordedBody);

assertEquals(expected, actual);
```

Với Jackson `JsonNode.equals`, object field order không ảnh hưởng equality, nhưng **array order** có ý nghĩa. Kiểm tra thêm:

- `quantity` là JSON number, không phải string `"2"`.
- `order_id` đúng snake_case, không bị thành `orderId`.
- Field bắt buộc không missing/null.
- Không có field ngoài contract nếu cần strict schema.
- Giá trị Unicode đi qua serialization đúng.

### 7.2. JSON missing, null, false, 0 và rỗng khác nhau

```json
{}
```

```json
{"note": null}
```

```json
{"note": ""}
```

```json
{"items":[]}
```

```json
{"enabled":false,"quantity":0}
```

Trong PATCH, những trạng thái này có thể tạo hành vi khác nhau. Với JSON Merge Patch:

- Member missing thường nghĩa **không thay đổi**.
- Member `null` yêu cầu **remove member** theo RFC 7396.
- `""` là string rỗng; `[]` là array rỗng; `false` là false, `0` là số 0.
- Media type phải là `application/merge-patch+json` khi API contract dùng Merge Patch.

Một matcher JSON “lỏng” có thể bỏ qua extra fields hoặc missing fields nếu chỉ so sánh subset. Khi field presence quyết định hành vi, **assert explicit**:

```java
JsonNode root = mapper.readTree(recordedBody);
assertTrue(root.isObject());
assertTrue(root.has("note"));
assertTrue(root.get("note").isNull());
assertFalse(root.has("internal_role"));
assertTrue(root.get("enabled").isBoolean());
assertFalse(root.get("enabled").booleanValue());
```

### 7.3. Khi nào phải so sánh byte-for-byte?

Một số hợp đồng yêu cầu byte identity:

- Webhook HMAC hoặc request signature trên raw bytes/canonical representation.
- File upload/download và checksum.
- Protobuf/Avro/binary payload.
- Exact XML canonicalization nếu provider áp dụng.
- Form URL encoding theo provider signature.
- Multipart body khi kiểm tra nội dung phần binary và boundary consistency.
- Streaming body với known hash/length.

Khi đó body JSON structural equality **không đủ**: hai JSON texts tương đương về nghĩa có thể có signatures khác nhau. Cần kiểm tra exact bytes, encoding, newline, BOM và canonicalization đã công bố.

### 7.4. Body không nhất thiết chỉ là JSON

| Body type | Nên assert |
|---|---|
| JSON object/array | Schema, required/nullable, types, values, arrays |
| `application/x-www-form-urlencoded` | Key-values sau decode, duplicates, charset, field omission |
| Multipart | Tên parts, filename policy, media type từng part, bytes của file, boundary |
| Text/CSV/XML | Encoding, escape, delimiter, schema/canonicalization |
| Binary file | Length/checksum, không chỉ “không rỗng” |
| NDJSON / streaming | Mỗi record hợp lệ, số records, framing, memory/timeout |
| Không có body | Đảm bảo không gửi payload khi contract yêu cầu |
| Gzip/compressed body | Header `Content-Encoding` khớp thực tế; test decoded content và wire bytes khi cần |

**Không log body thật để assert tests**: fake server có thể đọc body trong bộ nhớ test và so sánh; production observability không nên ghi raw request chứa secrets.


## 8. Spring RestClient: kiểm tra request bằng MockRestServiceServer

`MockRestServiceServer` thuộc `spring-test`, phù hợp để test request do `RestTemplate` hoặc `RestClient` phát ra **mà không mở cổng mạng thật**. Trong Spring Framework 6.1+, bạn có thể bind một `RestClient.Builder` tới mock server, định nghĩa expectations và response.

Đây là điểm mạnh: test không cần Partner API; nếu gateway tạo sai method, URL, header hoặc JSON, expectation thất bại ngay.

### 8.1. Gateway dưới test

Giả sử API cần:

```http
POST /v1/reservations?channel=WEB HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer fixture-token
Idempotency-Key: idem-001

{"order_id":"ord-42","sku":"A-01","quantity":2}
```

Java DTO:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record ReservationRequest(
        @JsonProperty("order_id") String orderId,
        String sku,
        int quantity
) {}

public record ReservationResponse(
        @JsonProperty("reservation_id") String reservationId
) {}
```

Gateway:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class InventoryGateway {

    private final RestClient client;

    public InventoryGateway(RestClient client) {
        this.client = client;
    }

    public ReservationResponse reserve(
            String orderId,
            String sku,
            int quantity,
            String idempotencyKey,
            String accessToken) {

        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0
                || idempotencyKey == null
                || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid reservation request");
        }

        return client.post()
                .uri(builder -> builder
                        .path("/v1/reservations")
                        .queryParam("channel", "WEB")
                        .build())
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .headers(headers ->
                        headers.setBearerAuth(accessToken))
                .header("Idempotency-Key", idempotencyKey)
                .body(new ReservationRequest(
                        orderId, sku, quantity))
                .retrieve()
                .body(ReservationResponse.class);
    }
}
```

Ở production, `accessToken` không nên do caller web tùy ý truyền; thường là token provider có audience/scope phù hợp, lấy dựa trên context đã ủy quyền. Parameter ở đây dùng để test contract ngắn gọn. Cần cấu hình transport, TLS, timeout, retry policy và giới hạn body thực tế ở lớp xây client.

### 8.2. Test đầy đủ method/path/query/headers/JSON

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response
        .MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class InventoryGatewayRestClientTest {

    @Test
    void sendsRequiredMethodUriHeadersAndJsonBody() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.partner.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        InventoryGateway gateway =
                new InventoryGateway(builder.build());

        server.expect(requestTo(
                        "https://inventory.partner.example"
                      + "/v1/reservations?channel=WEB"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header(
                        "Authorization", "Bearer fixture-token"))
                .andExpect(header(
                        "Idempotency-Key", "idem-001"))
                .andExpect(header(
                        "Accept", "application/json"))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(content().json("""
                        {
                          "order_id": "ord-42",
                          "sku": "A-01",
                          "quantity": 2
                        }
                        """))
                .andRespond(withSuccess(
                        "{\"reservation_id\":\"res-009\"}",
                        MediaType.APPLICATION_JSON));

        ReservationResponse response = gateway.reserve(
                "ord-42", "A-01", 2,
                "idem-001", "fixture-token");

        assertEquals("res-009", response.reservationId());
        server.verify();
    }
}
```

Test này đã kiểm tra:

1. Method chính xác là `POST`.
2. URI đầy đủ, path `/v1/reservations` và query `channel=WEB`.
3. Authorization Bearer và Idempotency-Key.
4. Accept/Content-Type.
5. Body có JSON fields và values mong đợi.
6. Gateway parse response để trả kết quả.
7. Expectations được thực thi bằng `server.verify()`.

**Cẩn trọng:** `content().json(expected)` trong các phiên bản `spring-test` thông dụng thường có thể so sánh kiểu lenient, cho phép extra fields. Nếu yêu cầu “không được có field thứ tư”, hãy bổ sung matcher strict hoặc đọc JSON vào `JsonNode` rồi kiểm tra tập field names, thay vì mặc định matcher đang enforce **exact schema**.

### 8.3. Kiểm tra request body **không có field dư**

Với hệ thống bảo mật, request body không nên gửi nhầm `internal_role`, `tenant_secret` hoặc metadata nhạy cảm. Trên fake server trả một `RecordedRequest`, có thể parse body và kiểm tra keys:

```java
JsonNode root = mapper.readTree(recorded.getBody().readUtf8());

assertTrue(root.isObject());
assertEquals(
        Set.of("order_id", "sku", "quantity"),
        StreamSupport.stream(
                Spliterators.spliteratorUnknownSize(
                        root.fieldNames(), 0), false)
                .collect(Collectors.toSet()));

assertTrue(root.get("quantity").isIntegralNumber());
assertEquals(2, root.get("quantity").intValue());
```

Ví dụ dùng `mapper` là Jackson `ObjectMapper`, `recorded` là MockWebServer `RecordedRequest`, và cần imports cho `JsonNode`, `Set`, `StreamSupport`, `Spliterators`, `Collectors`. Việc kiểm tra exact field names là **strict body shape test**. Với API cho phép extensible object, test có thể chọn subset fields theo contract thay vì cấm mọi field mới.

### 8.4. Khi nào MockRestServiceServer chưa đủ?

Đây là **mock HTTP request factory/transport**. Nó tốt cho RestClient-specific request building nhưng không kiểm chứng đầy đủ:

- DNS/TCP/TLS handshake và certificates.
- HTTP/2 behavior, redirects và pool reuse.
- Exact wire serialization của một request factory khác.
- Streaming/chunked framing và cancellation thật.
- Một interceptor được cấu hình chỉ trong production nhưng không gắn vào test builder.

Với các yêu cầu đó, bổ sung test HTTP server cục bộ dùng **transport gần production**, chẳng hạn MockWebServer/WireMock, và test TLS riêng. Không biến tất cả contract tests thành end-to-end calls đến Partner thật: vừa chậm, vừa flaky, vừa có thể tạo side effects.

## 9. JDK HttpClient: thu request thật qua MockWebServer

JDK `java.net.http.HttpClient` không dùng `MockRestServiceServer` của Spring trực tiếp. Một fake HTTP server cục bộ ghi lại request đã nhận là lựa chọn hiệu quả.

Ví dụ tiếp theo dùng MockWebServer với API `okhttp3.mockwebserver` của **OkHttp 4.x**. Khi dùng OkHttp 5.x, cần đối chiếu package/artifact mới theo BOM. Server chạy trên `127.0.0.1` hoặc localhost với **port động**, không gọi API production.

### 9.1. Test POST JSON và headers

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkRequestContractTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void sendsCorrectPostToLocalServer() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(201)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{\"reservation_id\":\"res-009\"}"));

            URI endpoint = URI.create(
                    server.url(
                      "/v1/reservations?channel=WEB").toString());

            String json = """
                    {
                      "order_id": "ord-42",
                      "sku": "A-01",
                      "quantity": 2
                    }
                    """;

            HttpRequest request = HttpRequest.newBuilder()
                    .uri(endpoint)
                    .timeout(Duration.ofSeconds(3))
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .header(
                        "Authorization", "Bearer fixture-token")
                    .header("Idempotency-Key", "idem-001")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            json, StandardCharsets.UTF_8))
                    .build();

            HttpClient client = HttpClient.newHttpClient();
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString());
            assertEquals(201, response.statusCode());

            RecordedRequest recorded =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(recorded);

            assertEquals("POST", recorded.getMethod());
            assertEquals(
                    "/v1/reservations?channel=WEB",
                    recorded.getPath());
            assertEquals(
                    "Bearer fixture-token",
                    recorded.getHeader("Authorization"));
            assertEquals(
                    "idem-001",
                    recorded.getHeader("Idempotency-Key"));
            assertEquals(
                    "application/json",
                    recorded.getHeader("Content-Type"));

            JsonNode body = mapper.readTree(
                    recorded.getBody().readUtf8());

            assertEquals("ord-42",
                    body.get("order_id").textValue());
            assertEquals("A-01",
                    body.get("sku").textValue());
            assertTrue(body.get("quantity").isIntegralNumber());
            assertEquals(2,
                    body.get("quantity").intValue());
            assertFalse(body.has("internal_role"));
        } finally {
            server.shutdown();
        }
    }
}
```

**Lưu ý về phiên bản JDK:** Ví dụ 9.1 tương thích Java 17: `HttpClient` không triển khai `AutoCloseable` theo API của JDK 17, nên client không được đặt trong try-with-resources. Test đóng `MockWebServer` trong `finally`; trong production, thường tái sử dụng HttpClient và quản lý executor/lifecycle phù hợp.

### 9.2. Vòng đời và timeout trong Java 17

Khi muốn cấu hình connect timeout riêng, thay phần tạo client bằng:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

assertEquals(201, response.statusCode());
```

Và quản lý MockWebServer bằng `server.shutdown()` trong `finally`:

```java
MockWebServer server = new MockWebServer();
server.start();
try {
    // enqueue, send, takeRequest, assertions...
} finally {
    server.shutdown();
}
```

Các test JDK phải bám đúng version toolchain. `HttpRequest.timeout(Duration.ofSeconds(3))` ở ví dụ 9.1 là timeout cho request theo JDK API; với stream handler, phải kiểm thử riêng việc đọc hết body/cancellation. Quan trọng nhất: fake server ghi lại request thật mà transport đã gửi, không chỉ giá trị đưa vào `HttpRequest.Builder`.

### 9.3. Đừng để kiểm thử bị lệ thuộc vào cổng ngẫu nhiên

MockWebServer mở port do hệ điều hành chọn. Không assert `localhost:8080` hoặc hardcode `127.0.0.1:8080`. Lấy URL từ `server.url(...)` và chỉ assert **request path/query/header/body**. Nếu cần assert host, dùng hostname/port mà fake server thực sự cấp, hoặc kiểm tra integration base URL logic riêng.

### 9.4. Kiểm tra request body như bytes khi ký HMAC

Khi contract yêu cầu signature từ raw body, test nên so sánh bytes:

```java
byte[] actualBytes = recorded.getBody().readByteArray();

byte[] expectedBytes = json.getBytes(
        StandardCharsets.UTF_8);

assertArrayEquals(expectedBytes, actualBytes);
```

Khi cần kiểm tra signature, tính hash/HMAC bằng cùng algorithm và key **giả trong test** dựa trên canonicalization đã công bố. So sánh `JsonNode` sẽ không phát hiện khác biệt whitespace hoặc byte order có thể làm HMAC sai. Ngược lại, với JSON contract không có signature, so sánh raw bytes thường khiến test dễ vỡ không cần thiết.

## 10. Spring WebClient: local server quan sát request thật

`WebClient` là HTTP client reactive của Spring. Không dùng `MockRestServiceServer.bindTo(RestClient.Builder)` để test WebClient; hãy chạy fake HTTP server cục bộ, hoặc dùng một `ExchangeFunction`/connector được thay thế trong unit test.

**Lợi ích của local server:** URI building, headers, serializer, connector và HTTP exchange đều được thực thi gần đường đi thực. Test có thể kiểm tra request **sau khi** mọi WebClient filters/codec chạy.

### 10.1. WebClient gateway GET dùng repeated query parameters

Giả sử API dự kiến:

```http
GET /v1/items?q=C%2B%2B%20%26%20Java&status=ACTIVE&status=RESERVED HTTP/1.1
Accept: application/json
```

Java gateway:

```java
import java.util.Map;
import java.util.List;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveInventoryGateway {

    private final WebClient client;

    public ReactiveInventoryGateway(WebClient client) {
        this.client = client;
    }

    public Mono<String> search(
            String query,
            List<String> statuses) {

        if (query == null || query.isBlank()
                || statuses == null || statuses.isEmpty()) {
            return Mono.error(
                    new IllegalArgumentException("Invalid search"));
        }

        return client.get()
                .uri(builder -> {
                    var uri = builder.path("/v1/items")
                            .queryParam("q", "{query}");

                    for (String status : statuses) {
                        uri.queryParam("status", status);
                    }
                    return uri.build(Map.of("query", query));
                })
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(String.class);
    }
}
```

`q` được truyền qua **URI template variable** để URI factory mã hóa giá trị reserved characters theo chính sách phù hợp. `statuses` trong ví dụ được kiểm tra không rỗng nhưng production cần validate giá trị qua allowlist/enum để không đưa input tùy ý vào query. Nếu status values chứa ký tự reserved, cũng nên đưa chúng qua template variables hoặc encoding strategy có test cụ thể, không xem chúng luôn là safe.

### 10.2. Test WebClient bằng MockWebServer

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeUnit;

import okhttp3.HttpUrl;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;

class ReactiveInventoryGatewayTest {

    @Test
    void usesCorrectMethodPathRepeatedQueryAndAccept()
            throws Exception {

        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{\"items\":[]}"));

            String localBase = server.url("/").toString();
            localBase = localBase.substring(0, localBase.length() - 1);

            WebClient client = WebClient.builder()
                    .baseUrl(localBase)
                    .build();

            ReactiveInventoryGateway gateway =
                    new ReactiveInventoryGateway(client);

            String body = gateway.search(
                            "C++ & Java",
                            List.of("ACTIVE", "RESERVED"))
                    .block(Duration.ofSeconds(3));

            assertEquals("{\"items\":[]}", body);

            RecordedRequest request =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(request);
            assertEquals("GET", request.getMethod());

            HttpUrl url = request.getRequestUrl();
            assertNotNull(url);
            assertEquals("/v1/items", url.encodedPath());
            assertEquals(
                    "C++ & Java",
                    url.queryParameter("q"));
            assertEquals(
                    List.of("ACTIVE", "RESERVED"),
                    url.queryParameterValues("status"));

            assertNull(url.queryParameter("page"));
            assertEquals(
                    "application/json",
                    request.getHeader("Accept"));
        } finally {
            server.shutdown();
        }
    }
}
```

**Tại sao không assert nguyên `getPath()`?** Thứ tự các query keys có thể không có ý nghĩa; test theo `queryParameterValues` xác minh đầy đủ decoded values. Còn khi Partner ký canonical query string, phải dùng `encodedQuery()` hoặc raw request target và assert đúng bytes/order.

**Lưu ý việc gọi `block()`:** Chỉ dùng trong JUnit test hoặc boundary đồng bộ do bạn kiểm soát; không gọi `block()` trên Netty event loop trong ứng dụng WebFlux đang chạy.

### 10.3. Khi muốn test WebClient ở mức unit không mở socket

Có thể thay `ExchangeFunction` để kiểm tra metadata từ `ClientRequest`:

```java
ExchangeFunction fakeExchange = request -> {
    assertEquals(
            HttpMethod.GET, request.method());
    assertEquals(
            "/v1/items", request.url().getPath());
    assertEquals(
            "application/json",
            request.headers().getFirst("Accept"));

    return Mono.just(
            ClientResponse.create(HttpStatus.OK)
                    .header("Content-Type", "application/json")
                    .body("{\"items\":[]}")
                    .build());
};

WebClient client = WebClient.builder()
        .exchangeFunction(fakeExchange)
        .baseUrl("https://inventory.partner.example")
        .build();
```

Đoạn mã cần imports cho `ExchangeFunction`, `ClientResponse`, `HttpMethod`, `HttpStatus` và `Mono`. Nó tiện để test method/path/query/headers ở mức ClientRequest. Nhưng `ClientRequest` chứa `BodyInserter`; request body có thể **chưa được serialize thành bytes**. Muốn chứng minh JSON serializer, content encoding hoặc multipart thực sự đúng, dùng fake HTTP server gần wire hoặc một mock connector biết cách thực thi BodyInserter đúng.

### 10.4. Filter có thể thay đổi request

`WebClient` filters có thể thêm hoặc overwrite:

- `Authorization`.
- `X-Correlation-ID` hoặc `traceparent`.
- Retry/signature headers.
- Host allowlist hoặc redirect policy.
- Tenant propagation theo xác thực.

Vì vậy test unit cho gateway trước filter chưa đủ nếu production filter có thể thay request. Có hai mức kiểm tra:

1. Test filter độc lập bằng `ExchangeFunction` và assert `ClientRequest`.
2. Test HTTP end-to-end cục bộ để ghi request cuối sau filters và body serialization.

Nếu dùng Spring Boot auto-configured `WebClient.Builder`, test cần tương ứng với cấu hình thật; tạo `WebClient.create(...)` riêng có thể bỏ qua filter/observation do Boot gắn và làm test “đúng trên mock nhưng sai production”.

## 11. Kiểm tra request ở tầng nào cho từng thư viện?

| Client | Test nhanh theo contract | Test gần wire thực | Điều thường không được fake transport kiểm chứng |
|---|---|---|---|
| Spring `RestClient` | `MockRestServiceServer.bindTo(builder)` | MockWebServer/WireMock với request factory thật | Pool/TLS/redirect/streaming khi chỉ dùng mock |
| Spring `RestTemplate` | `MockRestServiceServer.bindTo(restTemplate)` | MockWebServer/WireMock | Các chi tiết transport tương tự |
| Spring `WebClient` | `ExchangeFunction`/WebTestClient cho server-side tests | MockWebServer/WireMock với connector thật | `BodyInserter` serialization nếu chỉ inspect ClientRequest |
| JDK `HttpClient` | Wrapper/URI/body publisher unit tests | MockWebServer/WireMock/local `HttpServer` | TLS production và mạng thực khi server chỉ HTTP local |
| Apache HttpClient/OkHttp | Mock request builder/converter | MockWebServer/WireMock | Authentication/TLS proxy production |
| Spring Cloud OpenFeign | Contract/encoder/client mock nếu có | MockWebServer/WireMock với Feign config thật | Discovery/load balancing khi không có environment tương ứng |

**Không nhầm `WebTestClient` với test outbound WebClient.** `WebTestClient` chủ yếu được dùng để kiểm thử HTTP server WebFlux/MVC trong context phù hợp; nó không tự là công cụ record mọi request phát ra từ outbound `WebClient`. Cần chọn test boundary đúng mục tiêu.


## 12. Viết test theo **contract**, không theo cách triển khai tạm thời

Một test tốt cần biết “vì sao điều này bắt buộc” thay vì chụp snapshot toàn bộ request rồi khóa mọi thứ.

### 12.1. Chuyển mô tả API thành test cases

Giả sử Partner công bố:

```text
POST /v1/reservations?channel={WEB|MOBILE}
Required headers:
  Authorization: Bearer ...
  Content-Type: application/json
  Idempotency-Key: ...
Request body:
  order_id: non-empty string
  sku: non-empty string
  quantity: integer in [1, 999]
Response:
  201 application/json with reservation_id
```

Tạo traceability:

| Contract statement | Test assertion | Lý do |
|---|---|---|
| Method POST | `RecordedRequest.getMethod() == "POST"` | Ngăn GET/PUT nhầm |
| Path `/v1/reservations` | `encodedPath() == "/v1/reservations"` | Ngăn mất version/prefix |
| Query channel enum | Decode và assert một value hợp lệ | Ngăn gửi default sai |
| Bearer header | Header đúng scheme và fixture token | Ngăn thiếu auth hoặc token nhầm audience |
| Content-Type JSON | Compatible media type | Ngăn form/text body ngoài hợp đồng |
| Idempotency-Key | Nonblank, đúng key của intent | Ngăn duplicate side effect |
| Body schema | JSON exact required keys/types/values | Ngăn tên field sai hoặc JSON double-encoded |
| Body quantity range | Positive/negative cases | Phát hiện validation không hoạt động |
| Response 201 | Deserialize đúng `reservation_id` | Chứng minh client xử lý response |
| Request count | Đúng một request nếu không retry | Không tạo hai reservations |

Nếu sau này API thêm optional header do transport tự sinh, không cần làm test đỏ. Nếu API đổi `order_id` thành `orderId`, test phải đỏ vì đây là **sự thay đổi hợp đồng** cần được xem xét.

### 12.2. Tối thiểu một test “đúng” và một test “sai”

Một test chỉ đưa dữ liệu hợp lệ và nhận 201 chưa chứng minh gateway ngăn đầu vào bất hợp lệ. Bổ sung test:

- `quantity=0` bị reject trước khi gửi HTTP.
- `orderId=null` hoặc empty string không thành path/body hợp lệ.
- `sku` chứa reserved characters phải encode theo policy hoặc bị reject.
- `idempotencyKey` thiếu với POST có side effect bị reject.
- Token provider không có credential đúng audience thì **không gửi** request thay vì forward token cũ.
- URI host ngoài allowlist không được sử dụng.
- Body có field không được phép như `internal_role` phải bị chặn tại DTO/domain boundary.

Khi test “không gửi request”, phải **chứng minh không có outbound interaction**, không chỉ kiểm tra exception.

### 12.3. Negative test không phát request khi validation fail

Dùng `MockRestServiceServer` với gateway ở mục 8:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void invalidQuantityFailsBeforeSendingHttp() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://inventory.partner.example");

    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

    InventoryGateway gateway =
            new InventoryGateway(builder.build());

    assertThrows(IllegalArgumentException.class, () ->
            gateway.reserve(
                    "ord-42", "A-01", 0,
                    "idem-001", "fixture-token"));

    // Không hề khai báo request expectation;
    // một call tới mock server ngoài dự kiến sẽ bị reject.
    server.verify();
}
```

Trong `InventoryGateway.reserve` ở mục 8, validation diễn ra trước `client.post()` nên request không được tạo. Với gateway reactive trả `Mono.error`, cần **subscribe/StepVerifier** để test exception từ publisher; chỉ tạo `Mono` chưa kích hoạt request.

### 12.4. Kiểm tra số requests ngoài ý muốn

Với MockWebServer, sau khi gọi gateway đồng bộ, nhận request đầu bằng `takeRequest(timeout)` và assert. Để kiểm tra không có request thứ hai, có thể đọc tiếp với timeout ngắn, nhưng **không dùng sleep vô hạn hoặc timeout quá nhỏ gây flaky**. Trong hệ thống async, phải chờ operation thật hoàn tất và xác định retry scheduler đã settle trước khi assert số attempts. Khi dùng WireMock, có thể verify request count từ journal thay vì chờ polling.

## 13. Kiểm thử URI encoding với dữ liệu đối kháng

Một số lỗi request không xuất hiện khi dữ liệu chỉ chứa `A-01`. Cần test các giá trị có dấu reserved và Unicode.

### 13.1. Bảng dữ liệu kiểm thử path/query

| Input | Vị trí | Điều phải giữ nguyên ở phía server |
|---|---|---|
| `"cà phê"` | Query `q` | Chuỗi Unicode đúng sau UTF-8 decode |
| `"C++ & Java"` | Query `q` | Dấu `+` không bị đổi thành space; `&` không sinh key khác |
| `"A=B&C"` | Query `q` | Không tạo field `C` |
| `"x%y"` | Query `q` | Không double-encode sai ý nghĩa |
| `"A?B#C"` | Query `q` | `?` và `#` là dữ liệu, không mở query/fragment mới |
| `"a/b"` | Path identifier | Theo contract: encode thành một segment hoặc reject |
| `"../private"` | Path identifier | Không thoát route scope; reject hoặc encode an toàn |
| `""` | Path/query required | Validation error hoặc omission theo contract |
| `null` | Query optional | Missing, không tự gửi chuỗi `"null"` |
| `"C+1"` | Cursor opaque | Trả lại chính xác `C+1` sau decode một lần |

### 13.2. Đừng nhầm “encoded path” với “decoded path”

```java
HttpUrl observed = recorded.getRequestUrl();

assertNotNull(observed);
assertEquals("/v1/items", observed.encodedPath());
assertEquals("C++ & Java", observed.queryParameter("q"));
```

`encodedPath()` cho biết path trên dạng đã encode; `queryParameter("q")` trả giá trị đã decode theo API của OkHttp. Khi test signature, raw encoding là contract nên cần assert `encodedQuery()` hoặc request-target string. Khi test search/filter semantics, assert decoded values.

Trong một số thư viện, dấu `+` trong query được xử lý theo quy tắc form encoding; đừng “đoán” rằng `+` luôn là literal plus. Test end-to-end với fake HTTP server mới cho biết chính xác URI factory/connector đang làm gì.

### 13.3. URI template phải tách dữ liệu khỏi cấu trúc

```java
// Không nên.
String uri = "/v1/items?q=" + userQuery;

// Nên sử dụng URI builder với template variable.
client.get()
      .uri(builder -> builder
              .path("/v1/items")
              .queryParam("q", "{q}")
              .build(java.util.Map.of("q", userQuery)))
      .retrieve()
      .body(String.class);
```

Với path identifier, dùng `pathSegment` hoặc URI template đã được encoding đúng contract. Nếu upstream cấm slash trong identifier, validation reject `A/B` là hợp lệ và an toàn hơn cố lách encoded slash qua proxy.

## 14. Test headers: đúng, thiếu, bị lặp và không được forward

### 14.1. Token phải thuộc đúng request

Giả sử cùng một service gọi Payment API và Inventory API. Test cần bảo đảm:

- Inventory request dùng token có audience/scope inventory.
- Payment request dùng token riêng cho payment.
- Redirect cross-host không làm forward Authorization.
- Không gửi cookie của inbound user sang Partner.
- Không dùng token/mTLS certificate production trong tests.

```java
assertEquals(
        "Bearer fixture-inventory-token",
        inventoryRequest.getHeader("Authorization"));

assertNull(inventoryRequest.getHeader("Cookie"));
assertNull(inventoryRequest.getHeader("Proxy-Authorization"));
```

Các giá trị `fixture-...` chỉ là test data. Nếu lỡ sử dụng token thật trong test, build logs và CI artifacts có thể ghi nó khi assertion fail; cần secret scanning và policies cấm credentials thật trong fixtures.

### 14.2. Header casing và value casing

`authorization` và `Authorization` là cùng tên HTTP header, nhưng giá trị token khác nhau là khác. Nếu test dùng HTTP recorder như MockWebServer, `getHeader("Authorization")` giúp đọc không phụ thuộc cách viết hoa tên. Đừng so sánh raw toàn bộ header block nếu contract không yêu cầu.

Cẩn trọng với `Idempotency-Key`: value phải giữ nguyên qua retries; một interceptor sinh UUID mới cho mỗi attempt có thể khiến Partner thực thi POST hai lần.

### 14.3. Kiểm tra headers bị cấm

```java
assertNull(recorded.getHeader("Cookie"));
assertNull(recorded.getHeader("X-Internal-Admin"));
assertNull(recorded.getHeader("Proxy-Authorization"));
```

Đây là các assertions **bảo mật** và có thể quan trọng ngang với required headers. Nhưng test không thể khẳng định token đúng audience chỉ bằng việc string bắt đầu `Bearer`: cần token-provider tests, verified claims tại receiving service hoặc test identity configuration tương ứng.

### 14.4. Conditional request và optimistic concurrency

Với cập nhật tài nguyên:

```http
PATCH /v1/items/item-42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "version-7"
Authorization: Bearer <token>

{"description":null}
```

Kiểm thử phải assert:

- Method `PATCH`.
- Path/identifier đúng.
- `Content-Type: application/merge-patch+json`.
- `If-Match` giữ nguyên opaque ETag bao gồm dấu ngoặc kép.
- Body chứa field `description` **explicit null**.
- Không lẫn header `If-None-Match`.
- Nếu server giả trả 412, client không âm thầm retry bằng cách bỏ ETag.

## 15. Test JSON body: strict presence, types, arrays, serialization

### 15.1. Chọn assertion theo mức nghiêm của contract

| Mục tiêu test | Kỹ thuật |
|---|---|
| Body là JSON hợp lệ | Jackson `readTree` thành công |
| Có required properties | `root.has(...)` + kiểm tra type/value |
| Không có extras | Assert tập field names hoặc JSON Schema |
| JSON object không quan tâm field order | `JsonNode.equals` hoặc JSON-aware matcher |
| Array order quan trọng | Assert theo list thứ tự |
| Array order không quan trọng theo contract | Sort/so sánh tập giá trị hợp lệ, đồng thời kiểm tra duplicates |
| Missing khác null | `has`, `hasNonNull`, `isNull` |
| Decimal precision/amount | `BigDecimal` hoặc decimal node, kiểm tra scale/range |
| Raw bytes / signature | So sánh `byte[]` hoặc digest/HMAC theo canonical algorithm |
| Multipart | Parse boundary, parts, per-part headers và file checksum |

**Không dùng body string equality cho JSON object thông thường** nếu chỉ vì formatter thay đổi thì test đã đỏ. Nhưng **không dùng JSON lenient matcher** nếu hợp đồng yêu cầu cấm field dư hoặc phân biệt rõ null/missing.

### 15.2. Ví dụ PATCH: phân biệt missing/null/value

Giả sử client muốn **xóa nickname** theo JSON Merge Patch:

```json
{"nickname":null}
```

Test:

```java
JsonNode patch = mapper.readTree(
        recorded.getBody().clone().readUtf8());

assertTrue(patch.isObject());
assertTrue(patch.has("nickname"));
assertTrue(patch.get("nickname").isNull());
assertEquals(1, patch.size());

assertEquals("PATCH", recorded.getMethod());

String contentType = recorded.getHeader("Content-Type");
assertNotNull(contentType);
assertTrue(contentType.startsWith(
        "application/merge-patch+json"));
```

`getBody().clone()` trong Okio tạo một buffer view/copy phù hợp để đọc cho test mà không làm cạn buffer gốc; nếu đã dùng `readUtf8()` trước đó trên `getBody()`, lần đọc kế tiếp có thể không còn bytes. Hãy đọc **một lần vào byte array** rồi tái sử dụng, hoặc clone buffer khi cần nhiều assertions.

Với request `{}`, `nickname` phải **missing**; với `{"nickname":""}`, giá trị là chuỗi rỗng, không phải null. Nếu DTO dùng `@JsonInclude(NON_NULL)` vô tình bỏ `nickname:null`, test phải đỏ vì client không còn khả năng xóa field.

### 15.3. Record DTO và tên field JSON

```java
public record CustomerPatch(
        @JsonProperty("display_name") String displayName,
        @JsonProperty("credit_limit_minor") Long creditLimitMinor
) {}
```

Nếu Java serialization dùng `displayName` thay vì `display_name`, một test DTO unit có thể phát hiện, nhưng contract test ở HTTP boundary chứng minh **actual request** đã đi qua đúng message converter. Ngoài field names, còn phải kiểm tra null inclusion và numeric precision.

**Không chỉ assert có chuỗi `"credit_limit_minor"` trong raw body**: field có thể xuất hiện trong value khác hoặc nested object sai. Parse JSON và assert node ở đúng path/type.

### 15.4. JSON number và các giá trị dễ nhầm

```json
{"quantity":2}
{"quantity":"2"}
{"quantity":2.0}
{"quantity":null}
{}
```

Chúng có thể có semantics khác nhau theo JSON Schema và Partner. Jackson có thể có coercion khi deserializing response, nhưng test outbound request không nên chấp nhận `"2"` nếu contract yêu cầu integer. Với tiền, kiểm tra **minor units/currency** và scale; tuyệt đối không chỉ kiểm tra number có thể parse.

### 15.5. Kiểm tra multipart, binary và streaming

Một multipart upload có thể gồm:

- `metadata` part là `application/json`.
- `file` part là `application/pdf`.
- Filename là tên đã sanitize, không chứa path traversal.
- File bytes đúng checksum.
- `Content-Type` của toàn request chứa `boundary`, và body dùng boundary tương ứng.

Test cần parse multipart thay vì chỉ assert body chứa substring `filename=`. Với streaming request, `Content-Length` có thể không biết trước và connector dùng chunked transfer; đừng khóa framing nếu API không yêu cầu. Assert **received bytes/checksum**, không buộc server test giữ file vài GB trong heap.

Đối với upload không replayable, thêm test retry/cancellation để bảo đảm client không phát lại stream đã tiêu thụ hoặc âm thầm gửi body rỗng ở attempt sau.

## 16. Kiểm thử retry, idempotency và những request không nên được gửi

### 16.1. Một request đúng ở lần đầu chưa đủ

Nếu retry layer thêm headers ở thời điểm attempt, test nên kiểm tra:

```text
attempt 1:
POST /v1/reservations
Idempotency-Key: K
Content-Type: application/json
Body: {"order_id":"ord-42","sku":"A-01","quantity":2}

attempt 2:
POST /v1/reservations
Idempotency-Key: K
Content-Type: application/json
Body: {"order_id":"ord-42","sku":"A-01","quantity":2}
```

Nếu lần 2 dùng key K2, thiếu Authorization hoặc body không còn `quantity`, test phải fail. **Retry POST chỉ được phép khi có idempotency/reconciliation policy cụ thể**, không phải mặc định vì HTTP status là 503.

### 16.2. Test nhận được hai attempts với fake server

Ví dụ pseudocode test khi gateway có retry policy:

```java
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(201)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"reservation_id\":\"res-009\"}"));

gateway.reserveWithSafeRetry(...); // Gateway thực sự có retry policy.

RecordedRequest first =
        server.takeRequest(3, TimeUnit.SECONDS);
RecordedRequest second =
        server.takeRequest(3, TimeUnit.SECONDS);

assertNotNull(first);
assertNotNull(second);
assertEquals("POST", first.getMethod());
assertEquals("POST", second.getMethod());

assertEquals(
        first.getHeader("Idempotency-Key"),
        second.getHeader("Idempotency-Key"));

assertEquals(
        first.getBody().clone().readUtf8(),
        second.getBody().clone().readUtf8());
```

`reserveWithSafeRetry` là API minh họa cần ứng dụng tự triển khai **và chỉ cho phép retry khi Partner cam kết idempotency**. Test còn phải assert hai attempts là **đúng tối đa**, không phải tiếp tục retry ngầm một lần thứ ba. Có thể dùng request count verification của WireMock hoặc event journal để không phụ thuộc timeout ngắn.

### 16.3. Outcome không rõ sau POST

Nếu server đã xử lý POST nhưng response bị ngắt giữa chừng, Java client có thể nhận IOException/read timeout. Một test contract an toàn cần xác minh:

1. HTTP request đầu mang idempotency key K.
2. Partner fake server ghi nhận side effect (theo state của test server).
3. Client không tạo một POST thứ hai với key mới.
4. Nếu có status lookup theo key K, client gọi đúng `GET` endpoint/status.
5. Nếu không có cách xác nhận, client đánh dấu **UNKNOWN/needs reconciliation**, không tuyên bố thất bại chắc chắn.
6. Sensitive payload/tokens không bị đưa vào error logs.

Phân loại request outcome khác business outcome là một phần của test; chỉ assert exception không đủ.

### 16.4. Auth retry cũng cần kiểm tra lại request

Nếu HTTP 401 `invalid_token` kích hoạt refresh rồi replay GET:

- Attempt 1 dùng old test token.
- Token provider gọi refresh đúng scope/audience.
- Attempt 2 dùng new test token.
- Method/path/query/body không thay đổi sai.
- Không replay vô hạn trên 401.
- Không đổi tenant/host khi refresh.
- Không log các token.

Nếu operation là POST có side effect, replay sau 401 cũng phải tuân chính sách idempotency và provider contract; không suy mọi 401 đều an toàn retry.

### 16.5. Redirect: method có thể đổi và auth có thể bị rò

Một số HTTP clients có redirect policy với semantics khác nhau cho 301/302/303 so với 307/308; method/body có thể được thay đổi hoặc giữ lại tùy status và client. Kiểm thử khi Partner trả redirect:

- Có follow redirect theo policy không?
- Target scheme/host/port nằm trong allowlist?
- Authorization/cookies có bị forward sang host khác?
- Method và body sau redirect còn đúng contract?
- Redirect vòng lặp có bị dừng?

Không tự bật `followRedirects(ALWAYS)` cho client mang credentials khi chưa phân tích chuyển host; test ở local HTTP server có hai endpoints giúp quan sát request tới từng host.

## 17. Khả năng phát hiện lỗi: kiểm thử âm không được “xanh giả”

Một test có thể xanh dù request sai nếu mock quá rộng:

```java
// Test yếu: trả 201 cho mọi request, không kiểm tra gì.
server.enqueue(new MockResponse().setResponseCode(201));
gateway.reserve(...);
assertNotNull(result);
```

Test mạnh hơn phải assert method, path, query, headers, body và số requests. Với `MockRestServiceServer`, đặt đầy đủ expectations. Với MockWebServer, lấy `RecordedRequest` và kiểm tra từng phần.

### 17.1. Những giả định làm test dễ vỡ

| Anti-pattern | Vấn đề | Thay bằng |
|---|---|---|
| Hardcode localhost:8080 | Port conflict/CI parallel tests | Dynamic port từ fake server |
| `Thread.sleep(5000)` để chờ request | Chậm, flaky, không bảo đảm | `takeRequest(timeout)` / StepVerifier / condition-based wait |
| Assert header order/casing | Transport có quyền thay đổi | Case-insensitive lookups |
| Assert exact JSON whitespace | Formatter thay là fail | JSON semantic comparison |
| Ignore extra JSON fields khi field phải bị cấm | Có thể rò internal data | Strict field-name/schema assertions |
| Assert exact raw query order khi contract không yêu cầu | Refactor URI builder làm fail | Parsed query multi-map |
| Parse signed query thành map để so signature | Bỏ mất canonical bytes/order | Assert raw canonical query |
| Assert only status 200/201 | Không phát hiện sai request | Assert observed request |
| Dùng live credentials trong fixtures | Rò qua CI logs | Synthetic tokens |
| Mock gateway method đang test | Không có HTTP request thực | Mock transport/server boundary |
| Không verify request count | Không phát hiện retry ngoài ý muốn | Verify exact attempts |
| Test 200 nhưng bỏ 4xx/5xx | Missing error path behavior | Status/error contract tests |
| Gọi Partner thật trong unit test | Flaky, quota/side effects | Local fake server; sandbox E2E riêng |
| Dùng cùng mapper sai config production | Test pass nhưng wire khác | Build client với config gần production |
| Chỉ test URL builder function | Filters/interceptors có thể thay URI/header | HTTP recorder test sau filters |

### 17.2. Độ tin cậy CI

- Mỗi test nên có fake server riêng, dừng ở `finally` hoặc teardown.
- Không dùng shared mutable stub state giữa concurrent tests nếu không có isolation.
- Dùng timeouts có hạn cho HTTP calls và test recorder, nhưng tránh quá nhỏ cho CI chậm.
- Bảo đảm fake server nhận ít nhất/đúng số requests như contract.
- Không chạy kiểm thử thường nhật với real Partner credentials.
- Với HTTP/2/mTLS/proxy-specific behavior, tạo một test suite tách biệt có cấu hình gần production; không ép mọi unit test chạy mTLS.
- Với request body streaming lớn, test checksum hoặc bounded sample; tránh snapshot toàn file vào heap/log.
- Log trong test sử dụng synthetic data; không dùng raw test output làm nơi lưu secrets.

## 18. Ma trận kiểm thử tổng hợp method/path/query/header/body

| Trường hợp | Expected behavior |
|---|---|
| POST reserve hợp lệ | Method POST, đúng route/query/headers/JSON, 1 request |
| GET lookup | GET, URI template đúng, không gửi body ngoài contract |
| DELETE resource | DELETE và path chứa đúng identifier/ETag nếu required |
| PATCH Merge Patch | Method PATCH, media type đúng, explicit null không bị bỏ |
| Base URL có prefix | Không mất prefix hoặc tạo double slash |
| SKU chứa space | Encoding và round-trip theo contract |
| SKU chứa slash | Encode thành segment hoặc reject theo policy |
| SKU có `..` | Không traversal ra khỏi route |
| Query `C++ & Java` | Decoded value giữ nguyên dấu + và & |
| Cursor chứa `%`, `+`, `=` | Không double-encode/chuyển token |
| Query status repeated | Đúng số values, không collapse thành một value |
| Query optional null | Omit hoặc gửi explicit theo contract; không tự gửi "null" |
| Query empty value | Phân biệt absent/empty khi provider yêu cầu |
| Authorization | Đúng Bearer scheme và fake token dành cho upstream |
| Token/cookie cross-host | Không forward credential đến host khác |
| Idempotency-Key | Không missing, không đổi qua retry cùng intent |
| Accept/Content-Type | Đúng media type, không phụ thuộc casing của header name |
| Header `If-Match` | ETag đúng, preserve quoting |
| JSON body key naming | `order_id` không bị thành `orderId` |
| JSON number vs string | `quantity` đúng type |
| JSON null vs missing | Assert presence đúng ở PATCH |
| JSON array order | Assert thứ tự khi thuộc contract |
| JSON extra sensitive field | Không gửi field ngoài allowlist |
| Multipart | Parts, boundary, per-part media type, bytes đúng |
| Upload streaming | Body bytes/checksum và cleanup, không replay stream sai |
| Retry GET 503→200 | Đúng hai attempts trong budget, method/URL không đổi |
| POST timeout sau side effect | Không gửi key mới, reconcile/UNKNOWN |
| Redirect cross-host | Không rò Authorization, method theo policy |
| Body encoding UTF-8 | Round-trip Unicode chính xác |
| Validation invalid quantity | Báo lỗi trước network, không gửi request |
| Mock trả 201 cho request sai | Test vẫn fail vì method/path/query/body assertions |
| HTTP 429/503 response | Request đầu vẫn đúng, error handling không gửi thừa calls |
| Request trên WebClient chưa subscribe | Không có outgoing request |
| Cancel trước khi dispatch | Không gửi khi cancellation thật sự xảy ra trước network |
| Concurrent requests các tenants | Header/body/token không trộn giữa tenants |
| Client nâng cấp dependency | Contract tests bảo vệ wire behavior khi serializer/connector đổi |

## 19. Bài thực hành: kiểm thử Inventory Client end-to-end trên localhost

**Bối cảnh:** Order Service sử dụng Spring RestClient để POST giữ hàng và WebClient để GET danh sách kho. Partner API có path `/v1/reservations` và `/v1/items`, JSON snake_case, Bearer token theo audience, cursor pagination và idempotency key. Team muốn phát hiện lỗi trong request trước khi triển khai.

**Yêu cầu thực hiện:**

1. Lập bảng hợp đồng cho từng operation: method, scheme/host, path, query, headers required/forbidden, body schema và number of attempts.
2. Tạo DTO `ReservationRequest` với `@JsonProperty("order_id")`, validate quantity và required IDs.
3. Viết `InventoryGateway.reserve` sử dụng injected RestClient, URI builder, Content-Type/Accept, token provider và idempotency key.
4. Dùng `MockRestServiceServer.bindTo(RestClient.Builder)` để assert POST/URI/Authorization/Idempotency-Key/JSON body/201 response.
5. Test invalid quantity, blank order ID và blank idempotency key đều fail trước HTTP.
6. Dùng MockWebServer làm HTTP server cục bộ, JDK HttpClient gửi POST với UTF-8 JSON; kiểm tra `RecordedRequest` và body qua `JsonNode`.
7. Viết `ReactiveInventoryGateway.search` cho WebClient; test query `"C++ & Java"` và repeated `status`, không khẳng định thứ tự toàn query nếu API không yêu cầu.
8. Bổ sung negative query cases với cursor `"C+1"`, Unicode và `null`; xác định giá trị query sau decode.
9. Thêm test bảo mật: không forward Cookie/Proxy-Authorization, token đúng upstream, không gửi field `internal_role`.
10. Test PATCH `application/merge-patch+json` có `nickname:null`; không chuyển thành missing hoặc empty string.
11. Với provider hỗ trợ idempotent POST retry, test 503→201 cùng key và cùng body, assert exact attempt count.
12. Với timeout sau khi server đã ghi side effect, kiểm tra gateway không tạo key mới và có nhánh reconciliation.
13. Kiểm tra default headers/interceptors của builder production đã được áp dụng trong integration test.
14. Thêm CI test suite phân biệt fast mock-transport tests và near-wire HTTP tests; giữ TLS/mTLS tests riêng.
15. Đo thời gian chạy, tránh flaky timeouts và không gọi Partner production từ CI.

**Tiêu chí đạt:** Một thay đổi sai ở method, prefix path, query encoding, Authorization, idempotency key, JSON field naming, null semantics hoặc retry count phải làm test thất bại đúng nguyên nhân. Test độc lập với Partner thật, không chứa secrets thật và thực sự quan sát request đã phát ra.

## 20. Tổng kết và câu hỏi tự kiểm tra

**Ghi nhớ:** Kiểm thử HTTP client không chỉ là “mock response rồi assert kết quả”. Bạn cần kiểm tra **request contract mà downstream thấy**:

- `method` chính xác theo thao tác.
- `path` đúng segments, version prefix và encoding.
- `query` đúng presence, values, duplicates và canonicalization nếu có ký.
- `headers` đúng những trường bắt buộc, không rò credentials không thuộc scope.
- `request body` đúng media type, JSON fields/types/values hoặc bytes/checksum theo hợp đồng.
- **Số attempts** và retry semantics phải chính xác, nhất là với operations có side effect.

`MockRestServiceServer` giúp test nhanh RestClient ở mức mock transport. Fake HTTP server cục bộ như MockWebServer giúp test JDK HttpClient và WebClient với serializer/connector thật hơn. Cả hai đều bổ trợ nhau; không có công cụ nào tự bảo đảm upstream contract đúng nếu test expectations đã viết sai. Hãy lấy expectations từ API specification/fixtures đã được hai phía thống nhất và bảo vệ bằng regression tests.

**Câu hỏi tự kiểm tra:**

1. Vì sao test chỉ assert response 201 vẫn có thể bỏ qua request dùng sai method?
2. Khi nào so sánh nguyên request path/query string là đúng, và khi nào nên parse query thành multi-map?
3. Vì sao `C+1` và `C%2B1` có thể bị hiểu khác nhau trong query? Làm gì để tránh double encoding?
4. Vì sao URL `/v1/items/A/B` có thể không tương đương một identifier chứa slash `A/B`?
5. Tại sao header name có thể khác casing mà test không nên fail, nhưng Bearer token value phải so sánh chính xác?
6. Vì sao cần assert absence của `Cookie` hoặc `Proxy-Authorization` trong outbound call?
7. `content().json(...)` có bảo đảm không có extra JSON field trong mọi cấu hình không? Muốn strict schema thì làm gì?
8. Khi nào `JsonNode.equals` là đủ và khi nào phải assert byte-for-byte?
9. `{"nickname":null}` khác `{}` thế nào trong JSON Merge Patch? Content-Type có tác dụng gì?
10. Vì sao kiểm thử WebClient chỉ bằng `ClientRequest` có thể bỏ qua lỗi body serializer?
11. Vì sao tạo `Mono` không chứng minh HTTP request đã được phát?
12. Với `MockWebServer`, làm sao assert actual method, encodedPath, repeated query parameters, headers và JSON body?
13. Khi JDK HttpClient chạy trên Java 17, vì sao không dùng `try (HttpClient client = ...)`?
14. Một POST được retry sau 503; test phải assert những gì về idempotency key/body và số attempts?
15. Nếu Partner đã xử lý POST nhưng response bị mất, test nào chứng minh client không tạo side effect trùng?
16. Làm thế nào test request không được gửi khi quantity không hợp lệ?
17. Vì sao phải tách unit mock-transport tests, local HTTP integration tests và TLS/proxy-specific tests?
18. Tại sao không dùng production tokens, raw logs và live Partner API trong bộ test CI thông thường?
