# Token hết hạn: hiểu và xử lý đúng lỗi OAuth 2.0 opaque access token

## 1. Tình huống: access token còn được gửi nhưng không còn hiệu lực

Một **OAuth 2.0 Client** gọi `orders-api` bằng opaque access token đã được cấp trước đó:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

Resource Server (RS) dùng **token introspection theo RFC 7662** để hỏi Authorization Server (AS). Tại thời điểm request, access token `T1` đã **hết hạn**. AS có thể trả một response tối giản:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

RS không được tạo `Authentication` có quyền từ response này. Đối với API bảo vệ bằng Bearer token, RS thường phản hồi Client bằng **HTTP 401** cùng **Bearer challenge** có mã lỗi `invalid_token`:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Đây là **hai HTTP response ở hai kết nối, hai ý nghĩa khác nhau**:

- **AS → RS:** HTTP **200** nghĩa là **lời gọi introspection thành công về giao thức**; `active:false` nghĩa token không active trong ngữ cảnh AS/caller.
- **RS → Client:** HTTP **401** nghĩa access token gửi đến protected resource không được chấp nhận để xác thực request.

**Không được nhầm HTTP 200 của introspection với quyền truy cập thành công.** Cũng không được mặc định rằng mọi `active:false` đều là “hết hạn”: token có thể đã bị thu hồi, không tồn tại, sai loại hoặc không được AS tiết lộ cho caller.

Bài **“Token hết hạn”** thuộc chương **Error semantics** trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu là giải thích **opaque access token**, RFC 7662, RFC 6750, expiry/clock skew, revocation, scope/audience, caching và lỗi xác minh khi Authorization Server gặp sự cố; từ đó thiết kế phản hồi cho Client **chính xác, bảo mật và có thể vận hành**.

> **Nguyên tắc:** **Expiry là trạng thái token; 401 là phản hồi của Resource Server; 200 từ introspection là kết quả HTTP của lệnh truy vấn trạng thái.** Không gán ý nghĩa của một tầng sang tầng còn lại.

## 2. Các thuật ngữ cần phân biệt ngay từ đầu

| Thuật ngữ | Nghĩa | Không đồng nghĩa với |
| --- | --- | --- |
| **Opaque access token** | Bearer/reference string không có nội dung mà RS được phép tự suy ra | JWT có thể tự xác minh cục bộ |
| **`exp`** | Mốc hết hạn dạng NumericDate hoặc biểu diễn tương đương theo contract | Read timeout, HTTP request deadline |
| **`expires_in`** | Số giây thời lượng token do AS công bố khi cấp token | Một field bắt buộc của introspection response |
| **`active`** | Kết quả AS xác nhận token active trong context introspection caller | Một dấu hiệu duy nhất chỉ riêng expiry |
| **`invalid_token`** | Mã lỗi Bearer cho access token không hợp lệ/không được chấp nhận | `invalid_grant` ở token endpoint |
| **`invalid_grant`** | Mã lỗi OAuth token endpoint khi grant/refresh token không hợp lệ theo tình huống | Mã lỗi RS trả khi access token expired |
| **401** | Request chưa có authentication Bearer hợp lệ | Client bị thiếu scope sau khi đã xác thực |
| **403** | Authentication hợp lệ nhưng request không được ủy quyền theo policy | Mọi token expired |
| **Read timeout** | RS không nhận được introspection response đúng hạn | Bằng chứng token đã hết hạn |
| **Positive cache TTL** | Thời gian RS tái sử dụng snapshot đã xác minh | Thời hạn thực của access token |
| **Revocation** | AS/grant state bị vô hiệu hóa theo policy | Token hết hạn tự nhiên theo thời gian |

**Trung tâm của bài:** token đã expired không nên được sử dụng **kể cả khi có scope, audience hoặc một cache hit cũ**. Nhưng **cách RS biết hết hạn** có thể qua `active:false` từ AS, `exp` đáng tin trong metadata, hoặc một cơ chế state/contract khác được AS và RS thỏa thuận.

## 3. Luồng chuẩn từ Client đến AS và phản hồi ngược

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Authorization Server
    participant S as Authoritative token state
    C->>R: GET /api/orders/42 + Bearer T1
    R->>A: POST /introspect, token=T1, RS caller auth
    A->>S: Lookup T1 + expiry/grant/revocation policy
    S-->>A: T1 đã hết hạn
    A-->>R: HTTP 200 + {"active":false}
    Note over R: Không cấp Authentication
    R-->>C: HTTP 401 + WWW-Authenticate Bearer invalid_token
    C->>C: Quyết định refresh hoặc đăng nhập lại theo Client policy
```

Nếu Client dùng **refresh token** hợp lệ, một luồng **Client→AS token endpoint** riêng có thể cấp access token mới. **RS không được nhận refresh token để tự gia hạn**.

```text
Client -> RS:      access token để truy cập resource
RS -> AS:         access token để introspect
Client -> AS:     refresh token grant để xin access token mới (nếu áp dụng)
```

Không trộn ba hoạt động: một HTTP 401 từ RS **không tự thực hiện refresh**, và không có yêu cầu rằng mọi loại OAuth Client đều có refresh token.

## 4. RFC 7662: `active:false` không tiết lộ nguyên nhân riêng biệt

Theo **RFC 7662**, một response introspection thành công có trường **`active` bắt buộc**. Những trường như `iss`, `aud`, `scope`, `client_id`, `sub` và `exp` là **tùy chọn theo RFC**, dù có thể bắt buộc theo AS–RS contract.

AS có thể trả `active:false` trong nhiều tình huống:

1. Token **đã hết hạn**.
2. Token **đã bị thu hồi**.
3. Token **không tồn tại hoặc không được AS nhận diện**.
4. Token không hợp lệ theo **grant/client/account/token-type policy**.
5. AS áp dụng **caller authorization/resource-specific disclosure** khiến caller không được nhận metadata tương ứng.

Response:

```json
{"active": false}
```

**không nói rõ điều nào trong năm nguyên nhân vừa kể đã xảy ra**. Đây có thể là **chủ ý bảo mật** để tránh tiết lộ tình trạng token cho caller không phù hợp.

**Sai:**

```text
if response.active == false:
    log "Token definitely expired at exp=X"
    send "Your token expired exactly 47 seconds ago"
```

**Đúng hơn:** phân loại `active:false` là **token không được AS xác nhận active**; RS không cấp quyền. Chỉ ghi **“expired”** nếu có **bằng chứng đáng tin riêng** từ metadata trước đó hoặc AS contract hỗ trợ phân biệt, và không tiết lộ thông tin nội bộ qua response công khai.

## 5. Quy tắc thời gian: token hết hạn khi nào?

Theo mô hình expiry thông dụng, token không còn hợp lệ để được chấp nhận khi:

```text
now >= exp
```

Giả sử AS đã phát:

```json
{
  "active": true,
  "exp": 1893456000
}
```

Tại thời điểm `now=1893455999`, chưa chạm mốc `exp`; tại `now=1893456000`, token đã **đến hạn** và không được chấp nhận theo chính sách không có leeway. Các con số ở đây là **Unix seconds**, không phải milliseconds.

**`exp` không phải “thời gian còn lại”**. Nếu một đoạn Java so `Instant.now().toEpochMilli()` với `exp` dạng giây, token sẽ bị đánh giá sai. Cần chuẩn hóa kiểu thời gian từ AS–RS contract.

Một token có thể **bị revoke trước exp**. Ngược lại, `exp` còn xa không chứng minh token chưa revoke. Do đó **expiry validation không thay thế AS active check**.

## 6. `exp` khác `iat`, `nbf` và `expires_in`

| Trường | Ý nghĩa phổ biến | Ví dụ |
| --- | --- | --- |
| `iat` | Thời điểm token được phát hành | `1893455400` |
| `nbf` | Không được sử dụng trước mốc này nếu profile áp dụng | `1893455400` |
| `exp` | Mốc hết hạn tuyệt đối | `1893456000` |
| `expires_in` | Thời lượng tính bằng giây khi cấp token | `600` |

Ví dụ token endpoint trả:

```json
{
  "access_token": "otk_example_T1",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

Nếu Client nhận response tại khoảng `t0`, nó có thể **lập lịch làm mới sớm hơn 600 giây**. Tuy nhiên `expires_in` là dữ liệu của **Client←AS token response**, **không phải trường bắt buộc của introspection RFC 7662** và không phải bằng chứng RS có quyền tái tạo `exp` từ một header Client đưa.

**`iat` không tự đóng vai trò `nbf`.** Nếu `iat` trong tương lai, cần áp dụng chính sách hồ sơ AS–RS cụ thể; không tự lấy `iat` làm mốc hiệu lực khi `nbf` không có.

## 7. HTTP 200 từ introspection không có nghĩa access token được chấp nhận

Một bảng minh họa:

| AS HTTP response | Body | Kết luận của RS |
| --- | --- | --- |
| 200 | `{"active":false}` | Không xác thực token |
| 200 | `{"active":true}`, metadata đạt contract | Có thể tạo Authentication, rồi kiểm authorization |
| 200 | Thiếu `active` | Contract/protocol violation, không xác thực |
| 200 | `"active":"true"` dưới dạng string | Không đúng kiểu boolean; từ chối theo contract |
| 200 | `active:true` nhưng `exp` đã qua | Không được chấp nhận theo RS policy |
| 200 | `active:true` nhưng `aud` sai | Không được chấp nhận cho RS |
| 200 | `active:true` nhưng scope thiếu | Có thể đã authenticated, nhưng route authorization thất bại |
| 401/403 | AS từ chối **RS introspection caller** | Lỗi credential/policy của RS caller, không kết luận token expired |
| 429/5xx | AS không phục vụ thành công | Availability/rate-limit failure, không có trạng thái mới tin cậy |
| Timeout/TLS error | Không có response xác minh hoàn chỉnh | Không xác thực; fail closed |

**HTTP 200 là trạng thái của một lệnh hỏi AS**, không phải một quyết định cuối cùng của `GET /api/orders/42`. Điều này đặc biệt quan trọng khi đọc logs, dashboards hoặc viết health checks.

## 8. RFC 6750: RS dùng 401 và `invalid_token` khi access token không hợp lệ

**OAuth 2.0 Bearer Token Usage (RFC 6750)** định nghĩa cách RS yêu cầu Bearer credentials qua `WWW-Authenticate` và các mã lỗi như `invalid_request`, `invalid_token`, `insufficient_scope`.

Với một Bearer access token **đã hết hạn**, response thường là:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Length: 0
```

Một challenge có thể thêm `error_description`:

```http
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token", error_description="The access token is invalid"
```

Tuy nhiên **không bắt buộc phải công khai lý do “expired”**. Một thông báo chung `invalid_token` thường tránh tiết lộ sự khác biệt giữa token không tồn tại, đã revoke hay expired.

**Không gửi** raw token, `client_secret`, refresh token, subject/email, token hash fingerprint hoặc chi tiết AS state trong error body/header.

## 9. Không có Bearer token: 401 challenge thường không kèm `invalid_token`

Một request không mang Authorization header:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
```

RS có thể phản hồi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Theo hướng dẫn Bearer của RFC 6750, nếu request **không có thông tin xác thực**, server **không nên** thêm mã lỗi chi tiết như thể một token đã được kiểm và bị từ chối. Không nên tự ghi “expired token” khi **chưa có token**.

Phân biệt:

```text
Missing credential:
    401 + Bearer challenge (thường không có error code)

Credential present but expired/invalid:
    401 + error="invalid_token"
```

Đây cũng là lý do **đừng dùng log `invalid_token` cho mọi request anonymous**; nó làm nhiễu phân tích expiry và phát hiện token theft.

## 10. Scope thiếu: token active thường dẫn tới 403, không phải “hết hạn”

Ví dụ token còn active và dành cho orders API:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "exp": 1893456000
}
```

Client gọi:

```http
POST /api/orders/42/refund HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_example_read_only
```

Nếu refund yêu cầu `orders.refund`, Client **có token hợp lệ nhưng thiếu scope**. Với Bearer semantics, một response phù hợp có thể là:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.refund"
Cache-Control: no-store
```

