# Bearer và sender-constrained token: bảo vệ opaque access token bằng ràng buộc bên gửi

## 1. Tình huống mở đầu: token còn hiệu lực nhưng ai đang sử dụng?

Một ứng dụng `orders-mobile` nhận **opaque access token** `T1` từ **Authorization Server (AS)** và gửi token đến **Resource Server (RS)** để đọc đơn hàng:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

RS gọi **token introspection** tại AS, nhận `active: true`, đúng issuer, audience, scope và thời hạn; request được cho phép nếu người dùng cũng có quyền xem đơn hàng 42.

Nhưng nếu `T1` bị sao chép từ log hoặc thiết bị Client, **người cầm bản sao có thể thử gửi cùng request**. Với bearer token không có ràng buộc bên gửi, **giá trị token chính là bằng chứng mang quyền truy cập**; RS không có bằng chứng mật mã độc lập rằng request được gửi từ Client hợp lệ ban đầu.

Để giảm rủi ro này, OAuth có những thiết kế **sender-constrained token**: token được gắn với một khóa hoặc chứng chỉ cụ thể; mỗi lần sử dụng, bên gửi còn phải **chứng minh quyền nắm giữ khóa/chứng chỉ đó**. Hai cơ chế quan trọng là:

- **DPoP (Demonstrating Proof of Possession, RFC 9449)**: Client ký một proof JWT bằng khóa riêng và gửi proof cùng access token.
- **mTLS certificate-bound access token (RFC 8705)**: Token ràng buộc với chứng chỉ TLS Client; phía xác minh kiểm tra chứng chỉ hiện tại khớp thông tin ràng buộc.

Bài thuộc chương **Token binding**, chủ đề trực tiếp **“Bearer và sender-constrained”**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Ta sẽ nối hai cơ chế này với **opaque token, introspection RFC 7662, scope, audience, expiration, revocation, caching, replay protection và khả năng chịu lỗi**.

> **Điểm cần nhớ ngay:** Sender-constrained không làm access token tự hợp lệ. Nó bổ sung câu hỏi **“bên gửi có chứng minh được mình giữ đúng khóa/chứng chỉ mà token đã ràng buộc không?”** vào các kiểm tra `active`, issuer, audience, scope, thời hạn và quyền trên tài nguyên.

## 2. Bearer và sender-constrained thực sự khác nhau ở đâu?

### 2.1. Bearer token

Theo mô hình của **RFC 6750**, bearer token được sử dụng dựa trên **việc sở hữu giá trị token**; một bên có token có thể sử dụng token trong phạm vi hiệu lực nếu không có ràng buộc khác. Vì thế bearer token phải được coi là **credential bí mật**, không được đưa vào URL hay log.

```text
Request hợp lệ ở mức credential bearer:
  Authorization: Bearer <access_token>

Nếu attacker sao chép được access_token:
  attacker có thể thử gửi Authorization: Bearer <cùng token>
  RS phải dựa vào các bảo vệ khác để phát hiện/ngăn lạm dụng.
```

TLS bảo vệ token trên đường truyền, nhưng **không chặn được việc token bị lấy ở endpoint, log, APM hoặc kho lưu trữ Client**.

### 2.2. Sender-constrained token

AS ràng buộc token với một **cryptographic key** hoặc **TLS client certificate**. RS phải xác minh đồng thời:

1. **Token** là token được AS cấp, còn hiệu lực và dành cho RS này.
2. **Proof** từ request sử dụng đúng khóa/chứng chỉ đã được ràng buộc với token.
3. Các điều kiện **chống replay** và ngữ cảnh request của phương thức ràng buộc cũng hợp lệ.

```text
Quyết định cuối cùng:
  token_valid
  AND sender_proof_valid
  AND sender_binding_matches_token
  AND scope_and_audience_allow_request
  AND resource_authorization_allows_request
```

Nếu attacker chỉ có **chuỗi token** nhưng không có khóa riêng/chứng chỉ liên quan, việc sao chép token **thường không đủ** để dùng được trên endpoint thực thi sender constraint đúng cách.

| Tiêu chí | Bearer access token | Sender-constrained access token |
| --- | --- | --- |
| Bằng chứng sử dụng | Nắm giữ token | Nắm giữ token **và** proof/certificate hợp lệ |
| Token bị sao chép đơn lẻ | Có thể dùng nếu còn hợp lệ và đúng quyền | Thường bị từ chối vì thiếu proof |
| Dễ triển khai | Đơn giản hơn | Phải phát hành binding, xác minh proof và quản lý khóa |
| Chống kẻ tấn công lấy cả token và khóa | Không | **Không bảo đảm** nếu attacker chiếm được cả hai |
| Scope/audience/object authorization | Vẫn bắt buộc | Vẫn bắt buộc |
| Revocation và expiry | Vẫn cần | Vẫn cần |
| Hợp với opaque token? | Có | **Có**, qua introspection/metadata ràng buộc |
| Hợp với JWT access token? | Có | Có, qua claim binding đã được xác minh |

## 3. Sender-constrained không đồng nghĩa JWT, opaque hay OAuth “Token Binding” cũ

Ba trục thiết kế cần tách:

1. **Token format:** Chuỗi opaque hay JWT có cấu trúc?
2. **Token validation:** Introspection trực tuyến, xác minh JWT cục bộ hay mô hình kết hợp?
3. **Token presentation:** Bearer chỉ cần token, hay sender-constrained phải kèm proof?

Ví dụ hoàn toàn hợp lệ về mặt kiến trúc:

| Token format | Cách xác minh | Kiểu presentation |
| --- | --- | --- |
| Opaque | RS gọi RFC 7662 introspection | Bearer |
| Opaque | RS gọi RFC 7662 introspection và đọc `cnf` theo hợp đồng | DPoP |
| Opaque | RS gọi introspection và kiểm chứng chỉ TLS phía Client | mTLS certificate-bound |
| JWT | RS kiểm chữ ký/claims của AS | Bearer |
| JWT | RS kiểm chữ ký/claims và `cnf.jkt`, xác minh DPoP proof | DPoP |
| JWT | RS kiểm chữ ký/claims và `cnf["x5t#S256"]`, xác minh mTLS client cert | mTLS certificate-bound |

**`cnf` (confirmation)** là cấu trúc metadata để diễn đạt ràng buộc với khóa/chứng chỉ theo profile áp dụng. Không phải mọi token đều có `cnf`; không phải mọi RS đều được AS cấp cùng metadata khi introspection.

Ngoài ra, từ **“token binding”** trong tên chương có thể được dùng theo nghĩa rộng là ràng buộc token với bên gửi. Không đồng nhất các profile **DPoP/mTLS hiện hành** với việc trình duyệt bắt buộc hỗ trợ một chuẩn Token Binding lịch sử cụ thể.

## 4. Threat model: sender-constraining ngăn loại tấn công nào?

Giả sử attacker có quyền **đọc bản ghi access log** của một proxy sai cấu hình, chứa một bearer token còn hạn:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant R as Resource Server
    participant X as Bên có bản sao token
    C->>R: Authorization: Bearer T1
    R-->>C: API response hợp lệ
    Note over X: Attacker lấy T1 từ log bị lộ
    X->>R: Authorization: Bearer T1
    Note over R: Không có ràng buộc bên gửi
    R-->>X: Có thể thành công nếu token và quyền còn hợp lệ
```

Nếu `T1` là sender-constrained token và RS kiểm binding đúng, attacker **không thể chỉ lấy T1 rồi trình như bearer**. Chúng phải còn sở hữu **khóa ký DPoP** hoặc **private key dùng cho chứng chỉ mTLS** tương ứng, tùy profile.

Tuy nhiên, những tình huống sau vẫn có thể nguy hiểm:

- **Malware/XSS chạy trong chính Client** có thể gọi chức năng ký bằng khóa dù khóa private là non-exportable trong một số môi trường.
- **Attacker lấy cả token và private key** thì có thể tạo proof hợp lệ.
- **Endpoint có lỗ hổng business authorization** cho phép đọc dữ liệu sai tenant dù token sender-bound.
- **RS bỏ kiểm tra `cnf`** hoặc fallback về bearer vô tình biến token sender-bound thành bearer.
- **DPoP proof bị replay** khi cửa sổ freshness hoặc cache `jti` triển khai sai.
- **TLS client certificate metadata bị giả mạo** ở hop sau reverse proxy.

Vì vậy mục tiêu thực tế của sender-constraining là **giảm giá trị của token bị đánh cắp một mình**, không phải tuyên bố chống được mọi hành vi chiếm quyền Client hoặc lạm dụng API.

## 5. Luồng bearer token qua opaque introspection

Một bearer token thông thường:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant R as Resource Server
    C->>A: Authorization/token request
    A-->>C: opaque bearer access token
    C->>R: Authorization: Bearer T1
    R->>A: POST /introspect token=T1 + xác thực RS
    A-->>R: active, issuer, audience, scope, exp
    R->>R: Kiểm quyền API và bản ghi
    R-->>C: 200 nếu được phép
```

