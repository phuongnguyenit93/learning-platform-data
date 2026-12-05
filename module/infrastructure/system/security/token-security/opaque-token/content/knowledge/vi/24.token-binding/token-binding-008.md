# Tương thích client khi triển khai token binding cho opaque access token

> **Chương:** Token binding
> **Bài học:** Tương thích client
> **Phạm vi:** OAuth 2.0 sử dụng opaque access token; Authorization Server (AS), Resource Server (RS) và Token Introspection theo RFC 7662. Bài tập trung vào việc các loại OAuth client có thể tương tác an toàn với token ràng buộc người trình bằng DPoP hoặc mTLS ra sao.
> **Mục tiêu:** Đánh giá khả năng hỗ trợ của SPA, mobile, CLI, BFF và backend; phân biệt DPoP/mTLS, client authentication và bearer token; xử lý proof, nonce, certificate, HTTP proxy, refresh token, migration và lỗi tương thích mà không tạo đường hạ cấp bảo mật.

## 1. Vì sao token binding đặt ra bài toán tương thích client?

Trong OAuth 2.0, ứng dụng thường nhận opaque access token và gửi đến RS:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

RS hỏi AS qua introspection, kiểm `active`, `aud`, `scope`, `exp` và quyền đối tượng. Tuy nhiên, nếu attacker lấy được raw bearer token đang hiệu lực, họ có thể thử trình lại token đó. **Token binding** giúp giảm khả năng dùng lại credential bị sao chép bằng cách buộc người trình chứng minh **sở hữu một khóa/chứng chỉ mà token được ràng buộc**.

Một client hỗ trợ sender-constrained token phải làm nhiều hơn việc đổi tên HTTP header:

- Tạo hoặc có quyền sử dụng private key/certificate phù hợp.
- Lấy access token đã được AS gắn đúng public key/cert.
- Tạo proof ký cho từng request nếu chọn DPoP, hoặc thiết lập TLS client authentication nếu chọn mTLS.
- Giữ key/cert ổn định trong vòng đời token, refresh token và session.
- Xử lý nonce, proof replay, redirect, proxy, browser CORS và certificate rotation.
- Đảm bảo server thực thi binding cho **mọi request dùng token bị ràng buộc**.

**Tương thích client chỉ đạt khi AS phát đúng token, client trình đúng bằng chứng, và RS kiểm đúng bằng chứng.** Một SDK tự nhận hỗ trợ DPoP nhưng RS bỏ kiểm binding thì vẫn không đạt mục tiêu bảo mật.

## 2. Bốn khái niệm không được nhầm

| Khái niệm | Nghĩa | Hậu quả khi credential bị lộ |
| --- | --- | --- |
| **Bearer token** | Ai có token hợp lệ có thể trình nó để yêu cầu quyền | Bản sao có thể bị replay khi token còn hiệu lực |
| **Opaque token** | Chuỗi không tự công bố claim để RS đọc; thường tra AS để xác minh | Có thể là bearer **hoặc** sender-constrained |
| **Sender-constrained token** | Token gắn với khóa/chứng chỉ mà bên trình phải chứng minh sở hữu | Bản sao token đơn thuần thường không đủ |
| **Client authentication** | Chứng minh danh tính OAuth client trước AS khi cần | Không tự chứng minh người trình từng access token tại RS |

Ví dụ:

```text
Opaque bearer T:
  AS lưu HMAC(T) -> active, audience=Orders, scope=orders:read.
  RS chỉ yêu cầu Bearer T và kiểm metadata.

Opaque DPoP-bound T:
  AS lưu HMAC(T) -> active, audience=Orders, cnf.jkt=thumbprint(K).
  RS yêu cầu T + DPoP proof ký bằng K; kiểm proof cùng metadata.

Opaque mTLS-bound T:
  AS lưu HMAC(T) -> active, cnf.x5t#S256=thumbprint(CertA).
  RS yêu cầu T + chứng cứ client đang dùng CertA trên kết nối tin cậy.
```

JWT access token cũng có thể là bearer hoặc sender-constrained. **Định dạng opaque/JWT và cơ chế chứng minh người trình là hai trục độc lập.**

## 3. Chuẩn và thuật ngữ cần đối chiếu

Các chuẩn quan trọng:

- [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749.html) mô tả các thành phần, grant, access token và client authentication.
- [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) mô tả Bearer token trong HTTP.
- [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) cho phép RS lấy trạng thái/metadata opaque token qua introspection.
- [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html) mô tả OAuth mTLS client authentication và certificate-bound access token.
- [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449.html) mô tả DPoP, proof JWT, `cnf.jkt`, `ath`, `jti` và nonce.
- [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) tập hợp các khuyến nghị bảo mật OAuth 2.0 hiện đại.
- [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707.html) giúp xác định protected resource/audience.

**Lưu ý thuật ngữ:** tồn tại họ RFC **TLS Token Binding** lịch sử (như RFC 8471–8473). Đây là một giao thức cụ thể khác; việc trình duyệt hoặc TLS stack hỗ trợ một tính năng có tên Token Binding **không đồng nghĩa** client hỗ trợ DPoP hoặc OAuth mTLS-bound tokens. Bài này dùng token binding theo nghĩa rộng hơn là **sender constraint trong OAuth**.

## 4. Ba ranh giới phải cùng tương thích

```mermaid
flowchart LR
    C[Client có khóa K] -->|Token request + DPoP proof| AS[Authorization Server]
    AS -->|Opaque T bound to K| C
    C -->|T + proof cho resource request| G[Gateway]
    G --> RS[Orders Resource Server]
    RS -->|Introspection opaque T| AS
    AS -->|active, aud, scope, cnf.jkt| RS
    RS --> V{Verify proof + token + quyền}
    V -->|Pass| OK[Cho phép]
    V -->|Fail| NO[Từ chối]
```

Ba ranh giới:

1. **Client–AS:** token endpoint có nhận proof/mTLS certificate phù hợp không, AS có phát token bound đúng khóa không?
2. **Client–RS:** client SDK có gửi token kèm proof hoặc kết nối mTLS cần thiết không?
3. **RS–AS:** introspection có cung cấp confirmation metadata mà RS tin cậy và hiểu đúng không?

**Bật một phía là chưa đủ.** AS cấp `cnf.jkt` mà RS không kiểm thì binding bị bỏ qua. RS đòi DPoP nhưng client không biết ký proof sẽ lỗi. TLS termination có thể làm RS không còn quan sát được client certificate thật.

## 5. Ma trận tương thích theo loại client

