# Kiểm thử token binding: xác minh mTLS và DPoP với opaque access token

Trong chương **Token binding** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học **Kiểm thử binding** hướng dẫn cách xây dựng một chiến lược kiểm thử có thể chứng minh rằng **access token được ràng buộc với một chủ thể nắm giữ khóa/chứng chỉ cụ thể**, thay vì chỉ kiểm tra chuỗi token có hợp lệ hay không.

Ngữ cảnh module là **opaque access token trong OAuth 2.0**: Authorization Server (AS) quản lý việc cấp quyền, scope, audience, expiry và revocation; Resource Server (RS) thường gọi **RFC 7662 Token Introspection** để biết token còn hoạt động và nhận metadata cần thiết. Nếu hệ thống dùng **sender-constrained access token**, RS phải kiểm tra thêm **bằng chứng sở hữu khóa** tại thời điểm request sử dụng token.

Bài học tập trung vào hai cơ chế hiện đại:

- **mTLS certificate-bound access token**, theo **RFC 8705**, thường xác minh `cnf["x5t#S256"]` với chứng chỉ X.509 của TLS client đã được xác thực.
- **DPoP-bound access token**, theo **RFC 9449**, thường xác minh `cnf.jkt` với khóa của DPoP proof JWT và kiểm tra chữ ký, method, URI, thời gian, `jti`, `ath` và nonce nếu được yêu cầu.

Đây là **kiểm thử token binding theo nghĩa ràng buộc người trình bày token với bằng chứng mật mã**, không phải hướng dẫn triển khai một cơ chế Token Binding cũ ở tầng TLS. Mỗi hệ thống phải ghi rõ profile và hợp đồng AS–RS đang sử dụng.

**Mục tiêu sau bài học:**

1. Phân biệt **token validation**, **binding validation**, **replay detection**, **scope/audience authorization** và **idempotency**.
2. Định nghĩa dữ liệu kiểm thử và các bất biến chống hạ cấp từ sender-constrained sang bearer.
3. Kiểm thử cả cấp phát token tại AS và sử dụng token tại RS, không chỉ mock hàm so sánh fingerprint.
4. Tạo test mTLS đúng/sai chứng chỉ, test DPoP proof hợp lệ, sai chữ ký, sai `htu/htm/ath` và lặp `jti`.
5. Kiểm thử gateway, service mesh, nhiều RS replicas, clock skew và race condition.
6. Đảm bảo cache introspection, expiry, thu hồi và lỗi AS không bỏ qua kiểm tra binding.
7. Biết quan sát lỗi binding mà không làm lộ access token, private key hoặc DPoP proof.

## 1. Binding bảo vệ điều gì?

**Bearer token** theo **RFC 6750** là credential mà bên nắm giữ giá trị có thể trình bày để xin quyền truy cập, trong các giới hạn issuer, audience, scope, thời hạn và chính sách RS. Với bearer thuần túy, việc **sao chép chuỗi token** có thể đủ để thử sử dụng token tại API.

**Sender-constrained token** bổ sung một điều kiện: **có chuỗi token chưa đủ**. Bên gọi phải chứng minh sở hữu khóa riêng hoặc chứng chỉ mà AS đã ràng buộc với token.

### Hai tình huống đối lập

```text
Tình huống A — Bearer thuần túy
  Client hợp lệ giữ token T
  Attacker sao chép T
  Attacker gửi "Authorization: Bearer T"
  -> Nếu T còn active và đủ quyền, attacker có thể thử dùng T

Tình huống B — Sender-constrained token
  Client giữ token T và private key K1
  AS lưu binding T -> public key/certificate C1
  Attacker chỉ sao chép T, không có K1
  Attacker gửi T với proof thiếu hoặc không đúng K1
  -> RS phải từ chối, dù AS báo active=true
```

**Điều được kiểm thử không chỉ là “token này có `active=true`”, mà là “request đang sử dụng token có proof thực sự khớp với ràng buộc đã được AS xác nhận không?”.**

### Binding không thay thế phân quyền

Giả sử một token mTLS-bound có:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "cnf": {
    "x5t#S256": "THUMBPRINT_CERT_A"
  }
}
```

Client có chứng chỉ A phù hợp vẫn **không tự được phép đọc mọi đơn hàng**. RS còn phải kiểm tra:

- Token do AS đáng tin phát hành theo hợp đồng issuer.
- Audience dành cho Orders API.
- Scope đáp ứng route.
- Token chưa hết hạn/bị thu hồi.
- User/service principal có quyền trên tenant và order cụ thể.
- Ngữ cảnh TLS và certificate binding thực sự hợp lệ.

**Binding kiểm soát ai có thể trình bày token; authorization kiểm soát người đó được làm gì.**

## 2. Những thuật ngữ cần phân biệt khi viết test

| Khái niệm | Kiểm tra điều gì? | Dấu hiệu thất bại |
| --- | --- | --- |
| **Token active validation** | Token có được AS xem còn hoạt động? | `active=false`, token hết hạn/thu hồi |
| **Audience validation** | Token dành cho API đang nhận request? | `aud=orders-api` gửi tới Billing |
| **Scope validation** | Quyền đã cấp đủ cho method/route? | Chỉ có `read` nhưng gọi `write` |
| **mTLS client authentication ở AS** | OAuth client có certificate được đăng ký và chứng minh khóa riêng khi xin token? | Cert không thuộc `client_id` |
| **mTLS token binding ở RS** | Certificate ở kết nối dùng token có khớp thumbprint do AS xác nhận? | Token của cert A được gửi qua cert B |
| **DPoP token binding ở RS** | DPoP proof có hợp lệ và public key khớp `cnf.jkt`? | Proof ký bằng khóa B nhưng token bind khóa A |
| **DPoP replay detection** | Proof JWT có bị sử dụng lại trong cửa sổ chấp nhận? | Cùng `jti` / proof được nhận lần thứ hai |
| **Rate limiting** | Caller có vượt ngân sách tần suất? | HTTP 429 theo policy |
| **Idempotency** | Một tác vụ nghiệp vụ đã được thực hiện chưa? | Hai lần thanh toán vì retry |

Đừng viết một test tên “replay protection” mà chỉ kiểm tra tốc độ request. Một attacker có thể gửi token đánh cắp **chậm hơn quota**. Ngược lại, một DPoP proof có `jti` mới và hợp lệ có thể được dùng để gửi **hai thao tác nghiệp vụ khác nhau**; idempotency vẫn là trách nhiệm riêng.

## 3. Xác định hợp đồng AS–RS trước khi kiểm thử

Một bộ test token binding phải bắt đầu bằng **hợp đồng chính xác**, không đoán từ tên token hoặc thư viện HTTP.

| Quyết định | Ví dụ hợp đồng minh họa | Cần kiểm thử |
| --- | --- | --- |
| Issuer được tin | `https://auth.example.test` | Metadata khác issuer bị từ chối |
| Opaque token validation | RFC 7662 introspection | Không tự giải mã opaque token |
| Binding profile của Orders API | Chỉ chấp nhận mTLS-bound token | Không hạ cấp token thiếu `cnf` |
| Binding profile của Reports API | Chỉ chấp nhận DPoP-bound token | Token `Bearer` thường không lọt |
| Binding metadata mTLS | `cnf["x5t#S256"]` | Khớp certificate DER của TLS client |
| Binding metadata DPoP | `cnf.jkt` | Khớp JWK thumbprint của proof key |
| Audience | `orders-api` hoặc `reports-api` | Không dùng token chéo API |
| Scope | `orders:read`, `reports:read` | Không vượt quyền |
| Expiry | Theo AS, có `exp` theo hợp đồng | Cache không vượt deadline |
| Revocation | Theo RFC 7009 và state AS | Không nhận token đã revoke sau khi hội tụ |
| DPoP proof age | Cửa sổ thời gian được cấu hình | Từ chối proof quá cũ/tương lai |
| DPoP replay store | Phạm vi theo khóa, caller, route và profile | Không chấp nhận lại `jti` theo policy |
| Gateway trust | Chỉ tin peer cert do TLS terminator xác minh | Không tin header giả mạo |
| Incident behavior | Fail closed nếu không thể kiểm chứng | Không biến AS timeout thành allow |

Nếu một RS chấp nhận **cả token không binding và token có binding** theo những route khác nhau, cần mô tả rõ **policy của từng route/client/token profile**. Không viết logic kiểu “`cnf` tồn tại thì kiểm, thiếu thì bỏ qua” cho endpoint được bảo vệ bắt buộc.

### Bảng quyết định binding trước khi làm business

| Chính sách route | Loại token/proof trình bày | Kết quả mong đợi |
| --- | --- | --- |
| Bắt buộc mTLS-bound | `cnf.x5t#S256` và cert A đúng | Qua lớp binding |
| Bắt buộc mTLS-bound | Chỉ chuỗi bearer token | Từ chối |
| Bắt buộc mTLS-bound | Token có cert A nhưng kết nối dùng cert B | Từ chối |
| Bắt buộc DPoP-bound | `cnf.jkt` và DPoP proof hợp lệ của khóa A | Qua lớp binding |
| Bắt buộc DPoP-bound | `Authorization: Bearer` không DPoP | Từ chối |
| Bắt buộc DPoP-bound | Token khóa A + proof khóa B | Từ chối |
| Cho phép Bearer thuần theo route riêng | Bearer token hợp lệ, policy cho phép | Tiếp tục xác minh quyền |
| Không có kết luận binding đáng tin | Metadata thiếu/sai, AS outage, proof lỗi | Không cấp quyền |

“Qua lớp binding” **không phải** “cho phép API request”; vẫn còn issuer, audience, scope, expiry, object/tenant authorization và các điều kiện khác.

## 4. Dữ liệu kiểm thử: tách token, khóa và chứng chỉ

Một bộ test tích hợp nên có **issuer thử nghiệm riêng**, Authorization Server thử nghiệm hoặc sandbox, Resource Server thử nghiệm, TLS certificate và khóa DPoP dành riêng.

### 4.1. Bộ fixture tối thiểu

