# 401 Unauthorized: ngữ nghĩa lỗi xác thực trong OAuth 2.0 opaque token Resource Server

**HTTP 401 Unauthorized** là một trong những phản hồi quan trọng nhất của hệ thống xác thực API. Tên trạng thái có chữ *Unauthorized*, nhưng theo **RFC 9110, mục 15.5.2**, ý nghĩa trung tâm của 401 là **request không có credential xác thực hợp lệ cho tài nguyên đích**, không phải lời kết luận rằng mọi quyền nghiệp vụ đều đã bị từ chối. Với API dùng **OAuth 2.0 Bearer token**, RFC 6750 còn quy định cách biểu diễn thử thách xác thực bằng header `WWW-Authenticate` và phân biệt `invalid_token` với `invalid_request`, `insufficient_scope`.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, access token là một chuỗi **opaque**: client và Resource Server (RS) không nên suy nội dung bảo mật từ cấu trúc token. RS thường xác minh token bằng **RFC 7662 Token Introspection** tại **Authorization Server (AS)**. Phân biệt 401 ở **đường Client → RS** với 401 ở **đường RS → AS** là điểm quyết định: **AS HTTP 401 do credential introspection của RS sai không chứng minh access token do client gửi bị thu hồi**.

Bài thuộc chương **Error semantics**, chủ đề trực tiếp **401 Unauthorized**, với trọng tâm: ý nghĩa HTTP và Bearer challenge, cách Spring Security xử lý token không hợp lệ, phân biệt 400/401/403/503, cách viết `AuthenticationEntryPoint`, test AS stub và các tình huống mạng/cache/revocation/DPoP/mTLS. Các mã Java là ví dụ cho **Spring Security Servlet/MVC** và cần được kiểm thử theo phiên bản Spring Security/Spring Boot của dự án.

> **Quy tắc an ninh:** Chỉ trả `401 invalid_token` khi **không công nhận credential Bearer cho resource** theo bằng chứng xác minh/policy. **Không biến AS timeout, lỗi TLS hay credential introspection của chính RS thành kết luận “token người dùng đã hết hạn”**. Dù phản hồi công khai khác nhau, khi không có bằng chứng token hợp lệ thì **không tạo `Authentication` và không cho vào API**.

## 1. HTTP 401 thực sự có nghĩa gì?

RFC 9110 phân biệt:

- **`401 Unauthorized`**: request thiếu credential xác thực hợp lệ cho target resource; server tạo 401 **MUST gửi `WWW-Authenticate`** chứa ít nhất một challenge áp dụng được cho target resource.
- **`403 Forbidden`**: server hiểu request nhưng từ chối thực hiện; nếu đã có credential, nó có thể không đủ **quyền**. Lặp lại y nguyên credential thường không giải quyết được.
- **`400 Bad Request`**: request sai cú pháp/định dạng hoặc bị từ chối do lỗi phía client.
- **`407 Proxy Authentication Required`**: yêu cầu credential để **xác thực với proxy**, dùng `Proxy-Authenticate`, không phải xác thực user với RS.

Ví dụ 401 cơ bản:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
Content-Length: 0
```

**“Unauthorized” không đồng nghĩa “người dùng đã đăng nhập nhưng không có role”**. Khi đã xác thực thành công và thiếu `orders.read`, phản hồi đúng thường là **403**, không phải 401. Một API nhận **opaque token** vẫn dùng ngữ nghĩa HTTP/Bearer như API dùng JWT; khác biệt là **cách xác minh token**.

## 2. Bearer authentication challenge: vai trò của `WWW-Authenticate`

Theo **RFC 6750, mục 3**, Resource Server dùng **Bearer authentication scheme** trong `WWW-Authenticate` khi request không có hoặc không thể dùng credential Bearer phù hợp.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Ở đây:

| Thành phần | Ý nghĩa | Có phải access token không? |
| --- | --- | --- |
| `401` | Yêu cầu credential xác thực hợp lệ | Không |
| `WWW-Authenticate` | Server công bố authentication challenge | Không |
| `Bearer` | Scheme dành cho bearer access token | Không |
| `realm="orders-api"` | Phạm vi bảo vệ để client/người đọc nhận biết resource | Không |
| `error="invalid_token"` | Loại lỗi theo RFC 6750 khi token không hợp lệ | Không |
| `error_description` | Diễn giải tùy chọn, không nên lộ thông tin nhạy cảm | Không |
| `error_uri` | URI tài liệu công khai nếu sử dụng | Không |

**`realm` không phải OAuth `aud` hay `scope`**. Nó không thể thay thế kiểm audience. RS có thể dùng một realm ổn định cho nhiều routes; không được suy “token đúng audience” chỉ vì realm hiển thị đúng.

Một **401 đúng HTTP semantics** cần `WWW-Authenticate`. JSON body có `{"error":"unauthorized"}` **không thay thế challenge**; client/gateway có thể cần header này để diễn giải trạng thái xác thực.

## 3. Không có Bearer token: 401 nhưng không đính `invalid_token`

Request thiếu thông tin xác thực:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

**RFC 6750 mục 3.1: nếu request không có thông tin xác thực**, hoặc sử dụng phương thức không được hỗ trợ, RS **SHOULD NOT thêm error code hoặc error information**. Vì vậy, **không nên** trả `error="invalid_token"` cho một request đơn giản chưa gửi token.

Điều này có ba lợi ích:

1. **Ngữ nghĩa:** không thể gọi một token “invalid” nếu chưa có token để kiểm.
2. **Tương thích:** client phân biệt cần gắn Bearer credential với cần thay token đã gửi.
3. **Privacy:** tránh tiết lộ policy/quyết định nội bộ khi chưa xác thực.

**Ngoại lệ nghiệp vụ:** public routes như `/health/liveness` được cấu hình `permitAll()` có thể trả 200 mà không cần token. Đây không phải “bỏ qua 401” cho protected API; cần phân biệt rõ security matcher theo route.

## 4. Bearer token được gửi nhưng không hợp lệ: `401 invalid_token`

Các nguyên nhân thường khiến RS **không công nhận** token cho resource:

- AS xác nhận `active:false` qua introspection.
- Token hết hạn hoặc chưa hợp lệ theo token validity policy.
- Token đã bị thu hồi và trạng thái thu hồi được AS phản ánh.
- Token không tồn tại, bị hủy hoặc không được issuer/RS chấp nhận.
- Token có `aud` không chứa Resource Server đích; RS áp audience policy.
- Token không thỏa binding/profile bắt buộc được xử lý như credential không hợp lệ theo kiến trúc.

Ví dụ:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_test_expired_T1

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

RFC 6750 quy định `invalid_token` cho access token đã hết hạn, bị revoke, sai định dạng hoặc không hợp lệ theo ngữ cảnh; RS **SHOULD** dùng HTTP 401. **Không cần** công bố lý do cụ thể như token ID, subject, trạng thái grant hoặc thời điểm revoke.

**`invalid_token` là một error value trong Bearer challenge, không phải một HTTP status riêng.** Header `WWW-Authenticate` và status 401 là hai lớp bổ sung nhau.

## 5. Ma trận trạng thái: 400, 401, 403, 404, 407, 429 và 503

| Tình huống | HTTP gợi ý | Bearer error / xử lý | Vì sao |
| --- | --- | --- | --- |
| Không credential trên protected endpoint | **401** | `WWW-Authenticate: Bearer`, thường không `error` | Thiếu xác thực |
| Token bị AS trả `active:false` | **401** | `invalid_token` | Credential không được công nhận |
| Token có `aud` sai resource | **401** thường dùng | `invalid_token` theo RS admission policy | Credential không dành cho RS |
| Access token hết hạn/đã revoke | **401** | `invalid_token` | Token không active |
| Request có hai cơ chế cung cấp token | **400** thường dùng | `invalid_request` | Request malformed/ambiguous |
| Duplicate `Authorization` với nhiều credential | **400** theo strict resolver | `invalid_request` | Không chọn first/last token |
| Authenticated, không có `orders.read` | **403** | `insufficient_scope` khi có Bearer challenge | Thiếu quyền OAuth operation |
| Authenticated, scope đúng nhưng order khác tenant | **403/404** | Domain policy, không giả token invalid | Quyền tài nguyên nghiệp vụ |
| Proxy cần credential riêng | **407** | `Proxy-Authenticate` | Khác target RS |
| RS quota/rate limit | **429** | App rate limiting, `Retry-After` khi hợp lệ | Không nhất thiết token sai |
| AS introspection HTTP 401 do RS secret sai | **5xx/503** ở RS theo custom mapping | Không dùng `invalid_token` cho user token | RS không xác minh được |
| AS timeout/TLS/503 và không có cache hợp lệ | **503** theo custom policy | `verification_unavailable` là mã ứng dụng | Không có kết luận token |
| Lỗi lập trình trong custom converter | **500** phù hợp | Alert/redact, không mask thành `invalid_token` | Bug hệ thống |

**Những HTTP status trên không tự sinh chính xác trong mọi Spring Security version.** Đây là **mô hình quyết định cần triển khai và test**, đặc biệt đối với 503 và việc phân biệt 400 `invalid_request` với 401 `invalid_token`.

## 6. Sơ đồ quyết định authentication khác authorization

```mermaid
flowchart TD
    R["Request vào protected endpoint"] --> C{"Bearer credential hiện diện và rõ ràng?"}
    C -- "Không có" --> E1["401 Bearer challenge\nthường không error code"]
    C -- "Malformed/ambiguous" --> E2["400 invalid_request\nstrict resolver policy"]
    C -- "Có" --> AS{"AS introspection có kết luận tin cậy?"}
    AS -- "AS unavailable" --> E3["Không tạo Authentication\n503 theo dependency error handler"]
    AS -- "active=false" --> E4["401 invalid_token"]
    AS -- "active=true" --> V{"aud/issuer/exp/binding hợp lệ?"}
    V -- "Không" --> E4
    V -- "Có" --> AU{"Có scope/authority cần thiết?"}
    AU -- "Không" --> E5["403 insufficient_scope"]
    AU -- "Có" --> O{"Được phép truy cập object/tenant?"}
    O -- "Không" --> E6["403 hoặc 404 theo domain policy"]
    O -- "Có" --> OK["Business handler thực thi"]