| Loại client | DPoP | mTLS-bound token | Vấn đề thực tế |
| --- | --- | --- | --- |
| **SPA trong browser** | Khả thi với Web Crypto + JOSE | Thường bất tiện khi quản lý chứng chỉ client | XSS, CORS, nonce và key persistence |
| **Mobile native** | Khả thi qua keystore/keychain | Có thể, tùy nền tảng/SDK | Key bị mất khi đổi máy, phiên app |
| **Desktop/CLI** | Khả thi nếu quản lý key per profile | Khả thi trên thiết bị được quản lý | File permission, OS credential store, proxy |
| **Backend/BFF** | Khả thi, dễ kiểm soát SDK/key | Khả thi với client TLS stack | Session, multi-replica và certificate rotation |
| **Microservice/daemon** | Khả thi | Thường thuận lợi khi có PKI/workload identity | Service mesh, cert forwarding và key rotation |
| **Đối tác API** | Tùy SDK và thuật toán JOSE | Tùy PKI/trust giữa tổ chức | Registration, onboarding và contract |
| **SDK/thiết bị cũ** | Có thể không có thư viện đủ mới | Có thể không quản lý được mTLS client cert | Migration hoặc giới hạn quyền legacy |

Không nên khẳng định DPoP/mTLS là “tốt nhất” cho mọi loại client. **Mức tương thích phụ thuộc khả năng crypto, môi trường runtime, cách mạng truyền request và chính sách của AS/RS.**

Một client là **public** dù nó chạy trên mobile hay desktop vẫn không thể được coi confidential chỉ vì có một key ký DPoP. DPoP không thay `client_secret`, `private_key_jwt` hoặc PKCE ở những nơi phương thức khác vẫn cần.

## 6. SPA browser: DPoP và Web Crypto

Một SPA có thể dùng **Web Crypto API** để tạo cặp khóa bất đối xứng và ký DPoP proof khi browser/SDK hỗ trợ thuật toán của AS.

Yêu cầu:

- Tạo private/public key bằng API mật mã an toàn.
- Không đưa raw private key vào source bundle, local log hoặc response API.
- Public JWK trong proof không chứa phần private.
- Ký proof có `htm`, `htu`, `iat`, `jti` và `ath` khi dùng access token.
- Quản lý nonce theo AS/RS, không dùng một nonce chung.
- Chọn đúng scheme `Authorization: DPoP` cho DPoP token.
- Bảo vệ session và refresh token theo mô hình OAuth của browser.

Một `CryptoKey` có `extractable=false` giúp ngăn việc xuất raw key qua API hỗ trợ. **Nhưng nó không ngăn XSS đang chạy trong cùng origin gọi hàm ký proof hoặc gửi request nhân danh người dùng.** Cần CSP, dependency hygiene, output encoding, Trusted Types khi phù hợp và bảo vệ các API nhạy cảm.

### Key persistence là quyết định kiến trúc

Nếu key bị tạo mới mỗi lần reload, một opaque token T đã bound với key K1 sẽ bị từ chối khi client ký bằng K2. Phải thiết kế rõ lifetime: một tab, một phiên browser, một đăng nhập hay một thiết bị? Nếu key không còn, cần token mới qua grant hợp lệ hoặc authorization lại, **không bỏ kiểm binding**.

## 7. SPA browser: CORS và header nonce

DPoP sử dụng HTTP header `DPoP` và thông thường thêm `Authorization` ở RS. Khi cross-origin, browser có thể gửi **CORS preflight**.

Ví dụ response cho preflight từ Orders API:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.com
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, DPoP, Content-Type
Vary: Origin
```

Nếu AS/RS challenge nonce, JavaScript cần đọc header `DPoP-Nonce`:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <nonce-generated-by-RS>
Access-Control-Allow-Origin: https://shop.example.com
Access-Control-Expose-Headers: DPoP-Nonce, WWW-Authenticate
Cache-Control: no-store
Vary: Origin
```

Các header chỉ minh họa, phải phù hợp allowlist origin, credentials/cookie policy và cách server trả `OPTIONS`. **Không mở CORS bừa bãi để sửa lỗi proof.** CORS không là bằng chứng xác thực client.

Hai lỗi hay gặp:

1. `DPoP` không nằm trong `Access-Control-Allow-Headers` → browser chặn request trước khi RS kiểm proof.
2. `DPoP-Nonce` không được expose → browser không đọc được nonce mà server trả, khiến SDK retry thất bại.

## 8. BFF: để backend thực hiện DPoP/mTLS thay browser

**Backend for Frontend** có thể giữ access/refresh token và key/cert phía server; browser chỉ dùng một session cookie được bảo vệ.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant F as BFF
    participant S as Token + Key Store
    participant RS as Orders API
    participant AS as Authorization Server
    B->>F: GET /my/orders + session cookie
    F->>S: Lấy token T và key K của phiên
    F->>RS: Authorization: DPoP T + proof ký bằng K
    RS->>AS: Introspect opaque T
    AS-->>RS: active=true, cnf.jkt, aud, scope
    RS->>RS: Verify binding, expiry, owner/tenant
    RS-->>F: Orders response
    F-->>B: Dữ liệu theo session
```

Lợi ích tương thích: browser không phải có DPoP SDK riêng nếu mọi yêu cầu được BFF proxy. Backend có thể dùng secret manager/KMS hoặc mTLS certificate được quản lý tập trung.

Đánh đổi:

- BFF trở thành nơi có quyền ký proof và sử dụng bearer credential; phải bảo vệ runtime.
- Browser session cookie cần `HttpOnly`, `Secure`, `SameSite` và chống CSRF phù hợp.
- Khi BFF có nhiều replica, cần quản lý key reference và token phiên nhất quán.
- Token T bound với K1 không thể được replica ký bằng K2 và vẫn được RS chấp nhận.
- Refresh token rotation cần lock/single-flight và cập nhật token + key reference an toàn.

Nếu browser gọi API ngoài BFF trực tiếp, browser lại cần tự trình proof; không được mặc định BFF có thể ký thay một request không đi qua nó.

## 9. Mobile native: OS keystore, khôi phục app và đổi thiết bị

Ứng dụng Android/iOS có thể dùng OS keystore/keychain hoặc phần cứng bảo vệ khóa khi có API và thuật toán phù hợp.

Kiểm:

- Key có persist qua app restart/update không?
- App có ký được thuật toán DPoP AS chấp nhận không?
- Token có còn dùng được sau khi người dùng khôi phục backup sang máy mới không?
- Khóa có bị vô hiệu khi thay khóa màn hình/biometric không?
- Nếu key không exportable, việc chuyển thiết bị phải dùng authorization mới?
- Refresh token bound key cũ có bị trình sai sau khi mất key không?
- Root/jailbreak có cho attacker điều khiển runtime ký proof không?

**Không chuyển binding sang khóa mới chỉ vì `client_id` và `sub` không đổi.** Binding xác định khóa/chứng chỉ, không phải chỉ ứng dụng hay user ID.

DPoP không thay luồng **authorization code + PKCE** khi public mobile client cần bảo vệ authorization code. Đây là hai lớp bảo vệ khác nhau.

## 10. Desktop/CLI: nhiều profile và process song song

CLI có thể chạy dưới tài khoản người dùng thường, nhiều profile và nhiều process.

Ví dụ:

```text
Profile work:
  issuer = https://auth.example.com
  token T-work bound to key K-work