`scope` trong challenge là tùy chọn và phải cân nhắc **có nên công bố scope yêu cầu** hay không. Nếu endpoint có chính sách che giấu tồn tại tài nguyên, ứng dụng có thể chọn **403/404** thích hợp ở business layer; không tự khẳng định mọi object authorization failure đều là `insufficient_scope`.

**Không trả `invalid_token` chỉ vì thiếu scope** nếu token thực tế active và hợp lệ; làm vậy có thể khiến Client refresh token vô ích và gây lỗi phân tích. Đồng thời **không tự thêm quyền vào token** để tránh 403.

## 11. Bearer request malformed: `invalid_request` khác token hết hạn

Ví dụ:

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer
```

Hoặc request đưa Bearer token ở **nhiều cơ chế cùng lúc** trái contract (ví dụ header và query) hay syntax không hợp lệ. Đây có thể là **malformed authentication request**, không phải token đã hết hạn.

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
```

Chi tiết status/challenge tùy lỗi và cách Spring `BearerTokenResolver` hoặc gateway xử lý; RFC 6750 định nghĩa `invalid_request` và HTTP 400 là status thích hợp cho các lỗi request định dạng/sử dụng Bearer sai.

**Chỉ chấp nhận Bearer token ở Authorization header cho API thông thường**; RFC 6750 có đề cập các transport khác với điều kiện hạn chế, nhưng **query-string token không được khuyến nghị**, dễ lộ ở URL logs, browser history, referrer hoặc monitoring.

Đừng cố sửa request thiếu token bằng cách đọc token từ `?access_token=...` để làm hết lỗi 401; đó là thay đổi security model và tăng rủi ro credential leakage.

## 12. Bảng quyết định nhanh: 400, 401, 403 hay 503?

| Trường hợp | Có authenticated principal hợp lệ? | Quyết định | Mã HTTP thường phù hợp |
| --- | --- | --- | --- |
| Bearer header vắng mặt trên protected resource | Không | Bearer challenge | **401** |
| Bearer syntax malformed/multiple methods | Không | Invalid request | **400** nếu phù hợp |
| Access token expired | Không | `invalid_token` | **401** |
| Token revoked/unknown | Không | `invalid_token` | **401** |
| Token sai issuer/audience/resource | Không hợp lệ cho RS | Từ chối token theo profile | **401** |
| AS active, token đúng nhưng thiếu required route scope | Có | Insufficient scope | **403** |
| Token và scope đúng, object owner khác | Có | Business authorization denied | **403/404** theo policy |
| AS introspection timeout | **Chưa xác minh được** | Fail closed, lỗi dependency | **503** khi app có phân loại/handler phù hợp |
| AS introspection 5xx/TLS failure | Chưa xác minh được | Fail closed | **5xx**, thường 503/502 tùy contract |
| AS trả 401/403 cho **RS caller** | Chưa xác minh token | Sửa RS caller identity/secret | **5xx** theo service error policy, không suy token expired |
| Refresh token hết hạn tại AS token endpoint | Không phải RS resource call | OAuth token endpoint error | **400 `invalid_grant`** trong trường hợp phù hợp |

**Đây là bản đồ semantics**, không phải cam kết Spring Security mặc định luôn tự map mọi lỗi vào đúng cột. Đặc biệt, **AS timeout có thể bị wrap thành authentication exception** ở các version; muốn HTTP 503 phân biệt với 401 phải **thiết kế và kiểm thử error handling**.

## 13. Hết hạn khác AS không sẵn sàng: đừng gán cùng một mã nguyên nhân

RS đang introspect một token nhưng gặp **HTTP read timeout**:

```text
RS -> AS: POST /oauth2/introspect
AS connection: established
Read timeout: 800 ms
Response: no complete RFC 7662 result
```

Tại thời điểm này:

- RS **không biết token active hay inactive**.
- Không thể kết luận token expired/revoked từ một lỗi network.
- Không nên ghi `expired_token_total++` hoặc trả `error_description="token expired"`.
- RS **không được cấp quyền** nếu không có cached validation còn hiệu lực theo chính sách.
- Nên tách metric/incident **`introspection_dependency_unavailable`** khỏi **`invalid_token`**.

```mermaid
flowchart TD
    R[Bearer credential present] --> C{Trusted cache hit còn TTL và policy?}
    C -- Có --> P[Use validated metadata, enforce exp and binding]
    C -- Không --> A[Call trusted AS introspection]
    A --> T{Received valid RFC 7662 response?}
    T -- Yes, active=false --> I[Reject invalid token, commonly 401]
    T -- Yes, active=true --> V[Check issuer, audience, exp, scope]
    V --> P
    T -- No: timeout/5xx/TLS --> U[Verification unavailable, fail closed]
    U --> E[Operational error, e.g. 503 with explicit handler]
    P --> B[Per-request object/tenant authorization]
```

**HTTP 503 chỉ là một lựa chọn khả thi khi hệ thống đã phân loại lỗi dependency chính xác**. Không mặc định Spring biến mọi timeout thành 503, và không nên gửi `WWW-Authenticate: Bearer error="invalid_token"` kèm 503 rồi khiến Client tưởng token bị thu hồi.

## 14. Khi AS introspection trả 401/403: credential nào bị từ chối?

Có **hai quan hệ authentication riêng biệt**:

```text
Client -> RS:
  Authorization: Bearer access-token-of-user

RS -> AS introspection:
  Authorization: Basic RS_client_id:RS_client_secret
  (hoặc một RS client authentication mechanism được AS hỗ trợ)
```

Nếu AS trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

thì thông thường vấn đề có thể là **RS introspection caller** không có credential hợp lệ, secret bị rotate, AS authorization bị sai hoặc endpoint bị misconfigured. **Không kết luận Bearer token của user đã hết hạn** từ HTTP 401 tại **AS→RS introspection**.

Chẩn đoán đúng:

1. Credential version, AS caller registration/allowlist, mTLS/Basic config.
2. AS introspection endpoint URI và policy metadata disclosure.
3. HTTP client có gửi secret tới đúng trusted AS qua TLS không.
4. Có retry sai các AS 401/403 dẫn đến retry storm không.
5. Có cache hay authentication error mapper đang chuyển AS 401 thành user `invalid_token` không.

**Không log RS client secret hoặc Bearer token để debug.** Dùng secret version ID, request ID và AS audit outcome với quyền truy cập phù hợp.

## 15. Token endpoint: access token hết hạn không phải lỗi `invalid_grant` của RS

Client có refresh token hợp lệ có thể gọi AS token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credential-neu-ap-dung>

