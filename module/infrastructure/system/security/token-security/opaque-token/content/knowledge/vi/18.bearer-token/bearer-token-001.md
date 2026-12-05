# Bearer token là gì

## 1. Khái niệm Bearer token trong OAuth 2.0

**Bearer token** là loại credential mà **bên đang nắm giữ token có thể trình token để truy cập tài nguyên**, không cần chứng minh thêm rằng mình sở hữu một khóa mật mã riêng gắn với token. Trong OAuth 2.0, **RFC 6750 — OAuth 2.0 Bearer Token Usage** mô tả cách client sử dụng Bearer access token để gọi một **Resource Server (RS)**.

Tên *Bearer* nhấn mạnh nguyên tắc **possession-based**: *ai cầm được token hợp lệ có thể thử sử dụng nó*. Đây là thuộc tính bảo mật của **cách sử dụng token**, không phải lời khẳng định rằng request luôn được phép. RS vẫn phải xác minh token còn hoạt động, đúng audience, có scope cần thiết và người gọi có quyền với tài nguyên cụ thể.

Ví dụ:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_7N9...opaque-example
Accept: application/json
~~~

Trong request trên:

- `Authorization` là HTTP request header mang credential.
- `Bearer` là **authentication scheme** nói cho RS biết cách xử lý credential.
- `ot_7N9...opaque-example` là **giá trị token minh họa**, không phải định dạng chuẩn bắt buộc.
- RS cần xác minh token **theo hợp đồng AS–RS** và thực thi chính sách trước khi trả đơn hàng.

**Điểm quan trọng nhất:** nếu kẻ tấn công lấy được một Bearer access token còn hiệu lực, chúng có thể gửi `Authorization: Bearer <token>` giống client hợp pháp và **có cơ hội được chấp nhận tại API mà token được cấp**, trong thời gian token còn hạn và chưa bị thu hồi. Do đó Bearer token phải được bảo vệ **như một mật khẩu ngắn hạn**.

Bài học thuộc chương **Bearer token** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Nội dung kết nối cách dùng Bearer với **opaque access token**, JWT, RFC 7662 introspection, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi khi thiết kế hệ thống xác minh token an toàn.

## 2. Bearer là cách sử dụng, không phải format của token

Một nhầm lẫn thường gặp là xem *Bearer token* đồng nghĩa với *JWT*, hoặc xem *opaque token* là một loại xác thực đối lập với Bearer. Trên thực tế, đây là **hai trục khác nhau**:

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cách sử dụng / token type** | Bên gửi phải chứng minh điều gì khi trình token? | Bearer: nắm giữ token; sender-constrained: còn cần proof khóa/chứng chỉ |
| **Định dạng / cách xác minh** | Chuỗi token chứa thông tin gì và RS xác minh bằng cách nào? | Opaque reference token: thường introspection; JWT JWS: thường xác minh chữ ký + claims |

Ví dụ ba cấu hình:

| Token | Token trên đường truyền | RS cần làm gì? |
| --- | --- | --- |
| **Opaque Bearer** | `Authorization: Bearer <random-reference>` | Introspect qua AS tin cậy, kiểm tra `active` và policy |
| **JWT Bearer** | `Authorization: Bearer <signed-jwt>` | Xác minh chữ ký, issuer, audience, thời gian, scope và policy |
| **Sender-constrained access token** | Giao thức theo loại binding, ví dụ DPoP hoặc mTLS | Còn phải kiểm tra proof hoặc chứng chỉ gắn với token |

Một JWT có thể được dùng theo Bearer scheme nếu nó được phát hành để dùng như Bearer access token. Một chuỗi opaque ngẫu nhiên cũng có thể là Bearer access token. **Không suy ra token type từ việc chuỗi có dấu chấm hay không**; hãy dựa vào token response, quy tắc API và hợp đồng phát hành.

### So sánh với Proof-of-Possession

Bearer token **không yêu cầu** bằng chứng về một khóa bí mật riêng của caller khi sử dụng tại RS. Ngược lại, với **sender-constrained token**, bên gửi phải trình bằng chứng mà kẻ chỉ có chuỗi token không thể tự tạo:

- **mTLS certificate-bound access token** (RFC 8705): RS xác minh certificate binding theo giao thức.
- **DPoP-bound access token** (RFC 9449): request có proof DPoP được ký bằng khóa tương ứng; token type và scheme sử dụng theo quy tắc DPoP, **không được coi chỉ một Bearer header là đủ**.

Sender-constraining có thể giảm tác hại nếu **chỉ chuỗi token** bị lộ, nhưng vẫn cần scope, audience, hạn dùng, thu hồi và kiểm tra quyền nghiệp vụ. Nếu cả token lẫn khóa/chứng chỉ tương ứng bị đánh cắp, rủi ro vẫn tồn tại.

## 3. Bearer token tham gia những vai trò OAuth nào?

OAuth 2.0 thường có bốn vai trò:

1. **Resource Owner:** chủ thể có quyền đối với dữ liệu; thường là người dùng trong luồng ủy quyền.
2. **Client:** ứng dụng muốn truy cập tài nguyên theo grant được AS chấp thuận.
3. **Authorization Server (AS):** xác minh grant, cấp access token và có thể quản lý trạng thái token.
4. **Resource Server (RS):** API nhận token, xác minh và thực thi quyền truy cập.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Resource Owner
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Yêu cầu cấp token theo grant hợp lệ
    opt Grant có sự tham gia người dùng
        AS->>U: Xác thực và consent theo policy
        U-->>AS: Quyết định ủy quyền
    end
    AS->>AS: Xác minh grant, client, scope, audience
    AS-->>C: access_token + token_type=Bearer
    C->>RS: Authorization: Bearer <access_token>
    RS->>RS: Xác minh token và áp dụng authorization
    RS-->>C: API response hoặc Bearer challenge
~~~