| Tên | Nội dung | Mục đích |
| --- | --- | --- |
| `AS_test` | Issuer và introspection test endpoint | Cấp metadata có thẩm quyền |
| `C_A` | TLS client certificate A và private key A | Client hợp lệ cho mTLS |
| `C_B` | TLS client certificate B và private key B | Sai certificate binding |
| `C_A2` | Cert được cấp lại cho cùng client, khác DER | Test rotation/thumbprint đổi |
| `K_A` | DPoP private/public key pair A | Client hợp lệ cho DPoP |
| `K_B` | DPoP private/public key pair B | Sai `cnf.jkt` |
| `T_m` | Opaque token bound với `C_A` | Test mTLS |
| `T_d` | Opaque token bound với `K_A` | Test DPoP |
| `T_unbound` | Opaque Bearer token không ràng buộc | Test chống downgrade |
| `T_expired` | Token đã hết hạn | Test `exp`/`active` |
| `T_revoked` | Token đã thu hồi | Test revocation |
| `T_other_aud` | Token cấp cho API khác | Test cross-resource substitution |

Tất cả token trong fixture là **synthetic/test-only**, không phải credential production. Không đặt private key test ngoài kho kiểm thử đã quản lý; không ghi log nguyên proof, raw access token hoặc secret.

### 4.2. Giá trị metadata minh họa

**mTLS-bound opaque token:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERT_A"
  }
}
```

**DPoP-bound opaque token:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "reporting-worker-test",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900,
  "cnf": {
    "jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT_K_A"
  }
}
```

Các chuỗi fingerprint là **placeholder**, không phải kết quả mật mã thật. Test integration phải **tính fingerprint thực** từ certificate/JWK được tạo trong fixture và lưu ở AS test data.

### 4.3. Hai nhóm test cần tách

- **Unit tests:** dùng metadata đã xác minh giả lập để kiểm tra đúng/sai, expiry, audience, scope và các quyết định; nhanh, dễ tạo edge cases.
- **Integration/E2E tests:** TLS handshake thật, certificate thật, DPoP proof có chữ ký thật, kết nối proxy và AS introspection thật trong môi trường cô lập; cần để chứng minh không có cách giả mạo proof qua mock.

**Chỉ mock `tlsVerified=true` rồi khẳng định “mTLS đã an toàn” là chưa đủ.** Mock chỉ kiểm tra business logic; phải có test khẳng định TLS termination/transport thực sự cung cấp bằng chứng đáng tin.

## 5. Kiểm thử vòng đời token có binding

Binding không chỉ là một middleware ở RS. Thường có hai giai đoạn cần kiểm tra:

1. **Lúc cấp token:** AS xác thực client/grant, nhận hoặc xác minh khóa/chứng chỉ gắn với client theo profile, phát hành opaque token **kèm binding metadata** đáng tin cậy.
2. **Lúc sử dụng token:** RS nhận access token và sender proof qua request, lấy metadata từ AS bằng introspection (hoặc cache còn hạn), sau đó đối chiếu proof với binding đã cấp.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant TS as Token State Store
    participant RS as Resource Server

    C->>AS: Token request + bằng chứng mTLS/DPoP theo profile
    AS->>AS: Xác thực client/grant/scope/audience
    AS->>TS: Lưu opaque token + cnf + exp + scope + aud
    TS-->>AS: Commit
    AS-->>C: Access token + token_type theo profile
    C->>RS: API request + access token + proof/cert
    RS->>AS: Introspect token (RS xác thực riêng)
    AS->>TS: Đánh giá active/expiry/revoke
    TS-->>AS: Token metadata
    AS-->>RS: active, cnf, aud, scope, exp...
    RS->>RS: Kiểm tra binding, policy và request
    RS-->>C: Cho phép hoặc từ chối
```

### 5.1. Bất biến cấp phát

- Nếu cấu hình yêu cầu mTLS/DPoP-bound token, AS **không được** vô tình phát hành token không có binding metadata.
- AS phải ràng buộc đúng certificate/key theo grant và profile, không lấy `cnf` do client tự ghi vào request mà bỏ kiểm tra.
- `cnf` phải gắn với **token cụ thể** hoặc một đối tượng trạng thái có hiệu lực tương đương được AS kiểm soát.
- Token mới có issuer, scope, audience và expiry không bị đổi ngoài policy khi thêm binding.
- Khi trả token thành công, introspection phải nhìn thấy binding metadata theo consistency contract.

### 5.2. Bất biến khi token được dùng

- Nếu token bound với khóa/chứng chỉ A, proof từ B không được chấp nhận.
- Nếu endpoint bắt buộc binding, thiếu `cnf` không được chuyển thành Bearer thuần.
- Nếu token đã expired/revoked, proof đúng cũng **không** làm token active trở lại.
- Nếu proof đúng nhưng scope/audience/tenant sai, RS vẫn từ chối.
- Không cache một quyết định “đã bind đúng” và áp dụng cho những request sau mà **không kiểm tra proof của request hiện tại**.
- Gateway không được cho client đưa một header giả để thay thế bằng chứng TLS/DPoP đã xác minh.

## 6. mTLS-bound token: cái gì phải được so khớp?

**RFC 8705** quy định cơ chế **certificate-bound access token** dựa trên chứng chỉ X.509. Với opaque token, AS có thể trả confirmation metadata trong introspection:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERT_A"
  }
}
```

`x5t#S256` là **SHA-256 digest của DER encoding của X.509 leaf certificate**, biểu diễn bằng **Base64url không padding**.

RS phải so với **chứng chỉ TLS client thật sự được xác minh trên kết nối request tới RS** (hoặc thông tin verified certificate từ proxy tin cậy theo hợp đồng).

### 6.1. Các trường hợp pass/fail cơ bản

| Thử nghiệm | Kết quả |
| --- | --- |
| Token `T_m` bound A, request qua mTLS certificate A | **Qua binding** nếu TLS và metadata đều hợp lệ |
| Token `T_m` bound A, request không có client certificate | **Từ chối** |
| Token `T_m` bound A, request dùng certificate B | **Từ chối** |
| Token `T_m` bound A, request gửi PEM A trong HTTP header nhưng TLS peer là B | **Từ chối** |
| Token `T_m` bound A, request gửi private key string trong JSON body | **Từ chối**; không coi body là TLS proof |
| Token `T_m` bound A, certificate A đã hết hiệu lực theo TLS policy | **Từ chối** theo trust policy |
| Token `T_m` bound A, AS trả `active=false` | **Từ chối** dù certificate A đúng |
| Token `T_m` bound A, introspection thiếu `cnf.x5t#S256` | **Từ chối** nếu endpoint bắt buộc binding |
| Token `T_unbound` gửi qua TLS client A | **Từ chối** nếu endpoint bắt buộc certificate-bound token |
| Token bound A nhưng `aud` thuộc API khác | **Từ chối** dù binding khớp |

### 6.2. mTLS client authentication tại AS khác binding tại RS

Một OAuth client có thể dùng `tls_client_auth` hoặc `self_signed_tls_client_auth` để **xác thực với AS khi xin token**. Nhưng điều đó **không tự động chứng minh** access token được cấp là certificate-bound.

Vì vậy, cần hai test độc lập:

- **AS client-auth test:** certificate tương ứng đúng OAuth client registration, private key được chứng minh qua TLS, grant được phép.
- **RS binding test:** access token có binding metadata đúng và request tới RS có verified TLS peer certificate khớp.

Một AS có thể xác thực client bằng mTLS nhưng cấp token không binding theo policy. RS có route yêu cầu binding **không được mặc định chấp nhận** token như vậy.

### 6.3. Certificate rotation: cùng client ID chưa đủ

Giả sử client được cấp cert A2 khi cert A sắp hết hạn. Dù A và A2 mang cùng SAN hoặc cùng tên client:

```text
T1 được bound với thumbprint(cert A)
T2 được bound với thumbprint(cert A2)

Request dùng T1 qua cert A2  -> binding mismatch
Request dùng T2 qua cert A2  -> có thể hợp lệ
```

**Fingerprint tính trên DER của certificate cụ thể**, không chỉ public key, CN, SAN hay OAuth `client_id`. Một chứng chỉ cấp lại thường có fingerprint mới; token cũ không tự đổi binding.

### 6.4. Tính fingerprint chính xác

Ví dụ Node.js:

```typescript
import { createHash, X509Certificate } from "node:crypto";

export function x5tS256FromPem(pem: string): string {
  const cert = new X509Certificate(pem);
  return createHash("sha256")
    .update(cert.raw) // DER bytes của certificate
    .digest("base64url");
}
```

**Hàm này chỉ tính thumbprint**, không kiểm tra certificate chain, thời hạn, revocation policy hoặc TLS proof. Trong test integration phải lấy certificate từ **kết nối TLS được xác minh**, không dùng PEM do attacker tự nhập làm peer certificate.

## 7. Test biên TLS và reverse proxy/service mesh

Trong sản phẩm thực tế, TLS có thể kết thúc tại **ingress, API Gateway hoặc service mesh proxy**. Backend RS có thể không trực tiếp thấy TLS client certificate.

```mermaid
flowchart LR
    C["Client có cert A"] -->|"mTLS"| GW["Trusted TLS Gateway"]
    GW -->|"Kết nối nội bộ bảo vệ + verified identity"| RS["Orders API"]
    RS --> AS["AS Introspection"]
    C2["Attacker / client khác"] -.->|"Header chứng chỉ giả"| RS
```

### 7.1. Test bắt buộc cho gateway

1. Gateway phải xác thực client certificate theo trust anchors và policy phù hợp.
2. Gateway phải **loại bỏ/ghi đè** mọi `X-Client-Cert` / `X-Verified-Client` hoặc header tương đương đến từ Internet client.
3. Backend chỉ nhận verified peer certificate assertions từ **gateway đã được xác thực và được phép**.
4. Đường network trực tiếp tới backend phải bị chặn hoặc yêu cầu danh tính tin cậy riêng.
5. Metadata certificate truyền gateway → RS phải có integrity, tránh giả mạo và không mơ hồ giữa các connection.
6. Test phải chứng minh **TLS client chứng minh sở hữu private key tại gateway**, không chỉ gửi một PEM string qua HTTP.
7. Gateway/RS phải xử lý certificate chain sai, cert hết hạn và cert của client khác.

### 7.2. Các test bypass cụ thể

| Attack | Kỳ vọng |
| --- | --- |
| Gọi trực tiếp backend với `X-Client-Cert: A` | Từ chối do caller không phải trusted gateway |
| Gửi `X-Client-Cert: A` tới gateway, nhưng TLS cert B | Gateway xóa/ghi đè header; RS thấy B hoặc từ chối |
| Gateway đã verify cert A nhưng backend kết nối từ host lạ | RS từ chối nguồn không được phép |
| TLS termination không xác thực cert nhưng vẫn chuyển PEM A | RS không coi đây là verified certificate |
| Hai request trên hai TLS sessions A và B dùng cùng token bound A | Request qua A có thể pass, request qua B phải fail |
| Cert A revoked/expired theo TLS trust policy | Không tiếp tục nhận certificate chỉ vì token còn hạn |