grant_type=refresh_token&refresh_token=rtk_example_R1
```

Khi refresh token còn hợp lệ và Client được phép, AS có thể cấp access token mới:

```json
{
  "access_token": "otk_example_T2",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

Nếu **refresh token đã hết hạn/revoked/sai Client hoặc grant invalid**, token endpoint có thể trả:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

Đây là **OAuth 2.0 token endpoint error** theo RFC 6749; khác với **`WWW-Authenticate: Bearer error="invalid_token"`** do RS trả khi một access token dùng để truy cập API không còn hợp lệ.

**Không đưa refresh token vào Resource Server.** RS không nên nhận `grant_type=refresh_token` rồi tự đổi token khi access-token introspection trả inactive. Client/BFF có quyền quản lý refresh token mới thực hiện grant tại AS.

## 16. Token endpoint lỗi `invalid_client` cũng không nói access token expired

Nếu Client phải authenticate với AS nhưng dùng sai `client_id/client_secret` hoặc mTLS assertion, AS token endpoint có thể trả **`invalid_client`** theo OAuth error semantics, với status/challenge phù hợp phương thức Client authentication.

So sánh:

| Nơi xảy ra | Credential bị kiểm | Error điển hình |
| --- | --- | --- |
| **RS protected API** | Access token của Client | `invalid_token` trong Bearer challenge |
| **AS token endpoint** | Refresh token/grant | `invalid_grant` |
| **AS token endpoint** | OAuth Client authentication | `invalid_client` |
| **AS introspection endpoint** | RS introspection caller | AS caller unauthorized; thường HTTP 401/403 |

**Không gộp tất cả thành “token expired”**. Vừa khiến người dùng bị logout không cần thiết, vừa che giấu các sự cố **secret rotation, grant revoke, AS outage hoặc Client config**.

Một refresh request lỗi vì **network timeout** cũng **không chứng minh refresh token invalid**. Đặc biệt nếu AS dùng **refresh token rotation**, refresh request có thể đã thành công tại AS nhưng response bị mất; retry nguyên refresh token cũ cần policy chống reuse/race phù hợp, không retry vô hạn.

## 17. Expiration và revocation: cùng không được chấp nhận, khác nguyên nhân

| Tình huống | State nguồn | RS quan sát | Khác biệt |
| --- | --- | --- | --- |
| Token đã `exp` | Thời gian token đã qua | AS có thể trả `active:false` | Hết hạn tự nhiên |
| Token revoked trước `exp` | AS/grant state bị hủy | AS có thể trả `active:false` | Thay đổi state do hành động/policy |
| Grant bị revoke | Grant/refresh family/account policy | Các access tokens liên quan có thể inactive theo AS policy | Phạm vi revoke phải được định nghĩa |
| Token chưa phát hành/unknown | Không có token state phù hợp | `active:false` | Không xác định được token |
| Token sai audience | Có thể active tại AS nhưng không dành cho RS này | Metadata/policy rejection | Không phải expiry |

RFC 7009 mô tả **Token Revocation**, nhưng không nên suy rằng mọi hành động revoke **tự động xóa tất cả token/grants ở mọi RS** nếu AS policy không quy định. RS có cache có thể tạm dùng snapshot đã xác minh trong **cửa sổ staleness được chấp thuận**.

**Thứ tự quyết định:** Nếu token đã expired, không chấp nhận dù grant state chưa bị revoke; nếu token chưa expired nhưng AS trả inactive, không chấp nhận dù `exp` còn xa. **Hai điều kiện đều có thể chặn**, không cần phải chứng minh nguyên nhân duy nhất trong response công khai.

## 18. AS là nguồn trạng thái, RS là nơi thực thi chính sách resource

Với opaque token:

```text
AS:
  - cấp access token và xác định validity/grant state
  - duy trì expiry/revocation/client state
  - giới hạn introspection caller và metadata disclosure

RS:
  - chỉ tin metadata từ trusted AS/introspection
  - kiểm issuer, audience, exp, scope, cnf theo contract
  - kiểm user/tenant/object-level permissions
  - bảo vệ cache TTL và fail-closed behavior
```

Một AS có thể trả `active:true` nhưng thiếu field `exp`. Vì `exp` optional theo RFC 7662, đây **không tự động là lỗi RFC**. Tuy nhiên nếu **orders-api yêu cầu `exp` để bảo đảm expiry và cache budget**, thiếu `exp` là **vi phạm AS–RS contract** và RS nên từ chối theo policy.

**Không lấy ngày hết hạn từ Client-provided `X-Token-Expires`, query parameter, hoặc tên token** để lấp metadata thiếu. Đó là dữ liệu không được AS xác minh.

## 19. Clock skew: đồng hồ không đồng bộ có thể tạo lỗi expiry giả

Giả sử:

```text
AS clock đúng: 12:00:00
RS clock nhanh: 12:00:04
Token exp:      12:00:03
```

AS vừa đánh giá token còn hợp lệ tại một thời điểm, nhưng RS đối chiếu `exp` trên đồng hồ nhanh có thể coi expired sớm. Nếu RS đồng hồ chậm, rủi ro ngược lại: **chấp nhận token sau khi hết hạn thực** nếu chỉ dựa vào timestamp local.

Biện pháp:

- Đồng bộ giờ bằng NTP/nguồn thời gian tin cậy, monitor drift giữa AS và RS.
- Dùng **UTC/`Instant`** cho absolute expiry, không tính bằng local timezone.
- Định nghĩa **clock tolerance/leeway hữu hạn** theo threat model/contract.
- Không dùng leeway để bỏ qua `active:false` do AS trả.
- Không kéo dài positive cache vượt **revocation staleness/expiry budget**.
- Với operation nhạy cảm, có thể yêu cầu **fail closed tại exp** thay vì khoan dung với đồng hồ chậm.

**Leeway là nới cửa sổ chấp nhận** nên có security cost. Nếu cần một grace period do AS chủ động thiết kế, nó phải được thể hiện trong contract/state; **không tự thêm vài phút ở RS chỉ để tránh 401**.

## 20. Ranh giới `exp` chính xác: trước, bằng và sau

Mặc định với RS không áp dụng positive leeway:

| Thời gian RS | `exp=1000` | Kỳ vọng |
| --- | --- | --- |
| `now=999` | Chưa tới hạn | Vẫn cần AS active và các policy khác |
| `now=1000` | Đúng mốc | **Expired** |
| `now=1001` | Đã qua mốc | **Expired** |
| `now=0` do clock không hợp lệ | Không đáng tin | Cần phát hiện clock fault; không cấp quyền tùy tiện |

So sánh bằng Java:

```java
import java.time.Clock;
import java.time.Instant;

boolean expiredAtOrBefore(Instant expiration, Clock clock) {
    return !expiration.isAfter(clock.instant());
}
```

Phải **không sử dụng timezone của máy để parse epoch seconds như local datetime**. Với `Instant.ofEpochSecond(...)` thì đã ở mốc UTC.

Nếu `exp` trả dưới dạng JSON numeric fraction, Java parser/HTTP client có thể biểu diễn bằng `BigDecimal`; tránh ép `longValue()` mà không kiểm nếu contract cho phép fractional NumericDate. Nên **thỏa thuận một biểu diễn rõ ràng** và unit test.

## 21. Token có `active:true` nhưng `exp` trong quá khứ: xử lý thế nào?

AS response minh họa:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "exp": 1893456000
}
```

Giả sử `now > 1893456000`. Đây là dấu hiệu **metadata mâu thuẫn** theo profile yêu cầu `exp`. RS nên:

1. **Từ chối token**, không coi `active:true` đủ để bỏ qua expiry.
2. Ghi sự kiện **AS–RS contract/clock inconsistency** ở mức không lộ token.
3. Kiểm liệu `exp` và now đang cùng đơn vị (giây hay milliseconds) và clock drift.
4. Kiểm AS replica lag, cache hoặc một AS bug.
5. Không “sửa” expiry thành `now+600s`.

**Không cần Client biết AS clock bug hay grant state**. Một phản hồi Bearer `invalid_token` có thể đủ, trong khi metrics/alert tách nguyên nhân nội bộ nếu được xác minh.

## 22. Không có `exp`: ba lựa chọn thiết kế rõ ràng

RFC 7662 **không yêu cầu `exp` trong mọi response thành công**. Với opaque access tokens, RS có ba hướng:

| Phương án | Điều kiện an toàn | Đánh đổi |
| --- | --- | --- |
| **A. Bắt buộc `exp` theo AS–RS contract** | AS cung cấp và RS validate chặt | Dễ cap cache TTL, fail closed khi thiếu |
| **B. Tin AS `active` với không cache hoặc TTL rất ngắn** | AS hợp đồng rõ về expiry state, introspect thường xuyên | Tăng AS QPS và availability dependency |
| **C. AS cung cấp expiry qua một field/profile khác** | Metadata được xác minh, contract version rõ, validator chính xác | Tăng complexity, không tự suy từ raw token |

**Không được**:

```text
if exp_missing:
    exp = now + 10 years
    mark_active = true
```

Trong **token-bound high-security API**, A thường đơn giản để audit. Với AS legacy chỉ trả `active`, B có thể phù hợp theo risk assessment. Dù chọn gì, **không tự coi thiếu exp là “không bao giờ hết hạn”** nếu AS định nghĩa token hữu hạn.

## 23. Opaque token so với JWT khi kiểm expiration

| Thuộc tính | Opaque access token | JWT access token |
| --- | --- | --- |
| Đọc được `exp` từ raw token? | **Không được giả định**, thường opaque reference | Có nếu token là JWT và payload được parse sau verify |
| Trust nguồn `exp` | AS/introspection hoặc contract tương đương | Claim trong **JWT đã xác minh chữ ký, issuer, audience, algorithm** |
| AS outage | Cache miss không có trạng thái mới | Có thể verify locally nếu trusted keys/metadata sẵn |
| Revoke sớm | Introspection có thể phản ánh revoke theo cache/replication | Local verification thường không biết revoke nếu thiếu state bổ sung |
| Error cho expired tại RS | Bearer `invalid_token` | Bearer `invalid_token` |
| Privacy raw token | Opaque không tự lộ claims | JWS payload thường đọc được, không được xem là mã hóa |

**Không fallback giải mã opaque token như JWT** khi AS timeout. Chuỗi opaque có thể tùy ý, không có chữ ký JWT để RS tự verify.

JWT có `exp` trong payload chưa **được verify chữ ký** cũng không phải nguồn tin cậy. Cả hai loại token đều cần **issuer/audience/scope/subject/sender-binding và object authorization** đúng policy, không chỉ kiểm thời gian.

## 24. Token hết hạn trong lúc một request đang xử lý

Một request có thể đi qua nhiều bước:

```text
t0 = 12:00:00: token active, còn 2s
t1 = 12:00:01: RS tạo Authentication, kiểm scope
t2 = 12:00:03: token vừa hết hạn
t3 = 12:00:04: DB write đang chạy
```

Không có một quy tắc OAuth chung yêu cầu mọi Resource Server phải **hủy transaction ngay tại giây `exp`** nếu token được xác minh tại đầu request. Cần có **operation authorization policy** rõ:

- **Thông thường:** xác minh token tại request admission; thao tác ngắn hoàn tất theo transaction boundaries. Tránh giữ open-ended stream/session chỉ dựa vào một lần xác minh.
- **Hành động nhạy cảm hoặc dài:** có thể **recheck expiry/revocation/authorization trước commit** hoặc trước bước irreversible, theo SLO/risk.
- **Streaming/WebSocket:** định nghĩa token lifetime/session renewal/re-authentication và ngắt khi hết hạn theo contract.
- **Background jobs:** không tự lưu `Authentication` của HTTP request rồi dùng mãi; dùng delegated short-lived capability/workload identity phù hợp.

**Không tự tạo nguyên tắc “mọi request phải thành công nếu bắt đầu trước exp”** mà không đánh giá khả năng thao tác kéo dài hàng giờ. Và không mặc định một token expired giữa transaction nghĩa AS phải rollback toàn bộ business operation; đó là quyết định ứng dụng.

## 25. Introspection caching: TTL không được làm “hồi sinh” token hết hạn

Một RS có thể cache kết quả introspection `active:true` để giảm độ trễ. Tuy nhiên **cache TTL là cửa sổ tái sử dụng snapshot**, không phải hạn sử dụng mới của token.

```text
AS: T1 active=true, exp=12:00:03
RS: policy positive cache max TTL = 10 seconds
Cache insert at 12:00:00

Sai:
    Cache hit tới 12:00:10 cho T1.

Đúng:
    TTL thực <= 3 seconds,
    và luôn chặn nếu now >= exp.
```

Một công thức tư duy:

```text
positive_ttl = min(
  maximum_cache_ttl,
  max(0, exp - now),
  revocation_staleness_budget,
  other_resource_security_limits
)
```

Các giới hạn có thể cần **bảo thủ hơn** nếu AS replica lag, introspection mất thời gian, có nguy cơ clock skew hoặc sự kiện revoke không được truyền kịp. `exp` là field optional trong RFC 7662 nên công thức trên áp dụng khi **AS–RS contract cung cấp expiry đáng tin**.

| Cache policy | Hệ quả |
| --- | --- |
| `expireAfterWrite` TTL đã cap theo `exp` | Hữu hạn, có thể phù hợp |
| `expireAfterAccess` reset TTL mỗi hit | Dễ kéo dài chấp nhận token đã hết hạn nếu không có hard cap |
| `refreshAfterWrite` giữ entry cũ trong lúc revalidate | Cần kiểm stale-result semantics rất chặt |
| “Stale-if-error vô hạn” | **Không an toàn** cho security decision |
| Cache miss → introspection timeout → cho qua | **Fail-open**, không được |
| Cache hit còn TTL → tiếp tục scope/object policy | Có thể phù hợp nếu security budget cho phép |

**Dùng hash/HMAC để làm cache key chỉ giảm bề mặt lộ raw token**, không giải quyết expiry/revocation. Không dùng `sub` làm token-cache key: cùng user có thể có nhiều tokens khác nhau về `exp`, scope, audience, trạng thái revoke.

## 26. Race giữa AS response, expiry và ghi cache

Một AS có thể đánh giá token active tại `t0`, nhưng response đến RS tại `t1`:

```text
12:00:00.900 AS đánh giá T1 active, exp=12:00:01.000
12:00:01.100 RS nhận JSON active=true
12:00:01.110 RS tính cache TTL
```

Nếu RS chỉ tin `active:true` mà không đối chiếu `exp` với **thời gian tại RS**, nó có thể chấp nhận token **đã hết hạn trước khi nhận response**. Với AS–RS contract cung cấp expiry, RS phải từ chối hoặc tránh cache positive khi token đã tới hạn.

Một race khác là token **bị revoke ngay sau lúc AS kiểm**, nhưng RS chưa nhận event. Đối với revoke, ngay cả token `exp` còn xa vẫn có thể stale; vì vậy **expiry TTL và revocation TTL là hai giới hạn độc lập**.

Các quy tắc:

1. Dùng **clock đã đồng bộ** và contract rõ về NumericDate.
2. Kiểm `exp` trước **khi trả principal mới** và khi dùng cached principal.
3. Không tính TTL từ `expires_in` lấy ở Client nếu RS không có AS evidence.
4. Cache key phải tách **token, issuer/RS, policy/tenant trust context**.
5. Cache invalidation cần xem xét **loader cũ ghi lại value sau event revoke** (generation/tombstone hoặc TTL ngắn).
6. Khi AS không có kết quả mới đáng tin, **không gia hạn entry đã expired**.

**Đừng dùng `active:true` như một lời cam kết token sẽ còn hợp lệ trong N giây sau introspection**. Đó là snapshot theo AS policy tại thời điểm nó kiểm; RS phải tôn trọng expiry và consistency budget.

## 27. Client nên refresh access token khi nào?

Một Client biết thời lượng access token từ AS token response có thể **chủ động xin token mới trước khi hết hạn**, nhằm giảm HTTP 401 trên user journey:

```text
AS cấp access_token T1 và expires_in=600s

