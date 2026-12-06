# Payload introspection: tối ưu kích thước và chi phí xác minh opaque token mà không giảm an toàn

**Chương:** Performance  
**Bài học:** Payload introspection  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Ngôn ngữ:** Tiếng Việt

Khi một API dùng **opaque access token** trong OAuth 2.0, Resource Server (RS) thường không tự giải mã token thành quyền truy cập. Nó gọi **Token Introspection** tới Authorization Server (AS) theo **RFC 7662**, gửi token qua một yêu cầu HTTP được xác thực và nhận JSON mô tả trạng thái cùng metadata có thể có. Đây là một ranh giới bảo mật quan trọng, đồng thời có thể là điểm gây **độ trễ, băng thông, CPU xử lý JSON, áp lực cấp phát bộ nhớ, garbage collection và tải lên AS**.

**Payload introspection** là toàn bộ nội dung ứng dụng cần gửi và nhận trong trao đổi này: độ dài opaque token trong form request, fields của response, cách biểu diễn JSON, phần metadata cần thiết để RS quyết định authentication/authorization, và kích thước đã truyền qua các lớp HTTP. Khi thiết kế hiệu năng, không thể chỉ hỏi “JSON có bao nhiêu byte?” mà phải hỏi **những byte ấy có cần thiết, có được phép tiết lộ cho caller này, có bị chặn giới hạn và được xử lý đúng trạng thái/token profile hay không?**

Bài học thuộc module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, giúp hiểu opaque token khác JWT, cách RS xác minh qua introspection, quản lý scope/audience/thời hạn/thu hồi/cache và khả năng chịu lỗi. Tối ưu payload chỉ là một phần của tổng chi phí. Nếu rút response để giảm 1 KB nhưng làm RS bỏ kiểm audience hoặc sender binding, “tối ưu” đó không được chấp nhận.

> **Nguyên tắc:** AS trả **đủ bằng chứng để RS ra quyết định đúng**, không trả toàn bộ hồ sơ người dùng hay trạng thái grant không cần thiết. RS giới hạn kích thước, kiểu dữ liệu, độ sâu JSON và thời gian xử lý; token không xác minh được hoặc metadata vi phạm hợp đồng phải được từ chối an toàn, không được cấp quyền mặc định.

**Bối cảnh ví dụ:** một AS `https://auth.example.test` và ba RS: Orders (`orders-api`), Billing (`billing-api`) và Reports (`reports-api`). Opaque token, payload, host, latency, QPS, version và giới hạn minh họa là dữ liệu tổng hợp; chúng **không phải giá trị mặc định do RFC 7662 quy định**. Ví dụ dùng Java 17+, Spring Boot 3.x, Spring Security 6.x, JUnit 5 và HTTP clients; cần đối chiếu phiên bản trước khi biên dịch hoặc triển khai. `SPECIAL_NOTE` không có ràng buộc bổ sung.

## Mục tiêu học tập

1. Mô tả chính xác **POST request** và **JSON response** của RFC 7662, đặc biệt `active` bắt buộc và metadata tùy chọn.
2. Phân biệt **kích thước payload ứng dụng**, kích thước HTTP trên dây, overhead TLS và chi phí CPU/JSON parsing.
3. Xác định fields tối thiểu theo **hợp đồng AS–RS**, scope/audience/expiry/client identity/token binding.
4. Giải thích tại sao giảm metadata phải phối hợp giữa AS và RS; **không được làm mất bằng chứng cấp quyền hoặc phá vỡ token profile**.
5. Thiết kế response budget, giới hạn parser, timeouts, content-type và streaming/buffering có kiểm soát.
6. Ước lượng băng thông, memory churn và tải AS từ QPS, response size, cache hit ratio và latency.
7. Phân biệt latency p50/p95/p99, queueing, cold starts, handshake và network transfer.
8. Đánh giá nén payload, keep-alive, HTTP/2 và caching dựa trên đo lường, không suy đoán.
9. Kiểm tra revocation staleness, fail-closed và tính riêng tư của response khi cache/tối ưu.
10. Xây metrics và benchmark/test matrix cho payload lớn, JSON lạ, AS lỗi và nhiều RS khác nhau.

---

## 1. Payload introspection là gì?

Trong một flow điển hình:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server

    C->>RS: GET /api/orders/123 + Authorization: Bearer T
    RS->>AS: POST /introspect (token=T, caller auth)
    AS->>AS: Look up token state and caller rights
    AS-->>RS: HTTP 200 + {"active":true,"scope":...}
    RS->>RS: Verify issuer/audience/exp/profile/scope
    RS-->>C: Resource response, or 401/403
```

Thành phần trao đổi:

| Phần | Ví dụ | Tác dụng | Rủi ro hiệu năng/an toàn |
| --- | --- | --- | --- |
| Request URL | `/oauth2/introspect` | Định tuyến endpoint trusted | SSRF/redirect nếu lấy từ client |
| Caller authentication | Basic, mTLS hoặc phương thức AS yêu cầu | Cho phép RS introspect | Secret exposure/handshake |
| Form body | `token=T&token_type_hint=access_token` | Chỉ định token | Băng thông, raw bearer leak |
| HTTP headers | Content-Type, Accept, Authorization | Xác định media type, xác thực | Header size, credentials |
| Response status | HTTP 200 hoặc HTTP errors | Transport/protocol signal | 200 không tự có nghĩa active |
| Response `active` | `true` hoặc `false` | Trạng thái token | Boolean bắt buộc theo RFC |
| Response metadata | scope, client_id, sub, exp, aud, iss, cnf... | RS kiểm trust/permission | Size, privacy, parsing |
| TLS/transport | HTTPS, keep-alive | Bảo vệ bí mật và hiệu năng | RTT, handshake/connection pool |

**Payload request** và **payload response** là hai trục tối ưu khác nhau. Request thường rất ngắn so với response đầy đủ metadata, nhưng có thể tăng mạnh khi token string dài bất thường hoặc dùng client assertion nhiều byte. Người gửi có thể kiểm soát token input, nên RS cần bound token length trước khi gửi sang AS.

### 1.1. Opaque token không nhất thiết có độ dài cố định

Opaque access token có thể là reference random String, nhưng **OAuth không quy định độ dài cố định** cho tất cả nhà cung cấp. Không nên xây parser dựa vào “chắc chắn chỉ 32 ký tự”; cũng không cho phép token 10 MB tạo outbound form và log. Cần đặt **maximum accepted token size** theo AS issuance contract và test boundary.

### 1.2. Introspection không phải JWT validation

JWT self-contained thường cho phép RS validate signature/claims locally nhưng có chi phí chữ ký, JWKS cache và độ trễ trạng thái revoke. Opaque token cần AS lookup hoặc shared trusted state. Vì vậy tối ưu payload/HTTP path có tác dụng trực tiếp lên p99 khi RS gọi AS per request; so sánh tổng thể phải bao gồm **freshness, revocation, network trust và security policy**, không chỉ bytes.

### 1.3. Không phải request nào cũng phải gọi AS

Nếu RS có **positive introspection cache** được policy cho phép, một số request có thể dùng verified evidence còn hạn mà không gọi AS. Cache hit làm giảm payload/AS QPS, nhưng tạo revocation window. Vì vậy các benchmark phải phân tách **AS-call path** và **cache-hit path**.

## 2. Cấu trúc request theo RFC 7662

### 2.1. HTTP POST form-urlencoded

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_SYNTHETIC_TOKEN>&token_type_hint=access_token
```

Các điểm quan trọng:

- `token` là tham số bắt buộc trong form để chỉ token được introspect.
- `token_type_hint` là **tùy chọn**; AS có thể dùng để tìm nhanh hơn nhưng không nên dựa vào hint như bằng chứng loại token.
- RS phải được xác thực/ủy quyền theo chính sách AS, không thể lấy bearer token của user để thay caller secret.
- Không gửi token qua GET/query, vì dễ rò ở URL/history/proxy logs.
- Không log HTTP form body hoặc Basic client credentials khi đo payload.
- Nếu token chứa `+`, `&`, `=`, `%` hoặc ký tự đặc biệt, **form encoding** phải đúng.

### 2.2. Kích thước form request được tính thế nào?

Ví dụ chuỗi token synthetic dài 64 ký tự ASCII và form:

```text
token=<64 ASCII characters>&token_type_hint=access_token
```

Tổng bytes form body phụ thuộc:
- Độ dài **sau form encoding**, không chỉ `token.length()` trong Java.
- Tên field và dấu `=`/`&`.
- `token_type_hint` có được dùng hay không.
- Character encoding, thường UTF-8.

Ngoài body còn overhead header/TLS/TCP/HTTP framing; khi đo “payload KB”, phải ghi rõ **layer đo**.

### 2.3. Input không hợp lệ không được khuếch đại ra AS

Nếu client gửi Bearer token cực dài hoặc chứa ký tự không hợp lệ theo parser policy, RS nên từ chối **trước outbound call**. Test:
- Không có Authorization header.
- Empty token.
- Token dài đúng giới hạn.
- Token dài vượt giới hạn.
- Header dài vượt reverse proxy/Servlet bounds.
- Token có ký tự cần percent encoding.
- Token random spraying nhiều unique values.

**Không** đổi một token quá dài thành token đã cắt rồi gửi AS: truncation có thể gây alias, sai audit hoặc token collision. Reject toàn bộ input không phù hợp.

## 3. Cấu trúc response theo RFC 7662

### 3.1. Token không hoạt động

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Theo RFC 7662, `active` là **boolean bắt buộc**. Response inactive thường tối thiểu, không nên tiết lộ grants/subject cho caller không được phép. HTTP 200 ở đây là thành công của **yêu cầu introspection**, không chứng minh token active.