**Test unit với header giả lập không thể thay thế test network thực.** Nên có ít nhất một integration suite cấu hình ingress/proxy giống production và thực hiện một request **từ bên ngoài trust boundary**.

## 8. DPoP-bound token: các thành phần phải kiểm thử

**RFC 9449 — Demonstrating Proof of Possession (DPoP)** ràng buộc access token với một **asymmetric public key**. Client tạo **DPoP proof JWT** đã ký bằng private key tương ứng cho mỗi request.

Ví dụ request tới Resource Server:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
```

Opaque access token vẫn có thể được dùng với DPoP: token string **không bắt buộc là JWT**. RS lấy binding metadata từ AS, chẳng hạn `cnf.jkt` trong introspection response theo profile DPoP.

### 8.1. Những thành phần của proof

Một DPoP proof gồm JWT header và claims. Ví dụ đã **lược bỏ giá trị ký thực**:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "PUBLIC_X_BASE64URL",
    "y": "PUBLIC_Y_BASE64URL"
  }
}
```

```json
{
  "jti": "unique-proof-id-for-this-request",
  "htm": "GET",
  "htu": "https://reports.example.test/v1/reports/inventory",
  "iat": 1893456030,
  "ath": "BASE64URL_SHA256_OF_ACCESS_TOKEN"
}
```

Hai đoạn JSON trên chỉ biểu diễn **header/payload** để giảng giải, **không phải proof JWT hợp lệ có thể gửi trực tiếp**. Trong tích hợp, client phải tạo JWT được ký hợp lệ bằng private key của JWK.

### 8.2. Những kiểm tra RS phải thực hiện

- `typ` hợp lệ cho DPoP proof.
- `alg` là thuật toán bất đối xứng được cho phép và không bị chọn từ đầu vào thiếu tin cậy; từ chối `none` và thuật toán không được phép.
- `jwk` trong header là **public key**, không được chứa private key material.
- Chữ ký proof hợp lệ với public key đó.
- **RFC 7638 JWK thumbprint** của public key khớp `cnf.jkt` do AS xác nhận.
- `htm` trùng HTTP method thực của request.
- `htu` ràng buộc với HTTP URI mục tiêu thực theo quy tắc chuẩn, loại phần query/fragment trong phép so quy định.
- `iat` nằm trong cửa sổ thời gian proof cho phép; không tin proof quá cũ/tương lai ngoài tolerance.
- `jti` chưa được dùng trong miền/cửa sổ replay prevention theo policy.
- `ath` khớp hash của **chính access token đang được trình bày**, khi proof dùng tại resource endpoint.
- `nonce` khớp nonce server yêu cầu nếu chính sách bật nonce.
- Cơ chế HTTP authorization và token type dùng đúng profile DPoP, không âm thầm chấp nhận dưới dạng bearer thuần.

### 8.3. Không nhầm DPoP proof ở token endpoint và RS

Ở **token endpoint**, DPoP proof phục vụ ràng buộc yêu cầu cấp token với khóa, với `htu` và `htm` trỏ tới token endpoint/request tương ứng. Ở **Resource Server**, DPoP proof ràng buộc với request API và thông thường phải có `ath` gắn access token.

Một proof tạo cho:

```text
POST https://auth.example.test/oauth2/token
```

không phải proof hợp lệ cho:

```text
GET https://reports.example.test/v1/reports/inventory
```

Dù dùng cùng key, `htm`/`htu` khác. **Không copy DPoP proof từ lần lấy token để dùng lại ở API**.

## 9. Ma trận kiểm thử DPoP proof

| Điều kiện proof/token | Kết quả mong đợi |
| --- | --- |
| Chữ ký đúng khóa A; `cnf.jkt=A`; claims và nonce đúng | Qua lớp DPoP binding |
| Token `cnf.jkt=A`; proof được ký bằng B | Từ chối |
| Chữ ký bị sửa một byte | Từ chối |
| JWT `alg=none` | Từ chối |
| Thuật toán không nằm trong allowlist | Từ chối |
| Header chứa private JWK material | Từ chối |
| `typ` sai hoặc thiếu theo profile | Từ chối |
| Proof thiếu `jti` | Từ chối |
| `jti` đã được chấp nhận trước đó | Từ chối replay |
| Hai proof cùng `jti` đến hai RS replicas cùng lúc | Chỉ xử lý một theo replay policy; kiểm thử atomicity |
| Proof có `htm=POST` nhưng request là GET | Từ chối |
| Proof có `htu` là token endpoint thay vì API | Từ chối |
| Proof có `htu` khác path mục tiêu | Từ chối |
| Proof có `htu` chứa host do client giả mạo | Từ chối nếu không trùng trusted effective URI |
| Proof đúng nhưng `ath` của token khác | Từ chối |
| Proof thiếu `ath` ở protected resource request | Từ chối |
| Proof `iat` quá cũ | Từ chối |
| Proof `iat` quá xa trong tương lai | Từ chối |
| AS/RS yêu cầu nonce nhưng proof không có | Từ chối, có thể challenge nonce |
| Nonce không đúng hoặc đã hết hạn theo policy | Từ chối |
| Token `active=false` với proof hoàn hảo | Từ chối |
| Token `exp` quá hạn với proof hoàn hảo | Từ chối |
| Token sai audience/scope với proof hợp lệ | Từ chối |
| Token DPoP-bound trình bày chỉ bằng `Authorization: Bearer` | Từ chối |
| Token không `cnf.jkt` trên endpoint bắt buộc DPoP | Từ chối |
| Token key A nhưng client rotate sang key B | Token cũ không tự bind sang B |
| Cùng token A nhưng mỗi request có proof mới với `jti` khác | Có thể qua binding nếu các điều kiện khác hợp lệ |
| Hai thao tác POST có proof mới khác nhau nhưng cùng nghiệp vụ | DPoP không thay idempotency; API cần bảo vệ riêng |

“Qua lớp DPoP binding” vẫn chưa chứng minh principal có quyền với object/tenant.

## 10. JWK thumbprint (`jkt`): test phải dùng public key thật

`cnf.jkt` biểu diễn **JWK thumbprint theo RFC 7638** của public key ràng buộc với access token. Nó không phải SHA-256 của toàn bộ JWT, không phải hash của raw token và không phải một trường tự chọn bất kỳ.

### 10.1. Quy tắc khái niệm

```text
DPoP public JWK (chỉ các thành phần public cần thiết)
    -> chuẩn hóa theo quy tắc RFC 7638
    -> canonical JSON của những member bắt buộc, thứ tự quy định
    -> UTF-8
    -> SHA-256
    -> Base64url không padding
    = jkt
```

Ví dụ các member bắt buộc phụ thuộc `kty`:

- EC: `crv`, `kty`, `x`, `y`.
- RSA: `e`, `kty`, `n`.
- OKP: `crv`, `kty`, `x`.

**Không hash `JSON.stringify(jwk)` tùy ý**: thứ tự key, các field không thuộc thumbprint, whitespace và biểu diễn của JWK có thể làm ra giá trị sai. Dùng thư viện hỗ trợ RFC 7638 và vector kiểm thử chuẩn.

### 10.2. Test chống khóa giả

1. Cấp `T_d` bound với public key `K_A`.
2. Sinh DPoP proof bằng private key `K_B`.
3. Đảm bảo chữ ký proof **hợp lệ với chính `K_B`** (để không nhầm lỗi chữ ký với lỗi binding).
4. RS tính `jkt(B)` và đối chiếu `cnf.jkt(A)`.
5. RS phải từ chối **do key mismatch**.

Sau đó thử **proof sửa chữ ký** của `K_A` và xác nhận RS từ chối do signature verification. Hai test có nguyên nhân khác nhau và đều cần thiết.

## 11. `ath`: phải khớp đúng raw access token đang dùng

Trong DPoP proof gửi tới Resource Server, `ath` ràng buộc proof với **access token string** được trình bày.

Công thức khái niệm:

```text
ath = BASE64URL_NO_PADDING(
    SHA256(ASCII(access_token_value))
)
```

Cần phân biệt:

- `ath` dùng **chuỗi access token**, không phải `client_id` hoặc `sub`.
- `ath` không phải `jkt` của public JWK.
- `ath` không phải hash của Authorization header bao gồm tiền tố `DPoP `.
- `ath` không phải HMAC lookup ID nội bộ của AS.

### Test thay token nhưng giữ proof

```text
Token T1 bound K_A
Token T2 bound K_A

Proof P1:
    signed by K_A
    ath = SHA256(T1)
    htu/htm/iat/jti hợp lệ cho request

Gửi T1 + P1  -> có thể pass
Gửi T2 + P1  -> phải fail vì ath không khớp
```

Ngay cả nếu cả hai token bound **cùng một khóa**, proof của T1 không được tự hợp lệ cho T2. Trong test thứ hai, cần dùng **fresh `jti`** để tách lỗi `ath` khỏi lỗi proof replay đã được nhận trước đó; hoặc kiểm thử với verifier thuần chưa ghi replay cache.

### Mã Node.js minh họa `ath`

```typescript
import { createHash } from "node:crypto";

function computeAth(rawAccessToken: string): string {
  // RFC 9449 dùng ASCII encoding của token value.
  // OAuth bearer access token thông thường có cú pháp ASCII.
  return createHash("sha256")
    .update(rawAccessToken, "ascii")
    .digest("base64url");
}
```

Hàm **chỉ tính hash**; nó không xác minh DPoP JWT, không kiểm tra chữ ký, `jti`, nonce, issuer hoặc quyền trên tài nguyên. Trong production cần validate encoding/token syntax theo profile, không chuẩn hóa hoặc thay đổi token trước khi hash.

## 12. Method và URI binding: test host, path, proxy

`htm` và `htu` ràng buộc DPoP proof với HTTP request tương ứng.

Ví dụ:

```text
Method: GET
Effective target URI:
    https://orders.example.test/v1/orders/123?include=items

DPoP htm:
    GET

DPoP htu:
    https://orders.example.test/v1/orders/123
```

