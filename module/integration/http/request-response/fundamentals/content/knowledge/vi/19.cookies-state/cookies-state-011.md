# Phân biệt cookie, phiên và token xác thực

Trong một ứng dụng web, ba từ **cookie**, **phiên (session)** và **token xác thực** thường được nói liền nhau: “đăng nhập xong server tạo cookie”, “session hết hạn”, “gửi token lên API”. Nếu không tách đúng khái niệm, người phát triển rất dễ nghĩ rằng **cookie tự là bằng chứng đăng nhập**, **session luôn nằm trong cookie**, hoặc **JWT luôn có nghĩa là hệ thống không có session**. Cả ba suy luận đều không đúng trong mọi kiến trúc.

Hãy nhìn một request sau đăng nhập:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=opaque-random-session-id

```

và một request API khác:

```http
GET /api/me HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer opaque-access-token

```

**Cả hai có thể xác thực cùng một người dùng**, nhưng cách truyền credential, cách kiểm tra và quản lý vòng đời có thể khác. Cookie là một **cơ chế HTTP/browser lưu và đính kèm cặp name/value**; session là một **ngữ cảnh tương tác được ứng dụng quản lý**; token là một **credential hoặc vật mang chứng nhận/claims** được bên xác minh chấp nhận theo quy tắc. Một SID ngẫu nhiên trong cookie cũng là **một dạng bearer credential/token theo nghĩa rộng**, dù không phải JWT.

Bài nằm trong chương **Cookie và trạng thái** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo mục tiêu module, chúng ta theo dõi đường đi HTTP request–response qua URL, method, status code, header, body, phiên bản HTTP và kết nối; phân tích cache, redirect, content negotiation, CORS và lỗi vận chuyển. Bài này tập trung **phân biệt ba khái niệm và chọn đúng mô hình cho từng loại client**, không mặc định một cơ chế là tốt nhất trong mọi trường hợp.

Sau bài học, bạn có thể:

1. Phân biệt **cơ chế lưu/gửi cookie**, **session state** và **token/credential** mà không đánh đồng cách truyền với cách xác minh.
2. Đọc `Set-Cookie` response, `Cookie` request và `Authorization` request header.
3. Mô tả cách hoạt động của **opaque session ID tra session store**, **opaque access token có introspection/lookup** và **JWT có chữ ký tự mang claims**.
4. Phân biệt **access token**, **refresh token**, **ID token** và **CSRF token** theo vai trò, audience và vòng đời.
5. Hiểu vì sao **JWT là định dạng**, Bearer là **cách sử dụng credential**, còn OAuth 2.0/OIDC là **các bộ quy trình/protocol** chứ không đồng nghĩa nhau.
6. Đánh giá **TTL, rotate, revoke, logout, nhiều thiết bị, account disable và quyền bị thay đổi**.
7. Lựa chọn **HttpOnly cookie**, **Authorization header**, BFF và các mô hình kết hợp theo trust boundary.
8. Phân tích độc lập **Secure, HttpOnly, SameSite, CORS, CSRF, XSS, audience/scope và authorization**.
9. Đọc HTTP `401`/`403`, redirects, cache và timeout mà không nhầm lỗi cookie với lỗi xác thực token.
10. Thực hành với DevTools, cURL, Java HttpClient và Jakarta Servlet.

## 1. Định nghĩa ba khái niệm

| Thuật ngữ | Bản chất | Ví dụ | Ai kiểm soát tính hợp lệ? |
|---|---|---|---|
| **HTTP cookie** | Cặp name=value và metadata trong user agent; được gửi lại theo URL/context | `locale=vi`, `__Host-sid=R1` | Browser quyết định lưu/chọn/gửi; server quyết định tin giá trị nào |
| **Session** | Ngữ cảnh tương tác/xác thực qua nhiều requests | Session record `R1 -> user u42`; login context | Ứng dụng, session manager hoặc auth service |
| **Session ID (SID)** | Mã định danh/tham chiếu tới session | Chuỗi ngẫu nhiên `R1` | Backend xác minh với store |
| **Authentication credential/token** | Vật chứng để yêu cầu xác thực hoặc truy cập theo scheme | Opaque bearer token, JWT access token, SID | Resource/auth server theo contract |
| **Authorization decision** | Quyết định caller có được thao tác trên resource không | User u42 được xem invoice 42? | Backend/resource server |
| **Identity claim** | Thông tin mô tả đối tượng, cần validation | `sub` trong token có chữ ký | Token validator/identity provider và ứng dụng |

**Cookie không bắt buộc mang credential**: `theme=dark` là preference. **Session không bắt buộc dùng cookie**: có thể dùng header chứa opaque handle hoặc kênh khác. **Token không bắt buộc là JWT hay được cất trong cookie**: OAuth access token có thể opaque, và JWT có thể được gửi qua `Authorization` hoặc cookie nếu kiến trúc chọn vậy.

### 1.1. Phân biệt ba câu hỏi

- **Lưu/gửi ở đâu?** Cookie jar, Authorization header, in-memory client state, secure native-app storage.
- **Giá trị là gì?** Random opaque ID, bearer token, signed JWT, sender-constrained token, preference.
- **Server xác minh bằng cách nào?** Session store lookup, introspection, signature+claims validation, revocation/version check, domain authorization.

Không dùng từ “cookie auth” như một định nghĩa về **định dạng token**. Nó chủ yếu nói đến **cách browser vận chuyển credential**.

## 2. Ba trục độc lập: vật chứa, credential, trạng thái

Một sơ đồ khái niệm:

```mermaid
flowchart TD
    B["Browser / Client"] -->|"Cookie hoặc Authorization header"| C["Credential: SID / opaque token / JWT"]
    C --> V{"Cách xác minh?"}
    V -->|"Lookup server state"| S["Session store: user, expiry, revoke"]
    V -->|"Introspection"| I["Authorization server / token store"]
    V -->|"Verify signature + claims"| J["JWT validator"]
    S --> A["Authenticated identity/context"]
    I --> A
    J --> A
    A --> Z["Resource authorization: scope + ownership + policy"]
    Z --> R["HTTP response"]
```

Một ứng dụng có thể chọn đồng thời:

- **Browser → BFF**: HttpOnly cookie chứa SID, BFF tra session store.
- **BFF → backend API**: access token Bearer nằm ở `Authorization` của server-to-server request.
- **Mobile → API**: access token lưu theo cơ chế bảo mật của nền tảng, truyền bằng Authorization header.
- **Public GET**: không có credential nào, chỉ trả tài nguyên công khai.

### 2.1. Không suy identity từ connection

HTTP/1.1 keep-alive, HTTP/2 multiplexed streams và HTTP/3 QUIC connection IDs **không phải phiên đăng nhập ứng dụng**. Client có thể mở connection mới mà vẫn gửi cookie/token; proxy có thể pool connections. Backend phải xác thực và quyết định quyền trên từng protected request.

### 2.2. HTTP vốn là trao đổi request–response

“Stateless HTTP” không có nghĩa một server **không được lưu trạng thái**. Nó chỉ không tự đặt một cơ chế bắt buộc để duy trì login qua requests. Ứng dụng xây auth state ở lớp của mình bằng session, token hoặc kết hợp.

## 3. Cookie trong HTTP: Set-Cookie response và Cookie request

Server có thể trả hai cookie:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-sid=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Secure; SameSite=Lax; Max-Age=2592000
Cache-Control: no-store

{"authenticated":true}
```

Request sau đó tới cùng host/đường dẫn phù hợp:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-session-id; locale=vi

```

**`Set-Cookie` là header của response**, chứa cả attributes. **`Cookie` là header của request**, chứa các cặp name/value được browser chọn. Request **không lặp lại** `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` hay `Max-Age`.

### 3.1. Cookie jar thuộc client

Trình duyệt lưu cookie cùng metadata liên quan:

| Thuộc tính | Ảnh hưởng chính |
|---|---|
| `Domain` hoặc **host-only** | Host request nào đủ điều kiện nhận cookie |
| `Path` | Những đường dẫn request nào khớp |
| `Secure` | Chỉ gửi qua kênh user agent coi an toàn, thường HTTPS |
| `HttpOnly` | Giới hạn API phía trang như `document.cookie` đọc/sửa credential |
| `SameSite=Strict/Lax/None` | Giới hạn gửi trong một số site contexts |
| `Max-Age` / `Expires` | Tuổi cookie trong browser jar |
| `Partitioned` nếu hỗ trợ | Có thêm khóa phân vùng theo top-level site/context |

Chính sách browser còn xét third-party blocking, user settings và các ràng buộc prefix như `__Host-`. **Cookie không tự là một kho bí mật bất khả truy cập**; server, proxy nhận request và những công cụ có quyền có thể thấy credential trong HTTP message.

### 3.2. Một cookie preference không phải authentication

```http
Cookie: theme=dark; locale=vi
```

Server có thể dùng hai giá trị này để chọn giao diện. Nhưng một cookie `role=admin` do client gửi **không thể là căn cứ cấp quyền** nếu server không có cơ chế ký/xác minh và policy phù hợp. **Client kiểm soát dữ liệu request**.

### 3.3. Không gộp nhiều Set-Cookie bằng dấu phẩy

```http
Set-Cookie: __Host-sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000
```

Mỗi Set-Cookie field cần được giữ riêng; không gộp tùy ý thành một list phân cách dấu phẩy. Thuộc tính `Expires=Wed, 09 Jun 2027 10:18:14 GMT` còn có dấu phẩy bên trong.

### 3.4. JavaScript không đọc Set-Cookie qua Fetch

```javascript
const response = await fetch("/api/me", {
  credentials: "same-origin"
});
console.log(response.headers.get("Set-Cookie")); // null trong browser Fetch
```

Browser lọc `Set-Cookie` khỏi `Response.headers` được script truy cập, **ngay cả khi cookie được browser xử lý**. Nếu SID có `HttpOnly`, `document.cookie` cũng không hiện SID. Dùng Network/Storage DevTools, không gỡ HttpOnly để debug.

## 4. Session là “tình trạng tương tác”, không phải một cookie cụ thể

Một **server-side session** thường là record được backend quản lý:

```text
sessionIdHash: H(R1)
userId: u42
authenticatedAt: ...
lastQualifiedActivityAt: ...
idleDeadline: ...
absoluteDeadline: ...
revoked: false
authLevel: password+mfa
```

Browser chỉ giữ `R1`. Khi request mang `Cookie: __Host-sid=R1`, backend **tra record và kiểm tra**.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Session store
    B->>A: POST /login (credentials)
    A->>A: Xác minh credentials
    A->>S: Tạo record với SID R1 ngẫu nhiên
    S-->>A: Persisted
    A-->>B: 303 Set-Cookie sid=R1; HttpOnly; Secure
    B->>A: GET /account + Cookie sid=R1
    A->>S: Lookup R1, check TTL/revocation
    S-->>A: Identity and session state
    A->>A: Kiểm tra quyền tài nguyên
    A-->>B: 200 account page
```

**Không có cookie không nhất thiết không có session**: native app có thể gửi SID bằng một header riêng theo contract, dù cookie phổ biến trên browser. **Có cookie không nhất thiết có session hợp lệ**: SID có thể sai, bị revoke hoặc hết hạn.

### 4.1. Session có thể vô danh

Một website có thể tạo anonymous session để giữ một CSRF challenge hoặc trạng thái wizard trước login. Khi user đăng nhập, phải **regenerate/rotate SID** để tránh attacker cố định anonymous SID và được hưởng phiên authenticated (**session fixation**).

### 4.2. Session không phải toàn bộ dữ liệu nghiệp vụ

Không dùng SessionRecord làm database duy nhất cho đơn hàng, inventory, profile hoặc ledger. Business state nên nằm ở domain persistence với transaction/idempotency và authorization riêng. Session chỉ chứa thông tin phục vụ identity/ngữ cảnh ngắn hạn phù hợp.

### 4.3. Store là một lựa chọn kiến trúc