```

**401 thường thuộc giai đoạn authentication/token admission; 403 thuộc authorization**. Không biến mọi `AccessDeniedException` thành 401 chỉ để client thử refresh token. Không biến AS outage thành `active:false` để “giảm số lượng 503”.

## 7. 401 trong opaque-token flow: từ HTTP header đến introspection

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    C->>F: GET /orders; Authorization Bearer T
    F->>P: BearerTokenAuthenticationToken(T)
    P->>I: introspect(T)
    I->>AS: POST /introspect; RS caller credential
    alt AS công nhận T
        AS-->>I: 200 active=true, aud, scope, exp
        I-->>P: OAuth2AuthenticatedPrincipal
        P-->>F: BearerTokenAuthentication
        F->>F: SecurityContext, tiếp tục authorization
    else T không active
        AS-->>I: 200 {"active":false}
        I--xP: BadOpaqueTokenException
        P--xF: InvalidBearerTokenException
        F-->>C: 401 + Bearer invalid_token
    else Không xác minh được vì AS hạ tầng lỗi
        AS--xI: timeout/5xx/TLS/RS-caller-auth failure
        I--xP: OAuth2IntrospectionException
        P--xF: AuthenticationServiceException
        F-->>C: 503 nếu custom error mapping đã cấu hình
    end
```

**Lưu ý:** sơ đồ diễn tả pipeline Spring Security Servlet **theo behavior tiêu biểu**; mỗi phiên bản/filter chain có thể bao gói exceptions khác nhau. **Một `401` quan sát được ở client không tự nói được chính xác lỗi đến từ dòng nào** — cần correlation ID/metrics đã redact để xác định.

## 8. RFC 7662: `active:false` không phải “AS trả HTTP 401”

RS introspect token T bằng HTTP:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_test_T1&token_type_hint=access_token
```

AS có thể trả cho token **active**:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"sub":"user-42","aud":"orders-api","scope":"orders.read"}
```

AS có thể trả cho token **inactive**:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**RFC 7662 mục 2.2 yêu cầu** truy vấn introspection hợp lệ và đã được xác thực trả `active:false` khi token inactive, không tồn tại ở AS đó, hoặc caller không được phép introspect token cụ thể. AS **SHOULD NOT** tiết lộ thêm nguyên nhân.

Do đó:

- **AS HTTP 200 không chứng minh token active.** Phải kiểm **Boolean `active`** trong response.
- **AS `active:false` dẫn tới RS từ chối credential**, thông thường **RS HTTP 401 `invalid_token`**.
- **AS HTTP 401** là tình huống khác: thường credential **RS dùng để gọi introspection** bị từ chối, không phải kết luận về token người dùng.

**Không dùng `if (asHttpStatus == 200) allow()`**, cũng không dùng `if (asHttpStatus != 200) invalid_user_token()`.

## 9. AS HTTP 401 và RS HTTP 401: hai bên khác nhau hoàn toàn

So sánh:

| Đường đi | Credential ở header | Vì sao có thể nhận 401? | Ý nghĩa đúng |
| --- | --- | --- | --- |
| **Client → Orders RS** | `Authorization: Bearer T_USER` | T_USER bị từ chối hoặc thiếu | OAuth client cần credential hợp lệ cho Orders |
| **Orders RS → AS /introspect** | `Authorization: Basic ...` hoặc bearer/mTLS theo AS contract | **RS caller secret/cert/quyền sai** | RS không thể xác minh T_USER |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer T_USER (chưa rõ có active?)
    RS->>AS: POST introspect T_USER; Basic RS_SECRET
    AS-->>RS: HTTP 401 (RS credential invalid)
    Note over RS: Không có bằng chứng rằng T_USER invalid
    RS-->>C: 503 verification_unavailable (custom mapping)
```

RFC 7662 mục 2.3 mô tả **AS trả HTTP 401** nếu RS dùng OAuth client credentials không hợp lệ; nếu dùng Bearer để gọi introspection nhưng token đó sai/thiếu quyền cũng có 401. **Không ép OAuth client đăng nhập lại chỉ vì RS introspection secret vừa rotate sai**.

**Đội vận hành** nên kiểm secret manager, client registration, mTLS certificate, AS introspection permission và configuration rollout. **Client** không thể sửa lỗi này bằng cách refresh access token người dùng.

## 10. Expired, revoked, unknown và out-of-scope: cùng `invalid_token` công khai

Một token opaque có thể không được AS công nhận vì nhiều nguyên nhân:

| Tình trạng nội bộ | AS introspection thường trả | RS → client |
| --- | --- | --- |
| Access token đã hết hạn | `active:false` | 401 `invalid_token` |
| Token bị revoke | `active:false` | 401 `invalid_token` |
| Token không tồn tại | `active:false` | 401 `invalid_token` |
| RS caller không được introspect token đó | `active:false` theo RFC 7662 khi query hợp lệ | 401 `invalid_token` |
| Grant/refresh family bị thu hồi và AS làm access token inactive | `active:false` | 401 `invalid_token` |
| Token valid nhưng không dành cho RS (audience) | `active:false` theo AS policy **hoặc** active=true + aud khác | RS từ chối, thường 401 |

**Không cung cấp `error_description="revoked user-42 at 10:05"` cho client**. Điều này lộ token state/identity và tạo điều kiện enumeration. Khi cần client biết “token có dùng được không”, **`invalid_token` đã đủ**.

**RFC 7009 revocation endpoint không giống introspection**: revocation request HTTP 200 có thể trả ngay cả khi token không tồn tại, nhằm tránh lộ trạng thái. Không suy “revoke 200 nghĩa là trước đó token active”.

## 11. Wrong audience và wrong issuer: tại sao thường trả 401

Ví dụ AS báo:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "billing-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

**Orders RS không được chấp nhận** token này, dù `active:true` và scope có chữ `orders.read`: `aud` nói token dành cho **Billing**. Theo RS token-level admission policy, từ chối với `BadOpaqueTokenException`/`InvalidBearerTokenException` và **401 `invalid_token`** là cách thiết kế phổ biến.

**Phân biệt:**

- **Audience sai:** credential **không hợp lệ cho target resource** → thường 401.
- **Scope thiếu:** credential **hợp lệ cho target resource**, nhưng thiếu quyền thao tác → thường 403.
- **Object ownership sai:** credential và scope đúng nhưng không có quyền trên object → 403 hoặc 404 theo policy.

**Issuer:** opaque token không cung cấp issuer tự xác minh bằng cách đọc payload. AS routing phải đến từ **trusted configuration/namespace**, không `X-Issuer` do client gửi. Nếu không xác định được AS có thẩm quyền, **không thử token tại mọi AS**, và không tự kết luận một AS bất kỳ trả `active:false` nghĩa là token revoked ở toàn hệ thống.

## 12. Authenticated nhưng thiếu scope: `403 insufficient_scope`, không phải 401

Một token có:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "sub": "user-42"
}
```