Ví dụ introspection response:

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Đây là mô hình thông thường, **không có bằng chứng sender-binding**. Việc AS trả `active:true` không có nghĩa AS đã xác minh nguồn mạng hoặc khóa của **HTTP request hiện tại** tới RS.

AS có thể biết token thuộc Client `orders-mobile`, nhưng **`client_id` trong introspection không tự chứng minh request RS đang nhận thực sự từ instance của Client đó**. Phải phân biệt định danh Client trong bản ghi grant và proof hiện tại.

## 6. DPoP là gì và được gắn vào request như thế nào?

**RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)** cho phép Client chứng minh nó nắm giữ **private key** bằng một **DPoP proof JWT** ký bằng khóa bất đối xứng. AS ràng buộc access token với **public key** tương ứng, thường biểu diễn bằng **JWK thumbprint**.

DPoP không yêu cầu RS thấy private key. Client chỉ gửi proof có chữ ký; RS xác minh chữ ký bằng public key và so khớp public-key thumbprint với binding của token.

Một request gọi RS với DPoP-bound access token có hình thức:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: DPoP otk_example_T2
DPoP: <signed-dpop-proof-jwt>
Accept: application/json
```

**Khác biệt bắt buộc về nghĩa:**

- `Authorization: DPoP <access_token>` trình access token qua **DPoP authorization scheme**, không phải `Bearer`.
- `DPoP: <proof-jwt>` mang bằng chứng ký dành cho **request hiện tại**.
- Token phải được **AS ràng buộc với public key** mà proof sử dụng. **Chỉ thêm header DPoP vào request bearer chưa biến bearer token thành sender-constrained token**.
- Nếu RS nhận DPoP-bound token qua `Bearer` và tự bỏ qua proof, nó có thể tạo **downgrade vulnerability**.

DPoP thường phù hợp những Client không có hạ tầng PKI mTLS thuận tiện, nhưng vẫn phải bảo vệ khóa và triển khai kiểm tra proof, nonce/replay theo profile.

## 7. DPoP tại token endpoint: AS ràng buộc access token với khóa

Ở bước xin token, Client tạo DPoP proof cho **token endpoint** bằng khóa riêng mà nó quản lý.

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <proof-signed-for-POST-https://auth.example.test/token>
Accept: application/json

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-code-verifier>
```

Ví dụ trên **không có client secret vì minh họa public Client** dùng Authorization Code + PKCE. Với confidential Client, AS có thể yêu cầu **client authentication** thêm, chẳng hạn HTTP Basic, `private_key_jwt` hoặc mTLS tùy đăng ký. **DPoP không mặc nhiên thay thế client authentication bắt buộc** của confidential Client.

AS cần kiểm tra grant/code/PKCE, DPoP proof, Client policy, scope, audience, thời hạn và ràng buộc khóa; nếu thành công, AS có thể trả một **DPoP-bound access token**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_T2",
  "token_type": "DPoP",
  "expires_in": 900,
  "scope": "orders.read"
}
```

`token_type: "DPoP"` cho Client biết phải trình token theo profile DPoP. AS còn lưu nội bộ **token → JWK thumbprint**, dù token được phát là **opaque** và Client không đọc được claim `cnf`.

Một bước cấp token có DPoP proof **không bảo đảm mọi request API về sau đúng khóa** nếu RS không thực thi binding. **AS và RS phải dùng cùng một hợp đồng xác minh**, gồm cách cung cấp binding metadata cho RS.

## 8. Cấu trúc một DPoP proof JWT

DPoP proof là JWT có protected header và claims được quy định bởi RFC 9449. Ví dụ **header và payload đã giải mã để minh họa**, không phải JWT đã ký có thể sử dụng:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-x>",
    "y": "<public-y>"
  }
}
```

```json
{
  "jti": "proof-unique-id-6df1",
  "htm": "GET",
  "htu": "https://orders-api.example.test/orders/42",
  "iat": 1893455100,
  "ath": "<base64url-sha256-of-access-token>",
  "nonce": "<server-nonce-if-required>"
}
```

Giải thích:

| Trường | Ý nghĩa | Kiểm tra quan trọng |
| --- | --- | --- |
| Header `typ` | Loại proof `dpop+jwt` | Không nhầm JWT proof với access token |
| Header `alg` | Thuật toán ký bất đối xứng được cho phép | Không nhận `none` hoặc thuật toán ngoài policy |
| Header `jwk` | Public key để kiểm chữ ký | Chỉ public part; xác thực chữ ký rồi tính thumbprint |
| `jti` | ID duy nhất của một proof | Chống replay bằng trạng thái phù hợp trong cửa sổ chấp nhận |
| `htm` | HTTP method | Phải khớp method request thật |
| `htu` | HTTP URI đích | So với URI chuẩn hóa của request, **không gồm query/fragment** theo profile |
| `iat` | Thời điểm proof được tạo | Freshness, clock skew nhỏ có kiểm soát |
| `ath` | Hash access token | **Bắt buộc khi proof dùng ở RS cùng access token** |
| `nonce` | Nonce do bên nhận yêu cầu, nếu áp dụng | Chặn proof thiếu/sai nonce theo hợp đồng |

**Không đưa private key trong JWT header.** JWK ở header là **public key**. RS không được chỉ decode phần payload rồi tin các trường; phải **xác minh chữ ký và ràng buộc khóa**.

### `ath` không phải token hash dùng tra database

`ath` là **base64url của SHA-256 trên giá trị access token** theo RFC 9449. Nó ràng buộc proof với **access token đang trình**. Nó không phải `cnf.jkt`, không phải HMAC dùng lưu token ở AS và không thay thế introspection.

```text
ath = BASE64URL_NO_PADDING( SHA256(ASCII(access_token)) )

cnf.jkt = JWK_THUMBPRINT(public_key)

ath và cnf.jkt có đầu vào và vai trò HOÀN TOÀN khác nhau.
```

DPoP proof ở **token endpoint** có ngữ cảnh khác proof gửi RS: `ath` được yêu cầu khi kèm access token đến RS, **không tự thêm `ath` của một access token chưa được phát** vào yêu cầu xin token ban đầu.

## 9. Luồng DPoP-bound opaque token từ cấp phát đến RS

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client giữ private key
    participant A as Authorization Server
    participant R as Resource Server
    C->>C: Sinh key pair và DPoP proof cho token endpoint
    C->>A: POST /token + DPoP proof
    A->>A: Validate proof, grant, scope, audience
    A->>A: Lưu opaque token T2 gắn với cnf.jkt
    A-->>C: access_token=T2, token_type=DPoP
    C->>C: Ký DPoP proof mới cho GET /orders/42
    C->>R: Authorization: DPoP T2 + DPoP proof
    R->>A: POST /introspect token=T2 + RS credential
    A-->>R: active=true, aud, scope, cnf.jkt, exp...
    R->>R: Verify token metadata + chữ ký DPoP proof
    R->>R: So jkt + ath + htm/htu + iat/jti/nonce
    R->>R: Kiểm quyền đơn hàng 42
    R-->>C: 200 nếu mọi điều kiện đạt
