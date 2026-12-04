# DPoP và proof gắn với khóa client

**Demonstrating Proof of Possession (DPoP)** là cơ chế OAuth 2.0 ràng buộc access token với một cặp khóa do client nắm giữ. Khi gọi token endpoint hoặc resource server, client tạo một DPoP proof mới cho request và ký proof bằng private key. Bên nhận xác minh chữ ký, khóa công khai, HTTP method, URI, thời điểm và các ràng buộc với access token. Nhờ vậy, việc đánh cắp riêng access token không đủ để sử dụng token từ một client khác không có private key tương ứng.

DPoP là một dạng **sender-constrained token** ở tầng ứng dụng. Nó bổ sung bằng chứng sở hữu khóa cho từng HTTP request, trong khi bearer token thông thường chỉ cần bên gửi có chuỗi token. DPoP không thay thế TLS, PKCE, xác minh access token, audience, scope hay authorization tại API. Nếu attacker chiếm được runtime của client hoặc có thể sử dụng private key để ký proof, DPoP không còn ngăn được việc giả mạo client.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, DPoP giúp giảm rủi ro token bị đánh cắp và phát lại trong ứng dụng web, mobile và dịch vụ. Bài này giải thích cách tạo proof, cách Authorization Server (AS) gắn token với khóa, cách Resource Server xác minh proof và các giới hạn cần hiểu khi triển khai. Nội dung áp dụng chung, không phụ thuộc Java, Spring hay Spring Security.

## 1. Bearer token và sender-constrained token

Với bearer access token, bên nào sở hữu chuỗi token đều có thể thử dùng token trong thời gian nó còn hiệu lực. Nếu token bị lộ qua log, browser storage, crash report, proxy hoặc thiết bị bị xâm nhập, attacker có thể gửi token đến API.

Sender-constrained token yêu cầu bên gọi chứng minh thêm rằng nó nắm giữ một khóa hoặc credential đã được ràng buộc với token. DPoP dùng public/private key ở tầng HTTP; mTLS dùng chứng thư client trong kết nối TLS.

| Đặc điểm | Bearer token | DPoP-bound token | mTLS-bound token |
|---|---|---|---|
| Bằng chứng khi gọi API | Có token | Có token và proof ký bằng private key | Có token và chứng thư client trong TLS |
| Ràng buộc | Người sở hữu token | Thumbprint của public key | Chứng thư client |
| Bằng chứng theo từng request | Không | Có DPoP proof mới | Xác thực client ở tầng TLS connection |
| Phù hợp | Môi trường có thể chấp nhận rủi ro bearer | Browser, mobile, native app và service có thể giữ khóa | Hệ thống có PKI/chứng thư và kiểm soát TLS |
| Rủi ro còn lại | Token bị đánh cắp có thể bị dùng lại | Khóa/runtime bị chiếm; proof có thể bị lạm dụng nếu kiểm tra replay yếu | Private key/chứng thư bị chiếm hoặc TLS termination sai |

DPoP đặc biệt hữu ích khi muốn ràng buộc token với khóa mà không yêu cầu client certificate ở tầng TLS. Nó không tự mã hóa token và không làm token vô dụng nếu attacker kiểm soát luôn môi trường ký proof.

## 2. Các thành phần của DPoP

Một triển khai DPoP có các thành phần chính:

- **DPoP key pair:** client tạo private key và public key. Private key được giữ ở client; public key được đưa vào DPoP proof.
- **DPoP proof:** một JWT ký bằng private key cho một HTTP request cụ thể.
- **Key thumbprint:** định danh được tính từ public JWK, thường theo RFC 7638.
- **DPoP-bound access token:** access token có claim `cnf.jkt` trỏ đến thumbprint của public key.
- **Nonce (nếu áp dụng):** giá trị do AS hoặc resource server cấp để proof phải gắn với challenge gần đây.
- **Replay detection:** cơ chế phát hiện `jti` hoặc proof đã được sử dụng.

Client tạo một cặp khóa cho một phiên/ứng dụng hoặc theo chính sách quản lý khóa. AS ràng buộc token với public key tương ứng. Khi client gọi API, resource server xác minh proof và so sánh thumbprint với `cnf.jkt` trong access token.

## 3. Cấu trúc DPoP proof JWT

