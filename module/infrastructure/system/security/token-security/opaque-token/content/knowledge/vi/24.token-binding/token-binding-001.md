# Khái niệm token binding trong OAuth 2.0: ràng buộc opaque access token với bên sở hữu khóa

Trong OAuth 2.0, **access token** là credential cho phép client gọi **Resource Server (RS)** trong phạm vi mà **Authorization Server (AS)** đã cấp. Nếu access token là **opaque**, giá trị token thường chỉ là một chuỗi bí mật ngẫu nhiên; RS không thể đọc metadata scope, audience hoặc thời hạn từ hình dạng chuỗi. RS thường phải hỏi **token introspection** theo RFC 7662 để biết token có `active`, `scope`, `aud`, `exp` và các ràng buộc an ninh liên quan hay không.

Với **bearer access token** thông thường, bên nào nắm được chuỗi token còn hợp lệ có thể thử trình bày nó với API. Nếu token bị chép từ log, trình duyệt hoặc mạng nội bộ, kẻ tấn công có thể **replay** credential mà không cần chứng minh mình là client ban đầu. **Token binding** theo nghĩa thiết kế OAuth hiện đại giải quyết một phần vấn đề đó: **ràng buộc access token với một khóa hoặc chứng thư của bên trình bày**, yêu cầu bên gọi API đưa thêm **bằng chứng sở hữu tương ứng**. Token bị sao chép **mà không có khóa/chứng thư phù hợp** sẽ khó bị tái sử dụng thành công.

Tuy nhiên, “token binding” có **hai lớp nghĩa** cần phân biệt:

1. **Nghĩa rộng đang dùng trong kiến trúc OAuth:** *sender-constrained access token* hoặc *proof-of-possession (PoP)* — token ràng buộc với bên cầm khóa, ví dụ **DPoP (RFC 9449)** hoặc **mTLS certificate-bound access token (RFC 8705)**.
2. **Tên một họ giao thức trước đây:** **HTTP Token Binding** theo RFC 8471, RFC 8472 và RFC 8473, dựa trên cơ chế Token Binding ở lớp TLS/HTTP. Không được đánh đồng họ giao thức lịch sử này với mọi mô hình DPoP/mTLS; khi xây dựng OAuth mới, nên đánh giá **cơ chế sender constraint được AS/RS/client hỗ trợ thực tế** thay vì mặc định có HTTP Token Binding.

Bài học thuộc chương **Token binding** và tập trung vào **khái niệm, mô hình tin cậy, thông tin binding trong opaque token store/introspection, quy trình kiểm tra DPoP và mTLS, các giới hạn an ninh, lỗi triển khai và kiểm thử**. Đây không phải hướng dẫn tự triển khai thuật toán mật mã từ đầu; phần chữ ký, JWK, TLS và certificate validation cần dùng thư viện/protocol stack đã được kiểm chứng.

## 1. Từ bearer token đến sender-constrained token

### 1.1. Bearer token: chỉ cần trình bày chuỗi bí mật

Client gọi API bằng:

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT-opaque-example
```

Nếu token chưa bị thu hồi, đúng audience `orders-api`, có scope `orders:read` và thỏa quyền đối tượng, RS có thể cho phép request. **Tính bảo mật của bearer token phụ thuộc mạnh vào việc không để lộ chuỗi token**. TLS bảo vệ đường truyền đúng cấu hình, nhưng token vẫn có thể bị lộ qua log, XSS, malware, proxy hoặc backup.

### 1.2. Sender-constrained token: thêm bằng chứng sở hữu

Với token ràng buộc, AS có thể lưu:

```text
opaque_access_token: AT-opaque-example
audience:            orders-api
scope:               orders:read
expires_at:          ...
confirmation:        thumbprint của public key hoặc client certificate
```

Khi gọi API, client phải đưa **cả token và một bằng chứng khớp confirmation**. RS kiểm tra:

```text
Token hợp lệ
  AND token dành cho API này
  AND token có đủ scope
  AND bên gửi chứng minh sở hữu khóa/chứng thư được bind
  AND chủ thể có quyền với đối tượng nghiệp vụ