```

Hình minh họa **không ngụ ý RSA/EC private key tự được bảo vệ chỉ vì dùng DPoP**. Client cần kiểm soát vòng đời khóa. Việc introspect có thể được RS cache theo chính sách, nhưng **DPoP proof cho request hiện tại phải được xác minh riêng mỗi request**, không chỉ một lần ở cache miss.

## 10. RS xác minh DPoP proof theo trình tự nào?

Một RS nhận token DPoP nên dùng thư viện/validator đã được thẩm định thay vì tự viết bộ xử lý JOSE. Các điều kiện logic cần có:

1. **Kiểm tra request có đúng token presentation method**: `Authorization: DPoP` và header `DPoP` theo hợp đồng; từ chối token bị đưa vào URL.
2. **Xác minh access token**: introspection từ AS đáng tin hoặc JWT validation theo profile; đòi `active:true`, đúng issuer, audience, thời hạn và chính sách.
3. **Kiểm token có sender binding**: lấy `cnf.jkt` (hoặc metadata tương đương đã xác thực) từ nguồn có thẩm quyền. Không tin thumbprint do Client tự khai độc lập với token.
4. **Parse JWT proof với giới hạn kích thước/cú pháp**, thuật toán ký bất đối xứng được cho phép và header `typ`/`jwk` hợp lệ.
5. **Verify chữ ký** proof bằng public key trong `jwk`; tính JWK thumbprint theo cơ chế profile và so chính xác với `cnf.jkt`.
6. **Verify `htm`/`htu`** với method và URI đích của request thật, theo quy tắc chuẩn hóa đã quy định.
7. **Verify `ath`** bằng hash của đúng access token được trình ở `Authorization`.
8. **Verify `iat`/`nonce`** theo freshness policy và mức clock skew được phép; xử lý server nonce nếu yêu cầu.
9. **Chống replay `jti`** trong bối cảnh khóa và cửa sổ hiệu lực đã định nghĩa, với thao tác atomic khi cần qua nhiều RS instance.
10. **Kiểm tra authorization nghiệp vụ**: scope route, tenant, chủ thể, ownership và hạn mức.

Một bước thất bại không được tự động bỏ qua để dùng token dưới chế độ **Bearer**. Nếu RS hỗ trợ cả hai kiểu token, **policy phải phân biệt loại token và phương thức trình phù hợp**, tránh downgrade.

### Tại sao RS cần introspection ngay cả khi DPoP proof có chữ ký hợp lệ?

Chữ ký proof chỉ chứng minh rằng **bên gửi sở hữu private key của public key trong proof**. Nó **không chứng minh AS đã cấp token**, token còn active, đúng audience, chưa bị revoke hay có `orders.read`. RS vẫn cần **token metadata có thẩm quyền**, với opaque token thường là introspection.

## 11. Ngăn replay DPoP: `jti`, cửa sổ `iat` và nonce

Attacker có thể sao chép **cả request đã ký** từ proxy/log. Dù không có private key để ký một request mới, chúng có thể thử **phát lại chính proof cũ** trong một khoảng ngắn nếu receiver không có chống replay.

Phòng vệ gồm:

- **`jti` duy nhất** cho mỗi proof; theo dõi những ID đã chấp nhận trong cửa sổ cần thiết.
- **`iat` freshness**: proof quá cũ hoặc từ tương lai xa bị từ chối theo profile và clock policy.
- **Server nonce** nếu cơ chế áp dụng: Client phải dùng nonce đúng do bên nhận phát hành.
- **`htm`/`htu`/`ath`**: hạn chế việc dùng proof cho method, URI hoặc access token khác.

```text
replay_key =
  HMAC(replay_cache_secret,
       receiver_identity || public_key_thumbprint || jti)

if proof_is_valid_and_fresh:
    inserted = atomic_insert_if_absent(replay_key, ttl=freshness_window)
    if not inserted:
        reject_duplicate_proof()
else:
    reject_invalid_proof()
```

**Ví dụ trên chỉ minh họa phương pháp quản lý cache chống replay**, không thay thế quy tắc cụ thể của RFC 9449. Receiver cần bảo đảm replay cache và thời hạn lưu **phù hợp với freshness/nonce acceptance**, và các RS instance có chia sẻ trạng thái hoặc route request theo cơ chế an toàn thích hợp.

### Hai lỗi hay gặp

1. **Replay cache chỉ trong RAM của từng node:** request giống nhau qua load balancer tới node khác có thể được chấp nhận lại.
2. **Chỉ so `jti`, không kiểm chữ ký/khóa:** attacker có thể gửi `jti` tùy ý để làm đầy cache, gây DoS hoặc tạo cảnh báo giả.

Không ghi nguyên DPoP proof, access token hoặc private key vào APM/log. Proof có public key và metadata có thể bị thu thập, nhưng vẫn phải hạn chế dữ liệu, kích thước và quyền truy cập.

## 12. `htu` và reverse proxy: không so sai URL

`htu` mô tả URI HTTP đích theo quy tắc của DPoP. Trong các request có reverse proxy:

```text
Client gửi:
  https://orders-api.example.test/v1/orders/42

Gateway route nội bộ:
  http://orders-service.internal/orders/42

DPoP htu:
  https://orders-api.example.test/v1/orders/42
```

Nếu RS chỉ nhìn **URI sau rewrite của proxy**, nó có thể **so sai** `htu` và từ chối request hợp lệ. Ngược lại, nếu RS tin bất kỳ `X-Forwarded-Host`/`X-Forwarded-Proto` do Client tự gửi, attacker có thể cố lừa phép so khớp.

Thiết kế cần:

- Quy định **public target URI** có thẩm quyền cho API và cách ánh xạ tới route nội bộ.
- Chỉ tin forwarded headers qua **trusted proxy chain** được cấu hình; xóa header giả từ bên ngoài.
- Áp dụng các quy tắc URI normalization của RFC 9449, không tự làm gần đúng bằng phép so chuỗi tùy tiện.
- Nhớ rằng `htu` **không bao gồm query và fragment** theo profile; không dựa vào DPoP như chữ ký bao phủ toàn bộ query, body hoặc request headers.
- Nếu body/query mang tham số nghiệp vụ nhạy cảm, bảo vệ bằng **TLS, authorization, input validation, integrity và idempotency** phù hợp.

**DPoP ràng buộc method/target và access token, nhưng không biến toàn bộ HTTP request thành message được ký end-to-end.** Các thay đổi request body/query có thể cần kiểm soát ở tầng ứng dụng, dù proof hợp lệ.

## 13. Tạo `ath` đúng cách

Khi Client gửi một DPoP-bound **access token** tới RS, claim `ath` là hash của **chính chuỗi access token** được trình:

```javascript
import { createHash } from "node:crypto";

function accessTokenHashForDPoP(accessToken) {
  if (typeof accessToken !== "string" || accessToken.length === 0) {
    throw new Error("invalid_access_token");
  }
  // Theo RFC 9449: SHA-256 trên ASCII representation
  // của access token, rồi base64url không padding.
  return createHash("sha256")
    .update(Buffer.from(accessToken, "ascii"))
    .digest("base64url");
}
```

Vì access token OAuth được biểu diễn bằng các ký tự token thích hợp, dùng ASCII đúng theo profile. **Không hash JSON introspection response, token ID của database hoặc Base64-decoded token “dự đoán”** thay cho access token thực được gửi.

`ath` khác với **token fingerprint HMAC dùng cho log** và khác với **HMAC token lookup** ở AS. Không dùng kết quả `ath` làm cơ chế cấp quyền: nó chỉ ràng buộc proof với token; còn phải verify chữ ký, `jkt`, freshness, `jti`, `htm`/`htu` và metadata token.

## 14. mTLS certificate-bound access token là gì?

**RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens** mô tả cả việc dùng **mutual TLS** cho client authentication và việc **ràng buộc access token với chứng chỉ TLS Client**.

Khi token được certificate-bound:

1. Client thiết lập kết nối TLS có **client certificate**.
2. AS ràng buộc access token với **chứng chỉ thích hợp**.
3. Khi gọi RS, Client lại trình chứng chỉ trong handshake mTLS.
4. RS so khớp **chứng chỉ hiện tại** với binding AS đã gắn vào token.
5. RS còn xác minh token `active`, issuer, audience, scope, expiration và quyền nghiệp vụ.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client có TLS private key
    participant A as Authorization Server
    participant R as Resource Server
    C->>A: mTLS handshake + token request
    A->>A: Đăng ký/kiểm tra TLS cert theo profile
    A->>A: Cấp opaque token T3 gắn cert thumbprint
    A-->>C: access_token T3
    C->>R: mTLS handshake với cert của Client
    C->>R: Authorization: Bearer T3 qua TLS đã xác thực
    R->>A: Introspection T3 với credential RS
    A-->>R: active, aud, scope, cnf x5t#S256...
    R->>R: So fingerprint chứng chỉ TLS hiện tại và cnf
    R->>R: Kiểm scope, audience và quyền dữ liệu
    R-->>C: Kết quả sau kiểm tra
```

Trong ví dụ mTLS, **HTTP Bearer syntax vẫn có thể được dùng** để mang access token; sự khác biệt nằm ở **chứng chỉ TLS kèm theo và RS thực thi binding**. Không vì thấy từ `Bearer` ở header mà kết luận token certificate-bound là bearer-only.

### Client authentication bằng mTLS và certificate-bound token có phải một việc?

**Không hoàn toàn**:

- **mTLS client authentication**: AS dùng chứng chỉ TLS để xác thực Client tại token endpoint theo profile và Client registration.
- **Certificate-bound access token**: AS ghi binding và **RS kiểm tra Client cert** khi token được sử dụng.

Hai khả năng thường được dùng cùng nhau nhưng có thể được quản trị riêng theo profile. Không giả định chỉ cần AS xác thực Client bằng mTLS là mọi access token phát ra **tự động certificate-bound**, hoặc chỉ cần RS dùng HTTPS là đã có mTLS client certificate.

## 15. `cnf["x5t#S256"]`: kiểm so khớp chứng chỉ mTLS

Với certificate-bound token, metadata thường có **xác nhận hash chứng chỉ**:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "<base64url-sha256-of-der-client-certificate>"
  }
}
```

Với profile RFC 8705, `x5t#S256` diễn đạt **base64url-encoded SHA-256 thumbprint** của client certificate ở dạng DER. RS lấy chứng chỉ Client được TLS layer xác thực và tính fingerprint tương ứng:

```javascript
import { createHash } from "node:crypto";

function tlsCertificateThumbprint(derCertificateBuffer) {
  if (!Buffer.isBuffer(derCertificateBuffer) ||
      derCertificateBuffer.length === 0) {
    throw new Error("missing_client_certificate");
  }

  return createHash("sha256")
    .update(derCertificateBuffer)
    .digest("base64url");
}
```

**Code chỉ tính thumbprint**, không triển khai xác thực kết nối mTLS. Trước khi so binding, RS/gateway phải xác minh chứng chỉ và trust configuration theo mô hình TLS/PKI, bảo đảm lấy đúng chứng chỉ đã được peer trình và không tin byte chứng chỉ từ một HTTP header do Client tự đặt.

Lưu ý `cnf["x5t#S256"]` và `cnf.jkt` là **hai cách diễn đạt ràng buộc khác nhau**, không hoán đổi; một là thumbprint **chứng chỉ TLS**, một là thumbprint **public JWK**.

## 16. DPoP và mTLS: chọn phương thức theo Client và hạ tầng

| Khía cạnh | **DPoP — RFC 9449** | **mTLS certificate-bound — RFC 8705** |
| --- | --- | --- |
| Bằng chứng bên gửi | JWT proof ký bằng private key | TLS Client chứng minh nắm private key trong handshake |
| Binding token | Public JWK thumbprint `cnf.jkt` | Client certificate thumbprint `cnf["x5t#S256"]` |
| Cách trình token tại RS | `Authorization: DPoP` + `DPoP` proof | Thường `Authorization: Bearer` trên kết nối mTLS |
| Bối cảnh request | `htm`, `htu`, `ath`, freshness, `jti`, nonce nếu có | TLS connection/certificate + token binding |
| Anti-replay proof | Cần kiểm tra `jti` và thời gian/nonce theo profile | Cơ chế TLS chống replay ở tầng kết nối; RS vẫn kiểm token và binding |
| Quản lý khóa | Key pair/JWK, khóa có thể gắn app/thiết bị | TLS cert, private key, PKI và vòng đời cert |
| Browser/public Client | Có thể triển khai nếu AS/RS/Client hỗ trợ | Browser thường không thuận tiện cho quản lý cert Client tùy biến |
| Backend service-to-service | Có thể dùng | Phù hợp hạ tầng quản lý mTLS/chứng chỉ tốt |
| Reverse proxy | Phải hiểu public URI để so `htu` | Phải bảo toàn/đưa chứng cứ mTLS qua trust boundary |
| Khi raw token bị lộ | Thiếu key ký proof → thường bị chặn | Thiếu TLS private key/cert → thường bị chặn |
| Nếu private key bị lộ | Có thể mất lợi thế sender-binding | Có thể mất lợi thế sender-binding |
| Chỉ cần token valid? | **Không** | **Không** |

**Không có phương thức tốt nhất cho mọi hệ thống.** DPoP thường giảm yêu cầu phân phối chứng chỉ PKI tới Client ứng dụng, còn mTLS phù hợp hệ thống backend có quản trị chứng chỉ đáng tin. Mức an toàn phụ thuộc cách **giữ khóa, xác minh binding, tránh downgrade và vận hành** chứ không chỉ nhãn công nghệ.

## 17. Opaque token và `cnf` qua introspection RFC 7662

Với opaque token, RS không thể tự đọc claim trong access token. AS phải cung cấp **token metadata ràng buộc** qua một kênh tin cậy nếu RS cần kiểm tra sender constraint.

Ví dụ RS introspect token DPoP-bound:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_T2&token_type_hint=access_token
```

AS đã xác thực/cho phép RS có thể trả:

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "cnf": {
    "jkt": "<jwk-thumbprint>"
  }
}
```

**`cnf` là metadata ràng buộc theo profile**, không phải thuộc tính bắt buộc của mọi response RFC 7662. Nếu một RS yêu cầu DPoP-bound token, **thiếu `cnf.jkt` không thể được diễn giải thành “chấp nhận bearer”**. Đó là không đủ bằng chứng ràng buộc cho route/profile yêu cầu, nên phải từ chối theo chính sách.

Đối với mTLS, introspection response có thể chứa `cnf["x5t#S256"]` như phần trước. RS phải so thumbprint đó với **chứng chỉ của kết nối đến RS** đã được xác thực, không so với chứng chỉ mà RS dùng để **gọi introspection AS**. Đây là hai kết nối và có thể có **hai identity khác nhau**:

```text
Client -> RS:
  certificate của Client khi trình mTLS-bound token.

RS -> AS /introspect:
  credential của chính RS để được phép hỏi token.

Không lấy certificate RS->AS làm proof Client->RS.
```

### AS cần bảo vệ endpoint introspection

RFC 7662 yêu cầu introspection endpoint được bảo vệ để caller không thể đọc metadata token tùy ý. AS cần **xác thực và phân quyền RS/caller**, giới hạn metadata trả về theo phạm vi cần thiết. RS chỉ dùng response từ **issuer đã cấu hình tin cậy**, qua TLS được kiểm tra chứng chỉ, không truy vấn tùy tiện một URL do Client cung cấp.

## 18. JWT access token có sender binding khác opaque ở điểm nào?

Với JWT access token, binding có thể nằm trong **claim `cnf` của JWT được ký**. RS phải:

1. Xác minh chữ ký, thuật toán, issuer và khóa hợp lệ từ cấu hình tin cậy.
2. Xác minh audience, time claims và token type/profile.
3. Đọc `cnf.jkt` hoặc `cnf["x5t#S256"]` **sau khi JWT đã được xác minh**, không tin claim của JWT chưa kiểm chữ ký.
4. Xác minh proof/chứng chỉ của request hiện tại và so binding.
5. Kiểm tra scope và quyền nghiệp vụ.

Với opaque token, bước 1–3 được **thay thế/bổ sung** bằng introspection trả metadata có thẩm quyền. Phần kiểm tra **request sender proof** vẫn tồn tại.

| Vấn đề | Opaque + introspection | JWT + local verification |
| --- | --- | --- |
| Lấy `cnf` | AS trả qua introspection/trust contract | RS đọc từ JWT đã xác minh |
| Kiểm tra trạng thái thu hồi | AS có thể trả `active:false` | Cần trạng thái bổ sung nếu muốn chặn trước `exp` |
| AS outage | RS phụ thuộc cache/introspection availability | Có thể xác minh cục bộ khi khóa và policy còn hợp lệ |
| Rủi ro downgrade | RS bỏ qua `cnf` của introspection | RS bỏ qua `cnf` của JWT |
| Chống replay sender proof | DPoP/mTLS verifier riêng theo request | Giống vậy |

**Token format không quyết định “Bearer hay sender-constrained”.** Đừng cho rằng JWT tự có proof-of-possession vì có chữ ký của AS; chữ ký JWT chứng minh **issuer**, không chứng minh **bên trình JWT đang giữ khóa của Client**.

## 19. Không được coi token DPoP như bearer khi bị thiếu proof

Giả sử AS cấp một opaque token **T2 gắn `cnf.jkt=K1`**. Kẻ tấn công lấy T2 nhưng không có private key K1.

**Sai:**

```text
if request has DPoP proof:
    verify DPoP
else:
    process Authorization: Bearer with token T2
```

Nếu token T2 có thể được chấp nhận ở nhánh bearer, **sender-constraining bị vô hiệu**.

**Đúng về mặt nguyên tắc:**

```text
token_metadata = trusted_introspection(T2)

if token_metadata.active != true:
    reject

if token_metadata indicates DPoP binding:
    require Authorization: DPoP and valid matching proof
else if token_metadata indicates mTLS certificate binding:
    require matching authenticated TLS client cert
else if bearer token is explicitly allowed for this route/client:
    evaluate bearer policy
else:
    reject

always check issuer + audience + scope + expiration + object rights
```

Nếu RS **chỉ cho phép sender-constrained token**, nó cần reject token thiếu binding theo contract ngay cả khi `active:true`. Nếu RS cho phép cả bearer token và sender-constrained token, **loại token phải được xác định từ metadata của AS**, không từ việc người gọi tự chọn header dễ dãi.

Không chấp nhận `cnf` “được gửi thêm” trong body/header do Client tự khai. Binding phải do **AS** phát hành và RS xác minh trên nguồn đáng tin.

## 20. Migrate từ Bearer sang sender-constrained như thế nào?

Việc bật DPoP/mTLS đồng loạt có thể làm hỏng Client cũ. Cần tiến trình chuyển đổi có giới hạn, không tạo cửa sau.

### Giai đoạn 1 — Kiểm kê

- Liệt kê **OAuth Client** và các loại public/confidential, loại grant, RS/audience được dùng.
- Xác định AS/RS hiện có hỗ trợ **DPoP, mTLS, metadata `cnf` và introspection** ở mức nào.
- Kiểm tra proxy, ingress, service mesh, mobile SDK, browser và hệ thống log.
- Đánh giá risk: bearer token lộ có thể được dùng đến đâu và mục tiêu giảm rủi ro cụ thể là gì?