DPoP proof là JWT ký bằng thuật toán bất đối xứng. Protected header thường có:

| Header | Ý nghĩa |
|---|---|
| `typ` | Phải là `dpop+jwt` |
| `alg` | Thuật toán chữ ký bất đối xứng được profile cho phép; không chấp nhận `none` hoặc HMAC cho proof DPoP |
| `jwk` | Public JWK của client dùng để xác minh chữ ký; không được chứa private key material |

Payload thường chứa các claim:

| Claim | Ý nghĩa |
|---|---|
| `jti` | ID duy nhất của proof, hỗ trợ phát hiện proof bị phát lại |
| `htm` | HTTP method của request, ví dụ `GET`, `POST` |
| `htu` | HTTP URI đích của request, không bao gồm query và fragment |
| `iat` | Thời điểm proof được tạo |
| `nonce` | Nonce do AS/resource server cấp nếu endpoint yêu cầu |
| `ath` | Hash của access token khi proof được gửi cùng access token đến resource server |

Ví dụ header và payload minh họa:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "PUBLIC_X_COORDINATE",
    "y": "PUBLIC_Y_COORDINATE"
  }
}
```

```json
{
  "jti": "proof-unique-id-7f93a1",
  "htm": "GET",
  "htu": "https://api.example.org/orders/123",
  "iat": 1796374800,
  "ath": "BASE64URL_SHA256_OF_ACCESS_TOKEN"
}
```

Đây là ví dụ cấu trúc, không phải proof đã ký. Public JWK chỉ chứa phần công khai của khóa. Client phải giữ private key ngoài payload/header. Proof cần được tạo mới cho mỗi request; không cache một proof rồi dùng lại cho nhiều request.

### Ý nghĩa của `htu`

`htu` biểu diễn URI đích của request theo quy tắc DPoP và loại bỏ query string cùng fragment. Ví dụ:

```text
Request URL: https://api.example.org/orders/123?expand=items#section
DPoP htu:    https://api.example.org/orders/123
```

Resource server phải so sánh `htu` với URI request thực tế theo quy tắc chuẩn hóa của RFC 9449. Không tự dùng chuỗi URL tùy ý do client gửi để quyết định resource. Vì query không nằm trong `htu`, DPoP không bảo vệ tính toàn vẹn của query parameter hoặc request body; TLS và validation nghiệp vụ vẫn cần thiết.

### Ý nghĩa của `ath`

Khi DPoP proof được gửi đến resource server cùng access token, `ath` ràng buộc proof với chính access token đó. Giá trị được tính bằng Base64URL không padding của SHA-256 trên biểu diễn ASCII của access token:

```text
ath = BASE64URL(SHA-256(ASCII(access_token)))
```

Nếu proof được gửi đến token endpoint trong một token request, claim `ath` không được dùng như trong request resource server vì chưa có access token được trình bày theo cách đó. Client phải tuân theo quy tắc của từng endpoint.

## 4. Quy trình tổng quát: tạo khóa và nhận DPoP-bound access token

Client tạo key pair trước khi xin token. Với Authorization Code Flow, client có thể gửi `dpop_jkt` trong authorization request để ràng buộc authorization code với thumbprint của public key. Khi đổi code ở token endpoint, client gửi DPoP proof được ký bằng private key tương ứng. AS kiểm tra proof và binding rồi phát hành access token có `cnf.jkt`.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>C: Tạo DPoP key pair và tính JWK thumbprint
    C->>AS: Authorization request + dpop_jkt + PKCE
    AS->>AS: Ràng buộc authorization code với client/key theo policy
    AS-->>C: Authorization code qua redirect
    C->>C: Tạo DPoP proof cho token endpoint
    C->>AS: Token request + code_verifier + DPoP proof
    AS->>AS: Xác minh proof và key binding
    AS-->>C: Access token token_type=DPoP, cnf.jkt
    C->>C: Lưu token và giữ private key an toàn
    C->>C: Tạo proof mới cho API request
    C->>API: Authorization: DPoP + DPoP proof
    API->>API: Verify token, proof, ath, htm, htu, nonce
    API-->>C: API response nếu policy cho phép
```

