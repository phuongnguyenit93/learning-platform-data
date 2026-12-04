# Đường đi đầy đủ Authorization Code với PKCE

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Kiểm thử**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Authorization Code Flow là luồng OAuth 2.0 trong đó client chuyển browser đến Authorization Endpoint, nhận một authorization code qua redirect URI, rồi đổi code lấy token tại Token Endpoint qua back-channel. Khi dùng OpenID Connect, token response thường có thêm ID Token để RP xác minh kết quả xác thực người dùng.

Proof Key for Code Exchange (PKCE) bổ sung một bí mật ngẫu nhiên tạm thời cho từng authorization transaction. Client tạo `code_verifier`, gửi dẫn xuất `code_challenge` trong authorization request và gửi lại verifier khi đổi code. Authorization Server chỉ đổi code nếu verifier khớp challenge đã lưu. Vì vậy, kẻ đánh cắp riêng authorization code không thể tự đổi code nếu không có verifier.

Authorization Code với PKCE là lựa chọn tiêu chuẩn cho ứng dụng web, SPA và native app. Public client không thể giữ client secret tĩnh một cách an toàn; PKCE ràng buộc code với transaction đã khởi tạo. Confidential client cũng nên dùng PKCE, đồng thời xác thực client tại Token Endpoint theo registration.

Sau bài học, người học có thể:

- Mô tả toàn bộ luồng từ lúc người dùng bấm đăng nhập đến khi client nhận token và gọi API.
- Tạo `code_verifier` và `code_challenge` đúng phương pháp `S256`.
- Phân biệt vai trò của `state`, `nonce`, PKCE verifier và redirect URI.
- Kiểm tra callback, đổi authorization code và xử lý token response an toàn.
- Xác minh ID Token theo OIDC và access token theo yêu cầu của Resource Server.
- Phân biệt public client, confidential client và vị trí client authentication.
- Kiểm thử các trường hợp thành công, lỗi, replay, mismatch và tấn công callback.

## Các thành phần tham gia

| Thành phần | Vai trò |
|---|---|
| End-User | Người dùng đăng nhập và có thể cấp consent. |
| User-Agent | Browser hoặc system browser thực hiện redirect giữa client và Authorization Server. |
| OAuth Client | Ứng dụng khởi tạo authorization request, giữ transaction state và đổi code lấy token. |
| Authorization Server (AS) | Xác thực client, xử lý authorization request, login/consent, phát hành code và token. |
| OpenID Provider (OP) | Authorization Server cung cấp OIDC authentication và ID Token. |
| Resource Server (RS) | API nhận access token và kiểm tra quyền truy cập. |

Trong OIDC, RP là ứng dụng dựa vào OP để xác thực người dùng. Trong OAuth thuần, client có thể chỉ xin quyền truy cập API mà không yêu cầu đăng nhập OIDC. Không đồng nhất access token với bằng chứng xác thực người dùng.

## Tổng quan luồng Authorization Code với PKCE

```mermaid
sequenceDiagram
    participant U as End-User
    participant B as Browser / User-Agent
    participant C as OAuth Client / RP
    participant AS as Authorization Server / OP
    participant RS as Resource Server
    U->>C: Chọn đăng nhập hoặc kết nối tài khoản
    C->>C: Tạo state, nonce và PKCE verifier/challenge
    C->>B: Redirect đến Authorization Endpoint
    B->>AS: Authorization Request (response_type=code)
    AS->>U: Login, MFA hoặc consent nếu cần
    U->>AS: Hoàn tất xác thực/consent
    AS-->>B: Redirect callback với authorization code và state
    B->>C: Callback
    C->>C: Kiểm tra state và transaction
    C->>AS: POST Token Endpoint: code + code_verifier
    AS->>AS: Kiểm tra code, client, redirect_uri và PKCE
    AS-->>C: Access token và ID Token nếu là OIDC
    C->>C: Xác minh ID Token và tạo phiên
    C->>RS: API request với access token
    RS->>RS: Xác minh access token và authorization policy
    RS-->>C: API response
```

