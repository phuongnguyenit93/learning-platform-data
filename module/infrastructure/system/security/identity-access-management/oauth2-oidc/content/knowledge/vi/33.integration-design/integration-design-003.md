# Chọn thư viện giao thức và cấu hình xác minh

OAuth 2.0 và OpenID Connect có nhiều chi tiết dễ triển khai sai: authorization code exchange, PKCE, redirect URI, discovery metadata, JSON Web Signature (JWS), JSON Web Encryption (JWE), JWKS, issuer/audience validation, token introspection và key rotation. Ứng dụng nên dùng thư viện giao thức được duy trì và cấu hình theo profile đã thống nhất với Authorization Server/OpenID Provider (OP). Không tự viết thuật toán mật mã, JWT parser hoặc quy trình xác minh token từ các đoạn mã rời rạc.

Chọn thư viện cần bắt đầu từ vai trò của thành phần: OAuth/OIDC client khởi tạo login và xử lý callback; backend/BFF giữ client credential và token; Resource Server xác minh access token để bảo vệ API. Các vai trò có yêu cầu khác nhau. OIDC client phải xác minh ID token theo OpenID Connect Core; Resource Server phải xác minh access token theo profile mà Authorization Server phát hành, hoặc gọi introspection endpoint nếu token opaque. Decode JWT chỉ đọc được payload, không chứng minh chữ ký, issuer, audience hay thời hạn hợp lệ.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## 1. Bắt đầu từ vai trò và token profile

Trước khi chọn package hoặc SDK, hãy lập bản đồ trách nhiệm:

| Thành phần | Vai trò | Thư viện cần hỗ trợ | Đầu ra bảo mật cần có |
|---|---|---|---|
| Web/mobile/desktop OAuth client | Khởi tạo authorization request, callback, code exchange | OAuth 2.0 client; OIDC client nếu cần đăng nhập | Transaction binding, `state`, PKCE, OIDC `nonce`, redirect validation. |
| Backend-for-Frontend (BFF) | Confidential client, quản lý session và token server-side | OAuth/OIDC client phía server, HTTP/TLS client, secure session store | Client authentication, token storage, refresh/revocation và session lifecycle. |
| Resource Server/API | Bảo vệ tài nguyên | Access-token validator cho đúng token profile hoặc introspection client | Issuer, audience, signature/active status, lifetime, token type, scope và authorization. |
| Authorization Server/OP integration | Tin cậy issuer, endpoint, keys và metadata | Discovery/JWKS/JOSE support hoặc SDK provider | Metadata trust, key rotation, client registration và endpoint policy. |
| Service-to-service workload | Lấy token và gọi API | OAuth client credentials/workload identity; DPoP/mTLS nếu dùng | Client identity, audience, least privilege và sender constraint nếu được triển khai. |

Không chọn một thư viện chỉ vì nó có tên “JWT” hoặc “OAuth”. Cần xác định token là JWT access token theo RFC 9068, JWT theo profile riêng của provider, opaque access token cần introspection, hay ID token OIDC. Một validator tổng quát không mặc nhiên hiểu đúng mọi profile.

## 2. Tiêu chí chọn thư viện giao thức

Một thư viện phù hợp nên đáp ứng các tiêu chí sau:

1. **Đúng vai trò:** phân biệt OAuth client, OIDC relying party và Resource Server; không dùng ID-token validator thay access-token validator.
2. **Tuân thủ chuẩn:** hỗ trợ Authorization Code, PKCE `S256`, OIDC Discovery, ID Token Validation và các extension thực sự cần.
3. **Mặc định an toàn:** không tự chấp nhận thuật toán yếu, không bỏ qua `iss`/`aud`/`exp`, không tự downgrade khi validation thất bại.
4. **Quản lý khóa:** hỗ trợ JWKS, `kid`, cache có giới hạn, key rotation và refresh khi gặp key mới.
5. **TLS và HTTP:** xác minh chứng thư TLS, timeout, redirect policy, proxy behavior và giới hạn kích thước response.
6. **Kiểm thử:** có test vectors, negative tests, integration tests và khả năng kiểm thử issuer/keys giả lập.
7. **Duy trì:** có bản phát hành đều, quy trình xử lý CVE, security advisories, người bảo trì và lịch hỗ trợ rõ ràng.
8. **Tương thích:** hỗ trợ phiên bản protocol/provider, runtime và môi trường triển khai thực tế.
9. **Quan sát được:** phát metric và lỗi an toàn mà không log token, secret, authorization code hoặc private key.
10. **Có thể cấu hình rõ:** issuer, audience, algorithm allowlist, clock skew, JWKS/introspection timeout và policy được khai báo tường minh.