`dpop_jkt` giúp AS biết trước public key mà client sẽ dùng để chứng minh possession ở token endpoint. Nếu AS hỗ trợ ràng buộc này, key thumbprint trong authorization request phải khớp với key của DPoP proof khi đổi code. PKCE vẫn cần được dùng độc lập để bảo vệ authorization code interception.

## 5. Tạo DPoP key pair và thumbprint

Client tạo cặp khóa bất đối xứng phù hợp với thuật toán DPoP được AS/resource server hỗ trợ. Private key dùng để ký proof; public key được biểu diễn dưới dạng JWK và đưa vào protected header.

### Yêu cầu bảo vệ khóa

- Private key không được gửi đến AS, resource server, analytics hoặc log.
- Không nhúng private key dùng chung trong source code hay binary.
- Trên mobile, ưu tiên Keychain/Keystore hoặc hardware-backed key khi nền tảng hỗ trợ.
- Trên server, cân nhắc KMS/HSM hoặc secret/key vault với quyền ký giới hạn.
- Trong browser, đánh giá rủi ro XSS và khả năng script cùng origin sử dụng key dù key không extractable.
- Không chia sẻ cùng private key giữa nhiều client không liên quan.
- Xác định cách xoay khóa, thu hồi phiên và xử lý khi thiết bị mất.

JWK thumbprint theo RFC 7638 được tính từ tập thành viên JWK chuẩn hóa theo quy tắc thumbprint. Với DPoP, giá trị thumbprint của public key được dùng trong claim `cnf.jkt` của access token. Không tự hash toàn bộ JSON JWK theo thứ tự field tùy ý; dùng thư viện JOSE hỗ trợ JWK thumbprint chuẩn.

### Khóa cần sống bao lâu?

Khóa phải tồn tại đủ lâu để sử dụng token đã ràng buộc với nó. Nếu client mất private key, token không thể được dùng hợp lệ bằng một khóa mới khác. Client thường cần thực hiện authorization/token issuance mới để nhận token ràng buộc với key mới. Không thay key âm thầm rồi tiếp tục gửi token cũ.

## 6. DPoP ở Authorization Code Flow

Với OIDC Authorization Code Flow, client tạo DPoP key trước khi redirect. Nếu AS hỗ trợ tham số `dpop_jkt`, client gửi thumbprint của public key trong authorization request. AS có thể ràng buộc authorization code với key đó.

Ví dụ authorization request rút gọn:

```http
GET /authorize?
  response_type=code&
  client_id=mobile-client&
  redirect_uri=com.example.app%3A%2F%2Foauth2redirect&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=PKCE_CHALLENGE&
  code_challenge_method=S256&
  dpop_jkt=PUBLIC_JWK_THUMBPRINT HTTP/1.1
Host: id.example.org
```

Ở đây:

- `code_challenge` ràng buộc authorization code với PKCE verifier.
- `dpop_jkt` cho biết public key mà client dự định dùng cho DPoP proof.
- `state` liên kết callback với giao dịch đăng nhập.
- `nonce` liên kết ID token với authentication request OIDC.

Các giá trị này giải quyết rủi ro khác nhau. Không bỏ PKCE chỉ vì đã có DPoP, và không bỏ state/nonce vì token được ràng buộc với key.

## 7. Gửi DPoP proof đến token endpoint

Khi đổi authorization code lấy token, client gửi DPoP proof trong header `DPoP`. Proof có `htm` là `POST` và `htu` là token endpoint. AS xác minh chữ ký bằng public JWK trong proof, kiểm tra thumbprint khớp `dpop_jkt` nếu flow đã ràng buộc, và áp dụng nonce/replay policy.

Ví dụ request minh họa:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded
DPoP: SIGNED_DPOP_PROOF_JWT