### 3.2. Token đang hoạt động

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-web",
  "token_type": "Bearer",
  "exp": 1893456900,
  "iat": 1893456000,
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test"
}
```

Đây là **payload minh họa**. Các trường khác `active` là tùy chọn theo RFC 7662 hoặc do extension/profile định nghĩa. Nếu Orders contract yêu cầu `iss`/`aud`/`exp` thì đó là **yêu cầu ứng dụng** cần được bảo đảm và test, không phải lời khẳng định mọi AS theo RFC đều trả đủ.

### 3.3. Một vài trường phổ biến

| Trường | Ý nghĩa | Có cần với mọi RS? | Lưu ý performance/privacy |
| --- | --- | --- | --- |
| `active` | Token có hiệu lực theo AS verdict | Có, bắt buộc theo RFC | Boolean, reject sai kiểu |
| `scope` | Grant scopes, dạng string phân cách space ở wire | Tùy authorization policy | Độ dài tăng theo số scope |
| `client_id` | OAuth client đã được cấp token | Nếu client/workload policy cần | Không tự coi là human subject |
| `token_type` | Loại token (ví dụ Bearer) | Theo token profile | Không tự convert unknown thành Bearer |
| `exp` | Expiry NumericDate seconds | Nếu RS dùng expiry/cache guard | Không nhầm seconds/milliseconds |
| `iat` | Issued-at | Khi AS/RS contract cần | Không phải field bắt buộc |
| `nbf` | Not-before | Khi policy yêu cầu | Không bỏ qua trong profile cần |
| `sub` | Principal subject | Nếu user identity policy cần | PII/correlation |
| `aud` | Audience/resource | Nếu RS kiểm đúng resource | Có thể String/list tùy profile |
| `iss` | Issuer | Nếu multi-AS/trust policy cần | Exact trust match |
| `jti` | Token ID | Khi có use case được phép | Stable correlation/privacy |
| `username` | Human-readable name | Thường không cần ở API | PII, không dùng mặc định |
| `cnf` | Sender-constrained token confirmation | Nếu mTLS/DPoP-bound | Cần request proof riêng |
| Custom entitlements | Grant/role/tenant claims | Chỉ theo hợp đồng | Có thể làm payload phình lớn |

**Mọi field được giữ lại phải có lý do:** authentication, authorization, token-binding, audit contract hoặc workflow được phê duyệt. Một “user profile nguyên vẹn” không nên đi theo mọi introspection response nếu RS chỉ cần `sub`, `aud`, `exp` và vài scope.

### 3.4. AS response không phải authoritative user directory

Thông tin user profile thay đổi nhanh và nhạy cảm. Đưa hàng chục claims như email, địa chỉ, nhóm hàng trăm phần tử, quyền theo từng object vào introspection làm tăng payload và nguy cơ stale claims. Nếu RS cần RBAC/ABAC, xác định rõ dữ liệu nào AS chịu trách nhiệm, dữ liệu nào là **domain policy/Directory** và kiểm freshness riêng. Không tự rút gọn những fields cần thiết cho security bằng cách cho qua tất cả requests.

## 4. Payload theo từng Resource Server, không “one giant JSON”

Ví dụ AS cấp token cho Orders, Billing và Reports:

| RS | Authorization bắt buộc | Metadata AS tối thiểu ví dụ | Không cần mặc định |
| --- | --- | --- | --- |
| Orders | `orders:read`/`orders:write`, đúng audience, expiry | `active`, `iss`, `aud`, `exp`, `scope`, `sub`/`client_id` theo profile | Email, address, full role tree |
| Billing | `payments:read`/`payments:approve`, đúng audience, sender proof | Các trường trên + `cnf` khi bound | Orders object permissions |
| Reports | `reports:read`/`reports:export`, workload profile | `active`, `iss`, `aud`, `exp`, `scope`, `client_id`, binding metadata nếu áp dụng | Human username/profile |

### 4.1. Caller-scoped response

AS biết **RS caller đã được xác thực** và có thể áp **visibility policy** để chỉ trả metadata caller được phép thấy. Đây là cách vừa giảm size vừa bảo vệ privacy. Tuy nhiên giới hạn/format response phải được ghi trong AS–RS contract và không được tạo nhầm `active:true` cho caller không nên introspect token đó.

### 4.2. Không làm sai phạm vi bằng “lọc scope” tùy tiện

Nếu token có scopes cho nhiều resources, AS không nên trả scope không phù hợp chỉ vì “muốn nhỏ hơn” theo cách khiến RS hiểu sai grant. Chỉ phát các scope cần thiết sau khi **resource-specific authorization policy** xác định và đồng bộ contract. RS vẫn phải kiểm `aud`/scope tương ứng; không coi thiếu field là quyền mặc định.

### 4.3. Không tự bỏ `cnf` để giảm bytes

AS response chứa `cnf.jkt` cho DPoP hoặc `cnf["x5t#S256"]` cho certificate-bound mTLS token. Nếu proxy/decorator bỏ `cnf` nhằm giảm payload và RS coi token là bearer thường, đó là **sender-binding downgrade**. Không tối ưu theo cách loại bỏ thông tin quyết định request proof.

## 5. “Nhỏ” chưa đủ: chất lượng JSON quan trọng hơn số byte

Một JSON ngắn nhưng chứa field sai kiểu là rủi ro. Một response lớn nhưng hợp đồng rõ và bounded có thể an toàn hơn một “tối ưu” làm parser lẫn lộn.

### 5.1. Validation tối thiểu

- Response phải là JSON object theo contract.
- `active` là **boolean**, không phải string `"true"` hoặc integer `1`.
- Không chấp nhận duplicate keys nhạy cảm với semantics khác nhau (ví dụ hai `active`), nếu parser/profile không chỉ rõ behavior an toàn; nên reject ambiguous JSON.
- `exp` tại wire là NumericDate; adapter có thể normalize thành `Instant`. Phải test units và overflow.
- `scope` có schema rõ (wire String; internal normalized Collection có thể được hỗ trợ).
- `aud`/`iss` được kiểm đúng AS–RS contract.
- Bound token phải giữ/validate `cnf` và request proof.
- Fields lạ không được tự map thành `ROLE_ADMIN` hoặc new scopes.

### 5.2. Depth và cardinality bounds

Response có thể chứa arrays/nested objects ngoài dự kiến. Giới hạn:
- max response **decompressed** bytes;
- max JSON nesting depth;
- max string length;
- max properties count / array elements;
- max scope count, scope length, claim types;
- parse deadline/CPU budget;
- HTTP read timeout và connection limits.

Không dùng “JSON object nhìn nhỏ” làm bằng chứng an toàn khi nó có chuỗi/array cực lớn hoặc nén thành tỉ số hàng nghìn lần.

### 5.3. ASCII, UTF-8 và đơn vị bytes

`String.length()` trong Java đếm UTF-16 code units; UTF-8 payload bytes có thể khác. Để đo payload application actual bytes, mã hóa bằng UTF-8 và lấy length trên `byte[]`, hoặc đếm bytes ở transport instrumentation. Scope names thường ASCII trong ví dụ nhưng custom claims/username có thể là UTF-8 nhiều bytes.

## 6. Phân biệt các lớp kích thước

Khi nói “introspection payload 2 KB”, phải xác định đang đo gì:

| Kích thước | Nơi đo | Bao gồm |
| --- | --- | --- |
| Request body bytes | Body trước network | `token=...` sau form encoding |
| Response body bytes | JSON UTF-8 sau decode | Metadata JSON |
| Encoded body bytes | Sau Content-Encoding nếu dùng | Có thể khác decompressed bytes |
| HTTP message bytes | Headers + body/framing | Basic headers, content-type, status |
| Transport bytes | Network counters | TLS/TCP/HTTP overhead, retransmission |
| Heap allocation bytes | JVM allocation profiler | Strings, JSON tree, wrapper objects, copies |
| Log/trace bytes | Observability pipeline | Chỉ safe metadata, không raw body |

### 6.1. Content-Length không phải parser memory

`Content-Length` mô tả độ dài entity body ở transport tương ứng, không giới hạn heap allocations của JSON parser, decompressed body hoặc ứng dụng copy dữ liệu thêm lần nữa. Với compressed response, **giới hạn cả encoded và decompressed sizes**.

### 6.2. Framing/MTU và round trips

Response nhỏ hơn có thể giảm số frames/segments, nhưng không nên tự tuyên bố “1 KB luôn nhanh hơn 2 KB”. Trên đường truyền nhanh, **RTT, TLS handshake, queueing và AS database lookup** có thể chiếm phần lớn latency; phải đo tỷ lệ đóng góp trước khi tối ưu payload.

### 6.3. Bỏ whitespace không giải quyết mọi thứ

JSON minification bỏ spaces/newlines có thể tiết kiệm bytes, nhưng **không bỏ được dữ liệu dư thừa semantically**. Một mảng 200 roles hoặc custom claims dài vẫn lớn. Ưu tiên giảm **số trường và giá trị không cần thiết** theo contract; minify chỉ là tối ưu nhỏ phụ.

## 7. Ước tính chi phí payload theo QPS

Đặt:

- `Q` = số request được bảo vệ đến RS mỗi giây;
- `h` = cache hit ratio của verified introspection result;
- `m = 1-h` = cache miss fraction;
- `S_req` = bytes request body/form trung bình;
- `S_res` = bytes response body trung bình, có thể khác active/inactive;
- `N` = số RS instances, ảnh hưởng concurrency, không nhân Q lần nữa nếu Q đã là tổng traffic.

Ước lượng AS introspection request rate:

\[
Q_{\mathrm{AS}} \approx Q \times (1-h)
\]

Băng thông body tổng hai chiều:

\[
B_{\mathrm{body}} \approx Q_{\mathrm{AS}}(S_{\mathrm{req}}+S_{\mathrm{res}})
\]

Đơn vị `B_body` là bytes/second, **chưa** gồm HTTP/TLS/TCP, retries, failed requests, response error bodies hoặc push invalidation.

### 7.1. Ví dụ minh họa

Giả sử:
- `Q = 20.000` protected requests/s (toàn cluster);
- `h = 0,90`;
- request body `S_req = 150 B`;
- active response body `S_res = 1.200 B`.

Khi đó:

\[
Q_{\mathrm{AS}} = 20.000 \times 0,10 = 2.000/s
\]

\[
B_{\mathrm{body}} = 2.000 \times (150+1.200)
= 2.700.000\text{ B/s}
\]

Tương đương khoảng **2,7 MB/s** (decimal) body hai chiều và khoảng **233 GB/ngày** nếu giữ tải đó liên tục suốt 24 giờ, **không phải** tổng network billing do còn overhead và traffic khác.

Nếu không cache (`h=0`), body bandwidth tăng lên **27 MB/s**, khoảng **2,33 TB/ngày**. Lợi ích cache rất lớn nhưng phải đánh đổi với freshness/revocation policy, không tự đặt `h=0,9` bằng cách cache 24 giờ.

### 7.2. Nếu giảm active response 1.200 B xuống 500 B

Ở `Q_AS=2.000/s`:
- Tiết kiệm `700 B × 2.000 = 1.400.000 B/s` ≈ **1,4 MB/s**.
- Tiết kiệm ≈ **121 GB/ngày** body egress nếu traffic không đổi.

Nhưng lợi ích p99 có thể thấp nếu phần lớn thời gian là DB lookup/RTT. **Kiểm perf profiler trước và sau**; không đánh đổi kiểm scope/audience/expiry chỉ để giảm 700 bytes.

### 7.3. Active và inactive payload size khác nhau

Khi có nhiều random invalid tokens, AS thường trả minimal `{"active":false}` nên average response size giảm, nhưng QPS/DB lookup/rate limiting có thể tăng. Vì vậy không đo chỉ `avg_response_bytes` rồi kết luận AS giảm tải; phải đo **QPS, CPU, RPS inbound, decision latency và denial category** cùng nhau.

## 8. Latency budget từ request đến response

Độ trễ token validation của cache-miss path có thể chia:

\[
L_{\mathrm{total}}
= L_{\mathrm{pool}}
+ L_{\mathrm{connect/TLS}}
+ L_{\mathrm{network}}
+ L_{\mathrm{AS\ lookup}}
+ L_{\mathrm{serialization}}
+ L_{\mathrm{transfer}}
+ L_{\mathrm{parse}}
+ L_{\mathrm{policy}}
\]

Đây là **mô hình phân rã**; trong thực tế một số bước chồng lấp, keep-alive/HTTP2 thay đổi cấu trúc và ghi đo có overhead riêng.

### 8.1. Đừng quy mọi latency cho JSON bytes

Ví dụ minh họa một cache miss:
- Chờ connection pool: 4 ms.
- RTT/transfer network: 18 ms.
- AS token store lookup + caller policy: 9 ms.
- JSON serialize + parse: 2 ms.
- RS policy mapping: 1 ms.

Tổng xấp xỉ **34 ms**. Nếu giảm JSON parse 2 ms xuống 1 ms, tiết kiệm 1 ms; nếu pool queue tăng từ 4 lên 50 ms khi burst, p99 vẫn xấu. Trước khi xây custom binary introspection protocol, đo đúng component.

### 8.2. Phân tích p50/p95/p99

- p50 phản ánh median, thường che burst.
- p95/p99 nhạy với queueing, cache miss storms, GC pauses, TLS re-handshake, AS replicas chậm.
- p99 cache-miss latency khác p99 overall protected request latency.
- Histogram buckets cần đủ chi tiết quanh target SLO; không suy p99 từ averages.

**Không** dùng trung bình `(p99_cache_hit + p99_cache_miss)/2` để suy p99 tổng thể; percentile của mixture không được tính như vậy.

### 8.3. End-to-end SLO

Một API Orders có thể đặt example SLO: p99 authn latency dưới 100 ms khi AS khỏe, nhưng đây là **mục tiêu nội bộ giả định**. Nếu AS request mất 200 ms ở vùng khác, không có “payload compression” nào tự đảm bảo 100 ms. Cần location/network, connection pooling, caller policy và cache freshness thiết kế phù hợp.

## 9. CPU, JSON parsing và Java heap churn

### 9.1. Mỗi introspection miss tạo allocations

Một pipeline có thể tạo:
- encoded form body bytes;
- HTTP request objects + headers;
- response bytes/buffers;
- JSON parser tokens/tree model;
- Map/Collection cho claims;
- `OAuth2AuthenticatedPrincipal`;
- authority objects `SCOPE_*`;
- immutable/copied structures;
- cache entry.

Mỗi bước có thể copy dữ liệu; số bytes **allocated per request** có thể lớn hơn nhiều lần response body size. Theo dõi allocator/profiler thay vì chỉ HTTP `Content-Length`.

### 9.2. Stream parse vs buffering

Streaming parser có thể giảm peak memory cho một số payload, nhưng introspection response thường nhỏ và framework có thể buffer. Không mặc định custom streaming implementation luôn tốt: chi phí code, correctness và attacker input limits có thể lớn hơn lợi ích.

Đặc biệt, **streaming không miễn trừ** giới hạn max bytes, max depth và JSON semantics (duplicate keys/type). Không được accept `active:true` rồi bỏ qua metadata còn lại nếu response chưa parse/validate đầy đủ.

### 9.3. G1/ZGC và GC metrics

Java GC lựa chọn phụ thuộc service workload. Đo:
- allocation rate (bytes/s);
- GC pause p95/p99;
- live heap và old generation pressure;
- per-request allocation bằng JFR/profiler;
- CPU time deserialize/serialize;
- connection pool utilization.

Không chọn ZGC, cấu hình heap hoặc đổi JSON library chỉ từ ví dụ này; benchmark trên production-like traffic, JVM version và AS profiles thực.

## 10. Security boundary: response quá lớn phải xử lý thế nào?

Một AS hợp lệ cũng có thể trả payload bất thường do cấu hình lỗi, scope explosion hoặc bug. Nếu AS bị compromise hoặc có intermediary không đáng tin, JSON lớn/nested còn là nguồn DoS.

### 10.1. Giới hạn theo contract, không một số duy nhất cho mọi hệ thống

Định nghĩa tham số ví dụ:

```text
MAX_BEARER_TOKEN_BYTES            = 4096
MAX_INTROSPECTION_RESPONSE_BYTES  = 16384  (decompressed)
MAX_JSON_DEPTH                   = 16
MAX_SCOPE_COUNT                  = 64
MAX_SCOPE_LENGTH                 = 128
MAX_AUDIENCE_COUNT               = 32
HTTP_RESPONSE_TIMEOUT            = 500 ms
```

**Các số này hoàn toàn minh họa, không phải default Spring/RFC.** Chúng phải được chọn sau khi khảo sát AS legitimate responses, tính đến UTF-8, multi-audience, sender-binding metadata và contract compliance, rồi có review/chính sách rollouts. Bound quá chặt có thể gây 401/availability incident cho token hợp lệ; bound quá rộng gây DoS.

### 10.2. Giới hạn bytes trước khi parse

- Limit số bytes network/buffer; với decompression cần limit **output bytes**.
- Không chỉ kiểm `Content-Length` vì header có thể thiếu/sai hoặc payload được chunked/compressed.
- Không gọi `readAllBytes()` trên response unbounded.
- Không build String full response rồi mới so bytes.
- Content-Type/charset theo contract; từ chối non-JSON/malformed payload.
- Reject duplicate security-relevant fields nếu parser/policy có ambiguity.
- Khi vượt bound: **không** fallback active principal.
- Error logging: ghi `response_too_large`, AS alias và request ID; không log response body.

### 10.3. Cảnh báo compression bombs

Một JSON được gzip nén còn vài KB có thể bung ra hàng chục MB do lặp content; parser có thể exhaust memory. Giới hạn raw encoded bytes **và** decoded bytes, đồng thời giới hạn ratio/CPU nếu cần. Nén không được phép tạo “đường tắt” bỏ validate các fields.

### 10.4. Không truncate AS response

Nếu body vượt max, **reject toàn bộ**; không cắt đến `{"active":true,...}` rồi parse partial, vì fields bảo mật có thể nằm sau phần đã cắt. Không dùng regex quét active flag trên raw JSON để “nhanh hơn”.

## 11. Tối ưu phía Authorization Server: chỉ trả fields cần thiết

Response nhỏ nhất có ý nghĩa **không phải luôn `{"active":true}`**. Nếu Orders cần issuer/audience/expiry/scopes để authorize, bỏ các field đó khiến RS không đủ bằng chứng. Thiết kế **hợp đồng dữ liệu** trước khi đo bytes.

### 11.1. Phân tầng metadata

| Nhóm | Fields minh họa | Quyết định |
| --- | --- | --- |
| Trạng thái | `active` | Bắt buộc RFC 7662, boolean |
| Giới hạn truy cập | `iss`, `aud`, `exp`, `nbf` nếu policy dùng | Required theo RS profile |
| Quyền | `scope`/trusted entitlements | Chỉ grants cần thiết |
| Định danh/profile | `sub`, `client_id`, `token_type` | Theo human/workload profile |
| Sender constraint | `cnf` | Không bỏ cho mTLS/DPoP-bound token |
| Audit/lifecycle | `iat`/`jti` | Chỉ khi hợp đồng cần |
| Human profile | `username`/`email`/`name` | Tránh mặc định |
| Custom groups/tenants | danh sách roles/entitlements | Có thể làm payload phình lớn |

### 11.2. Caller-scoped projection

AS xác thực `orders-rs` và có thể trả subset metadata mà caller được phép biết. Billing có thể cần `cnf`/audience khác. Chính sách projection phải gắn **authenticated RS caller**, token thật và AS authorization policy, không lấy “requested audience” từ header do client tự ý khai để tiết lộ dữ liệu.

### 11.3. Contract phải ổn định

AS muốn đổi `scope` từ String wire sang Collection nội bộ, thêm `aud` array hay bỏ `sub` cần có tests và compatibility review. RFC 7662 có optional fields, nhưng nếu RS contract yêu cầu, **bỏ field sẽ là breaking change** và RS phải fail closed theo policy.

### 11.4. Không nhét object permissions vào introspection

`orders:read` không có nghĩa user được xem mọi order. AS không cần gửi hàng nghìn object IDs để RS làm BOLA/owner checks. Đặt domain authorization ở nguồn phù hợp, caching riêng theo freshness; không tự biến payload thiếu tenant list thành quyền mặc định.

## 12. Tối ưu phía Resource Server: projection và parser chính xác

Sau khi AS trả response, RS phải xác minh:
1. Request nhận qua **trusted AS endpoint** và RS caller được AS authenticate/authorize.
2. `active` là boolean true.
3. Issuer/audience/expiry/profile đáp ứng AS–RS contract.
4. Scope mapping exact, không cấp quyền vượt verified grants.
5. Với bound token, request hiện tại có proof hợp lệ.
6. Domain authorization vẫn kiểm tenant/object.

### 12.1. Minimal authenticated principal

RS có thể chỉ giữ trusted issuer, audience, expiry, subject/client ID được cần, approved scope/authorities, binding metadata cần thiết, cache deadline/policy version. Không copy nguyên introspection JSON vào `SecurityContext` hay Redis nếu không có use case và retention policy.

### 12.2. Không dùng substring cho scope

AS `scope="orders:reader orders:read payments:approve"`: Orders chỉ cấp `SCOPE_orders:read` nếu các trust checks khác đạt và allowlist chứa đúng scope. `String.contains("orders:read")` có thể match nhầm `orders:reader`. Thêm unit/property-based tests exact equality.

### 12.3. Không xóa `cnf` để giảm bytes

Token `cnf.jkt` hoặc `cnf.x5t#S256` yêu cầu sender-proof verification. Nếu AS/decorator bỏ `cnf` rồi RS coi token là Bearer, đó là **binding downgrade**. Một cache hit không cho phép bỏ proof check của request mới.