### Dấu hiệu nên loại thư viện

- Chỉ decode JWT mà không xác minh chữ ký.
- Tự chấp nhận `alg` lấy từ header token mà không có allowlist.
- Cho phép `alg=none` hoặc có đường fallback khi chữ ký sai.
- Không kiểm tra issuer hoặc audience.
- Chỉ hỗ trợ Implicit Flow cho browser app mới.
- Không hỗ trợ PKCE `S256` trong Authorization Code Flow.
- Dùng HTTP không xác minh TLS cho discovery/JWKS/token endpoint.
- Không có cơ chế cập nhật JWKS hoặc xử lý key rotation.
- Không có bản vá bảo mật hoặc dependency đã hết hỗ trợ.
- Khuyến khích tự viết parser/crypto để “tương thích nhanh” với provider.

## 3. Ưu tiên thư viện chuẩn hóa thay vì tự triển khai mật mã

Không tự viết các thành phần sau trong ứng dụng nghiệp vụ:

- JWT compact serialization parser và JWS/JWE verification.
- RSA, ECDSA, EdDSA, HMAC hoặc thuật toán key derivation.
- Xử lý certificate chain, TLS trust hoặc mTLS.
- PKCE challenge/verifier generator.
- OIDC ID Token Validation.
- JWKS parsing, `kid` selection và key rotation logic.
- Token introspection client và cache semantics.

Thư viện JOSE hoặc OAuth/OIDC có thể được dùng như nền tảng, nhưng phải được cấu hình theo profile đúng. Không nên chỉ gọi hàm `verify(token)` với một public key cố định nếu issuer xoay khóa, có nhiều issuer hoặc token chứa nhiều loại claim.

Một cách phân lớp hợp lý:

- Dùng OAuth/OIDC client library cho authorization flow, callback, state, nonce và PKCE.
- Dùng JOSE/JWT library đã được duy trì cho xác minh chữ ký và xử lý claim ở mức thấp khi cần.
- Dùng Resource Server middleware/library cho access-token profile và authorization policy.
- Dùng HTTP client có TLS verification, timeout, redirect policy và response size limit cho discovery, JWKS, token và introspection endpoints.

Nếu provider cung cấp SDK, kiểm tra SDK có dùng thư viện chuẩn bên dưới, cập nhật kịp thời và có thể cấu hình validation độc lập hay không. SDK tiện lợi không miễn trừ trách nhiệm xác định issuer, audience, token type và policy.

## 4. Discovery: chỉ tin issuer đã cấu hình trước

OpenID Connect Discovery cho phép client lấy metadata từ một issuer đã biết. Với issuer `https://id.example.test`, client có thể truy cập metadata endpoint được xác định theo OIDC Discovery, thường là:

```text
https://id.example.test/.well-known/openid-configuration
```

Metadata có thể công bố:

- `issuer` — định danh chính xác của OP.
- `authorization_endpoint` — endpoint bắt đầu authorization.
- `token_endpoint` — endpoint đổi code/refresh token.
- `jwks_uri` — nơi lấy public signing keys.
- `userinfo_endpoint` — endpoint UserInfo nếu được hỗ trợ.
- `revocation_endpoint` — endpoint thu hồi token nếu được hỗ trợ.
- `introspection_endpoint` — endpoint kiểm tra trạng thái token nếu được hỗ trợ.
- Các thuật toán ký, response mode, grant type và capability khác.

