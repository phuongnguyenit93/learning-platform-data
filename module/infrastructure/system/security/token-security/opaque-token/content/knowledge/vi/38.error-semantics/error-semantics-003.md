# Bearer token bị thiếu: HTTP 401, WWW-Authenticate và ngữ nghĩa lỗi OAuth 2.0

## Mục tiêu học tập

Bài **“Bearer token bị thiếu”** thuộc chương **“Error semantics”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** tập trung vào một tình huống thường gặp: Client gọi **protected API** nhưng **không trình Bearer access token**. Trong hệ thống OAuth 2.0 dùng **opaque access token**, đây là lỗi xuất hiện **trước bước RFC 7662 introspection**, nên không được gộp với token inactive, sai audience, thiếu scope hoặc Authorization Server (AS) gặp sự cố.

Sau bài học, bạn có thể:

- Nhận diện chính xác request **không có credential**, thiếu `Authorization` header, dùng authentication scheme khác, hoặc có header sai cú pháp.
- Giải thích yêu cầu của **RFC 6750** đối với **HTTP 401** và **`WWW-Authenticate: Bearer`** trên protected resource.
- Phân biệt **missing token**, **malformed Bearer request**, **invalid/expired/revoked token**, **insufficient_scope**, **AS introspection unavailable**, và **business authorization denied**.
- Hiểu vì sao trong trường hợp thực sự **không có Bearer token**, Resource Server (RS) thường **không gọi AS introspection**, không tra token cache và không thể biết token đã hết hạn hay bị revoke.
- Cấu hình Spring Security Servlet **`SecurityFilterChain`**, **`BearerTokenAuthenticationFilter`**, **`BearerTokenAuthenticationEntryPoint`** và route authorization đúng trách nhiệm.
- Chẩn đoán token bị bỏ quên ở Client, gateway, reverse proxy, CORS preflight, BFF hoặc service-to-service call.
- Thiết kế phản hồi HTTP có ích cho Client nhưng không rò rỉ secrets, token details hoặc business data.
- Viết unit/integration tests chứng minh **401 đúng Bearer challenge**, không fail-open, không gọi AS khi token thiếu, và không mở nhầm protected route.
- Vận hành logs, metrics và incident runbook cho lỗi thiếu Bearer token an toàn.

> **Ngữ cảnh:** Client gửi Bearer access token tới Resource Server; nếu token là **opaque**, RS thường xác minh qua RFC 7662 introspection. Các URL, credentials và token trong bài chỉ là ví dụ giả. Ngữ nghĩa cụ thể của HTTP response có thể được ứng dụng điều chỉnh ở một số tình huống, nhưng **yêu cầu Bearer challenge của RFC 6750 và ranh giới không cấp quyền khi thiếu credential** phải được tôn trọng. Bài tập trung vào endpoint được thiết kế **Bearer-only**; BFF/cookie sessions và các cơ chế authentication khác là những hợp đồng riêng.

## 1. “Bearer token bị thiếu” chính xác là gì?

Một **Bearer token** theo OAuth 2.0 là credential mà bên sở hữu có thể trình để truy cập tài nguyên, tùy ràng buộc token và profile. Khi một protected endpoint yêu cầu OAuth Bearer access token mà request **không cung cấp** Bearer credential, RS không có đầu vào để xác minh trạng thái token.

### 1.1. Request bình thường

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_GIA_LAP>
Accept: application/json
~~~

RS trích access token từ `Authorization`, thực hiện xác minh thích hợp (introspection với opaque), kiểm tra audience/scope/expiry và quyền order.

### 1.2. Request thiếu Bearer token

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Accept: application/json
~~~

Request trên **không có** `Authorization` header. Nếu `/api/orders/123` là protected resource yêu cầu Bearer token, **không được** cho qua chỉ vì body, session, cookie hoặc Client ID tự khai có vẻ hợp lệ, trừ khi endpoint được thiết kế có **phương thức authentication độc lập khác** và SecurityFilterChain cho phép.

### 1.3. Những điều không thể suy ra

Khi request không có Bearer token, RS **không thể kết luận**:

- Token của user đã expired.
- Token đã bị revoked.
- Token sai signature/issuer/audience.
- User bị disable hoặc thiếu quyền.
- AS trả `active:false`.
- AS down hoặc introspection caller secret sai.

RS chỉ biết **request chưa cung cấp credential cần thiết cho protected endpoint**. Đây là distinction quan trọng cho HTTP error code, UX và log analysis.

### 1.4. Bốn trường hợp thường bị gộp nhầm

| Tình huống | Ví dụ HTTP | Đặc điểm |
|---|---|---|
| **Không có Authorization header** | Không có dòng `Authorization`. | Missing credential thực sự. |
| **Có scheme khác, không có Bearer** | `Authorization: Basic ...`. | Có authentication information nhưng **không phải phương thức Bearer mà route yêu cầu**. |
| **Có Bearer scheme nhưng token rỗng/sai cú pháp** | `Authorization: Bearer` hoặc `Bearer    `. | Credential malformed/incomplete; response cụ thể phụ thuộc parser và RFC semantics. |
| **Có token nhưng token không hợp lệ** | `Authorization: Bearer not-valid-token`. | Đã có một chuỗi token để xác minh, khác missing token. |

Không coi cả bốn trường hợp là `active:false`. Chỉ AS với response introspection tin cậy mới có thể nói về trạng thái token opaque.

## 2. Phạm vi OAuth Bearer và cách Resource Server nhận token

**RFC 6750** mô tả cách Client sử dụng OAuth 2.0 Bearer token để gọi protected resources. Cách phổ biến và được khuyến nghị là đặt token trong **HTTP Authorization request header**:

~~~http
Authorization: Bearer <access_token>
~~~

Trong thực hành, header name `Authorization` và auth scheme `Bearer` được xử lý theo HTTP auth case-insensitivity; **giá trị token opaque phải giữ nguyên byte/ký tự theo transport contract**, không lowercase hay biến đổi.

### 2.1. Bearer scheme không nói token là JWT hay opaque

Client có thể gửi:

~~~text
Authorization: Bearer <OPAQUE_RANDOM_HANDLE>
~~~

hoặc trong một hệ thống khác:

~~~text
Authorization: Bearer <SIGNED_JWT_ACCESS_TOKEN>
~~~

Header scheme là **Bearer** trong cả hai trường hợp. Cách RS xác minh (RFC 7662 introspection hay JWT local validation) phụ thuộc **hợp đồng AS–RS**, không phải việc chuỗi có dấu chấm hay nhìn giống JWT.

### 2.2. Nơi không nên đưa token

Không đặt access token vào:

- URL query string, ví dụ `?access_token=...`, vì nguy cơ browser history, proxy logs, analytics, referrer hoặc monitoring.
- Path, ví dụ `/api/token/<token>/orders`.
- Cookies/session mà endpoint không có chính sách BFF/cookie authentication rõ.
- Custom `X-Access-Token` headers nếu cả Client và RS không có một contract riêng đã được bảo vệ.
- Trường `client_id` hoặc `sub` tự khai; chúng không thay Bearer credential.

RFC 6750 có mô tả cách truyền token bằng form body và URI query trong điều kiện nhất định, nhưng **Authorization header là phương thức nên ưu tiên**. Không tự bật fallback query/body chỉ để “sửa” trường hợp thiếu Bearer header trên API hiện đại; nếu phải hỗ trợ, cần đánh giá nguy cơ và bảo đảm không nhận nhiều phương thức cùng lúc.

### 2.3. Không nhận access token từ nhiều vị trí tùy tiện

Request nguy hiểm:

~~~http
POST /api/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <TOKEN_A>
Content-Type: application/x-www-form-urlencoded

access_token=<TOKEN_B>&action=create
~~~

Nếu proxy và backend chọn token khác nhau, có thể gây authentication confusion. Theo RFC 6750, Client **không được** dùng nhiều phương thức trình token cho một request; RS cần có chính sách parser rõ ràng và từ chối trường hợp mơ hồ.

### 2.4. Không nhầm Client → RS với RS → AS

~~~text
Client -> Resource Server:
    Authorization: Bearer <opaque access token>

Resource Server -> Authorization Server:
    POST RFC 7662 introspection
    Caller authentication: Basic/mTLS/private_key_jwt/... theo AS contract
    Form field: token=<opaque access token>
~~~

Thiếu Bearer trong **Client → RS** không có nghĩa RS caller credentials sai. Hai hop có credential và error semantics khác nhau.

## 3. RFC 6750: HTTP 401 và WWW-Authenticate Bearer challenge

Đây là phần trọng tâm. RFC 6750, mục **3 — The WWW-Authenticate Response Header Field**, yêu cầu khi protected resource request **không chứa authentication credentials** hoặc **không chứa access token cho phép truy cập**, RS phản hồi theo HTTP authentication challenge và phải có **`WWW-Authenticate`**.

### 3.1. Response chuẩn khi hoàn toàn không có Bearer credential

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
~~~

Đây là một **Bearer challenge** tối giản. Một response khác có `realm`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

**`realm` là tham số tùy chọn** để mô tả protection space. Client không nên parse realm như tenant identity hoặc user role; nó chỉ là thông tin của challenge.

### 3.2. Missing token: không tự gắn error=invalid_token

Theo RFC 6750, khi request **thiếu hoàn toàn authentication information**, RS **SHOULD NOT** thêm error code hoặc các thông tin lỗi khác vào Bearer challenge.

Ví dụ nên dùng:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

Không nên mặc định trả:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

cho mọi request **không có Authorization header**. `invalid_token` gợi ý RS đã thấy một token không hợp lệ; trong missing-credential case, RS **chưa hề nhận token**.

### 3.3. Nếu Client thử authentication scheme không được hỗ trợ

Request:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Basic <GIA_LAP>
~~~

Với endpoint chỉ hỗ trợ Bearer, RFC 6750 cũng khuyến nghị **không nêu error code** khi Client dùng phương thức authentication không được hỗ trợ, thay vào đó challenge bằng Bearer. Ví dụ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

Tuy nhiên, nếu Spring Security đồng thời bật HTTP Basic, request Basic có thể được xử lý bởi provider khác. Vì vậy **cấu hình route Bearer-only** quan trọng như chính mã response.

### 3.4. Vai trò của các tham số trong Bearer challenge

| Tham số | Ví dụ | Ý nghĩa |
|---|---|---|
| Scheme | `Bearer` | Chỉ ra phương thức authentication được yêu cầu. |
| `realm` | `realm="orders-api"` | Protection space/nhóm tài nguyên, tùy chọn. |
| `error` | `error="invalid_token"` | Loại Bearer error theo RFC 6750 khi phù hợp. |
| `error_description` | `error_description="The access token expired"` | Gợi ý mô tả; không nên tiết lộ thông tin nhạy cảm. |
| `error_uri` | Link tới tài liệu lỗi | Chỉ dùng URI an toàn, được quản trị. |
| `scope` | `scope="orders:read"` | Có thể chỉ dẫn scope cần thiết ở trường hợp insufficient_scope phù hợp. |

`realm`/error details không phải chỗ ghi Bearer token, user ID, issuer credential hay DB lookup.

### 3.5. Có thể trả JSON body không?

Có thể bổ sung JSON body riêng của ứng dụng:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_required","message":"Bearer access token is required"}
~~~

Đây là **API response contract**, không phải response body được RFC 6750 bắt buộc. Body **không thay thế** `WWW-Authenticate` header. Nếu dùng RFC 9457 Problem Details, vẫn giữ Bearer challenge khi rơi vào trường hợp yêu cầu.

### 3.6. Không hứa 401 cho mọi đường vào

Nếu route **public** hoặc sử dụng session/BFF authentication theo contract riêng, thiếu Bearer không nhất thiết là lỗi. Đánh giá đúng **SecurityFilterChain, endpoint classification và authentication mechanisms** trước khi xác định response. Bài này xét protected endpoint **chỉ chấp nhận OAuth Bearer**.

## 4. So sánh 401, 400, 403 và lỗi dependency

### 4.1. Ma trận ngữ nghĩa cốt lõi

| Tình huống | HTTP status thường phù hợp | Bearer challenge/error |
|---|---|---|
| Không có Bearer và route bắt buộc Bearer | **401 Unauthorized** | `WWW-Authenticate: Bearer`, thông thường **không error code**. |
| Dùng Basic trên Bearer-only route | **401** | Challenge Bearer; thường không error code. |
| Bearer request malformed/đa phương thức/ambiguous | Thường **400 Bad Request** khi áp dụng `invalid_request` của RFC 6750. | `error="invalid_request"` nếu xử lý theo Bearer error contract. |
| Bearer token đã được trình nhưng expired/revoked/invalid | **401** | `error="invalid_token"`. |
| Token active đúng resource nhưng thiếu scope | **403 Forbidden** | `error="insufficient_scope"`; có thể kèm `scope`. |
| Token active đúng scope nhưng object/tenant không được phép | Thường **403** hoặc **404** theo domain/privacy policy. | Không tự gán `insufficient_scope` nếu scope thực ra đủ. |
| AS introspection timeout/5xx, chưa xác minh được token | **Fail closed**; ứng dụng có thể dùng **503** theo contract. | Không giả mạo `invalid_token` hoặc `active:false`. |
| RS rate limit Client request | Thường **429 Too Many Requests** | Không đồng nghĩa thiếu token; xử lý auth và rate limit có thứ tự rõ. |