```

**Token string bị đánh cắp không còn là điều kiện đủ** nếu attacker không có private key/chứng thư tương ứng và không thể giả mạo bằng chứng của request hiện tại. Nhưng token binding **không loại bỏ** nguy cơ khi private key cũng bị lộ, khi malware có quyền ký thay client, hoặc khi chính client hợp lệ thực hiện hành vi trái phép.

### 1.3. Minh họa luồng so sánh

```mermaid
flowchart TD
    A[Client có access token] --> B{Loại token và policy RS}
    B -->|Bearer thuần| C[Gửi Authorization: Bearer]
    B -->|DPoP-bound| D[Gửi Authorization: DPoP + proof ký bằng khóa]
    B -->|mTLS-bound| E[Gửi token + kết nối TLS với client certificate]
    C --> F[RS xác minh active, aud, scope, exp]
    D --> G[RS xác minh active, cnf.jkt và DPoP proof]
    E --> H[RS xác minh active, cnf.x5t#S256 và chứng thư]
    F --> I[Kiểm tra quyền nghiệp vụ]
    G --> I
    H --> I
    I --> J{Mọi điều kiện đều đạt?}
    J -->|Có| K[Cho phép request]
    J -->|Không| L[Từ chối]
```

Ở mọi nhánh, **token validity và authorization vẫn cần được kiểm tra**. Sender constraint chỉ thêm một điều kiện an ninh, không thay thế `scope`, `aud` hoặc trạng thái `active`.

## 2. Các thuật ngữ cần dùng chính xác

| Thuật ngữ | Ý nghĩa | Không nên nhầm với |
|---|---|---|
| **Bearer token** | Credential được trình bày theo mô hình người sở hữu token | JWT hay opaque — cả hai đều có thể là bearer |
| **Opaque access token** | Token mà RS không tự đọc được metadata có nghĩa từ chuỗi | Token không thể bị đánh cắp; token không có binding |
| **Sender-constrained token** | Access token có điều kiện sử dụng gắn với bên sở hữu khóa/chứng thư | Đơn thuần có TLS hoặc có client ID |
| **Proof-of-possession (PoP)** | Bên gửi chứng minh kiểm soát khóa liên quan credential | Chỉ biết giá trị token |
| **Binding metadata** | Dữ liệu đáng tin do AS công bố mô tả khóa/chứng thư gắn với token | Header tùy ý do client tự khai |
| **Confirmation (`cnf`)** | Cấu trúc có thể mang thông tin khóa/chứng thư cần đối chiếu | Chứng nhận token còn hoạt động |
| **DPoP** | Bằng chứng sở hữu khóa bất đối xứng ở tầng ứng dụng HTTP | HTTP Token Binding lịch sử hoặc TLS mTLS |
| **mTLS certificate-bound token** | Token bind với client certificate được xác minh ở kết nối TLS | Chỉ AS xác thực client bằng secret |
| **Replay** | Gửi lại credential hoặc bằng chứng từng sử dụng | Refresh token rotation — một cơ chế khác |
| **Token revocation** | AS vô hiệu token/grant trước `exp` | Rotation/sender binding; các cơ chế có thể phối hợp |

### 2.1. Tên gọi “token binding” có thể gây hiểu nhầm

Đừng đọc cụm `token binding` và tự kết luận rằng ứng dụng đã triển khai chuẩn **HTTP Token Binding RFC 8471–8473**. Nhiều tài liệu kiến trúc hiện nay dùng cụm này theo nghĩa rộng hơn là **token gắn với một sender**. Khi viết API contract, nên ghi cụ thể:

```text
access_token_transport = DPoP
binding_kind = jwk_thumbprint
binding_metadata = cnf.jkt
proof_required_per_request = true
```

hoặc:

```text
access_token_transport = Bearer over mutually authenticated TLS
binding_kind = client_certificate_thumbprint
binding_metadata = cnf["x5t#S256"]
client_certificate_required = true
```

Những đoạn trên là **mẫu nội dung hợp đồng**, không phải cấu hình chuẩn dùng nguyên văn cho một AS cụ thể.

## 3. Tại sao cần token binding nếu đã có TLS?

**TLS** bảo vệ đường truyền giữa hai đầu nối mạng phù hợp cấu hình và xác minh server. Nó **không bảo đảm** chuỗi bearer token sẽ không bị đọc sau khi đã giải mã ở client, gateway hoặc server. Ví dụ:

1. Client gửi `Authorization: Bearer AT1` qua HTTPS.
2. Reverse proxy giải mã TLS rồi ghi toàn bộ `Authorization` vào access log.
3. Người không có quyền đọc được log, sao chép AT1.
4. Người đó có thể gửi lại AT1 tới cùng audience trong thời gian còn hạn nếu token là bearer thuần và không có kiểm soát bổ sung.

Nếu AT1 được ràng buộc với khóa DPoP hoặc chứng thư mTLS, **chỉ có chuỗi AT1** thường **không đủ** để thực hiện bước 4.

### 3.1. Token binding bảo vệ trước điều gì?

| Tình huống | Bearer thuần | Sender-constrained token |
|---|---|---|
| Lộ mỗi access token trong log | Attacker có thể replay nếu đủ quyền và token còn active | Khó replay nếu không có private key/cert bind |
| Token bị đưa tới API sai audience | RS chuẩn phải từ chối bằng audience check | Cũng phải từ chối; binding không thay audience |
| Lộ access token **và** private key client | Có thể bị lạm dụng | Cũng có thể bị lạm dụng; binding không còn bảo vệ đủ |
| Malware chạy trên thiết bị có thể gọi chức năng ký | Có thể dùng token | Có thể tạo proof hợp lệ qua key API; phụ thuộc bảo vệ thiết bị |
| Client hợp lệ dùng token vượt scope | RS phải từ chối | RS vẫn phải từ chối; binding không tăng/giảm scope |
| Token hết hạn hoặc bị thu hồi | RS phải từ chối | RS vẫn phải từ chối; binding không kéo dài `exp` |
| Proof bị sao chép và replay | Không áp dụng nếu chỉ Bearer | Cần kiểm tra `jti`/nonce/thời gian hoặc bảo vệ TLS tùy cơ chế |

**Token binding giảm một dạng replay cụ thể; không phải phòng thủ tuyệt đối chống chiếm quyền client hoặc thiết bị.**

### 3.2. Binding không nên gắn vào IP/thiết bị bằng suy đoán

Không dùng các thuộc tính thiếu tính mật mã như:

- `X-Forwarded-For`, IP công cộng hoặc quốc gia.
- `User-Agent`, device model hay một cookie do client tự đặt.
- `client_id` hoặc tên ứng dụng trong request.
- Tên miền mà người dùng đang mở.
- Một header `X-Token-Owner` do client tự khai.

Các giá trị này có thể thay đổi hợp lệ, bị proxy sửa, bị giả mạo hoặc không chứng minh quyền sở hữu khóa. Có thể dùng làm tín hiệu rủi ro bổ sung, **không thay proof-of-possession**.

## 4. Opaque token chứa binding ở đâu?

Không phải mọi access token đều mang claims có thể tự đọc. Một opaque token có thể chỉ là:

```text
AT1 = Base64URL(CSPRNG_random_bytes)
```

AS lưu dữ liệu ở token store, ví dụ:

```json
{
  "token_fingerprint": "<server-side-HMAC>",
  "kind": "access_token",
  "client_id": "orders-portal",
  "subject_id": "employee-123",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "issued_at": 1796461200,
  "expires_at": 1796461800,
  "status": "ACTIVE",
  "sender_constraint": {
    "type": "dpop_jwk_thumbprint",
    "jkt": "<base64url-jwk-thumbprint>"
  }
}
```

Đây là **schema nội bộ minh họa**, không phải schema bắt buộc của OAuth hay Redis. Đối với mTLS, có thể lưu dạng:

```json
{
  "sender_constraint": {
    "type": "mtls_certificate_thumbprint",
    "x5t#S256": "<base64url-sha256-cert-thumbprint>"
  }
}
```

Điểm quan trọng:

1. AS **quyết định** binding khi phát hành và lưu metadata đáng tin.
2. RS **nhận token và proof/chứng thư**, sau đó so với binding **do AS xác nhận**.
3. Một giá trị `jkt` hoặc `x5t#S256` do client gửi tùy ý **không chứng minh token đã được cấp với binding đó**.
4. **HMAC fingerprint dùng tra cứu token** khác với **JWK thumbprint/chứng thư dùng sender constraint**; không trộn vai trò hai loại.

### 4.1. Introspection có thể công bố `cnf`

Với opaque token sender-constrained, AS có thể trả metadata:

```json
{
  "active": true,
  "token_type": "DPoP",
  "client_id": "orders-portal",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800,
  "cnf": {
    "jkt": "<base64url-jwk-thumbprint>"
  }
}
```

`cnf` biểu thị confirmation/binding theo profile được AS/RS thống nhất. **RFC 7662 không bắt buộc mọi introspection response phải có `cnf`**. Một Resource Server yêu cầu sender-constrained token phải có **nguồn binding đáng tin theo hợp đồng**; nếu thiếu metadata cần thiết, không tự hạ cấp token thành bearer.

### 4.2. Metadata `cnf` không phải private key

JWK thumbprint (`jkt`) hoặc SHA-256 certificate thumbprint (`x5t#S256`) là **giá trị nhận diện khóa/chứng thư**, không phải private key. AS và RS không cần nhận private key để kiểm tra. **Client phải giữ private key** của mình, và bằng chứng phải được kiểm tra theo request hiện tại.

## 5. Ai thực thi phần nào?

| Thành phần | Trách nhiệm chính |
|---|---|
| **OAuth client** | Tạo/giữ khóa hoặc client certificate, gửi proof/cert đúng; giữ token bí mật và không log private key |
| **Authorization Server** | Xác thực grant/client, xác minh proof hoặc chứng thư lúc phát hành, bind token với khóa/cert đã kiểm chứng |
| **Token store** | Lưu `active`, `exp`, scope, audience, client/grant và binding metadata; hỗ trợ thu hồi |
| **Introspection endpoint** | Xác thực caller RS, xác minh token state, trả metadata binding theo quyền caller |
| **Resource Server** | Kiểm tra token thực sự dành cho API, còn active và proof/cert khớp **mỗi request** theo profile |
| **Gateway/sidecar** | Có thể làm điểm xác minh hoặc chuyển thông tin bảo vệ; không tin header giả mạo từ Internet |
| **KMS/HSM/keystore phía client** | Bảo vệ private key, giảm nguy cơ xuất khóa và hỗ trợ lifecycle/rotation |
| **Security/Operations** | Định nghĩa policy binding, quan sát replay, sự cố khóa, thu hồi và phục hồi |

**AS cấp token có binding không tự thay RS xác minh sender ở request nghiệp vụ.** Introspection trả `active:true` không biết chắc client đang kết nối RS **hiện tại** có private key/certificate khớp hay không, trừ khi RS thực hiện kiểm tra và ràng buộc được hợp đồng xác minh tin cậy.

## 6. DPoP: sender constraint ở tầng ứng dụng HTTP

**DPoP — Demonstrating Proof-of-Possession** (RFC 9449) sử dụng **khóa bất đối xứng của client**. Client tạo một JWT proof được ký bởi private key, chứa thông tin về request cần thực hiện. AS bind access token với **thumbprint của JWK public key**. Khi gọi RS, client gửi **token và DPoP proof**; RS xác minh chữ ký, nội dung request và binding.

DPoP được thiết kế để sử dụng cùng OAuth access token và có thể áp dụng **cho opaque token**: bản thân opaque token vẫn là chuỗi không có cấu trúc, còn RS lấy `cnf.jkt` từ introspection.

### 6.1. Lúc client xin token

Ví dụ client có authorization grant hợp lệ và gửi token request kèm DPoP proof:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-DPoP-proof-JWT-for-token-endpoint>

grant_type=authorization_code&client_id=orders-portal&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier>
```

Đây là ví dụ **public client dùng PKCE** với DPoP. Client confidential còn cần xác thực theo phương thức đã đăng ký. **PKCE không phải token binding**: PKCE giúp chống đánh cắp authorization code trong flow; DPoP ràng buộc token với khóa của bên trình bày.

AS kiểm tra DPoP proof ở token endpoint, grant, client và policy; sau đó có thể cấp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT-DPoP-opaque-value",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**`token_type=DPoP` là một chỉ dẫn quan trọng:** client cần trình bày token ở Resource Server theo DPoP profile, **không đổi thành Bearer chỉ vì token string vẫn là opaque**. AS phải lưu `cnf.jkt` tương ứng với public key đã xác minh.

### 6.2. Lúc client gọi Resource Server

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: DPoP AT-DPoP-opaque-value
DPoP: <fresh-signed-DPoP-proof-JWT-for-GET-orders-123>
```

RS nhận hai dữ liệu:

- `Authorization: DPoP ...`: access token dùng cho API.
- `DPoP: ...`: proof JWT được ký, ràng buộc **request hiện tại** với private key.

Không được coi hai header này là hai token OAuth độc lập; proof không phải access token và không thay thế việc token phải `active:true`, đúng audience và đủ scope.

### 6.3. Proof JWT gồm những gì?

Một proof có **protected header** ví dụ:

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

Payload dành cho một request GET API ví dụ:

```json
{
  "jti": "f23d05ec-420a-4f4a-8f1d-c7bba93f4e14",
  "htm": "GET",
  "htu": "https://orders.example.test/orders/123",
  "iat": 1796461220,
  "ath": "<base64url-sha256-of-access-token>",
  "nonce": "<server-issued-nonce-when-required>"
}
```

| Trường | Vai trò | Điều RS cần xác minh |
|---|---|---|
| `typ` | Xác định loại JWT proof | DPoP proof, không chấp nhận JWT loại khác |
| `alg` | Thuật toán ký bất đối xứng được hỗ trợ | Chữ ký hợp lệ và thuật toán được policy chấp nhận; không `none` |
| `jwk` | **Public key** dùng kiểm tra chữ ký | Không chứa private key; thumbprint phải khớp token `cnf.jkt` |
| `jti` | Định danh proof duy nhất | Phát hiện replay trong cửa sổ chấp nhận |
| `htm` | HTTP method | Khớp method thực tế, ví dụ `GET` |
| `htu` | HTTP URI đích | Khớp URI sau chuẩn hóa theo quy tắc RFC 9449 |
| `iat` | Thời điểm tạo proof | Nằm trong cửa sổ thời gian cho phép, có skew budget chặt |
| `ath` | Hash access token hiện tại | Khớp hash của **chính token được trình bày** |
| `nonce` | Nonce do AS/RS phát hành khi yêu cầu | Khớp nonce hợp lệ, hỗ trợ chống replay theo profile |

Ở DPoP proof dành cho token endpoint **chưa có access token để gắn `ath`** trong trường hợp cấp token thông thường; khi **dùng access token gọi RS**, `ath` là điều kiện cần theo profile. Ví dụ `nonce` ở trên chỉ áp dụng **khi server yêu cầu**; không phải mọi deployment đều bắt buộc nonce.

**Không đưa private key vào JWT header `jwk`.** Chỉ công bố thành phần public.

### 6.4. Cách tính `ath`

Theo RFC 9449, `ath` là **SHA-256 hash của access token theo dạng byte**, rồi **Base64URL không padding**. Mã minh họa Node.js:

```javascript
import { createHash } from "node:crypto";

function computeAth(accessToken) {
  // DPoP access tokens in this example use ASCII-safe token syntax.
  return createHash("sha256")
    .update(accessToken, "ascii")
    .digest("base64url");
}

const ath = computeAth("AT-DPoP-opaque-value");
```

Đây là **công thức tính hash**, không phải mã ký hoặc xác minh DPoP proof. Đừng dùng `ath` như giá trị quyết định quyền một mình: nếu attacker có token string, họ cũng có thể tính hash, nhưng **không thể tạo chữ ký hợp lệ bằng private key mà họ không có**.

### 6.5. JWK thumbprint `jkt`

AS và RS có thể xác định khóa qua **JWK thumbprint** theo RFC 7638. Với public EC JWK, các member bắt buộc được chuẩn hóa theo quy tắc RFC tương ứng trước khi hash. Kết quả được Base64URL hóa để tạo thumbprint:

```text
public JWK
    -> chuẩn hóa thành viên bắt buộc theo RFC 7638
    -> SHA-256
    -> Base64URL không padding
    -> jkt
```

**Không hash toàn bộ JSON gốc** tùy tiện: thứ tự key, whitespace hoặc các member bổ sung có thể khiến kết quả khác. Nên dùng thư viện JWK thumbprint được kiểm thử, không tự viết canonicalization rồi dùng trong production.

## 7. Resource Server kiểm tra DPoP-bound opaque token

```mermaid
sequenceDiagram
    autonumber
    participant C as DPoP Client
    participant R as Orders Resource Server
    participant A as Authorization Server
    participant S as Opaque Token Store
    C->>R: Authorization: DPoP AT1 + DPoP proof P1
    R->>A: POST /introspect token=AT1 (RS auth riêng)
    A->>S: Kiểm tra token, grant, expiry, revoke
    S-->>A: active + jkt + aud + scope + exp
    A-->>R: active=true, cnf.jkt=K1, aud=orders-api
    R->>R: Xác minh chữ ký proof và public JWK
    R->>R: Đối chiếu JWK thumbprint với cnf.jkt
    R->>R: Kiểm tra htm, htu, iat, jti, ath, nonce nếu cần
    R->>R: Kiểm tra audience/scope/exp và quyền order
    R-->>C: Cho phép khi tất cả điều kiện đạt
```

### 7.1. Thứ tự điều kiện bảo mật

Giả mã:

```text
authorize_dpop_request(request, required_scope, object_id):
    token = extract_single_authorization_credential(request, "DPoP")
    proof = extract_single_dpop_proof(request)
    if token missing_or_malformed or proof missing_or_malformed:
        return DENY

    metadata = introspect_or_use_current_verified_cache(token, trusted_AS)
    if introspection_unavailable and no_current_cache:
        return SERVICE_UNAVAILABLE
    if metadata.active is not boolean true:
        return DENY
    if metadata.token_type != "DPoP":
        return DENY
    if metadata.cnf.jkt absent_or_malformed:
        return DENY

    public_jwk = verify_dpop_proof_signature_and_headers(proof)
    if public_jwk invalid:
        return DENY
    if jwk_thumbprint(public_jwk) != metadata.cnf.jkt:
        return DENY

    if proof.htm != current_http_method:
        return DENY
    if not htu_matches_effective_target_uri(proof.htu, request):
        return DENY
    if proof.iat outside_allowed_window:
        return DENY
    if seen_jti_for_bound_key_and_window(proof.jti, metadata.cnf.jkt):
        return DENY
    if proof.ath != SHA256_BASE64URL(access_token_bytes):
        return DENY
    if nonce_required and not verify_nonce(proof.nonce):
        return CHALLENGE_FOR_NONCE_OR_DENY

    if not audience_contains(metadata.aud, "orders-api"):
        return DENY
    if not exact_scope_match(metadata.scope, required_scope):
        return INSUFFICIENT_SCOPE
    if not time_limits_and_grant_policy_valid(metadata):
        return DENY
    if not principal_can_access_object(metadata, object_id):
        return DENY
    return ALLOW
```

**Đây là kiến trúc minh họa, không phải code production.** Parser và thuật toán ký phải tuân thủ RFC 9449/JOSE, ngăn algorithm confusion, JWK injection, token confusion, replay và SSRF. Không tự cho phép request nếu một trong các điều kiện sender constraint thất bại.

### 7.2. Kiểm tra URI đúng trong hệ thống có reverse proxy

DPoP `htu` liên kết proof với **HTTP URI của request**, sau chuẩn hóa theo profile; query và fragment không được dùng làm cơ sở so khớp `htu` theo RFC 9449. Với gateway:

```text
Client thực gọi: https://api.example.test/orders/123
Backend thấy:    http://orders-service:8080/orders/123
```

Nếu backend tự tính target URI từ hostname nội bộ mà không có hợp đồng với gateway, một proof hợp lệ có thể bị từ chối; nếu backend **tin `X-Forwarded-Host` do Internet client tự chèn**, attacker có thể thao túng kết quả.

Thiết kế cần:

- Có nguồn xác định **effective external URI** từ routing/gateway tin cậy.
- Chỉ tin forwarded metadata khi do **proxy đã được xác thực** thiết lập và đã xóa giá trị do client chèn.
- Áp dụng thuật toán chuẩn hóa `htu` thống nhất với profile.
- Không thay so khớp URI bằng `startsWith("https://api.example.test")`.
- Kiểm thử rewrite, prefix routing, HTTP method, proxy TLS termination và URL normalization.

### 7.3. Replay cache cho `jti`

Một proof được ký đúng có thể bị attacker chép lại và gửi đến **cùng method/URL trong cửa sổ hợp lệ** nếu RS không kiểm tra replay. Cần theo dõi `jti` trong cửa sổ thời gian phù hợp, ràng buộc với khóa/sender và ngữ cảnh policy:

```text
replay_key = HMAC(protected_key, "dpop:" || jkt || ":" || jti)
SET replay_key seen NX EX <bounded-proof-window>
```

Nếu thao tác `NX` thất bại do `jti` đã tồn tại, proof có thể là replay và phải bị từ chối theo policy. **Lệnh trên chỉ minh họa**. Hệ thực cần xem xét:

- Tính nguyên tử khi hai request cùng `jti` đến đồng thời.
- Replay store dùng chung giữa các RS node/region hoặc consistency phù hợp.
- TTL replay window, clock skew, cache outage và giới hạn dung lượng.
- Không log proof JWT hay raw access token.
- Trạng thái lỗi của replay store: **không tắt kiểm tra replay** chỉ để giữ availability khi policy yêu cầu sender constraint mạnh.

Nếu sử dụng nonce do RS/AS phát hành, vẫn phải tuân thủ yêu cầu `jti` và replay policy tương ứng; **nonce không phải cách tự động miễn kiểm tra mọi replay**.

## 8. mTLS certificate-bound access token

**mTLS — mutual TLS** cho phép **server xác thực client certificate trong quá trình thiết lập kết nối TLS**. RFC 8705 mô tả cả **OAuth 2.0 mTLS client authentication** và **certificate-bound access token**.

Hai tính năng liên quan nhưng không đồng nhất:

1. **mTLS client authentication tại AS:** client chứng minh danh tính khi gọi token endpoint bằng chứng thư theo phương thức đăng ký.
2. **Certificate-bound access token:** AS gắn token được cấp với **thumbprint chứng thư client**, còn RS yêu cầu chứng thư phù hợp khi token được dùng.

**Chỉ AS dùng mTLS để xác thực client khi phát hành không tự chứng minh RS đang kiểm tra token bound với cert.** Phải có metadata binding và enforcement tại đường API.

### 8.1. AS cấp access token bound với certificate

AS có thể lưu:

```json
{
  "kind": "access_token",
  "client_id": "warehouse-service",
  "audiences": ["inventory-api"],
  "scopes": ["inventory:read"],
  "status": "ACTIVE",
  "expires_at": 1796461800,
  "sender_constraint": {
    "type": "mtls",
    "x5t#S256": "<certificate-thumbprint>"
  }
}
```

Sau đó Resource Server introspect token và nhận:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "warehouse-service",
  "aud": "inventory-api",
  "scope": "inventory:read",
  "exp": 1796461800,
  "cnf": {
    "x5t#S256": "<certificate-thumbprint>"
  }
}
```

`x5t#S256` là **Base64URL-encoded SHA-256 hash của DER-encoded X.509 certificate** dùng để bind token, theo profile. Nó **không phải** HMAC fingerprint của opaque token trong token store.