Profile personal:
  issuer = https://auth.example.org
  token T-personal bound to key K-personal
```

Một SDK đúng phải:

- Lưu key/token theo **issuer + profile + registration**.
- Không tái sử dụng proof JWT cũ giữa hai request.
- Mỗi request có `jti` riêng; quản lý nonce theo receiver.
- Không ghi raw key vào file dễ đọc/backup không bảo vệ.
- Không in token/proof ở chế độ verbose/error debug.
- Khi chuyển profile, không gửi token bound K-work với K-personal.
- Khi xóa credential, biết token/grant nào cần revoke theo policy.

mTLS có thể dùng được nếu TLS client library nạp cert/private key phù hợp, nhưng proxy hoặc trust store của từng OS có thể tạo sai khác đáng kể. Cần test trên nền tảng thật thay vì chỉ chạy một bản Linux trong CI.

## 11. Service-to-service: DPoP hay mTLS?

Backend và daemon có khả năng giữ key/cert tốt hơn public client, nhưng lựa chọn còn phụ thuộc kiến trúc mạng.

**DPoP:**

- Proof được ký ở tầng HTTP, có `htm`/`htu` và `ath`.
- Gateway phải chuyển tiếp header `DPoP` và giữ canonical URI đúng.
- Hỗ trợ các ngôn ngữ có thư viện JOSE/crypto phù hợp.
- Quản lý proof replay, nonce và clock skew.

**mTLS:**

- Client chứng minh private key khi TLS handshake.
- Yêu cầu provisioning/renewal certificate, trust chain và đúng client TLS stack.
- RS phải có bằng chứng tin cậy về **peer certificate của client thật**.
- Service mesh/gateway có thể giúp, nhưng cũng có thể thay cert giữa các hop.

Môi trường đã có workload PKI và đường TLS được kiểm soát có thể dùng mTLS hiệu quả. Môi trường đa SDK/HTTP gateway phức tạp có thể thấy DPoP phù hợp hơn. Không quyết định chỉ vì “đã bật HTTPS”.

## 12. DPoP và mTLS: điều gì thay đổi ở client?

| Đặc tính | DPoP (RFC 9449) | mTLS certificate-bound (RFC 8705) |
| --- | --- | --- |
| Bằng chứng | JWT proof có chữ ký ở HTTP | Private key possession trong TLS handshake |
| Phần client phải tích hợp | JOSE/JWS, nonce, request hook | TLS client cert/key và certificate lifecycle |
| Access token tại RS | `Authorization: DPoP <T>` | Thường `Authorization: Bearer <T>` **kèm mTLS binding** |
| Confirmation metadata | `cnf.jkt` | `cnf.x5t#S256` |
| RS phải kiểm | Signature, URI/method, `ath`, proof freshness, key binding | Peer client cert và thumbprint binding |
| Browser SPA | Dễ tích hợp hơn nếu Web Crypto/CORS đúng | Khó điều khiển client certificate ở browser thông thường |
| Gateway risk | Header rewrite, `htu` mismatch | TLS termination, client cert propagation |
| Đổi khóa/chứng chỉ | Token bound key cũ không tự đổi | Token bound cert cũ không tự đổi |
| Có thể dùng client authentication riêng? | **Có**, DPoP không tự thay confidential client auth | **Có**, mTLS có thể dùng để xác thực client và/hoặc bind access token |

**Bẫy quan trọng:** mTLS-bound token vẫn có thể dùng HTTP Bearer scheme. Điều đó **không** cho phép RS bỏ kiểm chứng chỉ. Ngược lại, DPoP-bound token dùng scheme `DPoP`, không được lặng lẽ chuyển thành bearer khi SDK không hiểu proof.

## 13. Khả năng hỗ trợ tại Authorization Server

Trước khi viết client, kiểm:

1. AS có cấp DPoP-bound access token không?
2. AS chấp nhận các JWS signing algorithms nào?
3. AS có yêu cầu server-provided nonce không?
4. AS có trả `token_type=DPoP` khi cấp DPoP-bound token không?
5. AS có hỗ trợ mTLS client authentication và/hoặc certificate-bound token không?
6. Client registration có buộc phương thức sender constraint cho những grant nào?
7. Refresh token được ràng buộc ra sao?
8. AS có xuất `cnf` metadata qua introspection cho đúng RS không?
9. AS có hỗ trợ resource/audience/scope cần thiết không?
10. Nếu client xin DPoP nhưng request thiếu proof, AS từ chối hay tự phát bearer? Quy tắc này phải rõ và không cho downgrade trái chính sách.

### Discovery metadata DPoP

RFC 9449 định nghĩa AS metadata `dpop_signing_alg_values_supported`. Ví dụ minh họa:

```json
{
  "issuer": "https://auth.example.com",
  "token_endpoint": "https://auth.example.com/oauth/token",
  "dpop_signing_alg_values_supported": ["ES256", "PS256"]
}
```

Không giả định mọi AS có hai thuật toán này; đây là một ví dụ. Client phải dùng thuật toán **cả AS và crypto runtime cùng hỗ trợ**, không dùng `alg=none` hoặc tự động chuyển sang thuật toán yếu.

**Metadata quảng bá capability không tự thay registration policy**. Một AS hỗ trợ DPoP nói chung không nghĩa mọi client/RS được phép chọn giữa token bound và bearer theo ý mình.

## 14. Client registration: tách client auth và sender constraint

Ví dụ policy logic:

```text
storefront-spa:
  client type = public
  grant = authorization_code
  PKCE = required
  access token = DPoP required

orders-bff:
  client type = confidential
  client authentication = private_key_jwt
  access token = DPoP required

payment-worker:
  client type = confidential
  client authentication = mTLS
  access token = mTLS certificate-bound required

legacy-reporting-client:
  temporary bearer under approved scope/audience/TTL
  migration deadline = configured
```

Đây không phải syntax registration chuẩn cho mọi AS. Cần phân biệt:

- **Client auth:** client chứng minh danh tính với AS theo registration.
- **Sender constraint:** chứng minh bên trình access token tới RS sở hữu key/cert.
- **PKCE:** bảo vệ authorization code exchange.
- **Audience/scope:** xác định tài nguyên được nhận token và hành động được phép.

Một confidential client có thể dùng `private_key_jwt` để xác thực token endpoint và **một khóa DPoP khác** để ràng buộc access token. Không tự dùng chung private key cho hai mục đích nếu chưa có policy, key management và threat model rõ.

## 15. Token request DPoP

Để xin DPoP-bound access token, client tạo một **DPoP proof JWT đã ký** cho token endpoint và gửi trong header `DPoP`:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-DPoP-proof-JWT>

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Forders
```

Payload trước khi ký có thể như:

```json
{
  "jti": "unique-proof-identifier",
  "htm": "POST",
  "htu": "https://auth.example.com/oauth/token",
  "iat": 1893492000
}
```

JOSE protected header phải có thông tin theo RFC 9449, chẳng hạn:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-x-coordinate>",
    "y": "<public-y-coordinate>"
  }
}
```