Request:

```http
POST /api/orders/42/approve HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_test_order_read_T1
Content-Type: application/json

{"approved":true}
```

Nếu operation cần `orders.approve`, credential vẫn được **xác thực** nhưng **không được phép** thực hiện operation:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.approve"
Cache-Control: no-store
```

Theo RFC 6750 mục 3.1, `insufficient_scope` thuộc trường hợp token không có mức quyền yêu cầu; RS **SHOULD** trả **403** và **MAY** đính `scope` cần thiết. Không bắt client refresh cùng token rồi thử lại vô hạn: client có thể cần **authorization grant mới** với scope được AS/owner phê duyệt.

**`hasRole` và `hasAuthority` là quy tắc ứng dụng**, không phải trạng thái `active` của token. Nếu scope mapping sai hoặc route chỉ kiểm `authenticated()`, API có thể cho phép thiếu scope; kiểm định bằng negative tests.

## 13. Request malformed: khi nào `400 invalid_request` phù hợp hơn 401?

**RFC 6750 mục 3.1: `invalid_request`** áp dụng cho request thiếu parameter bắt buộc, parameter không hỗ trợ, lặp parameter, dùng nhiều cách gửi access token hoặc malformed theo giao thức. `invalid_request` **SHOULD** tương ứng HTTP **400 Bad Request**.

Ví dụ nhiều nguồn token:

```http
GET /api/orders/42?access_token=opq_test_B HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_test_A
```

Hoặc hai field:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_test_A
Authorization: Bearer opq_test_B
```

**Chính sách bảo mật khuyến nghị:** reject mọi request có **nhiều `Authorization` fields**, kể cả hai giá trị trùng, và không lựa chọn “first wins”, “last wins” hoặc comma-split. Một số proxy có thể gộp field trước khi Servlet nhận được, nên kiểm cả gateway/HTTP server. **Status 400 hay một Bearer error khác phụ thuộc strict resolver đã triển khai**; không coi đây là hành vi mặc định bất biến của mọi Spring version.

**Không nên dùng access token trong URI query**: RFC 6750 mục 2.3 nêu rủi ro và **SHOULD NOT** dùng trừ khi không có phương thức khác; RFC 9700 khuyến nghị tránh bearer token qua query do logging/history/referrer leakage. Với API hiện đại, dùng `Authorization` header qua HTTPS.

## 14. Các tham số challenge phải được escape và có giới hạn tiết lộ

RFC 6750 định nghĩa các thuộc tính:

| Thuộc tính | Đặc điểm | Lưu ý an ninh |
| --- | --- | --- |
| `realm` | Chuỗi định danh phạm vi bảo vệ | Không dùng untrusted Host để ghép |
| `scope` | Chuỗi scope cần thiết (thường khi `insufficient_scope`) | Không công bố internal role/tenant policy trái phép |
| `error` | `invalid_request`, `invalid_token`, `insufficient_scope` | Không dùng exception class name làm error |
| `error_description` | Giải thích ngắn tùy chọn | Không đưa raw token, `sub`, AS response |
| `error_uri` | URL tài liệu công khai tùy chọn | Dùng URI HTTPS cố định, không reflection input |

Ví dụ **ổn định và ít thông tin**:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_token","request_id":"req-demo-123"}
```

Đây là **API contract minh họa**: JSON body là tùy chọn và phải nhất quán với header, không phải trường bắt buộc của RFC 6750.

### Tránh header injection

- **Không** nối trực tiếp exception `getMessage()`, user input, host header hay token string vào `WWW-Authenticate`.
- **Không** gửi CR/LF hoặc dấu quote từ dữ liệu ngoài mà chưa escape.
- `realm`, `error`, `error_description` phải tuân thủ **allowed characters/quoted-string grammar** của RFC 6750; dùng API framework hoặc giá trị cố định thay vì tự xây parser/string.
- Không để lỗi public mô tả nguyên nhân “token belongs to tenant-B” hoặc “grant revoked by admin-A”.
- Một số request không có Bearer token **không nên có error information** theo `SHOULD NOT` của RFC 6750.

## 15. 401 qua proxy, gateway, CDN và CORS: điều dễ bị bỏ sót

Một request có thể đi:

```mermaid
flowchart LR
    BROWSER["Browser/mobile client"] --> CDN["CDN/Edge proxy"]
    CDN --> GW["API gateway"]
    GW --> RS["Spring Resource Server"]
    RS --> AS["Authorization Server"]
    RS -- "401 + WWW-Authenticate" --> GW
    GW --> CDN
    CDN --> BROWSER
```

**Kiểm thử theo hop:**

1. Gateway/CDN không bỏ `WWW-Authenticate` ở 401, không tự chuyển 401 thành 302 redirect login khi API contract là Bearer.
2. Nếu API cross-origin cần JavaScript **đọc `WWW-Authenticate`**, có thể cần CORS `Access-Control-Expose-Headers: WWW-Authenticate` theo browser/credential policy; 401 challenge **không** đồng nghĩa được đọc tự động bởi JS.
3. Không cache một 401 theo user/token sai trong shared CDN rồi trả cho client khác. `Cache-Control: no-store` là lựa chọn thận trọng cho authentication errors có thể chứa metadata.
4. Reverse proxy không chọn một trong các duplicate `Authorization` headers theo cách khác backend.
5. Cookie-based browser sessions/CSRF và Bearer-only APIs có semantic khác; không dùng 401 của Bearer làm cớ tắt CSRF bừa.
6. Khi gateway tự xác thực rồi chuyển identity assertion, backend cần **kênh/ chữ ký/ audience** đáng tin, không chấp nhận `X-Authenticated-User` tự khai.

**401 và 407 không thay nhau**. Proxy auth dùng `407 + Proxy-Authenticate` và `Proxy-Authorization`. Target RS dùng `401 + WWW-Authenticate` và `Authorization`. Thay sai có thể làm client gửi credential đến sai hop.

## 16. Spring Security Servlet: những lớp thực sự xử lý 401

Pipeline tiêu biểu:

```text
HTTP Authorization: Bearer T
     |
     v
BearerTokenAuthenticationFilter
     |
     +-> BearerTokenResolver (parse token / invalid_request)
     |
     v
BearerTokenAuthenticationToken
     |
     v
OpaqueTokenAuthenticationProvider
     |
     v
OpaqueTokenIntrospector -> AS RFC 7662
     |
     +-> BadOpaqueTokenException -> InvalidBearerTokenException
     +-> OAuth2IntrospectionException khác -> AuthenticationServiceException
     |
     v
BearerTokenAuthentication, OAuth2AuthenticatedPrincipal, SCOPE_...
     |
     v
SecurityContext + authorizeHttpRequests / Method Security
     |
     +-> AuthenticationEntryPoint: authentication chưa đạt
     +-> AccessDeniedHandler: đã authenticated nhưng thiếu quyền