grant_type=authorization_code&
client_id=mobile-client&
code=AUTHORIZATION_CODE&
redirect_uri=com.example.app%3A%2F%2Foauth2redirect&
code_verifier=ORIGINAL_PKCE_VERIFIER
```

Token response có thể có dạng:

```json
{
  "access_token": "REDACTED_DPOP_BOUND_ACCESS_TOKEN",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders.read",
  "refresh_token": "REDACTED_REFRESH_TOKEN"
}
```

Định dạng response là minh họa. Khi AS phát hành DPoP-bound access token, nó phải gắn token với thumbprint public key, thường qua claim `cnf.jkt` nếu access token là JWT. Client cần kiểm tra `token_type` theo hợp đồng AS và sử dụng scheme `DPoP` khi trình bày token đến resource server.

## 8. Claim `cnf.jkt` trong access token

Một DPoP-bound JWT access token có thể chứa claim confirmation `cnf` với thành phần `jkt`:

```json
{
  "iss": "https://id.example.org",
  "sub": "user-123",
  "aud": "https://api.example.org/orders",
  "scope": "orders.read",
  "exp": 1796375700,
  "cnf": {
    "jkt": "THUMBPRINT_OF_DPOP_PUBLIC_JWK"
  }
}
```

`cnf.jkt` xác định public key mà client phải chứng minh đang sở hữu. Resource server tính thumbprint từ public JWK trong DPoP proof và so sánh với giá trị trong token. Nếu không khớp, từ chối request.

Với opaque access token, resource server có thể nhận binding information thông qua introspection response theo khả năng AS. Dù token là JWT hay opaque, resource server phải xác minh binding theo profile được triển khai.

## 9. Gọi Resource Server bằng DPoP-bound access token

Mỗi API request cần một DPoP proof mới. Client gửi access token với authorization scheme `DPoP` và proof trong header `DPoP`.

Ví dụ:

```http
GET /orders/123 HTTP/1.1
Host: api.example.org
Authorization: DPoP DPOP_BOUND_ACCESS_TOKEN
DPoP: SIGNED_DPOP_PROOF_FOR_THIS_REQUEST
```

Proof cần ràng buộc với request hiện tại:

- `htm` khớp HTTP method, ví dụ `GET`.
- `htu` khớp URI đích theo quy tắc DPoP.
- `iat` nằm trong cửa sổ thời gian được chấp nhận.
- `jti` là giá trị duy nhất cho proof này.
- `ath` là hash của access token đang được gửi.
- `nonce` khớp nonce mới nhất nếu resource server yêu cầu.
- Public key thumbprint khớp `cnf.jkt` trong access token.

Proof phải được tạo cho từng request, kể cả retry. Không dùng cùng một proof cho hai request khác nhau hoặc cho cùng request gửi lại sau khi proof đã bị tiêu thụ.

## 10. Quy trình xác minh tại Resource Server

Resource server cần xác minh access token và DPoP proof như hai lớp liên quan nhưng độc lập.

### Bước xác minh access token

1. Xác minh chữ ký hoặc introspection theo issuer tin cậy.
2. Kiểm tra `iss`, `aud`, `exp`, `nbf`, token type và các claim bắt buộc.
3. Xác nhận đây là DPoP-bound token theo token profile và có confirmation key binding.
4. Lấy `cnf.jkt` hoặc binding metadata từ introspection.

### Bước xác minh DPoP proof

1. Yêu cầu đúng header `DPoP` và JWT proof.
2. Kiểm tra `typ=dpop+jwt`.
3. Kiểm tra `alg` nằm trong allowlist bất đối xứng; từ chối `none` và thuật toán không phù hợp.
4. Đọc public JWK trong header, xác minh cấu trúc/loại khóa và chữ ký proof.
5. Tính JWK thumbprint và so sánh với `cnf.jkt`.
6. Kiểm tra `htm` khớp method thực tế.
7. Kiểm tra `htu` khớp URI request thực tế theo chuẩn hóa RFC 9449.
8. Kiểm tra `iat` nằm trong cửa sổ cho phép.
9. Kiểm tra `jti` chưa được sử dụng trong replay cache.
10. Kiểm tra `ath` khớp access token được gửi.
11. Kiểm tra `nonce` nếu server đã cấp hoặc yêu cầu nonce.
12. Chỉ sau khi các kiểm tra đạt, tiếp tục kiểm tra scope và authorization trên tài nguyên.

```mermaid
flowchart TD
    A[Nhận request với DPoP token và proof] --> B[Xác minh access token]
    B --> C{Token hợp lệ và có cnf.jkt?}
    C -- Không --> X[401 invalid_token]
    C -- Có --> D[Parse proof, kiểm tra typ và alg]
    D --> E[Xác minh chữ ký bằng public JWK]
    E --> F[Tính thumbprint và so với cnf.jkt]
    F --> G[Kiểm tra htm, htu, iat và ath]
    G --> H[Kiểm tra nonce và jti/replay cache]
    H --> I{Proof hợp lệ?}
    I -- Không --> Y[401 invalid_dpop_proof]
    I -- Có --> J[Kiểm tra scope và object policy]
    J --> K{Đủ quyền?}
    K -- Không --> Z[403 Forbidden]
    K -- Có --> L[Thực thi API]