**Đây là các thành phần minh họa, không phải proof JWT hoàn chỉnh.** Client phải ký và serialize đúng bằng thư viện JOSE. Public JWK **không được chứa private key**.

AS còn phải xác thực client khi grant yêu cầu, kiểm quyền cấp scope/resource và lưu public key thumbprint gắn với token. **DPoP proof không tự cấp quyền cho client.**

## 16. Token response và `token_type`: bẫy SDK Bearer-only

Khi AS cấp DPoP-bound token:

```json
{
  "access_token": "<opaque-DPoP-bound-token>",
  "token_type": "DPoP",
  "expires_in": 900,
  "scope": "orders:read"
}
```

Client phải nhận ra `token_type=DPoP` và gửi resource request theo dạng:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <opaque-DPoP-bound-token>
DPoP: <fresh-signed-proof-JWT>
```

Một SDK cũ có thể luôn dùng:

```javascript
headers: {
  Authorization: "Bearer " + accessToken
}
```

Với token DPoP, hành vi này **sai giao thức**. Không sửa ở RS bằng cách cho DPoP token đi qua đường Bearer fallback; phải nâng cấp SDK hoặc sử dụng một OAuth client library có hỗ trợ DPoP đúng.

**Đừng đoán loại token từ chiều dài, prefix hay ký tự opaque token.** AS phát token type, còn RS có policy/binding metadata từ nguồn tin cậy.

## 17. DPoP proof cho resource request và `ath`

Proof cho resource request phải có những điều kiện độc lập:

```json
{
  "jti": "new-id-for-this-request",
  "htm": "GET",
  "htu": "https://api.example.com/orders/123",
  "iat": 1893492060,
  "ath": "<base64url-sha256-of-raw-opaque-access-token>",
  "nonce": "<RS-issued-nonce-if-required>"
}
```

RS xác minh:

1. JWT/JWS signature hợp lệ và header `typ`, `alg`, `jwk` phù hợp.
2. `htm` khớp method, `htu` khớp public target URI theo RFC 9449.
3. `iat` và nonce đủ mới theo policy.
4. `jti` được tạo riêng cho proof và chống replay theo cơ chế server hỗ trợ.
5. `ath` bằng SHA-256 của **raw access token T** đã được trình, Base64URL không padding.
6. Public-key thumbprint của proof khớp `cnf.jkt` gắn trong token.
7. Opaque token active, issuer/audience/scope/expiry đúng và quyền nghiệp vụ đủ.

Proof hợp lệ **không có nghĩa token hợp lệ**, và token active **không có nghĩa proof hợp lệ**. Hai nhóm điều kiện phải cùng đạt.

## 18. Introspection opaque token: AS–RS phải thống nhất binding metadata

Với opaque DPoP-bound token T, một response minh họa:

```json
{
  "active": true,
  "client_id": "storefront-bff",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900,
  "cnf": {
    "jkt": "<JWK-SHA-256-thumbprint>"
  }
}
```

Với mTLS-bound token:

```json
{
  "active": true,
  "client_id": "payment-worker",
  "scope": "payments:create",
  "aud": ["https://api.example.com/payments"],
  "exp": 1893492900,
  "cnf": {
    "x5t#S256": "<SHA-256-certificate-thumbprint>"
  }
}
```

`cnf.jkt` và `cnf.x5t#S256` là metadata từ token binding profile; **không phải mọi RFC 7662 response đều bắt buộc chứa chúng**.

Nếu RS yêu cầu binding mà AS không trả metadata cần thiết hoặc trả sai kiểu:

- **Không** xem token như bearer.
- **Không** tin `cnf` do HTTP client tự gửi.
- Phân loại lỗi hợp đồng AS–RS hoặc từ chối token theo policy.
- Ghi audit/mismatch an toàn, không log raw token.

Ngoài binding, RS vẫn phải kiểm audience, scope, thời gian, sender proof và quyền owner/tenant/ACL. `active:true` là cần nhưng chưa đủ.

## 19. mTLS-bound token: kiểm peer certificate đúng nguồn

Một mTLS-bound access token thường được dùng tại RS theo cách:

```http
POST /payments HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-mTLS-bound-token>
Content-Type: application/json

{"order_id":"order-123"}
```

Bằng chứng client sở hữu private key nằm trong **TLS handshake**, không phải JSON body.

RS cần:

1. Có kết nối mTLS đã xác thực client cert hoặc một gateway có trust delegation đúng.
2. Lấy certificate identity/thumbprint từ nguồn **không thể bị client HTTP giả**.
3. Introspect token hoặc đọc binding metadata đáng tin.
4. So thumbprint certificate với `cnf.x5t#S256`.
5. Kiểm token active, audience, scope, expiry và quyền nghiệp vụ.

**Đừng coi client có thể gọi HTTPS là đã chứng minh mTLS**. HTTPS thông thường chỉ xác thực server đối với client, không đảm bảo client authentication.

### Hai tính năng khác nhau

RFC 8705 mô tả cả **OAuth client authentication bằng mTLS** và **certificate-bound access token**. Có thể dùng một tính năng mà không dùng tính năng kia tùy AS. Không suy access token đã bound chỉ vì client từng dùng mTLS tại token endpoint.

## 20. TLS termination, gateway và service mesh

Một topology thường gặp:

```mermaid
flowchart LR
    C[Client có cert A] -->|mTLS cert A| G[Ingress Gateway]
    G -->|mTLS cert B| RS[Resource Server]
    RS -->|Introspect| AS[Authorization Server]
```

RS chỉ nhìn peer cert B của gateway nếu TLS được kết thúc và mở lại tại gateway. Token có thể bound với cert A, nên RS **không thể tự so với B** để khẳng định client sở hữu A.

Các thiết kế hợp lệ có thể là:

- **TLS passthrough** để RS xác thực client cert trực tiếp.
- **Gateway kiểm binding** từ cert A và metadata token, rồi truyền quyết định/principal qua kênh nội bộ đã xác thực.
- **Trusted proxy delegation** có hợp đồng rõ: RS chỉ tin metadata certificate do proxy tin cậy cung cấp, với đường mạng có bảo vệ.

Không tin header `X-Client-Cert` hoặc `X-Forwarded-Client-Cert` do Internet client có thể tự đặt. Gateway phải xóa/ghi đè input header không tin cậy.

**mTLS của service mesh giữa các pod không tự động là bằng chứng end-to-end rằng Internet client dùng cert A.** Đây là lỗi tương thích kiêm lỗi bảo mật rất dễ bỏ sót khi một hệ thống “đã bật mTLS” nhưng vẫn cho token copy được dùng.

## 21. DPoP `htu` qua reverse proxy và redirects

DPoP proof gắn với method và target URI của request:

```text
Client ký:
  GET https://api.example.com/orders/123

Backend nhìn thấy sau rewrite:
  GET http://orders-svc.default.svc:8080/orders/123
```

Nếu backend chỉ so `htu` với internal URI, request hợp lệ bị lỗi. Nhưng **bỏ kiểm `htu` để tăng tương thích là hạ cấp bảo mật**.

Giải pháp:

- Cấu hình public-facing target URI đúng theo RFC 9449.
- Trust một danh sách proxy rõ ràng; xóa/ghi đè `Forwarded`/`X-Forwarded-*` từ client.
- Tính URI canonically, không so prefix/substrings.
- Với path rewriting, dùng metadata do gateway đã xác thực cung cấp.
- Khi redirect sang host khác, không tự chuyển access token/proof.
- Mỗi request mới cần proof mới cho đúng method/URI.

RFC 9449 `htu` không bao gồm query và fragment theo quy tắc xử lý. Vì vậy DPoP không thay thế validation của query/body, CSRF controls hoặc idempotency nghiệp vụ.

## 22. Nonce challenge: client phải xử lý khác nhau giữa AS và RS

AS có thể yêu cầu nonce ở token endpoint:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
DPoP-Nonce: <AS-nonce>

{"error":"use_dpop_nonce"}
```

RS có thể yêu cầu nonce cho protected resource:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <RS-nonce>
```

Client cần:

1. Biết response đến từ **AS hay RS** nào.
2. Lưu nonce theo issuer/receiver, không ghi đè bằng một biến global.
3. Tạo **proof JWT mới** với nonce vừa nhận và `jti` mới.
4. Retry request có giới hạn.
5. Không reuse JWT proof cũ hoặc tự sửa payload nhưng không ký lại.
6. Không chuyển sang `Authorization: Bearer` khi gặp nonce challenge.

**DPoP nonce do server cấp có thể dùng nhiều lần trong một cửa sổ** theo RFC 9449. `jti` mới định danh từng proof, giúp phát hiện proof bị phát lại theo khả năng replay detection của server.

Client nhiều tab/replica cần tránh response nonce đến muộn ghi đè giá trị mới. Thực tế có thể cần nonce version, queue hoặc retry logic gắn đúng receiver.

## 23. Retry HTTP khác retry refresh-token rotation

Một số SDK có retry middleware coi mọi `401` hoặc timeout đều có thể gọi lại. Điều này đặc biệt nguy hiểm với OAuth.

| Tình huống | Có thể retry? | Điều kiện |
| --- | --- | --- |
| `use_dpop_nonce` rõ ràng từ AS/RS | Thường có thể theo protocol | Proof **mới**, nonce đúng, retry có giới hạn |
| `GET` được challenge trước khi xử lý | Thường có thể | Chữ ký/method/URI đúng |
| `POST /orders` hoặc `POST /payments` | Phải thận trọng | Business idempotency, tránh thực hiện tác vụ hai lần |
| Refresh token R1 bị AS consume và response mất | **Không retry R1 mù** | Có thể kích hoạt reuse detection |
| Auth code đã được tiêu thụ nhưng response mất | Không tự phát lại code | Tuân thủ một-lần-code |
| RS introspection outage | Không “retry bằng bearer” | Fail closed hoặc cache còn hạn theo policy |

Nonce challenge do server cấp có thể được xử lý bằng cách ký proof mới. Timeout có kết quả **không xác định** lại là vấn đề khác: không thể biết AS đã commit refresh rotation hay request đã thanh toán thành công.

**DPoP `jti` không phải idempotency key**. Hai proof khác nhau vẫn có thể đại diện cho cùng một thanh toán. Business idempotency cần được thực hiện riêng bằng transaction/unique constraint.

## 24. Vòng đời key/certificate khi client nâng cấp hoặc restart

Một access token T bound với key K1:

```text
T:
  cnf.jkt = thumbprint(public K1)

Client restart và tạo key K2.
Client dùng T + proof từ K2.
RS kiểm thumbprint(K2) != cnf.jkt(T).
=> Từ chối (đúng).
```

Khi thiết kế tương thích, phải định nghĩa:

- Khóa sống theo phiên, grant, OAuth client installation hay workload?
- Sau app restart, key có còn truy xuất được không?
- Private key có exportable không; backup có làm lộ khóa?
- Nếu key mất, client có thể reauthorize để nhận token bound key mới không?
- Nếu refresh token cũng bound key cũ, request refresh từ key mới sẽ bị xử lý thế nào?
- Khi nghi key bị lộ, có revoke cả family/grant và cấp key mới không?

Với mTLS, token bound với certificate thumbprint A cũng **không tự chuyển** sang certificate B sau renewal. Client cần xin token mới theo chính sách và phối hợp certificate rollover trong thời gian phù hợp.

Không khắc phục key mismatch bằng cách **tắt binding trên RS**.

## 25. Refresh token rotation và sender constraint

Refresh token là credential riêng để client xin access token mới tại AS, không phải token trình RS.

Theo [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html), public clients được cấp refresh token cần cơ chế chống replay phù hợp, như **refresh token rotation** hoặc **sender-constrained refresh tokens**.

| Cơ chế | Lợi ích | Vấn đề tương thích |
| --- | --- | --- |
| Refresh token rotation | R1 dùng một lần để nhận R2; phát hiện R1 bị dùng lại | Client cần lưu R2 atomic, tránh 2 requests cùng R1 |
| DPoP-bound refresh token | AS kiểm khóa người trình khi refresh | Key phải còn, proof mới đúng token endpoint |
| mTLS-bound refresh token khi AS hỗ trợ | Credential gắn cert/identity TLS | Certificate renewal và client TLS stack |
| Rotation + sender binding | Hai lớp bảo vệ | Tăng key/session/version management |

**Access token bound không tự có nghĩa refresh token bound với cùng khóa**; hai chính sách phải được AS công bố rõ.

Nếu BFF có nhiều replica, cần lock/single-flight **trước** khi gửi R1 đến AS. CAS cập nhật database sau khi hai replica đã dùng R1 không ngăn được AS phát hiện token reused.

Khi client mất key mà refresh token bound với key cũ, nó không được tự chuyển request sang Bearer hoặc bỏ proof để “khôi phục session”; cần quy trình authorization mới theo policy.

## 26. SDK client nên có cấu trúc typed credential

Một SDK chỉ lưu `accessToken: string` rất dễ hardcode bearer. Nên giữ đủ metadata theo contract:

```javascript
const credential = {
  accessToken: "<opaque-access-token>",
  tokenType: "DPoP",
  issuer: "https://auth.example.com",
  audience: "https://api.example.com/orders",
  expiresAt: 1893492900,
  keyReference: "orders-client-key-7"
};
```

`keyReference` là ID nội bộ, không phải private key. Đây là **model của ứng dụng**, không phải cấu trúc JSON bắt buộc từ OAuth token endpoint.

Pseudocode gửi request:

```javascript
async function authorizedFetch(request, credential, deps) {
  const target = deps.resolveTrustedResourceTarget(request);

  if (credential.tokenType === "DPoP") {
    const proof = await deps.signFreshDpopProof({
      keyReference: credential.keyReference,
      method: request.method,
      url: target,
      accessToken: credential.accessToken,
      nonce: await deps.nonceForReceiver(target)
    });

    return deps.sendHttp(request, {
      Authorization: "DPoP " + credential.accessToken,
      DPoP: proof
    });
  }

  if (credential.tokenType === "Bearer") {
    // mTLS-bound tokens vẫn có thể dùng scheme Bearer:
    // policy phải kiểm sender constraint RIÊNG trước khi gửi.
    const senderPolicy = deps.senderConstraintForResource(target);

    if (senderPolicy === "dpop") {
      throw new Error("DPoP-bound credential required");
    }

    if (senderPolicy === "mtls") {
      await deps.ensureTrustedMtlsClientCertificate(request, credential);
    }

    return deps.sendHttp(request, {
      Authorization: "Bearer " + credential.accessToken
    });
  }

  throw new Error("Unsupported token type");
}
```

**Đây là pseudocode**, không phải SDK production. Một ứng dụng thật cần giữ thêm certificate/key reference cho mTLS, thư viện HTTP/TLS được cấu hình trước khi gửi request, kiểm issuer/audience/endpoint, xử lý redirect, nonce, timeout và log redaction. Không coi `ensureTrustedMtlsClientCertificate` đơn thuần là boolean; nó phải đảm bảo TLS stack thực sự dùng certificate đã đăng ký.

## 27. Pseudocode tạo DPoP proof: những phép kiểm SDK phải làm

Ví dụ tách logic proof khỏi HTTP client:

```javascript
async function createDpopProof({
  method,
  targetUrl,
  accessToken,
  nonce,
  keyHandle,
  joseAdapter
}) {
  const payload = {
    jti: joseAdapter.newUniqueId(),
    htm: method.toUpperCase(),
    htu: joseAdapter.canonicalHtu(targetUrl),
    iat: joseAdapter.nowSeconds()
  };

  if (nonce !== undefined) payload.nonce = nonce;

  // Với proof của resource request, ath ràng buộc raw access token.
  // Với token endpoint proof chưa có access token, thường bỏ ath.
  if (accessToken !== undefined) {
    payload.ath = await joseAdapter.base64urlSha256Utf8(accessToken);
  }

  const publicJwk = await joseAdapter.publicJwkForKey(keyHandle);

  return joseAdapter.signCompactJws(payload, {
    keyHandle,
    protectedHeader: {
      typ: "dpop+jwt",
      alg: "ES256",
      jwk: publicJwk
    }
  });
}
```

`joseAdapter` là thành phần giả định, **không phải thư viện cụ thể**. Thư viện JOSE được chọn phải thực hiện đúng:

- Thuật toán bất đối xứng AS chấp nhận, không dùng `none`.
- `typ=dpop+jwt` và public JWK không có private material.
- `htm` đúng method; `htu` được canonicalize theo RFC 9449.
- `iat` và `jti` riêng cho proof; nonce receiver-specific nếu yêu cầu.
- `ath` là hash SHA-256 của đúng chuỗi raw access token trình tại RS, Base64URL không padding.
- Chữ ký hợp lệ, proof không bị tái sử dụng.
- Redirect và URL untrusted không làm client ký/tiết lộ token đến host khác.

Một JWT được **decode** thành công chưa phải proof đã được **verify** thành công. Đừng dùng payload chưa xác minh để authorize request ở RS.

## 28. Khả năng xử lý lỗi và không hạ cấp bảo mật

| Triệu chứng | Nguyên nhân có thể | Cách xử lý đúng |
| --- | --- | --- |
| AS từ chối proof algorithm | Client dùng thuật toán không được hỗ trợ | Đọc metadata/registration, nâng cấp JOSE |
| AS yêu cầu nonce | Proof thiếu nonce hoặc nonce cũ | Xử lý `use_dpop_nonce`, ký proof mới |
| RS chỉ thấy Bearer khi token DPoP | SDK hardcode scheme | Sửa client, không mở bearer fallback |
| RS không nhận `DPoP` header | CORS/proxy strip header | Cấu hình truyền header, không bỏ verify |
| `ath` không đúng | Hash nhầm token/encoding | So raw access token đúng byte |
| `htu` sai | Proxy rewrite URL hoặc SDK ký URL khác | Canonical URL đáng tin, không bỏ kiểm |
| `jti` đã seen | Reuse proof/SDK bug/replay | Sinh proof mới, chống phát lại |
| `cnf.jkt` khác key proof | Key đổi nhưng token cũ | Cấp token mới bound key phù hợp |
| mTLS thumbprint không khớp | Cert renewal/TLS termination | Dùng đúng cert/đổi token, sửa trust path |
| Introspection thiếu `cnf` | AS–RS contract mismatch | Fail closed, sửa integration |
| Introspection timeout | Chưa có metadata đáng tin | Không bypass; lỗi hạ tầng hoặc cache hợp lệ |
| Refresh `invalid_grant` sau deploy | Race/response lost/replay | Không retry R1 mù; xử lý family |
| Browser CORS lỗi nonce | Header chưa exposed | Sửa CORS, không bỏ nonce |
| Request đúng proof nhưng thiếu scope | Token thiếu quyền | `403 insufficient_scope` nếu phù hợp |

**Không dùng mọi lỗi binding làm cơ hội xin token Bearer thay thế.** Nếu một resource yêu cầu sender-constrained token, từ chối sớm với lỗi rõ sẽ an toàn hơn “tạm cho qua” rồi quên tắt chế độ tương thích.

## 29. Migration hỗn hợp: bearer client cũ và DPoP/mTLS client mới

Một rollout có thể cần một thời gian hỗ trợ nhiều client classes. Tuy nhiên, **không được chấp nhận DPoP token như Bearer chỉ vì cùng API còn có legacy mode**.

| Token/client | Request đến RS | Kết quả đúng |
| --- | --- | --- |
| Bearer token do AS cấp cho legacy resource | Bearer + audience/scope đúng | Chấp nhận **chỉ nếu policy còn cho phép bearer** |
| DPoP-bound token | Proof ký đúng key/nonce/`ath` | Tiếp tục kiểm quyền |
| DPoP-bound token | Bearer, không proof | **Từ chối** |
| mTLS-bound token | Bearer + cert client đúng thumbprint | Tiếp tục kiểm quyền |
| mTLS-bound token | Bearer nhưng không có cert đúng | **Từ chối** |
| Token thiếu binding metadata | Resource yêu cầu binding | **Từ chối/fail closed** |
| Legacy bearer token | Bound-only API | **Từ chối hoặc cấp token mới theo policy** |

Biện pháp migration:

- **Phân tách registration/client policy** để tránh client tự chọn bypass.
- Giới hạn audience, scope và TTL của legacy token trong cửa sổ được phê duyệt.
- Chọn API nhạy cảm bắt buộc sender constraint sớm.
- Có ngày kết thúc legacy, telemetry và công cụ test SDK cho đối tác.
- Khi client không tương thích, yêu cầu nâng cấp hoặc thay đổi kiến trúc (như BFF) thay vì giảm bảo mật của token bound.
- Tránh lưu binding flag trong một cache không phân biệt issuer/audience; RS phải dùng metadata từ nguồn tin cậy.

Một token phát hành với binding đúng phải luôn được coi bound trên **mọi đường nhận token**.

## 30. Quy trình triển khai tương thích theo từng giai đoạn

### Giai đoạn 1 — Inventory

- Liệt kê client IDs, loại client public/confidential, grant, SDK và phiên bản.
- Ghi rõ môi trường browser, mobile, CLI, BFF, server, batch và đối tác.
- Kiểm hiện đang dùng access/refresh token ở đâu và thời hạn bao lâu.
- Xác định audience, scope, API nhạy cảm và đường đi qua proxy/mesh.

### Giai đoạn 2 — Khả năng AS và RS

- AS hỗ trợ binding issuance, token type, introspection `cnf` và key/cert policy.
- RS kiểm proof/cert đúng ràng buộc, không chỉ `active:true`.
- Test nonce, replay, time skew, proxy URI/cert propagation.
- Test fail closed khi AS, replay store hoặc KMS lỗi.
- Chuẩn bị metrics và audit không lộ token.

### Giai đoạn 3 — SDK client

- Xử lý `token_type` và cấu hình key/cert persistence.
- Tạo proof mới mỗi request, quản lý nonce theo receiver.
- Cấu hình CORS/browser, mobile keystore, CLI profile, TLS certificate.
- Xử lý refresh token rotation, multi-tab/multi-replica.
- Không tự follow redirect tới host khác cùng token/proof.

### Giai đoạn 4 — Canary

- Cấp token bound cho nhóm client có capability đã xác minh.
- Theo dõi proof failure, nonce challenge, CORS, mTLS handshake và latency.
- Test nhiều API/resource, token copy/mismatched key/cert.
- Có rollout/rollback **giữ nguyên yêu cầu binding cho token đã cấp**.

### Giai đoạn 5 — Enforce

- Bắt buộc binding cho audience/endpoint được lựa chọn.
- Không tiếp tục phát bearer token cho client đã được chuyển sang bound-only.
- Thông báo đối tác và có deadline ngừng hỗ trợ legacy.
- Review gateway/mesh/secondary API paths để tránh bypass.
- Đưa negative binding tests vào regression CI.

## 31. Ma trận kiểm thử tích hợp

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| SPA tạo Web Crypto key và ký proof | AS/RS xác minh được |
| SPA CORS thiếu header `DPoP` | Bị phát hiện như lỗi CORS, không bypass proof |
| SPA không đọc được `DPoP-Nonce` | Sửa expose header, ký lại proof |
| Mobile restart và giữ key K1 | Token bound K1 vẫn dùng được nếu còn hiệu lực |
| Mobile mất key, tạo K2 | Không dùng được token bound K1 |
| BFF browser chỉ có session cookie | Không lộ access/refresh token của BFF |
| BFF nhiều replica cùng session | Không nhầm key/token và refresh token version |
| CLI đổi profile | Không dùng nhầm token với key profile khác |
| AS chỉ hỗ trợ thuật toán ES256 | Client không thử `alg=none` |
| Token request DPoP proof đúng | AS cấp token bound đúng key |
| Token request thiếu nonce khi AS yêu cầu | `400 use_dpop_nonce` |
| AS yêu cầu DPoP theo registration | Không phát Bearer downgrade |
| RS nhận `Authorization: DPoP` + proof hợp lệ | Qua lớp proof, tiếp tục ACL |
| RS nhận DPoP token nhưng `Authorization: Bearer` | Từ chối |
| Proof `ath` hash của token khác | Từ chối |
| Proof `cnf.jkt` khác key đã ký | Từ chối |
| Proof `htm`/`htu` sai | Từ chối |
| Proof `jti` được dùng lại | Từ chối khi strict replay defense |
| Nonce AS được dùng ở RS | Từ chối/challenge đúng RS |
| Nonce mới dùng trong proof ký mới | Chấp nhận nếu đủ các điều kiện khác |
| RS introspection `active:true` nhưng không có `cnf` khi bắt buộc | Fail closed |
| Token active nhưng audience sai | Từ chối |
| Token active nhưng scope thiếu | Từ chối quyền |
| mTLS peer cert đúng `cnf.x5t#S256` | Qua bước binding |
| mTLS cert khác thumbprint | Từ chối |
| Gateway chuyển cert proxy thành client cert không tin cậy | Từ chối/không cho header spoof |
| Trusted proxy reconstruct `htu` | DPoP verify đúng public URI |
| AS/RS introspection timeout | Không fail open |
| Replay store outage | Không mặc định chấp nhận proof |
| Refresh token bound K1, client gửi proof K2 | Không refresh |
| Hai BFF replicas refresh cùng R1 | Chỉ một lần sử dụng R1 hợp lệ |
| Timeout sau refresh token đã consumed | Client không retry R1 mù |
| Legacy bearer request đến bound-only resource | Từ chối |
| DPoP-bound token đến legacy-compatible resource nhưng thiếu proof | Vẫn từ chối |
| Attacker copy T nhưng không có private key | Không sử dụng được token bound đúng |
| Attacker chiếm cả T và key/runtime | Test ghi nhận giới hạn threat model |
| Log/metric kiểm tra | Không có raw token, proof, client secret hoặc private key |

**Kiểm thử phải đi qua OAuth client SDK thật, AS thật trong môi trường thử, RS introspection, proxy/gateway và TLS stack**. Một unit test mock `verifyDpopProof()` trả true không chứng minh client/RS tương thích trong production.

## 32. Vận hành và chẩn đoán lỗi mà không lộ token

Một audit record nên giữ thông tin để xác định lỗi tích hợp mà không lưu credential:

```json
{
  "event": "oauth_sender_binding_validation_failed",
  "request_id": "req-a54c",
  "client_ref": "storefront-bff",
  "resource_ref": "orders-api",
  "token_type": "DPoP",
  "binding_method": "dpop",
  "reason_code": "key_thumbprint_mismatch",
  "occurred_at": "2030-01-01T10:00:00Z"
}
```

Không log raw `Authorization`, `DPoP` proof JWT, access/refresh token, client secret, private key hoặc body introspection.

Các metric nên theo dõi:

- Proof rejection theo reason code.
- Nonce challenge và retry loop.
- CORS/preflight failure cho browser clients.
- mTLS certificate mismatch/handshake failure.
- `cnf` missing/contract mismatch tại RS.
- Bearer attempts ở resource bound-only.
- Replay rejection, clock skew, proxy URI mismatches.
- Token/refresh errors sau SDK/client deployment.
- Key/cert rotation failure và phiên mất quyền sử dụng token.
- Latency/error p95/p99 ở AS/RS khi bật proof verification.

