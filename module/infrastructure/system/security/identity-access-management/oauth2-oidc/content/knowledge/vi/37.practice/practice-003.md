# Thực hiện Authorization Code với PKCE

## Mục tiêu thực hành

Trong bài thực hành này, người học cấu hình một OAuth 2.0/OIDC client và hoàn thành Authorization Code Flow có Proof Key for Code Exchange (PKCE). Bạn sẽ tạo transaction đăng nhập, sinh `code_verifier` và `code_challenge`, gửi authorization request, xử lý callback, đổi authorization code tại token endpoint và xác minh kết quả trước khi tạo phiên ứng dụng.

Sau khi hoàn thành, bạn có thể:

- Phân biệt Authorization Code Flow với việc gửi access token trực tiếp qua browser.
- Sinh PKCE verifier ngẫu nhiên và tính challenge bằng `S256`.
- Gắn `state`, OIDC `nonce`, issuer và redirect URI với một transaction duy nhất.
- Thực hiện authorization request với `response_type=code`.
- Xử lý callback thành công hoặc lỗi mà không làm lộ authorization code.
- Đổi code bằng đúng `redirect_uri` và `code_verifier` tại token endpoint của issuer đã chọn.
- Xác minh ID token và phân biệt ID token với access token.
- Kiểm thử các trường hợp sai verifier, state, nonce, issuer, redirect URI và code replay.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, sau đó học authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ. Nội dung thực hành dùng quy trình và giao thức chung, không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Chuẩn bị môi trường thực hành

Bạn cần một authorization server/OpenID Provider (OP) dành cho thử nghiệm, một client đã đăng ký và một callback endpoint mà bạn kiểm soát. Có thể dùng sandbox của nhà cung cấp hoặc một OP nội bộ. Không thực hành bằng tài khoản production hay dữ liệu người dùng thật.

Chuẩn bị các thông tin sau từ quản trị viên hoặc cấu hình client registration:

| Thông tin | Ví dụ minh họa | Cách sử dụng |
|---|---|---|
| Issuer | `https://identity.example.test/tenant-lab` | Xác định OP tin cậy và lấy metadata. |
| Client ID | `practice-client` | Định danh ứng dụng đã đăng ký. |
| Client type | Public native client hoặc confidential web client | Quyết định cách xác thực client tại token endpoint. |
| Redirect URI | `https://app.example.test/oidc/callback` | Callback phải được đăng ký trước và khớp chính xác. |
| Authorization endpoint | Lấy từ Discovery metadata | Nhận authorization request. |
| Token endpoint | Lấy từ Discovery metadata | Đổi authorization code lấy token. |
| JWKS URI | Lấy từ Discovery metadata | Lấy public key để xác minh chữ ký ID token. |
| Scope | `openid profile email` | Yêu cầu OIDC authentication và các claim profile cần thiết. |

Các hostname và giá trị trong bài đều là placeholder. Thay bằng metadata và client registration của môi trường lab. Không tự suy đoán endpoint bằng cách nối thêm `/authorize` hoặc `/token` vào issuer nếu provider đã công bố metadata.

### Chọn đúng loại client

**Public client** chạy trong môi trường không thể giữ bí mật đáng tin cậy, ví dụ native mobile app, desktop app hoặc browser-based SPA. Không nhúng client secret vào ứng dụng public; người dùng có thể trích xuất nó từ binary, bundle hoặc runtime.

**Confidential client** có backend hoặc môi trường thực thi được kiểm soát, có thể bảo vệ client credential. Ví dụ web application có server-side callback handler. Client authentication tại token endpoint được thực hiện bằng phương thức đã đăng ký như `client_secret_basic`, `private_key_jwt` hoặc mTLS, tùy provider và policy.

PKCE hữu ích cho cả public và confidential client. Với public client, PKCE là biện pháp quan trọng để ràng buộc code với client instance đã khởi tạo giao dịch. Confidential client vẫn phải xác thực client theo cấu hình và nên dùng PKCE để tăng bảo vệ authorization code.