```

Không xác minh proof rồi bỏ qua access token; cũng không xác minh access token rồi bỏ qua proof. DPoP-bound token chỉ có thể được sử dụng theo đúng key binding.

## 11. Nonce và challenge `use_dpop_nonce`

AS hoặc resource server có thể yêu cầu client dùng nonce do server cấp. Nonce làm proof gắn với một challenge gần đây do server tạo, giảm khả năng attacker chuẩn bị proof trước hoặc phát lại proof cũ trong một khoảng dài.

Một flow điển hình:

1. Client gửi request với DPoP proof chưa có nonce.
2. Server trả lỗi `use_dpop_nonce` và header `DPoP-Nonce` chứa nonce cần dùng.
3. Client tạo proof mới, đưa nonce vào claim `nonce`.
4. Client gửi lại request với proof mới.
5. Server xác minh nonce và xử lý request nếu các kiểm tra khác đạt.

Ví dụ response challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: SERVER_GENERATED_NONCE
```

Client không được tái sử dụng proof cũ bằng cách chỉ thay header. Nó phải ký một DPoP proof mới với `jti` mới và nonce được cấp. Nonce có thể được cấp ở token endpoint hoặc resource server; client cần quản lý nonce theo đúng server/endpoint và không dùng nhầm nonce từ một origin khác.

### Quản lý nonce

- Nonce phải khó đoán và có thời hạn phù hợp.
- Server xác minh nonce thuộc đúng server/realm và còn hiệu lực.
- Client lưu nonce theo endpoint/issuer/resource phù hợp.
- Khi nhận nonce mới, client cập nhật trạng thái và tạo proof mới.
- Không dùng nonce một cách toàn cục cho mọi AS/API.
- Nếu nonce hết hạn hoặc không hợp lệ, client xử lý challenge mới theo giới hạn retry.

Nonce là một lớp chống replay; server vẫn cần kiểm tra `jti`, `iat`, method, URI và token binding theo profile.

## 12. Chống phát lại DPoP proof

DPoP proof là JWT ký, nhưng chữ ký hợp lệ không làm proof trở thành one-time tự động. Attacker có thể sao chép proof từ một request và thử gửi lại trong cửa sổ `iat` được chấp nhận. Resource server hoặc AS cần replay detection theo policy.

### `jti` và replay cache

Mỗi proof cần có `jti` duy nhất. Server có thể tạo replay key từ thumbprint, issuer/endpoint và `jti`:

```text
replay_key = dpop_jkt || endpoint_context || jti
```

Server dùng thao tác nguyên tử để ghi nhận proof đã dùng. Nếu key đã tồn tại, từ chối proof. TTL phải đủ bao phủ cửa sổ thời gian mà proof có thể được chấp nhận, gồm clock skew.

Trong môi trường nhiều instance, replay cache phải chia sẻ hoặc có cơ chế nhất quán. Cache cục bộ riêng trên từng node có thể cho phép cùng proof được chấp nhận ở node khác. Cần giới hạn kích thước cache và rate để tránh DoS.

### DPoP nonce và `jti` bổ trợ nhau

Nonce chứng minh proof được tạo sau khi client nhận challenge của server. `jti` giúp phát hiện cùng proof được gửi lại. `iat` giới hạn tuổi proof. `htm`, `htu` và `ath` ràng buộc proof với request/token. Các kiểm tra phối hợp tạo lớp chống replay tốt hơn so với chỉ kiểm tra chữ ký.

## 13. URI thực tế, reverse proxy và `htu`

Một hệ thống có thể nằm sau CDN, load balancer hoặc reverse proxy. Client gọi URL công khai `https://api.example.org/orders`, nhưng backend nhìn thấy kết nối nội bộ như `http://service-12:8080/orders`. Nếu resource server so sánh `htu` với URL nội bộ mà không hiểu external URL, proof hợp lệ có thể bị từ chối. Ngược lại, tin `X-Forwarded-Host` do client tự đặt có thể tạo lỗ hổng.

