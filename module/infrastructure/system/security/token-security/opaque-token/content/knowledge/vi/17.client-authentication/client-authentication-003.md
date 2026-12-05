# Private key JWT trong xác thực OAuth Client

**Chương:** Client authentication  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **Authorization Server (AS)** cần xác định ứng dụng nào đang gọi token endpoint và liệu ứng dụng đó có được phép sử dụng grant đang yêu cầu hay không. Với **confidential Client** có khả năng bảo vệ khóa riêng, một phương thức xác thực là **`private_key_jwt`**: Client tạo một **JWT assertion được ký bằng private key** và gửi nó đến AS; AS kiểm chữ ký bằng public key đã đăng ký cho Client.

Điều dễ nhầm nhất là có **hai loại token/giá trị hoàn toàn khác nhau** trong cùng giao dịch:

- **Client assertion JWT:** bằng chứng **xác thực Client tại AS**, sống rất ngắn, có audience hướng tới **AS**. Client tự tạo và ký assertion này.
- **OAuth access token:** credential do **AS phát hành** sau khi kiểm tra Client và grant. Access token có thể là **opaque token** không mang claims đọc được; nó có audience hướng tới **Resource Server (RS)** và được RS xác minh, thường bằng **introspection (RFC 7662)**.

**Dùng `private_key_jwt` không có nghĩa access token phải là JWT.** Một AS hoàn toàn có thể xác thực Client bằng JWT ký số nhưng phát opaque access token, giữ trạng thái scope, audience, hạn dùng và thu hồi ở phía AS.

Bài học trình bày bản chất của `private_key_jwt`, cách đăng ký public key, tạo và kiểm JWT assertion, các yêu cầu chống replay, quản lý vòng đời khóa, xử lý lỗi và mối liên hệ với opaque access token trong một hệ thống OAuth 2.0 an toàn.

## 1. Tại sao cần xác thực OAuth Client?

`client_id` là một **định danh công khai**, không phải mật khẩu. Nếu token endpoint chỉ kiểm tham số `client_id=orders-bff` mà không kiểm bằng chứng tương ứng, kẻ khác có thể tự nhận là ứng dụng `orders-bff`.

Với confidential Client, AS sử dụng một **phương thức xác thực Client đã đăng ký** để xác định bên yêu cầu token đang kiểm soát credential của Client. Trong `private_key_jwt`, credential gốc là **private key**, còn JWT assertion là **bằng chứng được tạo riêng cho một yêu cầu trong khoảng thời gian ngắn**.

| Thành phần | Vai trò trong ví dụ |
|---|---|
| **Confidential OAuth Client** | `orders-bff`, backend có kho khóa riêng hoặc quyền ký qua KMS/HSM. |
| **Authorization Server** | `https://auth.example.test`, quản lý đăng ký Client và token endpoint. |
| **Public key/JWKS** | Thông tin xác minh chữ ký được AS tin cậy gắn với `orders-bff`. |
| **Private key** | Chỉ Client hoặc dịch vụ ký tin cậy được phép sử dụng; không gửi tới AS. |
| **Resource Server** | `orders-api`, nhận access token do AS phát hành. |

### Xác thực Client khác xác thực người dùng

`private_key_jwt` chứng minh **OAuth Client** đang trình một bằng chứng ký hợp lệ. Nó **không xác thực người dùng cuối** và không tạo quyền truy cập thay mặt người dùng nếu grant chưa đáp ứng điều kiện.

Trong Authorization Code flow, AS còn phải xác thực/đánh giá quyền người dùng, kiểm authorization code và PKCE. Trong Client Credentials, AS kiểm quyền dịch vụ của chính Client. Việc Client xác thực thành công **không tự khiến mọi scope/audience được cấp**.

## 2. Private key JWT khác những cơ chế nào?

| Cơ chế | Credential/bằng chứng tại AS | Tình huống thường phù hợp | Hạn chế chính |
|---|---|---|---|
| **`client_secret_basic`** | Client secret gửi qua HTTP Basic trên TLS. | Confidential Client có kho secret an toàn. | Secret đối xứng phải được bảo vệ ở cả phía Client và AS. |
| **`client_secret_post`** | Client secret trong body token request. | Khi AS cho phép, nhưng thường ít được ưu tiên. | Secret có thể dễ lọt vào log/body capture; cần bảo vệ chặt. |
| **`private_key_jwt`** | JWT assertion ký bởi private key; AS xác minh qua public key đã đăng ký. | Backend/daemon có khả năng bảo vệ khóa và ký bất đối xứng. | Cần quản lý khóa, clock, chống replay và key rotation. |
| **`client_secret_jwt`** | JWT assertion ký bằng secret dùng chung. | Môi trường hỗ trợ phương thức JWT đối xứng này. | Vẫn phải chia sẻ và bảo vệ secret ở hai phía. |
| **mTLS client authentication** | Client chứng minh sở hữu private key qua TLS handshake và chứng chỉ. | Hệ thống có PKI/mTLS phù hợp. | Vận hành chứng chỉ/TLS và ranh giới proxy phức tạp hơn. |
| **Public Client + PKCE** | Không có client secret/private key có thể giữ kín theo cách confidential Client. | SPA hoặc native app. | PKCE bảo vệ authorization code, **không phải xác thực confidential Client**. |

**Không đặt private key của `private_key_jwt` trong JavaScript chạy ở trình duyệt hoặc đóng cứng trong ứng dụng di động.** Những môi trường đó không thể giữ credential cố định kín trước người dùng/người có quyền kiểm tra ứng dụng. Muốn dùng `private_key_jwt`, đặt phần ký ở backend có khả năng bảo vệ khóa, chẳng hạn mô hình Backend for Frontend (BFF).

### Cũng không phải JWT Bearer Authorization Grant

RFC 7523 cho phép JWT assertion dùng trong **hai mục đích** khác nhau:

1. **Client authentication:** dùng tham số `client_assertion_type` và `client_assertion` để xác thực Client, trong khi `grant_type` vẫn có thể là `authorization_code`, `client_credentials` hoặc `refresh_token`.
2. **JWT Bearer Authorization Grant:** dùng `grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer` và tham số `assertion` làm một *grant* theo chính sách AS.

Hai cơ chế có thể cùng dùng JWT nhưng **không được đánh đồng**. `private_key_jwt` trong bài là **phương thức Client authentication**, không phải yêu cầu tất cả Client chuyển sang JWT Bearer Grant.

## 3. Đăng ký Client và public key với Authorization Server

Trước khi sử dụng `private_key_jwt`, Client cần được đăng ký với AS. Một bản ghi cấu hình khái niệm:

```json
{
  "client_id": "orders-bff",
  "token_endpoint_auth_method": "private_key_jwt",
  "token_endpoint_auth_signing_alg": "PS256",
  "jwks_uri": "https://keys.example.test/orders-bff/jwks.json",
  "grant_types": ["authorization_code", "refresh_token"]
}
```

Ví dụ trên mang tính minh họa; AS có thể sử dụng **đăng ký tĩnh** thay vì Dynamic Client Registration. Các tên metadata `token_endpoint_auth_method`, `token_endpoint_auth_signing_alg` và `jwks_uri` liên quan đến các đặc tả đăng ký/khám phá tương ứng; không phải mọi sản phẩm hỗ trợ toàn bộ trường hoặc cùng thuật toán.

Đặc biệt:

- **`client_id`** định danh Client trong phạm vi AS, **không phải bí mật**.
- **`token_endpoint_auth_method=private_key_jwt`** chỉ ra phương thức xác thực mà AS yêu cầu.
- **`token_endpoint_auth_signing_alg`** là thuật toán ký đã thống nhất. Một số AS dùng danh sách thuật toán được phép ở cấp hệ thống hoặc chính sách riêng.
- **`jwks_uri`** là địa chỉ AS lấy **public keys** từ một nguồn đã đăng ký đáng tin cậy. Một triển khai khác có thể đăng ký trực tiếp tài liệu `jwks`.
- **`grant_types`** giới hạn các grant Client được phép dùng. Xác thực bằng private key không bỏ qua giới hạn này.

### Ví dụ JWKS công khai

AS có thể biết khóa xác minh của Client qua một **JSON Web Key Set (JWKS)**:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "orders-bff-key-2026-12",
      "use": "sig",
      "alg": "PS256",
      "n": "BASE64URL_PUBLIC_MODULUS_EXAMPLE",
      "e": "AQAB"
    }
  ]
}
```

**Các giá trị khóa ở đây là placeholder, không phải RSA key hợp lệ.** Đặc tả JWK/JWKS được mô tả trong RFC 7517. Trường `kid` hỗ trợ xác định khóa đang được dùng khi có nhiều khóa công khai; nó **không phải bằng chứng riêng rằng khóa đáng tin**. AS vẫn phải ràng buộc khóa được chọn với **đăng ký của đúng Client**.

**Tuyệt đối không công bố các thành phần private JWK** như `d`, `p`, `q` hoặc private key PEM. Client chỉ công bố phần **public**; private key phải nằm trong nơi có khả năng bảo vệ quyền ký, ví dụ secret manager phù hợp, KMS hoặc HSM.

### AS có được lấy khóa từ URL bất kỳ trong JWT header?

Không. Một JWT có thể chứa các header liên quan đến khóa như `kid`, `jku` hoặc `x5u`. AS **không được coi URL do assertion tự chỉ định là nguồn khóa đáng tin**, nếu không kẻ tấn công có thể điều hướng AS tải khóa của họ hoặc gây SSRF.

Chỉ dùng **nguồn public key đã đăng ký và được cho phép** cho Client. Nếu có JWKS URI, cần bảo vệ TLS, giới hạn host/địa chỉ, redirect, thời gian tải, kích thước, cache và quản lý rotation để tránh lỗi SSRF/supply-chain.

## 4. JWT assertion chứa những gì?

JWT assertion là một **JWS (JWT ký số)** theo RFC 7515/7519, thường có ba đoạn Base64URL:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Khác với opaque access token, JWT assertion có **header và payload đọc được sau khi giải mã Base64URL**. Đọc được không có nghĩa đáng tin: **AS chỉ được tin claims sau khi xác minh chữ ký và mọi điều kiện liên quan**.

### Ví dụ protected header

```json
{
  "alg": "PS256",
  "typ": "JWT",
  "kid": "orders-bff-key-2026-12"
}
```

`alg` chỉ ra thuật toán ký; nó phải phù hợp với **danh sách được AS cho phép cho Client**. `kid` giúp chọn đúng public key **đã được đăng ký**. `typ` ở đây là metadata minh họa, không thay cho việc xác định **đây là client assertion** trong ngữ cảnh token endpoint.

Không cho Client chọn tùy ý thuật toán hoặc sử dụng `alg=none`. Với `private_key_jwt` cần **chữ ký bất đối xứng** được AS hỗ trợ, không tự đổi sang `HS256` dựa trên dữ liệu nhận từ JWT.

### Ví dụ payload

```json
{
  "iss": "orders-bff",
  "sub": "orders-bff",
  "aud": "https://auth.example.test/oauth2/token",
  "iat": 1893455400,
  "exp": 1893455460,
  "jti": "assertion-7f8e2c19-unique"
}
```

Các giá trị epoch và định danh trên chỉ minh họa; `exp - iat = 60` giây. Một client assertion thật phải được tạo mới theo thời gian hiện tại và ký bằng private key được bảo vệ.

| Claim | Ý nghĩa và kiểm tra |
|---|---|
| **`iss` (issuer)** | Với JWT client authentication theo RFC 7523, **định danh Client** phát hành assertion; phải khớp Client được xác thực. |
| **`sub` (subject)** | Trong Client authentication, cũng là **`client_id`**, không phải ID người dùng cuối. |
| **`aud` (audience)** | Định danh **Authorization Server** là bên nhận assertion; thường dùng URL **token endpoint** theo hợp đồng AS. |
| **`exp` (expiration time)** | Mốc hết hạn tuyệt đối, epoch giây; bắt buộc đối với JWT assertion. AS phải từ chối khi hết hạn và có thể giới hạn độ dài hiệu lực. |
| **`iat` (issued at)** | Thời điểm tạo assertion; hỗ trợ kiểm “quá cũ” và sai lệch đồng hồ theo chính sách. |
| **`nbf` (not before)** | Tùy chọn; không chấp nhận assertion trước mốc này khi được dùng. |
| **`jti` (JWT ID)** | Giá trị duy nhất của assertion phục vụ **chống phát lại**; nên bắt buộc trong policy bảo mật, với kiểm dùng một lần. |

RFC 7523 yêu cầu các claim cốt lõi `iss`, `sub`, `aud` và `exp` trong JWT client assertion. `jti` là claim tùy chọn trong mô tả nền tảng của RFC 7523; những profile/triển khai `private_key_jwt` có thể đặt yêu cầu chống tái sử dụng nghiêm ngặt hơn. Trong thiết kế production, **nên yêu cầu `jti` không trùng và chỉ sử dụng một lần** trừ khi một hợp đồng cụ thể được phân tích bảo mật cho phép khác.

### Audience của assertion không phải audience của access token

| Giá trị | Ai là bên nhận? | Ví dụ |
|---|---|---|
| **JWT client assertion `aud`** | **Authorization Server** cần xác thực Client. | `https://auth.example.test/oauth2/token`. |
| **Opaque access token `aud`** | **Resource Server** nhận token để phục vụ API. | `api://orders`. |