### Giai đoạn 2 — Chuẩn hóa hợp đồng token

```yaml
# Cấu hình minh họa, không phải schema OAuth tiêu chuẩn.
resources:
  orders-api:
    allowed_token_presentation:
      - dpop
      - mtls
    require_sender_binding: true
    accepted_issuers:
      - https://auth.example.test
    required_metadata:
      - active
      - aud
      - exp
      - cnf
```

Nếu RS yêu cầu sender binding, AS phải trả đủ metadata hoặc cơ chế ràng buộc tin cậy khác. Không “tạm” cho qua bearer khi `cnf` chưa được triển khai trong AS/RS.

### Giai đoạn 3 — Rollout theo Client/audience

1. Cập nhật Client/SDK để giữ khóa/chứng chỉ đúng cách và gửi proof.
2. Cấu hình AS phát token mới **gắn sender binding**, không chỉ nhận proof mà vẫn phát bearer-only token.
3. Cấu hình RS xác minh `cnf` và proof; kiểm tra cả các đường đi qua proxy.
4. Phát hành token DPoP/mTLS **tách biệt theo client/profile**; quan sát lỗi trước khi bắt buộc.
5. Ngừng chấp nhận bearer token ở route/audience mục tiêu theo kế hoạch, đồng thời xử lý token bearer cũ còn hạn bằng transition policy rõ.

**Trong thời kỳ dual-stack**, không cho Client lấy một bearer token cũ rồi gửi kèm DPoP proof bất kỳ để nâng quyền hoặc qua kiểm tra. Loại token và proof phải khớp **AS-issued binding**.

## 21. Khóa DPoP và chứng chỉ mTLS cần vòng đời như thế nào?

Sender-constrained token thêm một lớp credential: **private key**.

| Tình huống | DPoP | mTLS |
| --- | --- | --- |
| Cấp khóa | Client tạo key pair với CSPRNG/crypto provider | Client có private key và chứng chỉ theo hạ tầng PKI |
| Lưu khóa | WebCrypto/OS keystore/secure enclave/HSM theo nền tảng | Keystore/HSM, workload secret manager, cert automation |
| Khả năng xuất private key | Hạn chế, ưu tiên non-exportable khi phù hợp | Hạn chế phân phối private key |
| Rotation | Khóa mới có thumbprint mới, cần AS cấp token bound mới | Cert mới có thumbprint mới, cần tính ảnh hưởng token cũ |
| Thu hồi | Revoke token/grant/refresh liên quan, buộc phát token theo khóa mới | Revoke/rotate cert + token liên quan; quản lý PKI/TLS |
| Mất khóa nhưng còn token | Token không thể dùng nếu không có proof hợp lệ | Token không thể dùng nếu không có client TLS private key |
| Compromise khóa | Đánh giá token ràng buộc với khóa đó | Đánh giá chứng chỉ/token và trust chain liên quan |

**Chỉ đổi private key không làm token cũ tự chuyển sang khóa mới.** Nếu token T2 gắn với `jkt(K1)`, proof ký bằng `K2` không thể thỏa binding T2. Client phải nhận **token mới từ AS** theo flow phù hợp.

Nếu ứng dụng dùng refresh token sender-constrained, AS còn cần kiểm tra rằng **refresh request** có proof/chứng chỉ gắn với chính refresh token theo profile. Mất khóa có thể cần **reauthorization**, không nên “mở khóa” refresh bằng cách bỏ proof tạm thời.

### Non-exportable key không đồng nghĩa miễn nhiễm XSS

Một khóa WebCrypto đánh dấu non-extractable có thể ngăn **xuất raw private key** bằng API, nhưng JavaScript độc hại đang chạy trong cùng origin có thể **gọi hàm ký** nếu nó có khả năng truy cập key handle/quyền tương ứng. DPoP giảm việc dùng token ở nơi khác khi chỉ token bị sao chép; nó **không thay thế** chống XSS, CSP, giới hạn bên thứ ba và bảo vệ phiên.

## 22. Ràng buộc refresh token và phát hiện replay

Với public Client, **RFC 9700 (OAuth 2.0 Security BCP)** yêu cầu cơ chế phòng chống replay phù hợp nếu AS phát refresh token, chẳng hạn:

- **Refresh token rotation:** mỗi refresh hợp lệ làm token cũ không dùng tiếp được; AS nhận ra reuse khi token đã tiêu thụ được trình lại.
- **Sender-constrained refresh token:** AS yêu cầu proof-of-possession khi Client trình refresh token theo profile được hỗ trợ.

Hai cơ chế có thể được kết hợp khi cần. Đừng nhầm:

| Sự kiện | Cơ chế |
| --- | --- |
| Cùng bearer access token gọi 10 API hợp lệ | **Không mặc định là replay**; token thường có thể dùng nhiều lần |
| Refresh token R1 đã ROTATED, lại được dùng | **Refresh reuse signal**; xử lý token family/grant theo policy |
| DPoP proof có `jti` đã chấp nhận xuất hiện lại | **DPoP proof replay**; reject proof theo freshness/replay policy |
| Attacker chỉ sao chép DPoP-bound token, không có private key | **Sender-binding failure**; reject request |
| Client mất private key của refresh token sender-bound | Không thể refresh như cũ; cần recovery/reauthorization hợp lệ |

**Rotation không thay thế sender-binding** nếu attacker dùng token trước Client hợp lệ và chỉ khi Client dùng sau mới phát hiện reuse. **Sender-binding không bảo đảm an toàn** khi attacker chiếm cả token và khóa. Kết hợp bảo vệ khóa, TTL, revocation, log redaction và user/device security vẫn cần.

## 23. Thu hồi sender-constrained access token có khác bearer không?

Về **trạng thái token**, hai kiểu vẫn phải hết hạn hoặc bị thu hồi khi cần. Điều khác là **điều kiện proof khi trình token**, không phải quyền miễn trừ revocation.

Với opaque token, AS có thể đánh dấu token/grant revoked hoặc không còn active; introspection mới trả:

```json
{
  "active": false
}
```

RS phải từ chối dù Client vẫn ký DPoP proof đúng hoặc trình mTLS cert đúng. **Proof hợp lệ không hồi sinh token inactive.**

Ngược lại, nếu AS trả `active:true` nhưng DPoP/mTLS binding sai, RS phải từ chối dù token còn hạn.

```text
case A: active=false, proof valid   -> REJECT
case B: active=true,  proof invalid -> REJECT
case C: active=true,  proof valid, wrong audience/scope -> REJECT
case D: active=true,  proof valid, rights valid -> MAY ALLOW
```

RFC 7009 định nghĩa revocation endpoint cho Client yêu cầu AS thu hồi token; nó không tự quyết định mọi sender-bound access token bị revoke có lan tới RS ngay không. Nếu RS cache introspection dương, **độ trễ thu hồi** vẫn cần được thiết kế.

## 24. Introspection caching: cache token metadata, không cache proof “đã hợp lệ” cho request sau

Opaque token thường cần introspection; để giảm tải AS, RS có thể cache metadata của **token cụ thể** trong TTL ngắn:

```text
cache_entry:
  issuer
  token_reference_hmac
  rs_identity
  active=true
  cnf.jkt or cnf["x5t#S256"]
  scope, audience, expires_at
  ttl / received_at
```

**Các nguyên tắc:**

1. Cache key phải tách issuer, RS/caller, tenant/trust domain và token khi các chiều này ảnh hưởng kết quả.
2. Cache dương phải có TTL giới hạn bởi `exp` nếu biết, policy thu hồi, clock skew margin và mức stale được chấp nhận.
3. Không lưu **raw token** trong khóa/log cache dễ bị đọc; có thể dùng HMAC fingerprint được bảo vệ.
4. **Binding metadata `cnf` có thể cache**, nhưng RS **vẫn phải kiểm chứng DPoP proof/chứng chỉ của từng request**. Một lần proof hợp lệ không cấp “vé vĩnh viễn” cho token.
5. Với DPoP, replay cache `jti` là **trạng thái khác** với cache introspection; TTL, quyền và khóa cache khác nhau.
6. Với mTLS, proof-of-possession diễn ra tại TLS connection; RS phải gắn request với kết nối/peer certificate đã xác thực.
7. Khi introspection cache hết hạn và AS timeout, **không dùng cache stale để cho phép**, trừ khi có một cơ chế độc lập đã được phê duyệt và đáp ứng chính sách; mặc định fail closed.

Ví dụ TTL bảo thủ:

```text
positive_ttl = min(
  configured_max_positive_ttl,
  remaining_access_token_lifetime - clock_safety_margin,
  revocation_staleness_budget,
  other_security_limits
)
if positive_ttl <= 0:
    do_not_cache_positive()
```