Client phải so khớp `issuer` trong metadata với issuer đã cấu hình. Không nhận issuer tùy ý từ query parameter, email domain hoặc header của request rồi tự động gọi discovery URL. Nếu attacker điều khiển issuer URL, ứng dụng có thể bị dẫn đến endpoint độc hại, gây SSRF hoặc gửi authorization code/token/credential đến server không tin cậy.

### Quy tắc tin cậy metadata

1. Lấy issuer từ cấu hình quản trị hoặc danh sách issuer đã được phê duyệt.
2. Dùng HTTPS và xác minh TLS certificate/hostname.
3. Lấy metadata từ well-known location theo quy tắc discovery tương ứng.
4. So khớp `issuer` trả về chính xác với issuer đã cấu hình; không chuẩn hóa tùy tiện dấu `/`, scheme hoặc path.
5. Kiểm tra endpoint URLs theo policy; không cho metadata tùy ý chuyển request đến loopback, private network hoặc host ngoài allowlist nếu kiến trúc không cho phép.
6. Lưu metadata gắn với issuer và thời hạn cache; không dùng chung metadata giữa các issuer.
7. Khi metadata thay đổi, audit thay đổi endpoint/key và áp dụng quy trình cập nhật có kiểm soát.

Không dùng `Host` header hoặc `X-Forwarded-Host` do request bên ngoài cung cấp làm issuer gốc. Issuer là định danh bảo mật, phải lấy từ trust configuration.

## 5. JWKS và xác minh chữ ký access token

Nếu Authorization Server phát hành JWT access token, Resource Server cần lấy public keys từ `jwks_uri` đáng tin cậy. JWT header thường có `kid` để chọn khóa phù hợp trong JWKS.

Quy trình tổng quát:

1. Chọn issuer từ cấu hình endpoint/API, không lấy issuer tùy ý từ token để mở URL.
2. Lấy metadata đã xác minh và `jwks_uri` thuộc issuer đó.
3. Lấy JWKS qua HTTPS, xác minh TLS và áp dụng timeout/response-size limits.
4. Chọn key phù hợp với `kid`, `kty`, `use`, `key_ops` và thuật toán được allowlist.
5. Xác minh chữ ký token bằng thư viện JOSE.
6. Kiểm tra claims theo access-token profile.
7. Kiểm tra scope/permission và quyền trên tài nguyên.

```mermaid
flowchart TD
    A[API request với access token] --> B[Chọn issuer từ trust configuration]
    B --> C[Discovery metadata đã xác minh]
    C --> D[JWKS cache theo issuer]
    D --> E{Có key phù hợp kid/alg?}
    E -- Không --> F[Refresh JWKS một lần có giới hạn]
    F --> G{Đã tìm thấy key tin cậy?}
    G -- Không --> X[Reject token]
    E -- Có --> H[Verify JWS signature]
    G -- Có --> H
    H --> I[Validate iss, aud, exp, nbf, typ và profile]
    I --> J{Token hợp lệ?}
    J -- Không --> X
    J -- Có --> K[Check scope và object authorization]
    K --> L[Cho phép hoặc từ chối API action]
```

### Không tin `kid` hoặc `jku` một cách mù quáng

- `kid` chỉ là hint chọn key trong JWKS đã tin cậy; không phải bằng chứng token hợp lệ.
- Không tải `jku` hoặc `x5u` tùy ý từ JWT header để lấy khóa. Điều đó có thể mở đường SSRF hoặc key substitution.
- Không chấp nhận key chỉ vì nó có cùng `kid`; phải lấy từ JWKS gắn với issuer đã cấu hình.
- Nếu nhiều key trùng `kid` hoặc không xác định được key phù hợp, từ chối token và ghi metric an toàn.
- Chọn thuật toán từ allowlist cấu hình; kiểm tra key type tương thích với thuật toán.