Một lỗi nghiêm trọng là đặt `aud=api://orders` cho client assertion rồi kỳ vọng token endpoint chấp nhận. Ngược lại, RS không được chấp nhận client assertion vì audience của nó chỉ dành cho AS.

Về cú pháp và giá trị audience được chấp nhận, các tiêu chuẩn/profile cho phép AS xác định định danh audience hợp lệ; **hãy theo hợp đồng của AS**. Không tự coi URL token endpoint và issuer URL tương đương về so khớp chuỗi nếu AS không quy định điều đó.

## 5. Quy trình tạo private key JWT tại Client

Một Client backend có thể áp dụng quy trình:

1. Đọc cấu hình **AS/token endpoint** đáng tin và `client_id` của chính Client.
2. Lấy quyền ký qua KMS/HSM hoặc khóa riêng được quản lý an toàn.
3. Tạo **protected header** với thuật toán ký đã đăng ký, `kid` xác định khóa đúng.
4. Tạo payload mới gồm `iss=client_id`, `sub=client_id`, `aud` đúng AS, `exp` rất gần hiện tại, `iat` và `jti` mới.
5. Ký chính xác **JWS signing input** bằng thuật toán bất đối xứng đã đăng ký.
6. Gửi JWT assertion trong **body token request qua HTTPS**. Không đưa JWT vào URL, analytics hoặc log.
7. Xử lý phản hồi token và mọi lỗi mà không tái sử dụng assertion đã hết hạn/đã tiêu thụ.

### Mã giả tạo assertion

```text
function create_client_assertion(client_config, signing_service):
    now = trusted_utc_epoch_seconds()

    header = {
      "alg": client_config.allowed_signing_alg,
      "kid": client_config.active_public_key_id,
      "typ": "JWT"
    }

    payload = {
      "iss": client_config.client_id,
      "sub": client_config.client_id,
      "aud": client_config.AS_expected_audience,
      "iat": now,
      "exp": now + 60,
      "jti": secure_unique_id()
    }

    return sign_JWS_with_protected_header(
      header, payload, signing_service
    )
```

Thời hạn **60 giây** chỉ là một lựa chọn vận hành minh họa, **không phải TTL bắt buộc của RFC 7523**. AS cần đặt giới hạn thời hạn tối đa, dung sai đồng hồ và chính sách chống replay phù hợp. Nếu Client và AS lệch giờ, cần đồng bộ đồng hồ chứ không tự tăng `exp` lên nhiều giờ.

### Ví dụ TypeScript dùng thư viện JOSE

Đây là đoạn code **minh họa API ở mức ứng dụng**, giả định `privateKey` đã được nạp an toàn theo cách nhà cung cấp thư viện hỗ trợ:

```typescript
import { SignJWT } from "jose";

async function makePrivateKeyJwt(
  clientId: string,
  tokenEndpoint: string,
  keyId: string,
  privateKey: CryptoKey
): Promise<string> {
  const now = Math.floor(Date.now() / 1000);
  const jti = crypto.randomUUID();

  return new SignJWT({})
    .setProtectedHeader({
      alg: "PS256",
      typ: "JWT",
      kid: keyId
    })
    .setIssuer(clientId)
    .setSubject(clientId)
    .setAudience(tokenEndpoint)
    .setIssuedAt(now)
    .setExpirationTime(now + 60)
    .setJti(jti)
    .sign(privateKey);
}
```

**Giới hạn:** đoạn ví dụ chỉ xây JWT, **chưa triển khai kho khóa, xác minh phản hồi OAuth, PKCE, chống replay ở AS hoặc xử lý lỗi**. Kiểu khóa thực tế và thuật toán phải phù hợp môi trường thư viện/AS. Không hard-code private key trong source, file frontend, biến môi trường bị lộ qua debug, container image hoặc output CI.

Với KMS/HSM có khóa không xuất ra ngoài, phần ký JWS cần tích hợp API ký hoặc thư viện adapter tương thích; **không bắt buộc xuất private key ra bộ nhớ ứng dụng** chỉ để dùng `private_key_jwt`.