Các bước dưới đây mô tả một transaction hoàn chỉnh. Một ứng dụng có thể dùng BFF hoặc client chạy trực tiếp trong browser/native app; cách lưu transaction và đổi token sẽ khác, nhưng các ràng buộc giao thức vẫn phải được giữ.

## Bước 1: Tạo transaction và PKCE values

Trước khi redirect, client tạo các giá trị ngẫu nhiên riêng cho lần đăng nhập này:

- `code_verifier`: chuỗi ngẫu nhiên mật mã, giữ bí mật đến khi đổi authorization code.
- `code_challenge`: giá trị dẫn xuất từ verifier để gửi qua Authorization Endpoint.
- `state`: giá trị liên kết callback với transaction do client khởi tạo, giúp chống CSRF và response injection.
- `nonce`: giá trị OIDC liên kết ID Token với authentication request.

Mỗi giá trị có mục đích riêng. Không dùng một chuỗi duy nhất làm `state`, `nonce` và `code_verifier`.

### Tạo `code_verifier`

Theo RFC 7636, `code_verifier` là chuỗi dài từ 43 đến 128 ký tự, dùng các ký tự unreserved trong URI. Cần sinh bằng cryptographically secure random number generator.

Ví dụ minh họa:

```text
code_verifier = "gK7...random-url-safe-value...pQ"
```

Không dùng timestamp, user ID, email, số thứ tự hoặc giá trị có thể đoán làm verifier. Không tái sử dụng verifier giữa các lần đăng nhập.

### Tính `code_challenge` bằng S256