## 6. Cấu hình thuật toán và kiểm tra claim

Xác minh chữ ký thành công chưa đủ. Resource Server phải kiểm tra claim theo profile đã thống nhất.

| Claim/thuộc tính | Mục đích | Kiểm tra |
|---|---|---|
| `iss` | Issuer phát hành token | Khớp chính xác issuer đã cấu hình cho API. |
| `aud` | Resource nhận token | Có audience của API hiện tại; không chấp nhận token dành cho client/API khác. |
| `exp` | Thời điểm hết hạn | Token chưa hết hạn, áp dụng clock skew nhỏ có kiểm soát. |
| `nbf` | Thời điểm bắt đầu hiệu lực | Không chấp nhận token trước thời điểm này, trừ clock skew policy. |
| `iat` | Thời điểm phát hành | Kiểm tra hợp lý theo profile; có thể giới hạn token quá cũ nếu policy yêu cầu. |
| `jti` | Token identifier | Có thể dùng cho audit/denylist/replay controls theo kiến trúc; không tự nó chống replay. |
| `typ` | Loại JWT/token profile | Nếu profile quy định, yêu cầu đúng giá trị, ví dụ `at+jwt` theo RFC 9068. |
| `scope` hoặc permission claims | Quyền chức năng | Parse theo đúng format; kiểm tra từng scope/permission chính xác. |
| `cnf` | Confirmation/key binding | Bắt buộc kiểm tra proof/certificate nếu token là sender-constrained. |

Không áp dụng một danh sách claim máy móc cho mọi provider. Ví dụ `typ=at+jwt` áp dụng khi token theo JWT Access Token Profile RFC 9068; token theo profile khác có thể dùng quy tắc khác. Cấu hình phải ghi rõ profile được chấp nhận.

### Thuật toán

- Chỉ chấp nhận thuật toán được cấu hình và hỗ trợ theo provider contract.
- Không chấp nhận `alg=none`.
- Tránh algorithm confusion giữa HMAC và asymmetric keys; không dùng public key như shared HMAC secret.
- Không suy ra thuật toán tin cậy từ JWT header; header chỉ khai báo, policy phía server quyết định.
- Dùng key strength và algorithm theo baseline mật mã hiện hành của tổ chức.
- Khi provider đổi thuật toán, thực hiện thay đổi có kiểm soát và kiểm thử trước production.

## 7. Phân biệt ID token và access token validator

OIDC ID token và OAuth access token có mục đích, audience và quy tắc xác minh khác nhau.

| Tiêu chí | ID token | Access token |
|---|---|---|
| Người tiêu thụ | OIDC client/Relying Party | Resource Server/API |
| Mục đích | Chứng minh kết quả xác thực của End-User với client | Cấp quyền truy cập resource/API theo grant và policy |
| Audience | Thường là `client_id` của OIDC client | Resource/API hoặc audience được AS chỉ định |
| Claim đặc thù | `nonce`, `auth_time`, `acr`, `amr` tùy flow/claim request | `scope`, permission, `client_id`/`azp` hoặc claim theo access-token profile |
| Kiểm tra quan trọng | `iss`, `aud`, `exp`, chữ ký, `nonce` khi gửi, `azp` khi áp dụng | `iss`, `aud`, `exp`, chữ ký/introspection, token type/profile, scope/permission |
| Dùng để gọi API? | Không | Có, nếu đúng audience/resource và token profile |

Không dùng chung validator chỉ vì cả hai đều là JWT. Một ID token có chữ ký hợp lệ nhưng audience là SPA client vẫn không được API chấp nhận làm access token. Tương tự, access token không tự chứng minh người dùng đã đăng nhập theo OIDC.

### Kiểm tra ID token ở OIDC client