### 12.4. Không dùng regex làm JSON fast path

```java
// SAI: có thể match string literal/duplicate field/malformed JSON.
boolean active = json.contains("\"active\":true");
```

Dùng JSON parser với giới hạn bytes/depth/type/duplicate keys, đọc đầy đủ và validate metadata cần thiết trước khi tạo principal.

## 13. HTTP connection pooling, keep-alive và HTTP/2

Với introspection QPS cao, connection reuse có thể tiết kiệm nhiều hơn giảm vài trăm bytes.

### 13.1. HTTP/1.1 keep-alive

- Reuse TCP/TLS connection đáng tin, giảm handshake.
- Bound pool per AS route, active/pending/idle.
- Evict idle/stale connections theo transport configuration.
- Không reuse sai peer trust hay ngầm bỏ TLS verification.
- Đo pool wait, connect timeout và read timeout riêng.

### 13.2. HTTP/2 multiplexing

HTTP/2 có thể giảm connection overhead và tăng concurrency nhưng không phải lúc nào cũng nhanh hơn: một connection bị nghẽn, TCP loss, AS max concurrent streams, proxy/ALPN incompatibility và backpressure vẫn ảnh hưởng p99. Test bằng client, AS, ingress thật trước khi bật.

### 13.3. Cache miss burst và pool saturation

Khi hàng trăm pods cache lạnh đồng thời, pending requests tăng, AS queue kéo dài. Theo dõi leased/available connections, stream slots, pool wait p95/p99, AS inflight, response deadline. Không tăng pool size vô hạn khiến AS overload.

### 13.4. SSRF và redirect security

Introspection endpoint từ **trusted config**. Không lấy URL từ client `X-Issuer` hay token prefix chưa được xác minh. Nếu HTTP client follow 302 sang host khác, phải bảo đảm raw token và caller auth không được gửi tới untrusted endpoint; thường chọn redirect policy chặt hoặc reject theo contract.

## 14. Deadline, timeout và retry budgets

Một RS phải có **deadline chung** cho protected request; mọi AS calls/retries nằm trong budget đó.

```text
Ví dụ giả định request deadline 400 ms:
  domain work reserved              180 ms
  final response/network reserved    50 ms
  authentication budget             170 ms
    connection pool wait             20 ms
    cold connect/TLS                 40 ms
    AS read                          100 ms
    parse/policy                      10 ms
```

Đây là minh họa, không phải các bước lúc nào cũng diễn ra tuần tự. Connection reuse/HTTP2 có thể bỏ hoặc overlap một số bước.

### 14.1. Các timeout khác nhau

- Pool acquire timeout: đợi connection/stream slot.
- Connect timeout: tạo TCP/TLS connection.
- Response/read timeout: AS trả body đầy đủ.
- Overall deadline: API không block vượt budget.
- Parse CPU/size budget: JSON không chiếm vô hạn CPU/heap.

Chỉ đặt socket timeout mà để queue wait không giới hạn vẫn có thể exhaust servlet threads.

### 14.2. Retry có giới hạn

- AS `active:false` đã xác minh: **không retry để tìm active=true**.
- AS HTTP 401 caller credentials sai: sửa cấu hình, không retry per user request.
- AS 429/503/timeout: chỉ retry ít lần khi deadline còn, AS contract cho phép và có backoff/jitter.
- Tôn trọng `Retry-After` trong khả năng deadline; không tạo retry storm.
- Circuit breaker khi open phải fail closed nếu không có fresh cached evidence.
- Không tự tạo `SCOPE_orders:read` hoặc fallback active principal để cứu availability.

### 14.3. Timeout quá dài làm p99 tệ hơn

Tăng read timeout từ 1 giây lên 30 giây có thể giữ threads và pool slots quá lâu, làm cascade failure. Đo pool wait, AS CPU, backlog và timeout distribution trước khi chỉnh.

## 15. Compression: giảm bytes nhưng có chi phí CPU và rủi ro

Gzip/Brotli có thể giảm JSON có nhiều field lặp, nhưng introspection response thường nhỏ. CPU nén/giải nén, buffering và Content-Encoding interoperability có thể làm latency tệ hơn.

### 15.1. Khi nào có ích?

- Response lớn hơn threshold đo được.
- Network liên vùng bị giới hạn bandwidth.
- CPU AS/RS còn dư.
- HTTP client/proxy hỗ trợ Content-Encoding chính xác.
- Có max **encoded và decoded bytes**, depth/time/ratio limits.
- Đã đánh giá compression side-channels trong trường hợp response length phụ thuộc dữ liệu bí mật và attacker-controlled values.

### 15.2. Khi nào không có ích?

- Inactive `{"active":false}` chỉ vài bytes.
- Active response đã vài trăm bytes.
- JSON serialize/parse, AS DB lookup hoặc RTT chiếm chủ đạo.
- AS CPU quá tải.
- Compression khiến allocations/GC tăng.
- Chưa test decompression bombs.

### 15.3. Cần đo cả hai chiều

So sánh encoded bytes, decoded bytes, compression CPU, parser CPU, allocated bytes/op, AS p99, RS p99 và error rate. Không kết luận từ compression ratio đơn lẻ.

### 15.4. Compression bomb

HTTP `Content-Length=5 KB` có thể tương ứng hàng MB sau gzip. Giới hạn số bytes **sau giải nén** trước khi parser đọc trọn, không dựa duy nhất vào header. Khi vượt, reject toàn response; không parse partial `active:true`.

## 16. Positive introspection cache: giảm QPS, thêm stale window

Caching verified `active:true` có thể giảm payload traffic tới AS mạnh nhất, nhưng phải tuân security semantics:
- Chỉ cache sau khi AS-backed introspection và RS checks đã thành công.
- Không kéo dài TTL khi read hit.
- Không dùng sau `exp`.
- Context gồm issuer, caller, audience, token profile và policy version.
- Bound-token proof cần verify **mỗi request**.
- Không đổi AS 503/timeout thành active hay inactive verdict.
- Revoke SLO giới hạn freshness window.

### 16.1. TTL formula

\[
TTL_{\mathrm{positive}} \le
\max\left(0,\min(
TTL_{\mathrm{risk}},TTL_{\mathrm{RS}},TTL_{\mathrm{AS}},
exp-now-\Delta)\right)
\]

Nếu AS không cung cấp `TTL_AS` contract, không invent giới hạn AS; tính theo các bounds có cơ sở. `exp` optional theo RFC nhưng nếu AS–RS contract bắt buộc, response thiếu → reject. `Δ` là skew margin do policy xác định.

### 16.2. Revocation enforcement

AS revoke tại `t1` không đồng nghĩa mọi RS đã deny ngay; positive cache có thể stale trong TTL. Đo AS revoke commit → RS deny tại từng pod/region, so với SLO đã chấp nhận. Nếu Billing cần gần tức thì, TTL dài có thể không hợp lệ.

### 16.3. L1/L2 deadline tuyệt đối

Entry Redis có `cacheUntil=10:00:05`, L1 load lúc 10:00:04 chỉ còn 1 giây, không reset thành 5 giây. Test absolute deadline cả khi Redis eviction chậm.

### 16.4. Cache key không lộ token

Không dùng raw access token trong Redis key/log. HMAC cache key có thể namespace theo issuer/RS caller/audience/profile/policy, nhưng **không log HMAC digest** vì là stable tracking handle; HMAC key không mã hóa/protect cache value. ACL/TLS/value integrity cần review riêng.

### 16.5. Negative caching và token spraying

Verified `active:false` có thể được negative-cache ngắn theo policy để giảm repeated misses, nhưng AS HTTP 429/503 không phải inactive verdict. Với 10.000 random unique tokens, negative cache cũng không giúp; cần rate/inflight limits, AS caller quota, circuit breaker và admission control.

## 17. Single-flight / request coalescing

Nếu 100 requests đồng thời mang **cùng token** mà cache miss, có thể gộp AS calls theo context-scoped cache key thành một in-flight future.

```text
A, B, C: same verified context/token; cache miss
    -> single-flight leader A calls AS
    -> B/C await with their own bounded deadlines
    -> AS returns valid active response
    -> validate schema, trust, TTL
    -> share verified token metadata only
    -> each request checks its OWN route/tenant/proof
```

### 17.1. Ranh giới single-flight

- Gộp trong một JVM không tự gộp xuyên pods.
- Token string giống nhau nhưng audience/caller khác không share verdict.
- Một waiter timeout/cancel không làm hỏng leader cho waiters còn lại.
- Exceptional future phải được evict, không cache AS outage vô hạn.
- Không share `proof_verified=true` cho DPoP/mTLS requests khác nhau.
- Nếu 100 requests là **100 tokens khác nhau**, single-flight không giảm AS QPS.

### 17.2. Cache stampede sau rollout

L1 warmup đồng thời có thể làm AS spike. Có thể kiểm controlled rollout/warmup/jitter TTL **không vượt expiry**, rate budget và pool sizing. Không pre-populate fake active token metadata.

## 18. AS lookup và serialization thường quan trọng hơn JSON bytes

AS có thể:
1. Authenticate RS caller và kiểm caller authorization.
2. Lookup token state/expiry/revoke.
3. Load grant scope/audience/binding metadata.
4. Áp data-minimization policy theo caller.
5. Build response JSON và trả qua TLS.

Khi p99 cao, phân biệt AS DB lookup/index/locks, directory joins, caller auth, AS replica lag, serialization, CPU GC, TLS/pool/queue, không tự kết luận JSON là nút thắt.

### 18.1. N+1 entitlement hydration