Với phương pháp `S256`:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
```

BASE64URL encoding bỏ dấu padding `=`. Ví dụ dưới đây chỉ mô tả công thức, không phải verifier thực:

```text
verifier  = random string generated for this transaction
challenge = BASE64URL(SHA256(ASCII(verifier)))
method    = S256
```

Không gửi `code_verifier` trong authorization request. Chỉ gửi `code_challenge` và `code_challenge_method=S256`. Giữ verifier trong vùng transaction phù hợp cho đến khi đổi code hoặc transaction hết hạn.

### Tạo `state` và `nonce`

`state` nên là giá trị ngẫu nhiên đủ mạnh, gắn với browser session/transaction và chỉ được chấp nhận một lần. Khi callback về, client so sánh `state` nhận được với transaction đã lưu trước khi tiếp tục xử lý.

Với OIDC, `nonce` cũng là giá trị ngẫu nhiên và được lưu cùng transaction. OP đưa nonce vào ID Token; RP kiểm tra giá trị đó khớp transaction. Nonce không thay thế state hoặc PKCE.

### Lưu transaction an toàn

Transaction nên lưu ít nhất:

| Dữ liệu | Mục đích |
|---|---|
| `state` | Tìm transaction và xác minh callback. |
| `code_verifier` | Dùng khi đổi code tại Token Endpoint. |
| `nonce` | Kiểm tra ID Token OIDC. |
| `issuer`/AS identifier | Ràng buộc transaction với đúng Authorization Server. |
| `redirect_uri` | Dùng nhất quán ở authorization request và token request khi flow yêu cầu. |
| `created_at`/expiry | Loại transaction cũ hoặc hết hạn. |
| `return_to` nội bộ đã kiểm tra | Điều hướng người dùng về trang hợp lệ sau đăng nhập. |

Không lấy `return_to` trực tiếp từ URL tùy ý để redirect sau callback; cần allowlist hoặc kiểm tra relative path để tránh open redirect. Transaction phải được xóa hoặc đánh dấu consumed sau khi hoàn tất/thất bại.

## Bước 2: Tạo Authorization Request

Client chuyển browser đến Authorization Endpoint đã được xác định từ issuer tin cậy. Một request OIDC điển hình có các tham số:

| Tham số | Giá trị/vai trò |
|---|---|
| `response_type` | `code`, yêu cầu Authorization Code Flow. |
| `client_id` | Định danh client đã đăng ký. |
| `redirect_uri` | Callback URI đã đăng ký. |
| `scope` | Có `openid` khi yêu cầu OIDC; có thể thêm `profile`, `email` hoặc scope API. |
| `state` | Correlation value do client tạo. |
| `nonce` | OIDC nonce do RP tạo. |
| `code_challenge` | PKCE challenge được tính từ verifier. |
| `code_challenge_method` | `S256`. |

Ví dụ URL được rút gọn để minh họa:

```http
GET /authorize?response_type=code&client_id=web-client-123&redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback&scope=openid%20profile%20orders.read&state=st-random-91&nonce=no-random-27&code_challenge=challenge-value&code_challenge_method=S256 HTTP/1.1
Host: identity.example
```

Trong thực tế, URL phải được encode đúng. Không đưa client secret, `code_verifier`, access token hoặc refresh token vào authorization URL. Nếu request có nhiều tham số hoặc dữ liệu nhạy cảm, có thể xem xét Pushed Authorization Requests theo khả năng/policy của Authorization Server.

### Kiểm tra redirect URI

Authorization Server phải kiểm tra `redirect_uri` theo client registration. Client cũng phải dùng cùng redirect URI theo yêu cầu của flow khi đổi code. Không dùng wildcard rộng hoặc callback do caller tùy ý chỉ định.

Callback phải được bảo vệ khỏi open redirect. Nếu ứng dụng nhận một `next`/`return_to` parameter, giá trị đó không được làm cho endpoint trở thành một redirector đến domain bên ngoài không tin cậy.

## Bước 3: Authorization Server xác thực và consent

Browser đến Authorization Server. Server xử lý client, redirect URI, response type, scope, PKCE parameters và các policy trước khi phát hành code.

Người dùng có thể cần:

- Đăng nhập bằng mật khẩu, passkey hoặc phương thức khác.
- Hoàn tất MFA hoặc step-up authentication.
- Chọn tài khoản nếu có nhiều account.
- Xem và cấp consent cho scope/resource được yêu cầu.
- Xác nhận lại khi session hết hạn hoặc policy yêu cầu.

Client không được giả định rằng mọi authorization request đều thành công. Người dùng có thể hủy, từ chối consent hoặc không đáp ứng yêu cầu assurance.

Với `prompt=none`, OP không được hiển thị tương tác; nếu cần login/consent, OP trả lỗi như `login_required` hoặc `consent_required`. Client cần chuyển sang luồng tương tác rõ ràng thay vì retry vô hạn.

## Bước 4: Authorization Server trả callback

Khi authorization thành công, Authorization Server redirect browser về `redirect_uri` với authorization code và state:

```http
GET /oidc/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=st-random-91 HTTP/1.1
Host: app.example
```

Nếu có lỗi, callback có thể chứa `error` và các tham số liên quan thay vì `code`. Client cần xử lý lỗi theo transaction, không coi callback có query string là đăng nhập thành công.

Authorization code là credential ngắn hạn, dùng một lần và ràng buộc với client/redirect URI theo authorization transaction. Không ghi code vào access log, analytics, browser telemetry hoặc error report. Callback nên tránh tải tài nguyên bên thứ ba có thể nhận URL qua `Referer`; áp dụng Referrer Policy phù hợp và redirect sang URL sạch sau khi xử lý.

### Kiểm tra callback trước khi đổi code

1. Xác định transaction bằng `state` và so sánh chính xác với giá trị đã lưu.
2. Xác nhận transaction chưa hết hạn và chưa được sử dụng.
3. Kiểm tra issuer/authorization server response theo cấu hình, đặc biệt khi hỗ trợ nhiều OP.
4. Nếu callback chứa `error`, xử lý lỗi và kết thúc transaction.
5. Nếu có `code`, bảo đảm code thuộc transaction và client đang xử lý.
6. Lấy `code_verifier` cùng `redirect_uri` đã lưu cho transaction; không lấy verifier từ query parameter.
7. Đánh dấu transaction đang được xử lý/consumed theo cơ chế chống xử lý đồng thời.

Không đổi code trước khi kiểm tra state. Nếu state thiếu hoặc không khớp, từ chối callback và không cố đoán transaction.

## Bước 5: Đổi authorization code tại Token Endpoint

Client gửi token request qua back-channel HTTPS. Request gồm grant type, code, redirect URI khi áp dụng, PKCE verifier và client authentication nếu confidential client yêu cầu.

Ví dụ public client:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=public-mobile-client&code=SplxlOBeZQQYbYS6WxSbIA&redirect_uri=com.example.app%3A%2F%2Fcallback&code_verifier=gK7...private-verifier...
```