Nếu AS introspection **không trả `cnf`** cho token mà route yêu cầu sender binding, **không cache một quyết định “không cần proof”**; phải xử lý response là thiếu bằng chứng theo contract.

## 25. Fail closed khi lỗi AS, nonce service, replay cache hoặc TLS gateway

Sender-constrained token tạo các phụ thuộc bổ sung:

| Sự cố | Tác động | Hành vi đúng hướng |
| --- | --- | --- |
| AS introspection timeout | Không biết token active/binding mới nhất khi cache miss | Không cấp quyền, phản hồi lỗi hạ tầng thích hợp |
| Introspection response thiếu `cnf` bắt buộc | Không xác minh được binding | Từ chối token theo contract |
| DPoP proof sai chữ ký hoặc `ath` | Proof không hợp lệ | Từ chối request |
| DPoP proof hết freshness window | Không đáp ứng thời gian | Từ chối proof, cho Client tạo proof mới theo flow phù hợp |
| Replay cache không hoạt động | Không thể thực thi điều kiện `jti` single-use theo policy | Không lặng lẽ bỏ kiểm tra; fail closed với endpoint yêu cầu bảo vệ này |
| Nonce service lỗi | Không thể kiểm nonce theo policy | Không tự tắt nonce; xử lý lỗi/challenge có kiểm soát |
| mTLS cert bị thất lạc tại gateway | RS không có chứng cứ peer certificate | Không tin header do Client tự gửi; từ chối/fix trust boundary |
| AS trả `active:false` | Token inactive | Từ chối bất kể proof đúng |
| RS clock lệch | Sai freshness `iat` hoặc cache TTL | Đồng bộ NTP/chrony, leeway nhỏ, phát hiện clock health |
| Khóa riêng Client bị mất | Client không ký proof phù hợp | Xin token mới theo reauthorization/recovery, không downgrade |
| Token đủ proof nhưng thiếu scope | Không đủ quyền nghiệp vụ | `403` hoặc phản hồi authz thích hợp |

**Fail closed không nhất thiết là HTTP 401 cho mọi lỗi.** Nếu AS hoặc replay store không sẵn sàng, đó là vấn đề dịch vụ; có thể trả `503` phù hợp để Client không tưởng token chắc chắn sai. Proof không hợp lệ hay token inactive là một nhóm lỗi khác.

## 26. Reverse proxy và service mesh: tin vào chứng cứ của ai?

Một kiến trúc điển hình:

```text
Client --HTTPS/mTLS--> Edge Gateway --mTLS internal--> orders-api RS
                                           |
                                           +--> AS introspection
```

Ở kiến trúc này, **mTLS cert của kết nối Client → Gateway** không phải chứng chỉ của **kết nối Gateway → RS**. Nếu RS lấy peer certificate của internal connection, đó thường là chứng chỉ **Gateway**, không phải Client.

Để certificate-bound token hoạt động, cần một trong các thiết kế bảo vệ:

- **RS trực tiếp terminate mTLS Client** và kiểm chứng chỉ thật;
- **Gateway là policy enforcement point tin cậy** và kiểm token/cert binding tại ingress;
- Gateway chuyển một **assertion/metadata đã được xác thực và toàn vẹn** về chứng chỉ Client qua kênh nội bộ có trust boundary rõ, RS chỉ tin gateway đã định danh và chống header spoofing.

**Không tin `X-Client-Cert` hay `X-SSL-Client-Cert` chỉ vì tên header nghe có vẻ bảo mật.** Client có thể tự gửi header này nếu gateway không xóa hoặc bảo vệ nó.

DPoP có thể thuận tiện hơn với TLS-terminating proxy vì proof ở HTTP layer, nhưng RS vẫn phải xác định đúng public URL cho `htu` và bảo vệ header DPoP qua chuỗi proxy. Một reverse proxy tự rewrite method/path hoặc loại bỏ header có thể làm proof không hợp lệ.

## 27. Ví dụ policy RS: kiểm active trước, proof sau, quyền cuối cùng

Ví dụ **JavaScript giả mã** tập trung vào việc **không downgrade**; các hàm kiểm mật mã, introspection và business authorization được giả định đã được triển khai bằng thư viện tin cậy:

```javascript
const RESOURCE_POLICY = Object.freeze({
  issuer: "https://auth.example.test",
  audience: "https://orders-api.example.test",
  requiredScope: "orders.read",
  acceptedPresentation: ["DPoP", "MTLS"],
  requireSenderBinding: true
});

async function authorizeRequest(request, deps) {
  // Parse duy nhất một credential nguồn tin cậy.
  const presented = deps.parseAuthorization(request);
  if (!presented.ok) return { allow: false, reason: "missing_or_invalid_auth" };

  // Có thể trả metadata cache còn hạn, tách issuer/RS/tenant.
  const metadata = await deps.getTrustedTokenMetadata(presented.token);
  if (!metadata || metadata.active !== true) {
    return { allow: false, reason: "inactive_or_unverified_token" };
  }
  if (metadata.iss !== RESOURCE_POLICY.issuer ||
      !deps.audienceMatches(metadata.aud, RESOURCE_POLICY.audience)) {
    return { allow: false, reason: "wrong_issuer_or_audience" };
  }
  if (!deps.isWithinLifetime(metadata)) {
    return { allow: false, reason: "expired_or_not_yet_valid" };
  }

  const binding = metadata.cnf;
  if (binding &&
      typeof binding.jkt === "string" &&
      typeof binding["x5t#S256"] === "string") {
    // Ví dụ không định nghĩa profile kết hợp nhiều binding.
    return { allow: false, reason: "unsupported_combined_binding" };
  }
  if (typeof binding?.jkt === "string") {
    if (!RESOURCE_POLICY.acceptedPresentation.includes("DPoP") ||
        presented.scheme !== "DPoP") {
      return { allow: false, reason: "dpop_required" };
    }
    // verifyDpopForCurrentRequest phải kiểm chữ ký, JWK, jkt,
    // htm, htu, ath, iat, jti, nonce và replay cache.
    if (!(await deps.verifyDpopForCurrentRequest(request, presented, binding.jkt))) {
      return { allow: false, reason: "invalid_dpop_proof" };
    }
  } else if (typeof binding?.["x5t#S256"] === "string") {
    if (!RESOURCE_POLICY.acceptedPresentation.includes("MTLS") ||
        presented.scheme !== "Bearer" ||
        !deps.hasAuthenticatedClientCertificate(request) ||
        !deps.matchesMtlsCertificateBinding(request, binding["x5t#S256"])) {
      return { allow: false, reason: "invalid_mtls_binding" };
    }
  } else {
    // Route này chỉ nhận sender-constrained token.
    // Không tự cho qua Bearer khi thiếu cnf.
    return { allow: false, reason: "required_sender_binding_missing" };
  }

  // Proof hợp lệ không thay các điều kiện authorization.
  if (!deps.hasScope(metadata.scope, RESOURCE_POLICY.requiredScope)) {
    return { allow: false, reason: "insufficient_scope" };
  }
  if (!(await deps.canReadOrder(metadata, request.params.orderId))) {
    return { allow: false, reason: "forbidden_order" };
  }

  return { allow: true, principal: metadata.sub ?? null };
}
```

**Không dùng đoạn mã này trực tiếp như một implementation production**:

- Phải kiểm tra **phương thức trình token được phép cho mỗi binding** và xác định chính xác token type theo hợp đồng, không chỉ dựa vào `presented.scheme` ở một nhánh.
- `parseAuthorization` phải xử lý header trùng, nhiều nguồn token, kích thước và cú pháp theo tiêu chuẩn.
- `verifyDpopForCurrentRequest` cần triển khai đúng RFC 9449 bằng thư viện JOSE đáng tin cậy, không chỉ giải mã JWT và so `jti`.
- `matchesMtlsCertificateBinding` phải dùng chứng chỉ **đã được TLS xác thực** hoặc assertion gateway có trust boundary đáng tin.
- `getTrustedTokenMetadata` phải phân loại **AS outage** khác `active:false`, không trả `null` rồi khiến mọi sự cố bị hiểu nhầm là token bị revoke.
- Phân quyền token đủ scope nhưng sai tenant/owner vẫn phải bị từ chối.

Điểm mấu chốt là **chọn kiểu binding theo metadata đáng tin từ AS và không fallback về Bearer khi không có proof**.

## 28. Mã lỗi HTTP và challenge theo profile

Không phải mọi lỗi sender-binding đều là scope error:

| Tình huống | Kết quả thường phù hợp |
| --- | --- |
| Thiếu token được yêu cầu | `401` với challenge phù hợp |
| Token expired/revoked hoặc sai audience | `401 invalid_token` theo profile |
| DPoP proof thiếu/sai chữ ký/`ath`/`jkt` | Từ chối theo DPoP authorization/challenge rules |
| DPoP nonce bắt buộc nhưng thiếu hoặc sai | Challenge/nonce negotiation theo RFC 9449 |
| mTLS certificate không khớp token | Từ chối token-bound request; TLS handshake có thể thất bại trước HTTP |
| Token valid + proof valid nhưng thiếu scope | `403 insufficient_scope` khi phù hợp |
| Token đúng scope nhưng không có quyền object | `403` hoặc `404` theo chính sách |
| AS introspection/replay-store outage | `503` hoặc lỗi hạ tầng phù hợp; không cấp quyền |
| Bị rate limit do hành vi bất thường | `429` khi phù hợp; không tự đánh dấu token invalid |

Ví dụ Bearer challenge (chỉ dành cho bearer token nếu endpoint/profile hỗ trợ):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Với DPoP-bound token, cần **DPoP-aware error/challenge flow** theo RFC 9449; không trả generic Bearer-only hướng dẫn Client trình DPoP token như Bearer. Nếu AS/RS yêu cầu server nonce, Client phải cập nhật nonce theo phản hồi hợp lệ, không gửi raw token vào URL để “làm mới proof”.

Lỗi token endpoint cho Client authentication/grant (`invalid_client`, `invalid_grant`) khác lỗi của RS khi **access token** hoặc sender proof không hợp lệ. Đừng gộp mọi lỗi thành `invalid_token` rồi gây refresh storm.

## 29. Giám sát và audit mà không rò token, khóa hay chứng chỉ

Sender-constrained tăng tín hiệu có ích nhưng cũng tăng rủi ro rò telemetry:

| Metric/event | Dùng để làm gì? | Không nên ghi |
| --- | --- | --- |
| `dpop_proof_validation_failure_total` | Phân biệt chữ ký, `htm`/`htu`/`ath` sai | Raw proof JWT và raw access token |
| `dpop_jti_replay_rejected_total` | Phát hiện proof replay theo key/receiver | `jti` không cần thiết trong nhãn metric công khai |
| `dpop_nonce_challenge_total` | Theo dõi nonce handshake/Client retry | Nonce và toàn bộ token vào log |
| `mtls_binding_mismatch_total` | Phát hiện cert thumbprint không khớp | Private key, TLS session secrets |
| `sender_bound_tokens_issued_total` | Tỉ lệ token thực sự ràng buộc ở AS | Raw token hoặc mối liên hệ user–token không kiểm soát |
| `bearer_fallback_blocked_total` | Phát hiện nỗ lực downgrade | Token trong URL/header log |
| `introspection_binding_missing_total` | AS/RS contract không trả `cnf` | Dump response nhạy cảm vào APM |
| `introspection_cache_hit_ratio` | Tối ưu hiệu năng và TTL | Raw token làm cache key log |
| `revocation_commit_to_enforced_ms` | Đo trễ chặn token ở mọi RS | Chỉ đo DB commit rồi khẳng định RS đã chặn |
| `tls_peer_cert_validation_failure_total` | Theo dõi trust boundary/PKI | Toàn bộ cert chain nhạy cảm không cần thiết |

Nếu cần liên kết request theo token, có thể tính **token fingerprint HMAC nội bộ** bằng khóa telemetry riêng. Fingerprint vẫn có thể liên kết hành vi và cần RBAC/retention, không được đưa vào metric label cardinality cao một cách vô hạn.

### Nhận diện lỗi vận hành

Một đợt `htu_mismatch` sau deployment có thể do gateway đổi public path rewrite, không nhất thiết là tấn công. Một đợt TLS cert mismatch có thể do certificate rotation chưa đồng bộ. **Không tự tắt sender validation để sửa lỗi availability**; xác định đúng chỗ không nhất quán rồi sửa contract/trust boundary.

## 30. Checklist kiểm thử bearer và sender-constrained token

| Tình huống | Kỳ vọng bảo mật |
| --- | --- |
| Bearer access token hợp lệ trên route hỗ trợ bearer | RS kiểm active/issuer/audience/scope/permission |
| Bearer token bị sao chép, không có sender binding | Có thể được dùng lại về mặt bearer; giám sát và giảm thiểu phù hợp |
| Route yêu cầu sender binding nhưng token thiếu `cnf` | RS từ chối, không fallback |
| DPoP-bound token được trình bằng `Authorization: Bearer` | RS từ chối downgrade |
| DPoP-bound token có `DPoP` header nhưng scheme sai | RS từ chối theo profile |
| Proof ký bởi khóa khác `cnf.jkt` | RS từ chối |
| Proof bị sửa payload/chữ ký | Verify chữ ký thất bại |
| Header `alg=none` hoặc thuật toán không được phép | RS từ chối |
| Public JWK/`typ` không hợp lệ | RS từ chối |
| `ath` tạo từ access token khác | RS từ chối |
| `htm` khác HTTP method | RS từ chối |
| `htu` khác public URI đích | RS từ chối |
| `htu` đúng nhưng request query/body khác | Test nhận biết DPoP không ký toàn bộ body/query; authorization vẫn phải bảo vệ |
| `iat` quá cũ/quá xa tương lai | RS từ chối theo freshness policy |
| `jti` được replay ở RS instance khác | Shared replay defense phải chặn theo policy |
| Replay cache outage | Không lặng lẽ bỏ kiểm tra |
| Server nonce sai/thiếu khi đã yêu cầu | RS/AS reject/challenge đúng profile |
| DPoP client mất khóa sau khi được cấp token | Không sử dụng token đó bằng key mới; recovery đúng |
| mTLS-bound token dùng cùng cert đúng | RS verify cert and binding |
| mTLS-bound token dùng cert khác | RS từ chối |
| Gateway tự tạo header `X-Client-Cert` từ Client không tin cậy | Header spoof không thể giả binding |
| TLS Client certificate không được xác minh | RS không chấp nhận thông tin peer certificate |
| RS lấy nhầm chứng chỉ RS→AS làm Client→RS proof | Test phát hiện và chặn |
| Opaque introspection `active:false` với DPoP proof đúng | RS vẫn từ chối |
| Introspection trả thiếu audience/exp theo hợp đồng bắt buộc | RS từ chối/không cache dương |
| Opaque token đúng binding nhưng thiếu scope | RS trả lỗi thiếu quyền phù hợp |
| Opaque token đủ scope nhưng sai tenant/object | RS từ chối ở tầng nghiệp vụ |
| RS cache `cnf` từ trước, request mới có proof sai | RS từ chối **mỗi request** |
| AS revoke trong khi RS còn cache dương | Giới hạn thời gian stale/invalidation đúng SLO |
| AS timeout và cache hết TTL | Fail closed |
| DPoP token được trình tới RS audience khác | RS từ chối |
| Client thực hiện refresh bằng proof/key khác binding refresh token | AS từ chối theo profile |
| Chuyển từ Bearer sang DPoP và còn token Bearer cũ | Migration không tạo bypass |
| Bảo vệ log/APM | Không chứa raw access/refresh token, proof JWT hoặc private key |

**Unit test** cần fake clock, parser/schema tests, chữ ký/proof failure cases và token policy; **integration test** cần AS–RS introspection với `cnf` thực, TLS/proxy boundary; **end-to-end test** cần nhiều RS instance, load balancer, cache và revoke. Chỉ test proof hợp lệ một lần ở một node **chưa chứng minh chống replay hoạt động trong cụm**.

## 31. Case study: backend B2B dùng opaque token qua API Gateway

Một nền tảng B2B có:

- **Authorization Server** phát opaque access token.
- **billing-worker** và **orders-worker** là hai confidential Client tách biệt.
- **orders-api** đặt sau API Gateway/Service Mesh, có introspection cache dương tối đa 5 giây.
- Trước đây Client dùng **Bearer token**; hệ thống muốn giảm rủi ro khi proxy log bị lộ.

### Phương án A — chỉ giới hạn Bearer token và cải thiện log

Client tiếp tục gửi:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_A1
```

Nhóm vận hành loại bỏ raw token khỏi log, bật TLS, giới hạn scope/audience/lifetime, audit và rate limit. Đây là những **biện pháp vẫn cần** nhưng không ngăn việc một bản sao bearer token bị lấy từ Client rồi sử dụng qua mạng khác.

### Phương án B — DPoP-bound opaque token

Mỗi Client có key pair riêng, AS phát opaque token với `cnf.jkt`. Khi gọi `orders-api`:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: DPoP otk_example_D2
DPoP: <signed-proof-for-orders-42>
```

Gateway/RS cần giữ DPoP header, xác định đúng public URI cho `htu`, kiểm proof và so `cnf.jkt` từ introspection. Nếu attacker chỉ lấy `otk_example_D2`, không có private key thì request bị từ chối. Nếu attacker đánh cắp cả private key, cần xem lại threat model và các lớp bảo vệ khác.

### Phương án C — mTLS certificate-bound opaque token