## 2. Hiểu luồng trước khi thực hiện

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant B as Browser / External User-Agent
    participant AS as Authorization Server / OP
    participant API as Resource Server
    U->>C: Chọn đăng nhập
    C->>C: Tạo state, nonce và PKCE verifier/challenge
    C->>B: Điều hướng authorization request
    B->>AS: response_type=code + PKCE challenge
    AS->>U: Xác thực và xin consent nếu cần
    U->>AS: Hoàn tất đăng nhập/consent
    AS-->>B: Redirect về callback với code và state
    B->>C: Callback
    C->>C: Kiểm tra state và transaction
    C->>AS: Token request + code_verifier
    AS->>AS: Xác minh code, client, redirect URI và PKCE
    AS-->>C: Access token và ID token nếu là OIDC
    C->>C: Xác minh ID token, tạo phiên ứng dụng
    C->>API: Gọi API bằng access token
    API-->>C: Kết quả được ủy quyền
```

Authorization Code Flow tách hai chặng. Browser nhận authorization code qua redirect; client đổi code trực tiếp với token endpoint qua kết nối TLS. Access token và refresh token (nếu có) được trả về token endpoint response, không cần xuất hiện trong redirect URL.

PKCE tạo ràng buộc giữa authorization request và token request. Client sinh một `code_verifier` bí mật cho giao dịch; gửi bản dẫn xuất `code_challenge` ở authorization request; sau callback gửi verifier gốc ở token request. Authorization server chỉ đổi code nếu verifier khớp challenge đã lưu.

## 3. Sinh PKCE verifier và challenge

### 3.1. Tạo `code_verifier`

`code_verifier` là chuỗi ngẫu nhiên mật mã, có độ dài từ 43 đến 128 ký tự và dùng tập ký tự unreserved theo RFC 7636. Phải dùng bộ sinh số ngẫu nhiên an toàn của nền tảng, không dùng timestamp, username, UUID không rõ chất lượng entropy hoặc giá trị cố định.

Ví dụ minh họa một verifier:

```text
code_verifier = "m3pVx7Qn...random-value-generated-for-this-transaction..."
```

Giá trị ví dụ đã được rút gọn để dễ đọc; verifier thật phải đáp ứng độ dài và entropy theo chuẩn. Mỗi authorization transaction cần verifier mới. Không tái sử dụng verifier giữa các lần đăng nhập, tab, user hoặc thiết bị.

### 3.2. Tính `code_challenge` với S256

Phương thức nên dùng là `S256`:

\[
\text{code\_challenge} = \operatorname{BASE64URL\_NOPAD}(\operatorname{SHA256}(\operatorname{ASCII}(\text{code\_verifier})))
\]

Quy trình:

1. Chuyển verifier thành byte ASCII.
2. Tính SHA-256 trên các byte đó.
3. Mã hóa kết quả bằng Base64 URL-safe.
4. Bỏ các ký tự padding `=` ở cuối.

Không gửi `code_verifier` trong authorization request. Chỉ gửi challenge. Không dùng `plain` trong triển khai mới nếu có thể dùng `S256`; `plain` làm lộ verifier ngay trong authorization request.

Pseudocode:

```text
verifier = secureRandomUnreservedString(length = 64)
digest = SHA256(ASCII(verifier))
challenge = BASE64URL_WITHOUT_PADDING(digest)