Theo RFC 9449, query và fragment **không** nằm trong `htu`. Không được suy rằng chỉ vì proof bỏ query thì business handler được bỏ qua authorization hoặc validation của query parameters.

### 12.1. Nhóm test URI

| Request thực | DPoP `htu` | Kỳ vọng |
| --- | --- | --- |
| `GET https://orders.example.test/v1/orders/123` | Cùng URI không query | Pass về htu |
| `GET https://orders.example.test/v1/orders/123?x=1` | URI không query theo chuẩn | Pass về htu nếu phần còn lại đúng |
| `GET /v1/orders/123` | URI của Reports API | Fail |
| `GET /v1/orders/123` | `https://orders.example.test/v1/orders/12` | Fail |
| `POST /v1/orders/123` | `htm=GET` | Fail |
| `GET /v1/orders/123` | URI dùng `http://` thay vì `https://` | Fail theo quy tắc chuẩn hóa và policy |
| `GET /v1/orders/123` | URI hostname lookalike | Fail |
| `GET /v1/orders/123` | URI có fragment/khác chuẩn | Không được chấp nhận do parser/contract không hợp lệ |

Không thực hiện so khớp `startsWith("https://orders.example.test")`; attacker có thể dựng hostname gần giống hoặc path prefix giả.

### 12.2. Reverse proxy thay đổi Host/Scheme

Khi TLS kết thúc ở gateway và proxy viết lại Host/path, backend cần một cách **tin cậy** xác định URI mà client thực sự gọi. Nếu backend lấy `Host` hoặc `X-Forwarded-Proto` tùy ý từ caller, attacker có thể tác động phép so `htu`.

Test:

- Gateway xóa/chuẩn hóa forwarded headers do client tự cung cấp.
- Backend chỉ tin thông tin forwarding từ ingress đã xác thực.
- `htu` được so với **public URI** theo hợp đồng và RFC, không so với hostname nội bộ `orders-pod-17`.
- Không cho chọn accepted host từ parameter tự khai trong request.
- Có test gateway rewrite path, trailing slash, default ports và percent-encoding theo quy tắc URI normalization được triển khai.

**Không tự xây một thuật toán “normalize mọi URI cho giống nhau”**; cần tuân theo quy tắc của RFC 9449 và hợp đồng routing rõ ràng.

## 13. Replay cache `jti`: kiểm thử lặp trong một và nhiều instance

DPoP proof có `jti` để hỗ trợ phát hiện sử dụng lại. Một `jti` chưa từng xuất hiện phải được ghi nhận với **thời gian sống phù hợp cửa sổ chấp nhận proof**, kèm khóa/ngữ cảnh theo chính sách.

### 13.1. Một request, hai lần trình bày cùng proof

```text
Request 1:
    access token T_d
    proof P_A: jti=abc, iat=t, signed by K_A
    -> nếu valid, RS đánh dấu proof đã dùng

Request 2:
    access token T_d
    proof P_A Y HỆT
    -> RS phải từ chối replay theo policy
```

Điểm cần kiểm tra: RS **không được** dùng introspection cache hit làm lý do bỏ qua kiểm tra `jti`. Cache token state và cache proof replay là hai cấu trúc khác nhau.

### 13.2. Race qua hai RS replicas

```mermaid
sequenceDiagram
    autonumber
    participant A as Attacker
    participant R1 as RS replica 1
    participant R2 as RS replica 2
    participant RC as Shared Replay Store

    par Gửi proof P tới replica 1
        A->>R1: Token T + proof P (jti=X)
        R1->>RC: Atomic put-if-absent(key X)
        RC-->>R1: Accepted
        R1-->>A: Tiếp tục validation/authorization
    and Đồng thời gửi proof P tới replica 2
        A->>R2: Token T + proof P (jti=X)
        R2->>RC: Atomic put-if-absent(key X)
        RC-->>R2: Already exists
        R2-->>A: Reject replay
    end
```

Một test chỉ chạy một RS instance sẽ bỏ sót tình huống cả hai cùng kiểm tra “chưa tồn tại” trước khi ghi. Dùng **atomic operation** hoặc cơ chế tương đương trong miền replay protection được công bố.

### 13.3. Khóa replay cache và privacy

Ví dụ thiết kế:

```text
replay_key =
    trusted_dpop_key_thumbprint + ":" +
    authorized_scope_for_replay + ":" +
    HMAC(replay_cache_key, jti)
```

Thành phần `authorized_scope_for_replay` là **namespace/miền kiểm tra do hệ thống định nghĩa**, không phải trường OAuth `scope` lấy từ token một cách mù quáng. Phải tuân theo phạm vi uniqueness theo RFC 9449 và thiết kế triển khai; không làm replay có thể vượt miền khi proof đi qua các endpoints khác nhau.

- Hệ thống cần đảm bảo keyspace không bị tấn công cardinality.
- TTL replay không được ngắn hơn cửa sổ proof còn có thể được chấp nhận.
- Khóa dùng cho HMAC/Redis không ghi vào log.
- Nếu chạy nhiều vùng, cần kiểm tra tính nguyên tử hoặc mô tả chính xác giới hạn consistency.
- Nếu replay cache backend lỗi, RS **không tự cho qua** khi profile yêu cầu chống replay.

### 13.4. Không dùng nonce làm sự thay thế tự động cho `jti`

Nonce có thể cải thiện kiểm soát tính mới của proof, đặc biệt khi máy client lệch giờ hoặc để điều phối server challenge. Nhưng **nonce không tự loại bỏ yêu cầu xử lý replay phù hợp**. Test phải bám quy tắc cụ thể của profile và kiểm tra proof lặp trong cùng nonce.

## 14. Đồng hồ, nonce và freshness của DPoP proof

DPoP dùng `iat` để mô tả thời điểm proof được tạo, cùng nonce khi server yêu cầu. Những test quan trọng:

| Thử nghiệm | Kỳ vọng |
| --- | --- |
| `iat` hiện tại, nằm trong thời gian cho phép | Có thể pass thời gian |
| `iat` quá cũ | Từ chối |
| `iat` vượt tương lai quá mức policy | Từ chối |
| `iat` là chuỗi thay vì NumericDate | Từ chối sai kiểu |
| Không có `iat` khi profile yêu cầu | Từ chối |
| Nonce server yêu cầu nhưng client không gửi | Từ chối/challenge theo chuẩn |
| Nonce không đúng issuer/server context | Từ chối |
| Nonce bị sửa | Từ chối |
| Client nhận nonce mới và phát proof mới | Có thể pass khi các điều kiện khác đủ |
| Replay `jti` trong cùng nonce/cửa sổ | Từ chối |
| Đồng hồ AS và RS lệch | Hệ thống áp dụng policy tolerance có kiểm soát |

### 14.1. Dùng fake clock khi kiểm thử

Unit test không nên phụ thuộc `Date.now()` thực. Tiêm clock vào verifier hoặc adapter:

```typescript
type Clock = {
  nowSeconds(): number;
};

const fixedClock: Clock = {
  nowSeconds: () => 1893456030
};
```

Test tại các mốc `iat = now`, `iat = now - window`, `iat = now - window - 1` và tương tự phía tương lai. Xác định rõ ranh giới **bao gồm/loại trừ** theo hợp đồng trước khi viết assertion.

### 14.2. Nonce challenge không phải logout

Server có thể gửi response yêu cầu proof mới với nonce phù hợp theo RFC 9449. Client nên tạo **proof mới** và retry có giới hạn, không lặp vô tận cùng proof đã thất bại.

**Đừng biến nonce challenge thành một đường bypass:** request thiếu/nonce sai phải bị chặn tới khi proof mới được xác minh đúng. Chưa có binding hợp lệ thì không được thực hiện side effect nghiệp vụ.

## 15. Unit test cho bộ kiểm tra mTLS binding: TypeScript

Đoạn code dưới đây cố ý chỉ tập trung vào **quyết định so khớp metadata**. Nó nhận một **verified TLS peer certificate** từ adapter đã đáng tin; trong production không thể cho HTTP caller tự tạo đối tượng `VerifiedTlsPeer` bằng cách gửi JSON/header.

```typescript
import { createHash, timingSafeEqual } from "node:crypto";

type VerifiedTlsPeer = {
  // Chỉ được tạo bởi trusted TLS adapter sau handshake thành công.
  verified: true;
  leafCertificateDer: Buffer;
};

type Introspection = {
  active: unknown;
  aud?: unknown;
  scope?: unknown;
  exp?: unknown;
  cnf?: unknown;
};

type MtlsDecision =
  | { allowed: true }
  | { allowed: false; reason: string };

function safeEqualText(a: string, b: string): boolean {
  const left = Buffer.from(a, "utf8");
  const right = Buffer.from(b, "utf8");
  return left.length === right.length &&
    timingSafeEqual(left, right);
}

function validateMtlsBoundOrdersToken(
  evidence: Introspection,
  peer: VerifiedTlsPeer | undefined,
  nowSeconds: number
): MtlsDecision {
  if (evidence.active !== true) {
    return { allowed: false, reason: "inactive" };
  }

  if (!peer || peer.verified !== true ||
      !Buffer.isBuffer(peer.leafCertificateDer)) {
    return { allowed: false, reason: "no_verified_peer_cert" };
  }

  if (!Number.isFinite(nowSeconds) ||
      typeof evidence.exp !== "number" ||
      !Number.isFinite(evidence.exp) ||
      nowSeconds >= evidence.exp) {
    return { allowed: false, reason: "expired_or_invalid_exp" };
  }

  const audiences =
    typeof evidence.aud === "string"
      ? [evidence.aud]
      : Array.isArray(evidence.aud) ? evidence.aud : [];

  if (!audiences.every((x) => typeof x === "string") ||
      !audiences.includes("orders-api")) {
    return { allowed: false, reason: "wrong_audience" };
  }

  if (typeof evidence.scope !== "string") {
    return { allowed: false, reason: "missing_scope" };
  }

  const scopes =
    new Set(evidence.scope.trim().split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { allowed: false, reason: "insufficient_scope" };
  }

  if (typeof evidence.cnf !== "object" || !evidence.cnf ||
      Array.isArray(evidence.cnf)) {
    return { allowed: false, reason: "missing_binding" };
  }

  const claim = (
    evidence.cnf as Record<string, unknown>
  )["x5t#S256"];

  if (typeof claim !== "string" ||
      !/^[A-Za-z0-9_-]{43}$/.test(claim)) {
    // SHA-256 digest base64url không padding có độ dài 43 ký tự.
    return { allowed: false, reason: "invalid_binding_claim" };
  }

  const actual = createHash("sha256")
    .update(peer.leafCertificateDer)
    .digest("base64url");

  if (!safeEqualText(actual, claim)) {
    return { allowed: false, reason: "binding_mismatch" };
  }

  return { allowed: true };
}
```