## 6. Gửi private key JWT tới token endpoint

**`private_key_jwt` được gửi qua hai tham số form**:

- `client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer`.
- `client_assertion=<JWT được ký>`.

### Ví dụ với Client Credentials

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&client_id=orders-bff&scope=orders%3Aread&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=BASE64URL_HEADER.BASE64URL_PAYLOAD.BASE64URL_SIGNATURE
```

`BASE64URL_HEADER.BASE64URL_PAYLOAD.BASE64URL_SIGNATURE` là **placeholder minh họa cấu trúc**, không phải JWT có chữ ký hợp lệ. Token request phải sử dụng **form encoding đúng** để tránh làm hỏng ký tự của tham số. Không gửi thêm `Authorization: Basic` hoặc một `client_secret` khác nếu AS yêu cầu chính xác một phương thức Client authentication.

`grant_type=client_credentials` không thay đổi chỉ vì Client xác thực bằng `private_key_jwt`. Đây là **grant**, còn `private_key_jwt` là **cơ chế xác thực Client**.

Sau khi AS xác minh assertion **và** quyền của grant, nó có thể trả **opaque access token**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_CSPRNG_RANDOM_SECRET",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Token response ở trên **không phải** JWT assertion. `expires_in=600` cho biết thời hạn của **access token** tính bằng giây; nó không được dùng để kiểm thời hạn JWT assertion vốn có `exp` riêng.

### Ví dụ với Authorization Code + PKCE

Một confidential web Client có người dùng có thể gửi:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_EXAMPLE&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=VERIFIER_EXAMPLE&client_id=orders-bff&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=BASE64URL_HEADER.BASE64URL_PAYLOAD.BASE64URL_SIGNATURE
```

Tại đây AS cần kiểm **cả hai nhóm điều kiện**:

1. **Client authentication:** chữ ký private key JWT, các claims, thời hạn, audience AS và chống replay.
2. **Authorization Code grant:** code thuộc đúng Client, chưa dùng/chưa hết hạn, `redirect_uri` đúng và `code_verifier` khớp PKCE challenge.

Private key JWT **không thay thế PKCE** và cũng không chứng minh người dùng đã cấp đủ scope. Với refresh token grant, Client cũng có thể dùng private key JWT để xác thực tại token endpoint theo hợp đồng, nhưng AS còn phải kiểm refresh token, ràng buộc Client, rotation và chính sách cấp token mới.

## 7. Authorization Server xác minh JWT assertion thế nào?

AS phải xử lý JWT assertion là **đầu vào chưa đáng tin** cho đến khi hoàn tất toàn bộ kiểm tra. Một thuật toán an toàn nên đi theo trình tự:

1. **Kiểm request và Client registration:** token endpoint qua HTTPS; `client_assertion_type` đúng; xác định Client và phương thức `private_key_jwt` được phép; không nhận đồng thời nhiều cách xác thực mơ hồ.
2. **Giới hạn tài nguyên:** kích thước request/JWT, số lượng claims/header, độ sâu JSON, thời gian và chi phí xác minh chữ ký.
3. **Đọc protected header để tìm khóa ứng viên:** chỉ chấp nhận thuật toán **đã cấu hình cho Client**, không tin `alg` tự khai để thay policy; `kid` chỉ chọn trong khóa đã gắn với Client.
4. **Xác minh chữ ký JWS** bằng public key đúng Client; từ chối `alg=none`, thuật toán đối xứng không được phép và khóa không khớp.
5. **Kiểm claims:** `iss`/`sub` khớp `client_id`, `aud` nhắm đúng AS, `exp` còn hạn và TTL trong giới hạn; `iat`/`nbf` theo chính sách và clock skew hữu hạn.
6. **Chống replay:** nếu yêu cầu `jti`, xác minh duy nhất cho Client/issuer trong cửa sổ hiệu lực và đánh dấu đã dùng bằng thao tác nhất quán.
7. **Chỉ sau đó xét grant**: kiểm authorization code/PKCE hoặc client credentials/refresh token, scope, resource/audience, hạn và quyền.
8. **Commit token/grant state** trước khi trả opaque access token cho Client; lỗi xác minh hoặc lưu trữ không thể được bỏ qua để cấp token.

### Mã giả tại Authorization Server

```text
function authenticate_private_key_jwt(token_request):
    client = lookup_registered_client(token_request.client_id)
    if client is absent or client.auth_method != "private_key_jwt":
        return invalid_client

    if token_request.has_multiple_client_auth_methods:
        return invalid_request
    if token_request.client_assertion_type != EXPECTED_ASSERTION_TYPE:
        return invalid_request

    jwt = parse_JWS_strictly(token_request.client_assertion)
    if jwt malformed or oversized:
        return invalid_client

    if jwt.header.alg not in client.registered_allowed_asymmetric_algs:
        return invalid_client
    key = select_key_from_registered_client_JWKS(client, jwt.header.kid)
    if key absent or key.alg_incompatible:
        return invalid_client
    if not verify_JWS_signature(jwt, key):
        return invalid_client

    now = trusted_AS_epoch_seconds()
    if jwt.iss != client.client_id or jwt.sub != client.client_id:
        return invalid_client
    if not exactly_allowed_AS_audience(jwt.aud, client):
        return invalid_client
    if jwt.exp is missing_or_invalid or now >= jwt.exp:
        return invalid_client
    if jwt.exp - now > client.max_assertion_lifetime:
        return invalid_client
    if jwt.nbf_is_future_beyond_allowed_skew:
        return invalid_client
    if jwt.iat_is_unacceptable:
        return invalid_client

    if client.policy_requires_jti:
        if jwt.jti is missing_or_invalid:
            return invalid_client
        if not atomic_mark_jti_as_unused_then_consume(
            trusted_issuer, client.client_id, jwt.jti, jwt.exp
        ):
            return invalid_client

    return AUTHENTICATED_CLIENT(client)
```