Ví dụ confidential client:

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=SplxlOBeZQQYbYS6WxSbIA&redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback&code_verifier=gK7...private-verifier...
```

Hai request chỉ minh họa. Phương thức xác thực client phải đúng registration. Public client không có client secret bí mật; confidential client xác thực bằng phương thức được đăng ký như `client_secret_basic`, `private_key_jwt` hoặc mTLS.

### Authorization Server kiểm tra gì?

- Authorization code tồn tại, chưa hết hạn và chưa được đổi trước đó.
- Code được phát hành cho đúng `client_id`.
- `redirect_uri` khớp giá trị gắn với authorization request theo quy tắc OAuth.
- PKCE verifier tạo ra challenge khớp `code_challenge` đã lưu.
- Client authentication hợp lệ nếu client registration yêu cầu.
- Grant, consent và policy vẫn cho phép phát hành token.

Nếu verifier sai, thiếu hoặc không khớp, Token Endpoint phải từ chối việc đổi code. Không retry bằng cách bỏ PKCE hoặc đổi sang `plain`.

## Bước 6: Nhận token response

Token response của OIDC Authorization Code Flow có thể gồm access token, ID Token và thông tin thời hạn/scope:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "eyJ...access-token...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "openid profile orders.read",
  "id_token": "eyJ...id-token..."
}
```

Refresh token có thể xuất hiện nếu client/flow/policy đáp ứng điều kiện cấp phát. Không giả định mọi authorization code exchange đều trả refresh token.

Client phải bảo vệ token response khỏi log, browser history và telemetry. Dùng response `Cache-Control: no-store` theo yêu cầu token endpoint; không lưu token vào nơi không phù hợp với threat model.

## Bước 7: Xác minh ID Token OIDC

ID Token là JWT chứa các claim xác nhận sự kiện authentication. RP phải xác minh ID Token theo OpenID Connect Core trước khi tạo phiên đăng nhập.

Các kiểm tra chính:

1. Xác minh chữ ký bằng khóa từ JWKS của issuer đã được tin cậy.
2. Kiểm tra thuật toán nằm trong allowlist và phù hợp key type.
3. Kiểm tra `iss` khớp chính xác issuer đã dùng trong authorization transaction.
4. Kiểm tra `aud` chứa `client_id` của RP.
5. Nếu có `azp`, kiểm tra authorized party khớp client ID theo quy tắc OIDC; áp dụng quy tắc bổ sung khi có nhiều audience.
6. Kiểm tra `exp`, `iat` và `nbf` nếu có theo clock policy.
7. Kiểm tra `nonce` khớp giá trị đã lưu trong transaction.
8. Nếu request có `max_age`, kiểm tra `auth_time` theo yêu cầu.
9. Nếu yêu cầu mức assurance, kiểm tra `acr`/`amr` theo semantics đã thống nhất với OP.
10. Chỉ sau khi xác minh thành công mới sử dụng claim làm ngữ cảnh identity/session.

Không chỉ decode payload rồi tin `sub`, email hoặc tên người dùng. Không dùng access token thay ID Token để hoàn tất OIDC login.

### Identity key