storeInTransaction(verifier, challenge, state, nonce, issuer, redirectUri)
```

Lưu verifier trong transaction store an toàn, gắn với browser/session hoặc transaction reference. Không đưa verifier vào URL, cookie có thể đọc bằng JavaScript, analytics, telemetry hay log.

### 3.3. Tự kiểm tra PKCE trước khi gọi OP

Trước khi bắt đầu flow, kiểm tra:

- Verifier được sinh bằng cryptographically secure random generator.
- Độ dài verifier từ 43 đến 128 ký tự.
- Verifier chỉ chứa ký tự hợp lệ.
- Challenge được tính từ đúng verifier bằng SHA-256 và Base64URL không padding.
- `code_challenge_method` là `S256`.
- Verifier chỉ thuộc một transaction và được xóa/đánh dấu consumed sau khi hoàn tất hoặc hết hạn.

Nếu client không thể giữ verifier giữa authorization request và callback, cần sửa transaction storage; không chuyển verifier qua URL để khắc phục.

## 4. Tạo transaction đăng nhập

Trước khi redirect browser, client tạo một transaction mới. Tối thiểu, transaction cần liên kết:

- `state` ngẫu nhiên, dùng một lần để liên kết callback với request ban đầu.
- `nonce` ngẫu nhiên nếu đang thực hiện OIDC authentication.
- `code_verifier` và `code_challenge` của PKCE.
- Issuer và token endpoint dự kiến.
- Client ID, redirect URI và scope đã chọn.
- Browser session hoặc transaction binding.
- Thời điểm tạo, TTL và trạng thái pending/processing/consumed.

Ví dụ dữ liệu nội bộ:

```json
{
  "transaction_id": "tx-lab-001",
  "state": "random-state-for-this-login",
  "nonce": "random-oidc-nonce-for-this-login",
  "code_verifier": "secure-random-verifier-held-server-side",
  "code_challenge": "base64url-sha256-challenge",
  "code_challenge_method": "S256",
  "issuer": "https://identity.example.test/tenant-lab",
  "client_id": "practice-client",
  "redirect_uri": "https://app.example.test/oidc/callback",
  "status": "pending"
}
```

Đây là cấu trúc nội bộ minh họa, không phải OAuth standard object. Nếu ứng dụng chỉ dùng OAuth 2.0 để ủy quyền và không yêu cầu OIDC authentication, không tự thêm OIDC `nonce` như thể đó là tham số bắt buộc của mọi OAuth flow.

## 5. Tạo Authorization Request

Với OIDC Authorization Code Flow, authorization request thường có các tham số sau:

| Tham số | Giá trị mẫu | Ý nghĩa |
|---|---|---|
| `response_type` | `code` | Yêu cầu authorization code. |
| `client_id` | `practice-client` | Client đã đăng ký. |
| `redirect_uri` | URI callback đã đăng ký | Nơi OP trả response. |
| `scope` | `openid profile email` | `openid` yêu cầu OIDC; các scope khác yêu cầu claim tương ứng. |
| `state` | Giá trị ngẫu nhiên của transaction | Liên kết callback với request. |
| `code_challenge` | Challenge tính bằng S256 | PKCE challenge. |
| `code_challenge_method` | `S256` | Thuật toán dẫn xuất challenge. |
| `nonce` | Giá trị ngẫu nhiên của transaction | Liên kết ID token với authentication request. |

Ví dụ URL logic (cần URL-encode các giá trị khi tạo request thực tế):

```http
GET /authorize?
  response_type=code&
  client_id=practice-client&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Foidc%2Fcallback&
  scope=openid%20profile%20email&
  state=STATE_VALUE&
  code_challenge=CHALLENGE_VALUE&
  code_challenge_method=S256&
  nonce=NONCE_VALUE HTTP/1.1