```

| Class/interface | Vai trò |
| --- | --- |
| `BearerTokenAuthenticationFilter` | Lấy Bearer credential và gọi AuthenticationManager |
| `DefaultBearerTokenResolver` | Đọc header và áp các quy tắc Bearer token transport |
| `OpaqueTokenAuthenticationProvider` | Gọi introspector và dựng Authentication khi verified |
| `OpaqueTokenIntrospector` | Xác minh token qua AS hoặc nguồn đáng tin |
| `OAuth2AuthenticatedPrincipal` | Attributes/authorities đã xác minh |
| `BadOpaqueTokenException` | Token opaque bị từ chối theo introspector/policy |
| `InvalidBearerTokenException` | Authentication failure dành cho invalid bearer credential |
| `AuthenticationServiceException` | Hệ thống xác minh gặp lỗi, không phải verdict token invalid |
| `BearerTokenAuthenticationEntryPoint` | Sinh Bearer authentication challenge |
| `BearerTokenAccessDeniedHandler` | Hỗ trợ Bearer insufficient-scope response khi authorization từ chối |

**Không mặc định controller xử lý 401**. Security filters chạy trước controller, nên `@ControllerAdvice` thường **không bắt trực tiếp** lỗi từ authentication filter. Entry point/failure handler mới là nơi tùy biến HTTP failure semantics.

## 17. Exception hierarchy: token invalid khác verification unavailable

Trong Spring Security, `BadOpaqueTokenException` là **subclass** của `OAuth2IntrospectionException`. `OpaqueTokenAuthenticationProvider` ở những phiên bản hiện đại chuyển:

```java
// Pseudocode diễn giải logic của provider, không phải bản sao source.
try {
    OAuth2AuthenticatedPrincipal p = introspector.introspect(token);
    return buildBearerAuthentication(p, token);
} catch (BadOpaqueTokenException invalid) {
    throw new InvalidBearerTokenException("Invalid bearer token", invalid);
} catch (OAuth2IntrospectionException unavailable) {
    throw new AuthenticationServiceException(
        "Access token verification unavailable", unavailable);
}
```

**Đúng thứ tự catch:** bắt `BadOpaqueTokenException` **trước** `OAuth2IntrospectionException` vì parent bao gồm subclass.

| Exception được custom introspector ném | Được hiểu là | Phản hồi cần thiết kế |
| --- | --- | --- |
| `BadOpaqueTokenException` | Token không được công nhận **cho RS hiện tại** | Authentication failure → thường 401 `invalid_token` |
| `OAuth2IntrospectionException` khác | Không xác minh được do AS/HTTP/schema | Không cấp quyền; có thể custom 503 |
| `CallNotPermittedException` từ circuit breaker | Phụ thuộc đang bị breaker ngắt | Wrap thành verification unavailable, không làm token invalid |
| `DataAccessException` từ Redis cache | Cache không khả dụng | Gọi AS trực tiếp nếu cache chỉ optimization; nếu không thể verify thì fail-closed |
| `AccessDeniedException` sau authentication | Thiếu quyền operation | Thường 403, không đổi thành 401 |
| `NullPointerException` từ custom converter | Bug phần mềm | Không cấp quyền; alert 5xx, không đánh tráo token state |

**Không viết đoạn code sau**:

```java
// SAI: timeout của AS biến thành invalid user token.
try {
    return delegate.introspect(token);
} catch (Exception anyFailure) {
    throw new BadOpaqueTokenException("token expired");
}
```

Nó làm client bị logout/refresh oan, che mất sự cố AS và có thể tạo negative cache sai. **Ngược lại cũng sai**: bắt `BadOpaqueTokenException` rồi tạo principal mặc định để “giữ dịch vụ hoạt động”.

## 18. Cấu hình Spring Boot Resource Server opaque token tối thiểu

Ví dụ `application.yml` cho `orders-api`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
app:
  security:
    expected-audience: orders-api
```

**Phải phân biệt:**

- `Authorization: Bearer T_USER` ở **client → Orders RS**.
- `client-id`/`client-secret` trong YAML là credential **Orders RS → AS introspection**.
- `client_id=sales-portal` trong AS metadata của token là **OAuth client được cấp token**, không tự bằng RS caller ID.

Spring Boot/Spring Security có thể cấu hình `SpringOpaqueTokenIntrospector` từ các properties này để gọi AS qua HTTPS. Nó kiểm `active`, rồi ánh xạ scope thành `SCOPE_...` theo default behavior. **Không suy rằng cấu hình cơ bản tự kiểm exact audience theo policy ứng dụng**; phải thêm guard hoặc validation tương ứng.

**Bảo vệ secret:** inject từ environment/secret manager, hỗ trợ rotate, xác minh TLS hostname/truststore, không ghi Basic header/token trong debug logs. AS client-authentication failure không nên trở thành Bearer 401 cho user.

## 19. SecurityFilterChain: protected routes, default deny và scope checks

Ví dụ Spring Security Servlet:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            // Chỉ phù hợp với Bearer-only API không dùng browser cookie auth.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
```

### Kỳ vọng khi test

1. GET `/api/orders/42` không Bearer → **401 + Bearer challenge**.
2. GET với token `active:false` → **401 `invalid_token`**.
3. GET với token `active:true`, đúng `aud` nhưng thiếu `orders.read` → **403**.
4. POST với token chỉ có `orders.read` → **403**.
5. GET/POST với đúng scope nhưng khác owner/tenant → **403/404** theo policy dịch vụ.
6. `/health/liveness` không phải protected endpoint → không đòi Bearer token.
7. Path không rõ policy → **deny all**, không `permitAll()` mặc định.

**Chú ý:** `csrf.disable()` là **lựa chọn theo kiến trúc** Bearer-only. Với BFF/session-cookie authentication vẫn cần kiểm CSRF. `anyRequest().denyAll()` giúp ngăn route mới vô tình lộ dữ liệu, nhưng authorization đầy đủ còn cần kiểm object/tenant tại service/database.

## 20. Custom introspector: biến wrong audience thành credential bị từ chối

Spring Security có thể mặc định chấp nhận `active:true` mà chưa áp một audience policy riêng. Để đảm bảo token Billing không được dùng tại Orders, thêm một decorator:

```java
package example.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("expected audience required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate tự xác minh active/token qua AS.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        if (verified == null || !matches(verified.getAttribute("aud"))) {
            throw new BadOpaqueTokenException("Invalid token for resource");
        }
        return verified;
    }

    private boolean matches(Object rawAudience) {
        if (rawAudience instanceof String value) {
            return expectedAudience.equals(value);
        }
        if (rawAudience instanceof Collection<?> values && !values.isEmpty()) {
            // Không chấp nhận collection chứa object/number/null không hợp lệ.
            for (Object value : values) {
                if (!(value instanceof String s) || s.isBlank()) {
                    return false;
                }
            }
            return values.contains(expectedAudience);
        }
        return false;
    }
}
```

**Chủ đích của `BadOpaqueTokenException` ở đây**: token đã qua introspection nhưng **không được chấp nhận làm credential cho Orders API**, nên phù hợp nhóm 401 invalid token for resource.

**Điểm cần kiểm:**

- `aud` missing/unknown schema → **fail closed**, không suy từ HTTP Host/request header.
- So **exact match**, không `contains("orders-api")` với string.
- AS timeout từ `delegate` phải **propagate nguyên loại lỗi verification**, không biến thành wrong-audience 401.
- Nếu AS giới hạn metadata theo introspection caller, expected audience phải có **contract** rõ; không tự đi hỏi AS khác để kiếm `aud` khớp.
- Nếu RS cần `cnf`, issuer, `exp`, principal type, kiểm thêm ở các lớp thích hợp; audience không thay thế các kiểm tra đó.

## 21. Bean wiring: giữ đúng AS delegate và audience policy

Một cấu hình minh họa trên **Spring Security 6.5+/7.x** (đối chiếu API builder với phiên bản dự án):

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${app.security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector asDelegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();
        return new AudienceCheckingIntrospector(
            asDelegate, expectedAudience);
    }
}
```

**Không tạo thêm một `OpaqueTokenIntrospector` bean khác** rồi để Spring dùng nhầm delegate chưa kiểm audience. Nếu `SecurityFilterChain` sử dụng `opaqueToken(... introspector(other))` hoặc có nhiều chains, bean mặc định có thể không được dùng. **Integration test bằng Bearer HTTP thật** là cách xác minh wiring.

Một số Spring Security bản cũ dùng constructor/client khác thay vì `withIntrospectionUri(...)`; không nâng version chỉ để code ví dụ compile khi BOM dự án chưa cho phép. Spring WebFlux dùng reactive pipeline khác.

## 22. AuthenticationEntryPoint: 401 an toàn và phân luồng 503

Trong Spring Security, `BearerTokenAuthenticationEntryPoint` có thể tạo `WWW-Authenticate` dựa trên `AuthenticationException`/`OAuth2Error`. Khi muốn AS outage trả **503** thay vì bị hiểu nhầm là token invalid, dùng entry point tách lỗi:

```java
package example.security;

import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.web.AuthenticationEntryPoint;

@Configuration
class AuthenticationErrorConfiguration {

    @Bean
    AuthenticationEntryPoint apiAuthenticationEntryPoint() {
        AuthenticationEntryPoint bearer =
            new BearerTokenAuthenticationEntryPoint();

        return (request, response, failure) -> {
            if (failure instanceof AuthenticationServiceException) {
                // Có AS/caller/network failure, không có verdict user token.
                response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                response.setContentType("application/json");
                response.setCharacterEncoding("UTF-8");
                response.setHeader("Cache-Control", "no-store");
                response.getWriter().write(
                    "{\"error\":\"verification_unavailable\"}");
                return;
            }
            // Missing credentials hoặc InvalidBearerTokenException:
            // để Spring Security tạo Bearer challenge phù hợp.
            bearer.commence(request, response, failure);
        };
    }
}
```