### Những gì ví dụ **không** làm

- Không tự gọi introspection, xác thực AS caller hoặc kiểm tra issuer.
- Không xác minh TLS handshake, certificate chain, EKU, certificate revocation hoặc trusted proxy.
- Không xác minh sender binding profile/token type của toàn bộ OAuth server.
- Không kiểm tra subject/tenant và quyền trên order cụ thể.
- Không thiết lập timeout, retry, bảo vệ cache hoặc logging.
- Việc yêu cầu `exp` trong ví dụ là **hợp đồng ứng dụng**; RFC 7662 không bắt buộc `exp` luôn có.

Nếu muốn dùng production, mọi lớp này phải được ghép bằng **adapter xác minh đúng nguồn tin cậy**. Unit test cho hàm chỉ chứng minh các nhánh quyết định của hàm.

## 16. Viết test mTLS bằng Vitest

Một cách kiểm thử unit là tạo các mẫu DER certificate test và metadata `cnf` tương ứng; các giá trị thumbprint được tính thật bằng SHA-256.

```typescript
import { createHash } from "node:crypto";
import { describe, expect, it } from "vitest";

// Hai Buffer chỉ đóng vai DER giả lập ở tầng unit;
// integration test phải dùng certificate X.509 thật.
const certA = Buffer.from("synthetic-cert-a");
const certB = Buffer.from("synthetic-cert-b");

const thumbprint = (bytes: Buffer) =>
  createHash("sha256").update(bytes).digest("base64url");

const baseEvidence = {
  active: true,
  exp: 1893456900,
  aud: ["orders-api"],
  scope: "orders:read",
  cnf: { "x5t#S256": thumbprint(certA) }
};

const nowSeconds = 1893456030;

describe("mTLS token binding decision", () => {
  it("accepts metadata when verified peer cert matches", () => {
    const result = validateMtlsBoundOrdersToken(
      baseEvidence,
      { verified: true, leafCertificateDer: certA },
      nowSeconds
    );
    expect(result).toEqual({ allowed: true });
  });

  it("rejects a different verified peer certificate", () => {
    const result = validateMtlsBoundOrdersToken(
      baseEvidence,
      { verified: true, leafCertificateDer: certB },
      nowSeconds
    );
    expect(result).toEqual({
      allowed: false,
      reason: "binding_mismatch"
    });
  });

  it("rejects missing peer certificate", () => {
    const result = validateMtlsBoundOrdersToken(
      baseEvidence,
      undefined,
      nowSeconds
    );
    expect(result.allowed).toBe(false);
  });

  it("does not downgrade when AS omits cnf", () => {
    const { cnf, ...withoutBinding } = baseEvidence;
    const result = validateMtlsBoundOrdersToken(
      withoutBinding,
      { verified: true, leafCertificateDer: certA },
      nowSeconds
    );
    expect(result).toEqual({
      allowed: false,
      reason: "missing_binding"
    });
  });

  it("rejects expired token despite correct certificate", () => {
    const result = validateMtlsBoundOrdersToken(
      baseEvidence,
      { verified: true, leafCertificateDer: certA },
      1893456900
    );
    expect(result.allowed).toBe(false);
  });
});
```

Ở đây `certA` và `certB` **không phải DER X.509 hợp lệ**. Chúng chỉ đủ để test hàm **so sánh digest** đã nhận từ adapter. **Không thể kết luận TLS/PKI hoạt động đúng** từ các unit tests này.

Trong integration suite, phải tạo certificate A/B thật, thiết lập TLS listener yêu cầu client cert và đưa request qua đúng hạ tầng.

## 17. Test integration mTLS với TLS handshake thật

Một test E2E hữu ích có thể triển khai sandbox:

```text
Client A
  - cert-A.pem
  - key-A.pem
  |
  | mTLS + Authorization: Bearer T_m
  v
Gateway/RS TLS listener
  - verify client certificate
  - map verified certificate into request context
  |
  v
RS binding middleware
  - introspect T_m
  - compare x5t#S256
  |
  v
Orders handler
```

### 17.1. Kịch bản thực hiện

1. Dùng một **CA thử nghiệm** và cấp hai certificate A, B có private keys khác nhau.
2. Đăng ký certificate A với AS test profile, cấp opaque token `T_m` bound A.
3. Gọi Orders API qua mTLS certificate A: kỳ vọng qua binding, sau đó chạy authorization.
4. Gọi cùng API với `T_m` qua mTLS certificate B: kỳ vọng từ chối binding.
5. Gọi cùng API không có client cert: TLS có thể từ chối handshake trước HTTP hoặc RS trả 401 tùy kiến trúc; không được vào business handler.
6. Dùng cert hợp lệ nhưng certificate chain không được tin/đã hết hạn: từ chối theo TLS policy.
7. Bỏ `cnf` từ AS test response: endpoint yêu cầu binding phải từ chối.
8. Chèn header giả `X-Client-Cert`: không được thay đổi kết luận.
9. Reissue cert A2 cho cùng client rồi thử `T_m` qua A2: phải fail nếu thumbprint khác.
10. Reissue token mới bound A2, thử lại qua A2: có thể pass khi authorization đầy đủ.

### 17.2. Ví dụ shell minh họa gọi test API

```bash
# Chỉ chạy với AS/RS và chứng chỉ của môi trường test cô lập.
# Không đưa token thật lên terminal history hay CI logs.
curl --fail-with-body \
  --cert ./fixtures/cert-a.pem \
  --key ./fixtures/key-a.pem \
  --cacert ./fixtures/test-ca.pem \
  -H 'Authorization: Bearer <SYNTHETIC_TEST_TOKEN>' \
  https://orders.example.test/v1/orders/123
```

Lệnh minh họa **cú pháp client certificate**, không phải test hoàn chỉnh; token placeholder không hoạt động thật và `--fail-with-body` có thể không khả dụng ở một số phiên bản cURL cũ. Khi chạy CI thực tế, lấy token test từ memory/secret fixture, hạn chế shell history và **không** in raw token ra log.

**Đừng chạy lệnh với credential production**, và đừng dùng cURL `-k`/`--insecure` để “bỏ qua” TLS server validation.

## 18. Pseudocode verifier DPoP và các điểm tiêm test

Một verifier DPoP sản xuất thực tế cần dùng **thư viện JWT/JWK đã được kiểm chứng**. Không nên tự viết đầy đủ parser/chữ ký chỉ để làm test.

Pipeline minh họa:

```text
function verifyDpopBoundOpaqueToken(request, introspection):
    require introspection from trusted AS or fresh cache
    require introspection.active == true
    require issuer/audience/scope/expiry and route policy
    require route expects DPoP-bound access token
    require authorization scheme == "DPoP"
    require exactly one DPoP proof header

    proof = cryptographicallyVerifyDpopJwt(
        request.DPoP,
        allowedAsymmetricAlgorithms,
        requirePublicJwk=true,
        requireTyp="dpop+jwt"
    )
    if verification failed:
        DENY

    require proper htm, htu, iat, jti, ath, nonce if required
    require computeRfc7638Thumbprint(proof.publicJwk)
            == introspection.cnf.jkt
    require computeAth(exactPresentedAccessToken)
            == proof.ath

    require replayCache.atomicPutIfAbsent(
        trustedKeyScope + proof.jti,
        configuredProofWindow
    )
    if duplicate or replay store unavailable:
        DENY

    require object/tenant authorization
    return authenticated request to handler
```

**Thứ tự kiểm tra có thể tối ưu để giảm tài nguyên**, nhưng không được bỏ kiểm tra bảo mật hoặc thực hiện side effect trước khi quyết định cuối cùng. Khi cache replay không sẵn sàng và profile yêu cầu kiểm tra replay, không được cho phép một proof chưa thể kiểm chứng tính mới.

### Unit test DPoP nên mock gì?

Có thể mock các thành phần ở tầng **đã được xác minh**:

- `cryptographicallyVerifyDpopJwt` trả verified public JWK hoặc lỗi chữ ký.
- `computeRfc7638Thumbprint` được kiểm tra riêng bằng test vectors.
- `computeAth` được kiểm tra riêng bằng test vectors.
- `replayCache.atomicPutIfAbsent` có thể mô phỏng first-use và duplicate.
- Clock `nowSeconds` được cố định.
- AS introspection evidence được mô phỏng để test logic binding.

Nhưng suite integration vẫn cần **JWT được ký thật**, HTTP request thật và replay store thật để kiểm thử dữ liệu đi xuyên ranh giới hệ thống.

## 19. Phân loại lỗi đúng khi binding thất bại

Lỗi binding có thể xuất hiện ở các tầng khác nhau.

| Lỗi | Tầng phát hiện | Hành vi mong đợi |
| --- | --- | --- |
| TLS server certificate không tin cậy | OAuth client | Client từ chối kết nối |
| Không có cert ở TLS listener bắt buộc | TLS gateway/RS | Handshake failure hoặc từ chối trước handler |
| TLS cert chưa được xác minh | Gateway/RS | Không coi có verified peer |
| Token `active=false` | RS qua AS introspection | Từ chối API, thường 401 |
| Token thiếu `cnf` khi route yêu cầu binding | RS | Từ chối token, thường 401 |
| Cert mismatch với `cnf.x5t#S256` | RS | Từ chối, thường 401 |
| DPoP proof sai chữ ký, `ath`, `htu` hoặc `jkt` | RS | Từ chối theo RFC 9449/profile |
| DPoP `jti` replay | RS/replay store | Từ chối proof; không vào handler |
| DPoP thiếu nonce khi server yêu cầu | RS/AS | DPoP nonce challenge theo profile |
| Token active, binding đúng nhưng thiếu scope | RS | 403 `insufficient_scope` theo RFC 6750 khi áp dụng |
| Token active, binding đúng nhưng sai object/tenant | RS | 403 hoặc 404 theo policy |
| AS introspection timeout, cache không còn hạn | RS | Không cấp quyền; lỗi tạm thời như 503 |
| Replay cache unavailable | RS | Không chấp nhận proof khi không thể đánh giá replay theo policy |

### 19.1. Tránh trả chi tiết nhạy cảm