Giảm label cardinality; không dùng raw token hoặc fingerprint có thể liên kết toàn bộ hoạt động người dùng làm metric label công khai.

## 33. Checklist production

### OAuth client/SDK

- [ ] Đã phân loại client và chọn DPoP/mTLS theo khả năng thật.
- [ ] SDK hiểu token type và không hardcode Bearer cho DPoP.
- [ ] Có key/cert provisioning, persistence và rotation policy.
- [ ] DPoP proof đúng signature, `htm`, `htu`, `iat`, `jti`, `ath` và nonce.
- [ ] Private key không bị log/export trái policy.
- [ ] Nonce cache theo AS/RS và retry có giới hạn.
- [ ] Browser CORS/headers, mobile key store, CLI profile được kiểm thử.
- [ ] Không gửi token/proof sang origin khác sau redirect.
- [ ] Refresh token rotation không bị concurrency/retry làm reuse.

### Authorization Server

- [ ] Cấp token bound theo client registration và resource policy.
- [ ] Có capability metadata và thuật toán tương thích.
- [ ] Tách client authentication với sender constraint.
- [ ] Gắn đúng `cnf.jkt` hoặc `cnf.x5t#S256`.
- [ ] Introspection cung cấp binding metadata tin cậy cho RS.
- [ ] Không downgrade token bound thành bearer khi client lỗi.
- [ ] Có nonce/key/certificate và revocation policy vận hành được.

### Resource Server, gateway và vận hành

- [ ] RS kiểm sender constraint cho mọi token đã bound.
- [ ] DPoP proof verify bằng thư viện JOSE, không chỉ decode.
- [ ] mTLS cert được lấy từ peer/trusted proxy, không tin header giả.
- [ ] Có canonical public URI để kiểm `htm`/`htu`.
- [ ] RS không bỏ `cnf` khi introspection active.
- [ ] Vẫn kiểm issuer, audience, scope, expiry, revocation, ACL.
- [ ] Fail closed khi metadata/proof/AS không đáng tin.
- [ ] Cache và replay store có TTL, invalidation, consistency phù hợp.
- [ ] Migration legacy có deadline, giới hạn quyền và test downgrade.
- [ ] Audit/metrics không giữ raw bearer token, JWT proof hoặc private key.

## 34. Câu hỏi tự kiểm tra

**1. Opaque access token có thể là DPoP-bound không?**  
Có. Token vẫn opaque, nhưng AS lưu key thumbprint và RS kiểm proof qua metadata introspection.

**2. DPoP có làm SPA thành confidential client không?**  
Không. DPoP chứng minh possession của khóa; public client vẫn cần grant/PKCE và chính sách phù hợp.

**3. Vì sao SPA cần CORS expose `DPoP-Nonce`?**  
Để JavaScript đọc challenge và ký proof mới khi AS/RS yêu cầu nonce.

**4. BFF có thể giữ DPoP key ở server thay browser không?**  
Có nếu OAuth token request và resource request thực sự do BFF gửi; browser cần được bảo vệ bằng session/CSRF policy.

**5. DPoP-bound token dùng `Authorization: Bearer` có hợp lệ không?**  
Không. Với DPoP-bound token, RS phải yêu cầu scheme/proof theo RFC 9449, không chấp nhận fallback Bearer.

**6. mTLS-bound token dùng Bearer scheme có cần kiểm certificate không?**  
Có. Scheme không loại bỏ ràng buộc chứng chỉ; RS phải so `cnf.x5t#S256`.

**7. AS nhận DPoP proof rồi có còn cần client authentication không?**  
Có khi grant/registration yêu cầu. DPoP không thay mọi client authentication.

**8. Vì sao `active:true` trong introspection chưa đủ?**  
RS còn phải kiểm proof/cert binding, issuer, audience, scope, expiry và quyền nghiệp vụ.

**9. Client đổi key K1 thành K2 có tiếp tục dùng token bound K1 không?**  
Không. Cần token được cấp theo key mới hoặc authorization lại theo policy.

**10. AS nonce và RS nonce có thể lưu chung một biến global không?**  
Không. Mỗi nonce thuộc bên cấp/receiver và phải được dùng đúng context.

**11. DPoP nonce có bắt buộc chỉ dùng một lần không?**  
Không. Một nonce server cấp có thể được dùng trong nhiều proof mới trong cửa sổ; `jti` phân biệt từng proof.

**12. Một gateway có mTLS nội bộ có bảo đảm token bound với cert người dùng Internet không?**  
Không tự động. Cần chứng minh identity client thật và trust delegation chính xác.

**13. Nếu client tự retry refresh token sau timeout thì nguy cơ gì?**  
AS có thể đã consume token cũ; retry kích hoạt reuse detection và revoke family.

**14. Có thể bật chế độ legacy Bearer và DPoP cùng lúc không?**  
Có nếu có policy rõ; nhưng **token đã bound không bao giờ được nhận như Bearer** chỉ để giữ tương thích.

**15. DPoP có chống double charge nếu client gửi hai proof hợp lệ cho cùng payment không?**  
Không. API vẫn cần idempotency key và transaction consistency.

**16. Sender constraint có bảo vệ khi attacker chiếm cả key và runtime không?**  
Không hoàn toàn. Attacker có thể ký proof mới; cần bảo vệ key, runtime, TTL, revocation và monitoring.

## 35. Tài liệu tham khảo

- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): DPoP token/proof, `token_type=DPoP`, `cnf.jkt`, `ath`, nonce và request binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): OAuth mTLS client authentication, certificate binding và `cnf.x5t#S256`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): chống replay và bảo vệ access/refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS xác minh opaque token qua AS.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, grant và OAuth token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer-token semantics và HTTP authentication.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience target.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): bảo vệ authorization code flow.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): thu hồi token và grant.
- [RFC 8471 — The Token Binding Protocol Version 1.0](https://www.rfc-editor.org/rfc/rfc8471.html): thuật ngữ TLS Token Binding lịch sử.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): bảo vệ OAuth client, redirect, PKCE và token handling.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): key/certificate/token storage và rotation.

> **Ghi nhớ:** **Tương thích client** trong token binding đòi hỏi client giữ đúng key/cert, AS cấp opaque token có ràng buộc, RS lấy binding qua introspection và bắt buộc xác minh bằng chứng khi nhận request. DPoP phù hợp nhiều browser/native/backend clients khi SDK hỗ trợ proof, nonce và CORS; mTLS phù hợp hạ tầng quản lý chứng chỉ nhưng phải giải quyết TLS termination. **Không hạ cấp token bound thành bearer** chỉ vì một client cũ không hỗ trợ; vẫn kiểm trạng thái, issuer, audience, scope, expiry, revocation và quyền nghiệp vụ trên mọi request.