Gắn vào **đúng Resource Server filter chain**:

```java
@Bean
SecurityFilterChain apiWithErrors(
        HttpSecurity http, AuthenticationEntryPoint apiAuthenticationEntryPoint)
        throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .authenticationEntryPoint(apiAuthenticationEntryPoint)
            .opaqueToken(Customizer.withDefaults()));
    return http.build();
}
```

**Hai ví dụ `SecurityFilterChain` ở mục 19 và mục này là *phương án thay thế*, không được copy nguyên cả hai thành competing chains cho cùng paths.** Chọn một chain hoàn chỉnh, gộp security matchers, CSRF/session management và custom entry point.

**Quan trọng:** custom error handler trên chỉ xử lý `AuthenticationServiceException` khi nó thực sự đến entry point. Spring Security version, filter-order, failure handler và một số exception types có thể làm đường đi khác. **Phải fault-test** AS timeout/401 caller/5xx: không được mặc định khẳng định mọi lỗi sẽ tự trả 503. Không echo `failure.getMessage()`, stack trace hoặc AS response vào body.

## 23. AccessDeniedHandler: khi nào dùng 403 thay vì entry point 401?

`AuthenticationEntryPoint` và `AccessDeniedHandler` là **hai phần khác nhau**:

| Thành phần | Được gọi khi | Ví dụ |
| --- | --- | --- |
| **AuthenticationEntryPoint** | Request chưa có authentication hợp lệ hoặc authentication failure được route đến nó | Missing token, `invalid_token`, hoặc custom dependency error |
| **AccessDeniedHandler** | Caller đã authenticated nhưng authorization từ chối | Thiếu `SCOPE_orders.read` |
| **Domain authorization** | Business object/tenant policy từ chối | Token hợp lệ không được xem order khác |

Spring Security cung cấp `BearerTokenAccessDeniedHandler` để hỗ trợ Bearer RFC 6750 `insufficient_scope` trong điều kiện phù hợp.

```java
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.access.AccessDeniedHandler;

AccessDeniedHandler denied = new BearerTokenAccessDeniedHandler();
```

Đoạn trên chỉ khởi tạo handler. Nếu muốn custom handler, gắn vào security chain và kiểm **response 403 cùng `WWW-Authenticate`**:

```java
http.exceptionHandling(errors ->
    errors.accessDeniedHandler(denied));
```

**Đừng tự giả định** handler biết chính xác scope nào thiếu để điền `scope="orders.read"`; tùy context và exception, framework có thể chỉ trả `insufficient_scope` hoặc 403. Nếu contract muốn công bố required scope, phải có cơ chế đáng tin map route→scope và kiểm không làm lộ internal policy.

**Một response 403 không nhất thiết có Bearer error**: object/tenant-denied không phải cùng một lỗi với `insufficient_scope`, dù đều trả 403.

## 24. Vì sao login lại, refresh token và retry sau 401 cần chính sách riêng?

Khi client nhận:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Nó **có thể** thử lấy access token mới qua refresh-token grant hoặc authorization flow **nếu được phép**. Nhưng:

1. **Không retry vô hạn** cùng token bị từ chối; chỉ có thể thử lại với credential khác/đã làm mới.
2. Đảm bảo **single-flight refresh** giữa nhiều requests của cùng client để tránh rotation race và `invalid_grant`.
3. Không giả định 401 luôn do **expired token**: token có thể sai audience, revoke, issuer hoặc client đã dùng sai API.
4. Nếu AS đã revoke grant/refresh-token family, refresh token cũng có thể không dùng được; phải xử lý theo flow chính thức, không “restore” cached refresh token cũ.
5. Nếu token sai audience, cần **xin token đúng target resource** (ví dụ RFC 8707 Resource Indicators) theo AS policy, không chỉ lặp refresh với cùng audience sai.
6. Nếu 403 `insufficient_scope`, thường cần **quyền mới được AS/user phê duyệt**, không tự retry refresh cùng grant.
7. Nếu 503 `verification_unavailable`, **không** ép user login lại; áp retry/backoff giới hạn và thông báo sự cố.
8. Với POST/PUT/payment, không tự retry unsafe operation nếu thiếu idempotency contract và chưa biết request đã được thực thi chưa.

### Client state machine gợi ý

```mermaid
stateDiagram-v2
    [*] --> REQUEST
    REQUEST --> SUCCESS: 2xx
    REQUEST --> GET_TOKEN: 401 missing credential
    REQUEST --> MAY_REFRESH: 401 invalid_token
    REQUEST --> NEED_SCOPE: 403 insufficient_scope
    REQUEST --> BACKOFF: 503 verification_unavailable
    MAY_REFRESH --> REQUEST: new token acquired; retry at most once
    MAY_REFRESH --> AUTH_FLOW: refresh rejected / grant revoked
    NEED_SCOPE --> AUTH_FLOW: request authorization if permitted
    BACKOFF --> REQUEST: only bounded retry with deadline
    GET_TOKEN --> AUTH_FLOW: no usable credentials
    AUTH_FLOW --> REQUEST: new authorized token
    SUCCESS --> [*]
```

**Không đưa raw token/refresh token vào error report hay URL redirect.** Browser SPA/BFF nên tách cookie session errors khỏi Bearer challenge và bảo vệ CSRF theo kiến trúc.

## 25. Cache introspection, revocation và 401 có độ trễ

AS có thể thu hồi token ở thời điểm `t0`, nhưng RS vẫn giữ **cached active:true** trong TTL. Tình huống:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders RS
    participant CACHE as Introspection cache
    participant AS as Authorization Server
    C->>RS: Bearer T1
    RS->>AS: introspect T1
    AS-->>RS: active=true, exp, scope, aud
    RS->>CACHE: store positive TTL theo policy
    RS-->>C: Response được phép sau authorization
    AS->>AS: Revoke T1 (commit)
    C->>RS: Bearer T1 trong TTL
    RS->>CACHE: positive hit cũ
    CACHE-->>RS: active=true còn TTL
    RS-->>C: Có thể còn được phép trong revocation SLO
    C->>RS: Bearer T1 sau TTL/invalidation
    RS->>AS: introspect lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Điều cần hiểu:**

- **401 chỉ xuất hiện khi RS có căn cứ từ chối**; positive cache còn hạn theo policy có thể làm RS chậm biết revoke.
- **RFC 7662 yêu cầu không cache introspection response vượt `exp` khi field `exp` có mặt**.
- TTL và revocation SLO không đồng nghĩa; cần tính thêm propagation lag, AS replica lag, L1/L2 cache và request in-flight.
- **Không tự kéo dài TTL** khi AS timeout hoặc breaker OPEN.
- **Không cache timeout/TLS error như `active:false`**, vì sau đó mọi request sẽ bị 401 giả và che outage.
- **Không cache key theo user ID**; hai token cùng `sub` có audience/scope/binding/expiry khác nhau.
- Positive cache giữa nhiều RS cần tách **issuer, authenticated introspection caller, expected RS resource/policy projection, token fingerprint HMAC**.

Nếu business yêu cầu revoke gần tức thì, phải giảm/bỏ cache hoặc có invalidation/ledger đủ mạnh và test multi-region; không thể giải bằng cách cho mọi token bị lỗi `401`.

## 26. Circuit breaker và AS outage: 503 không phải 401

Khi AS chậm/hỏng, RS có thể dùng **timeout, connection-pool, bulkhead, circuit breaker, retry rất giới hạn** để tránh cascading failures.

| Điều xảy ra | Có kết luận token `active` không? | Có thể tạo Authentication không? |
| --- | --- | --- |
| AS trả `200 active:true` | Có, sau khi kiểm metadata | Có thể, nếu đúng audience/scope/binding |
| AS trả `200 active:false` | Có: token không được công nhận | Không; 401 invalid_token |
| AS timeout | **Không** | Không, trừ cached positive **còn TTL hợp lệ theo policy** |
| Circuit breaker OPEN | **Không có lời gọi AS mới** | Không, trừ cached positive còn TTL |
| AS trả HTTP 401 vì RS secret sai | **Không** có verdict về user token | Không; lỗi cấu hình/dependency |
| Cache Redis down, AS healthy | Có thể gọi AS trực tiếp nếu cache chỉ optimization | Có nếu AS xác minh thành công |
| Cache và AS đều down | Không | Không; fail-closed |