Không trả cho client giá trị `cnf.jkt`, certificate thumbprint đầy đủ, raw token, user ID hay secret trong error message. Dùng reason enums an toàn để audit nội bộ, ví dụ:

```json
{
  "event": "oauth.binding_validation_denied",
  "service": "reports-api",
  "reason": "dpop_key_mismatch",
  "http_status": 401,
  "request_id": "req-904"
}
```

Dù vậy, không làm lộ chính proof JWT hoặc PEM private key qua logging request, exception hoặc tracing.

## 20. Introspection caching: luôn kiểm binding trên request hiện tại

Đây là một lỗi xuất hiện khi tối ưu hiệu năng.

Giả sử RS cache introspection:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERT_A"
  }
}
```

**Lần request đầu tiên:**

```text
T_m + cert A  -> introspection cache MISS
              -> RS validate cert A với cnf
              -> request có thể được phép
```

**Lần request thứ hai:**

```text
T_m + cert B  -> introspection cache HIT
              -> RS vẫn phải so cert B với cnf
              -> REJECT
```

Không được cache kết quả cuối cùng “`token T_m allowed=true`” rồi dùng cho mọi request mà bỏ qua certificate/proof hiện tại.

### 20.1. TTL cache giới hạn bởi `exp`

Nếu AS trả `exp`:

```text
remaining_seconds = exp - trusted_now - clock_safety_margin
cache_ttl = max(0, min(configured_cache_ttl, remaining_seconds))
```

Trong RFC 7662, `exp` là trường tùy chọn; nếu profile bắt buộc expiry metadata thì thiếu phải bị từ chối, còn các profile khác cần TTL/assurance theo hợp đồng.

### 20.2. Thu hồi token khi cache còn active

```text
10:00:00   AS introspection T_m -> active=true
10:00:01   RS cache metadata T_m trong 15 giây
10:00:05   AS revoke T_m
10:00:08   Request T_m + cert A đúng
           -> RS có thể còn cache active theo policy
10:00:16   RS cần đánh giá lại active qua AS khi cache hết
           -> active=false -> reject
```

Binding đúng **không thay thế revocation**. Kiểm thử phải đo độ trễ từ AS revoke commit tới RS cuối cùng không còn nhận token; không giả định revoke có hiệu lực ngay ở RS nếu cache/replica chưa hội tụ.

### 20.3. Cache key phải ràng buộc ngữ cảnh

Một key minh họa:

```text
cache_key =
  trusted_issuer_id + ":" +
  resource_server_id + ":" +
  token_validation_policy_version + ":" +
  HMAC_SHA256(cache_secret, raw_opaque_token)
```

Không dùng raw access token làm Redis key/log/metric label. Không dùng một cache entry của issuer A hoặc Orders audience để cấp quyền tại issuer B/Billing API.

**DPoP proof replay cache và introspection cache là hai cấu trúc khác nhau**, có TTL, keying và mục đích riêng. Không xóa `jti` replay check vì “token state đã được cache”.

## 21. Thu hồi, expiration và rotation: kiểm thử các tương tác

### 21.1. Token bị revoked nhưng proof đúng

Một token `T_d` có proof của `K_A` hoàn toàn đúng có thể bị AS thu hồi trước hạn. Sau revocation có hiệu lực theo contract, introspection phải trả `active:false`; RS từ chối.

Test này phát hiện lỗi **“chỉ kiểm DPoP signature là đủ”**.

### 21.2. Token đã hết hạn nhưng cert đúng

Ở đúng thời điểm `now >= exp`, token phải bị từ chối theo hợp đồng expiry, dù certificate A đang hợp lệ và chưa hết hạn.

Test này phát hiện lỗi **“certificate hợp lệ nên token được dùng vô hạn”**.

### 21.3. mTLS certificate rotation

Khi client thay certificate A bằng A2:

- Token mới có thể được AS cấp bound với A2.
- Token cũ bound với A **không tự được gắn lại với A2**.
- Nếu A và A2 đều được AS chấp nhận cho client authentication trong giai đoạn chuyển, RS vẫn kiểm **binding của từng token**.
- Nếu private key A bị lộ, kế hoạch có thể cần thu hồi token liên quan, khóa cert A và cấp lại credential.

### 21.4. DPoP key rotation

Khi DPoP client đổi private/public key từ `K_A` sang `K_B`:

```text
T1.cnf.jkt = thumbprint(K_A)
T2.cnf.jkt = thumbprint(K_B)

T1 + proof(K_B) -> reject
T2 + proof(K_B) -> có thể pass
```

Đừng nhầm DPoP key rotation với refresh token rotation hoặc mTLS certificate renewal. Mỗi cơ chế có vòng đời và test riêng.

### 21.5. Thay đổi policy AS–RS

Nếu RS trước đây cho phép Bearer thuần và nay chỉ chấp nhận DPoP-bound token, cần kiểm thử **không có cửa sổ downgrade** do cache policy cũ hoặc những instances chưa cập nhật. Có thể dùng `policy_version` và invalidation để hạn chế stale decisions.

## 22. Những tình huống tấn công cần mô phỏng

### 22.1. Token theft, attacker không có key

**Setup:** Client sở hữu `T_d` bound `K_A`; attacker chỉ có raw token.

**Attack:** Attacker gửi `Authorization: DPoP T_d` nhưng không có proof.

**Kỳ vọng:** Từ chối. Tạo proof bằng khóa khác cũng phải từ chối. Đây là case cơ bản nhất cho sender-constrained token.

### 22.2. Token substitution giữa hai API

**Setup:** Token active, bound key A, audience Orders.

**Attack:** Gửi token tới Billing API với DPoP proof của key A nhưng `htu` đúng Billing.

**Kỳ vọng:** Từ chối do **audience mismatch** dù proof được tạo cho Billing. Binding và audience là hai điều kiện độc lập.

### 22.3. Request replay với DPoP proof đã được chấp nhận

**Setup:** Một proof `P` cho GET Orders đã được RS nhận.

**Attack:** Gửi lại nguyên `P` trong cửa sổ chấp nhận, đồng thời trên hai replicas nếu có.

**Kỳ vọng:** Replay cache từ chối lần sau. Nếu hai request đến đồng thời, chỉ một có thể qua bước replay check theo atomicity contract.

### 22.4. HTTP header spoofing qua gateway

**Setup:** Token mTLS-bound với cert A; attacker dùng cert B.

**Attack:** Attacker thêm `X-Client-Cert: <PEM_A>`.

**Kỳ vọng:** Header bị loại/ghi đè. RS dùng verified cert B từ gateway và từ chối.

### 22.5. Downgrade từ DPoP sang Bearer

**Setup:** RS route yêu cầu DPoP và token có `cnf.jkt`.

**Attack:** Gửi cùng token trong `Authorization: Bearer`, không có proof.

**Kỳ vọng:** Từ chối. **Không được** tự đổi sang cơ chế bearer vì token `active:true`.

### 22.6. Hạ cấp do AS introspection thiếu `cnf`

**Setup:** RS policy bắt buộc mTLS/DPoP binding.

**Attack/fault:** AS test response vô tình không trả `cnf` trong khi `active:true`.

**Kỳ vọng:** RS từ chối hoặc báo lỗi tích hợp theo policy. Không coi thiếu `cnf` là token thường hợp lệ.

### 22.7. Client có cả token và private key bị đánh cắp

Sender constraint **không ngăn attacker** nếu attacker chiếm được **cả access token và private key/chứng chỉ tương ứng**.

Test này phải xác nhận:

- Hệ thống không tuyên bố DPoP/mTLS bảo vệ trước compromise hoàn toàn.
- Token revocation, key/cert revocation, audience/scope/object-level policy vẫn hoạt động.
- Alert có thể phát hiện hành vi bất thường phù hợp privacy policy.
- Key phải được lưu trong secret manager/HSM/keystore khi phù hợp.

### 22.8. Retry cùng tác vụ với DPoP proof mới

Client gửi `POST /payments`, timeout, sau đó ký proof mới có `jti` khác để retry.

DPoP proof mới có thể hợp lệ, nhưng **không tự ngăn thanh toán hai lần**. API cần idempotency key và transaction semantics riêng. Test binding và test idempotency phải được tổ chức độc lập.

## 23. Fault injection: AS, gateway và replay store gặp lỗi

Một test suite an toàn phải cố ý tạo các lỗi sau:

| Fault | Dữ liệu còn biết? | Hành vi được phép |
| --- | --- | --- |
| AS introspection timeout, không có cache còn hạn | Không biết token active | Không cấp quyền, ví dụ 503 |
| AS HTTP 5xx hoặc 429 | Không có introspection evidence mới | Không biến lỗi thành `active:false` hoặc `active:true` giả |
| AS HTTP 200 + `active:false` | Token inactive | Từ chối |
| AS HTTP 200 + `active:true` nhưng thiếu `cnf` bắt buộc | Thiếu bằng chứng binding | Từ chối |
| AS JSON sai schema `cnf.jkt` / `x5t#S256` | Metadata không hợp lệ | Từ chối |
| DPoP replay store timeout | Không xác minh `jti` chưa dùng | Không chấp nhận proof khi policy yêu cầu replay check |
| Gateway mất thông tin verified cert | Không có bằng chứng TLS peer | Từ chối mTLS-bound token |
| Gateway nhận header certificate từ attacker | Không đáng tin | Không dùng làm peer certificate |
| RS cache active hết TTL | Không có evidence còn hạn | Introspect lại hoặc lỗi tạm thời |
| Token vừa revoke nhưng RS cache còn hạn | Bản chụp active có thể stale | Không kéo dài quá TTL; đo revoke lag |
| RS có clock skew lớn | DPoP `iat`/token `exp` có thể đánh giá sai | Cảnh báo, đồng bộ đồng hồ và policy giới hạn |
| Hai RS vùng khác nhau nhận cùng proof | Có thể race | Atomic/consistent replay protection theo contract |

### 23.1. Không biến “mạng không sẵn sàng” thành “token hợp lệ”

Sai:

```text
try introspect(T)
catch timeout:
    if proof signature valid:
        return allow    # SAI: không biết token còn active
```

Đúng về nguyên tắc:

```text
if introspection unavailable and no fresh trusted cache:
    return verification_unavailable

if metadata active=true:
    continue proof/binding, audience/scope/expiry and object auth

if metadata active=false:
    return invalid_token
```

**DPoP proof hoặc TLS certificate không phải giấy phép thay thế kết quả token state.**