**Bearer access token khác phiên đăng nhập của người dùng.** AS có thể xác thực người dùng ở bước Authorization Code, nhưng RS không nhất thiết thực hiện lại thao tác đăng nhập; RS xác minh **token đại diện cho một grant**. Với `client_credentials`, Bearer token có thể đại diện cho **dịch vụ**, không có người dùng cuối.

Một access token cũng **không phải refresh token**. Access token dùng tại RS; refresh token (nếu được cấp) dùng với AS để xin token mới theo chính sách và phải được bảo vệ bằng cơ chế riêng. **Không gửi refresh token tới Resource Server** như access token.

## 4. Client nhận Bearer access token như thế nào?

Một ví dụ đơn giản với **confidential client** dùng `client_credentials`:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.read
~~~

AS kiểm tra client authentication, client registry, grant được phép, scope và resource/audience theo chính sách. Ví dụ phản hồi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot_q4S...illustrative-reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports.read"
}
~~~

Ở đây:

- `access_token` là credential RS sẽ nhận; **client không tự tạo giá trị này**.
- `token_type: "Bearer"` thông báo cách sử dụng token.
- `expires_in: 900` minh họa thời gian sống 900 giây kể từ thời điểm response theo ngữ cảnh giao thức.
- `scope` là quyền thực tế đã được cấp khi AS cần công bố; không tự đồng nhất với scope đã yêu cầu.
- `Cache-Control: no-store` và `Pragma: no-cache` giúp ngăn caching HTTP không chủ đích đối với phản hồi chứa credential.

**Không nhầm HTTP Basic ở token endpoint với Bearer ở resource endpoint.** Basic trong ví dụ dùng để xác thực **client với AS**; Bearer dùng **access token để gọi RS**. Hai thông tin xác thực khác vai trò, nơi lưu và quyền truy cập.

### Authorization Code + PKCE

Trong ứng dụng có người dùng, một luồng phổ biến là **Authorization Code + PKCE**. Client xin code với `scope` và `code_challenge`; sau khi AS kiểm tra grant và `code_verifier`, client nhận access token có thể mang `token_type=Bearer`.

PKCE bảo vệ việc đổi authorization code. Nó **không** khiến Bearer access token sau đó trở thành sender-constrained token. Nếu chuỗi access token bị lấy cắp, một kẻ khác vẫn có thể thử dùng token tại RS mà không cần `code_verifier`.

Với public client, không coi secret nhúng trong browser/mobile là bí mật giữ được. Với confidential client, AS vẫn xác thực client theo phương thức được đăng ký; PKCE và client authentication giải quyết hai vấn đề khác nhau.

## 5. Ba cách trình Bearer token theo RFC 6750

RFC 6750 định nghĩa các cách mang Bearer token trong HTTP. **Authorization header là cách được ưu tiên** trong hầu hết API hiện đại.

### 5.1. Authorization header — cách nên dùng

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_q4S...illustrative-reference
Accept: application/json
~~~

Ưu điểm:

- HTTP có cơ chế credential riêng trong `Authorization`.
- Ít nguy cơ bị ghi vào URL, browser history hoặc referrer hơn query parameter.
- Phù hợp middleware/framework, gateway và công cụ HTTP thông dụng.

Vẫn phải **che `Authorization` trong logs, traces, lỗi HTTP, proxy và APM**, không mặc định mọi hệ thống tự làm.

### 5.2. Form-encoded body — chỉ khi đáp ứng điều kiện của chuẩn

RFC 6750 cũng mô tả cách gửi Bearer token trong phần body có `Content-Type: application/x-www-form-urlencoded`, với các điều kiện như đúng encoding, body một phần và ngữ cảnh HTTP thích hợp. Ví dụ chỉ để minh họa cú pháp:

~~~http
POST /legacy-resource HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

access_token=<opaque-access-token>&operation=read
~~~

Không sử dụng tùy tiện cho JSON, multipart hoặc phương thức GET chỉ vì dễ triển khai. Cách này không được khuyến khích khi Authorization header có thể sử dụng, vì có thể làm token lọt vào application logs hoặc cơ chế xử lý body.

### 5.3. URI query parameter — không nên dùng

Một dạng được RFC 6750 mô tả để tương thích là:

~~~http
GET /api/orders/123?access_token=<opaque-access-token> HTTP/1.1
Host: api.example.com
~~~

**Không nên thiết kế API mới sử dụng cách này.** URL có thể xuất hiện trong:

- Browser history, bookmark, copy/paste và screenshot.
- Reverse proxy/access logs, CDN và monitoring.
- Referrer khi chuyển hướng/truy cập tài nguyên khác.
- Analytics, cache key hoặc các hệ thống lưu URL dài hạn.

Nếu sản phẩm cũ bắt buộc duy trì tương thích, cần đánh giá rủi ro và biện pháp bảo vệ cụ thể, với kế hoạch chuyển sang Authorization header. Một Bearer token trong URL vẫn là **credential có thể bị sử dụng lại**.

### Không gửi nhiều nguồn credential trong cùng request

Client **không được** sử dụng nhiều phương thức truyền Bearer token trong cùng một request (ví dụ vừa header vừa query/body). RS nên từ chối request có nhiều nguồn token mâu thuẫn, thay vì “ưu tiên cái đầu tiên” không có hợp đồng rõ ràng; tránh token confusion giữa proxy, gateway và ứng dụng.

## 6. Cú pháp `Authorization: Bearer` và những điều không được suy ra

Khi dùng Authorization header, scheme là `Bearer` theo HTTP authentication framework. Giá trị token có thể là chuỗi khó đoán theo cú pháp bearer credential của RFC 6750; **không bắt buộc phải là JWT, Base64url có cấu trúc hay có tiền tố nhất định**.

Những kiểm tra đầu vào có thể làm:

- Có credential ở đúng kênh đã thống nhất hay chưa.
- Header có hợp lệ về cú pháp, kích thước và số lượng hay không.
- Có đồng thời token ở nhiều nguồn không.
- Request đi qua HTTPS/TLS và lớp proxy không làm rò rỉ credential.

Những kiểm tra **không đủ để xác thực**:

~~~text
if token.startsWith("ot_"):
    trust_token()                 # Sai

if token.length > 32:
    assume_valid()               # Sai

if token contains two dots:
    assume_jwt_is_valid()        # Sai

if header["X-User"] == "admin":
    grant_admin_authority()      # Sai
~~~

Token dạng opaque không có cấu trúc claim mà RS được phép đọc. Với JWT, việc decode payload cũng không đủ; phải xác minh chữ ký và mọi claim bắt buộc. **Cú pháp Bearer header chỉ là cách trình credential**, không phải kết quả authentication.

## 7. Access token Bearer khác session cookie, API key và ID token

| Cơ chế | Công dụng thường gặp | Điều cần lưu ý |
| --- | --- | --- |
| **OAuth Bearer access token** | Client gọi RS trong phạm vi grant | Nắm token có thể dùng; cần scope, audience, expiry, revocation |
| **API key** | Định danh ứng dụng hoặc kiểm soát API theo contract riêng | Không mặc định mang mô hình user delegation/consent của OAuth |
| **Session cookie** | Browser trình session với ứng dụng web | Cookie tự gửi theo quy tắc browser; cần đánh giá CSRF, SameSite, HttpOnly, Secure |
| **OIDC ID token** | Client xác nhận thông tin sự kiện xác thực người dùng trong OpenID Connect | Không mặc định là access token để trình tại RS |
| **Refresh token** | Client xin access token mới từ AS | Không gửi đến RS, cần chống replay/rotation và bảo vệ lưu trữ |

Bearer access token có thể được dùng trong một hệ thống không có cookie. Một website cũng có thể dùng **Backend For Frontend (BFF)** giữ token ở backend và chỉ trả session cookie cho browser để giảm khả năng JavaScript phía trình duyệt đọc access token. Khi đó BFF vẫn phải thiết kế CSRF/session policy phù hợp.

**Không coi “có JWT” là “đã đăng nhập”** và không dùng ID token làm access token chỉ vì cả hai có chuỗi giống định dạng JWT. Audience của ID token thường hướng đến client; access token phải hướng đến RS phù hợp.

## 8. Vòng đời Bearer access token: phát hành, sử dụng, hết hạn, thu hồi

Một Bearer token được AS phát hành trong một **thời hạn và phạm vi quyền nhất định**. Với opaque reference token, AS có thể lưu:

~~~text
token = BASE64URL(CSPRNG(32 bytes))
lookup_index = HMAC_SHA256(as_lookup_key, token)

TokenStore[lookup_index] = {
    client_id: "shop-web",
    subject_id: "user-42",
    issuer: "https://auth.example.com",
    audiences: ["https://api.example.com/orders"],
    granted_scopes: ["orders.read"],
    issued_at: now,
    expires_at: now + 900 seconds,
    revoked_at: null
}
~~~

Đây là **mô hình nội bộ minh họa**, không phải schema chuẩn OAuth. Dùng CSPRNG để tạo reference token đủ ngẫu nhiên và HMAC chỉ mục là một phương án triển khai; cần bảo vệ khóa HMAC, Token Store, sao lưu và quyền truy vấn.

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS cấp Bearer token
    Active --> Expired: Đạt thời điểm hết hạn
    Active --> Revoked: Token/grant bị thu hồi
    Active --> Disabled: Client/grant không còn hiệu lực
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

**Phân biệt trạng thái:**

- **Expired:** token đã qua hạn theo chính sách AS/RS.
- **Revoked:** AS hoặc bên được phép đã vô hiệu token trước hạn.
- **Disabled:** AS không còn cho phép dùng token do grant/client hoặc chính sách liên quan.

Tại RS, token đã bị thu hồi hoặc hết hạn phải bị từ chối, **dù chuỗi Bearer token vẫn còn trong bộ nhớ client**. Nếu AS có cache ở RS, có thể tồn tại cửa sổ ngắn mà RS chưa thấy trạng thái thu hồi mới; cần giới hạn và đo khoảng trễ này.

## 9. Resource Server xác minh opaque Bearer token qua introspection

Với **opaque token**, RS không cần đọc metadata từ chuỗi token. Theo **RFC 7662**, RS có thể gửi token đến introspection endpoint của AS tin cậy.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant ST as Token Store
    C->>RS: GET /api/orders/123 + Authorization: Bearer opaque
    RS->>RS: Trích Bearer credential đúng quy tắc
    RS->>AS: POST introspection qua HTTPS + xác thực RS
    AS->>ST: Tìm token, kiểm tra active/expiry/revocation
    ST-->>AS: Trạng thái + granted scopes + audiences
    AS-->>RS: active + scope + aud + iss + exp ...
    RS->>RS: Token policy + scope + ACL
    RS-->>C: 200 / 401 / 403 / lỗi hạ tầng
~~~

Request introspection minh họa:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

Credential HTTP Basic này thuộc **RS được AS cho phép introspect**, không phải token hoặc secret của browser client. AS phải **xác thực và phân quyền caller introspection**; nếu không, endpoint có thể bị lạm dụng để dò token tồn tại và thu thập metadata nhạy cảm. `token_type_hint` chỉ là gợi ý tùy chọn.

Ví dụ response khi token hoạt động:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

**Lưu ý RFC 7662:**

- `active` là **Boolean bắt buộc** trong phản hồi introspection thành công.
- `scope` nếu có là chuỗi các scope phân tách bằng dấu cách.
- `aud` nếu có là chuỗi hoặc danh sách chuỗi.
- `iss`, `aud`, `scope`, `exp` và các metadata khác **tùy chọn theo RFC**, nhưng có thể là dữ liệu **bắt buộc theo hợp đồng AS–RS**.
- `exp`, `iat`, `nbf` nếu được cung cấp dùng Unix timestamp tính bằng giây.