Trong OIDC, identity của subject được xác định trong phạm vi issuer. Cặp `(iss, sub)` là khóa phù hợp hơn việc chỉ dùng `sub` hoặc email để định danh toàn cục. Không tự động gộp tài khoản giữa các issuer chỉ vì email giống nhau.

## Bước 8: Dùng access token gọi Resource Server

Access token là credential ủy quyền cho API. Client gửi token đến đúng resource server/audience:

```http
GET /api/orders HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>
```

Resource Server xác minh token theo token profile của hệ thống:

- Chữ ký hoặc trạng thái token qua introspection.
- Issuer và audience/resource server.
- Thời hạn, trạng thái thu hồi và token type.
- Scope/permission cần thiết cho endpoint.
- Quyền trên tenant và resource cụ thể.

Không gửi ID Token đến API thay access token. ID Token dành cho RP; access token dành cho Resource Server. Dù cả hai có thể là JWT và cùng do một OP phát hành, semantics và audience khác nhau.

## Public client và confidential client

| Đặc điểm | Public client | Confidential client |
|---|---|---|
| Khả năng giữ secret | Không thể bảo vệ client secret tĩnh một cách đáng tin cậy | Có môi trường server-side có thể giữ credential. |
| Ví dụ | SPA, mobile app, desktop app phân phối cho người dùng | Web backend, service có môi trường vận hành được kiểm soát. |
| PKCE | Dùng PKCE; không có secret thay thế | Cũng nên dùng PKCE để ràng buộc authorization code. |
| Client authentication tại Token Endpoint | Không dùng client secret như bằng chứng bí mật; `client_id` chỉ là định danh | Xác thực bằng phương thức đã đăng ký như private key, mTLS hoặc secret được bảo vệ. |
| Nơi đổi code | Có thể trực tiếp từ client theo thiết kế public client | Thường ở backend qua back-channel. |

Không nhúng client secret vào SPA bundle hoặc mobile binary. Việc làm rối mã không biến secret thành credential bí mật. PKCE không phải client authentication; hai cơ chế giải quyết các rủi ro khác nhau.

## Vai trò riêng của PKCE, state và nonce

| Giá trị | Được kiểm tra ở đâu? | Bảo vệ chính | Không thay thế |
|---|---|---|---|
| `code_verifier`/`code_challenge` | Token Endpoint so sánh verifier với challenge đã lưu | Chống kẻ đánh cắp authorization code tự đổi code | Không thay thế client authentication, state hoặc token validation. |
| `state` | Client/RP tại callback | Ràng buộc response với transaction do client khởi tạo, chống CSRF/response injection | Không chứng minh chữ ký ID Token và không thay PKCE. |
| `nonce` | RP khi xác minh ID Token | Ràng buộc ID Token với authentication request, chống ID Token injection/replay theo transaction | Không thay state hoặc PKCE. |
| `redirect_uri` | Authorization Server ở authorization và token processing | Ràng buộc code với callback đã đăng ký | Không thay state/PKCE. |

Các giá trị phải ngẫu nhiên, được ràng buộc với transaction, có thời hạn và không tái sử dụng. Việc dùng PKCE không phải lý do để bỏ state hoặc nonce khi flow cần chúng.

## Kiểm thử end-to-end

Kiểm thử end-to-end phải xác minh cả trình tự giao thức lẫn kết quả bảo mật. Một lần đăng nhập thành công trên UI chưa đủ để chứng minh PKCE, state, nonce và token validation được thực hiện đúng.

### Thiết lập môi trường kiểm thử

- Dùng issuer/OP test riêng, client registration dành cho test và redirect URI chính xác.
- Tách public client và confidential client để kiểm tra đúng mô hình.
- Có thể kiểm soát tài khoản người dùng, consent, MFA và session expiry.
- Dùng test key/JWKS và token có thời hạn ngắn; không dùng production credential.
- Ghi correlation ID và reason code, redaction token/code/verifier.
- Dùng browser automation cho redirect/callback thực tế; dùng protocol-level tests cho các request/response cụ thể.