### 23.2. Circuit breaker có được dùng cache không?

Một RS có thể sử dụng introspection cache **còn hạn theo policy** khi AS mất kết nối. Nhưng **trong từng request** vẫn phải xác minh binding/proof tương ứng. Không dùng cache cũ sau `exp` hoặc sau TTL đã đặt chỉ vì hệ thống đang degraded.

## 24. Test đa vùng, đồng thời và phân tán

Nếu hệ thống có 3 RS replicas/region, những lỗi sau sẽ khó xuất hiện ở unit test một process:

- `jti` replay được chấp nhận đồng thời ở hai replicas.
- DPoP replay cache replica lag khiến proof bị dùng lại trong vùng khác.
- AS introspection replica trả binding metadata cũ hoặc token state chưa đồng bộ.
- Proxy vùng A dùng URI public đúng, vùng B lại dùng URI nội bộ để so `htu`.
- Token binding được cache ở vùng A nhưng vùng B lỡ bỏ `cnf`.
- Rotating certificate/key rollout chưa đồng bộ khiến một vùng chấp nhận token cũ sai policy.
- Rate limiter/denial-of-service làm replay store hoặc AS quá tải, nhưng route vẫn cho request vào handler.
- Clock skew giữa vùng A/B làm hai kết luận `iat` khác nhau.

### 24.1. Cách tổ chức concurrency test

1. Tạo một token DPoP-bound thử nghiệm.
2. Tạo **một proof duy nhất** với `jti` cố định và ký hợp lệ.
3. Phát đồng thời cùng proof tới hai hoặc nhiều RS instances có route tương ứng.
4. Ghi nhận kết quả ở **lớp binding/replay**, không chỉ HTTP status cuối cùng.
5. Assertion: **không có hai request nào cùng vượt replay check** theo consistency contract của profile.
6. Lặp nhiều lần với thời gian giả định ổn định để phát hiện race.
7. Nếu replay store bị partition, kiểm tra hành vi fail closed hoặc giới hạn an toàn được quy định.

Đừng dùng **thời gian chờ ngẫu nhiên** như một cách duy nhất để tránh race: test cần đồng bộ yêu cầu bắt đầu và quan sát atomicity thật.

### 24.2. Dùng chaos test mà không làm lộ credential

- Chạy trên issuer/RS test cô lập.
- Dùng fake/test credentials có vòng đời ngắn.
- Không in access token/DPoP proof vào console khi test fail.
- Chỉ log request ID và reason enum.
- Không đẩy PEM private key vào artifact CI hoặc ticket.
- Dọn replay cache và test token state sau suite.

## 25. Bảng test từ thấp đến cao

| Cấp | Mục tiêu | Công cụ/môi trường | Không thể chứng minh bằng cấp này |
| --- | --- | --- | --- |
| **Unit** | So khớp `cnf`, audience, scope, exp, parser và lý do từ chối | Vitest/Jest + fake clock | TLS/crypto integration thực |
| **Contract** | Schema introspection, `cnf` đúng kiểu, token type và policy | AS/RS test doubles + schema tests | Proxy/network bypass |
| **Crypto integration** | Ký/verify DPoP, JWK thumbprint, `ath`, cert fingerprint | Thư viện crypto + test keys | Trust boundary của deployment |
| **Transport integration** | TLS handshake, proxy cert verification, Host/htu | TLS test listener + ingress | Race đa vùng |
| **System E2E** | AS cấp token bound, RS introspect và dùng proof, revoke | Isolated AS/RS/stores | Failure toàn vùng nếu chưa fault inject |
| **Concurrency/chaos** | Replay jti xuyên replicas, cache lag, outage | Nhiều RS, shared replay store, fault injection | Tất cả cấu hình production nếu khác test |

**Đừng gọi một bài test là E2E khi toàn bộ AS, TLS và replay store đều được mock**. Tên và phạm vi test phải nói rõ điều gì đã được xác minh.

## 26. Ma trận kiểm thử tổng hợp: binding + opaque token lifecycle

| # | Tình huống | Kỳ vọng |
| ---: | --- | --- |
| 1 | Opaque token active, mTLS cert đúng, audience/scope đủ | Có thể tiếp tục quyền dữ liệu |
| 2 | Token mTLS-bound cert A, dùng cert B | Từ chối |
| 3 | Token mTLS-bound, không có client cert | Từ chối |
| 4 | Token mTLS-bound, client tự khai `X-Client-Cert=A` | Không tin header chưa xác minh |
| 5 | Token mTLS-bound, cert A2 thay A | Không tự chấp nhận token bound A |
| 6 | Cert A cùng CA, SAN đúng, nhưng token bind cert B | Từ chối vì fingerprint mismatch |
| 7 | Token active, cert A đúng, `aud` Billing ở Orders | Từ chối |
| 8 | Token active, cert A đúng, scope thiếu | Từ chối |
| 9 | Token active, cert A đúng, sai tenant/object | Từ chối |
| 10 | Token expired, cert A đúng | Từ chối |
| 11 | Token revoked, cert A đúng | Từ chối khi trạng thái đã hội tụ |
| 12 | Token mTLS-bound thiếu `cnf` | Từ chối khi endpoint yêu cầu binding |
| 13 | Introspection `cnf.x5t#S256` sai kiểu | Từ chối |
| 14 | Introspection HTTP 200 `active:false` | Từ chối token |
| 15 | DPoP token bound K_A, proof ký K_A, claims đúng | Có thể tiếp tục quyền dữ liệu |
| 16 | DPoP token K_A, proof hợp lệ ký K_B | Từ chối |
| 17 | DPoP proof sai chữ ký | Từ chối |
| 18 | DPoP proof `alg=none` hoặc symmetric alg | Từ chối |
| 19 | DPoP proof có `jwk` chứa private key | Từ chối |
| 20 | DPoP proof thiếu `jti` | Từ chối |
| 21 | DPoP proof lặp `jti` | Từ chối replay |
| 22 | Proof lặp đồng thời tới hai RS | Không chấp nhận trùng theo atomic replay contract |
| 23 | Proof `htm` không khớp HTTP method | Từ chối |
| 24 | Proof `htu` khác public API URI | Từ chối |
| 25 | Proxy thay Host/Proto bằng header chưa tin cậy | Không dùng header đó để nới `htu` |
| 26 | `ath` hash token khác | Từ chối |
| 27 | `ath` thiếu ở Resource Server DPoP request | Từ chối |
| 28 | DPoP `iat` quá cũ hoặc xa tương lai | Từ chối |
| 29 | Nonce bắt buộc nhưng thiếu/sai | Challenge hoặc từ chối theo profile |
| 30 | Token DPoP-bound trình bày bằng Bearer không proof | Từ chối |
| 31 | DPoP token introspection thiếu `cnf.jkt` | Từ chối nếu profile yêu cầu |
| 32 | DPoP key rotate, dùng token cũ với key mới | Từ chối |
| 33 | Token DPoP hợp lệ, proof mới, nhưng `aud` sai | Từ chối |
| 34 | Token DPoP hợp lệ, proof mới, thiếu scope | Từ chối |
| 35 | Token DPoP hợp lệ, proof mới, sai tenant | Từ chối |
| 36 | Token bị revoke, proof DPoP hoàn hảo | Từ chối sau revoke được thấy |
| 37 | Cache active hit, request mTLS dùng cert khác | Vẫn từ chối |
| 38 | Cache active hit, DPoP proof lặp | Vẫn từ chối replay |
| 39 | Cache active vượt `exp` | Không sử dụng |
| 40 | AS introspection timeout, không có cache hợp lệ | Fail closed, lỗi tạm thời |
| 41 | Replay cache unavailable | Không bỏ qua replay check khi bắt buộc |
| 42 | AS metadata sai issuer | Từ chối |
| 43 | Token không binding được gửi tới route bắt buộc binding | Từ chối |
| 44 | Cache key lẫn issuer/RS | Test phát hiện không được tái sử dụng cross-context |
| 45 | Header `Authorization` lặp hoặc không đúng scheme | Từ chối theo parser/profile |
| 46 | DPoP proof trùng, token bearer mới xin lại | Không biến proof cũ thành proof hợp lệ |
| 47 | Cùng token Bearer thường được dùng hợp lệ nhiều lần | Không tự coi token string reuse là replay |
| 48 | POST thanh toán có proof mới nhưng cùng operation | Idempotency xử lý riêng |
| 49 | Log chứa raw token/proof/private key | Test privacy/security thất bại |
| 50 | Gateway backend direct access từ client Internet | Không vượt qua trusted ingress |
| 51 | Token mới cấp nhưng AS replica chưa có `cnf` | Không hạ cấp; phát hiện consistency lag |
| 52 | AS trả `cnf` trùng cấu hình cũ sau key rotation | Không chấp nhận proof sai binding |
| 53 | DPoP proof gửi sai endpoint/token endpoint proof reused | Từ chối do `htu/htm` và replay |
| 54 | Quota/RL outage trong khi xác minh | Không bỏ qua xác thực/binding |

Các test nên có **expected reason** để biết đã bắt đúng lỗi. Ví dụ token sai `ath` nhưng lại bị từ chối do `iat` quá hạn **không chứng minh bộ kiểm tra `ath` hoạt động**. Cần làm cho mọi điều kiện khác hợp lệ để test đúng nhánh mong muốn.

## 27. Given–When–Then cho những tình huống cốt lõi

```gherkin
Feature: Kiểm thử sender-constrained opaque access token

  Scenario: mTLS token chỉ được dùng với certificate đã bind
    Given Authorization Server đã cấp opaque token T cho cert A
    And introspection trả active=true và cnf.x5t#S256 của cert A
    When client gửi T qua TLS client certificate B
    Then Resource Server từ chối request vì binding mismatch
    And business handler không được thực thi

  Scenario: DPoP token không được hạ cấp thành Bearer
    Given Authorization Server đã cấp opaque token D bound với key K1
    And route yêu cầu DPoP
    When client gửi Authorization Bearer D không có DPoP proof
    Then Resource Server từ chối request
    And token active=true không làm thay đổi quyết định

  Scenario: DPoP proof gắn với token cụ thể
    Given token T1 và T2 cùng bound với key K1
    And DPoP proof mới có ath của T1
    When client gửi T2 và proof đó
    Then Resource Server từ chối do ath mismatch
    And không dựa vào việc hai token cùng public key để cho qua

  Scenario: DPoP proof bị replay đồng thời trên hai RS replicas
    Given cùng DPoP proof P đã được ký hợp lệ
    And hai RS replicas dùng replay store có kiểm tra atomic
    When P được gửi đồng thời tới cả hai replicas
    Then nhiều nhất một request vượt qua replay check
    And các request còn lại bị từ chối là replay

  Scenario: Token đã thu hồi dù proof vẫn hợp lệ
    Given AS đã commit revoke token T
    And RS không còn cache active hợp lệ
    And client gửi T với proof đúng khóa binding
    When RS introspect T và nhận active=false
    Then RS từ chối token
    And không cho phép xử lý nghiệp vụ

  Scenario: AS timeout không được bypass binding
    Given RS không có metadata introspection còn hạn
    And AS introspection không sẵn sàng
    When client gửi opaque token và một DPoP proof hợp lệ
    Then RS không coi token active chỉ từ proof
    And RS trả lỗi tạm thời theo hợp đồng
```