Thực hành:

- Xác định external scheme/host/port từ cấu hình proxy tin cậy.
- Chỉ tin forwarded headers từ proxy đã được xác thực và chuẩn hóa.
- Proxy ngoài cùng phải xóa forwarded headers do client tự gửi trước khi thêm giá trị của nó.
- So sánh `htu` theo quy tắc URI của RFC 9449, không tự viết quy tắc prefix lỏng.
- Không dùng query hoặc fragment trong `htu`; DPoP loại bỏ chúng theo chuẩn.
- Không tự động chuẩn hóa path theo cách làm hai URI khác nhau trở thành một nếu profile không cho phép.
- Test các trường hợp port mặc định, percent-encoding, path và proxy rewrite.

DPoP không ràng buộc query string hoặc request body. TLS vẫn bảo vệ toàn bộ HTTP request trên đường truyền; API vẫn cần kiểm tra query/body theo schema và authorization nghiệp vụ.

## 14. DPoP với refresh token

Nếu AS cấp refresh token cùng DPoP-bound access token, refresh token cũng cần được bảo vệ theo chính sách của AS. RFC 9449 khuyến nghị AS ràng buộc refresh token với DPoP key được dùng để lấy token. Khi refresh, client gửi DPoP proof mới đến token endpoint bằng cùng key đã ràng buộc.

Điều này giúp giảm khả năng attacker chỉ đánh cắp refresh token rồi dùng nó từ client khác. Tuy nhiên, refresh token rotation và reuse detection vẫn có vai trò riêng. DPoP key binding không thay thế rotation, expiry, revocation hoặc bảo vệ kho token.

Khi client mất key, nó không thể chứng minh possession cho refresh token đã ràng buộc. Không chuyển refresh token sang key mới bằng cách tự thay proof. Client cần authorization flow mới hoặc quy trình khôi phục do AS công bố.

## 15. DPoP với các grant và loại client

DPoP có thể được dùng trong nhiều luồng OAuth nếu AS hỗ trợ:

| Ngữ cảnh | Cách sử dụng |
|---|---|
| Authorization Code + PKCE | Client gửi `dpop_jkt` khi authorization request nếu AS hỗ trợ binding; dùng proof ở token endpoint |
| Refresh Token Grant | Gửi DPoP proof mới; AS xác minh key binding của refresh token theo policy |
| Client Credentials | Confidential client có thể dùng DPoP key để ràng buộc access token với workload |
| Mobile/native app | Lưu private key trong kho bảo mật của OS; dùng browser hệ thống cho đăng nhập |
| SPA/browser | Dùng Web Crypto nếu phù hợp, nhưng XSS cùng origin có thể gọi thao tác ký dù key không extractable |
| Backend service | Giữ key trong KMS/HSM hoặc secret store; phân quyền ký theo workload |

DPoP không biến public client thành confidential client. Mobile app/SPA vẫn không thể bảo vệ client secret dùng chung. DPoP chứng minh possession của một key; nó không tạo ra khả năng giữ secret theo nghĩa confidential client.

## 16. DPoP so với mTLS

DPoP và mTLS đều ràng buộc token với key material, nhưng hoạt động ở tầng khác nhau.

| Tiêu chí | DPoP | mTLS |
|---|---|---|
| Tầng hoạt động | HTTP/application layer | TLS layer |
| Bằng chứng | JWT proof ký cho từng request | Client certificate trong TLS handshake |
| Ràng buộc access token | JWK thumbprint trong `cnf.jkt` | Certificate thumbprint/confirmation theo profile mTLS |
| Client environment | Phù hợp với browser/native/service có thể ký proof | Cần quản lý client certificate và TLS stack |
| Reverse proxy | Cần giữ external URI/method context để xác minh proof | Cần bảo toàn/ủy quyền danh tính certificate qua TLS termination |
| Vận hành | Nonce, proof signing, replay cache và key lifecycle | PKI, certificate issuance, renewal và revocation |
| Giới hạn | Không bảo vệ query/body bằng proof; key/runtime bị chiếm vẫn rủi ro | Certificate/private key bị chiếm; TLS termination có thể làm mất binding |