### Happy path

1. Client tạo verifier, challenge S256, state và nonce mới.
2. Authorization request có `response_type=code`, `client_id`, `redirect_uri`, scope và PKCE parameters đúng.
3. OP xác thực user và xử lý consent theo policy.
4. Callback nhận code/state; client kiểm tra state đúng transaction.
5. Token request gửi code và đúng verifier; AS trả token response.
6. RP xác minh ID Token; RS xác minh access token khi gọi API.
7. Session được tạo với đúng identity; API chỉ cho phép scope/resource đã cấp.

### Negative tests cho PKCE và authorization code

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| Verifier đúng | Đổi code bằng verifier đã tạo challenge | Token Endpoint chấp nhận nếu các kiểm tra khác hợp lệ. |
| Verifier sai | Gửi verifier khác | Token Endpoint từ chối. |
| Thiếu verifier | Bỏ `code_verifier` trong flow yêu cầu PKCE | Từ chối. |
| Challenge bị sửa | Thay challenge trong authorization request | Token không thể được đổi bằng verifier ban đầu; transaction không được chấp nhận sai. |
| Dùng `plain` trái policy | Gửi `code_challenge_method=plain` khi hệ thống yêu cầu S256 | Từ chối. |
| Code bị replay | Đổi cùng authorization code lần thứ hai | Từ chối; code chỉ dùng một lần. |
| Code hết hạn | Đổi code sau thời hạn | Từ chối. |
| Code của client khác | Dùng code với client ID khác | Từ chối. |
| Redirect URI khác | Đổi code với URI không khớp transaction | Từ chối. |
| Code bị chặn nhưng thiếu verifier | Attacker có code nhưng không có verifier | Không thể đổi code thành token. |

### Negative tests cho callback và OIDC

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| State đúng | Callback trả state gắn transaction | Tiếp tục xử lý. |
| State sai/thiếu | Sửa hoặc bỏ state | Từ chối callback, không đổi code. |
| Callback lặp | Gửi lại callback sau khi transaction consumed | Từ chối hoặc xử lý idempotent an toàn; không tạo phiên lần hai ngoài ý muốn. |
| Nonce sai | ID Token chứa nonce khác | RP từ chối authentication. |
| Issuer sai | ID Token có `iss` khác issuer của transaction | RP từ chối. |
| Audience sai | ID Token không có client ID trong `aud` | RP từ chối. |
| Chữ ký sai | ID Token bị sửa hoặc ký bởi key không tin cậy | RP từ chối. |
| ID Token hết hạn | `exp` đã qua | RP từ chối. |
| Authorization bị hủy | OP trả `access_denied` hoặc lỗi tương ứng | Client không tạo phiên đã xác thực. |
| Consent bị từ chối | Người dùng không cấp quyền | Client không giả định scope đã được cấp. |

### Kiểm thử access token và API

- Token đúng audience, issuer, thời hạn và scope: API cho phép theo resource policy.
- Token có audience của API khác: API từ chối.
- ID Token gửi đến API: API từ chối theo token profile.
- Access token thiếu scope: trả kết quả authorization phù hợp, thường là 403.
- Token hết hạn/revoked: từ chối xác thực token.
- Token hợp lệ nhưng tenant/resource ownership sai: từ chối truy cập object.
- Token không xuất hiện trong log, URL, browser history hoặc telemetry.

## Kiểm thử theo loại ứng dụng

### Web application có backend/BFF

- Backend tạo và lưu transaction gắn với browser session.
- Browser chỉ nhận session cookie phù hợp; verifier/token được giữ phía server.
- Callback chỉ xử lý transaction đã khởi tạo; kiểm tra state trước khi đổi code.
- BFF xác thực client nếu là confidential client và gửi verifier ở back-channel.
- Cookie phiên có `Secure`, `HttpOnly` và `SameSite` theo kiến trúc; bảo vệ CSRF cho request thay đổi trạng thái.
- Sau login, rotate session identifier để giảm session fixation.