### 8.2. Client trình bày token khi gọi API

```http
GET /inventory/items HTTP/1.1
Host: inventory.example.test
Authorization: Bearer AT-mTLS-bound-opaque
```

Request HTTP trên đi qua **một kết nối TLS có client certificate** được kiểm tra. Với mTLS certificate-bound token, header vẫn có thể là **`Authorization: Bearer`**; sự ràng buộc nằm ở **TLS client certificate**, không phải DPoP header.

RS cần:

1. Kiểm tra TLS handshake và certificate theo trust policy.
2. Có được **chứng thư client thực tế** từ kết nối hoặc từ một TLS terminator tin cậy, với đường chuyển thông tin chống giả mạo.
3. Tính SHA-256 thumbprint của cert đã xác minh theo RFC 8705.
4. Đối chiếu **chính xác** với `cnf["x5t#S256"]` từ metadata token do AS công bố.
5. Kiểm tra `active`, audience, scope, `exp`, token type và quyền dữ liệu.

Nếu chứng thư không khớp, **từ chối ngay cả khi token còn active**.

### 8.3. mTLS qua API gateway

Trong nhiều hạ tầng, TLS dừng tại gateway:

```text
Client --mTLS--> API Gateway --mTLS/service-auth--> Inventory API
```

Backend có thể không trực tiếp thấy client certificate. Có hai mô hình:

- **Gateway là điểm enforcement:** gateway xác minh client cert, thumbprint và token binding; backend chỉ tin identity context đã được bảo vệ theo đường nội bộ.
- **Backend xác minh chứng nhận do gateway chuyển:** gateway có thể chuyển thumbprint/attestation qua kênh nội bộ có xác thực và chống giả mạo, backend xác minh nguồn và chính sách.

**Không bao giờ chấp nhận `X-Client-Cert` hoặc `X-Client-Cert-Thumbprint` do Internet client tự cung cấp** như bằng chứng TLS client authentication. Ingress phải xóa header giả mạo và chỉ tái tạo thông tin đã kiểm chứng. Nếu backend có đường bypass gateway, phải chặn mạng hoặc tự thực thi authentication phù hợp.

### 8.4. Luân chuyển chứng thư

Nếu token AT1 bind với certificate C1, thay sang C2 **không tự đổi AT1 thành token bind C2**. Cần:

1. Cấp certificate/khóa mới theo PKI policy.
2. AS phát hành access token mới gắn với C2 nếu grant/policy cho phép.
3. Client dùng token mới qua kết nối có C2.
4. Retire C1 và xử lý token bind C1 còn sống theo kế hoạch.
5. Khi C1 bị lộ, ưu tiên revoke/containment thay vì overlap kéo dài.

Không rebind access token cũ chỉ bằng cách client gửi một chứng thư mới nếu AS chưa chấp thuận.

## 9. So sánh DPoP, mTLS và bearer thuần

| Đặc điểm | Bearer thuần | DPoP-bound access token | mTLS certificate-bound access token |
|---|---|---|---|
| Cần token bí mật? | Có | Có | Có |
| Cần bằng chứng sở hữu khóa? | Không ở protocol Bearer thuần | Có, signed DPoP proof | Có, private key của client certificate trong TLS |
| HTTP authorization scheme điển hình | `Bearer` | `DPoP` | `Bearer` (kèm mTLS) |
| Bằng chứng ở request | Token | Header `DPoP` proof | Client certificate của kết nối |
| Binding metadata có thể thấy qua introspection | Không bắt buộc `cnf` | `cnf.jkt` | `cnf["x5t#S256"]` |
| Kiểm tra replay | Dựa vào hạn, scope, audience, revocation và biện pháp khác | `jti`, `iat`, `htm`, `htu`, `ath`, nonce khi cần | Kết nối TLS/chứng thư và policy; không mặc nhiên có DPoP `jti` |
| Phù hợp public client | Bearer đơn giản nhưng dễ replay khi lộ | Có thể phù hợp nếu bảo vệ key và JS/XSS risk được đánh giá | Thường khó hơn với browser/thiết bị tiêu dùng |
| Phù hợp service-to-service | Có nhưng rủi ro token leak | Có, nếu thư viện/phân phối key hỗ trợ | Thường phù hợp hạ tầng có PKI/mTLS |
| Khi token string bị lộ nhưng key/cert không lộ | Có nguy cơ dùng lại | Không đủ để tạo proof hợp lệ | Không đủ để xác thực cert đúng |
| Cần kiểm tra `active`/aud/exp/scope? | Có | Có | Có |

**Đừng chọn cơ chế chỉ vì “DPoP mạnh hơn mTLS” hoặc ngược lại**. Chọn theo loại client, khả năng giữ khóa, gateway/mesh architecture, hỗ trợ của AS/RS, threat model và chi phí vận hành.

## 10. Token binding không thay thế scope, audience và quyền nghiệp vụ

Giả sử AS phát hành opaque AT:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800,
  "cnf": {
    "jkt": "<thumbprint-key-A>"
  }
}
```

Một request có DPoP proof hợp lệ bằng khóa A **vẫn phải bị từ chối** nếu:

- Token đã bị revoke hoặc hết hạn.
- Token được gửi tới `payments-api` thay vì `orders-api`.
- Endpoint yêu cầu `orders:write` nhưng token chỉ có `orders:read`.
- Subject `employee-123` cố đọc đơn hàng thuộc tenant khác.
- Proof đúng khóa nhưng `htm`/`htu` không khớp request.
- DPoP `jti` đã được dùng hoặc `ath` thuộc token khác.

Không dùng sender binding để suy ra **tất cả quyền của người giữ khóa**. Khóa chứng minh mối liên hệ với token, không chứng minh subject được làm mọi thao tác.

### 10.1. Chống nhầm client ID với binding

`client_id=orders-portal` trong introspection cho biết client được cấp token. Người đánh cắp token có thể gửi chính chuỗi token đó; RS nhìn metadata vẫn thấy `client_id=orders-portal`. **Client ID không phải proof**. DPoP/mTLS yêu cầu chứng minh sở hữu khóa/chứng thư gắn với token tại request.

## 11. Token binding và refresh token

Refresh token (RT) cho phép client xin access token mới tại token endpoint khi grant còn hợp lệ. **RT không dùng để gọi Resource Server**. Sender constraint có thể được áp dụng cho access token, refresh token hoặc cả hai tùy OAuth profile và chính sách AS.

### 11.1. DPoP hoặc mTLS có thể bảo vệ RT

Nếu refresh token được AS ràng buộc với client key/cert, AS cần kiểm tra bằng chứng phù hợp khi client dùng RT:

```text
Client -> AS token endpoint:
  refresh_token = RT1
  proof_of_sender = DPoP proof hoặc mTLS cert phù hợp

AS:
  RT1 còn hạn/chưa revoke?
  RT1 thuộc đúng client/grant?
  Sender proof hợp lệ và khớp RT binding?
  Scope/resource không vượt grant?
  Cho phép cấp AT2 (và RT2 nếu rotation policy)?