Client:
  t0: nhận T1
  t0+540s: nếu có refresh token hợp lệ, chủ động refresh
  t0+600s: T1 hết hạn theo contract
```

Các mốc 540/600 giây là **ví dụ**, không phải quy định bắt buộc. Client cần dùng **monotonic elapsed time** để đo duration, lưu thời điểm nhận, network transit buffer và tránh race khi request nằm trong hàng đợi. **Không tự kéo dài hạn token**.

Khi RS trả **401 `invalid_token`**:

- Có thể xin access token mới **nếu Client đã được cấp refresh token và còn điều kiện sử dụng**.
- Retry request **tối đa có giới hạn** sau khi lấy token mới; không retry cùng T1 đã bị từ chối liên tục.
- Nếu refresh grant trả `invalid_grant`, thường cần **reauthorization/reauthentication** tùy Client UX và policy.
- Nếu AS token endpoint timeout hoặc 5xx, phân loại **availability error**, đừng tự xóa user session chỉ vì dependency lỗi.
- Không assume một 401 từ bất kỳ host nào là OAuth invalid-token của RS tin cậy; tránh credential forwarding/refresh loops sang endpoint giả.

**RS không tự quyết định Client cần refresh token ngay lập tức.** Challenge `invalid_token` báo access token không được chấp nhận; Client chọn hành vi theo grant/profile và quyền sở hữu refresh token.

## 28. Single-flight refresh và refresh token rotation

Ứng dụng mobile/SPA/BFF có thể gửi 10 API requests đồng thời bằng cùng access token T1 vừa hết hạn:

```mermaid
sequenceDiagram
    autonumber
    participant U as UI / API callers
    participant C as Client token manager
    participant R as Resource Server
    participant A as Authorization Server
    U->>R: Request 1...10, Bearer T1 expired
    R-->>U: 401 invalid_token
    U->>C: Ask for refresh
    Note over C: Single-flight: one refresh promise/lock
    C->>A: grant_type=refresh_token, R1
    A-->>C: T2, optionally rotated R2
    C-->>U: New access token T2
    U->>R: Retry bounded requests using T2
```

**Vì sao single-flight quan trọng?**

- Nhiều tabs/threads cùng refresh có thể làm **refresh token rotation races**.
- Nếu AS rotate R1→R2, request thứ hai dùng R1 có thể bị coi là **reuse** theo AS replay-detection policy.
- Client có thể mất response T2/R2 do timeout dù AS đã commit rotation; retry nguyên R1 không phải lúc nào an toàn.
- Hàng nghìn Clients cùng refresh ở một mốc đồng bộ có thể tạo **refresh storm**.

Thực hành:

1. Token manager tạo **một refresh operation đang chạy** cho một session/grant, còn các API callers khác chờ kết quả.
2. Cập nhật **access+refresh token state atomically** theo bảo vệ storage của Client.
3. Retry API có hạn, không lặp vô hạn giữa 401 và refresh.
4. Dùng jitter khi chủ động refresh để giảm đồng loạt.
5. Không gửi refresh token đến **orders-api**.
6. Không coi mọi `401` là expired (nó có thể là revoked, wrong audience, token unknown).

**RFC 9700 security guidance** yêu cầu cơ chế phát hiện replay thích hợp cho refresh tokens của public clients (ví dụ sender-constraining hoặc rotation), theo profile áp dụng. **Refresh token rotation không đồng nghĩa Bearer access token có thể dùng lại sau `exp`**; đây là hai vòng đời khác.

## 29. BFF, SPA, mobile và machine-to-machine xử lý expiry khác nhau

| Client type | Có refresh token không? | Phản ứng phù hợp khi access token expired |
| --- | --- | --- |
| **BFF/server-side confidential Client** | Có thể, được giữ server-side | Server/BFF refresh có kiểm soát, cookie/session theo policy |
| **Mobile public Client** | Có thể, theo AS policy và secure storage | PKCE/authorization code ban đầu, refresh rotation/binding và single-flight |
| **SPA browser public Client** | Tùy AS security policy | Cân nhắc BFF; nếu có refresh token, bảo vệ rotation, storage, XSS |
| **Backend machine-to-machine** | Thường không cần refresh token với `client_credentials` | Xin access token mới bằng Client auth khi cần |
| **CLI/dev tool** | Tùy device/authorization flow | Theo grant/UX, xin token mới hoặc reauthorize |

**Không có quy tắc “mọi Client đều có refresh token”.** AS có quyền quyết định refresh token issuance dựa trên grant, Client type và risk profile.

**Không đưa refresh token vào `localStorage` như một lời khuyên mặc định cho SPA**. Trình duyệt có rủi ro XSS/exfiltration; kiến trúc BFF, cookies bảo vệ và các mô hình token manager cần threat-model riêng.

Với `client_credentials`, máy chủ thường có thể xin token mới bằng chính Client authentication, không cần giả lập user refresh flow. Nếu AS tạm không sẵn sàng, phải có **retry budget và fail-closed**, không dùng token expired để “giữ service chạy”.

## 30. DPoP và mTLS không được bỏ qua expiry

Opaque access token có thể là **sender-constrained token**:

- **DPoP (RFC 9449):** token gắn `cnf.jkt`, Client trình DPoP proof signed bằng private key; RS kiểm `ath`, `htm`, `htu`, `iat`, `jti` và nonce khi áp dụng.
- **mTLS certificate-bound token (RFC 8705):** token gắn `cnf["x5t#S256"]`, RS đối chiếu thumbprint với **authenticated client certificate** của kênh Client→RS.

Nhưng dù Client có **proof đúng**, một access token đã expired vẫn phải bị từ chối:

```text
AS says active=false
DPoP proof signature valid
Proof URL/method correct

Decision: DENY (the access token is not active)
```

Tương tự, token `active:true` và còn hạn **không tự cho phép request thiếu DPoP proof hoặc sai mTLS certificate**. Đây là các phép kiểm **độc lập**.

**Không nhầm proof `iat` với token `exp`.** `iat` trong DPoP proof là thời điểm phát proof để kiểm freshness; token `exp` xác định hạn access token. Một proof mới **không gia hạn** access token cũ.

Nếu token yêu cầu DPoP profile, RS không được tự downgrade `Authorization: DPoP` thành Bearer-only khi AS chậm hoặc token expired. **Sender-constraining giảm nguy cơ replay token bị đánh cắp, không biến token hết hạn thành hợp lệ.**

## 31. Tenant, audience và expiry: vì sao lỗi cần được phân loại đúng?

Một token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "user-42",
  "tenant_id": "acme",
  "exp": 1893456000
}
```

Các request:

| Request | State/constraint | Kết quả |
| --- | --- | --- |
| `GET /api/tenants/acme/orders/A-42` | Token active, còn hạn, owner/tenant đúng | Có thể cho phép |
| `GET /api/tenants/beta/orders/B-81` | Tenant claim Acme, request Beta | Từ chối tenant authorization (403/404 theo policy) |
| Gửi token orders sang `billing-api` | Sai audience | Không xác thực token cho billing (thường 401) |
| Gửi token sau `exp` | Expired | Không xác thực, thường 401 |
| POST refund với chỉ `orders.read` | Thiếu required scope | 403 `insufficient_scope` khi phù hợp |

**Không dùng lỗi “expired” để che giấu toàn bộ các policy denies nội bộ**: điều đó làm Client refresh vô ích và có thể tạo churn. Nhưng cũng **không tiết lộ tenant/object existence** chỉ để giải thích lý do từ chối. Cần cân bằng **semantics vận hành và privacy**.

Với **multi-tenant + AS issuer federation**, token expiry/issuer/audience/tenant context phải đến từ **trusted AS**. Không dùng issuer URL hoặc `tenant_id` do Client khai để chọn introspection endpoint rồi gửi raw bearer token tùy ý; đây là nguy cơ **SSRF và token exfiltration**.

## 32. Spring Boot Resource Server: cấu hình opaque token introspection

Với **Spring Boot 3.x / Spring Security 6.x Servlet MVC**:

```kotlin
// build.gradle.kts: version do project/BOM quản lý.
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: rs-orders
          client-secret: ${ORDERS_INTROSPECTION_SECRET}
```

**RS credential phải được quản lý trong secret manager** và gửi chỉ tới AS endpoint tin cậy qua TLS. Nó khác refresh token hoặc Bearer token của Client.