Chọn theo kiến trúc và khả năng quản lý khóa. DPoP không phải bản thay thế hoàn toàn mTLS; một hệ thống có thể hỗ trợ cả hai cho các loại client khác nhau.

## 17. Các giới hạn và rủi ro còn lại

DPoP làm giảm rủi ro token bị đánh cắp riêng lẻ, nhưng không giải quyết mọi vấn đề:

- **Private key bị lộ:** attacker có token và key tương ứng có thể tạo proof hợp lệ.
- **Runtime compromise:** attacker có thể yêu cầu ứng dụng ký proof hoặc dùng key không extractable thông qua API ký.
- **XSS trong SPA:** script cùng origin có thể gọi Web Crypto để ký proof và gửi request bằng phiên người dùng.
- **Proof replay race:** nếu proof bị chặn trước khi đến server và replay cache yếu, attacker có thể thử gửi trước client thật.
- **Query/body không được ràng buộc:** `htu` bỏ query/fragment và DPoP không hash request body; TLS cùng validation API vẫn cần thiết.
- **URI/proxy mismatch:** cấu hình `htu` sai có thể làm từ chối request hợp lệ hoặc xác minh sai đích.
- **Nonce/replay cache outage:** nếu server bỏ qua kiểm tra khi cache lỗi, bảo vệ replay suy yếu.
- **Token vẫn cần authorization:** key possession không chứng minh subject có quyền đọc/sửa object cụ thể.
- **Token exfiltration trong runtime:** DPoP không ngăn malware sử dụng ứng dụng như một signing oracle.

Vì vậy vẫn cần TLS, XSS/CSRF protection, access token lifetime ngắn, audience restriction, scope tối thiểu, token revocation và object-level authorization.

## 18. Lỗi thường gặp khi triển khai DPoP

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Gửi DPoP-bound token bằng scheme `Bearer` | Resource server không nhận được proof binding theo đúng profile | Dùng `Authorization: DPoP` và header proof |
| Dùng lại cùng proof cho nhiều request | Replay có thể được chấp nhận nếu server không phát hiện | Sinh proof mới, `jti` mới cho từng request |
| Bỏ `ath` khi gọi API | Proof không được ràng buộc với access token cụ thể | Tính `ath` từ access token cho resource request |
| Không kiểm tra `cnf.jkt` | Token có thể được dùng với key khác | So sánh thumbprint proof với confirmation claim |
| Tin public JWK mà không xác minh chữ ký | Header bị sửa có thể làm giả proof | Xác minh chữ ký bằng public JWK và allowlist thuật toán |
| Chấp nhận `alg=none` hoặc HMAC không phù hợp | Proof giả có thể vượt xác minh | Chỉ cho thuật toán bất đối xứng được cấu hình |
| So sánh `htu` bằng prefix | URI khác có thể bị coi là cùng đích | So sánh theo quy tắc URI RFC 9449 |
| Tin `X-Forwarded-Host` từ client | Attacker có thể thao túng URI so sánh | Chỉ tin proxy được cấu hình và chuẩn hóa header |
| Bỏ kiểm tra `iat` | Proof cũ có thể được chấp nhận lâu | Giới hạn tuổi proof và đồng bộ đồng hồ |
| Không có replay cache phân tán | Proof có thể replay qua node khác | Shared replay store hoặc cơ chế nhất quán |
| Dùng nonce từ API A cho API B | Nonce sai server/context | Phân vùng nonce theo AS/resource server |
| Lưu private key trong source/binary | Key có thể bị trích xuất và dùng để giả mạo | OS secure storage, KMS/HSM và quyền ký tối thiểu |
| Cho rằng DPoP thay TLS | Dữ liệu request/body có thể bị nghe lén hoặc sửa | Bắt buộc HTTPS/TLS và xác minh chứng thư server |
| Cho rằng DPoP thay authorization | Client có key vẫn có thể yêu cầu object trái quyền | Kiểm tra scope, tenant, ACL và business policy |
| Tự đổi key nhưng giữ token cũ | Token không còn khớp `cnf.jkt` | Authorization/token issuance mới với key mới |

## 19. Ma trận kiểm thử DPoP