Host: identity.example.test
```

Authorization endpoint phải lấy từ Discovery metadata hoặc cấu hình đã được xác minh. Trong request thật, tham số được gửi trong query string của authorization endpoint; ví dụ trên xuống dòng để dễ đọc.

Client có thể thêm `prompt`, `login_hint`, `max_age` hoặc tham số provider-specific khi có nhu cầu và được hỗ trợ. Không dùng tham số tùy chọn để thay thế kiểm tra bảo mật cốt lõi. Không gửi client secret trong authorization URL.

### Kiểm tra trước khi điều hướng

- Issuer là issuer đã được cấu hình tin cậy.
- Authorization endpoint thuộc issuer đó và được lấy từ metadata đã xác minh.
- Client ID và redirect URI đúng registration.
- `state` mới, không trùng transaction đang chờ.
- `code_challenge` được tính từ verifier đang lưu.
- `code_challenge_method=S256`.
- Với OIDC, `nonce` mới được gắn đúng transaction.
- Scope tối thiểu và phù hợp với mục đích.

## 6. Người dùng xác thực và OP trả callback

Browser điều hướng đến OP. OP thực hiện xác thực người dùng, có thể áp dụng MFA, consent, Conditional Access hoặc policy riêng. Sau khi hoàn tất, OP redirect về URI đã đăng ký.

Callback thành công có dạng khái quát:

```http
GET /oidc/callback?code=AUTHORIZATION_CODE&state=STATE_VALUE&iss=https%3A%2F%2Fidentity.example.test%2Ftenant-lab HTTP/1.1
Host: app.example.test
```

Tham số `iss` trong authorization response có thể được cung cấp theo RFC 9207 để nhận diện authorization server. Nếu provider hỗ trợ và client dùng cơ chế này, so sánh `iss` với issuer gắn trong transaction trước khi gửi code đến token endpoint. Trong multi-issuer client, phải có biện pháp chống authorization server mix-up; không chọn token endpoint tùy ý từ callback.

OP cũng có thể trả lỗi:

```http
GET /oidc/callback?error=access_denied&state=STATE_VALUE HTTP/1.1
Host: app.example.test
```

Client phải kiểm tra `state` trong cả callback thành công và callback lỗi. Không được bỏ qua state chỉ vì response chứa `error`.

### Xử lý callback

1. Parse callback đúng response mode, từ chối tham số bắt buộc bị thiếu hoặc trùng lặp mâu thuẫn.
2. Tìm transaction theo state và xác minh transaction còn pending, chưa hết hạn.
3. Kiểm tra browser/session binding theo thiết kế.
4. Kiểm tra authorization response issuer nếu profile/policy yêu cầu.
5. Đánh dấu transaction đang xử lý một cách nguyên tử để ngăn callback replay/song song.
6. Nếu có OAuth error, consume transaction và hiển thị lỗi an toàn.
7. Nếu thành công, lấy code và chuyển sang token exchange.

Không log nguyên callback URL vì nó có thể chứa authorization code và state. Không tạo authenticated session tại bước này; chờ token exchange và xác minh ID token hoàn tất.

## 7. Đổi authorization code tại Token Endpoint

Client gửi token request qua TLS đến đúng token endpoint đã gắn với issuer trong transaction.

Ví dụ request:

```http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=practice-client&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.test%2Foidc%2Fcallback&
code_verifier=ORIGINAL_CODE_VERIFIER
```

Đối với confidential client, request còn phải xác thực client theo phương thức đã đăng ký, ví dụ HTTP Basic client authentication hoặc `private_key_jwt`. Không đưa secret vào body nếu provider không yêu cầu phương thức đó; không tự đổi phương thức client authentication giữa các môi trường.

Token request cần bảo đảm:

- `grant_type=authorization_code`.
- Code đúng với callback và chưa được sử dụng.
- `redirect_uri` giống URI đã dùng trong authorization request theo quy tắc của authorization server.
- `code_verifier` đúng với `code_challenge` ban đầu.
- Client authentication hợp lệ nếu client là confidential.
- Token endpoint đúng issuer đã gắn với transaction.

Authorization code thường có thời hạn ngắn và chỉ đổi được một lần. Không retry vô hạn. Nếu request timeout và client không biết server đã xử lý code hay chưa, xử lý trạng thái không rõ kết quả theo hợp đồng provider; có thể cần bắt đầu authorization transaction mới.

## 8. Đọc Token Response

Một OIDC token response có thể có dạng:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "openid profile email",
  "id_token": "SIGNED_ID_TOKEN",
  "refresh_token": "REFRESH_TOKEN_IF_ISSUED"
}
```