Một filter chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfig {
  @Bean
  SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(opaque -> {}))
        .build();
  }
}
```

Đây là ví dụ cho **stateless API nhận Bearer token trong header**; nếu có browser cookie/session thì cần đánh giá **CSRF**, không tùy tiện disable. `securityMatcher("/api/**")` không bảo vệ route khác, vì thế phải có **fallback SecurityFilterChain** được thiết kế rõ.

**Đừng mặc định rằng `scope` đủ để kiểm tenant/order ownership**. `hasAuthority` chỉ kiểm authority; object-level permission vẫn ở business policy.

**Spring có thể tự tạo và dùng introspector từ các `opaquetoken` properties**, nhưng khả năng kiểm issuer/audience/expiry extension fields phụ thuộc AS–RS contract và config/decorator bổ sung. Để yêu cầu `exp` bắt buộc, dùng mẫu ở mục tiếp theo.

## 33. Spring decorator: reject nếu `exp` thiếu, sai kiểu hoặc đã tới hạn

Khi AS–RS contract bắt buộc `exp`, có thể bọc introspector chuẩn. Ví dụ **Java 17**, giả định `exp` được Spring chuyển thành `Instant` hoặc **NumericDate nguyên giây**:

```java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ExpiryPolicyOpaqueIntrospector
    implements OpaqueTokenIntrospector {

  private final OpaqueTokenIntrospector delegate;
  private final String expectedIssuer;
  private final String expectedAudience;
  private final Clock clock;

  public ExpiryPolicyOpaqueIntrospector(
      OpaqueTokenIntrospector delegate,
      String expectedIssuer,
      String expectedAudience,
      Clock clock) {
    this.delegate = delegate;
    this.expectedIssuer = expectedIssuer;
    this.expectedAudience = expectedAudience;
    this.clock = clock;
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String token) {
    // Delegate gọi AS, từ chối RFC 7662 active:false và bảo vệ
    // caller credentials/HTTP contract theo implementation.
    OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

    Object issuer = principal.getAttribute("iss");
    Object audience = principal.getAttribute("aud");
    Instant exp = parseIntegerEpochSeconds(principal.getAttribute("exp"));

    if (!expectedIssuer.equals(issuer)
        || !includesAudience(audience, expectedAudience)
        || exp == null
        || !exp.isAfter(clock.instant())) {
      throw new BadOpaqueTokenException(
          "Opaque token rejected by expiry/resource policy");
    }
    return principal; // Không tự bổ sung scope hoặc thay sub.
  }

  private static boolean includesAudience(Object value, String expected) {
    if (value instanceof String single) {
      return expected.equals(single);
    }
    return value instanceof Collection<?> many && many.contains(expected);
  }

  private static Instant parseIntegerEpochSeconds(Object value) {
    try {
      if (value instanceof Instant instant) {
        return instant;
      }
      if (value instanceof Number number) {
        // Tránh làm tròn số thập phân hoặc overflow silent.
        long seconds = new BigDecimal(number.toString()).longValueExact();
        return Instant.ofEpochSecond(seconds);
      }
    } catch (NumberFormatException
             | ArithmeticException
             | DateTimeException invalid) {
      return null;
    }
    return null;
  }
}
```

### Vì sao code không parse trực tiếp raw token?

**Opaque token không có định dạng claims bắt buộc**. `principal.getAttribute("exp")` chỉ đáng tin vì **delegate đã hỏi AS qua introspection** và kiểm response. Code không được:

```java
// SAI: không thể mặc định opaque token là JWT có payload exp.
// parseJwtWithoutSignatureVerification(rawToken)
```

### Hợp đồng/giới hạn của decorator

- `active` vẫn do **trusted delegate** xử lý; một `active:false` phải làm authentication fail.
- `iss`, `aud`, `exp` **optional theo RFC 7662** nhưng ở đây **bắt buộc theo policy ứng dụng**.
- `exp` dạng fractional NumericDate **bị từ chối** trong mẫu này; nếu AS profile cho phép fractions, bổ sung parser chính xác.
- `Instant` từ introspector cũng có thể là kết quả đã được client library chuyển kiểu; test với AS response thật.
- Không xử lý `nbf`, token kind, tenant, grant state, user suspension hoặc sender-binding; những policy này phải bổ sung theo contract.
- Code chỉ trả **principal**; HTTP 401/challenge do **Spring authentication failure path** quyết định.
- Nếu AS timeout, **không bắt ngoại lệ rồi trả principal hợp lệ giả**.
- Cần bổ sung **HTTP connect/read deadline, TLS, secret management, caching policy** ở đúng layer khi dùng production.

**Không áp decorator này cho mô hình AS không phát `exp`** rồi âm thầm gán max TTL dài. Hãy chọn contract minh bạch hoặc cơ chế validation khác theo yêu cầu bảo mật.

## 34. Gắn đúng introspector vào filter chain và kiểm lỗi ngoài controller

Với một Spring config dùng delegate chuẩn:

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class ExpiryOpaqueConfig {

  @Bean
  OpaqueTokenIntrospector expiryOpaqueIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);
    return new ExpiryPolicyOpaqueIntrospector(
        delegate, "https://auth.example.test",
        "https://orders.example.test", Clock.systemUTC());
  }
}
```

```java
// Đoạn này là phần đăng ký trong SecurityFilterChain đang dùng:
// .oauth2ResourceServer(oauth2 -> oauth2
//     .opaqueToken(opaque -> opaque
//         .introspector(expiryOpaqueIntrospector)))
```

**Quan trọng:**

1. Đừng tạo một `RestTemplate` hoặc introspector có expiry policy nhưng **SecurityFilterChain lại dùng bean khác**.
2. Với **nhiều SecurityFilterChain**, phải kiểm API route đang match đúng chain.
3. `@ControllerAdvice` chỉ bắt exception đi qua MVC; lỗi authentication có thể xảy ra **trong filter trước Controller**, nên không mặc định ControllerAdvice sẽ chuyển expiry thành JSON 401.
4. Một `BearerTokenAuthenticationEntryPoint` hoặc entry point handler tương đương phải được cấu hình và test đúng với version Spring.
5. Đừng biến mọi `AuthenticationException` thành “expired”; nhiều exception là **AS network outage hoặc caller secret failure**.
6. Có thể dùng custom mapping/typed errors cho outage nhưng phải giữ **fail closed và challenge semantics**.

Mục tiêu của code là **siết policy expiry sau introspection**, không viết lại HTTP RFC 7662 từ đầu. Kiểm constructors/APIs thực tế theo phiên bản Spring Security đang triển khai.

## 35. Thiết kế phân loại lỗi và HTTP responses trong Spring

Một kiến trúc có thể phân loại lỗi thành ba lớp:

```text
Authentication failure:
  missing/invalid/expired Bearer token
  -> usually 401 Bearer challenge

Authorization failure:
  authenticated but lacking scope/tenant/object rights
  -> usually 403 or policy-driven 404

Authentication dependency failure:
  AS introspection timeout, AS caller secret invalid, AS 5xx
  -> fail closed, operational status (e.g. 503)
```

**Không được nhầm** failure **khi xác thực user token** với failure **khi RS gọi AS**. Một thư viện có thể gói lỗi cả hai thành `OAuth2AuthenticationException` hoặc subtype; **không thể suy status từ exception class chung**.

### Một hướng thiết kế typed errors

```text
Trusted HTTP introspection adapter:
    records AS transport/caller errors
    -> returns metadata ONLY when protocol response valid
    -> raises typed VerificationUnavailable on timeouts/5xx

Spring authentication provider/filter:
    receives invalid-token from trusted introspector
    -> maps to 401 Bearer invalid_token

Operational error path:
    receives VerificationUnavailable
    -> fails closed, may map to 503 with no-store

Route/business authorization:
    receives authenticated principal lacking scope/permissions
    -> maps to 403/404 according to contract
```

Đây là **mô hình luồng**, không phải tên classes/API built-in có thể copy nguyên. Triển khai `VerificationUnavailable` và filter/error handling sao cho không bypass Spring security, không nuốt lỗi trên thread khác và không để response 503 đi kèm thông tin xác thực chưa được xác minh.

### Không lộ lý do expiry quá chi tiết

Một Client-facing body phù hợp có thể chỉ là:

```json
{
  "type": "https://docs.example.test/problems/invalid-access-token",
  "title": "Access token is invalid",
  "status": 401,
  "requestId": "req-90e2"
}
```

Body JSON trên là **application-specific Problem Details convention**, **không thay thế `WWW-Authenticate`** theo RFC 6750 khi challenge Bearer là bắt buộc. Phải giữ **HTTP status/header/body nhất quán**; tránh chứa `sub`, token raw hoặc secret nội bộ.

## 36. Unit test expiry policy với `Clock` kiểm soát được

Một test chỉ kiểm token expiration nên tránh dựa trên `Instant.now()` thật vì test có thể chập chờn tại boundary. Dùng **`Clock.fixed`** và fake delegate đã tạo principal để test pure policy.

Ví dụ JUnit 5 cho `ExpiryPolicyOpaqueIntrospector`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class ExpiryPolicyOpaqueIntrospectorTest {
  private static final Instant NOW = Instant.ofEpochSecond(2_000_000_000L);
  private static final String ISS = "https://auth.example.test";
  private static final String AUD = "https://orders.example.test";

  private static OAuth2AuthenticatedPrincipal principal(Object exp) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "iss", ISS,
            "aud", List.of(AUD),
            "scope", "orders.read",
            "exp", exp),
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
  }

  private static ExpiryPolicyOpaqueIntrospector policy(
      OpaqueTokenIntrospector fakeDelegate) {
    return new ExpiryPolicyOpaqueIntrospector(
        fakeDelegate, ISS, AUD, Clock.fixed(NOW, ZoneOffset.UTC));
  }

  @Test
  void acceptsFutureExpiration() {
    var tested = policy(token -> principal(NOW.plusSeconds(60)));
    assertEquals("user-42", tested.introspect("T1").getName());
  }

  @Test
  void rejectsAtExactExpirationBoundary() {
    var tested = policy(token -> principal(NOW));
    assertThrows(BadOpaqueTokenException.class,
        () -> tested.introspect("T1"));
  }

  @Test
  void rejectsPastExpiration() {
    var tested = policy(token -> principal(NOW.minusSeconds(1)));
    assertThrows(BadOpaqueTokenException.class,
        () -> tested.introspect("T1"));
  }

  @Test
  void rejectsNumericDateOverflow() {
    var tested = policy(token -> principal(
        new java.math.BigDecimal("999999999999999999999999")));
    assertThrows(BadOpaqueTokenException.class,
        () -> tested.introspect("T1"));
  }

  @Test
  void propagatesInactiveTokenFailure() {
    AtomicInteger calls = new AtomicInteger();
    OpaqueTokenIntrospector inactive = token -> {
      calls.incrementAndGet();
      throw new BadOpaqueTokenException("AS: inactive");
    };
    assertThrows(BadOpaqueTokenException.class,
        () -> policy(inactive).introspect("T1"));
    assertEquals(1, calls.get());
  }
}
```

**Lưu ý phạm vi:** fake delegate chỉ mô phỏng `OAuth2AuthenticatedPrincipal`/exception; nó **không chứng minh Spring gọi AS HTTP, validate `active`, gửi RS caller credential hoặc build Bearer challenge**. Những điều đó cần integration tests.

### Test dữ liệu thiếu `exp`

`Map.of` không cho giá trị null, nên để kiểm missing attribute, tạo map **không chứa khóa `exp`**:

```java
var attributesWithoutExp = Map.<String, Object>of(
    "iss", ISS,
    "aud", List.of(AUD),
    "scope", "orders.read");

var noExpiryPrincipal = new DefaultOAuth2AuthenticatedPrincipal(
    "user-42", attributesWithoutExp,
    List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));

var tested = policy(token -> noExpiryPrincipal);
assertThrows(BadOpaqueTokenException.class,
    () -> tested.introspect("T1"));