**Một circuit breaker OPEN không chứng minh token invalid**. Nếu muốn trả 503, phải map `AuthenticationServiceException`/dependency error qua handler phù hợp, không ném `BadOpaqueTokenException` để “tiện tạo 401”.

Khi lỗi AS lan rộng, **không** đổi protected routes thành `permitAll()`, không chấp nhận token bất kỳ khi `Redis GET` timeout, không thử opaque token tại AS khác ngoài issuer trust mapping, không tự decode opaque token như JWT.

## 27. DPoP và mTLS: lỗi sender proof không thay `invalid_token` từ AS

Opaque token có thể được cấp dưới hai profile:

| Profile | Token state proof | Sender proof |
| --- | --- | --- |
| **Bearer** | AS introspection (hoặc cache còn hạn) | Không có PoP; ai giữ token có thể trình token |
| **DPoP-bound** | AS introspection, metadata `cnf.jkt` | Proof JWT ký bằng private key trên **mỗi request** |
| **mTLS certificate-bound** | AS introspection, `cnf["x5t#S256"]` | Client TLS certificate đã được xác minh trên request |

**RFC 9449 DPoP** kiểm `htm`, `htu`, `iat`, `jti`, `ath`, nonce theo profile, chữ ký public JWK và `cnf.jkt` binding. **RFC 8705 mTLS** so certificate thumbprint tin cậy với token binding.

| Case | Xử lý đúng |
| --- | --- |
| T_DPOP active nhưng không có proof | Từ chối, không tự chấp nhận thành Bearer |
| Proof DPoP `htu` trỏ Billing nhưng request vào Orders | Reject request-level proof |
| DPoP `ath` không khớp access token | Reject, không dùng proof để hợp thức hóa T khác |
| DPoP `jti` bị replay | Reject theo replay store và DPoP error semantics |
| mTLS-bound token có fake `X-Client-Cert` | Không tin header chưa được trusted gateway xác minh |
| DPoP proof hợp lệ nhưng AS introspection timeout | Không thể tự suy token active, fail-closed |
| AS trả active:false cho sender-bound token | Từ chối token, không cần “thử proof khác” để bypass |

**Không đồng nhất mọi DPoP lỗi với `invalid_token`**: RFC 9449 có Bearer/DPoP-specific challenge và error semantics (ví dụ `invalid_dpop_proof`/`use_dpop_nonce` theo vị trí/profile). Tùy stack, token-state failure là `invalid_token` còn proof failure có code/challenge khác. **Test contract sender proof theo RFC 9449**, không ép generic Bearer handler trả đúng DPoP errors nếu chưa tích hợp validator.

**Đối với mTLS**, reverse proxy chỉ được chuyển verified certificate metadata qua **kênh tin cậy**; không coi client header tự gửi là chứng chỉ đã xác thực.

## 28. Threat model: dùng 401 sai có thể gây hậu quả gì?

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Trả 200 khi AS timeout | **Fail-open**, token giả/revoked có thể vào API | Fail-closed, dependency error |
| Trả 401 `invalid_token` khi AS HTTP 401 (RS credential sai) | Client logout/refresh hàng loạt, che incident | Map dependency/caller-auth error |
| Trả 401 khi thiếu scope | Client refresh token vô hạn | 403 `insufficient_scope` |
| Trả 403 khi token không active | Nhầm authentication với authorization | 401 + Bearer challenge |
| Trả 401 thiếu `WWW-Authenticate` | Vi phạm HTTP challenge semantics | EntryPoint tạo Bearer challenge |
| Thêm `invalid_token` cho request không token | Truyền thông tin lỗi không cần thiết | Bare Bearer challenge |
| `error_description` chứa raw token hoặc `sub` | Credential/PII leakage | Thông báo public cố định, audit nội bộ |
| `realm` xây từ `Host` attacker-supplied | Header manipulation/injection | Realm trusted static config |
| Proxy rewrite 401 thành 302 login | API client hoạt động sai, có thể lộ URL | Giữ Bearer contract |
| Cache 401 theo URL ở CDN shared | Response của user A ảnh hưởng B | No-store, per-credential isolation |
| Duplicate Authorization first/last wins | Credential ambiguity/smuggling | Reject ambiguous header |
| Audience sai nhưng scope đúng được cho qua | Cross-RS token replay | Exact audience validation |
| DPoP token thiếu proof vẫn đi Bearer path | Sender-constraint downgrade | Request-level proof enforcement |
| Cấu hình nhiều chains, 1 chain `permitAll()` | Route bypass auth | Test all matchers và chain order |

**Một hệ thống đúng không chỉ trả status “trông hợp lý”**; nó phải bảo toàn **security outcome**. Một 401 đúng header nhưng controller vẫn chạy, hoặc một 503 nhưng code đã đọc dữ liệu user trước khi fail là thất bại bảo mật.

## 29. Unit test: 401 Bearer challenge bằng MockMvc

Ví dụ Spring Boot + MockMvc với **SecurityFilterChain thật** và `OpaqueTokenIntrospector` test double. Mục tiêu là kiểm **request HTTP đi qua filters**, không dùng `with(opaqueToken())`.

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class BearerUnauthorizedHttpTest {

    @Autowired MockMvc mvc;

    @Test
    void missingTokenReturns401AndBearerChallenge() throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("Bearer")));
    }

    @Test
    void inactiveTokenReturnsInvalidTokenChallenge() throws Exception {
        // Test app config: test-only introspector trả BadOpaqueTokenException
        // khi nhận T_INACTIVE. Không dùng production AS.
        mvc.perform(get("/api/orders/42")
                .header(HttpHeaders.AUTHORIZATION, "Bearer T_INACTIVE"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                containsString("invalid_token")));
    }
}
```

**Điều kiện chạy:** cần test configuration gắn `OpaqueTokenIntrospector` xử lý `T_INACTIVE`, hoặc AS stub ở mục 31. `@SpringBootTest` một mình **không tự tạo test fixtures**; tests phải có controller/domain phù hợp và không kết nối production AS. Nếu route tồn tại trong app chính, assertion 401 được security filter quyết định trước controller.

**Không dùng**:

```java
// Chỉ giả Authentication, không test 401 do introspection.
mvc.perform(get("/api/orders/42").with(opaqueToken()))
    .andExpect(status().isOk());
```

`with(opaqueToken())` phù hợp test authorization sau khi có principal, nhưng **không chứng minh `BearerTokenAuthenticationFilter`, AS/introspection, audience policy hay entry point mapping thực sự chạy**.

## 30. Unit test exception mapping và audience guard

Một fake introspector cho thấy rõ tại sao lỗi phải giữ đúng loại:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class IntrospectionErrorMappingTest {

    @Test
    void inactiveMapsToInvalidBearerToken() {
        OpaqueTokenIntrospector fake = token -> {
            throw new BadOpaqueTokenException("Inactive");
        };
        var provider = new OpaqueTokenAuthenticationProvider(fake);
        assertThrows(InvalidBearerTokenException.class,
            () -> provider.authenticate(new BearerTokenAuthenticationToken("T")));
    }

    @Test
    void asOutageMapsToAuthenticationServiceException() {
        OpaqueTokenIntrospector fake = token -> {
            throw new OAuth2IntrospectionException("Unavailable");
        };
        var provider = new OpaqueTokenAuthenticationProvider(fake);
        assertThrows(AuthenticationServiceException.class,
            () -> provider.authenticate(new BearerTokenAuthenticationToken("T")));
    }

    @Test
    void wrongAudienceIsRejectedEvenIfAsSaysActive() {
        OpaqueTokenIntrospector fake = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("sub", "user-42", "aud", "billing-api",
                       "scope", List.of("orders.read")),
                List.of());
        var guarded = new AudienceCheckingIntrospector(fake, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guarded.introspect("T_BILLING"));
    }
}
```

**Cần thêm test:** aud missing, aud list sai kiểu, AS delegate ném exception, null principal, scope missing, AS client credentials HTTP 401, expiry và custom mapping header không lộ token. **Không chạy Java build trong STEP 4**; mã là ví dụ lý giải behavior và cần được build/QA theo pipeline của dự án ở bước riêng.

## 31. Integration test AS stub: hai HTTP 401 khác nhau