Response thực tế phụ thuộc grant, scope, client registration và policy. Refresh token không phải lúc nào cũng được phát hành. Nếu dùng DPoP, `token_type` và cách gửi token có thể khác; client phải tuân theo profile được cấu hình.

Phân biệt:

- **ID token:** assertion OIDC về kết quả xác thực người dùng, dành cho OIDC client.
- **Access token:** credential được trình cho resource server để truy cập API.
- **Refresh token:** credential dùng tại token endpoint để xin access token mới theo grant/policy; phải bảo vệ chặt.

Không dùng ID token để gọi API. Không giả định access token luôn là JWT có thể đọc claim; nó có thể là opaque token. Client thường không cần tự giải mã access token; resource server mới là bên xác minh và áp dụng authorization policy.

## 9. Xác minh ID Token trước khi tạo phiên

Nếu response có ID token, OIDC client phải xác minh theo OIDC Core và profile đang dùng. Tối thiểu, kiểm tra:

1. **Chữ ký:** xác minh bằng public key từ JWKS URI tin cậy của issuer; thuật toán nằm trong allowlist.
2. **Issuer (`iss`):** khớp chính xác issuer của transaction.
3. **Audience (`aud`):** chứa client ID của ứng dụng.
4. **Authorized party (`azp`):** kiểm tra khi áp dụng, đặc biệt khi có nhiều audience theo quy tắc OIDC.
5. **Thời gian:** `exp` chưa hết hạn; kiểm tra `iat` và các claim thời gian khác theo profile/clock policy.
6. **Nonce:** claim `nonce` khớp chính xác nonce đã lưu trong transaction nếu request có gửi nonce.
7. **Các điều kiện khác:** kiểm tra `auth_time`, `acr`, `amr`, `at_hash` hoặc claim bắt buộc khi ứng dụng/profile yêu cầu.

Chỉ sau khi token hợp lệ và transaction được xác nhận, ứng dụng mới tạo phiên authenticated. Session ID nên được rotate sau xác thực để giảm session fixation.

Không chỉ decode JWT rồi tin payload. Decode không xác minh chữ ký. Không tự tải khóa từ `jku`/`x5u` do token header cung cấp; dùng JWKS URI gắn với issuer tin cậy.

## 10. Dùng Access Token gọi Resource Server

Sau khi token response được xử lý, client gửi access token đến API đích theo cách mà token type yêu cầu. Với Bearer token:

```http
GET /api/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_VALUE
```

Resource server kiểm tra token theo profile của nó, bao gồm issuer, audience, chữ ký hoặc introspection, thời hạn, scope/permission và policy nghiệp vụ. API phải từ chối token sai audience hoặc thiếu quyền cần thiết dù chữ ký hợp lệ.

Không gửi access token đến host tùy ý, URL analytics hoặc log. Client chỉ gửi token đến resource server đã được cấu hình tin cậy. Dùng TLS và giới hạn nơi lưu token theo loại ứng dụng.

## 11. Lưu trữ và kết thúc transaction

Khi flow thành công:

- Đánh dấu transaction consumed bằng thao tác nguyên tử.
- Xóa `code_verifier` khỏi vùng lưu trữ khi không còn cần.
- Không lưu authorization code sau khi đổi thành công.
- Chỉ giữ token theo nhu cầu và policy; ưu tiên kho lưu trữ phù hợp với client type.
- Không ghi raw token, verifier, code, cookie hoặc private key vào log.
- Tạo phiên ứng dụng mới và gắn với danh tính đã xác minh.

Khi flow lỗi hoặc người dùng hủy:

- Consume hoặc hủy transaction để state/code không thể dùng lại.
- Xóa verifier và nonce theo vòng đời transaction.
- Không tạo phiên authenticated.
- Hiển thị thông báo không chứa code, token hoặc thông tin nhạy cảm.

Với native app, dùng external user-agent/browser do hệ điều hành quản lý thay vì nhúng form đăng nhập của OP vào webview tùy biến. Redirect URI phải được đăng ký và bảo vệ phù hợp; claimed HTTPS link/App Link/Universal Link có thể giúp ràng buộc callback với ứng dụng. PKCE không thay việc xác minh domain association hoặc kiểm tra state.

## 12. Thực hành theo từng bước

### Bài tập A — Tạo PKCE material

1. Sinh một verifier mới bằng secure random generator.
2. Kiểm tra độ dài và tập ký tự.
3. Tính challenge bằng S256.
4. Lưu verifier trong transaction store.
5. Tạo state và OIDC nonce mới.
6. Kiểm tra rằng verifier không xuất hiện trong authorization URL hoặc log.

**Kết quả cần đạt:** có một transaction pending với verifier, challenge, state, nonce và issuer/redirect URI đã gắn đúng.

### Bài tập B — Gửi authorization request

1. Đọc issuer và endpoint từ Discovery metadata đã xác minh.
2. Tạo request `response_type=code`.
3. Thêm client ID, redirect URI, scope và state.
4. Thêm `code_challenge` và `code_challenge_method=S256`.
5. Nếu là OIDC, thêm nonce.
6. Mở request trong browser/external user-agent.
7. Hoàn tất xác thực bằng tài khoản lab.

**Kết quả cần đạt:** OP redirect về callback đã đăng ký và trả code cùng state đúng.

### Bài tập C — Xử lý callback

1. Parse callback.
2. Tra transaction theo state.
3. Xác minh state, TTL, browser binding và issuer response khi áp dụng.
4. Xác nhận transaction chưa được consume.
5. Không tạo session ở bước này.
6. Ghi nhận code trong bộ nhớ xử lý an toàn để gửi token request; không log code.

**Kết quả cần đạt:** callback hợp lệ chuyển transaction sang processing; callback sai bị từ chối trước token exchange.

### Bài tập D — Đổi code

1. Gửi token request đến đúng token endpoint.
2. Dùng code từ callback.
3. Gửi đúng redirect URI.
4. Gửi original `code_verifier`.
5. Xác thực confidential client nếu áp dụng.
6. Kiểm tra token response và xử lý lỗi theo mã OAuth.

**Kết quả cần đạt:** token endpoint chấp nhận code/verifier đúng và trả token response phù hợp registration.

### Bài tập E — Xác minh ID token và tạo session

1. Lấy JWKS từ issuer tin cậy.
2. Xác minh chữ ký và thuật toán.
3. Kiểm tra `iss`, `aud`, `azp` khi áp dụng, `exp`, `iat` và nonce.
4. Kiểm tra claim bổ sung theo yêu cầu ứng dụng.
5. Rotate session ID và tạo phiên authenticated.
6. Consume transaction và xóa verifier.

**Kết quả cần đạt:** chỉ ID token hợp lệ mới tạo phiên; token sai không tạo session.

## 13. Kiểm thử âm tính và tình huống lỗi

Một bài thực hành chỉ hoàn tất khi chứng minh được hệ thống từ chối các request không hợp lệ.