Nếu AS phải join hàng trăm roles/permissions mỗi lần introspection, giảm response bytes không giảm query latency đủ. Thiết kế broad scopes/AS token state, domain object authorization ở nguồn phù hợp, hoặc cached entitlement với freshness riêng; không đưa hàng ngàn object IDs vào response.

### 18.2. Lookup keys và security

Token state lookup nên dùng secure indexed representation, không raw token trong query logs/DB slowlogs. AS không được bỏ caller authorization vì thấy cùng token được cache trước đó. Metrics `db_lookup_p99` và `as_response_bytes` tách nhau.

### 18.3. Read replicas và revocation consistency

AS replica trả `active:true` stale sau revoke ở primary có thể làm RS refresh cache sai. Regional replicas giúp RTT nhưng phải có revoke consistency policy; đo end-to-end lag và stale-fill races. “Nhanh hơn 10 ms” không phải lý do bỏ trust boundary.

## 19. Multi-region và data locality

| Kiến trúc | Lợi ích hiệu năng | Chi phí/rủi ro |
| --- | --- | --- |
| Mọi request RS gọi AS central | State fresh nếu AS consistency mạnh | RTT/AS dependency/QPS |
| RS positive cache TTL ngắn | Giảm AS QPS/network bytes | Bounded revoke lag |
| AS/regional introspection replicas | Giảm geographic RTT | Replica consistency/trust/privacy |
| Shared token state cấp cho nhiều RS | Có thể giảm network hops | Tăng blast radius/ACL/authorization complexity |

Payload `scope`/`sub`/`cnf` có privacy và data residency implications. Không sao chép toàn bộ AS token database đến tất cả services chỉ để giảm vài ms. Kiểm authenticated caller visibility, encryption, access và revoke propagation.

### 19.1. Multi-audience và scope

Orders/Billing/Reports có thể dùng cùng AS nhưng khác audience/grants. Một cache hit “active” của Orders không thể dùng nguyên principal tại Billing. Network optimization phải giữ caller isolation, exact audience và scope mapping.

## 20. Metrics để đo payload và performance có căn cứ

| Metric minh họa | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `oauth_introspection_request_body_bytes` | bytes histogram | Encoded form request |
| `oauth_introspection_response_decoded_bytes` | bytes histogram | JSON UTF-8 sau decompression |
| `oauth_introspection_response_encoded_bytes` | bytes histogram | Bytes encoded on HTTP |
| `oauth_introspection_latency_seconds` | seconds histogram | AS call end-to-end |
| `oauth_introspection_pool_wait_seconds` | seconds histogram | Connection pool queue |
| `oauth_introspection_parse_seconds` | seconds histogram | JSON decode/schema validation |
| `oauth_introspection_parse_rejections_total` | counter | Malformed/type/too large |
| `oauth_introspection_active_total` | counter | AS verified active |
| `oauth_introspection_inactive_total` | counter | AS verified inactive |
| `oauth_introspection_transport_errors_total` | counter | 429/503/timeout/TLS |
| `oauth_introspection_cache_hits_total` | counter | Fresh verified cache hits |
| `oauth_introspection_cache_misses_total` | counter | Misses |
| `oauth_introspection_inflight` | gauge | Concurrent AS calls |
| `oauth_introspection_singleflight_waiters` | gauge | Coalesced waiters |
| `oauth_as_caller_auth_failures_total` | counter | Caller credentials/config issue |
| `oauth_revoke_enforcement_lag_seconds` | seconds histogram | AS revoke→RS deny |
| `oauth_introspection_bound_rejections_total` | counter | Response size/decompression |
| `jvm_gc_pause_seconds` | seconds | Heap/GC behavior |

Labels chỉ nên là low-cardinality AS alias/RS/cache tier/outcome/reason enums/route groups. **Không log/label raw token, HMAC token digest, `sub`, `jti`, DPoP proof hoặc exact URL query.** Histograms và byte size phải được định nghĩa theo đo encoded/decoded/network rõ ràng, không trộn các nguồn.

### 20.1. AS error taxonomy

`active:false` khác AS HTTP 401 caller auth failed, HTTP 429 rate-limited, 503 unavailable và invalid JSON. Các category này có độ dài response/latency hoàn toàn khác; nếu gộp mọi lỗi thành “inactive” sẽ sai cả security lẫn perf analysis.

### 20.2. SLO baselines

Đặt SLO cho `p99 AS-call latency`, `p99 authn latency`, `response decoded bytes p99`, `parse rejections`, `revoke enforcement lag`, `AS QPS`. Các ngưỡng chỉ được lựa chọn từ data production-like và risk appetite, không từ RFC mặc định.

## 21. Java: đọc JSON introspection với response-size budget

Ví dụ sau chỉ xử lý **một response body đã được HTTP client nhận**. Mục tiêu là minh họa ba lớp kiểm tra: **giới hạn số byte decoded**, **JSON parser constraints**, **`active` boolean**. Nó **không thay thế AS caller authentication, HTTPS, audience/scope/expiry hay sender-proof validation**.

**Điều kiện:** HTTP client/proxy đã giới hạn encoded body, xử lý Content-Encoding an toàn và truyền một `InputStream` đã giải nén nếu response có nén. Giới hạn decoded bytes ở đây bổ sung, không thay encoded limit.

```java
import java.io.IOException;
import java.io.InputStream;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class BoundedIntrospectionJson {

    // Ví dụ: do AS-RS contract quy định, không phải RFC defaults.
    public static final int MAX_DECODED_BYTES = 16 * 1024;

    private final ObjectMapper mapper;

    public BoundedIntrospectionJson() {
        StreamReadConstraints limits =
            StreamReadConstraints.builder()
                .maxNestingDepth(16)
                .maxStringLength(8192)
                .maxNumberLength(64)
                .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(limits)
            .build();

        this.mapper = new ObjectMapper(factory);

        // Cùng field bảo mật xuất hiện hai lần không được
        // âm thầm chọn first-wins hoặc last-wins.
        mapper.enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);
        mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    public JsonNode parse(InputStream decoded)
            throws IOException {

        // Không readAllBytes unbounded.
        byte[] bytes =
            decoded.readNBytes(MAX_DECODED_BYTES + 1);

        if (bytes.length > MAX_DECODED_BYTES) {
            throw new InvalidIntrospectionPayloadException(
                "response_too_large");
        }

        JsonNode root = mapper.readTree(bytes);

        if (root == null || !root.isObject()) {
            throw new InvalidIntrospectionPayloadException(
                "expected_json_object");
        }

        JsonNode active = root.get("active");

        if (active == null || !active.isBoolean()) {
            throw new InvalidIntrospectionPayloadException(
                "active_not_boolean");
        }

        if (!active.booleanValue()) {
            // AS đã xác minh inactive: caller không được tạo principal.
            return root;
        }

        // Ví dụ contract Orders: scope nếu có phải là String.
        if (root.has("scope") &&
                !root.get("scope").isTextual()) {
            throw new InvalidIntrospectionPayloadException(
                "scope_type_invalid");
        }

        // Orders yêu cầu exp là integer NumericDate seconds.
        JsonNode exp = root.get("exp");
        if (exp == null ||
                !exp.isIntegralNumber() ||
                !exp.canConvertToLong()) {
            throw new InvalidIntrospectionPayloadException(
                "exp_type_invalid");
        }

        // Các policy checks issuer/aud/exp/trust nằm ở bước kế tiếp.
        return root;
    }

    public static final class InvalidIntrospectionPayloadException
            extends RuntimeException {
        public InvalidIntrospectionPayloadException(String safeCode) {
            super(safeCode);
        }
    }
}
```

### 21.1. Giới hạn và điều kiện cần hiểu

- `readNBytes(limit+1)` chỉ materialize tối đa khoảng budget +1 bytes; có thể đợi network đọc đủ cho đến EOF. **Timeout/bounded read phải được HTTP client cấu hình riêng**.
- Jackson `StreamReadConstraints` có ở các phiên bản nhất định; khi dùng version khác, đối chiếu class/builder/behavior và regression test.
- `STRICT_DUPLICATE_DETECTION` giúp tránh ambiguity với duplicate object keys trong parser đang dùng.
- Parser không xác minh chữ ký hay active của AS từ network trust; nó chỉ **hiểu body** đã nhận từ AS.
- `scope` optional theo RFC 7662, `exp` required **trong Orders contract của ví dụ**.
- Code chưa giới hạn tất cả counts (properties/arrays). Cần thêm ứng dụng-specific bounds sau parse hoặc streaming validation đã review.
- Nếu HTTP client tự giải nén, không giải nén lần hai. Nếu caller đưa raw gzip bytes trực tiếp, phải dùng đường decoding/bounds riêng.
- `InputStream` lifecycle thuộc HTTP client; caller phải close/release body và connection kể cả parse fail.
- Không log `bytes`, `root` hay raw token để đo hiệu năng.

### 21.2. Chỉ có `{"active":true}` là không đủ cho Orders

Parser phía trên chỉ xác nhận field `active` và một số type. Pipeline chính còn phải có:
- `iss` từ trusted issuer;
- `aud` chứa `orders-api`;
- `exp` nằm sau now;
- `scope` có required permission;
- token profile/client identity theo contract;
- `cnf`/current request proof nếu sender-constrained.

**Đừng biến một method `parse()` trả JSON thành “token authenticated” nếu các checks này chưa hoàn tất.**

### 21.3. Parser error không phải token inactive verdict

AS HTTP 200 nhưng malformed JSON, duplicate keys hoặc body quá lớn là **protocol/dependency error**, không phải AS verified `active:false`. Hệ thống phải **không tạo principal**. Telemetry dùng `payload_rejected`/`protocol_error` thay vì âm thầm ghi “revoked token”.

## 22. Java: đo payload mà không log raw token hoặc metadata

Ví dụ nội bộ đo các counters/histograms theo low-cardinality dimensions.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Timer;

public final class IntrospectionPayloadMetrics {

    private final DistributionSummary decodedBytes;
    private final DistributionSummary encodedBytes;
    private final Timer parseTime;

    public IntrospectionPayloadMetrics(MeterRegistry registry) {
        this.decodedBytes =
            DistributionSummary.builder(
                "oauth.introspection.response.decoded.bytes")
                .baseUnit("bytes")
                .tag("resource_server", "orders")
                .register(registry);

        this.encodedBytes =
            DistributionSummary.builder(
                "oauth.introspection.response.encoded.bytes")
                .baseUnit("bytes")
                .tag("resource_server", "orders")
                .register(registry);

        this.parseTime =
            Timer.builder("oauth.introspection.parse")
                .tag("resource_server", "orders")
                .register(registry);
    }

    public void decodedSize(int bytes) {
        if (bytes >= 0) decodedBytes.record(bytes);
    }

    public void encodedSize(int bytes) {
        if (bytes >= 0) encodedBytes.record(bytes);
    }