Backend service dùng mTLS tới gateway. AS phát token gắn `cnf["x5t#S256"]`. Gateway có thể là nơi kiểm binding nếu được xác định rõ là **policy enforcement point**, hoặc truyền kết quả xác minh có integrity tới RS theo contract tin cậy.

Nếu gateway terminate mTLS mà RS lại so **cert nội bộ của gateway**, tất cả Client có thể bị nhầm hoặc được xác minh sai. Việc sửa là **bảo toàn identity của mTLS peer**, không chuyển sang header do Client tự khai.

### Quyết định cho hệ thống

| Vấn đề | Điều phải trả lời |
| --- | --- |
| Client nào giữ được khóa/cert an toàn? | Keystore, HSM, workload identity, rotation |
| Có cần đa vùng/đa gateway? | Shared DPoP replay state hoặc kiến trúc phù hợp |
| AS trả metadata binding nào? | `cnf.jkt` hay `cnf["x5t#S256"]` theo profile |
| Gateway terminate TLS ở đâu? | Ai xác minh mTLS certificate và RS tin bằng cách nào |
| Đảm bảo RS không downgrade? | Token type/policy dựa trên AS-issued metadata |
| Thời gian chặn sau revoke? | Introspection TTL, invalidation, replica lag và SLO |
| Token hết hạn hoặc key rotation? | Xin token mới bound với key/cert mới |
| Có bảo vệ data access không? | Audience, scope, tenant và object-level authorization |

**Kết quả mong muốn:** Một token bị lấy cắp từ log **không đủ** để truy cập nếu Client sử dụng sender-bound token đúng cách, còn request hợp lệ vẫn được xác minh toàn diện ở RS.

## 32. Những hiểu lầm thường gặp

1. **“Bearer token có chữ ký JWT thì tự là sender-constrained.”** Sai: JWT signature xác nhận issuer, không chứng minh bên gửi giữ khóa Client.
2. **“Opaque token không thể dùng DPoP vì RS không đọc được claim.”** Sai: RS có thể nhận `cnf.jkt` từ introspection có thẩm quyền.
3. **“Chỉ thêm header DPoP vào request bearer là đã ràng buộc token.”** Sai: AS phải cấp binding và RS so khớp.
4. **“DPoP có `jti` nên token không cần xác minh `active`.”** Sai: proof và token validation là hai lớp khác nhau.
5. **“Có DPoP proof đúng là được mọi scope.”** Sai: vẫn cần scope, audience và quyền nghiệp vụ.
6. **“DPoP ký toàn bộ HTTP body và query.”** Sai: proof có `htm`, `htu` theo profile và `ath`, không phải chữ ký toàn bộ request.
7. **“`ath` là thumbprint public JWK.”** Sai: `ath` là hash access token, còn `jkt` là JWK thumbprint.
8. **“`cnf.jkt` và `cnf.x5t#S256` tương đương.”** Không: chúng ràng buộc những đối tượng khác nhau.
9. **“mTLS dùng để xác thực Client tại AS nghĩa là token cấp ra tự certificate-bound.”** Không mặc định; cần profile phát hành và RS enforcement.
10. **“mTLS certificate-bound token không thể đi qua proxy.”** Có thể, nhưng cần trust boundary và proof forwarding/enforcement được bảo vệ.
11. **“`X-Client-Cert` do request gửi lên là bằng chứng mTLS.”** Sai: header có thể bị giả nếu không qua gateway đã xác thực.
12. **“DPoP ở RS không cần replay cache nếu JWT còn trong `iat` window.”** Không: proof có thể bị replay trong cửa sổ nếu không ngăn.
13. **“DPoP key non-exportable thì XSS không làm gì được.”** Sai: script độc hại có thể cố dùng khả năng ký trong origin bị chiếm.
14. **“Mất private key vẫn dùng token với key mới được.”** Sai: binding không tự thay đổi; cần cấp token mới.
15. **“Sender-constrained token không cần HTTPS.”** Sai: TLS bảo vệ request, proof, response và hạ tầng.
16. **“Sender constraint tự thu hồi token khi AS revoke.”** Không; thu hồi vẫn cần cơ chế trạng thái và RS cache policy.
17. **“Một lần DPoP proof valid ở cache miss là đủ cho các request sau.”** Sai: proof hiện tại phải được xác minh theo request.
18. **“DPoP-bound token được dùng như Bearer nếu thư viện Client quên proof.”** Sai: đây là downgrade.
19. **“Public Client có DPoP thì không cần PKCE.”** Không: PKCE bảo vệ authorization code flow; DPoP có vai trò khác.
20. **“Private key bị chiếm thì DPoP vẫn bảo đảm không lạm dụng được token.”** Không; attacker có thể ký proof nếu kiểm soát khóa.
21. **“Bị thiếu `cnf` trong introspection có thể mặc định token là bearer khi route yêu cầu sender-binding.”** Sai: không đủ bằng chứng và phải từ chối.
22. **“Dùng mTLS giữa RS và AS chứng minh Client đã mTLS với RS.”** Sai: hai kết nối phục vụ hai identity khác nhau.

## 33. Câu hỏi tự kiểm tra

1. Bearer access token khác sender-constrained token ở bằng chứng nào phải trình khi gọi RS?
2. Vì sao access token dạng opaque vẫn có thể bị replay nếu không ràng buộc bên gửi?
3. Token format, token validation và token presentation là ba trục kiến trúc khác nhau như thế nào?
4. Cơ chế nào giúp RS biết DPoP-bound opaque token được gắn với public key nào?
5. Với DPoP, `Authorization` và `DPoP` header đóng các vai trò khác nhau ra sao?
6. Vì sao một DPoP proof ký đúng nhưng `cnf.jkt` không khớp token vẫn phải bị từ chối?
7. `ath` được tính từ dữ liệu nào? Nó khác `jkt` và hash token khi lưu như thế nào?
8. `htm`, `htu`, `iat`, `jti` và nonce giúp giới hạn replay ở những chiều nào?
9. Vì sao không được chỉ decode proof JWT rồi tin public JWK và claims?
10. DPoP proof có bảo vệ query string hoặc HTTP request body khỏi bị thay đổi không?
11. Khi reverse proxy rewrite path/host, RS nên xác định public URI đích bằng cách nào?
12. Vì sao `jti` replay cache phải có atomic insert và xem xét nhiều RS instance?
13. mTLS client authentication khác certificate-bound access token ở điểm nào?
14. `cnf["x5t#S256"]` được tính từ chứng chỉ nào? Vì sao không dùng cert RS→AS?
15. Nếu mTLS terminate ở Gateway, RS cần chứng cứ gì để tin đã có Client certificate đúng?
16. So sánh lợi ích và chi phí vận hành giữa DPoP và mTLS cho mobile/public Client và service backend.
17. Khi RS yêu cầu sender-bound token nhưng introspection thiếu `cnf`, hành vi nào là an toàn?
18. Nếu attacker lấy cả token và private key, sender-constraining còn ngăn được những gì?
19. Đổi DPoP private key hoặc mTLS certificate tác động thế nào tới token đã phát?
20. Vì sao public Client có DPoP vẫn cần PKCE với Authorization Code Flow?
21. Refresh token rotation và sender-constrained refresh token khác nhau thế nào trong phát hiện/ngăn replay?
22. Proof hợp lệ nhưng AS trả `active:false` thì RS phải xử lý ra sao?
23. Vì sao cache introspection metadata có thể được phép nhưng cache “proof valid vĩnh viễn” là sai?
24. Những trường hợp outage nào phải fail closed, và vì sao không phải tất cả đều trả `401 invalid_token`?
25. Hãy thiết kế kế hoạch migration Bearer → DPoP hoặc mTLS sao cho không tạo fallback/downgrade.
26. Những end-to-end test nào chứng minh AS, RS, Gateway, replay cache và revocation phối hợp đúng?

**Ghi nhớ:** **Bearer token** dựa vào việc nắm giữ giá trị token; một bản sao token có thể bị sử dụng trong phạm vi còn hiệu lực. **Sender-constrained token** ràng buộc access token với **khóa DPoP** hoặc **chứng chỉ mTLS**, yêu cầu bên gửi chứng minh quyền giữ credential tương ứng ở mỗi request theo profile. Với **opaque access token**, RS có thể lấy binding metadata **`cnf.jkt`** hoặc **`cnf["x5t#S256"]`** qua **introspection RFC 7662**; phải xác minh proof/cert đúng, chống replay và **không fallback về bearer** khi token yêu cầu sender binding. DPoP/mTLS giảm nguy cơ khi **chỉ token bị sao chép**, nhưng không thay thế **TLS, chống lộ private key, PKCE khi áp dụng, scope, issuer, audience, expiry, object-level authorization, revocation, cache TTL và fail-closed**. Kiến trúc an toàn phải bảo vệ cả **đường phát hành token, đường trình token và nơi xác minh token**.