Đây là **mã giả, không phải mã xác minh JWT hoàn chỉnh**. Phần triển khai cần một thư viện JOSE đáng tin cậy, chính sách kiểm kiểu dữ liệu claims, xử lý các định dạng `aud` được AS chấp nhận, đồng bộ đồng hồ, giới hạn thuật toán và quản lý nhiều khóa. Việc đánh dấu `jti` phải bảo đảm nguyên tử khi token endpoint chạy trên nhiều node.

### Tại sao kiểm chữ ký chưa đủ?

Một assertion có chữ ký đúng vẫn có thể:

- **Đã hết hạn**, tạo từ nhiều ngày trước.
- **Dành cho một AS khác**, dẫn đến nguy cơ assertion bị dùng chéo endpoint.
- **Được dùng lại (replay)** trong thời gian còn hạn.
- **Gắn Client khác** nếu AS chọn public key sai hoặc không kiểm `iss`/`sub`.
- **Yêu cầu grant không được phép**, dù Client authentication thành công.

Vì vậy AS phải kiểm **chữ ký + claims + audience + replay + Client registration + grant policy** trước khi phát hành token.

## 8. Chống replay: JWT sống ngắn chưa đủ

Một kẻ tấn công lấy được JWT assertion có chữ ký hợp lệ có thể thử gửi lại nó khi `exp` chưa tới. Khác với private key, JWT assertion là **bằng chứng đã ký có thể bị sao chép**. TLS và giữ bí mật request là cần thiết, nhưng thiết kế an toàn còn cần chống replay.

### `jti` duy nhất và kiểm dùng một lần

Ví dụ Client sinh một `jti` mới cho mỗi assertion:

```json
{
  "iss": "orders-bff",
  "sub": "orders-bff",
  "aud": "https://auth.example.test/oauth2/token",
  "iat": 1893455400,
  "exp": 1893455460,
  "jti": "f1907e3f-1cb7-45f4-b95b-8d22db8e5720"
}
```

AS có thể lưu khóa logic `(issuer, client_id, jti)` với TTL bao phủ khoảng assertion có thể được chấp nhận, gồm dung sai clock skew theo chính sách. Các request cố dùng lại cùng `jti` phải bị từ chối theo cơ chế replay protection.

**Cần tính nguyên tử:** nếu hai request đồng thời cùng `jti` đến hai node AS, thao tác “check `jti` chưa tồn tại → insert” tách rời có thể khiến cả hai được chấp nhận. Dùng phép **insert-if-absent/unique constraint hoặc thao tác tương đương** trên store nhất quán.

### Retry sau timeout

Nếu Client gửi assertion rồi token endpoint timeout, có thể AS đã:

- **chưa nhận** request;
- **xác thực assertion nhưng chưa phát hành token**;
- **đã phát hành token/tiêu thụ grant**, nhưng response bị mất.

Không khuyến nghị dùng lại **cùng JWT assertion** chỉ vì nó chưa hết `exp`: hệ thống chống replay có thể từ chối. Client có thể tạo **assertion mới** cho một lần thử phù hợp, nhưng điều đó **không làm grant một lần trở nên idempotent**. Với Authorization Code hoặc refresh token rotation, cần cân nhắc giao dịch có thể đã được tiêu thụ và dùng cơ chế khôi phục theo hợp đồng AS, thay vì retry mù quáng.

### Đồng hồ và leeway

`exp`, `iat`, `nbf` là Unix epoch **tính bằng giây**. Không so trực tiếp `Date.now()` tính bằng mili giây với `exp`. Client và AS cần đồng bộ thời gian; dung sai đồng hồ nếu có phải được giới hạn và áp dụng nhất quán, không biến assertion sống 60 giây thành bằng chứng dùng được trong nhiều giờ.

## 9. Quản lý private key và xoay khóa

Một phương thức xác thực ký số không an toàn nếu private key bị lộ hoặc hệ thống không có quy trình rotation.

### Nguyên tắc quản lý khóa

| Chủ đề | Yêu cầu thiết kế |
|---|---|
| **Sinh khóa** | Dùng thư viện mật mã đáng tin và thuật toán/độ dài khóa phù hợp chính sách AS. |
| **Lưu private key** | Ưu tiên KMS/HSM hoặc kho bí mật với quyền truy cập tối thiểu; khóa không cần xuất ra ngoài nếu có dịch vụ ký. |
| **Phân quyền** | Chỉ service identity được ủy quyền mới có khả năng ký client assertion cho `client_id` tương ứng. |
| **Đăng ký public key** | AS lưu `jwks` hoặc một `jwks_uri` đã xác minh thuộc Client; kiểm đúng owner/tenant. |
| **Thuật toán** | Cho phép rõ `PS256`, `RS256`, `ES256` hoặc thuật toán khác mà **cả AS và Client hỗ trợ**; không tự fallback sang thuật toán yếu/`none`. |
| **`kid`** | Dùng để chọn khóa trong tập đã đăng ký, không xem `kid` tự thân là bằng chứng xác thực. |
| **Audit/log** | Ghi sự kiện ký/xác minh, ID khóa và mã lỗi không nhạy cảm; không log private key hay client assertion nguyên văn. |
| **Ứng phó lộ khóa** | Thu hồi public key bị ảnh hưởng khỏi đăng ký, kiểm token/grant đã phát hành, xoay khóa và giám sát dấu hiệu lạm dụng. |

### Quy trình rotation có khoảng chồng lấn