| Kịch bản | Kết quả mong đợi |
|---|---|
| Proof hợp lệ, key thumbprint khớp `cnf.jkt` | Tiếp tục kiểm tra scope và authorization |
| Access token bị đánh cắp nhưng không có private key | Không tạo được proof hợp lệ |
| Proof ký bằng key khác | Từ chối do thumbprint mismatch |
| `typ` không phải `dpop+jwt` | Từ chối proof |
| Thuật toán không nằm allowlist | Từ chối proof |
| `htm` sai method | Từ chối proof |
| `htu` sai URI | Từ chối proof |
| `ath` không khớp access token | Từ chối proof |
| `iat` quá cũ hoặc nằm trong tương lai ngoài skew | Từ chối proof |
| `jti` đã xuất hiện | Từ chối replay |
| Thiếu nonce khi server yêu cầu | Trả challenge `use_dpop_nonce` |
| Nonce sai hoặc hết hạn | Từ chối/challenge nonce mới theo policy |
| Dùng proof cũ cho request thứ hai | Từ chối replay |
| DPoP proof hợp lệ nhưng scope thiếu | Từ chối authorization, thường 403 |
| API phía sau proxy có external URI | `htu` được so sánh với external URI tin cậy đúng chuẩn |
| Replay cache unavailable | Không âm thầm bỏ kiểm tra bắt buộc |

Test cần bao gồm nhiều instance resource server, reverse proxy, token opaque/introspection nếu hỗ trợ, refresh token binding, key rotation và tình huống thiết bị mất khóa.

## 20. Checklist triển khai

- Client có tạo key pair riêng và bảo vệ private key phù hợp nền tảng không?
- DPoP proof có `typ=dpop+jwt`, thuật toán bất đối xứng được allowlist và public JWK đúng không?
- Private key có bị loại khỏi JWK/header/log không?
- Client có gửi `dpop_jkt` trong authorization request khi AS hỗ trợ binding code không?
- Token endpoint có xác minh proof và key binding trước khi phát hành token không?
- Access token có được phát hành với `token_type=DPoP` và confirmation `cnf.jkt` không?
- Resource request có dùng `Authorization: DPoP` cùng proof mới không?
- Proof có `htm`, `htu`, `iat`, `jti` và `ath` đúng không?
- Resource server có xác minh chữ ký, key thumbprint và `cnf.jkt` không?
- `htu` có được so sánh theo URI thực tế và cấu hình reverse proxy tin cậy không?
- Nonce challenge có được xử lý bằng proof mới và retry có giới hạn không?
- Replay detection có dùng `jti`, atomic insert và shared store giữa các instance không?
- Refresh token có được ràng buộc với DPoP key theo policy AS không?
- Client có xử lý key loss/rotation bằng authorization mới thay vì dùng token cũ với key mới không?
- TLS, audience, scope, object-level authorization và token lifetime vẫn được kiểm tra độc lập không?
- Browser/mobile có threat model cho XSS, malware, root/jailbreak và signing oracle không?
- Log có tránh token, proof nguyên vẹn, private key và nonce nhạy cảm không?
- Đã kiểm thử replay, wrong key, wrong `ath`, wrong `htu`, nonce, proxy và cache outage chưa?

## 21. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** định dạng DPoP proof, token binding, nonce, `ath`, `cnf.jkt` và quy trình xác minh.
- **OAuth 2.0 – RFC 6749:** authorization framework, token endpoint, access token và refresh token.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** bảo vệ authorization code; bổ sung cho DPoP trong native/public client.
- **JSON Web Key (JWK) – RFC 7517:** biểu diễn public key trong DPoP proof.
- **JSON Web Key Thumbprint – RFC 7638:** cách tính thumbprint của public JWK.
- **JSON Web Signature (JWS) – RFC 7515:** cấu trúc JWT có chữ ký và quy tắc xác minh.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ access token và public client.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** phương án sender-constrained khác dựa trên chứng thư TLS.

DPoP ràng buộc access token với public key của client và yêu cầu client ký proof cho từng HTTP request. Resource server xác minh proof, `ath`, method, URI, thời gian, nonce/replay và thumbprint khớp `cnf.jkt` trước khi xét quyền API. Cơ chế này làm token bị đánh cắp riêng lẻ khó sử dụng hơn, nhưng vẫn cần bảo vệ private key và runtime, dùng TLS, giới hạn audience/scope và kiểm tra quyền trên từng tài nguyên.