Một AS stub (WireMock/MockWebServer) cần mô phỏng:

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP Integration Test
    participant RS as Orders Spring Boot RS
    participant AS as Introspection Stub
    T->>RS: Bearer T_INACTIVE
    RS->>AS: POST introspect T_INACTIVE + RS Basic test credential
    AS-->>RS: HTTP 200 {"active":false}
    RS-->>T: HTTP 401 invalid_token
    T->>RS: Bearer T_ACTIVE khi RS secret bị AS từ chối
    RS->>AS: POST introspect T_ACTIVE + wrong RS credential
    AS-->>RS: HTTP 401 Unauthorized
    Note over RS: Không có verdict token T_ACTIVE
    RS-->>T: HTTP 503 nếu custom verification handler
```

### SpringBootTest + WireMock (fragment)

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersUnauthorizedIntegrationTest {
    static final WireMockServer AS = new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-introspection");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        registry.add("app.security.expected-audience", () -> "orders-api");
    }

    @BeforeEach
    void reset() { AS.resetAll(); }

    @AfterAll
    static void shutdown() { AS.stop(); }

    @Test
    void inactiveTokenProduces401AtResourceServer() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_INACTIVE"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_INACTIVE"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_INACTIVE"))
            .withHeader("Authorization", matching("Basic .+")));
    }

    @Test
    void asRejectingRsCredentialsDoesNotMeanUserTokenInvalid()
            throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .willReturn(aResponse().withStatus(401)));

        // Giả định custom AuthenticationEntryPoint ở mục 22
        // thật sự được đăng ký trên test SecurityFilterChain.
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_ACTIVE"))
            .andExpect(status().isServiceUnavailable());
    }
}
```

**Giới hạn ví dụ:** test thứ hai **phụ thuộc custom entry point được tích hợp**; nếu ứng dụng chưa cấu hình, kỳ vọng 503 có thể thất bại, và đó chính là lỗi contract cần phát hiện. Test nên xác minh credential RS được cấu hình **đúng test identity**, AS stub response không dựa vào production data, và WireMock lifecycle không gây test flakiness.

**Bổ sung các ca quan trọng:** AS timeout, TLS failure, 429/503, invalid JSON, `active` thiếu, active true sai audience, active true thiếu scope, duplicate Authorization, ingress/gateway không làm mất `WWW-Authenticate`.

## 32. Ma trận kiểm thử âm cho HTTP 401 và opaque token

| ID | Tình huống | Kỳ vọng an ninh/HTTP |
| --- | --- | --- |
| **E401-01** | Protected endpoint thiếu Authorization | 401 + `WWW-Authenticate: Bearer`; không `invalid_token` khi chưa có token |
| **E401-02** | Public health endpoint thiếu token | Theo public policy, không bị ép 401 |
| **E401-03** | Header `Authorization: Bearer T_ACTIVE` | AS xác minh, tiếp tục aud/scope/object checks |
| **E401-04** | Token unknown, AS `200 active:false` | 401 `invalid_token` |
| **E401-05** | Token expired, AS `active:false` | 401 `invalid_token` |
| **E401-06** | Token revoked, AS `active:false` | 401 `invalid_token`; không leak lý do |
| **E401-07** | AS HTTP 200 nhưng body `active:false` | Không hiểu nhầm HTTP 200 thành success |
| **E401-08** | AS HTTP 200, `active` thiếu | Không tạo principal; protocol error |
| **E401-09** | AS HTTP 200, `active` là string `"true"` | Reject malformed metadata |
| **E401-10** | AS active=true, aud=Billing tại Orders | Reject token, thường 401 |
| **E401-11** | AS active=true, `aud` thiếu khi RS yêu cầu | Fail-closed |
| **E401-12** | `aud` chứa `orders-api-extra` | Không match `orders-api` |
| **E401-13** | AS active=true, đúng aud, scope thiếu | 403, không 401 |
| **E401-14** | AS active=true, đúng scope, khác tenant | 403/404, không tự coi token revoked |
| **E401-15** | Client dùng Bearer token ở query + header | Reject invalid_request policy |
| **E401-16** | Hai Authorization fields với hai token khác | Reject; không first/last wins |
| **E401-17** | Hai Authorization fields cùng token | Reject duplicate ambiguity policy |
| **E401-18** | Proxy gộp `Authorization` thành dấu comma | Reject invalid format |
| **E401-19** | Unsupported auth method và chưa Bearer | 401 Bearer challenge, thường không error |
| **E401-20** | HTTP 401 không có `WWW-Authenticate` | Test fail: RFC 9110 challenge bắt buộc |
| **E401-21** | Custom error description chứa user ID/token | Test fail: privacy leak |
| **E401-22** | Error description chứa CR/LF / quote không escape | Test fail: header injection |
| **E401-23** | Realm lấy trực tiếp từ untrusted Host | Test fail: host reflection |
| **E401-24** | CDN cache 401 của client A cho client B | Test fail: isolation/cache policy |
| **E401-25** | Gateway đổi 401 thành login redirect 302 trái API contract | Test fail: challenge preservation |
| **E401-26** | Browser CORS không expose challenge cần đọc | Client integration test phát hiện |
| **E401-27** | Proxy yêu cầu auth riêng | 407/Proxy-Authenticate, không giả RS 401 |
| **E401-28** | AS HTTP 401 do RS Basic secret sai | Không kết luận token người dùng invalid |
| **E401-29** | AS HTTP 401 do introspection Bearer credential sai | Dependency/caller authentication error |
| **E401-30** | AS HTTP 429 | Không tạo principal/không `invalid_token` giả; bounded retry |
| **E401-31** | AS HTTP 500/503 | Không tạo principal; custom dependency error |
| **E401-32** | AS TLS hostname mismatch | Fail closed, không disable TLS verification |
| **E401-33** | AS timeout, không cache hợp lệ | Không tạo Authentication; 503 nếu custom mapping |
| **E401-34** | Circuit breaker OPEN | Không gọi AS mới, không tự tạo `active:false` |
| **E401-35** | Positive cache còn TTL theo revoke SLO | Chỉ dùng trong policy, vẫn kiểm aud/scope/object |
| **E401-36** | Positive cache quá `exp` | Không dùng, không kéo dài TTL |
| **E401-37** | AS timeout bị lưu negative cache | Test fail: lỗi hạ tầng khác `active:false` |
| **E401-38** | Cached principal trộn hai token cùng `sub` | Test fail: phải key theo token/context |
| **E401-39** | Spring filter chain bỏ custom audience guard | AS-stub integration test phát hiện |
| **E401-40** | Controller chạy dù 401 đã gửi | Test fail: authorization bypass |
| **E401-41** | `with(opaqueToken())` test xanh nhưng introspection broken | Không coi là AS integration pass |
| **E401-42** | 401 invalid_token khiến client retry vô hạn cùng token | Client test fail: bounded retry |
| **E401-43** | 403 insufficient_scope khiến client auto-refresh vô hạn | Client test fail: cần scope grant mới |
| **E401-44** | 503 verification unavailable làm client logout toàn bộ | Client behavior test fail |
| **E401-45** | Token wrong audience nhưng refresh cùng audience cũ | Phải xin token đúng resource |
| **E401-46** | DPoP proof sai/missing, token active | Reject request; không downgrade Bearer |
| **E401-47** | DPoP proof `jti` replay | Reject, kiểm request-level semantics |
| **E401-48** | mTLS-bound token không có verified certificate | Reject; không tin header giả |
| **E401-49** | Multi-RS dùng chung introspection cache sai context | Không cho cross-resource principal reuse |
| **E401-50** | Raw Bearer token/client secret có trong access/error logs | Test fail: redact |
| **E401-51** | 401 metrics chứa token hash hoặc user ID làm labels | Test fail: privacy/cardinality |
| **E401-52** | 401 dùng `{"error":"invalid_token"}` body nhưng thiếu challenge | Test fail: body không thay `WWW-Authenticate` |

**Mỗi test quan trọng nên xác minh cả ba lớp**: HTTP status/challenge, **security outcome** (controller/domain data không bị truy cập trái phép) và **AS/cache interaction** (đúng issuer/caller, không lộ token). Một request bị 401 vì AS stub trả inactive **không chứng minh** wrong-audience guard đang chạy; cần test AS trả **active=true + aud sai** riêng.

## 33. Observability và runbook khi 401 tăng đột biến

### Các metrics nên tách