1. **Tạo key pair mới** `key-B`, bảo vệ private key tương ứng.
2. **Công bố/đăng ký public key B** trước khi Client dùng; giữ public key A trong khoảng chồng lấn có kiểm soát.
3. **Đợi AS nhận/cập nhật JWKS** theo cơ chế cache, rồi chuyển Client ký assertion mới với `kid=B`.
4. **Theo dõi tỷ lệ `invalid_client`** và xác nhận AS chấp nhận chữ ký của B.
5. **Chỉ gỡ public key A** sau khi mọi assertion hợp lệ còn ký bởi A đã hết khả năng được chấp nhận và quá trình rollout hoàn tất.
6. **Gỡ quyền dùng private key A**, kiểm toán và xóa/khóa an toàn theo chính sách tổ chức.

Đây là quy trình **xoay bình thường**. Nếu **nghi lộ private key A**, cần vô hiệu hóa ngay khả năng xác thực bằng A và chấp nhận việc một số Client đang dùng A có thể thất bại; không giữ khóa bị nghi lộ chỉ để tránh gián đoạn.

### Khi AS không tải được JWKS

Đây là lỗi **phụ thuộc/cấu hình khóa**, không phải lý do để cho qua chữ ký. AS có thể sử dụng **public key cache còn hợp lệ theo chính sách**, hoặc từ chối xác thực. Không tự tải khóa từ URL do JWT header cung cấp và không chấp nhận assertion khi không có khóa tin cậy.

Trong hệ thống đa tenant, cần ràng buộc mỗi key set với **issuer và Client registration cụ thể**. Cùng một `kid` có thể xuất hiện ở các Client khác nhau; `kid` không phải khóa tra cứu toàn cục độc lập với `client_id`.

## 10. Private key JWT liên hệ thế nào với opaque token và introspection?

Sau khi AS xác thực Client bằng `private_key_jwt` và xác minh grant, AS phát hành access token theo chính sách. Ví dụ access token là chuỗi opaque và AS lưu metadata nội bộ:

```json
{
  "token_lookup_digest": "HASH_OR_HMAC_DEMO",
  "client_id": "orders-bff",
  "subject_id": "employee-123",
  "scopes": ["orders:read"],
  "audiences": ["api://orders"],
  "issued_at": "2030-01-01T00:00:00Z",
  "expires_at": "2030-01-01T00:10:00Z",
  "revoked": false
}
```

Đây là **metadata phía AS**, không phải nội dung bên trong opaque token và không phải schema do RFC 7662 bắt buộc.

### Luồng end-to-end

```mermaid
sequenceDiagram
    autonumber
    participant C as Confidential Client (orders-bff)
    participant K as KMS/HSM hoặc signer
    participant AS as Authorization Server
    participant S as Token Store
    participant RS as Resource Server (orders-api)
    C->>K: Yêu cầu ký JWT assertion ngắn hạn
    K-->>C: JWS đã ký bằng private key
    C->>AS: POST /token + client_assertion + grant
    AS->>AS: Xác minh khóa public, claims, aud AS, jti
    AS->>AS: Kiểm grant, scope, resource/audience
    AS->>S: Commit opaque access token + metadata
    AS-->>C: access_token=opa_..., expires_in=600
    C->>RS: GET /orders, Authorization: Bearer opa_...
    RS->>AS: POST /introspect + xác thực RS
    AS->>S: Tra cứu token và trạng thái hiện tại
    AS-->>RS: active, client_id, aud, scope, exp...
    RS->>RS: Kiểm active, audience, scope, quyền nghiệp vụ
    RS-->>C: Trả dữ liệu nếu được phép
```

RS introspect bằng credential của chính RS/gateway theo hợp đồng AS; điều đó **khác** với private key JWT mà `orders-bff` dùng lúc xin token. AS có thể cho phép JWT client authentication tại introspection endpoint theo cấu hình, nhưng không có yêu cầu rằng hai bên phải sử dụng cùng key hoặc cùng Client ID.

### Phân biệt `private_key_jwt` và token ràng buộc người gửi

**Chữ ký assertion chỉ chứng minh Client khi gọi token endpoint.** Một bearer access token đã cấp sau đó **không tự động ràng buộc với private key của Client**. Nếu token bị sao chép, bên khác vẫn có thể thử dùng nó trong thời hạn và scope/audience được cấp.

Muốn giảm nguy cơ replay của access token, AS/RS cần một **cơ chế sender-constraining được thiết kế riêng**, ví dụ mTLS-bound access token (RFC 8705) hoặc DPoP (RFC 9449), và RS phải kiểm bằng chứng người gửi. Đừng suy luận rằng `private_key_jwt` tự mang lại sender-constrained access token.

### Hai audience phải được kiểm độc lập

- **`aud` trong private key JWT assertion**: dành cho AS/token endpoint, bảo vệ việc xác thực Client.
- **`aud` của opaque access token**: dành cho RS/`orders-api`, bảo vệ việc dùng token tại API.

Một JWT assertion hợp lệ dành cho AS **không phải access token** mà Client có thể gửi tới RS. Ngược lại, RS không được dùng opaque access token như bằng chứng xác thực Client tại token endpoint.

## 11. Lỗi thường gặp và cách xử lý