Các giá trị là **hướng triển khai cho từng lớp lỗi**, không bảo đảm mọi Spring Security version tự xuất chính xác status/body nếu chưa cấu hình và kiểm thử. RFC 6750 quy định trực tiếp những Bearer errors; còn response lỗi dependency/business là ứng dụng thiết kế trong những ranh giới phù hợp.

### 4.2. Missing token so với invalid_token

**Missing token:**

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

**Token đã được gửi nhưng AS xác nhận inactive:**

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <TOKEN_DA_THU_HOI_GIA_LAP>
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

Client có thể thử quy trình lấy/refresh token đối với invalid token theo grant policy. Với **missing token**, Client nên điều tra vì sao credential không được gắn vào request trước khi thực hiện refresh vô hạn.

### 4.3. Missing token so với insufficient_scope

Token đã được xác minh active:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-42"
}
~~~

Request cần `orders:cancel`; RS có thể trả:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
~~~

Scope challenge là một gợi ý phù hợp, nhưng **không công bố scopes/permissions nhạy cảm nếu API policy không cho phép**. Không trả insufficient_scope khi **không có token nào** để kiểm tra.

### 4.4. Missing token so với invalid_request

Request có hai phương thức trình token hoặc Bearer syntax bất hợp lệ:

~~~http
GET /api/orders/123?access_token=<TOKEN_B> HTTP/1.1
Authorization: Bearer <TOKEN_A>
~~~

RFC 6750 cho phép `invalid_request` khi request dùng nhiều phương thức trình access token hoặc malformed. Status thông thường là **400**, không phải 401 missing credential. Một số Bearer parsers có thể từ chối query method từ đầu; chính xác status phụ thuộc resolver và error mapping — test hành vi thực.

### 4.5. Không gộp mọi 403 thành thiếu scope

Nếu token có đúng scope nhưng user không sở hữu order, lỗi thuộc **domain authorization** (thường 403 hoặc 404 để tránh tiết lộ object). Gán `insufficient_scope` có thể khiến Client xin scope cao hơn một cách vô ích.

### 4.6. AS HTTP 401 khác RS HTTP 401

**RS→AS introspection HTTP 401** có thể do RS caller secret sai; đây là lỗi xác thực giữa hai servers. **Client→RS HTTP 401 missing Bearer** xảy ra **trước khi RS gọi AS**. Không lấy AS caller error làm thông điệp “Client không gửi token”.

## 5. Vì sao token thiếu thì không introspection?

### 5.1. Luồng bình thường với opaque token

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server

    C->>RS: GET /api/orders/123 + Bearer O
    RS->>RS: Extract nonempty Bearer token O
    RS->>AS: POST /introspect token=O
    AS-->>RS: HTTP 200, active=true, aud/scope/exp
    RS->>RS: Audience, scope and object authorization
    RS-->>C: Protected response
~~~

### 5.2. Luồng thiếu token

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Orders Database

    C->>RS: GET /api/orders/123 (no Authorization)
    RS->>RS: Bearer resolver finds no token
    RS->>RS: Protected endpoint requires authentication
    RS-->>C: 401 + WWW-Authenticate: Bearer
    Note over AS: No introspection request
    Note over DB: No protected data lookup
~~~

**Không thể introspect một token chưa được gửi.** Nếu hệ thống vẫn gọi AS trong trường hợp missing token, hãy xem có code tự chèn chuỗi rỗng, token giả hoặc thực hiện một call sức khỏe không cần thiết.

### 5.3. Sự cố AS không đổi missing-token semantics

Ngay cả khi AS đang down, request **không có token** vẫn không cần gọi AS. Một protected Bearer-only route thông thường vẫn có thể trả 401 Bearer challenge **ngay tại RS**.

Không đổi missing token thành **503 AS unavailable** chỉ vì dashboard đang báo AS down. Ngược lại, khi token **đã được gửi** nhưng AS timeout, đây là **unverifiable dependency**, không phải missing token.

### 5.4. Cache không giúp khi không có token

Introspection cache keyed theo token (thường HMAC của raw token cùng issuer/caller context) không có key hợp lệ khi thiếu token. Không được dùng:

- “Token gần nhất” đã thấy trên cùng TCP connection.
- Principal của request trước trong Servlet thread.
- User session cũ trên Bearer-only API nếu session không nằm trong auth contract.
- Cached `Authentication` của tenant khác.
- Default service principal chỉ vì request xuất phát từ internal network.

Đây đều có thể là **authentication bypass** hoặc **cross-request/tenant leakage**.

### 5.5. Security boundary theo tầng

Một request missing token được xử lý trước token store, authorization domain và database. Đường xử lý lý tưởng không làm lộ order tồn tại hay không; giảm token-oracle và object-enumeration risks.

## 6. Decision tree: phân loại Bearer credential trước khi gọi AS

~~~mermaid
flowchart TD
    A["HTTP request tới endpoint"] --> B{"Endpoint có thật sự yêu cầu Bearer?"}
    B -->|"Public / policy khác"| C["Theo route authentication contract"]
    B -->|"Bearer-only"| D{"Authorization Bearer credential có hiện diện?"}
    D -->|"Không header / scheme khác"| E["401 WWW-Authenticate: Bearer (không error code)"]
    D -->|"Có nhưng malformed/ambiguous"| F["Reject theo Bearer parser contract; có thể 400 invalid_request"]
    D -->|"Có token syntactically accepted"| G["Validate theo AS–RS contract"]
    G -->|"AS active=false / token invalid"| H["401 error=invalid_token"]
    G -->|"AS không thể xác minh"| I["Fail closed; dependency error theo contract"]
    G -->|"Active + đúng issuer/audience/time"| J{"Scope có đủ?"}
    J -->|"Không"| K["403 error=insufficient_scope"]
    J -->|"Có"| L{"Tenant/object permission có đủ?"}
    L -->|"Không"| M["403/404 domain denial"]
    L -->|"Có"| N["Business API response"]
~~~

### 6.1. Các điểm không được nhảy cóc

- Không từ missing header nhảy sang gọi AS với token rỗng.
- Không từ missing header nhảy sang `active:false`.
- Không từ token invalid nhảy sang `insufficient_scope` khi token chưa được xác thực.
- Không từ `active:true` nhảy thẳng tới business logic bỏ audience/scope/object policy.
- Không từ AS timeout nhảy sang principal đã cache quá hạn hoặc `permitAll`.

### 6.2. Một nguyên tắc về status precedence

Không tồn tại một thứ tự HTTP status áp dụng cho **mọi** framework/proxy/route (ví dụ rate limiting có thể chạy trước authentication). Tuy nhiên, với protected Bearer-only endpoint, việc kiểm tra authentication phải **ngăn lộ dữ liệu và thực thi nghiệp vụ** trước khi có credential đúng; response cuối phải nhất quán và không làm rò secret.


## 7. Những biến thể “Bearer token bị thiếu” trong HTTP thực tế

### 7.1. Không có Authorization header

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Accept: application/json
~~~

Nếu endpoint yêu cầu Bearer, response thường là **401 + Bearer challenge**. Không thực hiện introspection.

### 7.2. Header có nhưng giá trị rỗng

~~~http
GET /api/orders/123 HTTP/1.1
Authorization:
~~~

Có một header nhưng không có credentials hữu ích. Proxy/container có thể loại bỏ nó hoặc giữ chuỗi rỗng; ứng dụng nên **không coi là token hợp lệ**. Response chính xác đối với empty/malformed header do parser quyết định, cần kiểm thử trên HTTP stack thực tế.

### 7.3. Chỉ có từ Bearer

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer
~~~

Header chứa scheme nhưng không có access token. Tùy parser, đây có thể được phân loại **malformed Bearer request** thay vì hoàn toàn thiếu header. Không gửi chuỗi `"Bearer"` đến AS làm token, không tạo principal.

### 7.4. Chuỗi “undefined” hoặc “null” từ frontend

~~~http
Authorization: Bearer undefined
~~~

~~~http
Authorization: Bearer null
~~~

Đây **không còn là missing header**: RS đã nhận chuỗi token literal `undefined` hoặc `null`. Vì vậy RS có thể thực hiện validation/introspection và nhận inactive; lỗi cuối có thể là **invalid_token**. Nguyên nhân gốc vẫn là Client build header khi biến token chưa có giá trị.

Client cần guard trước khi gửi, không lấy response 401 làm bằng chứng AS bị lỗi.

### 7.5. Sai scheme

~~~http
Authorization: Basic <BASIC_CREDENTIAL>
~~~

~~~http
Authorization: Token <TOKEN_VALUE>
~~~

Endpoint Bearer-only không được âm thầm nhận credential thuộc scheme khác. Nếu ứng dụng có Basic provider riêng, hãy **kiểm tra matcher/chain order** để Basic không vô tình thỏa `authenticated()` trên Bearer API.

### 7.6. Nhiều Authorization headers

~~~http
Authorization: Bearer <TOKEN_A>
Authorization: Bearer <TOKEN_B>
~~~

Một số HTTP proxy/framework có thể gộp/chọn header đầu hoặc cuối. **Reject ambiguity** thay vì để gateway validate A còn backend validate B. Đây là rủi ro HTTP parser differential và bypass, không chỉ lỗi UX.

### 7.7. Header chứa nhiều Bearer tokens hoặc dấu phẩy

~~~http
Authorization: Bearer <TOKEN_A>, Bearer <TOKEN_B>
~~~

Bearer authorization không được diễn giải thành danh sách tokens. Không tách chuỗi theo dấu phẩy và chọn phần tử đầu “cho tiện”.

### 7.8. Khoảng trắng, line folding và ký tự không hợp lệ

Các trường hợp phải fuzz test:

- `Authorization: bearer <token>` (auth scheme có thể không phân biệt hoa thường).
- `Authorization: Bearer    <token>` (nhiều space; parser có thể reject).
- `Authorization: Bearer\t<token>` (tab, tùy parser).
- Token có newline/CRLF/control characters → **reject**, chống header injection.
- Header vượt kích thước HTTP stack cho phép → reject bounded, không phân bổ vô hạn.
- Khoảng trắng ở đầu/cuối token → không tự biến đổi raw token khiến token khác.
- Nhiều header names khác case khác nhau → phải tuân HTTP semantics và chống duplicate ambiguity.

**Không tự viết parser bằng `startsWith("Bearer ")` + `substring` rồi bỏ qua các cases trên** nếu framework đã có resolver được kiểm thử.

### 7.9. Credential nằm trong request body hoặc query

~~~http
POST /api/orders?access_token=<TOKEN_Q> HTTP/1.1
Content-Type: application/json

{"orderId":"123"}
~~~

Nếu RS được thiết kế **chỉ nhận Authorization Bearer**, request trên vẫn được xem là **không có Bearer credential hợp lệ theo contract**. Đừng âm thầm bật query-token support để giảm lỗi 401; nếu có yêu cầu tương thích đặc biệt, cần RFC 6750 constraints, egress/log safeguards, no multi-method ambiguity và tests.

### 7.10. Token bị cắt ở ingress

Một số reverse proxies giới hạn header size; quá giới hạn có thể dẫn đến 400/431 hoặc upstream request bị biến đổi. Nếu Client đã gửi Authorization nhưng backend nhìn thấy thiếu, phải kiểm tra **upstream capture metadata đã redact**, chứ không log toàn bộ header/token để debug.

## 8. Spring Security Servlet: đường đi của missing Bearer token

Spring Security OAuth2 Resource Server có một luồng xử lý hữu ích cho trường hợp này.

### 8.1. Các thành phần

| Thành phần | Trách nhiệm |
|---|---|
| `BearerTokenAuthenticationFilter` | Lấy Bearer token từ HTTP request bằng resolver; khi có token, chuyển sang authentication manager. |
| `BearerTokenResolver` | Quy tắc nhận token từ header (hoặc nguồn khác nếu được cấu hình). |
| `DefaultBearerTokenResolver` | Resolver mặc định với parsing/checks do Spring Security cung cấp. |
| `AuthenticationManager`/Provider | Xử lý token được trình theo mode Resource Server. |
| `OpaqueTokenIntrospector` | Với opaque mode, xác minh access token qua AS/metadata. |
| `AuthorizationFilter` | Quyết định authenticated/route authorities theo cấu hình. |
| `ExceptionTranslationFilter` | Chuyển một số authentication/authorization exceptions sang entry point/handler. |
| `BearerTokenAuthenticationEntryPoint` | Tạo Bearer challenge cho trường hợp cần authentication. |
| `BearerTokenAccessDeniedHandler` | Xử lý một số trường hợp denied sau authentication, chẳng hạn thiếu scope. |