```

**Sender-constrained RT** và **refresh token rotation** là **hai biện pháp khác nhau**. RFC 9700 yêu cầu public client có RT phải sử dụng cơ chế chống replay phù hợp, chẳng hạn sender constraint hoặc RT rotation theo BCP. Việc áp dụng cả hai có thể tăng kiểm soát nhưng cần giải quyết concurrency và key lifecycle.

### 11.2. RT rotation và khóa ràng buộc

Khi RT1 dùng một lần và AS cấp RT2:

- AS phải bảo đảm **single-use** nếu triển khai rotation.
- Client nhiều tab/process cần **single-flight** để tránh RT1 được gửi lại ngoài ý muốn.
- AS cần có **atomic state change/CAS** để ngăn hai request refresh cùng RT1 đều thành công.
- Nếu đổi khóa DPoP/mTLS cùng lúc refresh, AS phải xác định chính sách **rebind** rõ ràng; không chấp nhận client tự gắn RT bị đánh cắp sang khóa tùy ý.
- Replay detection có thể khiến cả RT family bị revoke; cần recovery và audit.

**Binding của access token mới không tự bắt buộc giống 100% binding của RT cũ** trong mọi triển khai; AS quyết định theo profile/grant và bằng chứng hợp lệ. Không cho phép mở rộng quyền hay đổi key mà bỏ xác thực.

### 11.3. PKCE, RT rotation và token binding bổ sung cho nhau

| Cơ chế | Bài toán chính |
|---|---|
| PKCE | Chống bị chiếm authorization code trong code flow |
| RT rotation | Phát hiện/suy giảm lạm dụng RT đã bị dùng lại |
| Sender-constrained RT | Giảm replay RT nếu kẻ tấn công không có khóa/chứng thư |
| Sender-constrained AT | Giảm replay AT bị sao chép |
| Introspection/revocation | Kiểm tra trạng thái và chặn token trước hạn |

**Không chọn một cơ chế rồi bỏ qua các điều kiện khác**. Một hệ OAuth an toàn thường kết hợp nhiều lớp.

## 12. Binding và vòng đời khóa

### 12.1. DPoP key rotation

Một AT bind với `jkt(K1)`. Nếu client chuyển sang khóa K2:

```text
AT1.cnf.jkt = JWK-thumbprint(K1)
DPoP proof với K2 + AT1 -> RS từ chối
```

Thông thường cần xin **AT mới bound với K2** theo quy trình AS cho phép. Không thay `cnf.jkt` bằng dữ liệu client tự gửi tại RS. Khi K1 bị lộ, phải đánh giá cả token bound K1 và RT/grant liên quan; có thể revoke và cấp credential mới.

### 12.2. mTLS certificate rotation

```text
AT1.cnf["x5t#S256"] = thumbprint(C1)
Client kết nối với C2, trình bày AT1 -> RS từ chối
```

Planned cert rotation có thể có cửa sổ **client dùng song song AT1+C1 và AT2+C2**, nhưng mỗi cặp phải khớp đúng. Nếu C1 bị compromise, không giữ token/cert cũ hoạt động chỉ vì chờ rollout hoàn tất.

### 12.3. Opaque token store lookup HMAC không phải sender key

Một hệ thống có thể dùng:

```text
lookup_key = HMAC(K_AS_lookup, opaque_access_token)
```

`K_AS_lookup` được AS giữ để tra token record. **Đây không phải private key DPoP hoặc private key mTLS client**. Đổi `K_AS_lookup` phải xử lý token đang sống qua key version/dual-read/migration; việc đó không tự rebind token sang một client key khác.

### 12.4. Revocation nhanh hơn lịch rotation

Nếu key bị lộ:

1. Đánh giá token/grant/RT family nào bind với key đó.
2. Thu hồi theo phạm vi rủi ro và chính sách bảo mật.
3. Cập nhật AS/token store, đồng bộ trạng thái và cache.
4. Phát hành token/key mới từ nguồn tin cậy, tránh khôi phục key đã lộ.
5. Kiểm tra RS/gateway ở mọi region thực sự từ chối token cũ.

**Không chờ `exp` hoặc đến kỳ rotate key** nếu bằng chứng compromise yêu cầu chặn ngay.

## 13. Khi token bị thu hồi: sender constraint không có quyền phủ quyết

Opaque token có thể được AS đánh dấu `REVOKED` trong KV store hoặc vô hiệu qua grant/client epoch. Introspection mới:

```json
{"active": false}
```

RS **từ chối token**, kể cả khi request có DPoP proof ký đúng hoặc mTLS certificate hợp lệ. Binding chỉ chứng minh một **quan hệ sở hữu khóa**, không làm sống lại token đã mất hiệu lực.

### 13.1. Cache introspection và replay proof là hai bộ nhớ khác nhau

| Thành phần cache | Lưu gì? | Quy tắc sống còn |
|---|---|---|
| **Positive introspection cache** | `active:true`, scope, audience, `exp`, `cnf` đã xác minh | TTL không vượt token `exp` và policy thu hồi |
| **DPoP replay cache** | `jti`/thumbprint hoặc fingerprint proof đã dùng | TTL theo cửa sổ proof, atomic chống lặp |
| **AS token store** | Trạng thái token/grant/key binding | Nguồn quyết định `active`/revocation theo policy |
| **Client token cache** | AT/RT và deadline sử dụng | Bảo vệ credential, refresh đúng lúc; không quyết định RS authorization |

Một RS cache `cnf.jkt` từ introspection **vẫn phải kiểm tra DPoP proof ở mỗi request**. Không cache quyết định “client đã chứng minh sở hữu khóa một lần” rồi bỏ qua `jti`, `htm`, `htu`, `ath` ở các request sau.

### 13.2. Giới hạn positive cache bởi `exp`

```text
positive_cache_ttl = min(policy_ttl, max(0, token_exp - now))
```

Ví dụ RS cache 15 giây nhưng token còn 4 giây đến `exp`: không dùng metadata `active:true` quá 4 giây. Nếu AS không cung cấp `exp` và hợp đồng RS đòi hạn tuyệt đối, cần từ chối hoặc dùng nguồn thời gian thay thế được bảo đảm; không tự đoán thời hạn từ độ dài token.

### 13.3. AS/introspection outage

Nếu AS timeout/`5xx`:

- RS chỉ có thể dùng **introspection cache dương còn hạn** nếu policy cho phép, đồng thời vẫn kiểm tra proof/cert cho request hiện tại.
- Không kéo dài cache quá TTL vì AS không sẵn sàng.
- Không coi token chưa introspect là hợp lệ chỉ vì DPoP proof có chữ ký tốt.
- Nếu không có kết quả token đáng tin còn hạn, **fail closed**, thường là lỗi dịch vụ như HTTP `503`.
- Replay cache cũng cần fail-safe riêng; không bỏ kiểm tra replay khi kho `jti` không sẵn sàng nếu policy bắt buộc.

**Timeout không phải bằng chứng token `active:false`**, và proof hợp lệ không phải bằng chứng `active:true`.

## 14. Threat model: kẻ tấn công có gì?

Một đánh giá sender constraint phải nêu cụ thể attacker đã chiếm được thành phần nào.

### 14.1. Chỉ có bearer/DPoP-bound token string

Attacker có `AT1` nhưng không có khóa K1. Nếu AT1 là **Bearer thuần**, attacker có thể dùng khi còn hiệu lực và đúng audience. Nếu AT1 **DPoP-bound**, attacker không thể tạo proof hợp lệ với K1; nếu **mTLS-bound**, attacker không có C1/private key sẽ không hoàn thành bước xác thực client certificate phù hợp.

### 14.2. Có token và một proof cũ

Attacker lấy `AT1` và một DPoP proof P1 đã sử dụng. Với **replay cache `jti`**, proof lặp phải bị từ chối. `htm`/`htu`/`ath` cũng giới hạn khả năng dùng proof trên method, URL hoặc token khác. Cửa sổ thời gian ngắn, nonce khi áp dụng và chính sách đồng bộ replay store giúp giảm thêm nguy cơ.

**Nếu replay cache chỉ cục bộ một node và request khác đến node khác**, proof có thể bị dùng lại trừ khi có consistency/routing bảo đảm. Đây là vấn đề **phân tán trạng thái bảo mật**, không chỉ là kiểm tra chữ ký.

### 14.3. Có token và private key/chứng thư

Nếu attacker có cả token và khóa/chứng thư, sender constraint không còn đủ để chặn replay. Phải:

1. Revoke AT/RT/grant bị ảnh hưởng.
2. Rotate key/cert theo quy trình an toàn.
3. Ngăn cấp token mới từ credential bị lộ.
4. Điều tra logs, client session và đường đánh cắp.
5. Xác minh denial thực tế ở RS sau cache/replication.

### 14.4. Malware hoặc XSS có quyền gọi hàm ký

Private key được đánh dấu **non-exportable** có thể không bị đọc ra nhưng code độc hại chạy trong cùng môi trường vẫn **yêu cầu key API ký một proof**, tùy mô hình truy cập. Vì vậy DPoP không tự giải quyết XSS, compromised client runtime hoặc quyền API bị lạm dụng bởi ứng dụng hợp lệ.

Kiến trúc browser có thể cân nhắc BFF, CSP, bảo vệ session/CSRF và vùng lưu khóa phù hợp. **Chọn DPoP không cho phép bỏ qua các lớp phòng chống XSS và object-level authorization.**

### 14.5. Client thật nhưng dùng sai scope/audience

Đây không phải tấn công sao chép token; proof vẫn có thể hoàn toàn hợp lệ. RS phải từ chối nếu token không dành cho API hoặc scope không đủ. Binding không bảo đảm mọi hành động của client đều được cho phép.

## 15. Token binding trong gateway, service mesh và multi-region

### 15.1. Gateway xác minh toàn bộ

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant A as Authorization Server
    participant S as Orders Service
    C->>G: AT + DPoP proof hoặc mTLS certificate
    G->>A: Introspect AT bằng RS credentials
    A-->>G: active, aud, scope, exp, cnf
    G->>G: Kiểm tra binding và quyền route
    G->>S: Internal authenticated context
    S->>S: Kiểm tra quyền object/tenant
    S-->>G: Kết quả
    G-->>C: HTTP response
```