```

**Các trường `iss`, `aud` và `exp` chỉ bắt buộc trong policy của test này**; không tuyên bố RFC 7662 yêu cầu chúng toàn cầu.

## 37. Integration test và ma trận lỗi 401/403/503

### Phải đi qua Spring Bearer filter, không chỉ mock principal

Spring Security Test `opaqueToken()` post-processor và `@WithMockUser` giúp test authorization với principal giả lập. Tuy nhiên chúng **có thể bypass `OpaqueTokenIntrospector` và HTTP introspection**, nên một test như thế không chứng minh expiry handling của AS hoặc Bearer challenge end-to-end.

Một bài integration test thực phải bao gồm:

1. HTTP request với `Authorization: Bearer test-token` qua `SecurityFilterChain` thật.
2. Test AS/stub trả RFC 7662 response/transport failure có kiểm soát.
3. RS introspector thật và policy decorator được inject đúng bean.
4. Assertion **status + `WWW-Authenticate` header + response body**, không chỉ assert 401.
5. Assertion Controller/Service **không chạy** khi token inactive/expired.
6. Negative tests cho wrong audience, wrong issuer, scope, clock boundary, AS outage.
7. Kiểm raw token/RS secret không xuất hiện trong debug HTTP logs, tracing hoặc exception body.

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration test client
    participant F as Spring Bearer filter
    participant I as OpaqueTokenIntrospector + expiry policy
    participant A as Stub AS /introspect
    participant S as Orders service
    T->>F: Authorization: Bearer test-expired
    F->>I: introspect(test-expired)
    I->>A: POST /introspect with RS client auth
    A-->>I: HTTP 200 {"active":false}
    I--xF: Invalid token
    F-->>T: HTTP 401 Bearer invalid_token
    Note over S: Không được gọi
```

### MockMvc skeleton

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.hamcrest.Matchers.containsString;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

// Cần @SpringBootTest + @AutoConfigureMockMvc và
// HTTP test AS fixture có các responses dưới đây.
class ExpiredTokenHttpIntegrationTest {
  @Autowired MockMvc mvc;

  @Test
  void expiredAccessTokenIsChallenged() throws Exception {
    // Test AS: token="test-expired" => HTTP 200 {"active":false}
    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION, "Bearer test-expired"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("invalid_token")));
  }

  @Test
  void missingTokenGetsBearerChallenge() throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("Bearer")));
  }
}
```

Đây là **test skeleton**, không phải class chạy độc lập. Cần test AS server, cấu hình URI/secret, test Spring context và endpoint bảo vệ. **Status/challenge là kỳ vọng của Bearer contract ứng dụng**, phải kiểm implementation thực; nếu app dùng entry point khác, điều chỉnh theo contract mà vẫn tuân Bearer semantics.

### Ma trận chi tiết

| ID | Tín hiệu/đầu vào | Kỳ vọng của RS |
| --- | --- | --- |
| E01 | Protected route không có Bearer | 401 + Bearer challenge, không bịa lỗi expired |
| E02 | Bearer syntax malformed | Error theo `invalid_request`/resolver policy |
| E03 | Token active, `exp` trong tương lai | Có thể authentic; tiếp tục scope/object |
| E04 | AS `active:false` vì expired | Từ chối; thường 401 `invalid_token` |
| E05 | AS `active:false` vì revoke | Từ chối; không cần tiết lộ revoke |
| E06 | AS `active:false` vì unknown token | Từ chối; không suy nguyên nhân cụ thể |
| E07 | AS 200 thiếu `active` | Contract violation; không accept |
| E08 | AS 200 `active` sai kiểu | Reject, không parse string là true tùy tiện |
| E09 | `active:true` và `exp=now-1` | Reject theo expiry policy |
| E10 | `active:true` và `exp=now` | Reject đúng boundary |
| E11 | `active:true` và `exp=now+1` | Có thể accept nếu các policy khác đạt |
| E12 | `exp` thiếu, contract bắt buộc | Reject; không gán expiry giả |
| E13 | `exp` là milliseconds nhưng client đọc giây | Schema/contract test phát hiện |
| E14 | `exp` có overflow/noninteger trái contract | Reject |
| E15 | RS clock nhanh hơn AS 5 giây | Test false-expiry và policy leeway |
| E16 | RS clock chậm hơn AS 5 giây | Test không accept vượt risk budget |
| E17 | `iat` trong tương lai nhưng không có `nbf` | Test policy không tự lẫn field |
| E18 | Token còn hạn nhưng sai issuer | Từ chối theo trust policy |
| E19 | Token còn hạn nhưng sai audience | Từ chối, không coi scope đúng là đủ |
| E20 | Token còn hạn, thiếu scope `orders.write` | 403 `insufficient_scope` khi phù hợp |
| E21 | Token active, đủ scope, sai order owner | 403/404 business policy |
| E22 | AS introspection HTTP 200 nhưng malformed JSON | Contract failure, fail closed |
| E23 | AS introspection HTTP 401/403 do RS secret | Dependency/caller failure, không suy expired |
| E24 | AS introspection HTTP 429 | Rate-limit/dependency handling, không cache token inactive |
| E25 | AS introspection HTTP 5xx | Fail closed, operational error classification |
| E26 | AS read timeout | Không coi token expired, không cấp quyền |
| E27 | AS TLS certificate verification fail | Không fallback HTTP, fail closed |
| E28 | Positive cache hit token còn hạn | Dùng trong TTL, vẫn check scope/object |
| E29 | Positive cache TTL dài hơn remaining `exp` | Hard cap không vượt expiry |
| E30 | Cache entry expired, AS timeout | Không stale-if-error vô hạn |
| E31 | AS revoke khi RS cache positive còn TTL | Staleness trong security SLO |
| E32 | Cache dùng `expireAfterAccess` kéo dài TTL | Test bắt lỗi hoặc enforce hard deadline |
| E33 | Refresh token hết hạn tại token endpoint | AS token endpoint `invalid_grant`, không phải RS Bearer error |
| E34 | Client secret sai tại token endpoint | `invalid_client` theo Client auth semantics |
| E35 | Refresh request network timeout | Không quy grant invalid khi chưa có response |
| E36 | 10 API requests đồng thời nhận `invalid_token` | Single-flight refresh và bounded retries |
| E37 | AS rotate R1→R2, retry R1 sau lost response | Test reuse/race handling của Client |
| E38 | Client credentials flow access token expired | Xin token mới bằng Client auth, không giả refresh user |
| E39 | DPoP proof valid nhưng access token expired | Reject |
| E40 | Token active nhưng DPoP proof thiếu/sai | Reject theo sender-bound profile |
| E41 | mTLS-bound token expired | Reject dù peer cert đúng |
| E42 | Token active, mTLS certificate sai | Reject, không downgrade |
| E43 | `active:false` AS response lộ lý do nội bộ trong error body | Privacy review; response tối thiểu |
| E44 | Một AS client-secret rotation gây introspection 401 | Alert dependency, không thống kê expired users |
| E45 | `AuthenticationEntryPoint` custom bắt sai exception | Test phân loại status/header toàn đường |
| E46 | Hai `SecurityFilterChain` cho API khác nhau | Test đúng introspector/decorator được gọi |
| E47 | Token hết hạn giữa request và DB commit | Theo operation policy, không tự sinh kết luận chung |
| E48 | WebSocket/stream sống dài sau expiry | Test session reauth/termination policy |
| E49 | Tenant mismatch dù token active còn hạn | Từ chối tenant policy, không gọi là expired |
| E50 | Token vừa issue, AS replica lag trả inactive | Không fail-open; quan sát false negatives |
| E51 | Header `WWW-Authenticate` chứa raw bearer token | Test phát hiện rò credential |
| E52 | HTTP 503 từ AS verification outage kích refresh vô hạn | Client bounded retry, không refresh storm |

**Phải có ít nhất E01–E12, E18–E30, E33–E36, E39–E42 và E45** cho một hệ có đầy đủ các profile tương ứng. Không cần chạy mọi test với token production; sử dụng stub AS và synthetic credentials.

## 38. Case study: hệ thống orders-api nhầm AS timeout thành access token expired

### 38.1. Bối cảnh

Một nền tảng thương mại giả định vận hành:

- **Authorization Server:** `https://auth.example.test`, cấp opaque access tokens thời hạn 10 phút.
- **Resource Server:** `orders-api` chạy Spring Security 6.x với RFC 7662 introspection.
- **Clients:** mobile và BFF, có refresh-token policy khác nhau.
- **Route:** `GET /api/orders/{id}` yêu cầu `SCOPE_orders.read` và đúng ownership/tenant.
- **RS positive introspection cache:** TTL tối đa 2 giây, có kiểm `exp` và revoke budget.
- **AS introspection HTTP client:** connect/read timeouts đã cấu hình ở HTTP client thực.

Khi AS bình thường:

```text
Request token active:
    RS -> AS -> HTTP 200 active:true
    RS -> Client -> 200 nếu scope+object đạt

Request token expired:
    RS -> AS -> HTTP 200 active:false
    RS -> Client -> 401 invalid_token
```

### 38.2. Bug đầu tiên: `catch(Exception)` biến AS timeout thành token expired

Một wrapper cũ có logic sai:

```java
// KHÔNG DÙNG: mọi lỗi AS bị coi là invalid token.
// try {
//     return delegate.introspect(accessToken);
// } catch (Exception anyFailure) {
//     throw new BadOpaqueTokenException("Access token expired");
// }
```

Lúc AS database chậm, introspection HTTP calls chạm **read timeout**, nhưng RS chuyển mọi timeout thành **Bearer 401 invalid_token**. Mobile Clients hiểu thành token đã hết hạn, cùng gửi refresh request đến AS.

Hệ quả:

1. AS vốn quá tải lại chịu thêm **refresh-token requests**.
2. Nhiều request song song dùng cùng refresh token dẫn đến **rotation races**.
3. Mobile có thể hiển thị **“session expired”** và logout người dùng dù access token chưa thật sự hết hạn.
4. Dashboards `invalid_token_total` tăng đột biến nhưng không thấy **`introspection_timeout`**, gây điều tra sai.
5. Retry storm làm outage kéo dài.

**Không có bằng chứng nào rằng token hết hạn** trong những request timeout. Đây là **sự cố phân loại lỗi** và availability, không phải kết quả AS token-state validation.

### 38.3. Quyết định sửa

Đội thay đổi:

- **Tách typed dependency errors** của introspection HTTP client với `active:false`/invalid Bearer path.
- **Fail closed** cả hai tình huống, nhưng ghi **reason categories** riêng.
- Với expired token thực sự: `401 Bearer invalid_token`.
- Với AS verification unavailable: lỗi vận hành `503` theo API contract, có handler bảo đảm không bypass authentication.
- Client nhận `503` sẽ **bounded backoff/jitter**, không tự refresh access token vô điều kiện.
- Client nhận `401 invalid_token` từ RS đáng tin có thể **refresh một lần với single-flight**, sau đó retry request có giới hạn.
- AS/RS dashboards tách **expired/invalid rejection, timeout, caller 401, 5xx, 403 insufficient_scope**.
- Cache dương giữ TTL ≤ `exp` và revocation budget, **không stale-if-error**.