Với token không hoạt động:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**HTTP 200 với `active:false` không phải authentication thành công.** Lỗi mạng, TLS, timeout, HTTP 5xx hoặc AS từ chối credential introspection của RS là **lỗi xác minh/hạ tầng**, không được tự chuyển thành `active:true`.

## 10. `active:true` chưa đủ: scope, audience, issuer và quyền nghiệp vụ

Bearer token chỉ là bằng chứng được trình. Trước khi tạo authentication thành công và xử lý tài nguyên, RS phải kiểm tra **token acceptance policy**.

| Điều kiện | Câu hỏi phải trả lời | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Nguồn tin cậy** | Metadata đến từ đúng AS/introspection endpoint qua kênh xác minh? | Tin AS giả hoặc sai tenant |
| **Trạng thái** | `active` có chính xác là Boolean `true`? | Nhận token giả/hết hạn/thu hồi |
| **Audience** | Token được cấp cho RS hiện tại? | Token substitution giữa API |
| **Issuer** | Token thuộc issuer/tenant mà RS được phép tin? | Nhầm miền tin cậy |
| **Thời hạn** | Token chưa `exp`, đã đạt `nbf` nếu contract có, đồng hồ được quản lý? | Tiếp tục dùng token ngoài thời hạn |
| **Scope** | Token được cấp scope endpoint yêu cầu? | Cho phép thao tác ngoài grant |
| **Sender constraint** | Với token ràng buộc khóa/chứng chỉ, proof có hợp lệ? | Bỏ qua ràng buộc chống token theft |
| **ACL/Business authorization** | Caller được phép trên chính bản ghi này? | IDOR/BOLA, vượt quyền dữ liệu |

Ví dụ:

~~~text
Expected issuer:  https://auth.example.com
Expected audience: https://api.example.com/orders
Required scope:   orders.read