Mô hình này chỉ an toàn nếu:

- Backend **không thể bị gọi trực tiếp** từ mạng không tin cậy để bỏ qua gateway.
- Gateway xóa các header nội bộ do client tự khai trước khi tạo identity context.
- Kết nối gateway → backend được xác thực/bảo vệ; backend xác minh context đến từ gateway thực sự.
- DPoP `htu` được tính theo **URI client thực gọi**, không dùng host nội bộ sai ngữ cảnh.
- Gateway kiểm tra sender constraint ở mỗi request hoặc truyền bằng chứng đủ mạnh để backend thực thi đúng.
- Backend tiếp tục kiểm tra **quyền trên tài nguyên nghiệp vụ**.

### 15.2. mTLS certificate ở TLS terminator

Nếu gateway terminate mTLS, backend không nên chỉ lấy `req.headers["X-Client-Cert"]` rồi tin đó là chứng thư của caller. Cần **kênh tin cậy** và xác minh do gateway thực hiện; nếu header bên ngoài còn được forward nguyên, attacker có thể giả mạo binding.

### 15.3. DPoP replay ở nhiều node

Với nhiều RS instance:

```text
Request 1: P1 jti=abc -> node A -> accept
Request 2: P1 jti=abc -> node B -> nếu B không biết A đã thấy jti
```

Cần thiết kế **replay detection dùng chung hoặc bảo đảm consistency khác đã được chứng minh**. Khi multi-region có eventual replication, phải đánh giá cửa sổ cross-region replay, không chỉ đo local test success.

### 15.4. Token exchange giữa microservice

Một backend nhận token bound với khóa client và `aud=frontend-api`, sau đó cần gọi `payments-api`. Không tự forward token đó:

- Audience không đúng có thể làm downstream từ chối.
- Proof của client được ký cho request tới frontend, không tự khớp request backend → downstream.
- Backend không sở hữu private key của client nên không được giả làm client.

Nếu cần delegation, dùng **token exchange** theo RFC 8693 hoặc một cơ chế on-behalf-of được AS hỗ trợ để nhận token mới dành cho downstream, với chủ thể/actor/quyền được AS kiểm soát.

## 16. Cách đặt policy ở AS và RS

Một **binding contract** nên được viết tường minh cho mỗi API và loại client.

| Mục | Giá trị minh họa |
|---|---|
| Resource Server | Orders API |
| Issuer tin cậy | `https://auth.example.test` |
| Audience | `orders-api` |
| Token format | Opaque access token |
| Sender constraint | `DPoP` bắt buộc với public client |
| Token type | `DPoP` |
| Confirmation metadata | `cnf.jkt` |
| Proof per request | Bắt buộc |
| Thuật toán ký proof | Cho phép các asymmetric alg được review |
| Proof replay | Kiểm tra `jti` trong cửa sổ đã cấu hình |
| Method/URI/token hash | Kiểm tra `htm`, `htu`, `ath` |
| Audience/scope | Exact audience match, scope theo endpoint |
| Positive cache | TTL giới hạn bởi `exp` và revoke SLO |
| Missing `cnf` | Từ chối ở endpoint bắt buộc binding |
| Không thể xác minh | Fail closed, lỗi dịch vụ phù hợp |
| Key rotation | AT mới phải bind với key mới |

Đây là bảng **minh họa hợp đồng**, không phải các giá trị có thể dùng nguyên cho mọi AS. Với API dùng mTLS, thay phương thức proof bằng certificate verification và metadata `cnf["x5t#S256"]`.

### 16.1. Chính sách migration từ Bearer sang DPoP

Nếu API đang chấp nhận bearer và muốn chuyển:

1. Kiểm kê client/SDK/browser/BFF và khả năng tạo, lưu private key.
2. Cấu hình AS phát hành AT bound với DPoP theo đúng grant.
3. Triển khai RS/gateway hỗ trợ xác minh DPoP **trước** khi bắt buộc client sử dụng.
4. Canary một nhóm client; kiểm tra `cnf.jkt` và proof trên đường request thật.
5. Theo dõi `invalid_dpop_proof`, nonce challenge, URL rewrite và replay.
6. Nếu buộc chấp nhận đồng thời Bearer/DPoP một thời gian, **gắn policy rõ với loại token và endpoint**; không cho DPoP-bound token được dùng theo Bearer.
7. Kết thúc migration, vô hiệu fallback không được phép, đo lỗi và audit.

**Chấp nhận Bearer token cũ trong giai đoạn chuyển đổi là quyết định rủi ro có hạn**, không phải cơ chế tự động của RFC 9449. Không duy trì fallback vô thời hạn chỉ vì một vài client chưa nâng cấp.

## 17. Xử lý lỗi cho token bound

Các lỗi cần được phân biệt theo lớp:

| Tình huống | Ý nghĩa | Xử lý minh họa |
|---|---|---|
| Không có access token ở endpoint yêu cầu token | Thiếu credential | `401`, challenge phù hợp |
| Token đã revoke/expired | Không hợp lệ | `401`, `invalid_token` khi phù hợp |
| Token DPoP-bound nhưng request dùng `Bearer` | Sai cơ chế trình bày | Từ chối, không downgrade |
| Token active nhưng thiếu `cnf` ở API bắt buộc binding | Thiếu bằng chứng binding đáng tin | Từ chối |
| Proof JWT sai chữ ký/`alg`/`typ` | Proof không hợp lệ | Từ chối theo DPoP profile |
| `jkt` không khớp token | Người gửi không chứng minh đúng khóa | Từ chối |
| `ath`/`htm`/`htu` sai | Proof dành cho token/request khác | Từ chối |
| `jti` đã dùng | Replay proof | Từ chối, ghi tín hiệu rủi ro |
| Cần nonce mới | Chưa có nonce hợp lệ | DPoP nonce challenge theo RFC 9449 |
| mTLS certificate không khớp `x5t#S256` | Sender constraint sai | Từ chối |
| Đúng binding nhưng thiếu scope | Không đủ quyền | `403`, `insufficient_scope` nếu phù hợp |
| Đúng binding và scope nhưng object sai tenant | Thiếu quyền nghiệp vụ | `403` hoặc `404` theo policy |
| AS/introspection lỗi `5xx` | Không xác minh được token | Cache hợp lệ còn hạn hoặc fail closed, ví dụ `503` |
| Replay cache outage | Không thể chứng minh proof chưa replay | Xử lý theo fail-safe policy; không tự bypass check |

### 17.1. Ví dụ DPoP nonce challenge