| ID | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| PKCE-01 | Dùng verifier đúng với challenge ban đầu | Token endpoint chấp nhận nếu các điều kiện khác hợp lệ. |
| PKCE-02 | Dùng verifier sai một ký tự | Token endpoint từ chối; không phát token. |
| PKCE-03 | Bỏ `code_verifier` trong token request | Từ chối khi transaction yêu cầu PKCE. |
| PKCE-04 | Dùng verifier của transaction khác | Từ chối. |
| PKCE-05 | Dùng `code_challenge_method=plain` trong client policy yêu cầu S256 | Client không gửi request hoặc OP từ chối theo policy. |
| ST-01 | Callback thiếu state | Từ chối; không gọi token endpoint. |
| ST-02 | Callback có state không khớp | Từ chối; không tạo session. |
| ST-03 | Callback state đã được dùng | Từ chối replay. |
| ST-04 | Callback state thuộc browser session khác | Từ chối theo transaction binding. |
| ISS-01 | Authorization response issuer khác transaction | Từ chối trước token exchange khi issuer identification được áp dụng. |
| ISS-02 | ID token có `iss` sai | OIDC client từ chối. |
| NONCE-01 | ID token nonce khớp request | Pass nếu mọi kiểm tra khác pass. |
| NONCE-02 | ID token nonce sai hoặc thiếu khi request đã gửi nonce | Từ chối ID token. |
| AUD-01 | ID token audience không chứa client ID | Từ chối. |
| SIG-01 | ID token chữ ký sai hoặc key không thuộc issuer tin cậy | Từ chối. |
| CODE-01 | Dùng lại authorization code đã đổi | Token endpoint từ chối. |
| REDIRECT-01 | Token request dùng redirect URI khác authorization request | Token endpoint từ chối theo ràng buộc code/client. |
| CLIENT-01 | Confidential client dùng sai client authentication | Token endpoint từ chối. |
| SESSION-01 | Callback không hợp lệ nhưng cố tạo session | Test phải thất bại; không có authenticated session. |

Không dùng token production hoặc tài khoản thật để tạo các ca kiểm thử. Dùng client/tenant riêng và dữ liệu giả lập.

## 14. Xử lý lỗi thường gặp

| Lỗi | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `invalid_request` | Thiếu/sai tham số hoặc encoding không hợp lệ. | So sánh request với metadata và client registration. |
| `unauthorized_client` | Client không được phép dùng grant/flow. | Kiểm tra loại client và grant đã bật. |
| `invalid_client` | Client authentication sai. | Kiểm tra credential và phương thức xác thực client. |
| `invalid_grant` | Code hết hạn, đã dùng, sai redirect hoặc PKCE verifier. | Tạo transaction mới; không retry code cũ vô hạn. |
| `invalid_scope` | Scope không hợp lệ hoặc không được phép. | Yêu cầu scope được đăng ký và consent/policy cho phép. |
| `access_denied` | Người dùng từ chối hoặc policy chặn. | Consume transaction, hiển thị thông báo an toàn. |
| `use_dpop_nonce` | Server yêu cầu DPoP proof có nonce. | Tạo proof mới với nonce server cấp; chỉ áp dụng khi dùng DPoP. |
| ID token validation failure | Chữ ký, issuer, audience, thời gian hoặc nonce sai. | Không tạo session; kiểm tra issuer/JWKS/transaction. |

Không ghi nguyên response chứa code hoặc token vào log để chẩn đoán. Ghi error code, correlation ID, issuer/client reference và transaction reference an toàn.

## 15. Các lỗi triển khai cần tránh