OIDC client cần xác minh chữ ký, `iss`, `aud`, `exp` và các claim bắt buộc theo OIDC Core. Nếu có nhiều audience, kiểm tra `azp` theo điều kiện đặc tả. Nếu authorization request gửi `nonce`, phải so khớp nonce trong ID token. Tùy flow và yêu cầu, kiểm tra `auth_time`, `at_hash`/`c_hash` hoặc các claim khác theo đặc tả tương ứng.

Không chấp nhận ID token chỉ vì decode được hoặc vì claim email trông hợp lệ. Phải xác minh toàn bộ token trước khi tạo session hoặc liên kết tài khoản.

## 8. Opaque access token và introspection

Không phải access token nào cũng là JWT. Opaque token thường là chuỗi không mang claims có thể tự xác minh ở Resource Server. Resource Server cần gọi introspection endpoint (RFC 7662) của Authorization Server hoặc dùng cơ chế xác minh khác được provider quy định.

Response introspection có thể chứa `active`, `iss`, `aud`, `exp`, `scope`, `client_id`, `sub` và các metadata khác theo profile/provider.

Resource Server cần:

- Gọi đúng introspection endpoint từ metadata/cấu hình tin cậy.
- Xác thực Resource Server với endpoint theo phương thức đã đăng ký.
- Gửi token qua HTTPS, không đưa token vào URL.
- Kiểm tra `active=true` và các claim cần thiết như issuer, audience, expiry, scope, subject/client.
- Cache kết quả chỉ trong thời gian ngắn phù hợp với yêu cầu revocation và rủi ro.
- Fail-closed khi không thể xác định token hợp lệ cho endpoint nhạy cảm.
- Không log token hoặc response chứa dữ liệu nhạy cảm.

Introspection giảm việc Resource Server phải biết cấu trúc token, nhưng thêm dependency runtime vào Authorization Server. TTL cache càng dài thì revocation càng chậm được phản ánh. Cần cân bằng availability, latency và thời gian thu hồi.

## 9. JWKS cache và key rotation

Authorization Server có thể xoay signing key. JWKS thường chứa nhiều public key trong giai đoạn chuyển tiếp để token cũ và token mới đều được xác minh.

Thiết kế cache nên:

- Cache theo issuer và `jwks_uri`, không dùng chung giữa issuer khác nhau.
- Tôn trọng HTTP cache headers trong giới hạn policy.
- Có TTL tối đa/minimum phù hợp; tránh tải JWKS ở mỗi request.
- Khi gặp `kid` chưa biết, refresh JWKS có giới hạn và chống request storm.
- Sau một lần refresh mà vẫn không tìm thấy key, từ chối token; không bỏ qua chữ ký.
- Hỗ trợ overlap giữa key cũ và mới theo thời hạn token và rotation schedule.
- Có cơ chế loại bỏ key bị thu hồi theo metadata/provider policy.
- Giới hạn kích thước JWKS và số lượng key để chống resource exhaustion.

Không refresh JWKS vô hạn mỗi khi attacker gửi JWT có `kid` ngẫu nhiên. Có thể dùng single-flight, negative cache ngắn cho unknown `kid`, rate limit và circuit breaker. Tuy nhiên, negative cache không được làm chậm việc nhận key mới hợp lệ quá lâu; TTL cần cân bằng rotation và DoS resistance.

### Khi `kid` chưa biết

1. Kiểm tra cache hiện tại theo issuer đã cấu hình.
2. Nếu chưa có key, yêu cầu một lần refresh JWKS có giới hạn.
3. Chờ các request đồng thời dùng chung một lần refresh.
4. Tìm lại key phù hợp và xác minh thuật toán/key type.
5. Nếu vẫn không có, từ chối token; phát metric `unknown_kid` không chứa token.

Không tải khóa từ URL do JWT header cung cấp và không dùng khóa gần giống từ issuer khác.

## 10. Cấu hình multi-issuer và multi-tenant

Ứng dụng có thể hỗ trợ nhiều issuer hoặc tenant. Đây là vùng dễ mắc lỗi nếu lấy issuer từ token rồi tự động tạo validator hoặc discovery URL.

Thiết kế an toàn:

- Duy trì registry issuer được quản trị và phê duyệt.
- Mỗi issuer có metadata, JWKS cache, algorithm allowlist, audience và client registration riêng.
- Chọn issuer theo route/tenant context đã xác thực hoặc transaction login đã lưu, không dựa vào claim chưa xác minh.
- Sau khi decode header/payload để tìm `iss`, chỉ dùng giá trị đó để tra cứu trong registry allowlist; không dùng để fetch discovery tùy ý.
- Xác minh `iss` khớp chính xác validator đã chọn.
- Không cho token của tenant A dùng audience hoặc key của tenant B.
- Khi onboarding issuer mới, yêu cầu review domain, metadata, endpoint, TLS, key, redirect URI và owner.

Nếu ứng dụng hỗ trợ “đăng nhập bằng domain/email”, domain chỉ có thể giúp tìm cấu hình issuer đã được quản trị; không tự chứng minh issuer đáng tin và không nên khiến server fetch URL do người dùng nhập. Cần chống SSRF, DNS rebinding, redirect đến private IP và metadata endpoint độc hại.

## 11. Cấu hình Authorization Code Flow và OIDC client

Một client web/BFF nên cấu hình rõ:

- Issuer cố định đã được phê duyệt.
- Client ID và client authentication method đúng registration.
- Redirect URI chính xác, không wildcard.
- Authorization Code Flow với PKCE `S256`.
- `state` ngẫu nhiên, ngắn hạn và ràng buộc với browser session/transaction.
- OIDC `nonce` ngẫu nhiên nếu yêu cầu OIDC authentication.
- Scope tối thiểu (`openid` và các scope cần thiết).
- Token endpoint, JWKS và các endpoint lấy từ metadata đã xác minh.
- TLS verification và timeout cho mọi endpoint.
- Session rotation sau login và secure cookie policy.
- Không log code, token, verifier, client secret hoặc cookie.

Public client như SPA/mobile không có client secret. Confidential client như BFF/backend phải giữ client credential ở server-side secret manager hoặc HSM/KMS theo phương thức xác thực đã đăng ký.

## 12. Cấu hình Resource Server

Resource Server nên khai báo cấu hình theo issuer/resource thay vì chỉ bật một cờ “JWT enabled”.

Một cấu hình logic có thể gồm:

```yaml
security:
  oauth:
    issuers:
      - issuer: https://id.example.test
        discovery: https://id.example.test/.well-known/openid-configuration
        accepted_access_token_profile: rfc9068
        audiences:
          - https://api.example.test
        signing_algorithms:
          - RS256
          - ES256
        jwks_cache_ttl_seconds: 300
        clock_skew_seconds: 30
        required_claims:
          - iss
          - aud
          - exp
```

Đây là cấu trúc minh họa, không phải schema cấu hình chuẩn. Tên field, thuật toán và TTL phải được chọn theo provider contract, baseline mật mã và mức rủi ro. Không sao chép nguyên cấu hình này mà không kiểm tra issuer thực tế, profile token, audience và algorithm được hỗ trợ.

### Các điểm phải cấu hình tường minh

- Issuer allowlist.
- Audience/resource allowlist.
- Token profile và loại token được chấp nhận.
- Algorithm allowlist và key type.
- JWKS URI lấy từ metadata đã xác minh.
- Clock skew nhỏ, có lý do.
- Required claims và validation rules.
- Scope/permission mapping.
- DPoP/mTLS requirements nếu token sender-constrained.
- Cache TTL, introspection timeout và fail behavior.

## 13. Xử lý lỗi và fail-closed