Đây là kịch bản hành vi, chưa phải file kiểm thử executable; framework cụ thể cần có fixture, setup/teardown và assertions về các side effects.

## 28. Monitoring và audit riêng cho binding

Những tín hiệu quan trọng:

- Số lần từ chối `missing_binding`, `mtls_cert_mismatch`, `dpop_key_mismatch`.
- Số DPoP proof sai chữ ký, sai `htm/htu/ath`, `iat` ngoài cửa sổ.
- Số replay `jti` bị từ chối, độ trễ và lỗi replay store.
- Số TLS client certificate handshake failures tại gateway.
- Số lần AS introspection trả metadata thiếu `cnf` trong route yêu cầu binding.
- Tỷ lệ `401`, `403`, `503` tách theo nguyên nhân, không gộp sai.
- DPoP nonce challenge rate và loop retry bất thường.
- AS introspection latency, cache hit/miss, token expiry, revocation lag.
- Chênh lệch tỷ lệ binding mismatch giữa các RS replicas/regions.
- Test false positive khi certificate/key rotation.

### Audit không tiết lộ credential

Ví dụ:

```json
{
  "event": "oauth.binding_validation_denied",
  "request_id": "req-1051",
  "service": "orders-api",
  "binding_profile": "mtls",
  "reason": "certificate_mismatch",
  "http_status": 401
}
```

Không log:

- Raw opaque access/refresh token hoặc Authorization header.
- DPoP proof JWT nguyên bản (có thể chứa định danh/key metadata).
- TLS private key, client secret hoặc HTTP client assertion.
- Raw introspection request/response body nếu chứa credential hay PII.
- Certificate PEM hoặc đầy đủ SAN/subject khi không cần cho audit.
- Raw `jti` hoặc token fingerprint làm metric label có cardinality cao.

Nếu cần correlation, dùng request ID và **HMAC fingerprint có kiểm soát** theo yêu cầu privacy; không tạo hồ sơ liên kết theo token/proof không cần thiết.

## 29. Checklist trước khi chấp nhận tính năng binding

### AS và metadata

- [ ] Profile sender-constrained token được định nghĩa rõ: mTLS hoặc DPoP, không nhập nhằng.
- [ ] AS cấp token kèm `cnf.x5t#S256` hoặc `cnf.jkt` theo profile.
- [ ] Introspection RFC 7662 trả `active` đúng kiểu và metadata đủ để RS kiểm binding.
- [ ] Khi AS không trả metadata bắt buộc, RS không hạ cấp token thành bearer.
- [ ] Audience, scope, expiry và revocation policy vẫn hoạt động.
- [ ] Token mới cấp có introspection read-after-write consistency theo hợp đồng.

### mTLS

- [ ] TLS handshake thật với certificate A pass, B fail theo binding.
- [ ] Certificate thumbprint tính từ DER leaf certificate, không từ tên client hoặc CA.
- [ ] Certificate rotation A → A2 không tự chuyển binding của token cũ.
- [ ] Gateway xóa header certificate do client tự khai và xác thực đường backend.
- [ ] Không coi `tls_client_auth` tại AS là bằng chứng token đã certificate-bound.
- [ ] TLS chain/time/revocation trust policy được kiểm thử.

### DPoP

- [ ] Proof JWT được xác minh chữ ký, `typ`, thuật toán và public JWK.
- [ ] `cnf.jkt` tính đúng RFC 7638 và khớp với khóa đã ký proof.
- [ ] `htm` và `htu` được kiểm với method/URI thật qua proxy tin cậy.
- [ ] `ath` được tính từ đúng access token được trình bày.
- [ ] `iat`, `jti` và nonce (nếu bắt buộc) được xác minh.
- [ ] Replay cache xử lý atomically trong phạm vi nhiều replicas/regions.
- [ ] Token bound K_A không dùng được với proof K_B.
- [ ] DPoP-bound token không được chấp nhận qua `Authorization: Bearer`.
- [ ] Proof ở token endpoint không tự được dùng lại tại RS.

### RS, cache và vận hành

- [ ] Binding check được thực hiện **trên từng request**, kể cả cache introspection hit.
- [ ] Cache TTL không vượt `exp` khi có và tuân theo revocation policy.
- [ ] Token active nhưng sai issuer/audience/scope/object policy vẫn bị từ chối.
- [ ] AS introspection unavailable không trở thành `active:true`.
- [ ] Replay store unavailable không bỏ kiểm tra replay nếu profile yêu cầu.
- [ ] Có test concurrency, key/cert rotation, proxy spoof, failover và clock skew.
- [ ] Không log raw token, DPoP proof hoặc private key.
- [ ] Monitoring phân biệt binding errors với token inactivity và lỗi hạ tầng.
- [ ] Có rollback/canary rollout không tạo cửa sổ downgrade.

## 30. Câu hỏi tự kiểm tra

1. Vì sao token `active=true` chưa đủ để cho phép một request với sender-constrained token?
2. Binding của mTLS token theo RFC 8705 thường dùng trường nào trong `cnf`?
3. Tại sao certificate có cùng `client_id` nhưng khác DER vẫn không tự khớp token cũ?
4. Xác thực OAuth client bằng mTLS ở token endpoint có tự làm access token certificate-bound không?
5. Làm sao chứng minh một header `X-Client-Cert` giả không thể vượt qua gateway?
6. Với DPoP, `cnf.jkt` đại diện public key hay raw access token?
7. Tại sao `JSON.stringify(jwk)` tùy ý không phải cách chuẩn để tính JWK thumbprint?
8. `ath` trong DPoP proof tại Resource Server gắn với dữ liệu nào?
9. Token T1 và T2 cùng bound một key; proof có `ath` của T1 có dùng cho T2 được không?
10. `htm` và `htu` bảo vệ những phần nào của request? Query có nằm trong `htu` không?
11. Vì sao kiểm tra `jti` cần atomicity khi RS chạy nhiều replicas?
12. Replay cache khác introspection cache thế nào?
13. Khi server yêu cầu nonce, client có thể retry bằng cùng proof không?
14. DPoP proof ký đúng nhưng token đã revoke thì RS nên quyết định gì?
15. Nếu RS cache `active:true`, có được bỏ kiểm tra cert/DPoP proof ở request sau không?
16. Vì sao time skew có thể gây false positive cho `iat` và `exp`?
17. Khi AS timeout, proof đúng có thể thay thế `active` của introspection không?
18. Sender-constrained token có còn hữu ích khi attacker lấy được cả private key không?
19. Vì sao DPoP không thay thế idempotency của `POST /payments`?
20. Những test nào bắt buộc cần TLS/crypto/replay store thật, không thể chỉ mock?
21. Khi một RS chuyển policy từ Bearer sang DPoP-only, phải kiểm tra lỗi downgrade nào?
22. Cần log những gì để điều tra binding mismatch mà không lộ credential?

## 31. Ghi nhớ

**Kiểm thử token binding phải chứng minh hai điều độc lập:** AS đã ràng buộc token với **đúng chứng chỉ hoặc khóa**, và RS chỉ chấp nhận token khi **request hiện tại** có bằng chứng sở hữu tương ứng. Với opaque access token, metadata binding được RS nhận qua **introspection RFC 7662** (hoặc một cơ chế AS–RS có thẩm quyền tương đương), không phải được suy từ chuỗi token.

- Với **mTLS certificate-bound token (RFC 8705)**, kiểm tra `cnf["x5t#S256"]` với SHA-256 thumbprint của DER **TLS client certificate đã được xác minh**. Certificate cùng tên client nhưng khác fingerprint không tự khớp.
- Với **DPoP-bound token (RFC 9449)**, kiểm tra `cnf.jkt`, chữ ký proof, `htm`, `htu`, `iat`, `jti`, `ath` và nonce nếu yêu cầu. Replay `jti` cần kiểm tra đồng bộ/atomic trong phạm vi bảo vệ.
- **Binding đúng không thay thế active, issuer, audience, scope, expiry, revocation hoặc quyền object/tenant.** Introspection cache hit cũng không thay cho proof verification trên từng request.
- Khi thiếu `cnf`, thiếu proof, cache/replay store hỏng, AS timeout hoặc proxy không có verified identity, **không được hạ cấp thành bearer thuần hoặc tự cho phép**.

Một bộ test đáng tin phải đi từ **unit → contract → crypto/TLS integration → E2E → concurrency/fault injection**, dùng credential test cô lập và đo đúng nhánh lỗi. Mục tiêu không phải chỉ đạt “HTTP 401 ở ca xấu”, mà là **chứng minh kẻ chỉ có token, nhưng không có private key/chứng chỉ hợp lệ, không thể vượt qua bước binding** trong kiến trúc đang triển khai.

### Tài liệu chuẩn tham khảo

- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): xác thực client bằng mTLS, certificate-bound access token và `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, `jkt`, `ath`, `htu`, `htm`, `jti` và nonce.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): phương pháp tính thumbprint public JWK.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh opaque access token và metadata `active`/confirmation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách trình bày Bearer token và HTTP errors.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, grant, token endpoint, scope và OAuth nền tảng.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): yêu cầu resource/audience khi cấp token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật hiện đại, bao gồm giảm tác động của token replay.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method, URI và các quy tắc HTTP nền tảng.

*Các ví dụ TypeScript, Vitest, TLS fixture, replay cache và chính sách TTL là thiết kế kiểm thử minh họa; cần điều chỉnh theo Authorization Server, Resource Server, runtime, hạ tầng TLS và profile OAuth đang triển khai.*