| Metric/event | Dùng để biết | Không được gắn làm label |
| --- | --- | --- |
| `http_authentication_failure_total{category}` | Missing vs invalid token vs unsupported scheme | Raw token, user ID |
| `bearer_invalid_token_total` | Token bị từ chối tại RS | Token fingerprint ổn định |
| `audience_mismatch_total` | Cross-resource token requests | Client-supplied issuer URL |
| `insufficient_scope_total` | Authenticated nhưng thiếu scope | Toàn bộ scope list nếu nhạy cảm |
| `introspection_active_false_total` | AS xác minh token không active | Subject, client secret |
| `introspection_dependency_failure_total` | Timeout/AS credential error/5xx | HTTP body chứa token |
| `introspection_client_auth_error_total` | RS secret/credential rotation sai | Basic Authorization |
| `cache_stale_rejection_total` | Cache hết hạn/bị invalidate | Raw cache key |
| `revocation_propagation_seconds` | AS revoke đến RS từ chối | Token ID public |
| `bearer_challenge_missing_total` | HTTP 401 thiếu challenge | Full URL query |

**Không có một metric `401_total` đơn lẻ đủ để phân tích sự cố.** 401 có thể tăng vì một client dùng token đã hết hạn hoặc do **audience mismatch** sau thay route; AS outage có thể biểu hiện dưới dạng **503** nếu xử lý đúng. Theo dõi rate theo **route template, RS, AS cluster và outcome category cố định**.

### Runbook sáu bước

1. **Chốt phạm vi:** 401 từ gateway, backend RS hay AS introspection? Đọc status tại **đúng hop**, không dựa trên dashboard gộp.
2. **Kiểm challenge:** 401 có `WWW-Authenticate` không? Có `error="invalid_token"` hay chỉ Bearer challenge? Có body/error lộ bí mật không?
3. **Kiểm AS outcome:** AS `200 active:false` hay AS `401` cho RS caller? Hay timeout/503/TLS? Không lẫn token state với dependency health.
4. **Kiểm audience/scope:** deployment có thay expected audience, AS resource indicator, scope mapping hoặc filter chain matcher không? Tách 401 wrong audience với 403 thiếu quyền.
5. **Kiểm cache/revoke:** positive TTL, `exp`, invalidation, replica lag và thời điểm AS commit revoke. Không stale-extend để giảm 401.
6. **Khôi phục và regression:** sửa config/secret/AS/caller, chạy AS-stub tests đúng case, kiểm cross-RS denial, audit redaction và client retry behavior. Không chuyển protected endpoint sang `permitAll()`.

Nếu phát hiện **token bị dùng sai resource**, ưu tiên chặn audience confusion và kiểm dữ liệu đã bị đọc; nếu phát hiện **AS client secret sai**, sửa rotation/trust mà không ép mọi OAuth client xin token mới. Khi xử lý incident, không dán raw bearer/refresh token, secret hoặc user identity đầy đủ vào ticket.

## 34. Checklist trước production và câu hỏi tự kiểm tra

### Checklist

- [ ] 401 được hiểu là thiếu credential xác thực hợp lệ, không dùng thay mọi 403.
- [ ] Mọi HTTP 401 do RS tạo có **`WWW-Authenticate` challenge** theo RFC 9110.
- [ ] Request không có credential nhận Bearer challenge, **không thêm `invalid_token` vô cớ**.
- [ ] Token bị AS trả `active:false` bị từ chối với Bearer `invalid_token`.
- [ ] Introspection HTTP 200 không bị hiểu nhầm là token active nếu JSON `active:false`.
- [ ] Introspection AS HTTP 401 vì **RS credentials** không bị đổi thành user token `invalid_token`.
- [ ] AS timeout, TLS/5xx/429 và circuit breaker OPEN đều **không cấp quyền**.
- [ ] Dependency verification unavailable có HTTP response đúng **policy đã kiểm thử**, chẳng hạn custom 503.
- [ ] Audience/issuer/expiration/binding policy chặn token không dành cho resource.
- [ ] Scope thiếu sau authentication trả 403, không ép client refresh token vô ích.
- [ ] Object/tenant access denied được kiểm trong service/database và trả 403/404 theo policy.
- [ ] Request malformed, duplicate Authorization hoặc nhiều nguồn Bearer token bị reject; không first/last wins.
- [ ] Realm/challenge parameters được định nghĩa từ cấu hình tin cậy và escape đúng syntax.
- [ ] Không log/echo token, client secret, `sub`, raw AS error payload trong 401 body/header.
- [ ] Gateway/CDN không drop `WWW-Authenticate` hoặc cache 401 sai user.
- [ ] CORS expose Bearer challenge nếu client frontend cần đọc header.
- [ ] Client refresh/retry **bounded**, có single-flight và không retry unsafe operation mù quáng.
- [ ] Caching không vượt `exp` và revocation SLO, không gia hạn trên cache hit/AS outage.
- [ ] DPoP/mTLS sender proof được kiểm mỗi request nếu token sender-constrained.
- [ ] Spring Security entry point/AccessDeniedHandler được wiring trên đúng filter chain.
- [ ] Có unit tests, real Bearer HTTP + AS-stub integration, cross-RS/gateway test, fault injection và privacy regressions.

### Câu hỏi tự kiểm tra

1. Vì sao tên **401 Unauthorized** dễ khiến người học nhầm với thiếu quyền?
2. RFC 9110 yêu cầu server phát 401 phải có response header nào?
3. Tại sao request **không có token** không nên có `error="invalid_token"` theo RFC 6750?
4. 401 `invalid_token` khác 403 `insufficient_scope` ở đâu?
5. Token `active:true`, đúng scope nhưng sai `aud` có được dùng tại Orders không?
6. AS HTTP 200 với `{"active":false}` được RS diễn giải thế nào?
7. AS HTTP 401 do client secret introspection của RS sai có nghĩa access token của user đã revoke không?
8. `BadOpaqueTokenException` và `OAuth2IntrospectionException` khác nhau về ý nghĩa bảo mật như thế nào?
9. `AuthenticationEntryPoint` khác `AccessDeniedHandler` ra sao?
10. Vì sao chỉ dùng `@ControllerAdvice` không đủ để map authentication errors?
11. Nếu AS timeout mà RS trả 401 `invalid_token` cho mọi request, client và SRE có thể phản ứng sai thế nào?
12. Vì sao token trong query parameter hoặc duplicate Authorization headers nguy hiểm?
13. Khi cần refresh token sau `invalid_token`, client phải giới hạn retry ra sao?
14. Vì sao cùng một token có thể vẫn được RS chấp nhận ngắn hạn sau AS revoke khi có positive cache?
15. Vì sao DPoP proof hợp lệ không chứng minh token vẫn `active` khi AS unavailable?
16. Một MockMvc test dùng `with(opaqueToken())` có chứng minh AS introspection hay `WWW-Authenticate` error mapping không?
17. Phải test hai dạng HTTP 401 nào khi phân biệt Client → RS và RS → AS?
18. Tại sao 401 không nên ghi nguyên `getMessage()` của exception vào `error_description`?
19. Một 401 tăng đột biến có luôn chứng minh AS đang down không?
20. Những lớp kiểm tra nào vẫn cần chạy sau khi token đã được introspect `active:true`?

**Ghi nhớ:** **401 Unauthorized nghĩa là request chưa có credential xác thực hợp lệ cho target resource**; server phải phát **`WWW-Authenticate`**. Với opaque Bearer token, **AS `active:false`** làm RS từ chối token và thường trả **401 `invalid_token`**, nhưng **AS HTTP 401 vì chính credential introspection của RS bị lỗi** là **sự cố dependency/caller authentication**, không chứng minh token người dùng sai. Tách **400 malformed request**, **403 insufficient scope/object policy**, **503 verification unavailable**, và giữ đúng metadata audience/scope/exp/revocation/binding. **Fail-closed không đồng nghĩa đánh tráo mọi lỗi thành 401**.

**Tài liệu chuẩn và Spring Security tham khảo:**

- RFC 9110 — *HTTP Semantics*, mục 15.5.2 (401), 15.5.3 (403), 11.6 (WWW-Authenticate): https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*, mục 2–3.1: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*, mục 5.2: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, mục 2.2/2.3/4/5: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *BearerTokenAuthenticationEntryPoint API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html
- Spring Security — *BearerTokenAccessDeniedHandler API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html
- Spring Security — *DefaultBearerTokenResolver API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