Tên/lớp trên thuộc Spring Security Servlet stack; chi tiết thứ tự/filter invocation và exception handling phụ thuộc version/configuration. Không mặc định một custom exception bất kỳ đều được entry point tự xử lý.

### 8.2. Khi header hoàn toàn không có

Một luồng khái niệm:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant A as AuthorizationFilter
    participant E as Exception Translation / Entry Point
    participant AS as Authorization Server
    participant API as Orders Controller

    C->>F: GET /api/orders/123 (no Authorization)
    F->>F: Resolver returns no token
    F->>A: Continue chain without Bearer authentication
    A->>A: Protected route requires authority/authentication
    A->>E: Authentication required / anonymous denied
    E-->>C: 401 WWW-Authenticate: Bearer
    Note over AS: No RFC 7662 introspection call
    Note over API: Controller not executed
~~~

**Điểm dễ nhầm:** Filter không nhất thiết trả 401 ngay tại thời điểm resolver trả null. Nó có thể cho chain tiếp tục; **route authorization** mới xác định endpoint có cần authentication và entry point phản hồi khi thiếu.

### 8.3. Khi token được trình

Với `Authorization: Bearer <token>`, resolver tạo raw token credential; opaque authentication provider gọi introspector. AS response `active:true/false`, metadata, scope/audience/expiry được xử lý sau đó. Đây là **đường khác** với missing token.

### 8.4. Nếu endpoint public

Khi `/health` được cấu hình `permitAll()`, không có Bearer token là bình thường, request có thể tới controller mà không introspection. Một response 200 public health không chứng minh protected API cũng đang open.

### 8.5. Đừng biến thiếu token thành anonymous principal có quyền

Spring Security có thể có `AnonymousAuthenticationToken` để biểu diễn request chưa xác thực. “Anonymous” **không** tương đương một user đã qua OAuth. Nếu route dùng `permitAll` hoặc một custom rule sai, anonymous có thể vào API.

Đối với protected route, dùng `hasAuthority(...)`/`authenticated()` phù hợp và domain policy; không dùng `isAuthenticated()` tùy tiện trên một principal giả do application tự tạo khi thiếu token.

## 9. Cấu hình Spring Boot Resource Server opaque token đúng ranh giới

### 9.1. Dependency và properties

Trong ứng dụng Spring Boot Servlet, starter thường dùng:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Ví dụ YAML:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

RS caller secret là **credential của RS với AS**; không dùng làm access token cho Client và không hardcode trong source. AS introspection URI **không** phải token endpoint hoặc issuer root.

### 9.2. SecurityFilterChain minh họa cho Bearer-only API

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> {}));

        return http.build();
    }
}
~~~

Đây là đoạn **minh họa API Servlet dùng Spring Security DSL**, cần biên dịch/test theo Spring Boot/Security version. Một cách DSL khác là `.opaqueToken(Customizer.withDefaults())`. Không tự dùng Bearer starter mặc định mà không kiểm tra filter chain.

**CSRF cảnh báo:** `csrf.disable()` chỉ phù hợp với API thực sự stateless, **không** dùng cookie/session authentication do browser tự gửi. BFF hoặc hybrid app cần CSRF policy riêng.

### 9.3. Vì sao disable Basic và formLogin ở Bearer-only API?

Nếu cùng chain bật Basic/formLogin, người dùng có thể được authenticate theo mechanism khác, làm request **không có Bearer token** vẫn qua rule `authenticated()`. Đó không hẳn lỗi nếu sản phẩm cố ý hỗ trợ nhiều authentication mechanisms, nhưng **vi phạm hợp đồng “chỉ nhận Bearer”** nếu route được thiết kế như vậy.

Do đó:

- Bật riêng Bearer authentication cho API routes.
- Tắt authentication mechanisms khác **khi API không cho phép chúng**.
- Không mở `anyRequest().authenticated()` nếu route mới cần scope riêng.
- Dùng `anyRequest().denyAll()` khi thiếu policy.
- Test HTTP Basic/cookie/session có thể bypass route hay không.

### 9.4. Entry point mặc định và custom

Một Resource Server được cấu hình phù hợp thường dùng Bearer entry point cho request thiếu token, tạo `WWW-Authenticate: Bearer`. Nếu ứng dụng tạo `AuthenticationEntryPoint` riêng để trả JSON nhưng **quên Bearer challenge**, đó là regression đối với HTTP Bearer contract.

Một phương án kết hợp ở entry point:

~~~text
response.status = 401
response.header["WWW-Authenticate"] = "Bearer realm=\"orders-api\""
response.header["Cache-Control"] = "no-store"
response.body = safeJson({
    error: "authentication_required"
})
~~~

Mã giả chỉ mô tả response; khi triển khai phải bảo vệ header encoding, JSON escaping, không ghi raw tokens, và tôn trọng RFC 6750 khi error details có mặt.

### 9.5. Không ép `error="invalid_token"` cho missing token

Một số ứng dụng dùng chung error handler cho mọi authentication failure:

~~~java
// ANTIPATTERN: tạo thông báo sai ngữ nghĩa cho request hoàn toàn không có token.
response.setHeader(
    "WWW-Authenticate",
    "Bearer error=\"invalid_token\"");
~~~

Nếu thiếu Authorization header, hãy dùng challenge không error code. Khi token thật sự invalid, entry point có thể thêm `invalid_token` theo RFC 6750.

### 9.6. Chọn đúng SecurityFilterChain

Nhiều ứng dụng có:

- `/api/**`: Bearer opaque access token.
- `/ui/**`: user session/cookie.
- `/admin/**`: admin-specific controls.
- `/actuator/health`: public health.

Nếu một high-priority chain match `/**` trước chain API, request có thể đi qua session/Basic policy mà không Bearer challenge. Cần test matchers/order và tránh việc chain “mặc định” vô tình mở protected API.

### 9.7. Resolver cấu hình để chỉ chấp nhận header

Ý tưởng dùng `DefaultBearerTokenResolver`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver =
        new DefaultBearerTokenResolver();

    // Giữ chính sách nhận token ở Authorization header.
    resolver.setAllowUriQueryParameter(false);
    resolver.setAllowFormEncodedBodyParameter(false);

    return resolver;
}
~~~

Một bean resolver chỉ được dùng khi được wire vào Resource Server config theo version; không nên **giả định bean tự động có hiệu lực trong mọi cấu hình**. Nếu cần, gắn qua DSL của `oauth2ResourceServer(...).bearerTokenResolver(...)` và integration-test. Không tự thêm custom header/query fallback vì Client gửi thiếu Authorization.

## 10. Client responsibility: gửi credential một cách có chủ đích

### 10.1. Ví dụ curl đúng

~~~bash
curl --request GET \
  --url https://orders.example.test/api/orders/123 \
  --header "Authorization: Bearer <OPAQUE_TOKEN_GIA_LAP>" \
  --header "Accept: application/json"
~~~

Token phải là access token được AS cấp cho **orders-api** với scope phù hợp. Token lấy từ login page, browser cookie, refresh token hoặc Client secret **không tự thay** access token.

### 10.2. Ví dụ curl thiếu token

~~~bash
curl --include \
  --url https://orders.example.test/api/orders/123
~~~

Kỳ vọng Bearer-only protected API:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
~~~

Không cần AS hoạt động mới có thể trả lời case này nếu request thực sự không có token.

### 10.3. JavaScript fetch — không dựng `Bearer undefined`

~~~javascript
async function loadOrder(accessToken, orderId) {
  if (typeof accessToken !== "string" || accessToken.length === 0) {
    // Không gửi Bearer undefined/null hay chuỗi rỗng.
    // UI/auth flow quyết định cách lấy token hợp lệ.
    throw new Error("Access token is unavailable");
  }

  const response = await fetch("/api/orders/" + encodeURIComponent(orderId), {
    method: "GET",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Accept": "application/json"
    },
    cache: "no-store"
  });

  if (response.status === 401) {
    // Phân loại challenge và bối cảnh Client, không refresh vô hạn.
    throw new Error("Protected resource requires valid authentication");
  }
  if (!response.ok) {
    throw new Error("API request failed with HTTP " + response.status);
  }
  return response.json();
}
~~~

Đây là ví dụ **Client logic**, không thay security framework, token storage policy hay OAuth flow. Đừng in `accessToken` trong error logs, analytics, crash reports.

### 10.4. Token acquisition và race condition

Một Client có thể gọi API ngay khi ứng dụng khởi động, **trước khi token acquisition/refresh promise hoàn tất**. Request đầu thiếu Authorization; request sau có token.

Thay vì phát request trước rồi dựa vào retry 401:

1. Xác định route có cần access token.
2. Hoàn thành OAuth flow hoặc chờ token store readiness theo policy.
3. Kiểm tra token thuộc đúng issuer/resource/scope.
4. Gắn credential **một lần** vào header.
5. Gửi request; xử lý status/challenge theo context.
6. Không lưu token trong URL hoặc không an toàn ở global browser state.

### 10.5. Không dùng refresh token làm Bearer

Nếu access token chưa có nhưng Client có refresh token, Client có thể dùng **refresh grant với AS** nếu được cấp và đúng loại Client. Nó không được gửi refresh token tới Resource Server dưới dạng `Authorization: Bearer ...`. Refresh token có trust boundary và lifecycle riêng.

### 10.6. Không retry vô hạn khi lỗi 401

- Missing token từ Client code: sửa việc không gắn Authorization header.
- Invalid token: có thể xin/refresh token theo OAuth grant policy, có attempt budget.
- Insufficient scope: cần quyền/grant khác, không refresh token với cùng scope vô hạn.
- AS unavailable khi introspection: có thể có dependency error, không relogin storm.
- Business forbidden: không coi là hết hạn token.

Bộ SDK nên nhận diện **response status + WWW-Authenticate**; phần body JSON chỉ là thông tin bổ sung theo API contract.

## 11. Browser CORS preflight: thiếu Authorization là bình thường

Một browser cross-origin `fetch` có `Authorization` header thường thực hiện **CORS preflight** trước actual request.

### 11.1. Preflight không phải actual protected API request

Preflight minh họa:

~~~http
OPTIONS /api/orders/123 HTTP/1.1
Host: orders.example.test
Origin: https://shop.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

Preflight thường **không mang Bearer token**. Nó hỏi server liệu browser có được gửi request thực tế với header Authorization hay không.

Nếu API trả 401 cho preflight do thiếu Bearer, browser có thể chặn request thực tế trước khi token được gửi. Điều này khiến developer tưởng Bearer token “bị mất”, trong khi **actual request chưa xảy ra**.

### 11.2. CORS policy đúng ranh giới

Một CORS preflight được cho phép có thể nhận:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 300
Vary: Origin
~~~

Các giá trị origin, methods và max-age chỉ minh họa; production phải tuân **CORS allowlist/credential policy** và browser specification. Không phản chiếu mọi Origin một cách vô điều kiện khi có credentials/cookie; không công bố sensitive headers nếu không cần.

### 11.3. Spring Security CORS integration

Cấu hình API có thể dùng `http.cors(Customizer.withDefaults())` và một `CorsConfigurationSource` được đăng ký đúng để CORS được xử lý trước authentication khi thích hợp.

**Không coi `OPTIONS /** permitAll` là cách chữa duy nhất**: cần bảo đảm request là **CORS preflight hợp lệ** từ origin được phép, và actual GET/POST **vẫn yêu cầu Bearer**. Không mở toàn bộ API methods hoặc tắt security filter chain chỉ để vượt preflight.

### 11.4. Browser không cho JavaScript đọc WWW-Authenticate?

Browser có thể nhận 401, nhưng JavaScript cross-origin muốn đọc header `WWW-Authenticate` cần server expose header theo CORS:

~~~http
Access-Control-Expose-Headers: WWW-Authenticate
~~~

Việc expose phải được xem xét trong CORS policy. Nếu không expose, frontend có thể thấy HTTP 401 nhưng không đọc được challenge header, làm xử lý lỗi kém chính xác. **Đừng cố nhúng raw token vào body/url để “lách CORS”.**

### 11.5. DevTools diagnosis

Khi frontend báo thiếu token:

1. Kiểm tra request đang xem là **OPTIONS preflight** hay actual GET/POST.
2. Kiểm tra actual request có `Authorization: Bearer ...` không, **không chụp/paste token giá trị thật**.
3. So Origin, allow headers, redirect và request mode.
4. Kiểm tra reverse proxy có strip Authorization không.
5. Test protected request trực tiếp bằng test token giả hoặc staging token quyền tối thiểu.
6. Không sửa CORS bằng `permitAll` cho actual business endpoints.