### SPA

- Dùng Authorization Code + PKCE, không nhúng client secret.
- Transaction state/verifier được lưu ngắn hạn và gắn với browser context.
- Giảm nguy cơ XSS bằng CSP, output encoding, dependency controls và hạn chế token storage.
- Không đưa token vào URL; tránh log callback query string.
- Cân nhắc BFF nếu cần giữ refresh token/access token phía server.

### Mobile/native app

- Dùng external/system browser theo RFC 8252 thay vì embedded webview tự thu thập mật khẩu.
- Dùng Authorization Code + PKCE; redirect URI theo app link/custom scheme đã đăng ký và có biện pháp chống app interception.
- Không nhúng client secret trong binary.
- Lưu token/transaction data theo bảo vệ của OS; không backup private material/token tùy tiện.
- Kiểm thử app switch, callback hijack, reinstall và nhiều account/device.

## Quan sát và tiêu chí hoàn tất

Một bài kiểm thử hoàn chỉnh cần có bằng chứng cho từng bước:

| Giai đoạn | Bằng chứng an toàn nên ghi |
|---|---|
| Transaction start | Correlation ID, client ID, issuer ID nội bộ, thời điểm, PKCE method (`S256`), không ghi verifier. |
| Authorization redirect | Endpoint/redirect URI ID đã cấu hình, response type, scope names theo policy; không ghi state/nonce đầy đủ nếu không cần. |
| Callback | Correlation ID, kết quả state check, issuer response check, transaction status; không ghi authorization code. |
| Token exchange | Client ID, grant type, kết quả, latency, error code; không ghi code/verifier/client secret/token. |
| ID Token validation | Issuer ID, key ID, kết quả iss/aud/nonce/time checks; không ghi raw ID Token. |
| API call | Resource ID, scope decision, HTTP status và correlation ID; không ghi bearer token. |
| Session creation | Identity reference `(iss, sub)` đã pseudonymize, session rotation outcome và thời gian. |

Tiêu chí hoàn tất:

- Happy path thành công cho đúng client/issuer/redirect URI.
- PKCE dùng S256 và verifier được giữ kín, gửi đúng lúc.
- Callback sai state không đổi code.
- Code sai verifier, hết hạn hoặc replay bị từ chối.
- ID Token được xác minh đầy đủ trước khi tạo RP session.
- Access token chỉ được gửi đến resource server đúng audience.
- Public client không dựa vào client secret tĩnh.
- Log/trace không chứa code, verifier, secret hoặc token.
- Các ca MFA, consent denial, user cancel, timeout và session expiry được xử lý có kiểm soát.
- Test suite xác nhận cả request hợp lệ được chấp nhận và request không hợp lệ bị từ chối.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Dùng PKCE `plain` hoặc verifier dễ đoán | Kẻ lấy code có thể suy ra verifier | Sinh verifier bằng CSPRNG và dùng `S256`. |
| Gửi verifier trong authorization URL | Lộ bí mật PKCE qua browser/log | Chỉ gửi challenge ở front-channel; gửi verifier tại Token Endpoint. |
| Dùng cùng verifier/state/nonce cho nhiều transaction | Mất ràng buộc giữa các lần đăng nhập | Tạo giá trị riêng, one-time và có expiry. |
| Bỏ kiểm tra state vì đã có PKCE | Callback injection/CSRF có thể không được xử lý đúng theo transaction | Kiểm tra state và ràng buộc callback với browser session. |
| Bỏ nonce trong OIDC | ID Token có thể bị dùng sai transaction | Tạo và xác minh nonce. |
| Đổi code trước khi kiểm tra callback | Có thể xử lý response không thuộc transaction | Kiểm tra state, issuer và transaction trước token request. |
| Chấp nhận code nhiều lần | Replay/đổi code ngoài ý muốn | Authorization code ngắn hạn và single-use; server từ chối lần hai. |
| Dùng client secret trong SPA/mobile | Secret có thể bị trích xuất | Public client dùng PKCE, không giả định secret trong binary là bí mật. |
| Dùng ID Token gọi API | Sai token type/audience | API nhận access token đúng resource. |
| Chỉ decode ID Token | Claim giả có thể được tin | Xác minh chữ ký, issuer, audience, nonce và thời hạn. |
| Redirect URI wildcard hoặc `return_to` tùy ý | Open redirect/code leakage | Redirect URI đăng ký chính xác; allowlist trang đích nội bộ. |
| Ghi code/token vào access log | Credential bị lộ | Redact query/header/body và dùng correlation ID. |
| Retry callback không kiểm soát | Tạo session lặp hoặc đổi code lặp | Transaction state machine và xử lý consumed idempotent. |