| Lỗi/tình huống | Nơi phát hiện | Cách xử lý |
|---|---|---|
| Client chưa đăng ký `private_key_jwt` nhưng gửi assertion. | AS token endpoint. | Từ chối xác thực Client; kiểm đăng ký và grant. |
| JWT thiếu `client_assertion_type` hoặc giá trị sai. | AS token endpoint. | Từ chối request theo hợp đồng; không đoán loại assertion. |
| `iss`/`sub` không khớp `client_id`. | AS token endpoint. | `invalid_client`; không dùng claims tùy ý để đổi Client. |
| `aud` assertion dành cho AS khác/địa chỉ sai. | AS token endpoint. | `invalid_client`; đồng bộ audience với AS thật. |
| `exp` đã qua hoặc quá xa theo policy. | AS token endpoint. | `invalid_client`; tạo assertion mới với thời gian hợp lệ. |
| `jti` đã dùng nếu policy yêu cầu single-use. | AS token endpoint. | `invalid_client`; không replay assertion. |
| Chữ ký sai, `kid` không khớp khóa đã đăng ký. | AS token endpoint. | `invalid_client`; sửa đăng ký/rotation, không tắt signature check. |
| Client dùng `HS256`/`none` khi chỉ cho phép `PS256`. | AS token endpoint. | `invalid_client`; không cho thuật toán tự nâng/hạ cấp. |
| Client xác thực đúng nhưng code đã dùng/PKCE sai. | AS token endpoint. | `invalid_grant`; đây là **lỗi grant**, không phải chữ ký JWT. |
| Client xác thực đúng nhưng không được phép grant type. | AS token endpoint. | `unauthorized_client`. |
| Scope yêu cầu không hợp lệ/không được cấp. | AS token endpoint hoặc authorization endpoint. | Lỗi phù hợp như `invalid_scope` hoặc giảm scope theo chính sách. |
| Kho khóa/KMS/AS timeout hoặc JWKS không sẵn sàng. | Client/AS tùy vị trí lỗi. | Không cấp token khi thiếu bằng chứng; xử lý phụ thuộc có giới hạn, giám sát. |
| Opaque access token đã cấp nhưng RS thấy `active: false`. | RS qua introspection. | Kiểm trạng thái token, commit, thu hồi, hạn; **không đổ lỗi mặc định cho client assertion**. |

### Ví dụ lỗi xác thực Client

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_client"
}
```

Theo RFC 6749, `invalid_client` tại token endpoint có thể dùng HTTP 400 hoặc **401** tùy cách Client xác thực và chính sách. Khi Client xác thực bằng header `Authorization` và thất bại, có yêu cầu riêng về HTTP 401 và header `WWW-Authenticate` tương ứng. Với `private_key_jwt` gửi trong body, đừng mặc định 401 của AS đồng nghĩa **opaque access token ở RS** đã sai.

**Không trả nội dung private key, JWT assertion nguyên văn, hash kiểm tra chữ ký nội bộ hoặc chi tiết cho phép dò client registration** trong `error_description`. AS cần log có cấu trúc để chẩn đoán nhưng phải lọc credential.

## 12. Vận hành bảo mật và khả năng chịu lỗi

Một hệ thống Client authentication chỉ an toàn khi duy trì được các ranh giới trong tình huống lỗi:

### Bảo vệ quá trình ký

- Tách quyền **đọc cấu hình Client** và quyền **ký bằng private key**; chỉ tiến trình thật sự cần mới có quyền ký.
- Giám sát số lần ký, tỷ lệ thất bại, `kid` đang hoạt động và bất thường theo workload/địa chỉ nguồn.
- Không để CI, crash dump, debug endpoint hoặc log ứng dụng xuất private key hay assertion còn hiệu lực.
- Với KMS/HSM, thiết lập timeout, hạn mức và cơ chế quay vòng khóa theo chính sách; tránh retry vô hạn khi signer chậm.

### Bảo vệ token endpoint

- TLS, rate limiting, giới hạn request size/chi phí xác minh chữ ký và cơ chế chống lạm dụng.
- Không chấp nhận Client authentication khi không truy xuất được khóa tin cậy hoặc replay store bắt buộc.
- Xác định **thứ tự kiểm tra** để không dùng lỗi `invalid_grant` làm kênh dò Client nếu chưa xác thực Client theo policy.
- Ghi mã lỗi/correlation ID, Client reference an toàn và độ trễ; không ghi raw token/assertion/secret.

### Khi hệ thống nhiều node

Nếu AS chạy nhiều node, cần **trạng thái chống replay dùng chung** hoặc một cơ chế nhất quán tương đương. Nếu mỗi node chỉ lưu `jti` trong RAM riêng, cùng assertion có thể được chấp nhận ở hai node khác nhau.

Khi JWKS được cache trên nhiều node, cần kế hoạch cập nhật/rotation và độ trễ truyền khóa nhất quán. Không tắt kiểm chữ ký ở một node chỉ vì node đó chưa thấy public key mới.

### Cảnh báo và metric

| Metric/sự kiện | Mục đích |
|---|---|
| Tỷ lệ `invalid_client` theo Client/`kid` (ẩn thông tin nhạy cảm) | Phát hiện cấu hình sai, key rotation lỗi hoặc lạm dụng. |
| Số lần `jti` bị phát hiện trùng | Phát hiện replay hoặc retry sai cách. |
| Chênh lệch `iat`/`exp` so với đồng hồ AS | Phát hiện clock drift và assertion TTL bất thường. |
| Lỗi tải JWKS, tỷ lệ cache miss và độ trễ cập nhật | Quan sát sự cố public key discovery. |
| Thất bại KMS/HSM signer, latency và rate limit | Phát hiện phụ thuộc khiến Client không lấy được token. |
| Số lượng opaque token phát hành và lỗi introspection liên quan | Kiểm tính nhất quán giữa xác thực Client, cấp token và RS. |

Không ghi nguyên giá trị `client_assertion`, bearer token hoặc private key vào metrics/traces chỉ vì cần đối chiếu sự cố. Dùng mã correlation và khóa truy vết không bí mật.

## 13. Kiểm thử một triển khai private key JWT

Giả sử Client `orders-bff` đăng ký `private_key_jwt`, thuật toán `PS256`, public key `kid=orders-bff-key-2026-12` và token endpoint `https://auth.example.test/oauth2/token`.