Có thể lưu session trong process memory, Redis, database hoặc centralized auth service. Với nhiều application instances, cần chia sẻ/đồng bộ store hoặc routing phù hợp. Sticky sessions không bảo đảm phiên sống qua node failure.

## 5. Token là credential: opaque không đồng nghĩa JWT

Từ **token** có nghĩa rộng trong bảo mật: một giá trị được phát hành và dùng theo một protocol/contract để chứng minh quyền hoặc tham chiếu trạng thái. Trong HTTP API, hai dạng phổ biến:

**Opaque token:**

```text
A1stVgYb... (chuỗi bí mật khó đoán, không có claims cho client tự đọc)
```

**JWT (JSON Web Token):**

```text
base64url(header).base64url(payload).base64url(signature)
```

Đối với JWT có chữ ký thông thường (JWS compact), ba phần chứa header, claims và signature. Đây là một **định dạng token**, không phải lời cam kết mọi token đều JWT hoặc mọi JWT đều là access token.

### 5.1. SID có thể là bearer token theo nghĩa rộng

Nếu server chấp nhận “bất kỳ ai trình ra đúng SID hợp lệ đều được nhận identity tương ứng” thì SID có thuộc tính **bearer credential**. Vậy **session** và **token** không hoàn toàn là hai lựa chọn đối lập: một session thường **được truy cập thông qua token dạng opaque SID**.

### 5.2. Opaque access token không nhất thiết là session ID

Một authorization server có thể cấp một chuỗi opaque có audience/scope/expiry, resource server phải **introspect hoặc lookup** để biết token có hiệu lực và quyền gì. Nó vẫn là **access token**, không bắt buộc mang session record như SID của web app.

### 5.3. Token không tự chứng minh độ tin cậy vì tên/format

Client gửi:

```http
Authorization: Bearer some-token-value
```

Backend không được suy token hợp lệ chỉ vì có `Bearer` hoặc nhìn thấy ba phần ngăn bởi dấu chấm. Cần xác minh theo scheme, issuer/audience, expiry, signature (nếu JWT), scope, revocation và quyền resource.

## 6. Authentication, authorization và session continuity

Ba bài toán liên quan nhưng khác nhau:

1. **Authentication (xác thực):** ai/đối tượng nào đang đưa bằng chứng nhận diện? Login password/MFA hoặc validation token có thể tạo identity.
2. **Session continuity:** các request sau nối với ngữ cảnh xác thực nào? Ví dụ SID trỏ tới session record hoặc token còn hiệu lực.
3. **Authorization (phân quyền):** identity đó có thể làm gì với resource cụ thể?

Giả sử server xác minh user `u42`. Điều đó **không đủ** để xem `GET /invoices/900` nếu hóa đơn thuộc người khác:

```http
GET /invoices/900 HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=valid-sid

```

Nếu user đã xác thực nhưng thiếu quyền, có thể trả `403 Forbidden` (hoặc `404` nếu có chủ đích ẩn sự tồn tại tài nguyên). Không biến `200` thành quyền của tất cả users chỉ vì session lookup thành công.

### 6.1. Claims chỉ là dữ liệu đã được phát hành, không là policy quyết định cuối

Token có `roles` hoặc `scope` có thể làm đầu vào kiểm tra quyền, nhưng backend còn phải xét:

- Token **được phép dùng tại API này** không (audience).
- Operation có được cho bởi scope không.
- Resource có thuộc user/tenant không.
- Account/role có bị thu hồi hoặc policy đổi không.
- Mức xác thực có đủ (step-up MFA) không.

**Role claim cũ trong JWT có thể không phản ánh quyền vừa thay đổi** nếu backend không có cơ chế cập nhật/thu hồi tương ứng.

## 7. JWT: định dạng, chữ ký, mã hóa và giới hạn

Một JWT có chữ ký thường có dạng:

```text
header = {"alg":"RS256","typ":"JWT"}
payload = {
  "iss":"https://auth.example.com",
  "sub":"u42",
  "aud":"https://api.example.com",
  "exp":1796000000,
  "iat":1795996400,
  "scope":"orders:read"
}
signature = sign(header.payload, trusted_private_key)
```

Đây là **pseudodata không dùng làm JWT hợp lệ**. `exp`, `iat` là numeric timestamps theo chuẩn JWT; giá trị chỉ để minh họa. Một access token JWT phải được resource server xác minh chữ ký và claims theo token profile/issuer contract.

### 7.1. Signed không bằng encrypted

Trong một **JWS-signed JWT** thông thường, header và payload là **Base64url-encoded**, không tự được mã hóa. Bất kỳ ai sở hữu token có thể giải mã đọc claims (không cần key) dù không sửa chúng mà giữ chữ ký hợp lệ được. **Không đưa password, raw secret hoặc PII không cần thiết vào JWT claims.**

JWT cũng có dạng **JWE encrypted** khi thiết kế yêu cầu bảo mật nội dung, nhưng đó là cơ chế/format khác, cần quản lý khóa và validation riêng. **Đừng nói mọi JWT đều được mã hóa.**

### 7.2. Không tin alg/kid từ token một cách tùy tiện

Một JWT validator an toàn cần:

1. Chỉ chấp nhận **algorithms** được cấu hình rõ cho issuer/token type.
2. Lấy public/secret keys từ nguồn tin cậy, gắn key với đúng issuer/tenant.
3. Không chấp nhận chữ ký rỗng/`alg=none` ngoài cơ chế đặc biệt được contract cho phép.
4. Xác minh `iss`, `aud`, `exp`, `nbf` và các claims bắt buộc tùy profile.
5. Không dùng `kid`/URL trong header để đọc file hoặc fetch arbitrary keys không tin cậy.
6. Tách token dùng cho API này khỏi token của dịch vụ khác (**token substitution**).
7. Thực thi authz, rate limits và revocation policy bổ sung.

```mermaid
flowchart TD
    T["Request Authorization: Bearer JWT"] --> P["Parse token + expected profile"]
    P --> S{"Signature và alg/key hợp lệ?"}
    S -->|Không| X["Reject"]
    S -->|Có| C{"iss/aud/exp/nbf/scope đúng?"}
    C -->|Không| X
    C -->|Có| R{"Revocation/subject status và resource quyền?"}
    R -->|Không| F["Deny"]
    R -->|Có| O["Serve authorized operation"]
```

### 7.3. JWT không bắt buộc stateless hoàn toàn

Resource server có thể xác minh chữ ký **không lookup session store mỗi request**, nhưng vẫn cần authorization dữ liệu động, key rotation, issuer metadata, revocation lists, token versions hoặc account disabled checks. Có thể là **stateless ở một phần kiểm tra token**, không phải “hệ thống không có state”.

## 8. Phân biệt access token, refresh token, ID token và CSRF token

| Token | Mục đích | Bên xử lý / audience | Có dùng gọi API business? |
|---|---|---|---|
| **Access token** | Cấp quyền truy cập resource trong phạm vi nhất định | Resource/API server | **Có**, nếu đúng audience/scope |
| **Refresh token** | Xin cấp access token mới theo flow được phép | Authorization server/token endpoint | **Không dùng trực tiếp gọi business API** |
| **ID token (OIDC)** | Truyền thông tin về sự kiện xác thực và identity tới OIDC client | OIDC relying party/client | **Không dùng thay access token** |
| **Session ID** | Tham chiếu trạng thái đăng nhập/phiên của app | App/session validator | Có thể dùng tại app theo cookie-session contract |
| **CSRF token** | Chứng minh yêu cầu có liên hệ với origin/session theo cơ chế CSRF | App CSRF validator | **Không phải credential login/authorization** |
| **One-time login/reset token** | Thực hiện thao tác khôi phục/xác nhận giới hạn | Endpoint cụ thể | Không dùng thay session/API access token |

**Các token này đều có thể là chuỗi ký tự**, nhưng chức năng, bên nhận và thời hạn khác nhau. **Không hoán đổi** chúng chỉ vì header/API cùng nhận một string.

### 8.1. Access token

Một API nhận:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer access-token-for-orders-api

```

Token có thể opaque hoặc JWT. Resource server phải xác minh theo token type và audience. `scope=orders:read` không tự cho user xem mọi đơn của người khác; cần resource ownership/tenant checks.

### 8.2. Refresh token

Refresh token thường có lifetime và điều kiện bảo vệ khác access token, có thể được **rotate** để phát hiện reuse theo profile. Vì nó cho khả năng xin credentials mới, có thể nhạy cảm hơn về vòng đời. Đừng gửi nó tới mọi resource APIs hoặc lộ vào JS/browser logs nếu không cần.

### 8.3. ID token

OIDC ID token dùng cho **client xác nhận identity/authentication event**, với các kiểm tra như issuer, audience, signature, expiration và nonce khi flow yêu cầu. Nó **không phải access token dành cho một bất kỳ API nào**. Một API không nên chấp nhận ID token như Bearer access credential chỉ vì token này cũng có `sub`.

### 8.4. CSRF token

CSRF token có thể được frontend đọc và gửi qua custom header/form để server xác minh intent/context, trong khi SID nằm trong **HttpOnly cookie**. Một CSRF token **không xác nhận user đã đăng nhập** và không cấp quyền resource.

## 9. Nơi truyền credential: Cookie hay Authorization?

Hai ví dụ:

**Cookie-based session:**

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=R1

```

**Bearer access token:**

```http
GET /api/me HTTP/1.1
Host: api.example.com
Authorization: Bearer T1

```

Cả hai là **HTTP request headers**; khác cách browser quản lý và cách backend hiểu giá trị.

| Khía cạnh | Cookie chứa SID/token | `Authorization: Bearer` |
|---|---|---|
| Browser tự gắn credential? | **Có thể** theo cookie jar/URL/Fetch credentials/policy | **Không tự vì cookie jar**; client/app thường cung cấp header |
| Cách set | Server response `Set-Cookie` hoặc API cookie phù hợp | Client code/protocol cung cấp token trong request |
| JavaScript đọc credential? | HttpOnly ngăn API trang đọc cookie tương ứng | Nếu JS nắm Bearer token, JS có thể truy cập giá trị |
| CSRF risk | Có thể cao hơn do ambient credential; cần CSRF controls | Phụ thuộc cách lưu/gửi; token chỉ do JS gắn không tự bị CSRF form gửi |
| XSS risk | XSS có thể **session-ride** dù HttpOnly | XSS có thể lấy token nếu JS lưu/giữ token |
| CORS | Cần khi script đọc response cross-origin; credentials mode quan trọng | CORS/preflight khi browser gọi cross-origin |
| Revocation | Tùy backend session/token model | Tùy token model; header không quyết định |
| Native/mobile | Cookie jar có thể dùng nếu contract | Authorization rất phổ biến |
| BFF | Browser cookie tới BFF | BFF thường dùng Authorization tới API nội bộ |

### 9.1. Đừng gắn token vào URL nếu không có lý do chuẩn riêng

Ví dụ anti-pattern:

```http
GET /api/me?access_token=secret HTTP/1.1
Host: api.example.com

```

Token trong URL có nguy cơ lộ qua logs, history, analytics/referrer hoặc các công cụ quan sát. Với access token, ưu tiên `Authorization` theo scheme, qua HTTPS; có các ngoại lệ protocol đặc biệt nhưng không dùng query như lựa chọn mặc định.

### 9.2. Authorization header cũng cần TLS

`Authorization: Bearer ...` không tự mã hóa token. Dùng HTTPS/TLS, xác minh certificate/hostname, giới hạn logs, không truyền token tới host/redirect không tin cậy.

## 10. Trường hợp JWT được lưu trong HttpOnly cookie

Có thể có một cookie:

```http
Set-Cookie: __Host-access=jwt-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Browser gửi:

```http
Cookie: __Host-access=jwt-value
```

Backend đọc cookie rồi xác minh JWT. **JWT không mất bản chất token chỉ vì ở cookie**, và cookie không biến JWT thành opaque session ID. Các thuộc tính `Secure`, `HttpOnly`, `SameSite` điều khiển việc browser xử lý cookie, trong khi `iss`/`aud`/`exp`/signature điều khiển token validation.

### 10.1. Cookie chứa JWT vẫn có CSRF risk

Nếu browser tự gửi cookie tới endpoint, attacker có thể cố gây cross-site request mà không cần đọc JWT. SameSite/CSRF/Origin controls vẫn cần theo threat model. Chuyển access token từ `Authorization` sang cookie có thể thay đổi CSRF/XSS trade-offs, **không tự làm an toàn hơn tuyệt đối**.

### 10.2. Không nhồi mọi claims vào cookie

JWT lớn có thể làm `Cookie` header phình ra trong nhiều requests, tăng chi phí HTTP/1.1 headers, HTTP/2/3 compression state và gây `431 Request Header Fields Too Large` hoặc giới hạn proxy. Opaque SID ngắn có lợi thế nhỏ gọn; JWT có lợi thế claims tự mang trong một số kiến trúc. Đây là trade-off, không phải định lý một bên luôn tốt hơn.

### 10.3. Signed JWT không tự thu hồi tức thì

Nếu JWT có `exp` còn 15 phút, server chỉ xác minh chữ ký/exp mà **không có denylist/version/account-status check**, một token đã được phát trước logout có thể tiếp tục được chấp nhận cho đến khi hết hạn. **Xóa browser cookie chỉ xóa bản sao ở client đó**, không thu hồi bản sao token đã bị lộ.


## 11. Vòng đời ba lớp: cookie, session và token có đồng hồ khác nhau

Ba cơ chế có thể cùng tồn tại nhưng hết hạn ở **ba nơi khác nhau**:

1. **Browser cookie expiry**: `Max-Age` hoặc `Expires`; browser có thể xóa trước vì policy/user action.
2. **Server-side session expiry**: idle deadline, absolute deadline và revocation.
3. **Token lifetime**: `exp`/`nbf` hoặc expiry trong token store/introspection, bên cạnh revocation và issuer policy.

```http
Set-Cookie: __Host-sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=604800
```

Cookie này được browser yêu cầu lưu khoảng **7 ngày**. Server có thể chỉ chấp nhận R1 trong **30 phút không hoạt động** hoặc **12 giờ tuyệt đối**, bất kể cookie còn. Nếu một JWT nằm trong cookie và có `exp` sau 15 phút, token sẽ hết hạn trước cookie.

### 11.1. Ma trận những trường hợp dễ nhầm

| Trên client | Trên server / trong token | Điều xảy ra |
|---|---|---|
| Cookie SID còn | Session record valid, đủ quyền | Request có thể thành công |
| Cookie SID còn | Session expired/revoked | Backend từ chối |
| Cookie SID mất | Session record còn | Browser thường không gửi credential |
| Cookie chứa JWT còn | JWT hết `exp` | Resource server từ chối token |
| Header Bearer có access token | Token bị revoke/denylist | Resource server từ chối nếu kiểm tra revoke |
| Refresh token còn hợp lệ | Access token hết hạn | Client có thể xin access token mới theo flow |
| Access token còn hạn | Account bị disabled | Backend cần chính sách user status/revocation thích hợp |
| Cookie chứa preference | Không có login session | Cookie không tạo authentication |

### 11.2. Session cookie không phải server session

Một cookie không có persistent expiry hữu hiệu là “session cookie” theo browser policy. Browser có thể khôi phục sau restart hoặc session restore. **Đóng tab không đảm bảo backend revoke session.**

### 11.3. Gia hạn không đồng nghĩa rotation

- **Gia hạn cookie**: response `Set-Cookie` mới, browser cập nhật tuổi cookie.
- **Gia hạn idle TTL**: backend cập nhật session store theo qualified activity.
- **Rotate SID**: sinh R2, chuyển trạng thái/thu hồi R1 theo policy.
- **Refresh access token**: dùng refresh credential để xin token access mới.
- **Refresh token rotation**: phát refresh token mới và vô hiệu hóa token cũ theo profile.

Không gộp tất cả thao tác trên thành một nút “refresh cookie”; mỗi thao tác có threat model và race riêng.

## 12. Tạo và dùng server-side session qua HTTP

Một login flow ví dụ:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Web App
    participant S as Session Store
    B->>A: POST /login với credentials
    A->>A: Authenticate + rate limit + MFA nếu cần
    A->>S: Rotate anonymous SID; tạo R1 -> userId
    S-->>A: Record persisted
    A-->>B: 303 + Set-Cookie sid=R1; Secure; HttpOnly
    B->>A: GET /account + Cookie sid=R1
    A->>S: Lookup R1, TTL/revoke checks
    S-->>A: Identity + session context
    A->>A: Authorize user với resource
    A-->>B: 200 account page
```

### 12.1. SID phải khó đoán

Sinh SID bằng **CSPRNG**. Một lựa chọn phổ biến là 16–32 bytes ngẫu nhiên (128–256 bits entropy) rồi encode Base64url/hex, không dùng user ID + timestamp hoặc sequential counter. Encoding **không tăng entropy**.

### 12.2. Regenerate khi login để chống session fixation

Nếu một anonymous SID A có sẵn trước login, server phải **rotate/regenerate SID** sau khi credentials được kiểm chứng, trước khi gắn quyền authenticated. Nếu nâng anonymous A thành authenticated mà không đổi ID, attacker đã biết A có thể cố chiếm phiên.

### 12.3. Không đặt SID vào URL

```text
Không nên: https://app.example.com/account?sid=real-secret
```

SID/token trong URL có nguy cơ xuất hiện trong history, logs, analytics, bookmarks, referrers và screenshots. Dùng cookie với flags phù hợp hoặc Authorization header theo API contract.

### 12.4. Lookup không tự cấp quyền

Server tìm thấy `R1 -> u42` nhưng vẫn phải xác minh quyền đọc `/orders/42`, tenant/ownership, trạng thái account và authentication level. **Cookie=session lookup handle, không phải một chữ ký “được phép mọi thứ”.**

## 13. Access-token flow và refresh-token flow qua HTTP

Một SPA/native/BFF/client hợp lệ có thể lấy access token từ authorization server theo OAuth/OIDC flow rồi gửi đến resource server. **Không tự thực hiện OAuth grant bằng một POST tùy tiện không có state/PKCE/redirect URI constraints.**

Ví dụ access request:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer access-token-for-orders-api
Accept: application/json

```

API trả dữ liệu nếu token hợp lệ và đủ quyền:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orders":[{"id":"O-101"}]}
```

### 13.1. Refresh token chỉ gửi tới token endpoint phù hợp

Một token endpoint có thể nhận request kiểu form (cú pháp khái quát OAuth 2.0, không thay các yêu cầu client authentication/PKCE/token binding thực tế):

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=synthetic-refresh-secret
```

Ở production, token endpoint phải dùng HTTPS, xác thực client/binding khi thích hợp, bảo vệ refresh token và rate limit. Ví dụ chỉ dùng **credential giả không có quyền**; không in refresh token thật vào terminal/log.

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"access_token":"synthetic-access-token","token_type":"Bearer","expires_in":900}
```

Nếu chính sách dùng refresh-token rotation, response có thể trả thêm refresh token mới và server thu hồi token cũ. Không giả định mọi provider đều trả refresh token ở mọi lần refresh; phải theo token endpoint contract và security BCP.

### 13.2. Không gửi refresh token tới business API

Sai:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer synthetic-refresh-secret

```

Refresh credential dành cho **authorization server/token endpoint**, không phải access token có audience `api.example.com`. Resource server phải từ chối token sai type/audience.

### 13.3. Bearer và sender-constrained tokens

`Authorization: Bearer` mô tả người sở hữu giá trị token hợp lệ có thể trình token theo scheme. Một số triển khai dùng **sender-constrained tokens** như DPoP/mTLS theo profiles khác, yêu cầu thêm proof/key binding. **Đừng áp quy tắc Bearer mù quáng cho mọi loại OAuth token**, cũng không coi mọi access token đều JWT.

## 14. Logout và revocation khác nhau theo mô hình credential

**Logout không chỉ là xóa UI state.** Cần định nghĩa chính xác credential nào sẽ hết hiệu lực, tại server nào và trong bao lâu.

### 14.1. Opaque SID với server-side store

Một logout HTTP phù hợp:

```http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=R1
Origin: https://app.example.com
Content-Length: 0

```

Backend revoke/remove R1 record rồi trả:

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

- **Revoke backend** khiến R1 không còn được chấp nhận, kể cả nếu bị copy sang client khác.
- **Set-Cookie Max-Age=0** khiến browser bỏ cookie đúng scope, tránh gửi R1 chết.
- `204` **không có response body**.
- Với browser form, một server có thể chọn `303 See Other` về trang login thay vì 204, theo contract.

### 14.2. Signed access JWT không có revocation lookup

Nếu API chỉ xác minh signature và `exp`, một JWT đã được cấp trước logout **có thể vẫn hợp lệ tới expiry** nếu không có cơ chế denylist/token version/account check. Xóa cookie/local storage **không làm vô hiệu một bản token bị lộ**.

Biện pháp tùy threat model:

- Access token sống ngắn.
- Revoke/rotate refresh tokens để ngăn xin access tokens mới.
- Revocation list hoặc token generation/not-before per account.
- Token introspection/centralized validation cho trường hợp cần thu hồi tức thì.
- Key rotation cho sự cố nghiêm trọng theo scope, cân nhắc ảnh hưởng hàng loạt.

### 14.3. Revoke refresh token không nhất thiết revoke access token đang sống

Nếu refresh credential bị revoke nhưng access token có `exp` còn 5 phút và API chỉ xác minh JWT offline, token access ấy vẫn có thể dùng trong 5 phút. Đây là **revocation lag** phải được thiết kế/được chấp nhận theo rủi ro; không tuyên bố “logout đã thu hồi mọi token tức thì” nếu hệ thống chưa có kiểm tra như vậy.

### 14.4. Logout của app khác logout Identity Provider

Trong SSO/OIDC, app có thể revoke local session nhưng IdP vẫn có cookie đăng nhập. User quay lại có thể được xác thực lại nhanh qua IdP. **Application logout**, **IdP logout**, **federated logout** và **OAuth token revocation** là những flow liên quan nhưng không đồng nhất.

### 14.5. Không dùng GET để thực hiện logout

GET cần **safe semantics** theo HTTP. Nếu `GET /logout` revoke session, một crawler, preview link hoặc request được khởi tạo từ ngoài có thể tạo logout ngoài ý muốn. Dùng POST hoặc method unsafe phù hợp, CSRF/Origin controls và chính sách gọi lặp lại.

## 15. Multi-device, account changes và session/token revoke-all

Một user có thể có:

```text
u42
  Browser laptop: session R1 (valid)
  Browser mobile: session R2 (valid)
  Native app: refresh token family F3 (valid)
  Access token T4 (expires in 8 minutes)
  Old device: session R0 (revoked)