## Ví dụ tổng hợp

Một ứng dụng web `app.example` cho phép người dùng đăng nhập bằng OP `identity.example` và đọc đơn hàng qua `api.example`.

1. Người dùng bấm đăng nhập. RP tạo verifier ngẫu nhiên, challenge S256, state và nonce; lưu transaction server-side cùng browser session.
2. Browser được redirect đến OP với `response_type=code`, `client_id`, `redirect_uri`, `scope=openid profile orders.read`, state, nonce và PKCE challenge.
3. OP xác minh client/request, hiển thị login/MFA/consent theo policy. Người dùng hoàn tất.
4. OP redirect về `/oidc/callback` với code và state.
5. RP tra transaction theo state, xác minh state/issuer, kiểm tra transaction chưa hết hạn/chưa dùng, rồi lấy verifier đã lưu.
6. Backend gửi POST Token Endpoint với code, redirect URI, verifier và client authentication đã đăng ký.
7. OP xác minh code, client, redirect URI và PKCE; trả access token cùng ID Token.
8. RP xác minh chữ ký ID Token bằng JWKS đúng issuer, kiểm tra iss/aud/azp/exp/nonce và các claim policy; sau đó tạo phiên và rotate session ID.
9. Backend gọi `api.example` bằng access token. API kiểm tra chữ ký/introspection, issuer, audience, expiry, scope và quyền trên đơn hàng.
10. Nếu callback bị gửi lại, state transaction đã consumed và code đã đổi nên client không tạo phiên mới ngoài ý muốn.

Trong kiểm thử, nhóm cố tình thay verifier, state, nonce, issuer, audience, redirect URI và `kid`; mỗi trường hợp phải bị từ chối ở đúng lớp. Nhóm cũng xác nhận không có code, verifier hoặc token trong browser history, log hay trace.

## Nguyên tắc ghi nhớ

- Authorization Code Flow đưa browser qua Authorization Endpoint, nhận code ở callback và đổi code tại Token Endpoint qua back-channel.
- PKCE dùng verifier bí mật theo transaction và challenge công khai; chọn `S256`.
- `state` liên kết callback với transaction và chống CSRF/response injection; `nonce` liên kết ID Token với OIDC authentication request.
- Redirect URI phải được đăng ký chính xác và dùng nhất quán; authorization code ngắn hạn, dùng một lần.
- Kiểm tra state/issuer/transaction trước khi đổi code; không xử lý callback không khớp.
- Public client không giữ được client secret tĩnh; confidential client xác thực theo registration. PKCE vẫn nên được dùng cho cả hai loại.
- ID Token dành cho RP và phải được xác minh theo OIDC; access token dành cho Resource Server và phải đúng audience/API.
- Không dùng decode thay cho signature/claim validation; không ghi code, verifier, secret hoặc token vào log.
- Kiểm thử cả happy path và negative path: verifier mismatch, state/nonce mismatch, code replay, redirect mismatch, issuer/audience sai và consent/login failure.
- Kiểm thử end-to-end cần bao phủ browser, OP, callback, Token Endpoint, RP session và Resource Server; UI báo đăng nhập thành công chưa đủ chứng minh giao thức an toàn.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252.html)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