| Tình huống | Hành vi nên có |
|---|---|
| Chữ ký sai hoặc không có key tin cậy | Từ chối token; không fallback sang decode-only. |
| Issuer không nằm trong allowlist | Từ chối; không tự discovery issuer mới. |
| Audience không dành cho API hiện tại | Từ chối token. |
| Token hết hạn hoặc chưa đến `nbf` | Từ chối theo clock policy. |
| `kid` không tìm thấy sau refresh JWKS | Từ chối và phát metric; không dùng key của issuer khác. |
| JWKS endpoint tạm thời unavailable | Có thể dùng key cache còn hiệu lực theo policy; nếu không có key tin cậy thì từ chối. |
| Introspection endpoint unavailable | Fail-closed cho API nhạy cảm; trả lỗi hạ tầng phù hợp, không mặc định `active=true`. |
| ID token được gửi đến Resource Server | Từ chối sai token type/audience. |
| Access token thiếu scope | Từ chối quyền; không refresh để tự mở rộng scope. |
| Token có `alg` ngoài allowlist | Từ chối; không tự chuyển thuật toán. |
| Discovery metadata đổi issuer | Từ chối metadata không khớp; cần quy trình quản trị thay đổi. |

Fail-closed không đồng nghĩa mọi lỗi phải trả cùng mã HTTP. Token không hợp lệ thường dẫn đến `401`; token hợp lệ nhưng thiếu quyền thường dẫn đến `403`; lỗi dependency có thể là `503`. Không trả chi tiết nội bộ như key ID nhạy cảm, endpoint secret hoặc token parsing stack trace cho client.

## 14. HTTP client cho discovery, JWKS và introspection

Các endpoint metadata/keys là một phần trust chain. HTTP client dùng để gọi chúng cần:

- TLS certificate and hostname verification luôn bật.
- Timeout kết nối, đọc và tổng thời gian request.
- Giới hạn redirect; không tự theo redirect sang host không được phê duyệt.
- Giới hạn response body và số lượng key.
- Kiểm soát DNS resolution và chặn loopback/private/link-local destinations khi có nguy cơ SSRF.
- Proxy configuration rõ ràng; không để proxy môi trường không tin cậy thay đổi trust path.
- Retry có giới hạn và backoff; không retry vô hạn khi issuer/key endpoint lỗi.
- Circuit breaker/metrics cho dependency quan trọng.
- Không log query/body có token, client assertion hoặc secret.

Không dùng `verify=false`, `insecureSkipVerify` hoặc chế độ bỏ xác minh TLS để “khắc phục” lỗi certificate trong production. Sửa trust store, hostname hoặc chain theo đúng certificate authority.

## 15. Quan sát và vận hành an toàn

Metric/log hữu ích gồm:

- Số token bị từ chối theo nhóm lý do: signature, issuer, audience, expiry, unknown key, token type.
- JWKS refresh success/failure, cache hit/miss, unknown `kid` và thời gian fetch.
- Introspection latency, timeout, inactive response và cache age.
- Discovery metadata refresh và thay đổi endpoint/key.
- Client callback errors, state mismatch, PKCE failure và nonce mismatch.
- Certificate/TLS validation failures nếu dùng mTLS/DPoP sender constraint.
- Thời gian phản ánh revocation theo TTL cache.

Không log raw access token, refresh token, ID token, authorization code, PKCE verifier, client secret, private key hoặc full introspection response. Nếu cần correlation, dùng request ID và fingerprint đã được thiết kế để không cho phép replay hoặc lộ credential.