### 38.4. Timeline sự cố

```mermaid
sequenceDiagram
    autonumber
    participant U as Mobile Client
    participant R as orders-api
    participant A as AS introspection
    participant T as AS token endpoint
    U->>R: GET /orders/42 + T1 (actually active)
    R->>A: Introspect T1
    A--xR: HTTP read timeout
    Note over R: Old bug: timeout -> expired
    R-->>U: 401 invalid_token (sai nguyên nhân)
    U->>T: refresh_token R1
    T-->>U: T2 and rotated R2
    U->>R: Retry GET + T2
    R->>A: Introspect T2
    A--xR: Timeout tiếp
    R-->>U: 401 invalid_token lần nữa
    Note over U,R: Refresh/retry storm nếu không có giới hạn
```

Trong bản sửa:

```text
AS timeout -> fail closed + operational 503
Client retry -> bounded with jitter, không tự refresh
AS active:false -> 401 invalid_token
Client refresh -> single-flight nếu có refresh token phù hợp
RS scope denied -> 403 insufficient_scope
Business order owner denied -> 403/404 per policy
```

**Lưu ý:** Việc trả `503` là **application-specific response contract cần kiểm thử**, không phải HTTP status mà một constructor `NimbusOpaqueTokenIntrospector` mặc định tự bảo đảm.

### 38.5. Bug thứ hai: cache dương sống quá `exp`

Một cache cũ dùng:

```java
// KHÔNG ĐỦ: 30 giây cố định bất kể token exp.
// Caffeine.newBuilder().expireAfterWrite(Duration.ofSeconds(30))
```

T1 còn **2 giây** đến `exp` nhưng cache entry lại có TTL **30 giây**. Khi Client tiếp tục dùng T1, RS có thể nhận cache hit và cấp Authentication mặc dù token đã hết hạn.

Sửa:

1. Lấy `exp` từ trusted AS metadata và **so time tại mỗi authentication** theo policy.
2. Cache per-entry TTL cap bởi remaining lifetime.
3. Không dùng `expireAfterAccess` để reset expiry theo request frequency.
4. Cần invalidation/TTL độc lập cho revoke và tenant membership state.
5. Test mốc **trước, đúng, sau `exp`** với `Clock.fixed`/test Ticker.

### 38.6. Bug thứ ba: sai semantics trên màn hình Client

UI cũ luôn hiển thị:

```text
401/403/503 -> "Phiên đăng nhập hết hạn"
```

Thiết kế mới phân biệt:

| Tín hiệu tin cậy | UX/Client behavior |
| --- | --- |
| `401 Bearer invalid_token` tại RS tin cậy | Refresh có giới hạn nếu có quyền, nếu không reauthorize |
| `401 Bearer challenge` do thiếu credential | Kiểm login/session state |
| `403 insufficient_scope` | Không refresh vô hạn; cần đúng quyền/consent/operation |
| `403/404 object/tenant denied` | Thông báo không có quyền hoặc tài nguyên không khả dụng |
| `503 verification unavailable` | Thông báo lỗi tạm thời, retry có giới hạn, giữ an toàn session |
| `400 invalid_grant` từ AS refresh endpoint | Reauthorization theo grant/session policy |
| AS token endpoint timeout | Không tự coi refresh token invalid, tránh reuse/rotation race |

### 38.7. Kết quả kiểm chứng cần đo

Không kết luận thành công chỉ vì số lượng 401 giảm. Đội phải đo:

- **Số 401 invalid_token có source từ AS inactive** so với cache-expired/contract rejects.
- **Introspection read/connect timeout rate** và AS 429/5xx.
- **Client refresh call rate** trên mỗi active session/grant và tỷ lệ reuse/race.
- **Thời gian token `exp` → RS cuối cùng không còn chấp nhận**, trên mọi pods/regions.
- **Revocation commit → RS cuối cùng từ chối**, tách với expiry.
- **403 insufficient_scope và object policy denies** để không trộn với expired.
- **p95/p99 API latency**, in-flight AS calls và cache hit ratio.
- Logs/APM không chứa **raw token, refresh token, RS Basic secret**.

**Kết luận case study:** Phân loại lỗi đúng giúp **Client phản ứng đúng**, giảm refresh storm và làm rõ incident. Nhưng thay `401` bằng `503` không tự làm hệ an toàn nếu có đường **fail-open, stale positive cache hoặc audience/tenant/object bypass**.

## 39. Runbook production và các anti-pattern về “token hết hạn”

### 39.1. Checklist review trước khi deploy

| Câu hỏi | Bằng chứng PASS |
| --- | --- |
| AS–RS contract có định nghĩa expiry và `active` rõ? | RFC 7662 contract tests |
| Có phân biệt AS HTTP 200 với `active:true`? | Test `active:false` → reject |
| `exp` bắt buộc hay tùy chọn trong RS profile? | Contract/policy version được duyệt |
| NumericDate dùng seconds, không lẫn milliseconds? | Boundary/time-unit tests |
| `now=exp` có bị từ chối đúng không? | `Clock.fixed` test |
| Clock sync/drift được đo? | NTP monitoring, alarm thresholds |
| Leeway có giới hạn và risk acceptance? | Security review |
| Token expired được phản hồi theo Bearer semantics? | HTTP 401 `WWW-Authenticate` test |
| Missing credential không gắn expired giả? | HTTP 401 challenge test |
| Missing scope không bị gọi là expired? | HTTP 403 `insufficient_scope` test |
| Tenant/object denial có tránh data disclosure? | 403/404 policy tests |
| AS timeout không bị đổi thành expired? | Fault injection và typed errors |
| AS introspection caller 401 không gây logout user? | Client behavior tests |
| Client không refresh/retry vô hạn? | Bounded single-flight/rotation tests |
| Refresh token được giữ ở Client/BFF, không gửi RS? | Endpoint/storage review |
| Token endpoint `invalid_grant` xử lý riêng? | AS token endpoint test |
| AS positive cache TTL không vượt token `exp`? | Cache Expiry/Ticker tests |
| Cache expired + AS outage không fail open? | Stale-if-error negative test |
| Revoke được enforce trong SLO? | Multi-RS/region revoke tests |
| Wrong audience/issuer bị chặn dù token active? | RS policy tests |
| DPoP/mTLS proof vẫn được kiểm dù token còn hạn? | Sender-bound negative tests |
| Proper Spring `SecurityFilterChain` được dùng? | HTTP filter integration test |
| AS endpoint/Client secret chỉ qua HTTPS trusted config? | TLS/secret management review |
| Logs không rò token/PII/credential? | APM/gateway/AS trace inspection |
| Metrics phân biệt invalid vs outage vs scope denial? | Dashboards với low-cardinality tags |
| Có playbook cho expiry spike/AS outage? | Operational runbook và owner |

### 39.2. Runbook khi 401 `invalid_token` tăng đột biến

**Bước 1 — xác nhận nguồn và dạng lỗi:**

1. Kiểm RS thực sự trả `WWW-Authenticate: Bearer error="invalid_token"` hay gateway/Client tự gán nhãn.
2. So sánh **AS introspection `active:false` rate** với **RS local `exp` rejects**.
3. Kiểm **AS 401/403 của RS introspection caller** riêng; không gộp vào user `invalid_token`.
4. Đối chiếu **AS uptime/5xx/429/read timeout**, đừng suy tất cả user tokens đồng loạt hết hạn.
5. Kiểm **token issuance TTL changes**, clock skew, cache policy deploy và grant/revocation events.

**Bước 2 — xác định ảnh hưởng:**

6. Tách lỗi theo Client type (mobile/BFF/service), RS, AS alias/region và release version.
7. Kiểm **Client refresh-token rotation** có replay/reuse alerts tăng hay không.
8. Đo **401→refresh→401 loop**, retries và AS token endpoint QPS.
9. Kiểm route-level **403 scope/tenant** có bị map thành 401 không.
10. Kiểm trường hợp **token expire đúng lúc vừa nhận AS response**, hoặc cache TTL vượt `exp`.

**Bước 3 — ứng phó an toàn:**

11. Không bật allow-all hoặc bỏ introspection để “giảm 401”.
12. Không tăng expiry leeway hoặc positive cache TTL vô hạn.
13. Không tắt TLS verification hay gửi token tới AS endpoint ngoài trust registry.
14. Không xóa user sessions hàng loạt trước khi phân loại lỗi thật.
15. Nếu AS outage, fail closed và trả operational error theo contract, giới hạn retry load.

**Bước 4 — khôi phục và hậu kiểm:**

16. Sửa nguyên nhân **AS state, clocks, Client rotation, auth caller config hoặc exception mapping**.
17. Chạy integration tests Bearer 401/403/503 cùng negative expiry/scope tests.
18. Đo lại expiry/revocation SLO, AS introspection latency, Client refresh traffic.
19. Kiểm incident logs không chứa raw access/refresh tokens hoặc Client secrets.
20. Cập nhật runbook, alerts và các test contract ngăn regression.

### 39.3. Những anti-pattern cần loại bỏ