Introspection:
  active = true
  iss = https://auth.example.com
  aud = [https://api.example.com/payments]
  scope = "orders.read"

Decision: REJECT, vì token không dành cho Orders API.
~~~

Ngay cả khi scope `orders.read` đúng, audience Payments vẫn sai. Nếu token đúng audience và scope nhưng `user-42` không sở hữu đơn `999`, RS tiếp tục **từ chối quyền nghiệp vụ**.

### Khi introspection không trả audience hoặc issuer

RFC 7662 cho phép thiếu `aud`/`iss`. Nếu RS cần hai thuộc tính này, phải có **hợp đồng rõ**:

- AS trả metadata và RS kiểm tra exact match; **hoặc**
- AS cam kết audience-aware introspection: chỉ trả `active:true` cho token dành đúng RS caller đã xác thực; issuer được ràng buộc bởi endpoint/tenant tin cậy.

**RFC 7662 không mặc định bảo đảm điều kiện thứ hai.** Khi thiếu metadata và không có bảo đảm tương đương, RS phải từ chối token thay vì đoán audience từ scope hoặc username.

## 11. Tạo Authentication từ Bearer token có kiểm tra

Ở tầng ứng dụng, một **Authentication** thường mô tả principal và authorities đã được RS chấp nhận. Các bước logic:

~~~text
function authenticate_and_authorize(request):
    token = extract_single_bearer_credential(request)
    if token is missing_or_malformed:
        return 401

    info = introspect_trusted_as_or_use_fresh_context_cache(token)
    if info is timeout_or_protocol_failure:
        return verification_unavailable()  # ví dụ HTTP 503
    if info.active is not Boolean true:
        return 401

    if not expected_issuer_audience_and_time_policy(info):
        return 401
    if not required_sender_proof_valid_if_applicable(info, request):
        return 401

    principal = map_verified_user_or_service_identity(info)
    authorities = exact_scopes(info.scope).map(scope => "SCOPE_" + scope)
    authentication = AuthenticatedPrincipal(principal, authorities)

    if "SCOPE_orders.read" not in authorities:
        return 403
    if not order_acl_allows(principal, request.order_id):
        return 403
    return handle_order_request(authentication)
~~~

Đây là **mã giả**. Với token dạng Bearer thuần túy, không có sender proof riêng; nhánh proof chỉ áp dụng khi hệ thống **thực sự hỗ trợ token ràng buộc bên gửi**. Không tự thêm một kiểm tra DPoP giả rồi coi token Bearer thường được bảo vệ.

Một lỗi nghiêm trọng:

~~~text
if request.header("Authorization").startsWith("Bearer "):
    authentication = authenticated(true)   # SAI: mới chỉ thấy header
~~~

Hệ thống không được tạo authentication thành công chỉ vì header có dạng Bearer. Cần xác minh token **trước**, rồi phân quyền endpoint và dữ liệu **sau**.

## 12. HTTP 401, HTTP 403 và WWW-Authenticate

RFC 6750 mô tả **Bearer challenge** và các mã lỗi để RS phản hồi request.

| Trường hợp | Phân loại | Phản hồi thường phù hợp |
| --- | --- | --- |
| Thiếu credential ở endpoint yêu cầu access token | Chưa cung cấp token | 401 kèm `WWW-Authenticate: Bearer`; thường không đưa `error` khi chưa có authentication |
| Header Bearer sai cách dùng protocol hoặc có nhiều phương thức token | `invalid_request` | Thường 400, có Bearer challenge phù hợp |
| Token giả, đã hết hạn, revoked hoặc không dành cho RS | `invalid_token` | Thường 401 |
| Token hợp lệ nhưng thiếu scope | `insufficient_scope` | Thường 403 |
| Token hợp lệ, đủ scope nhưng không có quyền trên bản ghi | Business authorization failure | 403 hoặc 404 theo chính sách chống tiết lộ tồn tại dữ liệu |
| AS introspection timeout/5xx, không có cache còn hạn | Lỗi hệ thống, **chưa xác minh được** | Fail closed; có thể trả 503 |
| AS trả 401 vì credential introspection của RS sai | Lỗi xác thực **RS với AS** | Không kết luận token của client invalid; báo lỗi vận hành phù hợp |

Ví dụ khi không có Bearer credential:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

Ví dụ khi token không còn hợp lệ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
~~~

**Không để thông báo lỗi làm lộ token thô, username, nội dung introspection nhạy cảm hoặc chi tiết xác minh nội bộ.** Trường `error_description` nếu sử dụng cần có mức tiết lộ phù hợp với đối tượng nhận.

## 13. Bảo vệ Bearer token khỏi bị đánh cắp và lạm dụng

Bearer token phụ thuộc **bí mật của chính chuỗi token**: không cần private key riêng để trình nó. Vì vậy mọi nơi token đi qua hoặc được lưu đều là bề mặt tấn công.

| Rủi ro | Cách xảy ra | Biện pháp |
| --- | --- | --- |
| **Nghe lén trên mạng** | HTTP hoặc TLS bị cấu hình sai | Bắt buộc HTTPS, xác minh chứng chỉ, bảo vệ kết nối nội bộ |
| **Log lộ token** | Reverse proxy/access log, APM, debug log ghi Authorization | Redact header/credentials, audit access tới logs |
| **Token trong URL** | `?access_token=` đi vào referrer/history | Dùng Authorization header, tránh query token |
| **XSS tại browser** | Script độc hại đọc token JS có thể truy cập | Chống XSS, CSP, cân nhắc BFF giữ token ở backend |
| **Lưu trên thiết bị không an toàn** | Token nằm plaintext trong cấu hình hoặc file | Secret storage phù hợp, giới hạn quyền truy cập và vòng đời |
| **Scope/audience quá rộng** | Một token dùng được nhiều API và thao tác | Least privilege, token riêng theo audience, TTL phù hợp |
| **Token bị replay** | Kẻ khác gửi lại Bearer token đã lấy | Giảm vòng đời và quyền, thu hồi, sender-constraining khi cần |
| **Token chưa được revoke sau sự cố** | Token bị lộ nhưng vẫn active | Giám sát, phát hiện bất thường và cơ chế revocation |
| **Thao tác vượt dữ liệu** | Có scope đúng nhưng sửa đối tượng người khác | Kiểm tra ownership/tenant/ACL trên từng request |

**Không đưa Bearer token vào frontend nếu backend có thể giữ credential an toàn hơn** theo kiến trúc phù hợp, ví dụ BFF. Khi client là browser hoặc mobile, cách lưu phụ thuộc threat model; không có một lựa chọn local storage/cookie an toàn cho mọi mô hình.

### BFF, cookie và CSRF

BFF có thể giữ Bearer access token ở backend, cấp một session cookie được bảo vệ cho browser. Cách này giúp giảm việc lộ access token cho JavaScript, nhưng **cookie tự động được browser gửi** theo chính sách, nên cần CSRF protection/SameSite, Secure, HttpOnly, session fixation và kiểm soát origin thích hợp.

**Bearer header không tự giải quyết XSS; cookie không tự giải quyết CSRF.** Chọn mô hình dựa trên các bề mặt tấn công thực tế và biện pháp đi kèm.

## 14. Token entropy, lưu trữ và giới hạn quyền

Một opaque Bearer token dạng reference nên **khó đoán**. Nếu AS dùng mã số tăng dần, timestamp hoặc username làm token, kẻ tấn công có thể thử đoán token hợp lệ.

Ví dụ thiết kế:

~~~text
random_bytes = CSPRNG(32)
opaque_token = BASE64URL_NO_PADDING(random_bytes)
token_id = HMAC_SHA256(as_lookup_secret, opaque_token)
~~~

Sinh đúng **32 byte ngẫu nhiên** cung cấp khoảng **256 bit entropy** trước encoding. Base64url chỉ là cách mã hóa biểu diễn byte, **không phải mã hóa giữ bí mật**. Không hardcode token trong source, unit test snapshot công khai, CI log hoặc dashboard.

**AS không nhất thiết phải lưu plaintext token** nếu nó có thể tra cứu một digest/HMAC an toàn. Cần phân biệt:

- **Token value:** credential mà client phải giữ kín.
- **Token index/digest:** chi tiết lookup nội bộ tại AS.
- **Metadata:** client, subject, granted scope, audience, expiry, revocation state.

Không xuất Token Store trực tiếp cho RS để RS “tự kiểm tra nhanh”. Hợp đồng introspection giúp giữ quyền truy cập trạng thái token tập trung và có thể quản lý giới hạn metadata theo danh tính RS.

### Least privilege cho Bearer token

AS nên cấp:

1. **Audience hẹp**: token dành cho một API hoặc ranh giới tài nguyên rõ ràng.
2. **Scope tối thiểu**: chỉ nhóm thao tác cần thiết.
3. **Thời hạn phù hợp rủi ro**: không mặc định token sống lâu nhất có thể.
4. **Binding với grant/client**: không cho client thay đổi quyền đã cấp bằng cách gửi lại request tùy ý.
5. **Chính sách thu hồi và giám sát**: xử lý khi token hoặc credential của client bị lộ.

## 15. Introspection caching: đánh đổi độ trễ và thu hồi

Nếu RS introspect opaque Bearer token ở **mỗi request**, AS và Token Store có thể chịu tải lớn, tăng độ trễ hoặc tạo phụ thuộc khả dụng. RS có thể cache **kết quả xác minh tích cực** trong TTL hữu hạn.

Giả sử chính sách ví dụ:

~~~text
max_positive_cache_ttl = 20 seconds
clock_safety_margin = 2 seconds

if exp exists:
    ttl = max(0, min(
        20,
        exp - current_unix_seconds - 2
    ))
else:
    ttl = policy_defined_short_ttl_or_zero

cache_key = (
    trusted_issuer,
    introspection_caller_identity,
    expected_audience,
    HMAC_SHA256(local_cache_key, bearer_token)
)
~~~

Nếu token còn **11 giây** mới hết hạn, TTL theo ví dụ tối đa là **9 giây**. Các giá trị 20 và 2 giây chỉ minh họa; **RFC 7662 không quy định một TTL cố định**.

Các yêu cầu:

- Không cache quá `exp` hoặc quá giới hạn hợp đồng.
- Không dùng cache của issuer/tenant/RS/audience khác, đặc biệt nếu AS trả metadata theo caller.
- Không dùng cache `active:true` quá hạn để “cứu” hệ thống khi AS lỗi.
- Cache `active:false`, nếu có, cần ngắn và theo chính sách; **timeout/5xx không phải kết quả token inactive**.
- Tránh raw token trong cache key hiển thị, log và metrics; bảo vệ metadata `sub`/scope/audience trong cache.
- **Quyền sở hữu dữ liệu** vẫn phải được kiểm tra ở RS, không tự suy từ cache token.

### Cửa sổ chậm thu hồi

Nếu AS thu hồi token lúc **10:05:00** nhưng RS vừa cache `active:true` đến **10:05:15**, RS có thể còn chấp nhận token trong 15 giây theo thiết kế cache, trừ khi có cơ chế invalidation bổ sung. **Revocation không mặc nhiên có hiệu lực tức thì ở mọi RS.**

Hệ thống cần đặt SLO, đo độ trễ thu hồi và cân nhắc TTL ngắn, push invalidation hoặc chính sách xác minh mới cho endpoint nhạy cảm. Không hứa “revoke ngay lập tức” nếu vẫn có các RS dùng cache đến hết TTL.

## 16. Khả năng chịu lỗi: không fail open khi introspection gián đoạn

Opaque reference token thường làm RS phụ thuộc vào AS/introspection hoặc cache hợp lệ. Khi AS gặp timeout, 5xx, DNS/TLS lỗi hay Token Store không sẵn sàng, RS không thể lấy một kết quả xác minh mới.

| Tình huống | Trạng thái tin cậy tại RS | Hành vi |
| --- | --- | --- |
| AS trả `active:true` và metadata đạt policy | Đã xác minh | Tiếp tục authorization |
| AS trả `active:false` | Kết quả âm hợp lệ | Từ chối token |
| AS lỗi, cache tích cực đúng context còn TTL | Có quyết định cũ vẫn còn hiệu lực theo policy | Có thể dùng cache, kiểm tra expiry/scope/ACL |
| AS lỗi, cache trống hoặc hết TTL | **Chưa xác minh được** | **Fail closed**, có thể trả 503 |
| AS trả 401 do RS dùng sai introspection credential | Lỗi xác thực của RS | Không tự kết luận token client invalid; cảnh báo vận hành |
| AS vừa cấp token nhưng replica chưa thấy | Có thể gặp replication lag | Đo và khắc phục nhất quán trạng thái; không cho qua token đoán |

Khuyến nghị triển khai:

- Timeout và deadline rõ ràng cho mỗi introspection call.
- Retry **có giới hạn** với backoff khi phù hợp, không khuếch đại AS đang quá tải.
- Connection pooling, rate limits, circuit breaker và HA cho AS/Token Store.
- Monitoring latency p95/p99, tỷ lệ `active:false`, lỗi RS authentication, cache hit/miss, revocation lag và 401/403/503.
- Không để lỗi AS đẩy application vào trạng thái “tạm bỏ qua authentication”.

**Fail closed** bảo vệ dữ liệu bằng cách không cho truy cập khi thiếu bằng chứng. Đồng thời cần **phân biệt lỗi hạ tầng với token invalid**, để client không liên tục refresh token một cách vô ích và đội vận hành nhìn thấy nguyên nhân thật.

## 17. Ví dụ Spring Security Resource Server với opaque Bearer token

Spring Security cung cấp cơ chế Bearer token authentication và OAuth 2.0 Resource Server. Với opaque token, RS có thể dùng **OpaqueTokenIntrospector** để xác minh qua AS.

Ví dụ `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

Secret trong ví dụ là **biến môi trường hoặc nguồn cấu hình runtime**, không phải giá trị hardcode. Credential này chỉ tồn tại tại backend RS. Nếu AS yêu cầu mTLS hoặc phương thức khác, phải cấu hình HTTP client/introspector đúng hợp đồng.

### Cấu hình endpoint kiểm tra scope

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Các type/import và dependency cần được bổ sung theo phiên bản Spring Boot/Security thực tế. Spring Security thường ánh xạ scope từ introspection thành `GrantedAuthority` có tiền tố `SCOPE_`.

**Cấu hình scope chưa chứng minh đã xác minh audience và issuer.** RS phải thực thi chính sách chấp nhận token đầy đủ, ví dụ sử dụng wrapper quanh `OpaqueTokenIntrospector`:

~~~text
function introspect_and_validate(raw_bearer_token):
    principal = trusted_delegate.introspect(raw_bearer_token)
    require principal is active according to trusted delegate
    require principal attributes satisfy expected issuer binding
    require principal attributes contain expected audience
    require principal attributes satisfy time/sender contract
    return principal
~~~

Đây là **mã giả**, không phải Java biên dịch. Những kiểm tra bắt buộc phải chạy **trước khi authentication được coi là thành công**, không chỉ ở một controller dễ bị bỏ qua.

### Controller vẫn phải kiểm tra quyền trên dữ liệu

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable String orderId,
        Authentication authentication) {
    return orderService.getVisibleOrderForVerifiedCaller(
        authentication, orderId);
}
~~~

`getVisibleOrderForVerifiedCaller` phải kiểm tra chủ thể/tenant và ACL của đơn hàng; không được chỉ tải đơn theo ID. Nếu token đến từ `client_credentials`, principal có thể là dịch vụ, cần chính sách riêng thay vì tự bịa người dùng.

## 18. Opaque Bearer và JWT Bearer: cùng cách trình, khác cách xác minh

| Khía cạnh | Opaque Bearer token | JWT Bearer access token |
| --- | --- | --- |
| Dạng chuỗi | Thường là reference ngẫu nhiên, RS không biết nội dung | JWT JWS có header/payload/signature |
| Cách gửi API | `Authorization: Bearer <token>` | `Authorization: Bearer <token>` |
| Cách RS xác minh | Thường introspection RFC 7662 hoặc cơ chế trạng thái tin cậy | Thường chữ ký + `iss`/`aud`/`exp`/scope đã được kiểm tra |
| Thu hồi trước hạn | AS điều chỉnh trạng thái; RS thấy qua introspection/cache | Xác minh offline cần cơ chế bổ sung để biết revoke trước `exp` |
| Độ phụ thuộc mạng | Có khi không có cache còn hạn | Có thể ít hơn nếu đã có khóa xác minh tin cậy |
| Riêng tư | Client/RS không đọc claim trực tiếp từ handle | Payload JWS thường đọc được, chữ ký không mã hóa |
| Nguy cơ nếu lộ | Ai giữ token có thể trình tại audience hợp lệ khi chưa revoked | Tương tự nếu JWT dùng Bearer và chưa có sender constraint |

JWT JWS **không mã hóa payload**. Chỉ decode Base64url không làm JWT đáng tin; RS phải xác minh chữ ký, thuật toán cho phép, khóa của issuer đúng, audience, thời gian và các claim. Không chuyển chế độ “opaque hay JWT tùy xem chuỗi có dấu chấm” nếu AS–RS chưa có giao thức phân loại và trust policy rõ ràng.

Một JWT access token **cũng có thể được introspect** nếu hệ thống thiết kế như vậy. Cách biểu diễn token và cách sử dụng Bearer là hai quyết định kiến trúc độc lập.

## 19. Case study: Shop Web, Orders API và Reports Worker

Giả sử:

- AS: `https://auth.example.com`, cấp opaque Bearer access token.
- Orders API: audience `https://api.example.com/orders`, scope `orders.read`/`orders.write`.
- Reports API: audience `https://api.example.com/reports`, scope `reports.read`.
- `shop-web`: Authorization Code + PKCE, đại diện người dùng `user-42`.
- `nightly-report-worker`: Client Credentials, đại diện dịch vụ.

### A. Request đọc đơn hợp lệ

1. AS cấp `T1` cho `shop-web`, audience Orders, scope `orders.read`, chưa hết hạn.
2. Client gửi `Authorization: Bearer T1` đến Orders API qua HTTPS.
3. RS introspect, nhận `active:true`, đúng issuer/audience/exp và scope.
4. RS kiểm tra `user-42` có quyền đọc đơn `123` và trả HTTP 200.

### B. Token hợp lệ nhưng thiếu quyền sửa

Client dùng `T1` gửi `PATCH /orders/123`. Token vẫn `active:true` nhưng không có `orders.write`; RS trả HTTP 403. Không có cách nào “nâng quyền” chỉ bằng cách đổi HTTP method hoặc sửa header `X-Scope`.

### C. Token Orders bị gửi đến Reports API

Reports API nhận `T1`. Dù AS có thể trả `active:true`, token có audience Orders, nên Reports phải từ chối. **Audience ngăn token substitution giữa hai API**, dù cùng AS phát hành.

### D. Token Bearer bị lộ

Kẻ tấn công lấy được `T1` từ một log chứa Authorization header. Kẻ này có thể gửi token tới Orders API và thử đọc những đơn mà chủ thể của token được phép. Không cần biết password hoặc private key của `shop-web`. Đội vận hành phải xử lý lộ credential, thu hồi token/grant khi phù hợp, xóa đường rò log và điều tra sự kiện đã xảy ra.

### E. Dịch vụ dùng client credentials

`nightly-report-worker` xin token `T2` cho Reports API với `reports.read`. AS cấp Bearer token cho dịch vụ. RS tạo **service principal** từ metadata client/grant đã xác minh, không mặc định có người dùng cuối. Token `T2` không được dùng ở Orders API chỉ vì service chạy nội bộ.

### F. AS không sẵn sàng

Orders API không nhận response introspection cho `T1`. Nếu có cache đúng issuer/audience còn TTL và chính sách cho phép, RS có thể dùng; nếu cache trống/hết hạn thì RS **fail closed**. Việc header Bearer đúng cú pháp **không đủ để cho truy cập**.

## 20. Ma trận kiểm thử Bearer token

| Kiểm thử | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| Có Authorization Bearer hợp lệ | Token active, đủ policy | Tạo authentication rồi kiểm tra scope/ACL |
| Header thiếu | Không có token | 401 + Bearer challenge |
| Sai scheme | `Authorization: Basic` tại endpoint chỉ cho Bearer | Không coi là Bearer authentication |
| Header Bearer thiếu giá trị | `Authorization: Bearer` không có token | Từ chối |
| Header quá dài hoặc sai cú pháp | Input bất thường | Từ chối an toàn, giới hạn tài nguyên |
| Header cùng query token | Hai phương thức truyền credential | Từ chối `invalid_request` theo policy |
| Token chỉ giống prefix hợp lệ | Token giả có `ot_` | Introspection `active:false`, từ chối |
| JWT text có dấu chấm | Token không rõ nguồn | Không tự chấp nhận khi chưa verify |
| Introspection `active:false` với HTTP 200 | Token inactive | 401, không tạo authentication thành công |
| Token đã hết hạn | `exp` đã qua | Từ chối |
| Token đã revoked | AS trả `active:false` | Từ chối |
| Token đúng scope nhưng wrong audience | Token Orders tại Reports | Từ chối |
| Token đúng audience nhưng wrong issuer | AS/tenant không tin cậy | Từ chối |
| Token hợp lệ nhưng thiếu scope | GET cần `orders.read` | 403 `insufficient_scope` |
| Có scope nhưng không sở hữu dữ liệu | Caller khác owner đơn | Từ chối quyền nghiệp vụ |
| Client Credentials không có user | Service principal | Không bịa user ID |
| AS không trả `aud`, RS yêu cầu field | Không có caller-bound guarantee | Fail closed/từ chối |
| Introspection response sai kiểu `active` | `"active":"true"` | Không ép kiểu thành Boolean |
| AS timeout/5xx và cache trống | Chưa xác minh được | Không fail open, có thể 503 |
| AS timeout, cache đúng context còn TTL | Có kết quả tin cậy còn hạn | Có thể dùng theo policy, kiểm tra expiry/ACL |
| Cache hết TTL | AS chưa phục hồi | Không kéo dài cache ngầm |
| Cache của Orders dùng tại Reports | Sai audience/RS | Không tái sử dụng |
| Revoke rồi RS có cache dương | Cửa sổ chậm thu hồi | Không vượt TTL/SLO đã cam kết |
| Token lộ qua URL | `?access_token=` | Phát hiện, chặn/loại bỏ theo thiết kế |
| Token lộ qua log | Có raw Authorization | Test cơ chế redact, không ghi credential |
| Sender-constrained token chỉ có chuỗi | Thiếu proof/chứng chỉ yêu cầu | RS không chấp nhận |
| Retry thao tác ghi bằng Bearer token | Cùng request nghiệp vụ | Authorization vẫn kiểm tra; idempotency nếu cần |

**Ưu tiên kiểm thử:** token bị đánh cắp, Bearer header sai, `active:false`, wrong audience, thiếu scope, quyền dữ liệu, cache stale và AS outage. Đó là những tình huống phân biệt một API “có header Authorization” với một Resource Server thực sự an toàn.

## 21. Checklist triển khai Bearer token trên production

1. **Định nghĩa đúng:** Team có phân biệt Bearer token type với opaque/JWT format và loại grant không?
2. **Token endpoint:** AS có phát hành token qua grant hợp lệ, trả `token_type` đúng và không cache credential trên HTTP không?
3. **Bearer transport:** Client dùng `Authorization: Bearer` qua HTTPS; không gửi token trong URL hoặc nhiều nguồn cùng lúc?
4. **Bảo vệ token tại client:** Credential được giữ theo threat model, không ghi vào source, log hoặc hệ thống bên thứ ba không cần thiết?
5. **Resource Server:** RS có xác minh token qua AS tin cậy/introspection hoặc cơ chế JWT đúng trước khi tạo authentication?
6. **Audience/issuer:** RS từ chối token sai API, sai AS/tenant ngay cả khi `active:true`?
7. **Scope:** RS lấy granted scope đã xác minh, không tin requested scope/header do client tự khai báo?
8. **Quyền nghiệp vụ:** Sau khi đủ scope, RS còn kiểm tra ACL/tenant/ownership cho tài nguyên cụ thể?
9. **TTL:** Token có hạn dùng phù hợp, đồng hồ và `exp` được kiểm soát, cache không vượt hạn?
10. **Revocation:** Có endpoint/chính sách thu hồi và SLO đo thời gian RS ngừng chấp nhận?
11. **Cache:** Key có phân vùng issuer/audience/RS caller, không dùng cache hết hạn khi AS lỗi?
12. **Fail closed:** Introspection timeout/5xx/TLS hoặc sai credential RS không biến thành authentication thành công?
13. **HTTP errors:** 401, 403, `invalid_token` và `insufficient_scope` được phân loại đúng theo RFC 6750?
14. **Lộ credential:** Proxy, APM, analytics, crash reports, tracing có che `Authorization` và query credential không?
15. **Sender constraints:** Với endpoint rủi ro cao, có đánh giá mTLS/DPoP đúng giao thức thay vì cho rằng Bearer tự chống replay?
16. **Gateway/microservices:** Không chuyển nguyên Bearer token sang downstream RS khác audience khi chưa có delegation/token exchange phù hợp?
17. **Kiểm thử:** Có negative tests cho malformed credential, revoked/expired, wrong audience, missing scope, cross-tenant, cache và AS outage?

**Kết luận:** **Bearer token** trong OAuth 2.0 là **credential được sử dụng bằng cách trình chính token đó**, không phải một định dạng dữ liệu như JWT hay opaque. Với **opaque Bearer access token**, Resource Server thường xác minh hiệu lực qua **introspection**, tiếp tục kiểm tra issuer, audience, scope, thời hạn, thu hồi và quyền nghiệp vụ. Vì bất kỳ ai nắm token còn hiệu lực đều có thể thử sử dụng nó, thiết kế an toàn phải **bảo vệ token khỏi rò rỉ, cấp quyền tối thiểu, giới hạn thời hạn, kiểm soát cache và fail closed khi không xác minh được**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): định nghĩa Bearer token, cách gửi qua HTTP, WWW-Authenticate, lỗi và rủi ro bảo mật.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, token response, scope, grant và vai trò OAuth.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): kiểm tra `active`, scope, issuer/audience và trạng thái opaque token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): vô hiệu token trước hạn.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ Authorization Code grant.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc token với Resource Server đích.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): access token ràng buộc chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): chống sử dụng token không có proof sở hữu khóa.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): profile JWT access token, kiểm tra chữ ký và claims.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth 2.0 hiện đại.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): pipeline Bearer token và introspection.