Một Resource Server áp dụng nonce có thể phản hồi theo profile:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <server-generated-nonce>
```

Client tạo **proof mới** chứa nonce được yêu cầu, chữ ký đúng và `jti` mới; không chỉ gửi lại proof cũ. Cách trả lỗi ở token endpoint có thể khác RS, cần tuân thủ RFC 9449 và thư viện AS/RS đang dùng. **Nonce challenge không có nghĩa access token được cấp thêm quyền.**

### 17.2. HTTP 401 của introspection không phải proof thất bại

Nếu RS gọi AS introspection và AS trả 401 vì **credential của RS** sai, đó là lỗi tích hợp/caller authentication. Không kết luận token của người dùng đã bị revoke. Nếu AS trả **200 với `{"active":false}`**, đó mới là kết quả token inactive theo contract.

## 18. Tình huống thực tế: Orders API và Payments API

Nền tảng có:

- **Orders Portal:** OAuth public client với Authorization Code + PKCE và DPoP.
- **Authorization Server:** phát hành opaque AT, lưu `cnf.jkt` trong token store và hỗ trợ introspection.
- **Orders API:** `aud=orders-api`, scope `orders:read`/`orders:write`, bắt buộc DPoP.
- **Payments API:** audience `payments-api` và chính sách riêng.

AS cấp AT1:

```json
{
  "active": true,
  "token_type": "DPoP",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800,
  "cnf": {
    "jkt": "<key-A-thumbprint>"
  }
}
```

| Request / sự kiện | Token/proof | Kiểm tra | Kết quả |
|---|---|---|---|
| Đọc đơn hàng của tenant được phép | AT1 + DPoP proof ký K-A đúng `htm`/`htu`/`ath` | Active, key, scope, audience, tenant đều đúng | Cho phép |
| Attacker lấy AT1 từ log | Chỉ AT1, không có K-A | Không tạo được proof hợp lệ | Từ chối |
| Attacker dùng lại proof cũ | AT1 + proof `jti` đã thấy | Replay cache phát hiện | Từ chối |
| Client đổi sang K-B nhưng dùng AT1 | Proof K-B, AT1 bind K-A | `jkt` mismatch | Từ chối |
| Client gửi AT1 theo Bearer | `Authorization: Bearer AT1` | Sai token presentation profile | Từ chối |
| Đọc Orders bằng proof hợp lệ nhưng token thiếu `orders:read` | AT có binding đúng nhưng scope sai | Scope không đủ | 403 / `insufficient_scope` |
| Đọc đơn hàng tenant khác | Binding và scope đúng | Object-level/tenant policy sai | Từ chối |
| Gửi AT1 tới Payments API | DPoP proof phù hợp URL Payments nhưng `aud=orders-api` | Sai audience | Từ chối |
| AT1 bị revoke ở AS | Proof K-A vẫn đúng | Introspection `active:false` | Từ chối |
| AS timeout, cache hết hạn | Proof hợp lệ nhưng trạng thái token chưa xác minh | Fail closed | Lỗi dịch vụ |

Điều cần ghi nhớ: **cả token và proof có thể hợp lệ về mặt mật mã mà request vẫn không được phép** vì thiếu scope, sai audience hoặc sai quyền dữ liệu.

## 19. Tình huống thực tế: Inventory service dùng mTLS

Backend `warehouse-sync` có client certificate C1 và access token AT2 bound với thumbprint C1:

```text
AS:
  client_id = warehouse-sync
  aud = inventory-api
  scope = inventory:read
  cnf["x5t#S256"] = thumbprint(C1)

RS request:
  Authorization: Bearer AT2
  TLS client certificate = C1
```

API kiểm tra mTLS và introspection:

1. Kết nối TLS mang certificate C1 hợp lệ theo trust policy.
2. Introspection `active:true` và `aud=inventory-api`.
3. `cnf["x5t#S256"]` khớp thumbprint C1.
4. Scope `inventory:read` đủ cho endpoint.
5. Dữ liệu truy cập nằm trong quyền service.

Nếu certificate C1 bị thay bằng C2 trong đợt rotation nhưng client vẫn gửi AT2, **RS phải từ chối** đến khi AS cấp token bound với C2 hoặc cơ chế chuyển đổi đáng tin được thiết kế. Không tắt certificate binding để chữa lỗi cutover.

## 20. Ma trận kiểm thử token binding

| Ca kiểm thử | Đầu vào / tình huống | Kỳ vọng |
|---|---|---|
| Opaque token đúng, không proof tại API DPoP-only | AT active nhưng thiếu DPoP header | Từ chối |
| DPoP AT dùng Bearer scheme | `Authorization: Bearer AT-DPoP` | Từ chối, không downgrade |
| DPoP proof hợp lệ | Chữ ký đúng, `jkt`/request/hash/replay pass | Qua bước sender constraint |
| Proof sai chữ ký | JWT bị sửa payload | Từ chối |
| Proof dùng `alg=none` | Không có chữ ký được chấp nhận | Từ chối |
| JWK có private member | Header chứa secret/private key | Từ chối theo parser/profile, không chấp nhận JWK không hợp lệ |
| JWK khác bound key | `cnf.jkt=K-A`, proof ký K-B | Từ chối |
| Thiếu `cnf.jkt` | Token active nhưng RS cần DPoP binding | Từ chối |
| Sai `htm` | Proof GET dùng cho POST | Từ chối |
| Sai `htu` | Proof Orders dùng cho Payments | Từ chối |
| Proxy URL rewrite | `htu` dùng public URI, backend dùng internal URL | Chỉ chấp nhận theo canonical trusted route |
| Sai `ath` | Proof của AT1 dùng với AT2 | Từ chối |
| Thiếu `ath` ở RS | DPoP proof request mang access token | Từ chối theo RFC 9449 |
| `iat` ngoài cửa sổ | Proof quá cũ/đến quá xa tương lai | Từ chối |
| Proof `jti` lặp | Request 2 dùng lại cùng proof | Từ chối bằng replay detection |
| `jti` lặp khác node | Replay qua nhiều RS instances | Không được bỏ qua do cache cục bộ |
| Nonce sai hoặc thiếu khi cần | Server yêu cầu nonce | DPoP nonce challenge/deny theo profile |
| Proof đúng nhưng AT inactive | Introspection `active:false` | Từ chối |
| Proof đúng nhưng sai audience | `aud=payments-api` gọi Orders | Từ chối |
| Proof đúng nhưng thiếu scope | Endpoint cần write, token chỉ read | Từ chối `insufficient_scope` khi phù hợp |
| Proof đúng nhưng sai tenant | User khác quyền dữ liệu | Từ chối |
| Client key rotation | AT1 bind K1, proof K2 | Từ chối, cần AT bound K2 |
| Token leaked, key không leaked | Attacker chỉ có AT1 | Không đủ để gọi DPoP RS |
| Token + key leaked | Attacker có cả hai | Giả định binding chưa đủ; revoke/incident response |
| mTLS cert khớp | AT có `cnf.x5t#S256` khớp cert | Qua sender check |
| mTLS cert mismatch | AT bound C1, request dùng C2 | Từ chối |
| mTLS termination tại gateway | Backend nhận identity context bảo vệ | Không tin header client giả mạo |
| mTLS không có client cert | Token bound nhưng request không có cert | Từ chối |
| AS introspection lỗi | Timeout, cache token hết hạn | Fail closed, không coi proof là token valid |
| Cache active gần `exp` | Token còn 4 giây, cache TTL policy 15 | Cache dương không vượt 4 giây |
| Token bị revoke | Cache hết TTL/invalidation | RS từ chối sau revoke theo SLO |
| Replay store outage | Không ghi/tra được `jti` | Không bỏ qua proof replay policy |
| Multi-issuer | `jkt` trùng nhưng token issuer khác | Không chấp nhận issuer/AS không tin cậy |
| HMAC lookup key rotation AS | Token cũ vẫn có binding chính xác | Introspection hoạt động theo key-version policy |
| Token exchange | Token bound frontend gửi downstream sai aud | Không tự forward, phải dùng grant/exchange hợp lệ |
| Log redaction | Request chứa AT/proof | Không ghi raw AT, proof, private key hoặc secret |

Kiểm thử phải đi qua **client → proxy/gateway → RS → AS/introspection → token store**, gồm HTTP/1.1/HTTP/2, nhiều instance và các nhánh timeout, invalidation, certificate rotation. Unit test chữ ký một mình **không chứng minh** hệ thống đã bảo vệ đúng token binding.

## 21. Giám sát và vận hành

### 21.1. Metrics cần có

| Metric | Câu hỏi vận hành |
|---|---|
| `sender_constraint_required_requests` | Bao nhiêu request bắt buộc DPoP/mTLS? |
| `dpop_proof_invalid_signature` | Có proof sai chữ ký tăng đột biến không? |
| `dpop_jwk_binding_mismatch` | Bao nhiêu request không khớp `cnf.jkt`? |
| `dpop_ath_mismatch` | Proof có dùng nhầm access token không? |
| `dpop_jti_replay_detected` | Có proof bị gửi lại? |
| `dpop_nonce_challenges` | Client có gặp lỗi đồng bộ nonce không? |
| `mTLS_certificate_mismatch` | Có client/cert rotation lỗi? |
| `missing_confirmation_metadata` | AS introspection có bỏ `cnf` khi API cần không? |
| `introspection_latency_p95_p99` | Việc kiểm tra token có gây tải/độ trễ lớn? |
| `positive_cache_hit_miss` | Cache token có hoạt động và TTL đúng? |
| `revocation_to_denial_latency` | Token bị lộ được chặn nhanh đến đâu? |
| `replay_store_errors` | Bộ nhớ chống replay có lỗi hoặc không đồng bộ? |
| `gateway_forwarded_identity_rejections` | Có request giả mạo trusted header? |

Không đưa **raw access token, DPoP proof, private JWK, refresh token, client secret hoặc full certificate private material** vào log/tracing/metrics. Dùng request ID, token fingerprint/HMAC, mã lỗi và key version đã được bảo vệ.

### 21.2. Triệu chứng thường gặp khi rollout