| Lỗi | Rủi ro | Cách làm đúng |
|---|---|---|
| Dùng verifier cố định | Attacker có thể tái sử dụng challenge/verifier. | Sinh verifier mới cho từng transaction. |
| Dùng `plain` thay S256 | Verifier có thể bị lộ trong authorization request. | Dùng S256. |
| Gửi verifier trong URL | Verifier có thể lộ qua browser history, proxy hoặc referrer. | Chỉ gửi verifier tại token endpoint. |
| Không kiểm tra state | CSRF hoặc callback injection. | State ngẫu nhiên, gắn transaction, TTL và one-time use. |
| Dùng một state cho nhiều tab | Callback chéo hoặc ghi đè transaction. | Một state/transaction cho mỗi authorization request. |
| Không xác minh nonce | ID token replay/injection có thể được chấp nhận. | So khớp nonce theo transaction sau khi xác minh token. |
| Chọn token endpoint từ callback tùy ý | Authorization server mix-up hoặc SSRF. | Dùng endpoint đã gắn với issuer trong transaction. |
| Tin ID token chỉ vì decode được JWT | Payload có thể bị sửa hoặc token giả. | Xác minh chữ ký, issuer, audience, thời gian và nonce. |
| Dùng ID token gọi API | Nhầm xác thực với ủy quyền. | Gửi access token đúng audience đến resource server. |
| Nhúng client secret trong mobile/SPA | Secret có thể bị trích xuất. | Public client không dùng client secret; dùng PKCE. |
| Log callback URL hoặc token response | Lộ code, token, state hoặc PII. | Redact dữ liệu nhạy cảm và chỉ log metadata an toàn. |
| Tạo session trước khi xác minh ID token | Callback không hợp lệ có thể tạo phiên. | Chỉ tạo session sau toàn bộ validation. |

## 16. Tiêu chí hoàn thành bài thực hành

Đánh dấu hoàn thành khi bạn chứng minh được tất cả các mục sau trong môi trường lab:

- [ ] Client registration và redirect URI đã được xác nhận.
- [ ] Issuer, authorization endpoint, token endpoint và JWKS URI lấy từ nguồn tin cậy.
- [ ] Mỗi lần đăng nhập sinh `code_verifier`, `state` và OIDC `nonce` mới khi cần.
- [ ] `code_challenge` được tính bằng S256 và Base64URL không padding.
- [ ] Authorization request dùng `response_type=code` và `code_challenge_method=S256`.
- [ ] Callback state được kiểm tra trước token exchange.
- [ ] Issuer response được kiểm tra theo profile/policy multi-issuer đang dùng.
- [ ] Token request gửi đúng code, redirect URI và verifier.
- [ ] Confidential client authentication được thực hiện đúng registration nếu áp dụng.
- [ ] ID token được xác minh chữ ký, issuer, audience, thời gian và nonce.
- [ ] Access token được dùng cho resource server đúng audience.
- [ ] Callback sai state/issuer, verifier sai và code replay đều bị từ chối.
- [ ] Callback không hợp lệ không tạo authenticated session.
- [ ] Code, verifier, token, cookie và secret không xuất hiện trong log.
- [ ] Transaction được consume và verifier được xóa theo vòng đời.

## Tự kiểm tra

1. Vì sao Authorization Code Flow chuyển code qua browser nhưng đổi token trực tiếp tại token endpoint?
2. `code_verifier` và `code_challenge` liên hệ với nhau như thế nào?
3. Vì sao nên dùng `S256` thay cho `plain`?
4. Public client và confidential client khác nhau như thế nào khi gọi token endpoint?
5. `state` bảo vệ callback ra sao và vì sao mỗi tab cần transaction riêng?
6. OIDC `nonce` được kiểm tra ở đâu? Nó khác `state` như thế nào?
7. Vì sao token endpoint phải nhận đúng `redirect_uri` đã dùng trong authorization request?
8. Vì sao ID token không được dùng thay access token để gọi API?
9. Những kiểm tra nào phải pass trước khi ứng dụng tạo authenticated session?
10. Khi token request timeout và kết quả không rõ, vì sao không nên retry authorization code vô hạn?

Authorization Code với PKCE tạo một đường đi rõ ràng từ authorization request đến token exchange: client tạo verifier bí mật, gửi challenge, nhận code qua callback đã kiểm tra và đổi code bằng verifier gốc tại đúng token endpoint. Kết quả chỉ được dùng sau khi xác minh token theo đúng mục đích: ID token cho authentication của client, access token cho resource server. Hoàn thành bài lab khi cả luồng thành công và các trường hợp state, nonce, issuer, verifier hoặc code sai đều được xử lý an toàn.