```

Xóa cookie trên laptop **không thể từ response đó tự xóa cookie ở điện thoại hoặc credential trong native app**.

### 15.1. “Logout current device”

Revoke đúng R1 và credential family nếu policy yêu cầu. R2/F3 có thể tiếp tục, nếu đây là contract. Backend nên biết session/device context nào đang được revoke.

### 15.2. “Logout everywhere”

Có thể cần:

1. Revoke tất cả session records thuộc user.
2. Revoke refresh-token families/remember-me credentials.
3. Thay session generation hoặc user not-before timestamp.
4. Tác động tới access tokens còn sống theo khả năng revocation/introspection.
5. Làm rõ những third-party integrations/IdP sessions có nằm trong phạm vi revoke-all không.

### 15.3. Đổi mật khẩu và hủy quyền

HTTP không tự revoke SID/token khi user đổi password hoặc bị gỡ quyền. App phải có security event handling và validators phù hợp. Nếu JWT chứa role cũ, resource server cần mechanism xử lý stale permissions cho tài nguyên nhạy cảm.

### 15.4. Refresh token rotation và reuse detection

Theo profile, một refresh token cũ đã dùng có thể bị đánh dấu invalid. Nếu token đó được trình lại, authorization server có thể coi là dấu hiệu compromise, revoke token family và yêu cầu login lại. Cần xử lý race giữa hai refresh requests hợp lệ, retry và offline clients; không chỉ “nếu dùng hai lần thì khóa tất cả” mà thiếu policy.

## 16. XSS và CSRF: cách lưu credential thay đổi attack surface

| Cách lưu/gửi | Rủi ro đáng chú ý | Biện pháp bổ sung |
|---|---|---|
| SID trong **HttpOnly Secure cookie** | Browser tự đính kèm credential; CSRF/session riding khi XSS | SameSite, CSRF token, Origin, XSS defense, authz |
| JWT access token trong **HttpOnly cookie** | Tương tự cookie SID về ambient credentials; token may be copied at server/logs | Token validation, CSRF, CSP/XSS protection |
| Access token trong **JS memory** | XSS có thể truy cập runtime và yêu cầu APIs | XSS defense, ngắn hạn, CSP, BFF khi phù hợp |
| Access token trong **localStorage** | Script XSS đọc/persist token dễ hơn; storage tồn tại | Hạn chế dùng cho high-value credentials, ưu tiên kiến trúc khác theo threat model |
| Authorization header do **server-side BFF** phát | Browser không nắm downstream token, nhưng BFF vẫn bị CSRF/XSS session riding | HttpOnly SID, CSRF/Origin, backend authorization |
| Token trong URL | Có thể lộ ở logs/history/referrers | Tránh làm mặc định; dùng response mode/headers phù hợp |

### 16.1. HttpOnly giúp gì?

`HttpOnly` ngăn mã trang đọc cookie đó qua `document.cookie` và cookie APIs thông thường. Nhưng một script XSS **vẫn có thể phát `fetch("/api/transfer")`**, browser đính kèm cookie hợp lệ, và script đọc responses cùng origin. **HttpOnly giảm một đường rò credential, không sửa XSS.**

### 16.2. Secure giúp gì?

`Secure` hạn chế browser gửi cookie trên kênh không được coi an toàn; kết hợp HTTPS/TLS và xác minh certificate. Nó **không mã hóa cookie trong browser jar** và không giấu credential khỏi reverse proxy/TLS endpoint được cấp quyền.

### 16.3. SameSite giúp gì?

`SameSite=Lax/Strict` có thể giảm một số cross-site requests, nhưng:

- Lax có ngoại lệ một số **top-level cross-site safe navigations**.
- Sibling subdomain khác origin nhưng **same-site** vẫn có thể gây request.
- Một số flow cần `None; Secure`, chịu third-party blocking.
- SameSite không áp dụng trực tiếp cho Bearer token tự do được JS đặt trong header.
- CORS không tự ngăn mọi CSRF requests.

### 16.4. Không chỉ nhìn “có cookie hay không” để quyết định CSRF

Một native app có thể tự quản lý cookies; một browser script có thể cố gây form request đến endpoint dùng cookie. Phòng CSRF theo **hành vi tự gửi credentials và mức tin cậy nguồn khởi tạo**, không theo tên framework.

## 17. Same-site khác same-origin: SPA và API sibling

Giả sử:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

Hai URL thường **same-site** theo schemeful site `https://example.com` nhưng **cross-origin** vì host khác. CORS là chính sách đọc response cross-origin cho browser script; SameSite là một phần policy chọn cookies; cả hai độc lập với server-side authentication.

### 17.1. API phát host-only session cookie

Response từ API:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

Cookie này thuộc **api.example.com**, không phải app.example.com, nếu response do API host phát và browser chấp nhận nó.

Browser SPA gọi:

```javascript
const response = await fetch("https://api.example.com/me", {
  credentials: "include",
  headers: { Accept: "application/json" }
});
```

`credentials: "include"` cho browser xem xét credentials cross-origin, nhưng **không vượt Domain/Path, Secure, SameSite, expiry, partition hoặc third-party blocking**.

### 17.2. CORS không phải session validator

`Access-Control-Allow-Origin: https://app.example.com` và `Access-Control-Allow-Credentials: true` cho phép script đọc credentialed response khi các điều kiện CORS khác thỏa. Nó không chứng minh SID tồn tại, token hợp lệ hoặc user đủ quyền. **Backend vẫn phải validate credential và authorize mỗi request**.

### 17.3. Token trong Authorization có thể gây preflight

Một cross-origin browser request mang `Authorization` header thường cần CORS preflight với `Access-Control-Request-Headers: authorization`. Một `OPTIONS` preflight thành công không chứng minh Bearer token đã được resource server chấp nhận; actual request vẫn cần authn/authz.

### 17.4. Không hạ toàn bộ cookie xuống SameSite=None vì một CORS error

Nếu cookie host-only nằm ở app nhưng target là api, `SameSite=None` **không làm cookie tự chuyển host**. Nếu Fetch mặc định `credentials: "same-origin"`, đổi cookie attribute cũng không tự buộc browser gửi nó cross-origin. Phải xác định đúng lớp gây lỗi.

## 18. OAuth 2.0, OpenID Connect và local application session

Ba lớp thường cùng xuất hiện:

1. **OIDC/OAuth flow** tại identity/authorization provider: xác minh user và cấp authorization code/tokens theo protocol.
2. **Application session** sau callback: app có thể tạo local SID trong HttpOnly cookie.
3. **API access token**: BFF hoặc client dùng access token đúng audience/scope để gọi resource server.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web App/BFF
    participant I as Identity Provider
    participant A as API
    B->>W: GET /account (chưa có app session)
    W-->>B: Redirect tới IdP với state + PKCE theo flow
    B->>I: Authorization request/login
    I-->>B: Redirect tới callback code + state
    B->>W: GET /callback?code=...&state=...
    W->>I: Back-channel code exchange
    I-->>W: Validated tokens
    W->>W: Verify state, issuer, ID token if used
    W-->>B: Set-Cookie app SID=R1; HttpOnly; Secure
    B->>W: GET /api/orders + app SID
    W->>A: GET /orders + API access token
    A-->>W: Orders for authorized caller
    W-->>B: Filtered JSON response
```

Sơ đồ là **mô hình khái quát**; OIDC/OAuth flow có nhiều yêu cầu về redirect URI, client type, code/PKCE, token binding và validation. Không triển khai authorization code flow chỉ bằng cách copy sơ đồ mà bỏ tiêu chuẩn/security BCP.

### 18.1. IdP cookie và app session cookie không giống nhau

IdP ở `auth.example.com` có thể có host-only cookie riêng. App ở `app.example.com` tạo cookie/session riêng; IdP cookie không tự trở thành app SID chỉ vì hai host cùng site. SSO là **protocol trao đổi/kiểm chứng identity**, không phải mặc định chia một cookie giữa mọi subdomains.

### 18.2. Token dùng đúng audience

Access token cấp cho `api.example.com` không nên được app tự sử dụng để gọi `billing.example.net` nếu token không cấp audience/scope phù hợp. ID token cấp cho OIDC client **không được dùng thay access token** ở resource server.

### 18.3. Callback và SameSite

`SameSite=Lax` có thể gửi cookie cần thiết trong một số **cross-site top-level GET callback**, nhưng callback dạng **cross-site form_post** có thể thiếu explicit Lax cookie. Cần xem đúng response mode/correlation policy; không chuyển mọi session cookie sang `None` mà không đánh giá CSRF/third-party policy.

## 19. BFF (Backend for Frontend) kết hợp session và token

Một BFF ở cùng origin frontend có thể giữ **application session** bằng HttpOnly cookie rồi quản lý access/refresh tokens **ở backend**, không trao token cho browser JavaScript.

```mermaid
flowchart LR
    B["Browser: HttpOnly SID cookie"] -->|"HTTPS same-origin requests"| F["BFF"]
    F -->|"SID lookup"| S["Server-side session store"]
    F -->|"Authorization: Bearer access token"| A["Resource API"]
    A -->|"Authorized representation"| F
    F -->|"Filtered response"| B
```

### 19.1. Lợi ích

- Hạn chế việc browser JS nắm downstream tokens.
- CORS ở đường browser→BFF có thể đơn giản hơn nhờ same-origin.
- Refresh token/rotation được thực hiện server-side theo contract.
- Có thể dùng session revocation nhanh và central policy.

### 19.2. Giới hạn

- XSS vẫn có thể **gọi BFF APIs bằng cookie tự đính kèm**.
- CSRF vẫn cần defense cho các unsafe operations.
- BFF phải thực thi authorization, không chỉ forward mọi request của user.
- Token/session store có thể là mục tiêu tấn công tập trung; cần encrypt/access control/log redaction.
- BFF không tự làm thanh toán POST idempotent và không thay cache policy.

### 19.3. Chọn BFF hay direct SPA tokens?

Đây là quyết định về **trust boundary, UX, cross-origin constraints, threat model và vận hành**, không phải “JWT luôn tốt cho SPA” hoặc “cookie luôn an toàn nhất”. Nếu SPA nắm token trực tiếp, phải thiết kế lưu token/refresh/rotation và chống XSS phù hợp; nếu dùng BFF, phải đầu tư server state/availability, CSRF và authz.

## 20. So sánh lựa chọn kiến trúc theo mục tiêu

| Mô hình | Đặc điểm | Ưu điểm | Đánh đổi chính |
|---|---|---|---|
| **Web app + opaque SID HttpOnly cookie** | Session store lookup trên request | Thu hồi nhanh, nhỏ gọn, đơn giản ở browser | Store availability/scale, CSRF/XSS session riding |
| **SPA + BFF session cookie; BFF giữ tokens** | Browser thấy session, BFF gọi API | Không giao API tokens cho JS | BFF state/operations, CSRF/authz |
| **Native/mobile + OAuth access token** | Authorization header; OS secure storage | Phù hợp clients không có browser cookie jar | Token rotation/storage/revocation và API authz |
| **API + opaque access token introspection** | Resource server hỏi token service | Centralized revoke/metadata | Lookup latency/service dependency |
| **API + signed JWT access token** | Local signature/claims validation | Giảm lookup cho một số request | Revocation lag, key management, token size/claim staleness |
| **JWT trong HttpOnly cookie** | Browser auto-send JWT | JS không đọc trực tiếp, ít cần custom header | CSRF risk như cookie, expiry/revoke vẫn cần |
| **Machine-to-machine credentials** | OAuth client credentials/mTLS theo contract | Không gắn browser user session | Client auth, secret/key rotation, service authorization |

**Không chọn chỉ theo công nghệ đang “phổ biến”.** Cần trả lời ai là client, ai phát credential, ai xác minh, có cần revoke ngay không, dữ liệu nhạy cảm tới đâu và backend có state store/identity service đáng tin không.


## 21. HTTP status code khi cookie, session hoặc token không hợp lệ

**Không đánh đồng “không gửi cookie” với “access token hết hạn” hoặc “người dùng không có quyền”.** Cần xem request thực tế, loại credential và nơi xác minh.

| Kết quả | Diễn giải thường gặp | Điều cần kiểm tra |
|---|---|---|
| **`200 OK`** | Request thành công theo hợp đồng | Đã authorize resource, representation đúng user chưa? |
| **`204 No Content`** | Operation thành công, không có response body | Login/logout state thực sự được cập nhật chưa? |
| **`302`/`303`** | Redirect, có thể dùng trong browser login/PRG | `Location`, method sau redirect, Set-Cookie |
| **`400 Bad Request`** | Sai cú pháp/contract, token/cookie malformed theo API | Header/body parsing và lỗi client |
| **`401 Unauthorized`** | Chưa có credentials hợp lệ cho protected resource | Scheme/challenge, cookie/token presence, expiry/revoke |
| **`403 Forbidden`** | Caller không được phép với resource/operation | Scope, tenant, ownership, role, policy |
| **`404 Not Found`** | Resource không có hoặc được ẩn theo policy | Không suy user đã/đang login chỉ từ status |
| **`429 Too Many Requests`** | Login/token/refresh bị rate limited | `Retry-After` nếu có, không retry dồn dập |
| **`431 Request Header Fields Too Large`** | Cookie/Authorization headers vượt giới hạn | Cookie count/size, JWT size/proxy limits |
| **`500 Internal Server Error`** | Lỗi backend | Không tự suy credential sai |
| **`502 Bad Gateway`** | Gateway nhận upstream response không hợp lệ | Routing/proxy/upstream |
| **`503 Service Unavailable`** | Service hoặc session store tạm unavailable | Fail-closed, retry policy |
| **`504 Gateway Timeout`** | Gateway không nhận upstream response kịp | Operation có thể đã commit |

### 21.1. 401 trong Bearer API nên có WWW-Authenticate

Ví dụ phù hợp với API **thực sự hỗ trợ Bearer**:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Invalid access token","status":401}
```