| Tình huống | Kết quả đúng |
|---|---|
| Assertion ký bằng private key hợp lệ, `iss=sub=orders-bff`, audience AS đúng, `exp` còn hạn, `jti` mới. | Xác thực Client thành công; tiếp tục kiểm grant. |
| Cùng assertion gửi hai lần, AS yêu cầu single-use `jti`. | Lần dùng lại bị từ chối dù chữ ký vẫn đúng. |
| Assertion thiếu `exp` hoặc `exp <= now`. | Không xác thực Client. |
| `iat` nằm rất xa tương lai, vượt policy/skew. | Từ chối. |
| JWT có `iss=other-client` nhưng ký bằng khóa của `orders-bff`. | Từ chối do ràng buộc Client không khớp. |
| JWT có `aud=https://auth.other.test/oauth2/token`. | Từ chối do không dành cho AS này. |
| JWT dùng `alg=none` hoặc thuật toán ngoài allowlist. | Từ chối, không fallback. |
| `kid` trỏ đến khóa thuộc Client khác. | Từ chối, không tra khóa toàn cục theo `kid`. |
| JWT header có `jku` trỏ đến domain do caller kiểm soát. | Không dùng làm nguồn public key tin cậy. |
| AS đã đăng ký public key mới nhưng chưa cập nhật cache. | Xử lý rotation theo chính sách, không bỏ kiểm chữ ký. |
| Hai yêu cầu song song cùng `jti` đến hai node. | Chỉ một yêu cầu được chấp nhận theo single-use policy. |
| JWT hợp lệ nhưng `grant_type=authorization_code` với code đã dùng. | Client auth thành công; grant bị từ chối `invalid_grant`. |
| JWT hợp lệ nhưng Client xin scope không được phép. | Không cấp scope vượt quyền; từ chối hoặc áp dụng chính sách cấp hẹp. |
| JWT hợp lệ, AS cấp opaque access token cho `api://orders`. | RS introspect và kiểm `active`, `aud`, `scope` và quyền nghiệp vụ. |
| Client gửi JWT assertion trực tiếp tới `orders-api` như bearer access token. | RS từ chối vì sai loại token/audience. |
| Private key bị nghi lộ. | Vô hiệu hóa khóa tương ứng và xử lý token/grant liên quan theo chính sách sự cố. |

### Tình huống thực hành A — Xác thực Client đúng nhưng token bị từ chối

Client tạo JWT assertion ký đúng khóa, AS cấp opaque access token có `scope=orders:read`, `aud=api://orders`. Client gửi token tới `payments-api`; RS thấy token `active: true` nhưng audience sai.

**Kết luận:** xác thực Client đã đúng, còn lỗi nằm ở **token dành sai Resource Server**. Không sửa bằng cách bỏ kiểm audience hoặc nhúng thêm claims vào opaque token; cần xin token đúng tài nguyên qua grant/hợp đồng AS.

### Tình huống thực hành B — Replay JWT assertion

JWT assertion có `exp` còn 45 giây. Kẻ tấn công lấy được assertion từ log và gửi lại ở node AS khác. Nếu AS không đồng bộ replay store, cả hai request có thể được coi hợp lệ.

**Khắc phục:** không ghi assertion vào log, bắt buộc `jti` và dùng thao tác đánh dấu đã dùng **nguyên tử trên store chia sẻ**, cùng TTL và clock skew được kiểm soát.

### Tình huống thực hành C — Xoay khóa mất đồng bộ

Client bắt đầu ký bằng `kid=key-B` nhưng AS chỉ cache public key A. Token endpoint trả `invalid_client`.

**Khắc phục:** công bố public key B trước, bảo đảm AS nhận JWKS, sau đó mới chuyển signer; giám sát trong giai đoạn chồng lấn. Nếu B bị lộ, thực hiện quy trình thu hồi khẩn cấp thay vì kéo dài vòng chồng lấn.

## 14. Checklist triển khai và ghi nhớ

Trước khi đưa `private_key_jwt` vào production:

1. **Đúng loại Client:** private key được bảo vệ ở backend/KMS/HSM, không nhúng trong SPA/native app.
2. **Đăng ký rõ ràng:** `client_id`, phương thức `private_key_jwt`, thuật toán ký và public key/JWKS đáng tin gắn với đúng Client.
3. **Assertion đúng mục đích:** `iss=sub=client_id`, `aud` nhắm **AS**, `exp` ngắn, `iat` hợp lệ và `jti` mới theo chính sách.
4. **Xác minh nghiêm ngặt:** chữ ký JWS, key owner, thuật toán allowlist, claims/kiểu, clock skew và chống replay phân tán.
5. **Không trộn grant và authentication:** Client Credentials, Authorization Code + PKCE và Refresh Token có điều kiện riêng dù dùng cùng `private_key_jwt`.
6. **Không để nhận dạng Client thay thế phân quyền:** AS vẫn kiểm grant, scope, audience và quyền; RS vẫn kiểm token được cấp.
7. **Xoay và thu hồi khóa có kế hoạch**, bảo vệ private key, không tin `jku`/`kid` do JWT đưa ra ngoài đăng ký.
8. **Phân biệt hai token:** JWT assertion của Client hướng đến AS; opaque access token hướng đến RS, được xác minh bằng introspection.
9. **Bảo vệ chống lộ/replay:** không log assertion, dùng TLS, `jti` và rate limit; nhớ rằng access token bearer **không tự sender-constrained**.
10. **Fail closed khi lỗi:** không cấp token khi chữ ký, khóa, replay store hoặc grant chưa được xác minh; có giám sát và cơ chế phục hồi an toàn.

**Ghi nhớ cốt lõi:** `private_key_jwt` là **phương thức xác thực OAuth Client bằng JWT ký bất đối xứng**. Nó giải quyết việc AS xác minh Client sở hữu private key đã đăng ký; **không biến access token thành JWT, không bảo đảm người dùng được cấp quyền và không tự chống việc sử dụng lại bearer access token đã bị đánh cắp**. Với opaque token, hành trình bảo mật tiếp tục ở AS và RS qua kiểm `active`, scope, audience, thời hạn, thu hồi và introspection.

### Tài liệu tiêu chuẩn

- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 7521 — Assertion Framework for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7521)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0 — Client Authentication](https://openid.net/specs/openid-connect-core-1_0.html#ClientAuthentication)