1. **“AS trả HTTP 200 nghĩa token hợp lệ.”** Không: `active:false` có thể đi kèm HTTP 200.
2. **“`active:false` chắc chắn do hết hạn.”** Không: revoke/unknown/caller policy cũng có thể gây inactive.
3. **“Token còn `exp` xa thì chắc active.”** Không: có thể bị revoke sớm.
4. **“RS read timeout nghĩa token expired.”** Không: là verification unavailable.
5. **“AS caller credential bị 401 nghĩa Client access token hết hạn.”** Không: hai kênh authentication khác.
6. **“Token expired nên trả 403 insufficient_scope.”** Sai: không có authenticated token hợp lệ.
7. **“Token active nhưng thiếu scope nên trả 401 invalid_token.”** Thường sai về Bearer semantics và Client behavior.
8. **“Không có Authorization header nghĩa token hết hạn.”** Chưa có credential để kiểm.
9. **“Mọi lỗi Bearer đều là invalid_request 400.”** Không: expired token thường 401.
10. **“Refresh token hết hạn thì Resource Server trả invalid_grant.”** Sai: token endpoint ở AS xử lý refresh grant.
11. **“Không có refresh token nghĩa access token tự gia hạn.”** Không.
12. **“Client phải refresh sau bất kỳ 401 từ bất kỳ origin.”** Rủi ro loop/phishing/định tuyến sai.
13. **“Nhiều API calls nên refresh song song cho nhanh.”** Có thể gây rotation race.
14. **“AS token endpoint timeout chắc invalid_grant.”** Không có AS response đáng tin.
15. **“Retry refresh token cũ vô hạn sau lost response.”** Có thể kích reuse detection.
16. **“`expires_in` là claim có thể lấy từ Client header tại RS.”** Không: nguồn phải đáng tin.
17. **“`exp` là milliseconds theo Java mặc định.”** Không: NumericDate thường giây.
18. **“Token hợp lệ cả khi `now == exp`.”** Không theo expiry policy không có leeway.
19. **“`iat` tự là `nbf`.”** Không mặc định.
20. **“Clock skew có thể sửa bằng leeway vài giờ.”** Có thể mở cửa sổ lạm dụng.
21. **“AS `active:false` vẫn cho qua nếu `exp` tương lai.”** Không.
22. **“`active:true` được nhận dù `exp` đã qua theo RS contract.”** Không.
23. **“Không có `exp` thì tự cấp hạn 10 năm.”** Không: contract phải rõ.
24. **“Cache `expireAfterAccess` không ảnh hưởng expiry.”** Dễ gia hạn entry trái policy.
25. **“AS outage cho phép dùng stale active:true vô hạn.”** Fail-open.
26. **“HMAC cache key tự bảo đảm token chưa hết hạn.”** Không: hash không xác minh state.
27. **“JWT payload `exp` chưa verify chữ ký vẫn đáng tin.”** Không.
28. **“Opaque token có thể decode JWT để xác minh khi AS lỗi.”** Không.
29. **“DPoP proof mới làm access token cũ chưa expired.”** Không.
30. **“mTLS peer cert hợp lệ có thể bỏ check `exp`.”** Không.
31. **“Scope đúng nghĩa được đọc object của mọi tenant.”** Không: object/tenant authorization riêng.
32. **“`@ControllerAdvice` luôn bắt lỗi authentication trước controller.”** Không: security filter có thể xử lý trước MVC.
33. **“Thêm bean `RestTemplate` mới tự áp vào Spring introspector.”** Không nếu không được wiring.
34. **“Spring mặc định mọi AS timeout đều trả 503.”** Không thể giả định không test.
35. **“Mọi 401 có nghĩa user phải đăng nhập lại ngay.”** Không nếu Client có refresh hợp lệ, nhưng không retry vô hạn.
36. **“HTTP 503 sẽ tự phục hồi nếu Client spam refresh.”** Ngược lại có thể gây thác lũ.
37. **“Log raw token sẽ giúp phân biệt expired/revoked an toàn hơn.”** Token là credential; không log.
38. **“Giảm hết 401 là mục tiêu cao nhất, kể cả bỏ kiểm token.”** Sai: security invariants luôn ưu tiên.
39. **“Test dùng `opaqueToken()` chứng minh RFC 7662 chạy.”** Không: fake principal có thể bypass network.
40. **“Một token expired trong request đang xử lý luôn có cùng semantics cho mọi business operation.”** Không: operation boundary/commit policy cần được định nghĩa.

## 40. Câu hỏi tự kiểm tra, bài tập thực hành và ghi nhớ

### 40.1. Câu hỏi tự kiểm tra

1. Vì sao **HTTP 200 từ AS introspection** không có nghĩa RS phải cho phép Client request?
2. Theo RFC 7662, field nào **bắt buộc** trong introspection success response?
3. Một AS trả `{"active":false}` có chứng minh riêng token “hết hạn” không?
4. Những nguyên nhân nào ngoài expiry có thể khiến token inactive?
5. Tại sao RS không nên công bố “token bị revoke lúc X” cho mọi Bearer Client?
6. Với opaque access token, RS lấy `exp` từ đâu nếu token không chứa claims parse được?
7. `exp` và `expires_in` khác nhau thế nào về nơi xuất hiện và đơn vị?
8. `iat` có thể tự thay `nbf` khi không có hợp đồng không?
9. Với `exp=1000`, quyết định tại `now=999`, `now=1000`, `now=1001` là gì?
10. Điều gì xảy ra nếu developer nhầm Unix milliseconds với NumericDate seconds?
11. Clock skew có thể tạo **false expiry** và **accept-after-expiry** bằng hai chiều nào?
12. Vì sao leeway rất dài không phải biện pháp sửa đồng hồ bền vững?
13. Một token `active:true` có `exp` đã qua phải được xử lý như thế nào nếu contract bắt buộc `exp`?
14. Vì sao `exp` optional trong RFC 7662 nhưng vẫn có thể bắt buộc ở orders API?
15. Nếu AS legacy không trả `exp`, RS có những lựa chọn kiến trúc nào thay vì tự đoán?
16. `invalid_token` thuộc Bearer protected-resource error hay token endpoint refresh error?
17. Khi request thiếu Bearer, vì sao không nên mặc định gắn `error="invalid_token"`?
18. Khi token active nhưng scope thiếu, tại sao `403 insufficient_scope` phù hợp hơn `401 invalid_token`?
19. Khi Client đưa Bearer malformed, `invalid_request` khác expiry như thế nào?
20. Một object thuộc tenant khác nên bị từ chối bằng quy tắc nào, dù token còn hạn?
21. AS introspection trả HTTP 401 do RS secret sai có làm access token của user expired không?
22. Read timeout khi introspection cho ta bằng chứng gì về token validity?
23. Vì sao AS outage có thể cần HTTP 503 khác với `401 invalid_token`?
24. Spring Security có tự bảo đảm tất cả AS timeouts được map 503 không?
25. Nếu refresh token hết hạn, Client thấy `invalid_grant` ở endpoint nào?
26. Vì sao Client không thể gửi refresh token đến RS để xin tự gia hạn?
27. Một 401 invalid_token có đảm bảo Client sở hữu refresh token hợp lệ không?
28. Single-flight refresh giúp ngăn refresh-token rotation reuse race như thế nào?
29. Nếu refresh request thành công ở AS nhưng response bị mất, rủi ro retry R1 là gì?
30. Một service dùng `client_credentials` nên xử lý access token expiry khác user refresh flow ra sao?
31. Caffeine `expireAfterAccess` có thể làm token quá hạn tiếp tục được chấp nhận bằng cách nào?
32. Tại sao positive cache TTL phải cap bởi `exp` và revocation budget?
33. Cache miss khi AS timeout có được coi là valid token vì cache trước từng có `active:true` không?
34. DPoP `iat` khác expiry của access token như thế nào?
35. mTLS-bound token với certificate đúng nhưng `exp` đã qua được xử lý ra sao?
36. Khi API có nhiều Spring `SecurityFilterChain`, cần test gì để chắc decorator expiry đang được gọi?
37. `@WithMockUser` và `opaqueToken()` có thể bỏ qua những phần nào của HTTP authentication?
38. Trong case study, vì sao chuyển AS timeout thành `401 invalid_token` gây refresh storm?
39. Khi token hết hạn giữa một long-running request và DB commit, nên dựa vào policy nào?
40. Ba nhóm metric nào cần tách để không nhầm **token invalid**, **AS outage** và **authorization failure**?

### 40.2. Bài tập thực hành: thiết kế error contract cho orders-api

Giả định:

```text
Authorization Server:
  https://auth.example.test
Resource Server:
  https://orders.example.test
Token type:
  opaque access token (RFC 7662 introspection)
Access token lifetime:
  600 seconds
Resource routes:
  GET  /api/orders/{id}        -> orders.read
  POST /api/orders/{id}/refund -> orders.refund
Positive introspection cache:
  maximum 2 seconds, cap by exp and revocation budget
Spring:
  Boot 3.x / Security 6.x Servlet MVC
Clients:
  Mobile public client + confidential BFF + batch service
```

**Yêu cầu nộp:**

1. **Sơ đồ sequence** minh họa Client→RS→AS khi token hết hạn, với AS HTTP 200 `active:false` và RS HTTP 401 `invalid_token`.
2. **Bảng RFC 7662** chỉ ra trường bắt buộc, optional fields và field nào orders yêu cầu thêm.
3. **Error matrix** cho 401 missing token, 400 malformed bearer, 401 invalid/expired token, 403 missing scope, 403/404 order ownership denial, 503 AS outage và 400 `invalid_grant` tại token endpoint.
4. **AS–RS expiry contract**: NumericDate unit, `exp` bắt buộc hay không, `nbf`, clock sync và leeway đã duyệt.
5. **Spring `SecurityFilterChain`** với Bearer opaque introspection và route scope policies.
6. **`OpaqueTokenIntrospector` decorator** reject `exp` missing/invalid/expired, wrong issuer/audience mà không tự thêm authorities.
7. **Unit tests** tại `now=exp-1`, `now=exp` và `now=exp+1` sử dụng `Clock.fixed`.
8. **HTTP integration tests** có test AS trả `active:false` và assert `WWW-Authenticate: Bearer error="invalid_token"`.
9. **Fault injection tests** cho AS read timeout, TLS failure, HTTP 401 do RS caller secret sai và AS HTTP 5xx; không gọi chúng là user token expired.
10. **Cache tests** với TTL lớn hơn token remaining lifetime, AS outage sau cache expiry và token revoked trước `exp`.
11. **Client policy** cho mobile/BFF/batch, single-flight refresh, refresh rotation, retry budget, `invalid_grant` và token endpoint outage.
12. **Telemetry/runbook** phân biệt token expired, invalid/unknown, insufficient scope, AS dependency outage và lỗi Client token refresh.

### 40.3. Tiêu chí đánh giá

Một bài làm đạt khi:

- **HTTP 200 của introspection** không bị hiểu là token hợp lệ nếu `active:false`.
- **Không công bố sai nguyên nhân expiry** chỉ dựa vào `active:false` hoặc timeout.
- **401 `invalid_token`** dành cho Bearer access token không hợp lệ; **403 `insufficient_scope`** khi token hợp lệ nhưng thiếu quyền theo contract.
- **Refresh grant `invalid_grant`** được xử lý riêng tại AS token endpoint, không bị trộn với RS HTTP 401.
- Đúng **time unit, boundary `now >= exp`, clock skew và TTL giới hạn bởi exp/revocation**.
- **AS outage fail closed**, không cache hoặc accept trạng thái không được xác minh.
- **Spring filter, method/object authorization và sender-binding** đều có negative tests.
- Client không refresh vô hạn, không làm tăng **rotation reuse** hoặc retry storm.
- Response, logs và metrics không chứa raw bearer token, refresh token hoặc RS/Client secrets.

**Ghi nhớ:** Khi **opaque access token hết hạn**, Resource Server thường nhận **introspection HTTP 200 kèm `{"active":false}`** từ Authorization Server, rồi từ chối protected request bằng **HTTP 401 và Bearer `invalid_token`** theo RFC 6750. Nhưng **`active:false` không nhất thiết chứng minh riêng nguyên nhân hết hạn**; nó có thể phản ánh revoke, unknown token hoặc AS/caller policy. Phân biệt rõ **token expired**, **token active nhưng thiếu scope (403)**, **request Bearer malformed (400)**, **AS introspection timeout/5xx (verification unavailable, phải fail closed)** và **refresh-token `invalid_grant` tại AS token endpoint**. Nếu RS dùng `exp` từ metadata đã xác minh, phải xử lý đúng **NumericDate, mốc `now >= exp`, clock skew và cache TTL không vượt expiry/revocation budget**; không để một cache hit, DPoP/mTLS proof hoặc lỗi AS làm “hồi sinh” token. **Error semantics đúng là một phần của an ninh: nó giữ ranh giới xác thực, giúp Client refresh hợp lý và giúp đội vận hành nhận diện đúng sự cố.**