    public <T> T timedParse(java.util.concurrent.Callable<T> action)
            throws Exception {
        // Timer records duration; no body/token in a tag or log.
        return parseTime.recordCallable(action);
    }
}
```

**Lưu ý:** `recordCallable` API/class support cần đối chiếu Micrometer version thực; việc instrumented wrapper gọi parser có thể ném exception và phải đóng HTTP response đúng. Tên exported Prometheus metric có thể được chuẩn hóa khác raw Micrometer meter name; dùng dashboard dựa vào actual backend names. Không coi `byte[].length` decoded là network bytes.

### 22.1. Giữ sample rate nhưng không lấy token ID

Nếu đo 100% parse duration quá tốn overhead ở tải rất cao, có thể giảm sampling hoặc dùng histogram phù hợp; **không** dùng token hash làm sample key được log. Quyết định sampling độc lập với auth result, và vẫn count security rejections chính xác.

### 22.2. Alert payload explosion

Một incident có thể làm `response_decoded_bytes_p99` tăng từ 800 B lên 20 KB do AS bắt đầu thêm `groups`. Thiết lập safe alert theo AS alias/RS/policy version và parser budget; không tự tăng max payload trong production mà không review claim schema và privacy.

### 22.3. Không ghi raw JSON vào trace để đo bytes

Số bytes đủ để phân tích perf; trace span có thể ghi:
`oauth.introspection.body_bytes.decoded=840`, `duration_ms=24`, `status=200`, `outcome=active_verified`. Không ghi body hoặc Authorization header vào OTel attributes.

## 23. JUnit 5: kiểm kích thước, type và duplicate fields

Tests sau cho **parser component** của mục 21, không gọi AS HTTP.

```java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BoundedIntrospectionJsonTest {

    private final BoundedIntrospectionJson parser =
        new BoundedIntrospectionJson();

    private ByteArrayInputStream input(String json) {
        return new ByteArrayInputStream(
            json.getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void inactiveTrueBooleanSemantics() throws Exception {
        var inactive = parser.parse(
            input("{\"active\":false}"));
        assertFalse(inactive.get("active").asBoolean());
    }

    @Test
    void activeWithExpParses() throws Exception {
        var active = parser.parse(input("""
            {
              "active": true,
              "scope": "orders:read",
              "exp": 1893456900
            }
            """));
        assertTrue(active.get("active").asBoolean());
    }

    @Test
    void activeAsStringRejects() {
        assertThrows(
            BoundedIntrospectionJson
                .InvalidIntrospectionPayloadException.class,
            () -> parser.parse(
                input("{\"active\":\"true\"}")));
    }

    @Test
    void duplicateActiveKeyRejects() {
        assertThrows(Exception.class, () ->
            parser.parse(input(
                "{\"active\":false,\"active\":true}")));
    }

    @Test
    void tooLargeDecodedPayloadRejects() {
        String extra = "A".repeat(
            BoundedIntrospectionJson.MAX_DECODED_BYTES);

        String json = "{\"active\":false,\"x\":\""
            + extra + "\"}";

        assertThrows(
            BoundedIntrospectionJson
                .InvalidIntrospectionPayloadException.class,
            () -> parser.parse(input(json)));
    }

    @Test
    void expAsStringRejectsUnderOrdersContract() {
        assertThrows(
            BoundedIntrospectionJson
                .InvalidIntrospectionPayloadException.class,
            () -> parser.parse(input("""
                {"active":true,"exp":"1893456900"}
                """)));
    }

    @Test
    void malformedJsonRejects() {
        assertThrows(Exception.class, () ->
            parser.parse(input("{\"active\": true")));
    }
}
```

### 23.1. Khác biệt lỗi parser và lỗi policy

Test `active:true` có `exp` tương lai chỉ chứng minh parser nhận body đúng type, **không chứng minh** active token được RS chấp nhận. Cần thêm tests issuer/audience/scope/exp relative to clock ở pipeline.

### 23.2. Test giới hạn đúng 16 KiB

Test boundary:
- decoded bytes = max budget → có thể accept nếu toàn bộ body/schema hợp lệ;
- decoded bytes = max + 1 → reject;
- declared Content-Length nhỏ nhưng actual bytes lớn → reject;
- chunked response > max → reject;
- compressed raw bytes nhỏ nhưng decoded bytes > max → reject.

Tạo fixtures với JSON syntactically valid dưới budget, tránh test “giới hạn” thực ra thất bại vì malformed payload.

### 23.3. Test deep nesting

Giới hạn depth phải phát hiện JSON rất sâu; không dùng `StackOverflowError` như expected denial. Tạo nested array/object levels qua code test bounded, verify parser throws controlled exception, không tạo principal, không leak body vào logs.

## 24. HTTP contract test: phân biệt payload, protocol và authentication

Một WireMock-style AS test có thể trả nhiều response forms cho **cùng synthetic token** để kiểm RS behavior. Không dùng production bearer token trong test. Trường hợp cần kiểm:

| Response test AS | Kỳ vọng |
| --- | --- |
| HTTP 200, `{"active":false}` | No principal, small response |
| HTTP 200, valid active small JSON | Principal khi policy đạt |
| HTTP 200, valid active large JSON dưới budget | Có thể parse nhưng đo latency/allocations |
| HTTP 200, body quá budget | Reject protocol/size |
| HTTP 200, malformed JSON | Reject, no principal |
| HTTP 200, duplicate `active` | Reject ambiguity |
| HTTP 200, `active:"true"` | Reject type |
| HTTP 200, active=true wrong audience | RS reject |
| HTTP 200, active=true expired | RS reject |
| HTTP 200, active=true `cnf`, proof thiếu | Reject bound request |
| HTTP 200, Content-Encoding mismatch | Protocol error |
| HTTP 200, gzip bomb | Decoded size bound |
| HTTP 204 No Content | Reject as no active verdict |
| HTTP 401 wrong RS caller auth | Dependency/caller error, no principal |
| HTTP 429 with Retry-After | Rate limited, bounded retry |
| HTTP 503/timeout | Fail closed if no fresh evidence |
| HTTP redirect to untrusted host | No token/caller-secret exfiltration |
| TLS trust/hostname mismatch | No bypass verification |

### 24.1. Verify HTTP request

Test:
- POST đúng path;
- Content-Type form-urlencoded;
- body token encoded correctly (các ký tự `+`/`&`/`%`);
- caller auth theo AS contract;
- không gửi token trong query;
- không auto-follow redirect sang host lạ kèm credentials;
- không log HTTP body/header.

### 24.2. Đừng mock `OpaqueTokenIntrospector` nếu muốn test HTTP bytes

`with(opaqueToken())` trong Spring Security Test tạo synthetic Authentication để test route authorization. Nó có thể **không gọi HTTP AS**, nên không đo payload, client auth hoặc JSON parser thật. Dùng actual Bearer header + AS HTTP stub để test latency/response budgets qua integration.

### 24.3. Test AS schema extensions

AS có thể thêm `jti`, `cnf`, token binding metadata hoặc custom grants. Test:
- fields không biết không được tự map authority;
- fields cần cho sender binding không bị bỏ;
- payload bounded;
- call contract privacy phù hợp;
- version compatibility không fail-open.

## 25. Microbenchmark: tách CPU parse khỏi HTTP latency

Không nên dùng một HTTP integration test như benchmark JSON parser chính xác; network variability che CPU. Chia ba tầng:

| Tầng | Đo | Cần chú ý |
| --- | --- | --- |
| JMH / parser microbenchmark | ns/op, bytes/op, alloc/op | Warmup, JVM, input distributions |
| Local HTTP/AS contract load | p50/p95/p99, pool queue, AS QPS | TLS, connection reuse, CPU |
| Production-like E2E | RS latency, error rates, revoke lag | Cache, regions, autoscaling, network |

### 25.1. JMH minh họa với fixtures tự tạo

```java
// Cần dependencies jmh-core và jmh-generator-annprocess
// tương thích Java/JMH version, cùng class parser ở mục 21.
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(2)
@State(Scope.Thread)
public class IntrospectionParseBench {
    private final BoundedIntrospectionJson parser =
        new BoundedIntrospectionJson();

    private byte[] smallActive;
    private byte[] mediumActive;

    @Setup(Level.Trial)
    public void setup() {
        smallActive = """
            {"active":true,"scope":"orders:read","exp":1893456900}
            """.getBytes(StandardCharsets.UTF_8);

        mediumActive = (
            "{\"active\":true,\"scope\":\"orders:read\","
          + "\"exp\":1893456900,\"synthetic_metadata\":\""
          + "A".repeat(1500) + "\"}"
        ).getBytes(StandardCharsets.UTF_8);
    }

    @Benchmark
    public Object smallPayload() throws Exception {
        return parser.parse(new ByteArrayInputStream(smallActive));
    }

    @Benchmark
    public Object mediumPayload() throws Exception {
        return parser.parse(new ByteArrayInputStream(mediumActive));
    }
}
```

Các fixtures dùng dữ liệu tổng hợp, không có token thật; `synthetic_metadata` chỉ tạo response dài hơn để so parse cost. Đoạn benchmark cần được đưa vào dự án có JMH annotation processor/dependencies và class parser từ mục 21. Khi chạy, JMH tự quản warmup/forks/measurement; không dùng `System.nanoTime()` quanh một invocation duy nhất rồi kết luận.

### 25.2. So sánh apples-to-apples

Thay đổi một yếu tố mỗi lần:
- payload 500 B → 2 KB → 8 KB;
- decoder streaming vs buffered (cùng validation);
- gzip on/off;
- HTTP1.1 pooled vs HTTP2;
- active/inactive ratios;
- cache hits/misses;
- AS endpoint regions;
- JSON library/GC configuration.

Mọi variant phải giữ **cùng security assertions** (issuer/aud/exp/scope/cnf). Không benchmark một “fast mapper” bỏ checks với parser an toàn rồi gọi đó là tối ưu hợp lệ.

### 25.3. Benchmark results cần công bố rõ

```text
JVM / GC / CPU:
AS implementation/version:
TLS HTTP version:
RS/AS regions:
Payload body decoded p50/p99:
Active vs inactive ratio:
Cache hit ratio:
Concurrency:
p50/p95/p99 latency:
Allocated bytes/op:
Parser reject rate:
AS CPU/QPS:
Revocation enforcement lag:
```

Nếu không nêu các điều kiện này, số liệu “20% nhanh hơn” khó tái lập và có thể sai trên production workload.

## 26. Load test: throughput, tail latency và failure under stress

### 26.1. Scenario matrix theo phân phối payload

| Workload | Active ratio | Payload | Mục tiêu |
| --- | --- | --- | --- |
| Baseline read | 90% active | Small | Steady p99 |
| Mixed user/workload | 75% active | Small/medium | Profile correctness |
| Large claims | 95% active | p99 gần max | Parser/allocations |
| Invalid token spray | 1% active | Inactive small | AS QPS/rate control |
| Burst traffic | 80% active | Mixed | Pool queue/stampede |
| Cold cache after rollout | 90% active | Mixed | AS capacity |
| AS response slow | 90% active | Mixed | Deadline/retry |
| AS 429 | N/A | Error | No retry storm |
| AS 503 | N/A | Error | Fail-closed |
| AS malformed/oversized | N/A | Large/bad | Bounded resource use |
| Multi-region AS latency | 80% active | Medium | RTT/caching |
| Revocation storm | Varies | Small | Invalidation/lag |

### 26.2. Đo cả fail-closed under load

Một RS đạt 40k RPS khi AS down nhờ trả fake principal là thất bại bảo mật, không phải thắng performance. Load tests phải assert **không có protected business action** cho token unverified, không chỉ HTTP throughput.

### 26.3. Không load test production AS bằng random tokens tùy tiện

Token spraying quy mô lớn có thể là DoS hoặc ảnh hưởng người dùng. Chạy trong test/staging AS được cấp ngân sách, rate-limit và sự đồng ý vận hành. Token fixtures synthetic, log redaction và cleanup.

### 26.4. Bẫy phối trộn p99

Một environment có 99% cache hits nhanh và 1% misses chậm có overall p99 gần ngưỡng miss; thay ratio hit vài điểm làm số p99 đổi mạnh dù AS chưa thay. Dashboard cần phân tách hit/miss để không đổ lỗi nhầm cho parser.

## 27. Tối ưu mà không làm yếu OAuth security

| Ý tưởng | Lợi ích | Điều kiện bảo mật |
| --- | --- | --- |
| AS response projection per caller | Ít bytes/PII | Không bỏ required claims hoặc `cnf` |
| JSON compact encoding | Ít bytes | Correct parse/validation |
| Connection pooling | Ít TLS handshakes | TLS/peer verification giữ nguyên |
| HTTP/2 | Multiplexing | Bounds, stream deadlines |
| Compression | Ít encoded bytes | Decoded size/CPU/side-channel review |
| Positive caching | Ít AS QPS | Bounded TTL/revoke SLO |
| Single-flight | Ít duplicate concurrent AS calls | Per-token/per-context isolation |
| Local AS replica | Ít RTT | Revocation consistency |
| Parser streaming | Ít peak memory | Full validation, no truncation |
| Minimal principal | Ít heap/PII | Correct authorities/proof metadata |
| Remove unused roles/groups | Ít payload/database lookups | Still checks domain policy |
| Tune pool/timeouts | Ít queuing | No fail-open, bounded retries |
| AS DB index/projection | Ít lookup cost | Lookup/authorization semantics unchanged |

### 27.1. Các “tối ưu” bị cấm

- Bỏ introspection và chấp nhận token chỉ vì String có format hợp lệ.
- Bỏ `active` boolean check.
- Bỏ issuer/audience/expiry/scope để giảm parse CPU.
- Lấy HTTP 200 làm token active verdict.
- Bỏ sender proof của token `cnf`.
- Cache active vô hạn hoặc gia hạn TTL mỗi hit.
- Dùng stale active sau outage vượt freshness policy.
- Gửi token tới AS URL lấy từ client header.
- Log raw token để tìm “hot keys”.
- Parse partial JSON/chỉ tìm substring `active:true`.
- Trả `ROLE_USER` mặc định khi AS timeout.

### 27.2. Định nghĩa thành công

Tối ưu hợp lệ khi cùng bộ security tests PASS, p95/p99/CPU/memory/network/QPS được cải thiện có ý nghĩa và revocation/fail-closed SLO vẫn đáp ứng. Nếu giảm 20% bandwidth nhưng làm số accepted revoked tokens tăng, đó là **regression**.

## 28. Ma trận 80 trường hợp kiểm thử payload introspection

Bảng dưới đây là **test requirements**, không phải tuyên bố đã chạy 80 tests. Với mỗi ID cần gắn layer (parser unit, AS HTTP contract, Spring integration, load, chaos), fixture, limit/policy, expected decision, owner và CI evidence.

| # | Tình huống cần kiểm | Kết quả mong đợi |
| ---: | --- | --- |
| 1 | RFC 7662 POST form chứa `token` | AS nhận đúng token synthetic |
| 2 | Form có `token_type_hint` | AS dùng hint theo contract, không tin hint làm authorization |
| 3 | Bỏ optional `token_type_hint` | AS xử lý theo contract |
| 4 | Token có `+` | Form encode/decode chính xác |
| 5 | Token có `&`, `=`, `%` | Không tách nhầm token thành field mới |
| 6 | Token length đúng maximum | Accept parser nếu format hợp lệ |
| 7 | Token length vượt maximum một byte | Reject trước gọi AS |
| 8 | Empty Bearer token | Reject, không outbound |
| 9 | Authorization header cực dài | Bound/reject ở ingress/RS |
| 10 | Client đưa `token` vào query | Policy reject/không log raw query |
| 11 | AS HTTP 200 `active:true` | Verified candidate |
| 12 | AS HTTP 200 `active:false` | Không tạo principal |
| 13 | AS HTTP 200 thiếu `active` | Reject malformed contract |
| 14 | AS `active:"true"` String | Reject |
| 15 | AS `active:1` Number | Reject |
| 16 | JSON có hai khóa `active` | Reject duplicate ambiguity |
| 17 | JSON có trailing tokens | Reject |
| 18 | JSON top-level là array | Reject |
| 19 | JSON malformed/unterminated | Reject |
| 20 | JSON empty body/HTTP 204 | No active verdict, reject |
| 21 | Active scope String chuẩn | Exact map `SCOPE_*` |
| 22 | Scope thiếu | Không tạo scope mặc định |
| 23 | Scope Array ở wire khác contract | Reject/normalize chỉ khi contract cho |
| 24 | Scope cực dài | Bound scope count/length |
| 25 | Scope chứa near-match `orders:reader` | Không cấp read |
| 26 | Active nhưng wrong issuer | Reject trước authorization |
| 27 | Active nhưng wrong audience | Reject |
| 28 | Active nhưng `exp==now` | Reject |
| 29 | Active nhưng exp quá khứ | Reject |
| 30 | Exp seconds bị hiểu milliseconds | Test detect unit error |
| 31 | `exp` field thiếu, Orders contract bắt buộc | Reject |
| 32 | `exp` overflow/sai kiểu | Reject |
| 33 | Token có `cnf` nhưng proof thiếu | Reject bound profile |
| 34 | DPoP `ath` mismatch | Reject từng request |
| 35 | mTLS client cert mismatch | Reject từng request |
| 36 | AS trả privacy metadata ngoài allowlist | Không copy vào principal/log |
| 37 | AS caller Orders hỏi token Billing | AS/RS caller policy không leak |
| 38 | Large response đúng dưới byte limit | Parse/authorize theo policy, measure |
| 39 | Response decoded đúng max bytes | Pass size check nếu schema đúng |
| 40 | Response decoded max+1 bytes | Reject |
| 41 | Missing Content-Length/chunked oversized | Reject khi stream vượt budget |
| 42 | Content-Length khai nhỏ hơn actual | Không tin header một mình |
| 43 | Gzip encoded nhỏ, decoded vượt limit | Reject decompression bomb |
| 44 | JSON nesting vượt max depth | Controlled reject |
| 45 | JSON string vượt max length | Controlled reject |
| 46 | JSON array hàng nghìn entries | Bound count/size |
| 47 | JSON có UTF-8 multibyte | Đo bytes đúng, không Java length |
| 48 | AS response non-JSON Content-Type | Reject theo contract |
| 49 | AS HTTP redirect host lạ | Không exfiltrate token/secret |
| 50 | TLS hostname mismatch | Reject, không disable verification |
| 51 | AS HTTP 401 sai caller secret | Fail closed, telemetry riêng |
| 52 | AS HTTP 403 caller thiếu quyền | Fail closed/không leak |
| 53 | AS HTTP 429 | Bounded retry, không storm |
| 54 | AS HTTP 503 | Fail closed khi cache miss |
| 55 | AS timeout | Bound total deadline |
| 56 | Connection pool exhausted | Bounded queue wait/deny safely |
| 57 | HTTP/1.1 keep-alive on/off | Đo handshake/p99 có kiểm |
| 58 | HTTP/2 multiplexing | Đo streams, latency và correctness |
| 59 | Gzip on/off | So decoded/encoded bytes, CPU, p99 |
| 60 | JSON streaming/buffered | Security checks tương đương |
| 61 | Payload small/medium/large | JMH parse ns/op + allocation |
| 62 | AS DB lookup chậm | Phân biệt lookup từ parse latency |
| 63 | AS response serialization chậm | Đo AS CPU/serializer time |
| 64 | 90% positive cache hits | AS QPS ~10% protected QPS |
| 65 | Cache miss lần đầu | AS introspection đúng 1 lần |
| 66 | Cached positive trong TTL | Dùng fresh metadata only |
| 67 | Cache vượt `exp` | Reject |
| 68 | L2→L1 sát expiry | Không reset absolute deadline |
| 69 | Token bị revoke khi cache còn fresh | Đo revoke lag theo policy |
| 70 | Cache expired, AS 503 | Fail closed, no stale extension |
| 71 | AS HTTP error không tạo negative inactive giả | Error taxonomy đúng |
| 72 | Same-token concurrency burst | Single-flight bounded per context |
| 73 | Unique random token spraying | Rate/inflight limits bảo vệ AS |
| 74 | Context Orders vs Billing | Không share cached principal/call |
| 75 | Same token String khác issuer | Cache namespace tách |
| 76 | AS replica active stale sau revoke | Measure/guard consistency |
| 77 | Async waiter cancels single-flight | Không corrupt other waiters |
| 78 | Retry exhaustion | Không fake principal/không retry storm |
| 79 | Metrics cardinality và logs | Không raw token/HMAC/sub/jti labels |
| 80 | Rollout giảm payload nhưng bỏ `aud`/`cnf` | Regression test chặn release |

### 28.1. Phân loại các ca bắt buộc

**P0:** 1–20 về protocol/active, 25–35 về scope/trust/proof, 38–50 về bounds/schema/TLS, 51–55 về fail-closed, 67–70 về expiry/AS outage và 80 về breaking security fields.

**P1:** Performance p95/p99, AS caller-scoped projection, cache TTL/invalidation, concurrency/burst, HTTP transport và AS replica lag theo kiến trúc.

**P2:** Deep profiler/JMH/hyper-scale, multi-region chaos và exhaustive fuzzing, tùy risk policy. Với hệ thống thanh toán, những ca P1/P2 liên quan mTLS/revocation có thể phải P0.

### 28.2. Test chứng minh gì?

Một unit `BoundedIntrospectionJson` test PASS chứng minh **parser policy**, không chứng minh AS endpoint bảo vệ caller credentials. Một MockMvc `with(opaqueToken())` test PASS chứng minh synthetic authorization, không đo network introspection. Một k6/Gatling/Locust benchmark đạt 50k RPS chưa chứng minh fail-closed nếu không có negative security assertions.

### 28.3. Không biến bảng test thành “80 test đã chạy”

Tình trạng mỗi hàng phải là `NOT_IMPLEMENTED`, `PASS`, `FAIL` hoặc `NOT_APPLICABLE` (có giải trình); chỉ chuyển PASS khi có execution evidence. Bài Markdown này không chạy load/CI và không thay test reports thực.

## 29. Gherkin: payload nhỏ, validate đúng, fail closed

```gherkin
Feature: Performance và giới hạn payload OAuth introspection

  Scenario: Token active với response nhỏ vẫn đủ quyền
    Given AS test đã phát hành opaque token T cho orders-api
    And AS trả active true, issuer, audience, exp và scope orders:read
    When Orders gọi introspection với T
    Then RS tạo đúng SCOPE_orders:read
    And HTTP response size được đo không chứa token trong metrics
    And request được kiểm object authorization theo policy

  Scenario: Inactive response tối thiểu
    Given AS trả HTTP 200 với JSON {"active":false}
    When RS introspect T
    Then RS không tạo authenticated principal
    And payload được đo theo decoded bytes
    And protected handler không chạy

  Scenario: Token gần giống scope không được nâng quyền
    Given AS trả active true với scope orders:reader
    And issuer, audience, exp hợp lệ
    When Orders xử lý token
    Then không có SCOPE_orders:read
    And phép kiểm GET yêu cầu read bị từ chối

  Scenario: Response quá large decoded budget
    Given AS trả JSON lớn hơn max decoded bytes
    When RS nhận response theo streaming HTTP
    Then RS dừng đọc và reject toàn response
    And RS không parse partial active true để tạo principal
    And metrics ghi response_too_large không chứa raw JSON

  Scenario: Gzip bomb nhỏ trên dây
    Given AS trả compressed body nhỏ nhưng decoded JSON vượt budget
    When RS decompress
    Then giới hạn decoded bytes làm request fail closed
    And RS không exhaust heap

  Scenario: Response trùng active keys
    Given AS trả {"active":false,"active":true}
    When JSON parser strict duplicate detection xử lý
    Then response bị reject với safe error
    And không tạo principal

  Scenario: HTTP form encoding có ký tự đặc biệt
    Given synthetic token chứa ký tự + và & và =
    When RS gọi POST introspection
    Then AS nhận đúng một token field theo form encoding
    And token không xuất hiện trong query hoặc logs

  Scenario: Giảm response projection theo caller
    Given authenticated Orders caller chỉ được xem Orders metadata
    When AS trả active true cho token Orders
    Then response có các fields AS-RS contract cần
    And response không chứa dữ liệu human profile không cần thiết
    And Orders kiểm issuer audience exp scope đầy đủ

  Scenario: Không được bỏ cnf để giảm bytes
    Given AS đã phát token mTLS-bound với cnf x5t S256
    And client current request trình certificate sai
    When Billing xử lý introspection response đã tối ưu
    Then metadata ràng buộc vẫn được giữ
    And request bị từ chối trước protected business action

  Scenario: Connection pool queue timeout
    Given AS client pool đã đầy
    And protected request deadline chỉ còn một khoảng ngắn
    When RS muốn introspect token T
    Then pool wait bị giới hạn
    And RS không cấp principal giả
    And telemetry ghi pool_wait_timeout

  Scenario: Cache active không vượt expiry
    Given AS đã xác minh T active và exp tại thời điểm E
    And RS cache positive evidence theo absolute deadline
    When request đến sau E
    Then RS từ chối token dù Redis chưa evict entry
    And không refresh TTL do cache hit

  Scenario: Revoked token và cache freshness
    Given AS đã commit revoke T tại t1
    And RS có positive cache theo policy
    When RS revalidate sau cache deadline
    Then AS trả active false
    And RS từ chối trong revocation SLO

  Scenario: AS outage và cache miss
    Given AS HTTP 503
    And RS không có fresh cached evidence
    When client dùng opaque token T
    Then RS fail closed
    And HTTP logs/metrics ghi as_unavailable không ghi token T

  Scenario: Single-flight cùng token
    Given nhiều requests đồng thời dùng cùng synthetic token T
    And cache miss và AS healthy
    When RS cần xác minh T
    Then số AS calls được giảm theo single-flight implementation
    And mỗi request vẫn có sender-proof và domain authz riêng

  Scenario: Token spraying khác nhau không đánh lừa cache
    Given kẻ tấn công gửi rất nhiều random opaque tokens
    When RS áp quota và bounded AS in-flight requests
    Then AS QPS không vượt guardrails được cấu hình
    And RS không reuse active verdict của token khác

  Scenario: AS replica stale sau revoke
    Given AS primary đã revoke T
    And regional replica còn active stale
    When RS hỏi replica
    Then test đo re-acceptance/revocation lag so với SLO
    And cache policy không được âm thầm tăng stale allowance

  Scenario: Tối ưu bytes không bỏ issuer audience hoặc scope
    Given phiên bản AS response v2 giảm các fields không cần
    When contract tests chạy với Orders Billing Reports
    Then mỗi RS vẫn kiểm đầy đủ required trust metadata
    And số bytes giảm được đo riêng với security assertions
```

**Các Gherkin scenarios là đặc tả.** Cần step definitions, AS stub/test instance, clock/ticker control, HTTP instrumentation, synthetic tokens, payload generators và assertions để trở thành executable tests.

## 30. Case study: một AS phục vụ Orders, Billing và Reports

**Giả định kiến trúc:**
- AS ở một region trung tâm, RFC 7662 endpoint.
- Orders có audience `orders-api`, read/write scopes.
- Billing có audience `billing-api`, payment scopes và certificate-bound token cho approval.
- Reports có audience `reports-api`, workload `client_credentials` và có thể dùng DPoP.
- Tổng các RS có **20.000 protected requests/s** trong ví dụ.
- Trước tối ưu, response active có trung bình **1.200 decoded bytes**; request body 150 B.
- Cache hit ratio giả định 90% với TTL được risk policy duyệt.

### 30.1. A — Baseline bytes

`Q_AS = 2.000/s`; payload hai chiều trung bình `2.000 × (150+1.200)=2,7 MB/s`, khoảng 233 GB/day body. Network monitoring sẽ cao hơn vì HTTP/TLS/retries; dữ liệu này không phải một phép đo thực tế.

### 30.2. B — AS projection giảm payload

AS loại `username`/human groups và custom claims không cần, giữ `active,iss,aud,exp,scope` cùng identity/binding fields theo profile. Response trung bình giảm còn 500 B, payload body ~1,3 MB/s (2.000 × 650 B). Tiết kiệm ~1,4 MB/s; kiểm parser correctness và per-RS contract trước khi rollout.

### 30.3. C — Orders HTTP/2 và connection pooling

Thay vì tạo TLS connection mới mỗi request, Orders dùng persistent connections với bounded concurrency. Test p99 connect/pool wait, AS limits, TLS peer verification; nếu AS lookup chiếm 30 ms, payload projection không loại bỏ lookup cost.

### 30.4. D — Billing `cnf` không được bỏ

Billing response lớn hơn Orders do sender-binding metadata; đó là **security-essential bytes**. Nếu client cert mismatch, reject mặc dù active. Tối ưu Billing cần tránh human profile dư thừa, **không bỏ `cnf.x5t#S256`** để nhỏ như Orders.

### 30.5. E — Reports workload không cần human profile

Reports có `client_id=reports-worker` và `reports:export`; không cần email/username từ user. AS trả workload profile metadata tối thiểu theo contract; Reports không suy client ID thành human `sub`.

### 30.6. F — Random token spray

Attacker gửi 100.000 unique invalid strings/s. AS responses minimal `active:false` nên average bytes giảm nhưng AS QPS quá tải. Cần RS rate/admission limits, AS caller quota, overload protection; payload nhỏ không giải quyết amplification.

### 30.7. G — Cache TTL và revoke

Nếu positive cache 5 giây mà token bị revoke sau 1 giây, RS có thể accept tối đa tới deadline theo policy; kiểm SLO. Nếu payment policy chỉ cho revocation lag 1 giây, cache 5 giây không phù hợp trừ khi invalidation/consistency mechanism đáp ứng.

### 30.8. H — AS 503

AS unavailable, cache expired: fail closed. Logs `as_unavailable`; không trả fake principal chỉ để benchmark requests/s tăng. Monitor p99 và fail-closed rate nhưng không coi token đã verified inactive.

### 30.9. Chọn tối ưu dựa trên bottleneck

| Phát hiện | Lựa chọn ưu tiên |
| --- | --- |
| AS response JSON rất lớn, có nhiều profile claims | Caller-scoped projection |
| Parser allocation/GC cao | Minimal principal, parser/limits benchmark |
| RTT liên vùng cao | Regional AS option/caching với revoke SLA |
| Pool wait cao | Pool/concurrency/backpressure |
| AS DB lookup p99 cao | AS index/store query, consistency |
| Nhiều same-key requests đồng thời | Single-flight |
| Nhiều unique random token misses | Rate/AS caller quotas |
| AS CPU cao vì compression | Disable/tune compression |
| Revoked token vẫn accept lâu | Giảm TTL/push invalidation/stronger state |
| AS 503 khiến RS 200 cho mọi token | Fix fail-open trước perf tuning |

## 31. Anti-patterns trong tối ưu introspection payload

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Chỉ tối ưu `response.length()` | Bỏ qua RTT/lookup/GC | Measure breakdown |
| Đo Java String chars như UTF-8 bytes | Size sai | Count encoded bytes |
| Dùng `Content-Length` làm hard limit duy nhất | Chunked/compression bypass | Bounded stream decoded bytes |
| Đọc body unbounded rồi mới so max | Heap DoS | Limit trước parse |
| Parse partial JSON `active:true` | Sai verdict/bypass metadata | Validate full body |
| Dùng regex `contains("active":true)` | Ambiguous/malformed JSON | Strict JSON parser |
| Chấp nhận `active:"true"` | Sai RFC type | Boolean required |
| Bỏ `aud` để nhỏ | Cross-resource substitution | Required contract |
| Bỏ `exp` để nhỏ | Accept expired/cache forever | Expiry policy |
| Bỏ `cnf` để nhỏ | Sender-binding downgrade | Preserve proof metadata |
| Copy mọi claims vào principal/Redis | Heap/privacy/correlation | Minimal projection |
| Đưa 10.000 object IDs vào scopes | Payload bùng nổ | Domain authorization |
| AS trả full user profile cho mọi caller | Data oversharing | Caller-scoped response |
| Cache positive vô thời hạn | Revoke không có hiệu lực | TTL/revoke SLO |
| Cache reset TTL tại mọi hit | Endless stale authority | Absolute deadline |
| AS 503 đổi thành `active:true` | Fail-open | Fail closed |
| AS 503 đổi thành `active:false` | Sai taxonomy | Unavailable riêng |
| Không giới hạn retries | Retry storm | Bounded budget/jitter |
| Tăng pool vô hạn | AS overload | Backpressure/bounds |
| HTTP2 luôn nhanh hơn | Sai workload assumptions | Benchmark |
| Gzip luôn tốt hơn | CPU/latency/compression bombs | Measure decoded/encoded |
| Single-flight global theo token String | Context mix | Namespace caller/audience |
| Single-flight proof-verified response | Reuse PoP sai | Proof mỗi request |
| Token random unique được cache chung | Authentication bypass | Exact token/cache keys |
| Redis key = raw token | Credential leak | HMAC key + ACL |
| Log raw body để đo bytes | Rò token/PII | Numeric histograms |
| Lấy cache hit ratio làm SLO duy nhất | Revocation lag ẩn | Security + perf SLO |
| Chỉ xem p50 | p99 queue/GC ẩn | Histograms/p99 |
| Benchmark khi AS mock trả active mọi token | Không kiểm security flow | Realistic contracts |
| JMH benchmark trên một invocation | JIT/noise | Warmup/forks |
| Không test decoded compression bound | Decompression bomb | Limit output |
| AS replica stale nhưng “nhanh” | Reuse revoked grants | Revoke consistency tests |
| Tắt TLS verification vì mất vài ms | MITM/token theft | Keep secure TLS |
| Follow redirect untrusted | Token/caller-secret exfiltration | Trusted endpoint policy |
| Tắt issuer/audience checks để giảm 1 ms | Privilege escalation | Optimize safe components |
| Giảm timeout bằng fail-open | Grant unverified | Safe unavailable |
| Không có per-sink log redaction | Token leaks qua diagnostics | Safe telemetry |

### 31.1. Câu hỏi review một proposal

Một đề xuất “giảm response từ 1,2 KB xuống 400 B” phải trả lời: **Fields nào bị bỏ? RS nào dùng? Security tests nào chứng minh vẫn đúng? Bao nhiêu p99 ms thực sự cải thiện? Độ trễ revoke có đổi không? Có ảnh hưởng caller privacy, binding, SLO hay error-rate không?**

## 32. Quy trình tối ưu performance có kiểm chứng

Một thay đổi payload có thể làm AS/RS nhanh hơn nhưng lại gây parse failures, missing authorities hoặc revocation staleness. Vì vậy nên làm theo một quy trình lặp, có baseline và release gates.

### 32.1. Bước 1 — Chốt contract và security invariants

Viết rõ từng RS cần:
- `active` boolean;
- issuer/caller trust;
- audience exact match;
- expiry/not-before/clock skew;
- scope/entitlements;
- identity theo human/workload profile;
- `cnf` và request proof nếu bound;
- visibility/privacy policy;
- fail-closed semantics;
- TTL/revocation freshness SLO.

Từ đó xác định fields **có thể loại** và fields **không được loại** trước khi tối ưu. Một payload nhỏ mà RS mất thông tin để xác minh không hợp lệ.

### 32.2. Bước 2 — Baseline bằng traffic đại diện

Thu thập trong một giai đoạn đủ dài:
- AS QPS theo RS và active/inactive/error class;
- body encoded/decoded size p50/p95/p99/max;
- RS authn latency p50/p95/p99;
- AS lookup/serialize duration;
- pool wait/connection reuse/TLS handshake;
- parse time/allocations/GC;
- cache hit/miss, cold-start spikes;
- AS caller error 401/403, 429/503/timeout;
- revoke enforcement lag;
- cross-region latency.

Không log raw token để đo; dùng numeric histograms với labels low-cardinality.

### 32.3. Bước 3 — Tìm bottleneck

```mermaid
flowchart TD
    A["Introspection p99 exceeds SLO"] --> B{"Which component dominates?"}
    B -->|"AS lookup"| C["Index/store/claim hydration"]
    B -->|"Pool wait"| D["Bounded pooling/backpressure"]
    B -->|"Network bytes"| E["Projection/compression benchmark"]
    B -->|"RTT"| F["Connection reuse/regional options"]
    B -->|"JSON CPU/GC"| G["Minimal claims/parser/allocation"]
    B -->|"Repeated calls"| H["Safe caching/single-flight"]
    C --> I["Rerun security + latency suite"]
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
```

Không chọn “gzip” khi bottleneck là AS token-store lock; không tăng Redis TTL khi cần revoke ngay.

### 32.4. Bước 4 — Chọn **một** thay đổi đo được

Ví dụ:
- bỏ `username`/`groups` khỏi caller-scoped AS projection;
- giảm custom claims list;
- bật connection keep-alive và pool bounds;
- tune timeout/retry;
- thử HTTP/2 có benchmark;
- giảm JSON allocations;
- positive cache TTL ngắn theo SLO;
- single-flight same key;
- optimize AS DB lookup;
- dùng regional AS khi consistency policy cho phép.

Viết hypothesis, expected p99/bandwidth/CPU savings và regression risks.

### 32.5. Bước 5 — Test correctness, safety và failure paths

Chạy unit/parser tests, AS HTTP contract, Spring real Bearer integration, cache TTL/revoke, PoP proof, AS error taxonomy. Với thay đổi compression/size limits, phải có oversized/decoded bomb/duplicate JSON/invalid types tests.

### 32.6. Bước 6 — Benchmark production-like

Chạy concurrency và active/inactive ratios thực, cache warmed/cold, network/AS regions tương đương production. Đo **before-after** cùng load generator, tránh cùng lúc nâng JVM và đổi AS schema làm attribution không rõ.

### 32.7. Bước 7 — Canary và rollback

Triển khai lên phần nhỏ traffic, giám sát:
- parse reject rates;
- 401/403, AS timeout, 503;
- p95/p99 authn/AS;
- response decoded bytes p99;
- CPU/GC/pool queue;
- cache hit/miss;
- revoke enforcement lag;
- privilege/domain denials.

Rollback phải **khôi phục contract đủ an toàn**, không loại issuer/audience/proof checks để giữ throughput.

### 32.8. Definition of Done

- Security invariants và AS–RS contract tests PASS.
- Không có fail-open khi AS unavailable hoặc malformed payload.
- Decoded response bounds được kiểm đúng.
- Không log raw token/claims/AS caller secrets.
- Có số liệu p50/p95/p99, CPU, bytes, QPS, error rate trước/sau.
- Revocation SLO và sender proof không suy yếu.
- Backward compatibility với các RS đang chạy.
- Có chủ sở hữu, alert, rollback plan và test evidence.

## 33. CI/CD: tách correctness, load và chaos tests

### 33.1. Tier 1 — Fast unit tests (mỗi commit)

- Token input length/form encoding.
- RFC 7662 `active` boolean và JSON schema.
- UTF-8 byte-size, max+1 boundary.
- Duplicate keys/trailing junk/depth/strings.
- Scope exact parsing/allowlist.
- Issuer/audience/expiry/identity fields.
- Bound `cnf` preserved/missing policy.
- Cache TTL formula/absolute deadline.
- Metrics label allowlist.
- Pure AS projection snapshot/schema tests.

Đây là deterministic tests với synthetic fixtures và `Clock.fixed`.

### 33.2. Tier 2 — AS HTTP + Spring integration (pull request)

- AS caller credentials/TLS trust contract.
- POST form-urlencoded, token encoding.
- Active true/false, inactive minimal response.
- AS 401/403/429/503/timeout/protocol error.
- Real `Authorization: Bearer` through security filter.
- JSON decoded/bounds behavior under chunked/compressed responses.
- Cache hit/miss/expired/revalidated token.
- Protected business side effects bằng 0 khi denied.
- Credential redaction ở HTTP client/gateway/RS logs.
- Contract compatibility với AS schema version mới.

### 33.3. Tier 3 — Scheduled perf/chaos/staging

- JMH parser benchmark với đủ warmup/forks.
- AS throughput/lookup/serialize profiling.
- p99 cache miss vs hit riêng.
- HTTP1.1 vs HTTP2 pooled connections.
- Gzip on/off encoded+decoded/CPU p99.
- AS 429/503 và Redis outage, retry/stampede.
- Multi-region RTT và AS replica stale/revocation lag.
- Concurrent same token single-flight và unique token spraying.
- Payload p99/max production-like claims distribution.
- Resource budgeting/heap/GC/CPU stress.
- Ingress/external log redaction.
- Canary rollback behavior.

### 33.4. Không đưa load generator vào production AS tùy tiện

Perf tests high-QPS cần environment dedicated hoặc production canary đã được duyệt với rate budget, safe synthetic tokens và sẵn sàng rollback. Random token spray vào production AS có thể là self-inflicted DoS.

### 33.5. Mẫu kết quả đo, **không phải execution report**

```text
Change: AS projection removes unused profile metadata
Target: Orders RS
Workload: 20k protected RPS; cache hit 90% (synthetic)
Before decoded body p99: 1.2 KB
After decoded body p99: 0.5 KB
Before AS p99: to be measured
After AS p99: to be measured
Parser alloc/op: to be measured
AS caller auth negative tests: NOT_RUN
active false/size/trust/PoP tests: NOT_RUN
Revocation SLO evidence: NOT_RUN

Decision: NOT_READY until real benchmarks + security tests PASS
```

Giữ `NOT_RUN` nếu chưa chạy; không điền con số giả cho p99 hoặc kết luận release chỉ từ giảm bytes.

## 34. Runbook khi introspection chậm hoặc payload đột ngột phình lớn

### 34.1. Triệu chứng

- p99 authn tăng dù Orders RPS không tăng.
- AS QPS đột biến khi RS cache miss.
- JSON decoded body từ vài trăm bytes lên hàng chục KB.
- JVM allocation/GC tăng sau AS schema release.
- HTTP pool pending queue tăng, AS 429/503.
- Nén JSON làm p99 tăng bất ngờ.
- RS từ chối token hợp lệ do `response_too_large` mới bật.
- Một số token bị revoked nhưng vẫn accept ở regional RS.
- DPoP/mTLS-bound token được accept thiếu proof sau optimization.
- AS caller secret rotation gây nhiều HTTP 401.

### 34.2. Quy trình điều tra 12 bước

1. **Triage:** Xác định RS, AS alias, region, policy/schema version, start time và affected routes qua safe request IDs, không lấy raw bearer token.
2. **So p99:** Phân tách cache-hit/cold-miss, connect/pool wait, AS lookup/serialize/network/parser.
3. **Xem decoded bytes:** So p50/p95/p99/max body sizes trước/sau; xác định thêm custom fields/caller projection.
4. **Xem encoded bytes:** Nếu gzip được bật, đo ratio/CPU, đừng đồng nhất Content-Length với parser memory.
5. **AS QPS:** Tìm cache miss storm, token spraying, retry amplification hoặc credential/TTL issue.
6. **AS caller auth:** Phân biệt AS 401 client secret sai, 429 quá tải và `active:false` token inactive.
7. **Parsing:** Kiểm Content-Type, JSON active type, duplicate keys, depth, max decoded size.
8. **Trust:** Xác minh issuer/audience/expiry/scope, `cnf`/sender-proof vẫn được kiểm.
9. **Cache:** Kiểm L1/L2 absolute deadline, policy version, invalidation, AS replica stale.
10. **Profile:** Nếu slow do `groups/tenant entitlements`, xác định fields có thể bỏ và domain lookup cần giữ.
11. **Tái hiện:** Tạo synthetic AS fixtures theo size và chaos scenario, chạy tests/benchmarks ở test environment.
12. **Khắc phục:** Change one variable, canary, đo p99/errors/revoke lag và rollback nếu security/perf regression.

### 34.3. Khi AS quá tải

Có thể giảm tải bằng rate limiting, pooled connections, bounded in-flight, single-flight, projection, DB lookup tuning và positive cache trong freshness SLO. **Không** fail-open, **không** cache active vô hạn, **không** ghi raw token để tự blacklist.

### 34.4. Khi RS reject oversized payload hợp lệ

Không đơn giản tăng `MAX_INTROSPECTION_RESPONSE_BYTES` từ 16 KiB lên 10 MiB và tắt depth limit. Trước tiên:
- kiểm field nào gây tăng;
- kiểm AS rollout/contract;
- xác định legitimate RS needs;
- giảm unused metadata;
- nếu cần nâng budget, sizing theo phân phối thực và threat model;
- thêm boundary/DoS tests;
- chạy staged canary với heap/CPU/p99 monitoring.

### 34.5. Khi revoke lag vượt SLO

Không tăng TTL để AS đỡ tải. Kiểm AS replica consistency, invalidation delivery, L1/L2 deadline, stale-fill races và workload region. Với high-risk operations, cân nhắc fresh introspection/shorter TTL hoặc AS-provided invalidation có guarantee; phải đánh giá AS capacity.

### 34.6. Khi tắt compression

Nếu test cho thấy decompression CPU/allocations lớn hơn lợi ích network, tắt compression cho introspection có thể giảm p99. Vẫn giữ TLS, proper Content-Type, parser limits và caller auth; test encoded/decoded metrics sau thay đổi.

### 34.7. Confidentiality trong runbook

Token/HTTP form/AS credentials không được đưa vào traces, log debug, ticket hoặc CI artifacts. Chỉ dùng `request_id`/AS alias/outcome/byte size. Dùng synthetic token với AS test instance nếu cần raw payload inspection.

## 35. Checklist thiết kế và kiểm thử payload introspection

### RFC 7662 và AS–RS contract

- [ ] `POST` form-urlencoded, `token` parameter bắt buộc, hint optional.
- [ ] RS caller authentication và authorization đúng AS profile.
- [ ] `active` boolean true/false được xử lý chính xác.
- [ ] HTTP 200 `active:false` không tạo principal.
- [ ] Required issuer/audience/expiry/profile fields rõ theo từng RS.
- [ ] Optional RFC fields và application-required fields được phân biệt.
- [ ] Scope exact matching không cấp authority vượt AS grants.
- [ ] `cnf` được giữ và sender proof được verify trên request nếu bound.
- [ ] AS projection bảo vệ caller-specific privacy và backward compatibility.
- [ ] Không gửi raw token/credentials vào URL/logs/metrics.

### Input/response parsing

- [ ] Raw Bearer token input có max bytes hợp lý, reject oversize.
- [ ] Form encoding xử lý `+`/`&`/`=`/`%` đúng.
- [ ] Content-Type/charset/JSON top-level object được kiểm.
- [ ] Response encoded body bytes có bounds.
- [ ] Response decoded body bytes có bounds **trước parse**.
- [ ] Không chỉ tin `Content-Length`.
- [ ] Duplicate JSON keys/trailing tokens bị reject.
- [ ] Max depth/string/array/scope count được áp.
- [ ] Exp NumericDate units/overflow/clock boundary có tests.
- [ ] Không parse partial response khi over limit.
- [ ] Gzip/Content-Encoding mismatch/bomb cases được test.
- [ ] Không log body khi parser lỗi.

### Transport, concurrency và faults

- [ ] Connection pool max/idle/acquire timeout rõ.
- [ ] TLS peer/hostname verification không bị tắt vì perf.
- [ ] HTTP1.1 keep-alive/HTTP2 measured thay vì giả định.
- [ ] Overall authn deadline bao gồm queue/connect/read/parse.
- [ ] Retry budget/backoff/Retry-After không tạo storm.
- [ ] AS 401/403/429/503/timeout phân loại đúng.
- [ ] AS unavailable + cache miss/expired fail closed.
- [ ] Single-flight same key không share across issuer/audience/caller.
- [ ] Unique token spraying bị admission/rate/in-flight limits.
- [ ] Cancellation/exception cleanup connection/future đúng.
- [ ] No token/caller secret exfiltration qua HTTP redirect.

### Cache, revocation và privacy

- [ ] Positive cache TTL bị chặn bởi exp/risk/AS contract.
- [ ] L1/L2 giữ absolute `cacheUntil`.
- [ ] Inactive verdict phân biệt AS transport errors.
- [ ] Cache key context-scoped/HMAC, không log raw token/hash.
- [ ] Không cache `proof_verified` như trạng thái toàn token.
- [ ] Revoke lag đo tại mọi RS region theo SLO.
- [ ] AS replicas/stale-fill races được đánh giá.
- [ ] Principal/cache chỉ giữ metadata cần thiết.
- [ ] Không log `sub`/`jti`/opaque token trong Prometheus labels.
- [ ] User profile/tenant groups không đi vào payload nếu không cần.

### Performance và release

- [ ] AS QPS/cache hit ratio/response bytes baseline có phân tầng.
- [ ] Decoded/encoded/network bytes metrics phân biệt rõ.
- [ ] p50/p95/p99 được đo cho cache-hit và AS-call path.
- [ ] Pool wait/AS lookup/serialize/parse/GC được đo riêng.
- [ ] JMH đúng warmup/forks/fixtures, không đo một invocation.
- [ ] HTTP1.1/HTTP2/compression benchmarks giữ security checks như nhau.
- [ ] Concurrency, cold cache, AS outages và token spraying có tests.
- [ ] 80-case matrix có execution evidence, không dùng Markdown làm kết quả.
- [ ] Staging/canary có SLO alerts, rollback giữ security policy.
- [ ] Change proposal nêu bytes/CPU/p99 savings và security tradeoffs rõ.

## 36. Câu hỏi tự kiểm tra

1. Payload introspection bao gồm những phần HTTP nào?
2. Opaque token khác JWT như thế nào về cách RS xác minh?
3. `token_type_hint` có bắt buộc trong RFC 7662 request không?
4. Vì sao form encoding của token chứa `+`, `&` cần test?
5. HTTP 200 với `active:false` được hiểu thế nào?
6. Trường nào bắt buộc trong RFC 7662 response?
7. Vì sao `scope`/`exp` optional trong RFC nhưng Orders có thể yêu cầu?
8. Vì sao không thể trả mỗi `{"active":true}` cho mọi RS?
9. AS caller-scoped projection cải thiện cả performance và privacy ra sao?
10. Có được bỏ `cnf` khi tối ưu payload token bound không?
11. Vì sao không đưa toàn bộ user profile vào mỗi introspection response?
12. JSON minification khác claim minimization như thế nào?
13. Response body bytes và network bytes khác nhau ở đâu?
14. Vì sao Java `String.length()` không phải UTF-8 bytes?
15. `Content-Length` có giới hạn được decompressed JSON không?
16. Vì sao cần max decoded body size?
17. JSON nesting/deep array có thể gây vấn đề gì?
18. Duplicate `active` keys nên xử lý thế nào?
19. Parser chỉ cần tìm substring `"active":true` có an toàn không?
20. Vì sao không được truncate oversized response?
21. Băng thông body xấp xỉ theo QPS/hit ratio/size như thế nào?
22. Với 20k RPS và cache hit 90%, AS nhận bao nhiêu QPS?
23. Giảm active response 1.200 xuống 500 bytes ở 2k AS QPS tiết kiệm bao nhiêu B/s?
24. Vì sao giảm JSON size không nhất thiết giảm latency p99?
25. AS lookup, RTT và pool queue ảnh hưởng latency khác nhau ra sao?
26. Percentile p99 của cache hits và misses có cộng trung bình được không?
27. Connection pooling giúp ở những lớp nào?
28. HTTP/2 có chắc chắn nhanh hơn HTTP/1.1 không?
29. Các timeout nào cần có trong tổng request deadline?
30. Vì sao retry AS HTTP 401 caller credentials sai là không phù hợp?
31. Khi nào có thể retry AS HTTP 429/503?
32. Gzip có thể làm p99 tệ hơn dù giảm network bytes tại sao?
33. Compression bomb là gì?
34. Streaming parser có loại bỏ nhu cầu giới hạn JSON depth không?
35. Khi AS scope có `orders:reader`, Orders có được cấp `SCOPE_orders:read` không?
36. Minimal principal cần giữ những metadata nào?
37. AS active true sai audience có được dùng ở Orders không?
38. Single-flight giúp được gì khi 100 requests cùng token?
39. Single-flight có giảm AS QPS khi 100 tokens khác nhau không?
40. Vì sao không cache `proof_verified` chung cho mọi DPoP requests?
41. Positive cache TTL phải bị giới hạn bởi những gì?
42. L1 cache nhận L2 entry sát deadline cần làm gì?
43. AS revoke xong RS vẫn accept có những nguyên nhân nào?
44. AS replica stale có thể khiến cache gì sai?
45. HMAC Redis key có thể được log trong metrics không?
46. Metrics nào giúp phân biệt AS lookup chậm và JSON parser chậm?
47. Vì sao không dùng `sub`/token fingerprint làm Prometheus label?
48. JMH parser benchmark khác load test HTTP ra sao?
49. Khi payload đột ngột tăng, cần điều tra theo thứ tự nào?
50. Khi nào có thể tuyên bố một thay đổi payload vừa nhanh hơn vừa an toàn hơn?

## 37. Ghi nhớ

**Introspection payload không phải “một JSON càng nhỏ càng tốt”; đó là hợp đồng bằng chứng giữa AS và RS.** AS phải trả dữ liệu đủ để RS xác minh token active và kiểm issuer/audience/expiry/scope/profile, bao gồm `cnf` khi token có sender constraint. RS phải giới hạn input/response, parse đúng kiểu/bytes, fail closed khi AS không sẵn sàng và không kéo dài stale grants ngoài revocation SLO.

Những bất biến:

- RFC 7662 yêu cầu `active` là **boolean**; HTTP 200 có thể chứa `active:false`.
- `scope`/`aud`/`iss`/`exp` optional theo RFC nhưng có thể required trong contract cụ thể.
- Form token có thể có ký tự cần encode; không log raw bearer hay RS caller secret.
- Phân biệt **encoded bytes**, **decoded bytes**, **wire bytes**, **allocated bytes** và **latency**.
- Parser phải có giới hạn decoded size/depth/type; không tin `Content-Length` hoặc parse partial JSON.
- Giảm claim là ưu tiên nếu không bỏ quyền/trust metadata cần thiết; minify/compression chỉ hữu ích khi bottleneck tương ứng.
- Connection pooling/HTTP2/retry/timeout giúp perf nhưng phải giữ TLS và fail-closed.
- Cache và single-flight giảm AS QPS, nhưng không vượt `exp`/revoke SLO hay share bound proof giữa requests.
- Metrics phải có p95/p99, byte size, pool wait, AS lookup, parse time, cache/AS QPS và revoke lag.
- Hiệu năng tốt chỉ có ý nghĩa khi **cùng security assertions vẫn PASS**.

```text
Client sends opaque token T
       |
       v
RS parses/bounds Bearer header
       |
       +-- fresh verified cache? -> use within absolute deadline
       |
       +-- no fresh evidence -> POST /introspect via trusted AS
                                 caller auth + TLS + bounded HTTP
                                      |
                                      v
                         bounded decoded JSON + strict parse
                                      |
                                      v
                         active:true + valid contract metadata?
                         /                               \\
                      YES                                 NO
                       |                                   |
                  issuer/aud/exp/scope/profile              reject
                  + per-request sender proof                fail closed
                       |
                  route/method/domain authorization
                       |
                  legitimate protected operation
```

**Kết luận:** Muốn tối ưu payload introspection, hãy **giảm dữ liệu thừa, đo đúng nơi tiêu tốn thời gian và chặn payload bất thường**. Không bao giờ đổi một ít CPU, băng thông hoặc p99 lấy một token được chấp nhận khi chưa đủ bằng chứng.

### Tài liệu chuẩn và tham khảo

**OAuth/OIDC và token security:**

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): POST request, `active`, metadata, authorization, privacy và caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, token confidentiality và errors.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, scopes và grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke state và policy.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): `cnf.x5t#S256` và proof verification.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraint, `cnf.jkt`, `ath`, `jti`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat mitigations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP method/status, content representation, caching semantics.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing và flow control.

**Spring/Java, JSON và performance tooling:**

- [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): AS introspection và custom introspector.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): principal, provider, SecurityContext.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics/observability.
- [Jackson Core — StreamReadConstraints](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/StreamReadConstraints.html): JSON parser size/depth bounds.
- [Jackson Databind — ObjectMapper](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectMapper.html): JSON parser/data binding API.
- [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/): `Timer`, `DistributionSummary`, histogram và tags.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): tracing, metrics, HTTP attributes.
- [JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh): JVM benchmark methodology.
- [WireMock Documentation](https://wiremock.org/docs/): AS HTTP stubbing và contract tests.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API authorization/security risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): ngăn token/PII trong logs.

*Các payload, địa chỉ, QPS, 16 KiB, timeout, JWT/opaque token strings, Java code và số liệu ở đây đều là ví dụ. Để triển khai, phải xác minh AS–RS contract, Spring/Jackson/Micrometer/JMH phiên bản thực, kiểm thử với dữ liệu synthetic và đo production-like. Bài STEP 4 chỉ soạn học liệu; test execution và Content QA/refactor chuyên môn thuộc bước xử lý tiếp theo.*