## 16. Ma trận kiểm thử xác minh token

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| JWT access token có chữ ký đúng, issuer/audience/profile đúng | Chấp nhận nếu scope và authorization cũng đạt. |
| JWT bị sửa một byte payload/signature | Từ chối chữ ký. |
| `alg=none` hoặc thuật toán ngoài allowlist | Từ chối. |
| Token từ issuer khác nhưng có cùng `kid` | Từ chối; không dùng key cross-issuer. |
| `iss` gần giống nhưng không chính xác | Từ chối. |
| Audience là client ID thay vì API audience | Resource Server từ chối. |
| Token hết hạn hoặc `nbf` ở tương lai | Từ chối theo clock skew đã cấu hình. |
| `kid` mới sau key rotation | Refresh JWKS có giới hạn, xác minh bằng key mới nếu trusted. |
| `kid` giả ngẫu nhiên liên tục | Không tạo request storm; từ chối và rate-limit refresh. |
| JWKS endpoint trả redirect đến host khác | Không theo redirect nếu host không được trust/allowlist. |
| Discovery trả issuer khác issuer cấu hình | Từ chối metadata. |
| ID token được dùng làm access token | Từ chối sai audience/profile. |
| Opaque token active qua introspection | Chấp nhận nếu issuer, audience, expiry, scope và policy hợp lệ. |
| Opaque token inactive | Từ chối. |
| Introspection unavailable | Fail-closed theo policy; không tự chấp nhận token. |
| Token thiếu scope cần thiết | `403` hoặc phản hồi quyền phù hợp; không thực hiện side effect. |
| Token DPoP/mTLS-bound nhưng thiếu proof/certificate binding | Từ chối. |
| Token chứa dữ liệu lạ/oversized JWT/JWKS | Từ chối an toàn, không gây resource exhaustion. |

## 17. Checklist trước production

- [ ] Đã xác định vai trò OAuth client, OIDC client, BFF và Resource Server.
- [ ] Đã ghi rõ token profile: ID token, JWT access token hay opaque token.
- [ ] Thư viện có maintainer, release/security policy và hỗ trợ chuẩn cần thiết.
- [ ] Không tự triển khai parser, crypto, PKCE hoặc ID-token validation.
- [ ] Issuer lấy từ trust configuration; discovery metadata được so khớp chính xác.
- [ ] Discovery/JWKS/token/introspection endpoints dùng HTTPS và TLS verification.
- [ ] Redirect, DNS, response size, timeout và SSRF được kiểm soát.
- [ ] Algorithm allowlist, key type và token profile được cấu hình rõ.
- [ ] Resource Server kiểm tra `iss`, `aud`, `exp`, `nbf` và claims theo profile.
- [ ] ID token validator tách biệt access token validator.
- [ ] JWKS cache, unknown `kid`, key rotation và refresh storm được xử lý.
- [ ] Opaque token dùng introspection với authentication, TTL và fail behavior rõ.
- [ ] Scope/permission được kiểm tra chính xác; object-level authorization vẫn được thực hiện.
- [ ] DPoP/mTLS binding được kiểm tra nếu token yêu cầu sender constraint.
- [ ] Không log token, code, verifier, secret hoặc private key.
- [ ] Có negative tests, key rotation tests, outage tests và dependency/CVE monitoring.

## 18. Ghi nhớ

Chọn thư viện theo vai trò và token profile, không chỉ theo tên sản phẩm. OAuth/OIDC client xử lý authorization flow, state, PKCE, nonce và callback; OIDC client xác minh ID token; Resource Server xác minh access token theo JWT profile hoặc introspection. Issuer phải lấy từ cấu hình tin cậy, discovery metadata phải khớp chính xác, JWKS phải gắn với đúng issuer và được cache/refresh có giới hạn. Xác minh chữ ký phải đi cùng algorithm allowlist, issuer, audience, thời hạn, token type và claims theo profile. Không dùng chung ID-token validator cho access token, không chỉ decode JWT, không tải `jku` tùy ý và không fallback khi validation thất bại. Thư viện cần được duy trì, có kiểm thử và quy trình xử lý CVE; HTTP client phải xác minh TLS, giới hạn redirect/timeout/response và chống SSRF. Resource Server vẫn kiểm tra scope, sender constraint và quyền trên từng tài nguyên sau khi token hợp lệ.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 7515 — *JSON Web Signature (JWS)*.
- RFC 7517 — *JSON Web Key (JWK)*.
- RFC 7519 — *JSON Web Token (JWT)*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — Discovery, ID Token Validation và UserInfo.
- OpenID Connect Discovery 1.0 — Provider metadata và issuer validation.
- OWASP Cheat Sheet Series — OAuth 2.0 Cheat Sheet và TLS Cheat Sheet.