Theo HTTP semantics, response `401` cần có **`WWW-Authenticate` với challenge thích hợp**. Đối với hệ thống chỉ dùng cookie-session tùy biến, nhiều ứng dụng web chuyển hướng tới `/login` cho trang HTML; nếu API muốn dùng `401`, phải thiết kế authentication challenge/hợp đồng nhất quán. **Không quảng bá Bearer challenge nếu endpoint thực tế không hỗ trợ Bearer.**

### 21.2. 403 với Bearer token thiếu scope

Một API có thể trả:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Insufficient scope","status":403}
```

`scope=orders:write` là gợi ý quyền API cần, nhưng resource server vẫn phải xét **resource ownership, tenant và policy**, không chỉ một chuỗi scope.

### 21.3. Token hết hạn khác thiếu quyền

Token `exp` đã qua hoặc SID đã revoke thường thuộc **authentication failure**; token hợp lệ nhưng thiếu `orders:write` hoặc user không sở hữu đơn thuộc **authorization failure**. Cách trả status cụ thể còn theo protocol/API contract, nhưng không được “sửa” `403` bằng cách bỏ kiểm tra quyền.

### 21.4. Không retry vô hạn khi gặp 401

Một frontend có thể thử refresh access token khi nó hết hạn theo protocol. Nếu refresh thất bại, cần dừng vòng lặp, xóa auth UI state và yêu cầu user đăng nhập lại theo policy. **Không xoay giữa refresh và retry vô hạn**, gây tải và có thể che một tài khoản đã bị khóa.

## 22. Redirect, login, SSO và credential leakage

Server có thể dùng **303 See Other** sau POST login:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Browser xử lý `Set-Cookie` ở response 3xx theo policy rồi tạo GET tới `/account`, chọn cookies theo URL đích/context.

### 22.1. Redirect status và method

| Status | Điều cần nhớ |
|---|---|
| `301 Moved Permanently` | Redirect lâu dài, có hành vi tương thích lịch sử đối với POST |
| `302 Found` | Redirect tạm, một số clients chuyển POST thành GET |
| `303 See Other` | Thường dùng cho **Post/Redirect/Get** |
| `307 Temporary Redirect` | Giữ method và body khi follow |
| `308 Permanent Redirect` | Giữ method và body, lâu dài |

Một client tự động follow **307/308** sau POST login có password tới host không tin cậy hoặc HTTP downgrade có thể làm lộ body. `Secure` cookie không bảo vệ password đang ở **request body**. Giới hạn redirect hosts và TLS; không tự bật follow redirects cho credentialed requests thiếu kiểm soát.

### 22.2. Cookie không tự truyền từ IdP sang app

Cookie host-only của `auth.example.com` không tự gửi tới `app.example.com`. Trong OIDC, redirect mang authorization code/state theo flow, app xử lý và tạo **local session cookie riêng** nếu cần. Đừng chia chung SID bằng `Domain=example.com` mà không có threat model và session manager phù hợp.

### 22.3. Access token không đưa vào URL bằng mặc định

Một OAuth/OIDC flow hiện đại thường dùng authorization code + PKCE cho browser-based/public clients theo security guidance. Tránh thiết kế khiến access token dài hạn xuất hiện trong query/history/log/referrer. Authorization response và back-channel token exchange cần được xử lý theo protocol, không tự sáng tạo redirect chứa bearer secret.

### 22.4. Token không được tự forward sang host mới

Một HTTP client nên kiểm soát liệu `Authorization` header có được giữ khi follow redirect cross-origin hay không; không sao chép credentials sang `Location` của origin không tin cậy. Các browser/libraries có quy tắc khác nhau; kiểm tra behavior và **đặt redirect policy rõ ràng**.

## 23. Cache với Cookie và Authorization: đừng trộn các cơ chế

Một user đã xác thực có thể nhận dữ liệu cá nhân:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=R1
Accept: application/json

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Student"}
```

**Cookie hoặc token tồn tại không tự làm mọi response “không cache được”.** HTTP caching có quy tắc riêng; CDN có thể gây rò dữ liệu nếu cache key và policy sai.

### 23.1. Cache-Control và cookie expiry khác nhau

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Set-Cookie: locale=vi; Path=/; Max-Age=2592000

```

`Cache-Control: max-age=60` quyết định freshness của HTTP response; cookie `Max-Age=2592000` yêu cầu browser lưu cookie khoảng 30 ngày. Session store TTL hoặc JWT `exp` lại là đồng hồ khác.

### 23.2. Authorization header có quy tắc shared-cache riêng

Theo RFC 9111, shared cache **không được tái sử dụng** cached response của request có `Authorization` cho các request khác, trừ khi response có directives cho phép theo chuẩn. Nhưng không nên suy mọi triển khai CDN đều cấu hình đúng. Với dữ liệu cá nhân nhạy cảm, có thể cần `private`/`no-store`, cache key đúng và backend authz.

### 23.3. Vary và cookie personalization

`Vary: Cookie` có thể khiến mỗi giá trị SID tạo một cache variant, gây fragmentation. Với tài liệu công khai đa ngôn ngữ, cân nhắc URL `/vi/help` hoặc cache key theo locale thay vì toàn Cookie header; không cache profile riêng như public content chỉ vì URL giống nhau.

### 23.4. Sau logout, trang cũ vẫn có thể xuất hiện khi Back

Browser history, in-memory UI hoặc back-forward cache có thể hiển thị trang trước logout, không chứng minh server vẫn chấp nhận SID/token. Cần xóa sensitive UI state, revalidate khi thích hợp, nhưng **server luôn là nơi thực thi authn/authz cho request mới**.

## 24. Content negotiation và cookie preference không là identity

Một ứng dụng có thể chọn tiếng Việt từ preference cookie:

```http
GET /help HTTP/1.1
Host: app.example.com
Accept: text/html
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi; __Host-sid=R1

```

Server theo contract có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Hướng dẫn tiếng Việt</body></html>
```

**`locale` là preference; SID là credential**. Server có thể ưu tiên cookie locale trước `Accept-Language` theo hợp đồng, nhưng đó là logic app, không phải HTTP bắt buộc. Không dùng `locale=admin`, `role=owner` hay dữ liệu cookie do client chọn làm bằng chứng quyền.

### 24.1. Token scopes không phải content-negotiation headers

`scope=orders:read` trong token là một thông tin cấp quyền cần xác minh theo issuer/resource server contract; `Accept: application/json` thể hiện dạng representation client muốn. Một response có Content-Type phù hợp **không chứng minh** token/scope hợp lệ.

## 25. HTTP/1.1, HTTP/2 và HTTP/3 không quyết định auth architecture

| Phiên bản | Cách truyền | Credential vẫn là |
|---|---|---|
| **HTTP/1.1** | Start line, headers/body qua TCP | `Cookie` hoặc `Authorization` theo request |
| **HTTP/2** | Pseudo-headers, frames, multiplexed streams | HTTP field semantics tương ứng, vẫn xác minh credential |
| **HTTP/3** | HTTP trên QUIC streams | Không biến QUIC connection ID thành login session |
| **HTTPS/TLS** | Bảo vệ kênh và xác thực endpoint phù hợp | Không tự cấp quyền resource |

Diễn giải request HTTP/2:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /orders
authorization = Bearer T1
accept = application/json
```

Không vì có connection TLS được giữ lâu mà xem user đã login ở request kế tiếp nếu thiếu credential hợp lệ. Một cookie jar có thể được dùng qua nhiều TCP/QUIC connections; một token có thể hết hạn giữa các requests cùng connection.

### 25.1. HTTP/2 và Cookie field representation

Một client có thể biểu diễn Cookie qua nhiều header fields để nén hiệu quả khi dùng HTTP/2; gateway cần tái tạo theo semantics hợp lệ khi chuyển giao thức. **Điều này không cho phép gộp response Set-Cookie fields bằng dấu phẩy.**

### 25.2. Token size và giới hạn proxy

Access JWT dài hoặc quá nhiều cookies có thể vượt giới hạn header size, gây `431`, `400` hoặc gateway-specific errors. Giữ claims tối thiểu, tránh đưa raw tokens vào URL/logs và cấu hình proxy theo nhu cầu thực tế, không giải quyết chỉ bằng tăng limits vô hạn.

## 26. Transport failures, timeout và retry không là token errors

Một client có thể gặp:

- DNS resolution failure.
- TCP reset hoặc socket timeout.
- TLS certificate/hostname validation failure.
- HTTP/2 stream reset hoặc HTTP/3/QUIC transport error.
- Gateway `502/503/504`.
- CORS response bị browser chặn.
- Valid HTTP `401/403`.

**Chỉ những trường hợp có HTTP response mới có status code để đọc.** DNS/TLS/QUIC failure trước response không được gán “401/500” tùy ý.

### 26.1. POST có thể đã commit dù client không nhận response

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: POST /orders + Cookie SID hoặc Bearer token
    A->>D: Commit order O-101
    D-->>A: Thành công
    A--xC: Response mất / gateway timeout
    C->>A: Retry POST với cùng credential
    A->>D: Có thể tạo O-102 nếu thiếu idempotency
```

Credential xác định caller, **không phải operation ID hoặc idempotency key**. Dù client gửi cùng SID hay cùng JWT, server có thể xử lý **hai POST riêng biệt**. Dùng `Idempotency-Key` theo API contract, unique constraints, operation lookup và đối soát trước retry.

### 26.2. 401 sau refresh không được auto-retry tất cả unsafe requests

Nếu access token hết hạn và client lấy token mới, một GET safe có thể thử lại theo chính sách. Với POST có side effects, một số lỗi đọc response/timeout có thể xảy ra **sau khi server đã commit**. Không biến “refresh token” thành lý do replay POST vô hạn.

### 26.3. CORS error không phải authentication error chắc chắn

Browser có thể phát request và server đã xử lý, nhưng frontend không được đọc response vì ACAO/ACAC hoặc policy. Debug **Network actual request và Cookie/Authorization thực tế**, không mặc định đổi SameSite hoặc refresh token để sửa CORS.

## 27. Java Jakarta Servlet: session cookie được container quản lý

`HttpSession` của Jakarta Servlet cung cấp abstraction server-side session, thường gắn với một container-managed cookie như `JSESSIONID`. Ví dụ helper dưới đây **chỉ được gọi sau khi identity đã được authentication service xác minh**; không phải login handler hoàn chỉnh:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

public final class CookieSessionExample {
    private CookieSessionExample() {}

    public static void onVerifiedLogin(
            HttpServletRequest request,
            HttpServletResponse response,
            String verifiedUserId) {

        HttpSession previous = request.getSession(false);
        if (previous != null) {
            previous.invalidate(); // Không giữ pre-auth SID.
        }

        HttpSession session = request.getSession(true);
        session.setAttribute("userId", verifiedUserId);
        session.setAttribute(
                "absoluteDeadlineMillis",
                System.currentTimeMillis() + 12L * 60 * 60 * 1000);
        session.setMaxInactiveInterval(1800); // 30 phút, đơn vị giây.

        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }

    public static void protectedGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession(false);
        if (session == null
                || !(session.getAttribute("userId") instanceof String)) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        Long absoluteDeadline =
                (Long) session.getAttribute("absoluteDeadlineMillis");

        if (absoluteDeadline == null
                || System.currentTimeMillis() >= absoluteDeadline) {
            session.invalidate();
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        // Tiếp tục kiểm tra quyền trên resource/tenant trước khi trả data.
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write("Authenticated session exists");
    }

    public static void onLogout(
            HttpServletRequest request,
            HttpServletResponse response) {

        // Thực hiện CSRF/Origin checks phù hợp trước khi vào hàm.
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }

        // Container-specific cookie clearing cần name/path/domain đúng.
        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
```

### 27.1. Vì sao đây là session, không phải JWT?

Session attributes được server/container giữ và backend tra `HttpSession` từ request. Browser có thể giữ cookie `JSESSIONID`, nhưng nó **không chứa JSON claims tự mang** để API verify signature offline. Nếu framework dùng distributed session store, node khác có thể tra cùng session theo cấu hình.

### 27.2. getSession(false) tránh tạo phiên ở protected GET

`request.getSession(false)` trả `null` nếu chưa có phiên, không tạo record chỉ để kiểm tra login. `getSession(true)` tạo phiên mới khi cần — sau authentication success trong ví dụ.

### 27.3. Vòng đời khi login/timeout/logout

- `previous.invalidate()` tránh nâng anonymous SID cũ thành phiên authenticated.
- `setMaxInactiveInterval(1800)` là **1.800 giây** idle timeout.
- Absolute deadline được lưu riêng và kiểm tra thủ công.
- `invalidate()` vô hiệu hóa session tại container/store; **không giả định mọi container cũng tự xóa cookie browser ngay**.
- Việc xóa `JSESSIONID` phải tôn trọng name/Path/Domain do container thật đang sử dụng.
- Thao tác logout cần CSRF/Origin control và kiểm tra quyền nếu liên quan quản trị sessions khác.
- Trong một HTTP `401` đúng chuẩn cần challenge `WWW-Authenticate` thích hợp; helper `sendError(401)` minh họa ứng dụng cookie-session chứ **không thay thiết kế authentication scheme/challenge**.

### 27.4. Cấu hình session cookie ở container

Phần cấu hình Servlet minh họa:

```xml
<session-config>
  <session-timeout>30</session-timeout>
  <cookie-config>
    <http-only>true</http-only>
    <secure>true</secure>
    <path>/</path>
  </cookie-config>
</session-config>
```

`session-timeout` trong XML này tính **phút**, còn Java `setMaxInactiveInterval` tính giây. `SameSite` và distributed store thường cấu hình theo container/framework cụ thể. Không tự tạo thêm cookie `JSESSIONID` trùng với session manager nếu không kiểm soát toàn bộ lifecycle.

## 28. Java API token validation: kiểm tra chứ không chỉ parse

Khi một ứng dụng Java nhận `Authorization: Bearer T1`, nó cần **token validator** phù hợp:

```java
// Pseudocode: không phải JWT validator đầy đủ.
String authorization = request.getHeader("Authorization");

if (authorization == null ||
        !authorization.startsWith("Bearer ")) {
    // 401 và WWW-Authenticate challenge hợp lệ.
    rejectUnauthenticated();
    return;
}

String token = authorization.substring("Bearer ".length());

// verifyToken phải do thư viện đáng tin cậy đảm nhiệm:
// - Chỉ alg/key/issuer được chấp nhận.
// - Verify signature hoặc introspection tùy token format.
// - Check exp, nbf, aud, scope và token type.
// - Check account/revocation policy.
// - Không tin dữ liệu token chưa được xác minh.
VerifiedPrincipal principal = verifyToken(token);
authorize(principal, requestedResource, requestedOperation);
```

Đây là **pseudocode không compile độc lập**, bởi `request`, `rejectUnauthenticated`, `verifyToken`, `authorize` và `VerifiedPrincipal` là thành phần ứng dụng giả định. Nó minh họa chỗ authn/authz nằm trong pipeline.

### 28.1. Không chỉ Base64-decode JWT

Một đoạn frontend/backend chỉ `Base64.getUrlDecoder()` payload rồi tin `sub`/`role` mà không verify signature/audience/expiry là **không an toàn**. Token parser khác token validator.

### 28.2. Không tự viết verifier cryptography production từ ví dụ

Dùng thư viện JWT/OAuth được cập nhật và cấu hình issuer/jwks/algorithms/audience đúng; bảo vệ key rotation và tránh chấp nhận ID token vào access-token endpoint. Phần viết bài này **không thay một vòng security review**.

## 29. Java 11+ HttpClient: so sánh CookieManager và Authorization

Đoạn code mô tả hai cách gửi credentials của **HTTP client**, không mô phỏng browser SameSite/CORS policies:

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CookieVersusBearerHttpClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        URI accountUri =
                URI.create("https://app.example.com/api/me");
        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient cookieClient = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        // Giả định lab đã login bằng cookieClient và jar có SID.
        HttpRequest cookieRequest = HttpRequest.newBuilder(accountUri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<Void> cookieResponse = cookieClient.send(
                cookieRequest, HttpResponse.BodyHandlers.discarding());
        System.out.println("Cookie flow status: " +
                cookieResponse.statusCode());

        String accessToken = System.getenv("DEMO_ACCESS_TOKEN");
        if (accessToken == null || accessToken.isBlank()) {
            System.out.println("Bỏ qua bearer flow: chưa có lab token.");
            return;
        }

        HttpClient tokenClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest bearerRequest = HttpRequest.newBuilder(
                        URI.create("https://api.example.com/me"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + accessToken)
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<Void> tokenResponse = tokenClient.send(
                bearerRequest, HttpResponse.BodyHandlers.discarding());
        System.out.println("Bearer flow status: " +
                tokenResponse.statusCode());

        // Không in Bearer token, Cookie hoặc Set-Cookie.
    }
}
```

### 29.1. Đọc đúng code

- `CookieManager` lưu cookies phía Java client, **không phải server session store**.
- Trong ví dụ, cookie jar **chưa có session** vì không thực hiện login; request đầu có thể nhận `401` đúng. Đây là minh họa API, không phải bài test yêu cầu status `200`.
- `Authorization: Bearer` dùng token từ biến môi trường lab, **không đưa secret vào source code**.
- Cả hai API URL là ví dụ, không cam kết tồn tại.
- `Redirect.NEVER` tránh tự chuyển credentialed request sang host khác.
- Java HttpClient không thực thi browser CORS/SameSite/default-Lax/iframe policies.
- `IOException` có thể xảy ra trước khi có HTTP response/status.
- Lưu token trong environment variables vẫn có threat model trên thiết bị/CI; dùng secret manager phù hợp trong production và không log token.

## 30. Câu hỏi chọn credential ở backend phải gắn với contract

Một API nên quy định chính xác:

1. Endpoint này chấp nhận **cookie session**, **Bearer token**, hay cả hai?
2. Nếu hỗ trợ cả hai, ưu tiên credential nào và xử lý xung đột ra sao?
3. Cookie được phát từ host nào, dùng Path/Domain/Secure/SameSite nào?
4. Token issuer/audience/type/scope/algorithm/key source nào được chấp nhận?
5. Credential expiry và revocation được kiểm tra ở đâu?
6. Hành động logout thu hồi **session**, **access token**, **refresh token** hay tất cả?
7. API có yêu cầu CSRF token với cookie-based clients không?
8. CORS origins/headers/credentials được cho phép nào?
9. Response với profile/PII dùng cache policy nào?
10. Có rate limiting, audit và token/session redaction không?

### 30.1. Không chấp nhận tùy tiện hai credential mâu thuẫn

Giả sử request chứa:

```http
GET /api/me HTTP/1.1
Host: api.example.com
Cookie: sid=session-of-u42
Authorization: Bearer access-token-of-u99

```

Server phải có **authentication selection policy rõ**. Nếu middleware xác thực cookie là u42 nhưng endpoint dùng Bearer claims u99 để quyết định tenant, có thể gây identity confusion. Không gộp quyền của hai identities khác nhau. Từ chối mâu thuẫn hoặc chọn duy nhất một scheme có kiểm soát theo endpoint.

### 30.2. Cookie-session và Bearer token có thể phục vụ hai audiences

Một web app có thể dùng cookie ở `app.example.com` và token ở `api.example.com`. Không vì token có `sub=u42` mà bỏ kiểm tra `aud`, scope/ownership hoặc cấp cookie ở mọi subdomain cho “tiện SSO”.


## 31. Thực hành cURL: cookie session và Bearer access token

Các host `app.example.com`/`api.example.com` và endpoints ở phần này chỉ **minh họa cú pháp**, không cam kết tồn tại. Chỉ dùng **lab được cấp quyền**, với SID/token tổng hợp không cấp quyền thật. Cookie jar, verbose logs và HAR có thể chứa credential, không đưa lên Git/ticket/chat.

### 31.1. Xem response Set-Cookie

```bash
curl -i 'https://app.example.com/login'
```

`-i` cho status/headers/body nếu có. Kiểm tra `Set-Cookie`, `Location` và `Cache-Control`. GET login **không bắt buộc** tạo một session/cookie.

### 31.2. Login giả định và lưu cookie jar

```bash
# Dữ liệu test không cấp quyền thật; chỉ dùng trong lab.
curl -i \
  --cookie-jar cookie-token-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thường dùng POST, `--cookie-jar` ghi các cookies cURL chấp nhận. **Password thật trên command line có thể lộ qua history/process list**; dùng cơ chế secret input phù hợp trong production.

### 31.3. Gửi lại cookie jar

```bash
curl -i \
  --cookie cookie-token-lab.txt \
  'https://app.example.com/api/me'
```

Server có thể trả `401` dù Cookie đã gửi nếu SID không có record, hết hạn hoặc đã revoke. Để jar nhận Set-Cookie refresh:

```bash
curl -i \
  --cookie cookie-token-lab.txt \
  --cookie-jar cookie-token-lab.txt \
  'https://app.example.com/api/me'
```

### 31.4. Gửi Bearer access token giả

```bash
# Synthetic token: không đại diện credential có quyền thật.
curl -i \
  -H 'Authorization: Bearer synthetic-lab-access-token' \
  -H 'Accept: application/json' \
  'https://api.example.com/me'
```

Token giả có thể bị từ chối `401`, đây là **kết quả hợp lý** trong lab; phép thử nhằm quan sát header, không giả định access token hợp lệ. Không paste token thật vào command-line logs hay gửi `curl -v` raw output lên ticket.

### 31.5. So sánh hai dạng request trên wire

| Thành phần | Cookie session | Bearer token |
|---|---|---|
| Request field | `Cookie: __Host-sid=R1` | `Authorization: Bearer T1` |
| Thao tác cấp ở browser | Server response `Set-Cookie` | Token client được nhận/giữ theo auth flow |
| HTTP client cURL | `--cookie` / `--cookie-jar` | `-H 'Authorization: Bearer ...'` |
| Validity server | SID lookup, TTL, revocation | Signature/introspection, type, aud, expiry, scope |
| Thu hồi | Revoke session record | Token/revocation policy; refresh/access khác nhau |

**Header có mặt không chứng minh identity hoặc quyền**. Server mới xác định credential có hợp lệ và caller được thao tác gì.

### 31.6. Logout với cookie

```bash
curl -i \
  --cookie cookie-token-lab.txt \
  --cookie-jar cookie-token-lab.txt \
  -X POST \
  'https://app.example.com/logout'
```

API thật có thể cần CSRF token, Origin hoặc body/headers cụ thể. `-X POST` không tự chứng minh logout thành công; app logout cũng không mặc nhiên revoke mọi OAuth/IdP token. Chỉ kiểm thử trong lab được phép.

### 31.7. cURL không mô phỏng cookie engine của browser

cURL không có đầy đủ top-level site/iframe, CORS, SameSite/default-Lax, third-party blocking, partitioned cookies và frontend Fetch credentials policies của browser. **cURL gửi cookie được không chứng minh browser iframe cũng gửi**. Trên Windows PowerShell 5.1, `curl` có thể là alias; dùng `curl.exe` cho cURL thật. Dấu `\` nối dòng ở ví dụ là cú pháp shell Unix.

## 32. Browser DevTools: tách client storage, credential gửi đi và server validation

Dùng **Network** và **Application/Storage → Cookies** (tên UI tùy browser/version).

1. Mở Network trước login, giữ log qua redirect nếu cần.
2. Chọn `POST /login`, đọc method/URL, status, response `Set-Cookie` và `Location`.
3. Trong Storage, xem cookie có được chấp nhận không; kiểm tra blocked reason và Domain/Path/Secure/HttpOnly/SameSite/expiry.
4. Chọn `GET /api/me`, xem **request Cookie** có tên SID được gửi không.
5. Nếu thiếu cookie, kiểm tra URL scope, HTTPS, SameSite, browser privacy policy và Fetch credentials mode.
6. Nếu Cookie có nhưng `401`, kiểm tra server session lookup, TTL, revoke và validator.
7. Nếu đã xác thực nhưng `403`, kiểm tra quyền trên resource/tenant/operation.
8. Với Bearer API, xem request **Authorization** được gửi đúng host không; không sao chép token value thật.
9. Nếu Bearer đã gửi nhưng `401`, kiểm tra token signature/introspection, issuer/audience/type/expiry/revocation.
10. Nếu CORS error, phân biệt preflight, actual request và response visibility.
11. Với redirects, kiểm tra từng hop, method, scheme, host và credentials có bị forward sai không.
12. Sau logout, kiểm tra cookie deletion **và** protected endpoint đã từ chối credential.
13. Khi nhiều tabs, kiểm tra rotation/revoke races hoặc response cũ đặt lại cookie.
14. Báo lỗi chỉ bằng metadata/correlation ID đã **redact**, không chụp SID, raw token hoặc password.

### 32.1. document.cookie không phải nguồn xác nhận session

```javascript
console.log(document.cookie);
// HttpOnly SID sẽ không xuất hiện theo browser cookie policy.
```

Browser vẫn có thể đính kèm SID vào HTTP request. `HttpOnly` hạn chế script đọc cookie, không chứng minh record có hiệu lực. Đồng thời:

```javascript
const response = await fetch("/api/me", {
  credentials: "same-origin"
});
console.log(response.headers.get("Set-Cookie")); // null trong browser
```

`Set-Cookie` là **forbidden response-header name** đối với frontend script, không chứng minh response không phát cookie. Dùng DevTools Network/Storage.

### 32.2. JSON token response khác Set-Cookie

Một OAuth token endpoint có thể trả `access_token` và `expires_in` trong JSON theo protocol. Nếu frontend JS nhận token thật, JS có khả năng đọc nó và phải bảo vệ theo threat model. Trong BFF flow, token exchange thường chạy **server-to-server**; browser chỉ nhận local session cookie và JSON đã lọc, không nên thấy downstream secrets.

## 33. Sáu tình huống end-to-end

### 33.1. Preference cookie không có nghĩa login

```http
GET /help HTTP/1.1
Host: app.example.com
Cookie: locale=vi

```

Server có thể trả `200` tiếng Việt, nhưng `locale=vi` không xác nhận user identity. Endpoint `/api/me` vẫn có thể yêu cầu login.

### 33.2. SID còn trên browser nhưng session record đã hết hạn

Browser vẫn gửi `Cookie: __Host-sid=R1`; backend không còn R1 vì idle/absolute timeout. Server từ chối. **Cookie lifetime và server-side session lifetime độc lập**.

### 33.3. JWT chữ ký hợp lệ nhưng sai audience

Resource server `billing.example.com` nhận token ký đúng nhưng `aud` chỉ dành cho `orders.example.com`. Server phải từ chối token dùng sai audience, dù `exp` còn; không chỉ verify signature rồi tin `sub`.

### 33.4. Access token hết hạn nhưng refresh token còn

API trả `401` cho access token hết hạn. Client có thể xin token mới từ token endpoint theo flow; nếu refresh token bị revoke/reuse detection, phải dừng và login lại. **Không dùng refresh token trực tiếp ở business API**.

### 33.5. App logout nhưng access JWT chưa được thu hồi

BFF revoke local SID và xóa browser cookie. Nếu API khác xác minh offline một access JWT không có revoke checks, JWT có thể còn được chấp nhận đến `exp`. Đây là khác biệt giữa **application logout** và **OAuth access-token revocation**.

### 33.6. SID và Bearer token trỏ tới hai users khác nhau

```http
GET /api/me HTTP/1.1
Host: api.example.com
Cookie: sid=session-of-u42
Authorization: Bearer token-of-u99

```

Backend không được **gộp quyền hai identities**. Chọn authentication scheme theo endpoint contract hoặc từ chối xung đột, thực thi resource authorization nhất quán.


## 34. Ma trận kiểm thử: cookie, session, token và phân quyền

Thực hành trên **lab được cấp quyền**, sử dụng credential tổng hợp, không dùng SID/token production trong ảnh/terminal/log. Mỗi test cần kiểm tra **request đến server hay chưa**, **credential có hợp lệ không**, **identity được nhận là ai**, và **quyền có cho operation không**.

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| T1 | Chỉ có `locale=vi` | Cookie preference không tạo authentication |
| T2 | Login hợp lệ tạo SID R1 | Server record persisted, Set-Cookie đúng scope |
| T3 | SID tự đoán hoặc không có trong store | Backend từ chối |
| T4 | Login từ anonymous SID A | SID được rotate/regenerate để chống fixation |
| T5 | Cookie SID còn nhưng record hết TTL | Backend từ chối |
| T6 | Cookie SID còn nhưng record bị revoke | Backend từ chối |
| T7 | Browser xóa SID cookie nhưng store còn | Request thường không có SID |
| T8 | Logout chỉ xóa cookie, client khác giữ R1 | Phát hiện nguy cơ nếu backend chưa revoke |
| T9 | Opaque access token active đúng audience/scope | API vẫn kiểm resource ownership |
| T10 | Access token hết `exp` | API từ chối |
| T11 | JWT sai signature | API từ chối |
| T12 | JWT đúng signature nhưng sai `aud` | API từ chối |
| T13 | ID token dùng như Bearer ở API | API từ chối sai token type/audience |
| T14 | Refresh token dùng ở business API | API từ chối |
| T15 | Access token valid nhưng thiếu scope | `403` hoặc policy tương ứng |
| T16 | Access JWT còn hạn sau local app logout | Đánh giá revocation lag theo thiết kế |
| T17 | Refresh-token family reuse | Auth server áp dụng reuse-detection policy |
| T18 | SPA cross-origin nhưng same-site gọi API có cookie | Credentials mode, cookie host, CORS đúng |
| T19 | Cross-site iframe với `SameSite=Lax` | Cookie thường không đi theo iframe navigation |
| T20 | XSS không đọc được SID HttpOnly | Flag hoạt động, nhưng XSS vẫn có thể gửi request |
| T21 | CORS error sau POST | Không mặc định server chưa xử lý |
| T22 | Request mang SID và Bearer khác identity | Không gộp quyền trái authentication policy |
| T23 | Cache CDN trả response có user data | Không rò rỉ qua shared cache |
| T24 | Token/JWT và Cookie headers quá lớn | Kiểm tra `431` và proxy limits |
| T25 | POST giao dịch bị `504` | Đối soát/idempotency trước retry |
| T26 | Logout app nhưng IdP SSO session còn | Phân biệt local vs federated logout |
| T27 | Password reset nhưng access tokens còn hạn | Validator/revocation policy phải đúng |
| T28 | Session store bị outage | Fail closed, không chấp nhận mọi SID |
| T29 | Browser JS không thấy `Set-Cookie` | Forbidden response-header behavior |
| T30 | Reverse proxy log nguyên SID/Bearer | Phải redact và bảo vệ telemetry |

### 34.1. Bốn request so sánh cho một protected endpoint

Với API có contract rõ, kiểm thử: **(1)** không credential, **(2)** cookie SID hợp lệ, **(3)** Bearer access token hợp lệ đúng audience, **(4)** cả hai credential thuộc hai users khác nhau. API chỉ hỗ trợ một scheme **không buộc** phải chấp nhận scheme còn lại. Đánh giá riêng authn, authz và response.

### 34.2. `200` không luôn chứng minh xác thực

`GET /help` công khai có thể trả `200` khi không có credential; `GET /api/me` bảo vệ có thể trả `401` dù browser gửi một SID không hợp lệ. Luôn đọc contract và server validation, không suy chỉ từ status.

## 35. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| `document.cookie` không chứa SID | Cookie có HttpOnly | Đúng có thể, xem Network Cookie |
| `response.headers.get("Set-Cookie")` là null | Browser lọc Set-Cookie | DevTools Network/Storage |
| Login 200 nhưng request sau thiếu SID | Cookie bị chặn, sai scope, expiry/policy | Blocked reason và request URL |
| Có SID nhưng 401 | Session record mất/expired/revoked | Store, TTL, routing, validator |
| Có identity nhưng 403 | Thiếu quyền resource | Ownership, scope, tenant, role |
| Cookie còn 7 ngày nhưng session hết 30 phút | Server idle timeout riêng | Không bỏ backend expiry |
| Logout UI xong token vẫn dùng được | Chưa revoke server token/record | Revocation policy, token TTL |
| JWT parse được nhưng API 401 | Signature/audience/issuer/type/exp sai | Dùng validator đáng tin |
| JWT còn hạn nhưng role vừa bị gỡ vẫn hoạt động | Stale claims/cache | Authorization source, version/revocation |
| ID token được API nhận như access token | Token type confusion | Kiểm aud/token profile |
| Refresh token bị gửi tới business API | Sai endpoint/token purpose | Token endpoint và resource validator |
| Access-token refresh loop vô hạn | Refresh failure/reuse/revoke | Dừng retry và login lại |
| Bearer token lưu localStorage bị lấy bởi XSS | JS-accessible secrets | XSS fix, rotate, BFF threat model |
| Cookie HttpOnly vẫn bị XSS session-ride | Browser tự gắn Cookie | XSS/CSRF/authz/step-up |
| SPA sibling API thiếu cookie | Khác origin, credentials default hoặc host-only | Include, API-owned cookie/BFF |
| CORS báo lỗi nhưng request tới server | Response visibility/preflight | Network, ACAO/ACAC |
| Logout tại app rồi login lại tự động | SSO IdP còn session | App vs federated logout |
| Bearer token có scope nhưng không đọc được invoice | Không có quyền resource | Ownership/tenant policy |
| Request có SID user A và Bearer user B | Identity collision | Auth scheme selection policy |
| Header quá lớn nhận `431` | JWT/cookies dài hoặc nhiều | Giảm token size/count |
| CDN trả profile user khác | Shared cache key/policy sai | Private/no-store, Vary, authz |
| Browser vẫn dùng HTTP/2 connection sau logout | Connection không là login session | Validator mỗi request |
| TLS fail trước HTTP | Certificate/transport | Không gán status HTTP |
| POST `504` retry tạo trùng đơn | Credential không là idempotency key | Operation lookup/dedup |
| cURL gửi cookie nhưng browser iframe không | SameSite/third-party browser policy | Test browser context thật |
| Node A revoke nhưng B còn nhận SID | Replication/cache stale | Session store/version consistency |
| Logs thấy raw Bearer hoặc SID | Missing redaction | Bảo vệ observability |
| API trả Bearer 401 thiếu challenge | HTTP auth challenge sai | `WWW-Authenticate` đúng scheme |

### 35.1. Checklist root-cause 16 bước

1. Xác định **client, URL/method và origin/site context** của request.
2. Endpoint này chấp nhận **cookie session, Bearer token hoặc scheme nào**?
3. Cookie đã được phát/chấp nhận ở đúng host/path/scheme chưa?
4. Browser đã gửi **request Cookie** chưa? Nếu thiếu, tại sao?
5. Có `Authorization` đúng host và đúng scheme chưa?
6. Token là opaque hay JWT, có đúng type/issuer/audience không?
7. Opaque SID có record ở store, còn idle/absolute TTL và chưa revoke không?
8. Token có active theo introspection/signature, `exp`/`nbf`, scope và revocation policy không?
9. Refresh token có được gửi đúng auth endpoint, không lọt business API không?
10. Identity đã xác thực có **quyền resource/tenant/operation** không?
11. Browser Fetch credentials, CORS, SameSite, Domain/Path và third-party policy đã đúng chưa?
12. Unsafe request dùng cookie có vượt CSRF/Origin controls phù hợp không?
13. Redirect/SSO có giữ đúng host, method, state/PKCE/nonce và token handling không?
14. HTTP cache/CDN có xử lý representation cá nhân đúng không?
15. Gateway/transport lỗi có thể khiến response mất sau khi operation commit không?
16. Chỉ ghi metadata và correlation ID đã **redact**, không log credential raw.

## 36. Câu hỏi tự kiểm tra

**Câu 1.** Cookie luôn chứa thông tin đăng nhập đúng không?

*Đáp án:* Không. Nó có thể là preference như locale/theme hoặc credential theo hợp đồng ứng dụng.

**Câu 2.** Session có bắt buộc được lưu đầy đủ trong cookie không?

*Đáp án:* Không. Server-side session giữ record ở server, cookie thường chỉ chứa SID tham chiếu.

**Câu 3.** SID trong cookie có phải chính session record không?

*Đáp án:* Trong mô hình opaque SID thông dụng, không; nó là credential/handle dùng lookup record.

**Câu 4.** Mọi token đều là JWT không?

*Đáp án:* Không. Có opaque tokens, SID dạng opaque, JWT và các loại credentials khác.

**Câu 5.** JWT là giao thức đăng nhập như OAuth/OIDC không?

*Đáp án:* Không. JWT là định dạng token; OAuth/OIDC định nghĩa flows/protocol và token use.

**Câu 6.** SID có thể là bearer credential theo nghĩa rộng không?

*Đáp án:* Có. Người nắm SID còn hiệu lực có thể trình nó trong request tới backend theo contract.

**Câu 7.** Response header nào phát cookie?

*Đáp án:* `Set-Cookie`.

**Câu 8.** Request header nào gửi cookie?

*Đáp án:* `Cookie`, chứa name/value đã được client chọn.

**Câu 9.** `HttpOnly` có xuất hiện trong Cookie request không?

*Đáp án:* Không; nó là attribute response Set-Cookie/browser jar.

**Câu 10.** HttpOnly có cấm browser gửi cookie trong fetch hợp lệ không?

*Đáp án:* Không. Nó hạn chế script đọc qua cookie API, không cấm network cookie selection.

**Câu 11.** Secure có tự mã hóa cookie trong browser storage không?

*Đáp án:* Không. Nó giới hạn kênh gửi; TLS bảo vệ truyền tải.

**Câu 12.** SameSite=Lax có thay CSRF token không?

*Đáp án:* Không. Vẫn có top-level navigation exceptions, sibling-subdomain threats và policy khác.

**Câu 13.** Signed JWT tự mã hóa payload không?

*Đáp án:* Không. JWS claims thường đọc được bằng Base64url decode; JWE là định dạng mã hóa riêng.

**Câu 14.** Chỉ decode JWT và đọc `role` có đủ tin không?

*Đáp án:* Không. Phải verify signature và issuer/audience/expiry/type/policy phù hợp.

**Câu 15.** JWT có signature đúng nhưng `aud` sai có dùng tại API này không?

*Đáp án:* Không. Resource server phải kiểm audience/token type.

**Câu 16.** Access token dùng ở đâu?

*Đáp án:* Resource/API server đúng audience/scope theo token contract.

**Câu 17.** Refresh token dùng trực tiếp gọi API orders được không?

*Đáp án:* Không. Nó dành cho token endpoint theo flow cấp token mới.

**Câu 18.** ID token có thay Bearer access token cho API không?

*Đáp án:* Không. ID token dành cho OIDC client xác minh identity/authentication event.

**Câu 19.** CSRF token có thay login/session credential không?

*Đáp án:* Không. Nó chứng minh request context theo cơ chế chống CSRF, không tự cấp identity/quyền.

**Câu 20.** Cookie Max-Age=7 ngày làm server session phải valid 7 ngày không?

*Đáp án:* Không. Store idle/absolute timeout và revocation độc lập.

**Câu 21.** Idle timeout và absolute timeout khác thế nào?

*Đáp án:* Idle dựa vào thời gian không có hoạt động được công nhận; absolute giới hạn tuổi tối đa.

**Câu 22.** JWT trong cookie còn nhưng token `exp` hết thì sao?

*Đáp án:* Server phải từ chối token đã hết hạn.

**Câu 23.** Xóa cookie trên máy A có revoke SID bị copy sang máy B không?

*Đáp án:* Không. Phải revoke record/token validation tại backend.

**Câu 24.** Logout app có tự thu hồi access JWT đang ở API khác không?

*Đáp án:* Không mặc định. Cần revocation/introspection/version strategy và contract.

**Câu 25.** Revoke refresh token có tự làm access JWT offline mất hiệu lực tức thì không?

*Đáp án:* Không nếu resource server chỉ verify signature/exp và không kiểm revocation khác.

**Câu 26.** Vì sao rotate SID khi login?

*Đáp án:* Giảm session fixation, tránh nâng SID attacker biết trước thành authenticated session.

**Câu 27.** Bearer header có tự được browser lưu như cookie không?

*Đáp án:* Không theo cookie jar; client/protocol quản lý header/token.

**Câu 28.** JS lưu access token trong localStorage có rủi ro nào?

*Đáp án:* XSS có thể đọc token ở JS-accessible storage; cần threat model và biện pháp khác.

**Câu 29.** JWT đặt trong HttpOnly cookie có cần xem xét CSRF không?

*Đáp án:* Có. Browser tự đính kèm cookie vào request phù hợp, nên cần CSRF controls theo threat model.

**Câu 30.** `https://app.example.com` và `https://api.example.com` có same-origin không?

*Đáp án:* Không, hostname khác; chúng có thể same-site.

**Câu 31.** Vì sao cross-origin fetch same-site vẫn thiếu cookie?

*Đáp án:* Fetch credentials thường mặc định same-origin; cần include và cookie thuộc đúng host/path/policy.

**Câu 32.** CORS thành công có chứng minh token hợp lệ không?

*Đáp án:* Không. CORS response visibility khác authn/authz.

**Câu 33.** Bearer API trả `401` cần header nào?

*Đáp án:* `WWW-Authenticate` với Bearer challenge phù hợp theo HTTP/RFC 6750.

**Câu 34.** `403` thường cần kiểm tra gì?

*Đáp án:* Scope, role, ownership/tenant/resource authorization.

**Câu 35.** Có thể gộp quyền từ SID user A và Bearer user B trên một request không?

*Đáp án:* Không. Phải có authentication selection/rejection policy nhất quán.

**Câu 36.** HTTP/2 connection còn có đồng nghĩa user còn session không?

*Đáp án:* Không. Login state khác connection transport.

**Câu 37.** Cookie hoặc Authorization tự làm response không cacheable không?

*Đáp án:* Không tuyệt đối. HTTP cache có quy tắc riêng; phải cấu hình Cache-Control/shared cache đúng.

**Câu 38.** Token đúng audience nhưng thiếu quyền hóa đơn 42 có thể nhận gì?

*Đáp án:* Thường `403` hoặc `404` nếu chủ đích ẩn resource; cần resource authorization.

**Câu 39.** Java CookieManager có thay server-side session store không?

*Đáp án:* Không. Nó chỉ là client cookie jar.

**Câu 40.** POST bị `504` rồi retry cùng SID/JWT có chắc không tạo trùng đơn không?

*Đáp án:* Không. Credential không là idempotency key; cần dedup/reconciliation theo contract.

## 37. Ghi nhớ để áp dụng

**Cookie là cơ chế HTTP/browser lưu và gửi name=value; session là trạng thái/ngữ cảnh tương tác; token là credential hoặc vật mang claims cần được backend kiểm chứng.** Chúng không loại trừ nhau. Một opaque SID trong HttpOnly cookie có thể trỏ tới server-side session; JWT access token có thể nằm trong Authorization header hoặc cookie; BFF có thể dùng cả cookie lẫn token cho những hop khác nhau.

**Tách định dạng, nơi truyền và phương thức xác minh.** Opaque token cần lookup/introspection; JWT có chữ ký cần verify signature/issuer/audience/expiry/type, không mặc định được mã hóa. Access token cho resource server, refresh token cho token endpoint, ID token cho OIDC client, CSRF token cho kiểm soát request intent. Identity hợp lệ **chưa đủ** nếu caller thiếu quyền tài nguyên.

**Vòng đời không đồng nhất:** cookie expiry trong browser, session idle/absolute TTL/revoke ở server, access/refresh token expiry/rotation/revocation. Logout local không xóa bản sao credential đã bị lộ; JWT offline có thể còn dùng tới expiry nếu không có revocation checks. `Secure`, `HttpOnly`, `SameSite`, HTTPS, CSRF/XSS protection và authorization là các lớp bổ sung.

**Đọc đúng tầng của lỗi:** `401` thường liên quan credentials (Bearer API cần challenge thích hợp); `403` thường liên quan quyền; CORS chi phối script đọc response; DNS/TLS/QUIC có thể chưa có HTTP status; `502/504` là lỗi gateway và operation có thể đã commit. Cookie/SID/token không biến POST nghiệp vụ thành idempotent.

Khi debug, đi theo **URL/method/client → Set-Cookie hoặc token issuance → nơi lưu → Cookie/Authorization request → session/token validation → resource authorization → status/redirect/cache**, chỉ ghi metadata đã redact. Câu hỏi thiết kế quan trọng nhất: **Ai giữ credential, nó chứng minh điều gì, server nào kiểm chứng và có thể thu hồi khi nào?**

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Cookie/Set-Cookie, Domain/Path/Secure/HttpOnly và tuổi cookie.
- [HTTPbis — draft-ietf-httpbis-rfc6265bis](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): cookie model hiện đại và SameSite; kiểm tra phiên bản hiện hành khi triển khai.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, authentication, `401`/`403`, redirect.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Authorization/shared caching, private/no-store, Vary.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): access/refresh tokens và flows.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer scheme và `WWW-Authenticate`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html) và [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): revocation/introspection.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): security guidance cho OAuth.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): JWT format và registered claims.
- [RFC 7515 — JWS](https://www.rfc-editor.org/rfc/rfc7515.html) và [RFC 7516 — JWE](https://www.rfc-editor.org/rfc/rfc7516.html): chữ ký/mã hóa token.
- [RFC 9068 — JWT Access Token Profile](https://www.rfc-editor.org/rfc/rfc9068.html): token type/audience cho OAuth access JWT.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): ID token và OIDC validation.
- [Fetch Standard](https://fetch.spec.whatwg.org/): browser credentials/CORS/Set-Cookie filtering.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): HttpSession và session cookie lifecycle.
- [Java SE HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html) và [Java CookieManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/CookieManager.html): Java client HTTP/cookies.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): SID entropy, fixation, timeout, revoke.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication và reauthentication.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF cho cookie-based auth.
- [OWASP — XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): XSS defense bổ trợ HttpOnly.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP transport không quyết định authentication session.