- **DPoP proof valid cục bộ nhưng RS báo sai `htu`:** kiểm tra TLS termination, public host/prefix, URL normalization và proxy metadata trust.
- **Nhiều lỗi `invalid_dpop_proof` sau key rotation:** client có thể đang dùng token bind K1 với proof K2.
- **Một node chấp nhận proof replay, node khác không:** replay cache không chia sẻ nhất quán.
- **AT mới vừa cấp nhưng introspection inactive:** AS instance hoặc token store chưa thấy issuance; kiểm tra consistency/read-after-write.
- **mTLS cert mismatch sau canary:** client đã đổi cert nhưng chưa đổi access token bound với cert mới.
- **Binding đúng nhưng API 403:** cần kiểm tra scope và object-level authorization, không tự tắt binding để “sửa lỗi”.

## 22. Những hiểu lầm thường gặp

**“Opaque token không thể token-binding vì không chứa JWT claims.”** Sai. AS lưu binding ở token metadata và công bố qua introspection; RS kiểm tra proof/cert.

**“Token binding là có TLS.”** Sai. TLS bảo vệ đường truyền; bearer token bị đọc từ log vẫn có thể replay. Sender constraint bổ sung bằng chứng sở hữu khóa/chứng thư.

**“Token binding có nghĩa buộc vào IP hoặc User-Agent.”** Không đúng theo PoP. IP/UA không phải bằng chứng mật mã của bên sở hữu khóa.

**“`client_id` trong introspection chứng minh caller chính là client.”** Sai. Token bị đánh cắp vẫn có cùng `client_id`; cần PoP theo profile nếu muốn chống replay.

**“DPoP chỉ hoạt động với JWT access token.”** Sai. DPoP proof là JWT, **access token được bind có thể là opaque**; binding metadata có thể đến qua RFC 7662 introspection.

**“DPoP proof chính là access token.”** Sai. Proof JWT được ký cho request, còn access token là credential riêng.

**“Chữ ký DPoP đúng là đủ.”** Sai. Phải kiểm tra `jkt` khớp token, method, URI, thời gian, `jti` replay, `ath`, nonce khi cần, và token scope/audience/trạng thái.

**“Có `cnf.jkt` thì mọi request đã được chứng minh.”** Sai. `cnf` chỉ mô tả binding; RS phải xác minh proof hiện tại.

**“Dùng DPoP-bound token ở `Authorization: Bearer` cũng được.”** Sai theo profile DPoP. Không hạ cấp sender constraint.

**“mTLS-bound token nhất thiết dùng `Authorization: mTLS`.”** Sai. Token có thể dùng **Bearer header** nhưng được ràng buộc ở lớp TLS client certificate.

**“AS dùng mTLS client authentication là RS tự động kiểm tra certificate-bound token.”** Sai. Cần cấp binding metadata và enforce tại RS.

**“Một header `X-Client-Cert` đã chứng minh mTLS.”** Sai nếu header có thể bị client tự đặt; chỉ tin thông tin từ terminator/proxy được xác thực.

**“DPoP/người giữ khóa có quyền trên mọi tenant.”** Sai. Sender binding không thay audience, scope, tenant/object authorization.

**“DPoP bảo vệ tuyệt đối khỏi XSS.”** Sai. Malware/XSS có thể lạm dụng client runtime hoặc chức năng ký tùy môi trường, dù private key không export được.

**“DPoP proof `jti` không cần cache vì JWT có `iat`.”** Sai. Một proof trong cửa sổ `iat` hợp lệ vẫn có thể bị replay; cần kiểm soát `jti` theo profile.

**“Rotate DPoP key/cert tự cập nhật binding cho token cũ.”** Sai. Token cũ vẫn bind với key/cert đã phát hành; phải cấp token mới hoặc có cơ chế rebind được AS cho phép.

**“Token đã revoke mà proof đúng thì RS có thể cho qua.”** Sai. `active:false` luôn khiến token bị từ chối.

**“Introspection cache active nghĩa có thể bỏ DPoP proof trong 15 giây.”** Sai. Cache metadata token không thay kiểm tra proof mới trên mỗi request.

## 23. Checklist thiết kế token binding

1. **Chọn đúng threat model:** muốn giảm replay token bị sao chép, không coi PoP là bảo vệ toàn diện khỏi compromised client.
2. **Phân biệt bearer, opaque, sender-constrained và legacy HTTP Token Binding** trong tài liệu kiến trúc.
3. **Chọn cơ chế cụ thể** theo client và hạ tầng: DPoP RFC 9449 hoặc mTLS RFC 8705 khi được hỗ trợ.
4. **Định nghĩa AS issuance policy:** grant/client/resource/scope, bằng chứng sở hữu khóa, token type và binding metadata.
5. **Bảo vệ private key/chứng thư** bằng keystore/KMS/HSM phù hợp; không log hoặc xuất private material.
6. **Lưu `cnf`/binding đáng tin** trong token store của opaque token và công bố cho RS qua kênh introspection có phân quyền.
7. **RS xác minh `active`, đúng issuer/AS và audience**, không coi proof thay xác minh token.
8. **DPoP RS kiểm tra** chữ ký/JWK, `typ`/`alg`, `jkt`, `htm`, `htu`, `iat`, `jti`, `ath` và nonce khi có.
9. **DPoP replay store nguyên tử** và có consistency phù hợp nhiều instance/region; không bypass khi outage.
10. **mTLS RS kiểm tra chứng thư hiện tại**, chain/trust policy và `cnf["x5t#S256"]`.
11. **Bảo vệ ranh giới proxy/gateway**: không tin forwarded certificate/identity header từ Internet, chặn bypass.
12. **Không downgrade DPoP/mTLS token** thành bearer thuần khi thiếu proof hoặc cert.
13. **Scope và object-level authorization** vẫn được thực thi trên từng endpoint/tenant.
14. **Cache introspection đúng TTL**, không vượt `exp`/revocation policy; proof validation là bước riêng từng request.
15. **Lỗi AS không thành quyền mặc định**; fail closed khi token chưa có kết quả xác minh đáng tin.
16. **Token binding và RT rotation** được cấu hình riêng; xử lý RT family replay/concurrent refresh bằng CAS.
17. **Key/cert rotation phải đi cùng token binding mới**, không dùng token cũ với khóa khác.
18. **Thu hồi nhanh khi compromise**, đánh giá cả AT/RT/grant/key thay vì chỉ đổi cert/secret.
19. **Kiểm thử multi-issuer, multi-region, proxy rewrite và replay**, không chỉ một HTTP request thành công.
20. **Quan sát audit an toàn**: fingerprint, correlation ID và mã lỗi, không phát tán token/proof/secret.
21. **Migration có thời hạn** nếu từ Bearer sang DPoP/mTLS, không duy trì fallback vô hạn.
22. **Ghi rõ định nghĩa “binding” trong hợp đồng** để tránh nhầm HTTP Token Binding lịch sử với sender constraint hiện đại.

## 24. Kết luận

**Token binding** theo nghĩa rộng trong OAuth 2.0 là **ràng buộc quyền sử dụng access token với khả năng chứng minh sở hữu một khóa/chứng thư của bên gửi request**. Nó giúp giảm nguy cơ **replay khi chỉ chuỗi access token bị lộ**, nhưng không thay thế kiểm tra **trạng thái, audience, scope, expiration, tenant và quyền đối tượng**.

Với **opaque access token**, Authorization Server có thể lưu binding trong token store và công bố metadata `cnf` qua **RFC 7662 introspection**. Resource Server phải xác minh sender proof/cert **trên request hiện tại**: **DPoP** dùng signed proof JWT và `cnf.jkt`; **mTLS certificate-bound token** dùng client certificate cùng `cnf["x5t#S256"]`. Các cơ chế này độc lập với việc token opaque hay JWT, và độc lập với khóa HMAC dùng tra cứu token.

Một thiết kế có thể vận hành an toàn khi xử lý đúng **bảo vệ khóa, replay detection, trusted proxy, multi-region, key rotation, cache, thu hồi và fail-closed**. Quan trọng nhất: **token bị lộ không còn đủ để truy cập API nếu attacker không có bằng chứng sender phù hợp**, nhưng token có proof đúng vẫn chỉ được phép thực hiện những gì AS và chính sách Resource Server đã cấp.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7009 (Token Revocation); **RFC 7662 (OAuth 2.0 Token Introspection)**; RFC 7638 (JSON Web Key Thumbprint); RFC 7800 (Proof-of-Possession Key Semantics for JWTs); RFC 8471 (The Token Binding Protocol Version 1.0); RFC 8472 (Token Binding over HTTP); RFC 8473 (Token Binding for OAuth 2.0); RFC 8693 (OAuth 2.0 Token Exchange); **RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens)**; RFC 8707 (Resource Indicators); **RFC 9449 (Demonstrating Proof-of-Possession — DPoP)**; RFC 9700 (OAuth 2.0 Security Best Current Practice).