## 12. Reverse proxy và API Gateway: token được gửi nhưng backend nhìn thấy thiếu

Trong một kiến trúc nhiều lớp, **Client gửi Authorization** không bảo đảm header tới được Resource Server. Header có thể bị loại bỏ, rewrite, ẩn bởi authentication proxy, ingress controller, CDN hoặc một service mesh filter.

### 12.1. Luồng có gateway

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant RS as orders-api
    participant AS as Authorization Server

    C->>G: GET /api/orders/123 + Authorization: Bearer O
    G->>G: Route /api/orders/* to orders-api
    Note over G: Lỗi: header Authorization bị strip
    G->>RS: GET /api/orders/123 (no Authorization)
    RS->>RS: Resolver sees no Bearer token
    RS-->>G: 401 WWW-Authenticate: Bearer
    G-->>C: 401 (challenge phải được giữ)
    Note over AS: No introspection by RS
~~~

**Nguyên nhân nằm ở đường truyền credential**, không phải AS revoke token hay Client không login.

### 12.2. Kiểm tra header forwarding mà không tiết lộ token

Tránh ghi:

~~~text
Authorization: Bearer <TOKEN_GIA_TRI_THAT>
~~~

Thay vào đó, đặt diagnostics có kiểm soát:

~~~json
{
  "event": "resource_server_authentication_required",
  "route": "GET /api/orders/{id}",
  "scheme_seen": "none",
  "authorization_header_present": false,
  "ingress_header_forwarding": "unknown",
  "introspection_attempted": false,
  "correlation_id": "trace-test-123"
}
~~~

Lưu ý ngay cả `authorization_header_present` hoặc `scheme_seen` có thể nhạy cảm ở một số môi trường; giới hạn telemetry/retention theo chính sách. **Không log nguyên header, token prefix, token hash dễ liên kết người dùng, URL có token hoặc full principal.**

### 12.3. Proxy phải giữ response challenge

Một gateway có thể tự bắt upstream 401 và trả HTML login page/JSON nhưng làm mất:

~~~http
WWW-Authenticate: Bearer
~~~

Client sẽ không phân biệt protected resource challenge theo RFC 6750. Gateway nên giữ hoặc dựng lại Bearer challenge **theo API contract** khi trả 401 từ protected OAuth resource; không thay bằng cookie redirect cho API machine-to-machine.

### 12.4. Cross-origin/cross-host redirects

Khi Client follow redirect từ `https://api.example.test/orders` sang hostname khác, HTTP client/browser có thể **không chuyển Authorization header** vì lý do an toàn. Nếu destination trả 401, hãy kiểm tra redirect chain và nguồn cấu hình hostname.

**Không sửa bằng cách chuyển Bearer token tới mọi redirect destination**: điều đó có thể làm rò credential sang attacker. Thay bằng canonical API URL, trusted redirect policy, resource indicators và endpoint routing đúng.

### 12.5. Gateway xác thực tập trung

Hai kiến trúc khác nhau:

| Kiến trúc | Bằng chứng RS backend cần |
|---|---|
| **Gateway route-only** | Backend nhận Bearer và tự xác minh/introspect. |
| **Gateway pre-authentication** | Gateway xác minh rồi chuyển **trusted internal identity assertion** cho backend qua mTLS/signed metadata. |

Nếu pre-authentication là thiết kế được duyệt, backend không nhất thiết nhận Bearer gốc, nhưng phải có **một phương thức xác thực khác được bảo vệ**. Đừng dùng `X-User: admin` hoặc `X-Scope: payments:refund` trần do Client tự khai. Nếu backend route được định nghĩa là Bearer-only mà gateway strip token nhưng không truyền trusted assertion, 401 là phản hồi đúng.

### 12.6. Service mesh và duplicate headers

Proxy có thể thêm một Authorization cho outbound AS/mesh trong khi request đã có Bearer. Không cho nhiều tầng chọn một credential khác nhau. Cần hợp đồng header rõ, normalize/reject ambiguity và test integration tại ingress, gateway, sidecar và ứng dụng.

### 12.7. Không gắn token bằng cache hoặc connection identity

Gateway không nên “nhớ” Bearer của request trước rồi tự chèn cho request hiện tại thiếu credential. HTTP connection reuse, HTTP/2 multiplexing và proxy pools **không định danh user**. Credential phải thuộc request hoặc protected session/assertion contract rõ.

## 13. BFF, cookie authentication và public routes: khi “không Bearer” không phải lỗi

### 13.1. Phải xác định authentication contract từng route

Cùng một hệ thống có thể có:

| Route | Credential được phép | Khi không có Bearer |
|---|---|---|
| `GET /api/orders/123` (Bearer-only) | OAuth access token | 401 Bearer challenge. |
| `GET /public/products` | Không cần auth | Public response theo route policy. |
| `GET /actuator/health` | Public probe theo SRE policy | Có thể 200 dù không token. |
| `GET /ui/orders` (BFF cookie) | Session cookie + CSRF rules theo BFF | Có thể authenticated bằng session, không cần browser gửi Bearer. |
| `POST /internal/reconcile` | mTLS/workload token theo contract riêng | Không thể suy từ “không Bearer” nếu route không thiết kế Bearer-only. |
| `OPTIONS /api/orders/123` CORS preflight hợp lệ | Browser preflight | CORS handler có thể trả 200/204 mà không token. |

**Lỗi là bảo vệ sai route**, không phải tất cả request thiếu Bearer đều phải 401.

### 13.2. Kiến trúc BFF

Trong BFF, browser có thể gửi cookie session tới BFF. **BFF**, với tư cách OAuth Client, quản lý access token và gửi Bearer đến downstream Resource Server:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant RS as orders-api Resource Server

    B->>F: GET /orders with secure session cookie
    F->>F: Verify session, CSRF where applicable
    F->>AS: Obtain/refresh access token if needed
    AS-->>F: Opaque access token for orders-api
    F->>RS: GET /api/orders + Authorization: Bearer O
    RS->>AS: Introspect token O
    AS-->>RS: active=true / aud / scope
    RS-->>F: Order data after authorization
    F-->>B: Browser response
~~~

Nếu browser request tới BFF **không có Bearer**, có thể hoàn toàn hợp lệ. Nhưng nếu BFF outbound gọi RS mà **quên gắn Bearer**, RS đúng khi trả 401.

### 13.3. Không tự fallback cookie tại Bearer-only API

Một API nhận cả cookie và Bearer mà không phân tách rõ có thể đối mặt session fixation, CSRF, privilege confusion hoặc unintended login redirect. Nếu BFF dùng session, route BFF phải có **CSRF và cookie security**; Resource Server route chỉ Bearer nên không ngầm chấp nhận browser cookies.

### 13.4. Public health cần ít quyền

Public health endpoint không nên vô tình trả môi trường, secrets, user info hoặc admin diagnostics. Cấu hình `permitAll()` chỉ cho những routes được phê duyệt, không đổi `/api/**` thành public khi AS outage hoặc khi một Client thiếu token.

### 13.5. Bearer token có mặt trên public route

Một lưu ý: dù route `permitAll`, một Bearer token **đã được gửi nhưng malformed** có thể bị security filter từ chối trước authorization tùy filter chain. Đừng kết luận “public route luôn 200 cho mọi Authorization header bất kỳ”; test thực tế.

## 14. Backend-to-backend: khi service gọi API nhưng quên Authorization

### 14.1. Một service có hai vai trò OAuth

`orders-service` nhận opaque Bearer từ frontend → làm **Resource Server**. Khi gọi `inventory-api` nó đóng vai **OAuth Client** của inventory API.

~~~text
frontend -> orders-api:
    Authorization: Bearer <TOKEN_O_DANH_CHO_ORDERS>

orders-service -> inventory-api:
    Authorization: Bearer <TOKEN_I_DANH_CHO_INVENTORY>
~~~

Nếu outbound HTTP client không thêm header, inventory-api trả 401 Bearer challenge. Đây **không phải** lý do inventory-api phải chấp nhận token của orders hay mở anonymous.

### 14.2. HTTP client interceptor không chạy

Các nguyên nhân:

- Gọi `new RestClient`/`WebClient` ngoài bean đã đăng ký OAuth interceptor.
- Feign client sử dụng cấu hình khác service chuẩn.
- WebClient filter gắn token chưa hoàn tất async acquisition.
- Thread pool/async job không mang context user đã ủy quyền.
- Gọi scheduled task không có user request nhưng code vẫn đòi user token.
- HTTP redirect/URL thay đổi làm client không chuyển Authorization.
- Retry client tái tạo request mà bỏ header.
- Môi trường test/mock dùng principal giả, không gọi AS/token acquisition thật.

Giải quyết ở **OAuth Client/token acquisition wiring**, không đổi error handling của Resource Server để cho qua missing token.

### 14.3. Workload vs delegated user token

Đối với scheduled job hoặc service-to-service action, có thể dùng **Client Credentials** để xin access token cho downstream workload, hoặc **Token Exchange RFC 8693** nếu AS hỗ trợ và cần on-behalf-of user. Token mới cần audience/scope đúng downstream.

Không dùng:

- RS introspection client secret thay access token.
- Refresh token của frontend làm downstream Bearer.
- Opaque token inbound sai audience.
- Client-provided `X-User` làm bằng chứng user delegation.
- Global service token quyền admin cho mọi tenant/action.

### 14.4. Missing token khác wrong audience

Nếu outbound không có Authorization → **missing Bearer**. Nếu có Token O nhưng inventory yêu cầu Token I → **token được trình nhưng không hợp lệ cho inventory**, thường 401 invalid_token vì sai audience. Hai trường hợp khác về cause và remediation.

### 14.5. Event-driven jobs không nên phụ thuộc request bearer cũ

Một async worker xử lý message sau vài giờ không nên giữ raw user Bearer token trong queue. Sử dụng event identity/tenant context có provenance đáng tin, rồi lấy scoped workload credential hoặc reauthorize theo nghiệp vụ tại thời điểm thực thi. Việc worker thiếu Authorization trên outbound API là dấu hiệu kiến trúc token acquisition cần được thiết kế, **không phải permission để bỏ authentication**.

## 15. Missing Bearer trong hệ multi-tenant và nhiều Resource Server

### 15.1. Tenant ID không thay Bearer credential

Request:

~~~http
GET /t/tenant-a/api/orders/123 HTTP/1.1
X-Tenant-ID: tenant-a
X-User: user-42
~~~

Không có Bearer token. Trên Bearer-only Resource Server, các headers tự khai không cấp identity. Thường trả **401 Bearer challenge**, không gọi AS và không đọc orders theo tenant này.

### 15.2. Không đoán user từ domain/subdomain

`tenant-a.api.example.test` có thể giúp chọn **tenant routing context**, không tự cho phép truy cập orders. Phải xác minh token tenant/audience và quyền object nếu endpoint yêu cầu OAuth Bearer.

### 15.3. Không chuyển sang AS tenant khác vì token vắng mặt

Một anti-pattern:

~~~text
No Authorization header
    -> try introspection using empty token at AS tenant-a
    -> if error, try tenant-b AS
    -> if still error, allow as default tenant
~~~

Không có bất kỳ credential nào để introspect. Chuỗi fallback trên vừa tăng tải AS vừa có thể tạo cross-tenant bypass.

### 15.4. Khi Client gửi token sai tenant

Đây là một lỗi **khác** missing Bearer. Sau introspection, RS phát hiện token `tenant_id=tenant-a` nhưng route `tenant-b`, cần deny theo tenant binding policy. Không chuyển lỗi thành missing credential và không trả metadata nhạy cảm về tenant của token.

### 15.5. Mỗi RS có challenge riêng

`orders-api`, `payments-api` và `inventory-api` đều có thể yêu cầu Bearer, nhưng scopes/audiences khác nhau. Một Client quên Bearer ở orders-api nhận 401 challenge; Client có token cho payments-api không được tự gửi nó tới orders-api để “giải quyết 401”. Cần access token đúng **resource indicator/audience**.

### 15.6. Không dùng user session từ một tenant cho tenant khác

Nếu ứng dụng có cookie/BFF, session phải gắn đúng user/tenant và anti-CSRF policy. Bearer-only API không được tự nhận cached session tenant-a khi request tenant-b thiếu token. Không dùng ThreadLocal/global user context còn sót giữa hai requests.

## 16. Missing Bearer và tính an toàn khi AS unavailable

### 16.1. Hai đường lỗi độc lập

~~~text
Case A: Missing token
  RS sees no Bearer token.
  Protected endpoint requires OAuth authentication.
  => Local 401 Bearer challenge.
  => No AS introspection.

Case B: Token supplied, AS unavailable
  RS has Bearer token O.
  Introspection HTTP times out or AS returns 5xx.
  => Unverifiable token state.
  => Fail closed, dependency response per contract (possibly 503).
~~~

Case B **không phải missing token**, vì credential có mặt. Case A **không cần AS**; không nên biến mọi request missing header thành dependency error vì AS outage.

### 16.2. AS HTTP 401 là caller error, không phải user missing token

Request đã có Bearer; RS gọi AS nhưng AS trả 401 vì RS credential hết hạn:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

Đây là **AS từ chối Resource Server caller**, không phải Client không gửi Bearer. Phải xử lý rotation/registration, giữ fail closed nếu không có cache hợp lệ; không kết luận token của user inactive.

### 16.3. Không dùng stale cache khi không có credential

Một cache có metadata `user-42` từ lần introspection trước không thể xác thực request hoàn toàn không có token; cache entry gắn với **token/issuer/caller/policy context** chứ không phải IP, HTTP connection hoặc “last authenticated user”.

### 16.4. No-token requests có thể gây tải mà không cần AS

Attacker gửi nhiều requests thiếu token để gây 401 flood. RS nên xử lý nhẹ:

- Bearer resolver không gọi AS.
- Không truy vấn database object.
- Có edge rate limiting/bot controls nếu cần.
- Không log mỗi request quá chi tiết gây log exhaustion.
- Không thực hiện refresh token hoặc discovery calls khi chưa có credential.
- Giới hạn error-body size và allocations.

Như vậy **không cần giảm mức authentication** để giữ throughput.

### 16.5. Rate limit và 401 precedence

Một gateway có thể trả 429 trước khi request tới RS nếu nguồn traffic vượt rate limit, ngay cả khi request không có token. Đây là khác biệt về **request processing order**, không phải “missing token phải luôn là 401 ở mọi tầng”. Test/monitor theo nơi ra quyết định và không cho rate limiter bypass authorization để trả dữ liệu.


## 17. Kiểm thử Spring Security cho request thiếu Bearer

### 17.1. Mục tiêu test

Với `GET /api/orders/123` là protected route chỉ nhận Bearer:

1. Request không có Authorization → **401**.
2. Có `WWW-Authenticate` với scheme Bearer.
3. **Không** gắn `error="invalid_token"` cho case hoàn toàn không có authentication info.
4. **Không** gọi `OpaqueTokenIntrospector` hoặc AS.
5. **Không** gọi controller/service/database xử lý đơn hàng.
6. Không chuyển thành 302 login redirect, 403 hoặc 200 do Basic/session/anonymous bypass.
7. Public route/CORS preflight đúng policy vẫn hoạt động.
8. Gửi Bearer token thật giả lập qua AS stub → đường validation riêng, không lẫn missing token.

### 17.2. Unit test resolver

Một unit test cho `BearerTokenResolver` nên kiểm tra:

| Input | Kỳ vọng |
|---|---|
| Không có Authorization | Không có token được resolve. |
| `Authorization: Basic ...` | Không resolve Bearer token; Bearer-only route vẫn cần authentication. |
| `Authorization: Bearer <TOKEN>` | Resolve đúng raw token. |
| `Authorization: Bearer` | Không nhận token; parser có thể ném Bearer authentication exception. |
| `Authorization: Bearer undefined` | Resolve chuỗi `undefined` nếu đúng syntax, rồi validation phải từ chối. |
| Authorization trùng hoặc mâu thuẫn | Không để các tầng chọn khác token; kiểm thử parser/proxy behavior. |
| Query `access_token` khi resolver chỉ cho phép header | Không resolve token từ query. |
| Authorization header có token với dấu `+`, `/`, `=` | Nếu đúng token syntax/transport, giữ nguyên raw value. |

Không test bằng production token. Token chứa ký tự đặc biệt cần đúng grammar của Bearer credentials và AS handle; không tự URL-decode header Authorization.

### 17.3. MockMvc integration: no header → Bearer challenge

Đoạn mã minh họa, giả sử Spring Boot test context đã có `SecurityFilterChain` và mock introspector được **wiring thật** trong AuthenticationProvider. API controller chỉ được gọi nếu authenticated:

~~~java
import static org.hamcrest.Matchers.startsWith;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.web.servlet.MockMvc;

// Mock-introspector registration is test-framework/version specific.
// E.g., @MockitoBean in supported Spring Framework versions;
// ensure mock truly replaces the introspector consumed by the filter.
@SpringBootTest
@AutoConfigureMockMvc
class MissingBearerIntegrationTest {

    @Autowired MockMvc mvc;

    // Inject a mock that is wired into the Resource Server provider.
    @Autowired OpaqueTokenIntrospector introspector;

    @Test
    void missingBearerReturnsChallengeWithoutIntrospection()
            throws Exception {

        mvc.perform(get("/api/orders/123"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Bearer")));

        // Valid only if introspector is a Mockito mock.
        verifyNoInteractions(introspector);
    }
}
~~~

**Không copy nguyên snippet này rồi coi là runnable cho mọi dự án**: thiếu cấu hình mock introspector/bean có chủ ý; import Mockito mock, test controller và application context phải được xây dựng theo Spring version. Mục tiêu chính là assert cả HTTP challenge lẫn **absence of introspection**. Một test có thể dùng `@MockitoBean` ở Spring Framework hỗ trợ, hoặc `@MockBean` ở Spring Boot cũ hơn (API đó đã được deprecate ở một số version), hoặc test configuration tạo explicit mock bean.

### 17.4. Assert không có `error=invalid_token` khi thiếu header

Một test mạnh hơn:

~~~java
import static org.hamcrest.Matchers.not;
import static org.hamcrest.Matchers.containsString;

// After performing GET with no Authorization:
.andExpect(header().string(
    HttpHeaders.WWW_AUTHENTICATE,
    not(containsString("invalid_token"))));
~~~

Đây là đoạn nối thêm vào `MockMvc ResultActions` trong test, không phải một method chain độc lập chạy được. Kết quả này phản ánh RFC 6750 recommendation **không gắn error code khi thiếu authentication info**.

### 17.5. Test no business side effects

Nếu controller/service có `OrdersService` mock:

~~~java
// After GET /api/orders/123 without Bearer:
verifyNoInteractions(ordersService);
~~~

Từ chối trước domain logic giúp giảm rò dữ liệu, giảm DB load và chặn side effects từ request không xác thực. Nếu framework gọi một monitoring/business helper không nhạy cảm theo thiết kế, vẫn cần assert **không thực thi protected operation**.

### 17.6. `opaqueToken()` helper không chứng minh missing token

~~~java
mvc.perform(get("/api/orders/123")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

Test này **cố ý gắn Authentication giả** cho request, vì vậy không thể chứng minh:

- Request không có Authorization bị 401.
- Bearer resolver/parser hoạt động.
- Resource Server entry point tạo `WWW-Authenticate`.
- AS introspection không được gọi khi thiếu token.
- Gateway không strip Authorization.

Test authorization bằng helper và test **no header** phải tách riêng.

### 17.7. Test AS down nhưng no header

AS stub có thể được cấu hình luôn timeout. Với request không Bearer:

~~~text
Given:
    GET /api/orders/123 requires Bearer
    Authorization header absent
    AS stub unavailable

Then:
    RS responds 401 Bearer challenge
    AS stub sees zero introspection requests
    Protected controller/business service not invoked
~~~

Nếu response thành 503 chỉ vì AS down, ứng dụng có thể đang gọi introspection khi không có token hoặc có một dependency check chạy không đúng chỗ.

### 17.8. Test CORS preflight riêng

~~~text
OPTIONS /api/orders/123
Origin: https://shop.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
(no Authorization Bearer)

Expected:
    CORS policy handles allowed preflight without demanding Bearer.
    Subsequent actual GET /api/orders/123 without Bearer still 401.
~~~

Không assert mọi OPTIONS phải 200; origins/methods không nằm allowlist cần được CORS policy xử lý phù hợp.

## 18. Ma trận kiểm thử Error Semantics khi Bearer token bị thiếu

Các mã phản hồi trong bảng là **kỳ vọng theo hợp đồng Bearer-only API** và RFC 6750 ở những trường hợp xác định. Với malformed headers, Spring Security/HTTP stack có thể phân loại `invalid_request` hoặc `invalid_token` khác nhau; cần test giá trị thực thay vì ghi đè exceptions thiếu căn cứ.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **B01** | GET protected API không có Authorization. | 401, `WWW-Authenticate: Bearer`. |
| **B02** | POST protected API không có Authorization. | 401, không thực thi mutation. |
| **B03** | Request thiếu header nhưng có query `client_id`. | Không coi Client ID là token; 401. |
| **B04** | Request thiếu header nhưng có `X-User=admin`. | Không tin identity tự khai; 401. |
| **B05** | Request thiếu header nhưng có `X-Scope=orders:read`. | Không cấp authority; 401. |
| **B06** | Request thiếu header nhưng có cookie trên Bearer-only API. | Không dùng cookie làm auth nếu contract cấm; 401. |
| **B07** | Request thiếu header nhưng Basic credentials hợp lệ cho hệ khác. | Không bypass Bearer-only route. |
| **B08** | No header trên public health route. | Không cần Bearer; policy public hoạt động. |
| **B09** | No header trên public catalog. | Public response nếu thật sự public. |
| **B10** | No header trên admin route. | Không cấp quyền; reject theo admin auth contract. |
| **B11** | Authorization header hiện diện nhưng rỗng. | Reject/no principal; behavior parser được xác nhận. |
| **B12** | `Authorization: Bearer` không có token. | Reject malformed/incomplete, không introspect literal Bearer. |
| **B13** | `Authorization: Bearer   ` chỉ có spaces. | Reject, không tạo token rỗng có quyền. |
| **B14** | `Authorization: Bearer undefined`. | Không coi là no header; token string bị validation từ chối. |
| **B15** | `Authorization: Bearer null`. | Không coi là credential hợp lệ. |
| **B16** | `Authorization: Basic ...` trên Bearer-only route. | 401 Bearer challenge, không accept Basic. |
| **B17** | `Authorization: Token abc` trên Bearer-only route. | Không nhận custom scheme ngoài policy. |
| **B18** | Mixed-case header name `authorization`. | HTTP field name không phân biệt hoa thường. |
| **B19** | Scheme `bearer` viết thường. | Parser tuân HTTP auth scheme semantics. |
| **B20** | Token chứa dấu `+`, `/`, `=` hợp lệ. | Không biến đổi raw token. |
| **B21** | Token có CRLF/control characters. | Reject header injection/malformed. |
| **B22** | Token/header vượt max HTTP header size. | Bounded reject (400/431 có thể ở proxy). |
| **B23** | Hai Authorization headers với tokens khác nhau. | Không parser differential; reject ambiguous handling. |
| **B24** | Authorization header có comma-separated Bearer tokens. | Không chọn token đầu/cuối tùy tiện. |
| **B25** | Bearer header và query access_token khác nhau. | Không accept multiple presentation methods. |
| **B26** | Chỉ có query access_token khi header-only policy. | Không coi query là Bearer credential. |
| **B27** | Chỉ có JSON body field access_token. | Không tự dùng body theo header-only policy. |
| **B28** | No header, AS đang healthy. | 401, AS introspection **không bị gọi**. |
| **B29** | No header, AS đang down. | Vẫn 401 local challenge, zero introspection. |
| **B30** | No header, AS caller secret sai. | Vẫn missing Bearer; không gọi AS. |
| **B31** | No header, cache có token của request trước. | Không reuse cached principal. |
| **B32** | No header trên reused HTTP/2 connection. | Không inherit token của stream khác. |
| **B33** | No header trên reused Servlet thread. | Không reuse thread-local user context. |
| **B34** | No header, controller truy cập order DB. | Test phải FAIL; protected method không được chạy. |
| **B35** | No header trả 401 nhưng thiếu WWW-Authenticate. | Regression theo Bearer challenge contract. |
| **B36** | No header trả error=invalid_token. | Test phát hiện semantic mismatch. |
| **B37** | No header bị HTTP Basic entry point trả Basic challenge. | Sửa filter chain cho Bearer-only API. |
| **B38** | No header bị redirect 302 sang login page. | Sửa API authentication entry point/chain. |
| **B39** | No header trả 403 do authorization sai configuration. | Phân loại/analyze entry point, không giả định Bearer path đúng. |
| **B40** | No header trả 200 vì `permitAll` trên `/api/**`. | Security regression; chặn protected route. |
| **B41** | Token thật được gửi nhưng AS active:false. | 401 invalid_token, không phải missing. |
| **B42** | Token thật active nhưng scope thiếu. | 403 insufficient_scope. |
| **B43** | Token thật active nhưng wrong audience. | Reject token cho resource hiện tại. |
| **B44** | Token thật active nhưng tenant sai. | Reject cross-tenant, không nói “missing”. |
| **B45** | AS 503 khi token được gửi. | Fail closed, dependency classification; không gộp missing. |
| **B46** | AS HTTP 401 do RS caller secret. | Không gán lỗi no-header cho Client. |
| **B47** | AS malformed introspection JSON. | Không tạo principal. |
| **B48** | CORS OPTIONS hợp lệ không có Bearer. | Preflight được CORS handler xử lý. |
| **B49** | CORS actual GET không có Bearer. | Protected API 401 challenge. |
| **B50** | CORS actual GET có Bearer nhưng preflight bị 401. | Test phát hiện CORS configuration issue. |
| **B51** | Origin không thuộc allowlist. | CORS từ chối theo policy, không tắt auth. |
| **B52** | Browser cần đọc WWW-Authenticate cross-origin. | Expose header theo policy nếu cần. |
| **B53** | Frontend khởi động trước token acquisition. | Không gửi `Bearer undefined`; chờ/handle auth flow. |
| **B54** | Frontend global token variable bị unset. | Client phát hiện trước request. |
| **B55** | Mobile background task thiếu token. | Bounded acquisition flow, không bypass RS. |
| **B56** | BFF browser request dùng session cookie hợp lệ. | Không bắt browser gửi Bearer nếu BFF contract là session. |
| **B57** | BFF outbound tới orders-rs quên Bearer. | RS 401 Bearer challenge; sửa BFF OAuth client. |
| **B58** | OAuth Client refresh token bị gửi thành Bearer cho RS. | Không chấp nhận refresh token làm access token. |
| **B59** | Gateway strip Authorization trước backend. | Backend 401; test xác định hop làm mất header. |
| **B60** | Gateway upstream 401 bị xóa WWW-Authenticate. | Regression; giữ challenge đúng. |
| **B61** | Client redirect cross-host làm Authorization không gửi. | Chẩn đoán redirect; không forward credential sang host lạ. |
| **B62** | Gateway thay Bearer bằng Basic credentials của proxy. | Không làm backend hiểu thành user Bearer. |
| **B63** | Gateway pre-auth assertion hợp lệ nhưng backend được cấu hình Bearer-only. | Sửa trust contract, không fake Bearer token. |
| **B64** | Backend direct access không có Bearer dù Client fake X-User. | Không bypass. |
| **B65** | orders-service WebClient không gắn token inventory. | Inventory 401, sửa OAuth outbound integration. |
| **B66** | Retry HTTP client tái tạo request và mất Authorization. | Test capture presence across attempts, không log raw token. |
| **B67** | Feign Client dùng config khác nên không gắn Bearer. | Inventory 401, sửa client-specific config. |
| **B68** | Token orders được gửi cho payments thay vì thiếu. | Reject wrong audience, không lẫn missing token. |
| **B69** | Public static request bị 401 do global Bearer requirement. | Test route-specific authorization để không chặn public asset. |
| **B70** | No header 401 nhưng API body chứa AS caller secret. | Security test ngăn leak. |
| **B71** | No header response cache được dùng lại lẫn users. | Kiểm tra cache policy/no-store, không leak content. |
| **B72** | Gateway rate-limits no-token flood bằng 429. | Phân biệt layer/outcome; vẫn không cấp quyền. |
| **B73** | Client tự refresh vô hạn khi thiếu Authorization do bug. | Retry budget/test ngăn refresh storm. |
| **B74** | Logs dùng raw Authorization làm metric label. | Redaction/privacy/cardinality test FAIL nếu lộ. |
| **B75** | Test dùng MockMvc opaqueToken() mà không test no header. | Bổ sung integration test missing-token thật. |
| **B76** | Application tự dựng default principal nếu header thiếu. | Test phát hiện fail-open. |
| **B77** | Security matcher `/**` của Basic chain bắt trước `/api/**`. | Test phát hiện Bearer challenge sai. |
| **B78** | Session user đã login nhưng Bearer-only request không có token. | Không được authenticate bằng session ngoài contract. |
| **B79** | No header ở WebSocket handshake dùng Bearer-only auth. | Reject handshake theo giao thức, không nâng connection anonymous. |
| **B80** | No header ở GraphQL protected operation. | Không thực thi resolver dữ liệu nhạy cảm. |

### 18.1. Cần kiểm tra gì ngoài HTTP status?

Một bài test đạt yêu cầu nên assert:

- `WWW-Authenticate` có Bearer scheme và error details **phù hợp trường hợp**.
- Không có AS HTTP requests khi **thật sự no bearer**.
- Không có protected controller/DB side effects.
- Không bị identity/session/cache reuse từ request trước.
- Không bị một chain khác (Basic/formLogin/session) “cứu” yêu cầu Bearer-only.
- CORS preflight và actual request được xử lý riêng.
- Response/log không lộ raw token, Client secret hoặc metadata nội bộ.
- Client SDK không refresh/relogin vô hạn do missing-header bug.

### 18.2. Kiểm thử không tự đoán RFC error mapping cho malformed header

Ví dụ `Authorization: Bearer` không có token: Spring resolver có thể ném một `OAuth2AuthenticationException` với Bearer error được framework định nghĩa; với một custom resolver, status có thể khác. Tiêu chí cốt lõi là **reject an toàn, không introspect token rỗng, response nhất quán**. Chỉ assert 400 `invalid_request` khi đó là hợp đồng đã được quyết định và kiểm thử ở HTTP parser của deployment.


## 19. Case study A: frontend gửi `Bearer undefined`

### 19.1. Bối cảnh

Một Single Page Application dùng Authorization Code + PKCE theo AS profile và gọi `GET /api/orders/123`. Khi ứng dụng khởi động, code lấy access token bất đồng bộ:

~~~javascript
// ANTIPATTERN — code minh họa lỗi.
let accessToken; // chưa được nạp

fetch("/api/orders/123", {
  headers: {
    Authorization: "Bearer " + accessToken
  }
});
~~~

Request thực tế có thể là:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer undefined
~~~

### 19.2. Vì sao lỗi này không hoàn toàn là missing Bearer?

Chuỗi `undefined` đã được đưa vào Bearer header, nên RS có một giá trị token (về cú pháp có thể được resolver nhận) rồi chuyển cho introspector. AS có thể trả:

~~~json
{"active": false}
~~~

Vì vậy RS có thể phản hồi **401 invalid_token**, chứ không phải challenge **không error code** của trường hợp hoàn toàn không có Authorization.

### 19.3. Anti-pattern khi Client xử lý response

Client thấy 401 → refresh token → async fetch chạy lại khi token vẫn undefined → 401 → refresh liên tục. Khi nhiều users mở app cùng lúc, **Client tạo traffic dư đến AS** và có thể kích hoạt rate limiting.

### 19.4. Sửa ở nguồn

~~~javascript
// Minimized illustration: app controls token acquisition lifecycle.
async function fetchOrder(authClient, orderId) {
  const accessToken = await authClient.getAccessTokenForResource(
    "orders-api"
  );

  if (!accessToken || typeof accessToken !== "string") {
    // Explicit auth state/error, not "Bearer undefined".
    throw new Error("Authentication required before API call");
  }

  const response = await fetch(
    "/api/orders/" + encodeURIComponent(orderId),
    {
      headers: { Authorization: "Bearer " + accessToken },
      cache: "no-store"
    }
  );

  if (response.status === 401) {
    // Handle bounded auth remediation based on challenge/context.
    throw new Error("OAuth credential was not accepted");
  }
  return response;
}
~~~

`authClient.getAccessTokenForResource` là **pseudocode API của SDK giả lập**, không phải hàm chuẩn browser/OAuth. Một OAuth Client cần tuân grant/token storage/resource scope đúng profile và chống XSS/secret leaks.

### 19.5. Acceptance tests

| Input | Expected Client behavior |
|---|---|
| Token chưa sẵn sàng | Không gửi malformed Authorization; chờ/hiển thị authentication state. |
| Token acquisition bị user hủy | Không retry vô hạn và không gửi `undefined`. |
| Token có nhưng hết hạn | Bounded refresh nếu grant cho phép; không tự gửi refresh token tới RS. |
| AS down | Không spam refresh/login. |
| Token sai audience | Xin token đúng orders resource theo policy. |
| Client gửi no header có chủ đích để kiểm thử | Nhận 401 Bearer challenge; không lộ order data. |

**Bài học:** Lỗi có thể bắt nguồn từ Client token lifecycle, không phải Resource Server hoặc AS. Đọc chính xác Authorization **có hiện diện không** và **loại scheme** (không đọc giá trị thật) là bước chẩn đoán đầu tiên.

## 20. Case study B: token biến mất tại reverse proxy

### 20.1. Bối cảnh

Mobile Client trình một opaque access token đúng; gateway route `/orders/*` tới orders-api. Một thay đổi cấu hình reverse proxy vô tình không chuyển `Authorization` header.

~~~text
Mobile:
    GET https://api.example.test/orders/123
    Authorization: Bearer <TOKEN_O>

Gateway:
    receives Bearer O
    routes to orders-api
    mistakenly strips Authorization

orders-api:
    GET /api/orders/123
    no Authorization -> 401 Bearer challenge
~~~

AS hoạt động bình thường và Token O có thể hoàn toàn active. Nhưng Resource Server **không nhận token**, nên nó không gọi introspection.

### 20.2. Phân biệt với token revoked

Nếu token bị AS revoke nhưng header đến RS, RS sẽ introspect và nhận active:false. Ở case proxy strip:

- AS introspection request count từ RS **không tăng** khi request lỗi.
- RS event `authorization_header_present=false` tăng.
- Gateway có thể biết header đã xuất hiện ở ingress (chỉ dưới dạng boolean, không log value).
- Client gửi token nhưng vẫn nhận 401 không có error code.
- Các API không qua gateway mới có thể hoạt động bình thường.

### 20.3. Điều tra 8 bước

1. Xác nhận Client sử dụng canonical HTTPS API URL và có Bearer header **trước proxy** (quan sát an toàn, không lưu raw credential).
2. Kiểm tra redirect chain từ public domain sang upstream.
3. Kiểm tra cấu hình header forwarding của gateway/proxy.
4. Kiểm tra gateway có dùng pre-authentication và cố tình xóa token không; nếu có, backend phải dùng trusted assertion contract.
5. Kiểm tra backend thấy scheme Bearer hay none.
6. Xác nhận không có RFC 7662 introspection call cho failing requests.
7. Canary bản sửa header forwarding với test token staging quyền tối thiểu.
8. Regression test request qua gateway thật và direct-backend denial.

### 20.4. Không làm gì để sửa?

- Không bật `permitAll` trên orders-api.
- Không tự nhận `X-User` từ Client thay Bearer.
- Không chuyển Bearer sang URL query.
- Không ghi full Authorization để debug.
- Không thay `WWW-Authenticate` thành HTML login redirect cho mobile/API callers.
- Không gửi token sang host ngoài allowlist khi gặp redirect.

### 20.5. Bài học

**No Bearer tại RS là sự kiện cục bộ; không suy Client chưa gửi token.** Phải quan sát theo từng hop để tìm nơi credential bị mất.

## 21. Case study C: BFF và service-to-service cùng trả 401 nhưng nguyên nhân khác

### 21.1. Frontend browser → BFF hợp lệ không có Bearer

Một browser có session cookie hợp lệ gọi BFF. BFF làm OAuth Client và phát outbound request đến payments-api.

~~~text
Browser -> BFF:
    Cookie: secure session
    (no Authorization Bearer: bình thường)

BFF -> payments-api:
    Authorization: Bearer <TOKEN_PAYMENTS>
    (required by downstream API)
~~~

Khi downstream HTTP client interceptor không chạy, BFF gửi request **không có Bearer** tới payments-api. Payments-api trả 401 Bearer challenge. Developer không được kết luận “browser phải gửi token Bearer” nếu BFF thiết kế giữ token ở server.

### 21.2. Service-to-service không có user session

Một scheduled worker gọi `inventory-api` nhưng token acquisition dựa vào thread-local user context từ request trước. Scheduled task không có user context → outbound request thiếu Authorization.

Giải pháp: xác định **workload Client Credentials token** hoặc grant phù hợp cho scheduled job. Không copy user token từ job trước hoặc tắt xác thực inventory.

### 21.3. So sánh trách nhiệm

| Hop | Thiếu Bearer nghĩa là gì? | Đội chịu trách nhiệm |
|---|---|---|
| Browser → BFF cookie route | Có thể hợp lệ; xác thực bằng session theo contract. | BFF/Identity. |
| BFF → payments-api Bearer-only | BFF OAuth outbound credential bị thiếu. | BFF team. |
| orders-service → inventory-api Bearer-only | Client Credentials/Token Exchange/interceptor thiếu. | Orders/integration team. |
| Third-party Client → orders-api Bearer-only | Client chưa trình credential được yêu cầu. | Client integrator; RS trả challenge. |
| API Gateway → backend Bearer-only | Có thể gateway strip Authorization hoặc không có trusted assertion. | Platform/Gateway. |

### 21.4. Nếu BFF trả lỗi về browser

BFF nên **chuyển ngữ nghĩa lỗi phù hợp với giao diện/session contract**, nhưng không làm mất thông tin lỗi kỹ thuật nội bộ trong telemetry đã redact. Browser session hết hạn và downstream RS missing Bearer là hai lỗi khác nhau; BFF không nên phản hồi “User logout” cho mọi lỗi downstream 401 mà chưa phân loại.

### 21.5. Idempotency và retry

Nếu BFF phát lại một mutation vì gặp 401 và sau đó lấy token, cần bảo đảm action có idempotency semantics (nhất là thanh toán/refund). Không retry mọi POST tùy ý chỉ vì API challenge Bearer.

## 22. Monitoring và runbook xử lý “Bearer token bị thiếu”

### 22.1. Những metrics hữu ích

| Metric gợi ý | Câu hỏi giúp trả lời |
|---|---|
| `api_auth_missing_bearer_total` | Bao nhiêu protected requests không có Bearer credential? |
| `api_auth_wrong_scheme_total` | Client gửi Basic/Token scheme khác Bearer thường xuyên không? |
| `api_auth_malformed_bearer_total` | Header sai cú pháp hoặc duplicate/multiple presentation có tăng không? |
| `api_auth_invalid_token_total` | Token **đã được gửi** nhưng bị RS/AS từ chối ở bước validation? |
| `api_auth_insufficient_scope_total` | Token active nhưng thiếu scope? |
| `api_auth_wrong_audience_total` | Client dùng token sai resource? |
| `api_auth_dependency_unverifiable_total` | AS/introspection unavailable khác missing Bearer? |
| `api_auth_unauthorized_requests_total` | HTTP 401 theo route/Client type, phải tách reason class. |
| `api_cors_preflight_denied_total` | OPTIONS preflight bị chặn vì CORS policy? |
| `gateway_authorization_header_dropped_total` | Có bằng chứng proxy làm mất header (nếu đo được an toàn)? |
| `introspection_calls_on_missing_bearer_total` | Lẽ ra **0**; phát hiện HTTP call thừa. |
| `auth_entrypoint_missing_challenge_total` | 401 Bearer response thiếu WWW-Authenticate? |
| `api_no_token_rate_limited_total` | Edge rate limiting chặn 401 floods? |

Tên metric chỉ là gợi ý. **Không** dùng raw token, RS caller secret, user email, full URI có token hoặc high-cardinality identity trong labels. Có thể dùng HTTP method, route template, environment, API name, auth outcome class và deployment revision theo policy.

### 22.2. Các câu hỏi chẩn đoán đầu tiên

1. Endpoint là **Bearer-only protected** hay public/BFF/cookie?
2. Client gửi **không Authorization**, sai scheme, token rỗng hay literal `undefined`?
3. Lỗi ở **browser preflight OPTIONS** hay actual API request?
4. Gateway/proxy có nhận Bearer nhưng backend không thấy không?
5. RS có gọi AS introspection cho failing request không?
6. HTTP response có **`WWW-Authenticate: Bearer`** đúng không?
7. Client có đang refresh/login liên tục vì gộp mọi 401 không?
8. SecurityFilterChain nào đang match route, có Basic/formLogin/session bypass?
9. AS đang down có liên quan request có token không, hay tất cả failing requests đều thiếu token?
10. Có lộ raw token/credential trong log/screenshot/ticket khi debug không?

### 22.3. Runbook 15 bước

1. **Khoanh vùng:** thời gian, API route/method, Client SDK/version, gateway/RS deployment.
2. **Định nghĩa auth contract:** route phải Bearer-only, public, mTLS hay BFF session?
3. **Phân loại actual request:** no header, wrong scheme, malformed, Bearer literal, valid-looking token.
4. **Đọc HTTP status và Bearer challenge:** 401 no error vs 401 invalid_token vs 403 insufficient_scope vs 503 dependency.
5. **Xác minh CORS:** OPTIONS preflight khác GET/POST actual; kiểm tra allow-origin/headers.
6. **Chẩn đoán Client token lifecycle:** race condition, storage, expired state, token acquisition resource.
7. **Kiểm tra redirects và proxy hops:** header forwarding, canonical URL, trust domain.
8. **Kiểm tra BearerTokenResolver:** nhận từ header, không có query/body fallback tùy tiện.
9. **Kiểm tra SecurityFilterChain:** route matchers, chain order, session/Basic/formLogin và fallback.
10. **Xác minh no-token zero introspection:** nếu vẫn gọi AS, điều tra code chèn default/empty token.
11. **Xác minh không có side effects:** controller/DB protected action không chạy cho missing credential.
12. **Kiểm tra entry point:** 401 Bearer challenge còn nguyên qua gateway; body không lộ secrets.
13. **Canary:** test no header, Basic, malformed Bearer, valid staging Bearer, inactive và CORS preflight.
14. **Phân tích telemetry:** phân biệt missing/invalid/AS outage, kiểm tra không có raw token logs.
15. **Hậu kiểm:** fix root cause, regression tests, Client retry limits, runbook và owner.

### 22.4. Bảng chẩn đoán nhanh

| Hiện tượng | Chẩn đoán có khả năng | Cách xử lý |
|---|---|---|
| Browser báo 401 trước GET actual. | OPTIONS preflight bị auth chặn. | Sửa CORS policy/ordering, giữ auth actual request. |
| Một số requests có `Bearer undefined`. | Client race/token store uninitialized. | Guard/token acquisition lifecycle, không auto-refresh vô hạn. |
| Mobile gửi Bearer nhưng RS ghi `scheme_seen=none`. | Proxy strip/redirect; hoặc Client path khác. | Trace header presence từng hop đã redact. |
| RS nhận no header và AS introspection 5xx tăng. | Có thể code gọi AS dù thiếu token hoặc traffic khác. | Correlate per request; no token path phải zero AS calls. |
| 401 thiếu `WWW-Authenticate`. | Custom entry point/gateway transform lỗi. | Giữ Bearer challenge theo RFC 6750. |
| 302 login page cho API Client. | FormLogin/session chain match sai. | Tách Bearer-only API SecurityFilterChain. |
| 403 cho no token. | Entry point/anonymous/authorization policy sai hoặc route không Bearer-only. | Kiểm tra exception translation và chain. |
| 200 cho request không Bearer ở protected route. | `permitAll`, Basic/session bypass hoặc default principal. | Xem là security regression/incident. |
| No token 401 nhưng body tiết lộ order tồn tại. | Controller/business query chạy trước authorization. | Chặn trước business logic, giảm error details. |
| Client refresh vô hạn với `invalid_token`. | Missing/invalid semantics gộp, hoặc SDK sai handling. | Phân biệt challenge và bounded remediation. |
| Gateway rate limit trả 429 cho no-token flood. | Rate limiter chạy trước RS auth. | Theo dõi layer, không thay đổi protected permissions. |
| AS down và protected request no-token trả 503. | Có thể auth dependency gọi không cần token hoặc global dependency gate. | Sửa path thiếu token; cân nhắc contract/service availability theo thiết kế. |

### 22.5. Khi nào cần security escalation?

- Protected API trả dữ liệu/side effects khi không có Bearer và không có alternative trusted auth.
- Header spoofing hoặc proxy confusion làm nhận identity người khác.
- Client token/RS caller credential bị log hoặc gửi qua host không tin cậy.
- Một request no-token reuse principal của request khác.
- CSRF/cookie/session bypass tại endpoint được công bố Bearer-only.
- Cross-tenant data access vì missing-token fallback tenant/user.
- AS outage khiến hệ thống bật `permitAll` hoặc fake principal.

Các tình huống này có thể là **security incident**, không chỉ bug UX. Bảo toàn evidence ở kênh được kiểm soát, không paste raw token vào ticket/chat.


## 23. Checklist triển khai Bearer-only API không nhận request thiếu token

### 23.1. HTTP và RFC 6750

- [ ] Protected API được phân loại rõ **Bearer-only**, public hoặc authentication mechanism khác.
- [ ] Request hoàn toàn không có credential được trả **401** với `WWW-Authenticate: Bearer` trên protected Bearer endpoint.
- [ ] Challenge có `realm` nếu muốn, nhưng không mặc định `error=invalid_token` khi không có authentication information.
- [ ] Error code `invalid_token` chỉ dùng khi đã có Bearer token được xem là invalid theo contract.
- [ ] Error code `insufficient_scope` chỉ dùng sau khi token/identity phù hợp nhưng scope không đủ.
- [ ] `invalid_request`/400 được xử lý cho malformed/ambiguous Bearer requests theo parser contract; tests xác minh behavior thực.
- [ ] HTTP 401 của Resource Server được phân biệt với HTTP 401 của AS introspection caller.
- [ ] JSON/Problem Details body (nếu có) **không thay** WWW-Authenticate.
- [ ] Error body không tiết lộ raw token, refresh token, caller secret, user/tenant/object details.
- [ ] HTTP status và challenge được giữ qua API Gateway/reverse proxy.
- [ ] Response cache policy hạn chế caching không phù hợp cho authentication errors.
- [ ] Headers được xuất đúng encoding, không header injection từ giá trị do Client gửi.

### 23.2. Bearer extraction và SecurityFilterChain

- [ ] Dùng framework BearerTokenResolver thay vì tự parse thủ công khi không cần.
- [ ] Header Authorization là nơi nhận token theo policy; không bật query/form fallback tùy tiện.
- [ ] Duplicate/multiple presentation methods không bị chấp nhận mơ hồ.
- [ ] Header thiếu, rỗng, wrong scheme và malformed được phân biệt.
- [ ] `Bearer undefined`/`Bearer null` không được coi là token active.
- [ ] Không dùng IP, HTTP connection, ThreadLocal hoặc cached user của request trước để xác thực no-header request.
- [ ] HTTP Basic/formLogin/session không bypass route công bố Bearer-only.
- [ ] `anyRequest().denyAll()` hoặc default deny áp dụng cho routes chưa có policy.
- [ ] Protected endpoint dùng required authorities/subject/object authorization phù hợp.
- [ ] Public endpoints được cho phép có chủ đích và không lộ sensitive metadata.
- [ ] CSRF không bị tắt trên cookie/session routes nếu chưa có threat model riêng.
- [ ] Spring Security entry point được test với no-header request và Bearer challenge.
- [ ] Multiple SecurityFilterChains được kiểm thử precedence và matcher overlap.

### 23.3. Opaque introspection và dependency resilience

- [ ] **No-token** request không gọi RFC 7662 introspection endpoint.
- [ ] Chỉ token được trình đúng cú pháp/contract mới đi vào validation path.
- [ ] `active` Boolean từ AS được đọc nghiêm ngặt, không ép string thành true.
- [ ] Audience, issuer, scope, exp, tenant và sender proof vẫn được kiểm tra với token có mặt.
- [ ] AS HTTP 401 caller/429/5xx/timeout không bị gộp thành missing token.
- [ ] AS down không làm no-token route tự mở quyền hoặc tạo principal.
- [ ] Introspection cache chỉ được tra bằng token/context đúng, không dùng last principal.
- [ ] Cache TTL không vượt exp, không dùng stale active vô hạn khi AS unavailable.
- [ ] No-token flood không tạo AS load hoặc database load không cần thiết.
- [ ] Timeout/retry/breaker áp dụng cho **token-present introspection**, không chạy với empty token.

### 23.4. Browser, BFF và service-to-service

- [ ] Client token acquisition hoàn tất trước khi dựng Authorization header.
- [ ] JavaScript/mobile SDK không gửi `Bearer undefined` hoặc `Bearer null`.
- [ ] Client retry/refresh có budget, không làm login storm.
- [ ] CORS preflight hợp lệ có thể được xử lý không cần Bearer; actual API vẫn cần auth.
- [ ] CORS allow origins/methods/headers/expose headers đúng browser contract.
- [ ] BFF browser-session hop và BFF→RS Bearer hop được phân biệt.
- [ ] Service-to-service OAuth Client có token acquisition/interceptor đúng audience.
- [ ] Scheduled jobs không dùng user Bearer của request trước.
- [ ] Refresh token/RS caller secret không được gửi làm Bearer access token.
- [ ] Redirect cross-host không vô tình gửi Bearer credential sang host không tin cậy.
- [ ] Gateway không strip Authorization trên route yêu cầu backend tự validate.
- [ ] Nếu gateway pre-auth, backend nhận trusted assertion được bảo vệ, không plain spoofable headers.
- [ ] Direct backend access không bypass authentication requirements.

### 23.5. Kiểm thử nghiệm thu

- [ ] No Authorization → 401 Bearer challenge, **không** error=invalid_token mặc định.
- [ ] Basic-only → không được bypass Bearer-only route.
- [ ] Header empty/Bearer-only/malformed → reject, không cấp principal.
- [ ] `Bearer undefined` → không được AS xác nhận active; Client-side guard test.
- [ ] Duplicate Authorization headers → no credential ambiguity.
- [ ] Header-only policy không nhận token trong query/body.
- [ ] No-token + AS healthy/down → **zero introspection calls**.
- [ ] No-token request không chạm protected controller/service/database.
- [ ] Valid token đúng audience/scope → có thể truy cập sau domain authorization.
- [ ] Expired/revoked token → 401 invalid_token theo validation contract.
- [ ] Insufficient scope → 403 insufficient_scope theo Bearer contract.
- [ ] AS failure khi token có mặt → fail closed, dependency mapping được test.
- [ ] Public route và allowed CORS preflight không bị nhầm thành protected missing-token request.
- [ ] Gateway giữ Authorization trên inbound và WWW-Authenticate trên outbound.
- [ ] Session/cookie/Basic không bypass khi API có Bearer-only contract.
- [ ] Không có raw tokens, secrets hoặc user identifiers nhạy cảm trong error logs/metrics/traces.
- [ ] Cross-tenant/multi-resource wrong-token case không bị chữa bằng việc bỏ Bearer validation.

## 24. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “HTTP 401 luôn có nghĩa access token hết hạn.” | 401 có thể vì **không có credential**; kiểm tra challenge và request trước. |
| “Missing token đồng nghĩa invalid_token.” | Không có token để xác minh khác token đã gửi nhưng invalid. |
| “Thiếu Bearer thì nên gửi error=invalid_token.” | RFC 6750 khuyến nghị **không có error code** khi không có authentication info. |
| “Chỉ cần body JSON error, không cần header.” | Protected Bearer resource cần `WWW-Authenticate` challenge theo RFC 6750. |
| “WWW-Authenticate chỉ dành cho Basic auth.” | Bearer cũng là HTTP auth scheme, có Bearer challenge. |
| “Có 401 phải đổi sang 403 để Client không login lại.” | Status cần phản ánh nguyên nhân; thiếu authentication thường 401. |
| “Không token mà có scope header thì 403 insufficient_scope.” | Header do Client tự khai không chứng minh auth; scope chỉ kiểm sau token hợp lệ. |
| “No Authorization nghĩa user bị revoke.” | Không có dữ liệu để suy token state. |
| “No Authorization vẫn phải introspect AS để biết user.” | Không có raw token để introspect. |
| “AS down nên missing-token requests trả 503.” | No-token 401 là quyết định có thể thực hiện local ở Bearer-only RS. |
| “Bearer token nghĩa JWT.” | Bearer là usage scheme; token có thể opaque hoặc JWT. |
| “Token opaque không có claim nên không cần audience/scope.” | RS dùng introspection metadata và policy để kiểm tra. |
| “RS introspection Basic secret là Bearer token của Client.” | Hai credentials thuộc hai hop và vai trò khác nhau. |
| “Nếu Client chưa gửi token, RS dùng token từ connection trước.” | Cấm reuse identity/cached principal xuyên requests. |
| “Bearer undefined chính là thiếu header.” | Header đã có một token string literal; validation outcome có thể khác. |
| “Header Bearer không có token được dùng như token rỗng.” | Reject malformed/incomplete request; không fake introspection. |
| “Basic auth header nên được nhận vì cùng user đã login.” | Bearer-only route không tự nhận Basic nếu contract không cho phép. |
| “Spring Security `authenticated()` bảo đảm authentication là Bearer.” | Không nếu route còn mechanism Basic/cookie/session khác. |
| “`permitAll` tạm giúp API hoạt động khi AS down.” | Đây là fail-open security bypass trên protected route. |
| “CORS OPTIONS không có Bearer là bug frontend.” | Preflight thường không có Bearer; CORS và actual request khác nhau. |
| “Chỉ cần permitAll mọi OPTIONS là đủ CORS security.” | Cần origin/method/header policy và bảo vệ actual API. |
| “Một cookie browser luôn thay được Bearer.” | Chỉ khi route có BFF/cookie auth contract riêng. |
| “BFF browser không gửi Bearer nên orders-api phải mở anonymous.” | BFF là OAuth Client, phải gắn Bearer khi gọi downstream RS. |
| “Gateway strip Bearer là lỗi AS.” | Token có thể mất trước khi tới RS; AS chưa được gọi. |
| “Thấy RS no header chứng minh Client không gửi token.” | Cần kiểm tra các proxy/redirect hops đã redact. |
| “Có thể forward Authorization qua mọi redirect.” | Rò credential sang host không tin cậy. |
| “Client có thể gửi Bearer trong URL để sửa lỗi header.” | Query token dễ lộ ở logs/history/referrers; không nên. |
| “Duplicate Authorization headers vô hại.” | Proxy/backend có thể chọn token khác nhau, gây auth confusion. |
| “Có token nhưng wrong audience là missing Bearer.” | Token đã được trình, nhưng không hợp lệ cho RS đó. |
| “Token active nhưng thiếu scope cũng nên 401 invalid_token.” | RFC 6750 dùng 403 insufficient_scope cho thiếu scope phù hợp. |
| “Object khác tenant là insufficient_scope.” | Có thể là domain authorization, 403/404 theo policy. |
| “AS HTTP 401 caller chứng minh user chưa trình Bearer.” | Có thể RS credential sai khi introspect token đã được Client gửi. |
| “Mọi RuntimeException từ introspector tự biến thành HTTP 503.” | Error translation phụ thuộc Spring config/version; cần integration test. |
| “MockMvc opaqueToken() test đủ no-header behavior.” | Helper có thể inject Authentication, bỏ qua Bearer resolver/entrypoint. |
| “API trả 401 là đủ, không cần test no side effects.” | Phải bảo đảm protected service/DB không chạy trước authorization. |
| “Health 200 chứng minh tất cả routes không cần auth.” | Public health route khác protected API. |
| “Rate limiter 429 nghĩa không có Bearer là hợp lệ.” | 429 có thể do layer trước RS; không cấp quyền. |
| “Log full Authorization giúp debug và an toàn vì HTTPS.” | Logs là nơi có thể lộ Bearer credential, phải redact. |
| “Missing Bearer của service-to-service nên sửa bằng service admin token cố định.” | Dùng workload OAuth registration/least privilege đúng AS/RS contract. |
| “Dùng refresh token trực tiếp tại API cũng là Bearer access.” | Refresh token thuộc token endpoint/client grant flow, không phải access-token credential. |
| “Không có Bearer thì có thể suy user từ email/query parameter.” | Client self-asserted identity không được xem là authentication proof. |

## 25. Câu hỏi tự kiểm tra

1. “Bearer token bị thiếu” trong một protected Bearer-only endpoint nghĩa là gì?
2. Phân biệt không có Authorization header với `Authorization: Bearer undefined`.
3. Trong một request không có Bearer, RS có biết token đã expired/revoked không? Vì sao?
4. Một opaque access token được xác minh bằng giao thức nào khi có mặt?
5. Vì sao no-token request thông thường không gọi RFC 7662 introspection?
6. RFC 6750 yêu cầu response header nào khi Bearer protected resource thiếu credentials?
7. Hãy viết response HTTP tối giản đúng cho missing Bearer.
8. `realm` trong Bearer challenge có bắt buộc không?
9. Vì sao không nên thêm `error=invalid_token` khi không có authentication information?
10. Khi Client dùng Basic trên Bearer-only route, challenge có thể như thế nào?
11. Phân biệt 401 missing Bearer, 401 invalid_token và 403 insufficient_scope.
12. Khi nào `invalid_request` theo RFC 6750 phù hợp?
13. Vì sao duplicate Authorization headers có thể dẫn đến parser confusion?
14. Request có Bearer header và query access_token cùng lúc có nguy cơ gì?
15. Vì sao URL query không nên là nơi đặt access token?
16. HTTP auth scheme Bearer có chứng minh token là JWT không?
17. Nếu token có mặt nhưng AS timeout, status/logic nên khác missing token ra sao?
18. AS HTTP 401 do RS caller secret sai có nghĩa gì?
19. Vì sao AS down không nhất thiết khiến no-header request trả 503?
20. Một `BearerTokenResolver` cần xử lý thế nào khi header không có?
21. Vai trò của `BearerTokenAuthenticationFilter` khi không tìm được token là gì?
22. Vì sao route authorization/entry point mới có thể quyết định 401?
23. `BearerTokenAuthenticationEntryPoint` có nhiệm vụ gì?
24. Vì sao `BearerTokenAccessDeniedHandler` liên quan nhiều hơn đến quyền thiếu sau authentication?
25. Một protected API dùng `anyRequest().authenticated()` có thể bị Basic/session bypass thế nào?
26. Tại sao nên có default deny cho routes chưa có policy?
27. Khi nào disable CSRF có thể phù hợp và khi nào là rủi ro?
28. Viết một `MockMvc` test cho no-header → 401 Bearer challenge.
29. Làm sao assert introspector không được gọi trong missing-token test?
30. Vì sao phải assert business controller không được chạy dù đã nhận 401?
31. `MockMvc opaqueToken()` helper không chứng minh những gì?
32. Hãy thiết kế test no header trong lúc AS stub luôn trả 503.
33. Vì sao frontend có thể tạo ra `Authorization: Bearer undefined`?
34. Cách guard token acquisition trong JavaScript trước khi gọi API là gì?
35. Vì sao auto-refresh mỗi khi nhận 401 có thể tạo refresh storm?
36. Tại sao refresh token không được gửi làm Bearer tới Resource Server?
37. Mô tả khác biệt giữa CORS preflight OPTIONS và actual GET có Authorization.
38. Vì sao 401 cho OPTIONS preflight có thể khiến browser chặn actual request?
39. `Access-Control-Allow-Headers: Authorization` và `Access-Control-Expose-Headers: WWW-Authenticate` có vai trò gì?
40. Vì sao `OPTIONS /** permitAll` không thể thay toàn bộ CORS policy?
41. Client gửi token nhưng proxy strip header: RS sẽ thấy gì?
42. Chẩn đoán header bị mất từng hop mà không log raw Bearer thế nào?
43. Vì sao không chuyển Bearer qua arbitrary cross-host redirects?
44. Gateway pre-authentication cần gửi trusted assertion như thế nào để backend không bị spoof?
45. Một browser BFF session request có luôn cần Bearer header không?
46. BFF outbound tới orders-api thiếu Bearer khác browser inbound không Bearer thế nào?
47. Scheduled job thiếu Bearer nên dùng phương thức OAuth nào cho workload?
48. Vì sao không lấy access token của user request trước để gắn cho request kế tiếp?
49. Token orders-api được gửi đến payments-api là lỗi missing hay wrong audience?
50. Khi route chứa tenant ID nhưng thiếu Bearer, tại sao header `X-Tenant-ID` không cấp quyền?
51. Vì sao public health route có thể không cần token nhưng orders-api vẫn phải 401?
52. Nếu protected route trả 302 tới login page cho mobile Client, nên kiểm tra config nào?
53. Khi RS trả 401 nhưng không có `WWW-Authenticate`, đó là regression gì?
54. Khi AS introspection response active:false, có nên retry cùng token không?
55. Khi token đã xác thực nhưng thiếu scope, có nên bắt Client login lại như missing token không?
56. Khi object không thuộc user, vì sao status 403/404 có thể phù hợp hơn Bearer insufficient_scope?
57. Metrics nào giúp phân biệt no-header, malformed header, invalid token và AS unavailable?
58. Vì sao không dùng raw access token làm metric label hoặc error log?
59. Làm sao chống no-token flood mà vẫn giữ Bearer-only authorization?
60. Hãy viết acceptance criteria cho hệ thống orders-api: missing token, Basic-only, Bearer undefined, valid opaque token, expired token, insufficient scope, AS down và CORS preflight.

**Ghi nhớ:** Khi request tới **Bearer-only protected API** không mang access token, Resource Server thông thường phải trả **HTTP 401 với `WWW-Authenticate: Bearer`**. RFC 6750 khuyến nghị **không kèm `error=invalid_token`** nếu request hoàn toàn không có authentication information. Đây là lỗi xảy ra **trước RFC 7662 introspection**, nên **không gọi AS**, không tra token cache cũ, không suy token expired/revoked và không thực thi protected business logic. Hãy phân biệt missing Bearer với **malformed request (invalid_request), token invalid (invalid_token), thiếu scope (insufficient_scope), domain authorization denied và AS unavailable**. Cấu hình Spring Security, CORS, gateway/BFF và OAuth Client phải nhất quán; tuyệt đối không giải quyết missing Bearer bằng `permitAll`, token trong URL hoặc dùng lại principal của request trước.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security and OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
