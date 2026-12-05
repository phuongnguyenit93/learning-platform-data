# Khóa ký rotation: luân chuyển signing key an toàn trong hệ thống OAuth 2.0

Trong hệ thống OAuth 2.0, một **khóa ký (signing key)** có thể được Authorization Server sử dụng để ký **JWT access token**, **ID token theo OpenID Connect**, hoặc **phản hồi introspection dạng JWT** nếu triển khai profile tương ứng. Khóa ký cũng có thể do **OAuth client** nắm giữ để ký **client assertion** khi xác thực bằng `private_key_jwt`. Khóa này phải được thay thế theo vòng đời bảo mật mà không làm các bên xác minh đột ngột từ chối token còn hợp lệ.

Quy trình thay khóa ký được gọi là **signing-key rotation** hoặc **key rollover**. Nó bao gồm tạo khóa mới, phân phối khóa công khai, chọn khóa ký mới, duy trì khả năng xác minh chữ ký cũ trong một cửa sổ có kiểm soát, sau đó ngừng tin khóa cũ. Khi nghi ngờ khóa bị lộ, quy trình thay đổi: **ưu tiên chặn việc kẻ tấn công tiếp tục ký token giả**, thậm chí phải chấp nhận gián đoạn và vô hiệu hóa các token đã ký bằng khóa đó.

Bài **“Khóa ký rotation”**, thuộc chương **Rotation**, đặt vấn đề trong bối cảnh **opaque access token**: Resource Server thường **không xác minh chữ ký từ chuỗi opaque token** mà hỏi Authorization Server qua **Token Introspection (RFC 7662)**. Vì vậy cần phân biệt chính xác **khi nào key rotation ảnh hưởng tới một opaque token**, khi nào nó chỉ ảnh hưởng tới JWT/khóa client, và khi nào phải kết hợp với **thu hồi token, scope, audience, caching và fail closed**.

> **Ý chính:** Đổi signing key **không đồng nghĩa** đổi access token, refresh token hay trạng thái `active`. Với opaque reference token thông thường, key rotation của JWKS thậm chí **không trực tiếp thay đổi** cách Resource Server xác minh access token. Chỉ các thành phần **thực sự tạo hoặc xác minh chữ ký liên quan** mới bị tác động trực tiếp.

## 1. Khóa ký dùng để làm gì?

Trong mật mã bất đối xứng, bên phát hành giữ **private key** để ký; bên xác minh sử dụng **public key** đã được tin cậy để kiểm tra chữ ký.

```mermaid
flowchart LR
    AS["Authorization Server<br/>Private signing key"] -->|"Ký JWT"| T["JWT + signature"]
    T --> RS["Resource Server"]
    JWKS["JWKS tin cậy<br/>Public verification key"] --> RS
    RS --> V{"Chữ ký và claims<br/>đều hợp lệ?"}
    V -->|Có| P["Tiếp tục scope, audience,<br/>quyền tài nguyên"]
    V -->|Không| D["Từ chối token"]
```

Với thuật toán ký đối xứng như HMAC, bên tạo và bên kiểm tra chữ ký dùng **khóa bí mật chia sẻ**, nên không có public key để công bố qua JWKS theo cách bất đối xứng. Thiết kế có nhiều Resource Server thường ưu tiên mô hình bất đối xứng khi dùng JWT access token, vì không phải phân phát quyền ký token cho từng RS.

Các thuật ngữ quan trọng:

| Thuật ngữ | Vai trò |
| --- | --- |
| **Signing private key** | Khóa bí mật dùng tạo chữ ký cho JWT/assertion |
| **Verification public key** | Khóa công khai được bên nhận tin cậy dùng xác minh chữ ký |
| **`kid`** (*key ID*) | Định danh gợi ý khóa trong JWT header/JWK, hỗ trợ chọn khóa |
| **`alg`** | Thuật toán ký mà JWT công bố; verifier phải áp allowlist độc lập |
| **JWK** | Biểu diễn khóa JSON Web Key theo RFC 7517 |
| **JWKS** | JSON Web Key Set — tập JWK, thường dùng công bố khóa xác minh |
| **Issuer `iss`** | Bên phát hành token/assertion, gắn với tập khóa được tin cậy |
| **Key rotation/rollover** | Chuyển dần từ khóa A sang B theo chính sách |
| **Key revocation** | Ngừng tin khóa A, đôi khi phải làm khẩn cấp nếu compromise |

### 1.1. Khóa ký không phải khóa mã hóa

- **Ký số** chứng minh nguồn phát hành và tính toàn vẹn của dữ liệu đã ký.
- **Mã hóa** bảo vệ tính bí mật của nội dung, nếu hệ thống có sử dụng.
- **Opaque token** có thể đơn giản là chuỗi tham chiếu ngẫu nhiên, **không có JWT signature để RS xác minh**.
- Một định dạng opaque do AS triển khai có thể sử dụng HMAC, mã hóa hoặc authenticated encryption **nội bộ**. Nếu vậy, cần quản lý các khóa đó, nhưng không đồng nghĩa chúng là **JWT signing keys** mà RS lấy từ JWKS.

Phân biệt sai các loại khóa sẽ dẫn tới rotation sai đối tượng hoặc tạo gián đoạn không cần thiết.

## 2. Khóa nào cần rotation trong một hệ thống OAuth?

| Hiện vật/credential | Chủ sở hữu thông thường | Bên xác minh hoặc sử dụng | Liên hệ với opaque token |
| --- | --- | --- | --- |
| **Khóa ký JWT access token** | Authorization Server | RS xác minh JWT hoặc gateway | **Không bắt buộc có** nếu access token là opaque reference |
| **Khóa ký ID token OIDC** | OpenID Provider | OIDC client/Relying Party | Có thể ảnh hưởng login/SSO, không trực tiếp là opaque AT |
| **Khóa ký introspection JWT response** | AS | RS xác minh response JWT theo profile | Có nếu hỗ trợ signed introspection (RFC 9701) |
| **Khóa client `private_key_jwt`** | Confidential OAuth client | AS tại token/introspection endpoint nếu dùng profile | Ảnh hưởng khả năng client/RS xác thực khi hỏi/cấp token |
| **Khóa/cert mTLS** | Client hoặc RS | TLS peer/AS và đôi khi RS | Ảnh hưởng client authentication hoặc certificate-bound token |
| **Khóa DPoP** | Client giữ khóa | AS và RS xác minh DPoP proof | Ảnh hưởng sender-constrained token nếu có |
| **Khóa nội bộ MAC/encryption của opaque token** | AS/token service | AS hoặc storage/token-verification service | **Có thể ảnh hưởng trực tiếp** tới giải mã/tra cứu token nội bộ |
| **Khóa/HMAC của token cache fingerprint** | RS/gateway | Cache layer nội bộ | Khác hoàn toàn khóa ký JWT; cần quản lý vòng đời riêng |
| **Refresh token** | AS phát hành cho client | AS tại token endpoint | Refresh-token rotation là **đổi token**, không phải đổi signing key |

**Không có một “khóa ký của opaque token” chung theo tiêu chuẩn** mà mọi RS đều phải biết. Trước khi lên kế hoạch, cần xác định chính xác nơi nào đang **ký**, nơi nào đang **verify**, và thứ gì được cache hoặc lưu trữ.

### 2.1. Trường hợp phổ biến: opaque reference access token

Một token:

```text
opq_J3n8K...random-reference-value...
```

RS gửi token cho AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=opq_J3n8K...random-reference-value...&token_type_hint=access_token
```

AS trả:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
```

Ở mô hình này:

1. RS **không tải JWKS để tự verify access token opaque**.
2. AS quyết định trạng thái `active` từ dữ liệu/trạng thái có thẩm quyền.
3. HTTP introspection thông thường theo RFC 7662 **được bảo vệ bằng TLS và xác thực/ủy quyền caller**, không mặc định là JWT response có chữ ký.
4. Nếu AS thay **khóa ký JWT của mình**, access token opaque đang active **không tự hết hạn** trừ khi hệ thống còn phụ thuộc vào khóa đó ở một đường xử lý khác.
5. Nếu AS thay **khóa mã hóa/MAC nội bộ** của một opaque token tự chứa, nó phải giữ khả năng xác minh/giải mã token cũ còn hợp lệ hoặc chủ đích vô hiệu hóa chúng theo chính sách.

**Không bắt Resource Server tự parse opaque token để tìm `kid` hay `alg`.**

## 3. Các ngữ cảnh key rotation thực sự cần xử lý

### 3.1. JWT access token được ký

Nếu AS cấp JWT access token, RS cần kiểm tra chữ ký của token với **public key của đúng issuer** và các claims như `iss`, `aud`, `exp`. Khi AS chuyển từ key A sang B, RS phải có key B trước khi token ký bằng B được chấp nhận, đồng thời còn cần key A trong giai đoạn token ký bằng A chưa hết hạn.

### 3.2. JWT ID token trong OpenID Connect

Một ứng dụng web có thể dùng opaque access token để gọi API nhưng vẫn nhận **ID token dạng JWT** khi đăng nhập. AS/OP đổi khóa ký ID token có thể làm **login/callback validation** thất bại nếu client chưa cập nhật JWKS, mặc dù introspection của opaque access token vẫn hoạt động.

**ID token không phải access token**. Không dùng ID token để gọi RS chỉ vì nó có chữ ký hợp lệ.

### 3.3. Signed introspection response

**RFC 9701 — OAuth 2.0 Token Introspection with JWT Response** cho phép một profile trả kết quả introspection dạng JWT có bảo vệ thích hợp. Trong trường hợp đó, RS phải xác minh response JWT theo profile và trust policy. **AS signing-key rotation sẽ ảnh hưởng trực tiếp tới verifier của signed introspection response**.

Điều này **khác** response JSON truyền thống của RFC 7662 qua TLS. Không mô tả mọi introspection response như JWT được ký.

### 3.4. Client assertion và `private_key_jwt`

Một confidential client có thể ký JWT assertion bằng **private key của chính client** để xác thực với AS, theo RFC 7523 và profile được AS hỗ trợ. Khi client rotate khóa, AS cần chấp nhận **public key mới đã đăng ký**.

Đây là **key rotation ở chiều client → AS**, trong khi JWT access token signing key là **AS → RS**. Không được dùng chung runbook, khóa hoặc quyền truy cập một cách tùy tiện.

### 3.5. DPoP và mTLS-bound token

Khóa DPoP hoặc chứng chỉ mTLS có thể ràng buộc access token với người trình. Đổi khóa DPoP hoặc cert mTLS có thể yêu cầu **access token mới ràng buộc với khóa/chứng chỉ mới**. Đây là **sender key/certificate rotation**, không phải AS signing-key rollover, và không thể chỉ thay `kid` trong JWKS của AS để giải quyết.

## 4. JWT header, `kid` và JWKS hoạt động thế nào?

Ví dụ protected header của JWT:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "as-signing-key-2026-b"
}
```

Ví dụ payload của JWT access token theo profile phù hợp:

```json
{
  "iss": "https://auth.example",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "client_id": "sales-dashboard",
  "scope": "orders.read",
  "iat": 1893455700,
  "exp": 1893456000
}
```

`typ: "at+jwt"` là ví dụ profile JWT access token; verifier phải tuân theo loại token thực sự được triển khai. Không phải mọi JWT trong OAuth đều là access token.

AS có thể công bố JWKS chứa hai public keys:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "as-signing-key-2026-a",
      "use": "sig",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS_A",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "as-signing-key-2026-b",
      "use": "sig",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS_B",
      "e": "AQAB"
    }
  ]
}
```

Dữ liệu `n` ở trên là **placeholder, không phải khóa RSA hợp lệ**. Trong triển khai thật, public key phải được tạo bằng thư viện/thiết bị mật mã đáng tin; không tự tạo keypair thủ công từ mẫu JSON.

### 4.1. `kid` không phải chứng cứ xác thực

`kid` giúp xác định **ứng viên khóa** trong JWKS nhưng không tự chứng minh token đáng tin:

```text
JWT header kid = "as-signing-key-2026-b"
        |
        v
Chọn key B từ tập khóa đã tin cậy của issuer
        |
        v
Verify chữ ký bằng thuật toán được allowlist
        |
        v
Verify iss, aud, exp, profile, token type, scope và quyền
```

Một attacker cũng có thể tạo JWT header chứa `kid=B`. Nếu chữ ký không hợp lệ thì token phải bị từ chối, bất kể `kid` khớp.

**Không** lấy public key từ `jku` hoặc `x5u` do JWT lạ tự trỏ đến, trừ khi có policy đặc biệt được khóa chặt bằng trust registration. Tránh SSRF và key substitution. URL JWKS phải được **ràng buộc vào issuer tin cậy** trong cấu hình hoặc metadata đã được xác minh, không lấy tự do từ token.

### 4.2. Chữ ký hợp lệ không đồng nghĩa được cấp quyền

JWT được ký đúng bởi AS vẫn có thể:

- Hết hạn (`exp` đã qua).
- Có issuer sai.
- Có audience dành cho Billing, không phải Orders.
- Thiếu `orders.read`.
- Là ID token, không phải access token.
- Có subject không được xem một bản ghi cụ thể.
- Đã bị thu hồi nếu hệ thống có cơ chế trạng thái bổ sung.

**Signature validation là một bước**, không phải kết luận ALLOW toàn bộ request.

## 5. Vòng đời một signing key

Một mô hình hữu ích là:

```mermaid
stateDiagram-v2
    [*] --> Generated: Tạo khóa B
    Generated --> Registered: Đăng ký & bảo vệ private key
    Registered --> Published: Public key B có trong JWKS/trust
    Published --> Signing: AS bắt đầu ký bằng B
    Signing --> VerifyOnly: Ngừng ký mới, giữ verify token cũ
    VerifyOnly --> Retired: Token/assertion cũ hết hạn và cache an toàn
    Retired --> [*]
    Generated --> Destroyed: Hủy khóa chưa dùng
    Retired --> Destroyed: Hủy theo retention policy
```

Đây là **state machine vận hành**, không phải bộ trạng thái bắt buộc của OAuth/JWK. Trong một lần rollover, key A và B có thể ở hai trạng thái khác nhau:

```text
Key A: VERIFY_ONLY / RETIRING
Key B: SIGNING / ACTIVE
```

Điểm quan trọng là **thời điểm công bố public key B** và **thời điểm ngừng tin public key A**.

### 5.1. Vì sao phải publish B trước khi ký bằng B?

Nếu AS bắt đầu ký token bằng key B nhưng RS chỉ có key A, RS thấy `kid=B` và **không thể xác minh chữ ký**. Các request có thể thất bại 401 ngay dù AS cấp token đúng.

Trình tự an toàn:

1. Tạo keypair B.
2. Đưa **public key B** vào trust set/JWKS.
3. Chờ hoặc xác minh verifier ở các RS đã tải được B.
4. Chạy canary phát token/assertion ký B.
5. Mới chuyển toàn bộ AS signer sang B.

Không đăng private key B lên JWKS. JWKS chứa **public verification material**, không phải nơi lưu bí mật.

### 5.2. Vì sao không xóa A ngay khi bắt đầu dùng B?

Các JWT ký A có thể còn hạn:

```text
10:00:00  AS ký token T bằng A, TTL 10 phút
10:02:00  AS bắt đầu ký bằng B
10:03:00  RS nhận token T (kid=A) vẫn chưa hết hạn
10:10:00  Token T đạt exp
```

Nếu public key A bị xóa khỏi JWKS lúc **10:02**, các RS chưa cache A hoặc đã refresh JWKS có thể **không xác minh được token T** dù token chưa hết hạn. Điều này có thể là gián đoạn dự kiến hoặc lỗi triển khai, tùy quyết định bảo mật.

Nếu không có sự cố lộ khóa, nên giữ key A ở chế độ **verify-only** cho tới khi không còn token/assertion hợp lệ nào cần A, cộng biên độ cache và clock skew theo policy.

### 5.3. Hai cửa sổ cần phân biệt

- **Publish overlap**: giai đoạn A và B cùng xuất hiện trong JWKS/trust để verifier nhận biết cả hai.
- **Signing transition**: giai đoạn signer bắt đầu dùng B; không nên có nhiều signer chọn A/B ngẫu nhiên ngoài policy đã xác định.

Sau khi dừng ký A, **verification overlap** thường tiếp tục trong thời gian các JWT ký A còn hạn. Không nên giữ A mãi vì “có thể client nào đó chưa cập nhật”: phải có thống kê, deadline và cơ chế xử lý phụ thuộc cũ.

## 6. Runbook luân chuyển signing key định kỳ

Dưới đây là runbook tham khảo cho **AS ký JWT access token** hoặc **signed introspection JWT** bằng bất đối xứng và công bố JWKS.

### Bước 1 — Kiểm kê ảnh hưởng thực sự

Xác định:

- AS nào đang ký và **issuer `iss` chính xác**.
- Khóa nào đang được signer sử dụng, thuật toán và `kid` hiện tại.
- Những loại JWT được ký: access token, ID token, signed introspection response, logout token, assertion nội bộ nếu có.
- Các verifier: API gateway, RS, BFF, OIDC clients, job workers và vùng dự phòng.
- **Max token lifetime**, thời gian assertion tối đa, clock skew, thời gian cache JWKS, thời hạn của session/profile liên quan.
- Các ứng dụng **chỉ dùng opaque token**: chúng có thực sự verify chữ ký nào từ AS không, hay chỉ gọi introspection?
- Hệ thống có cơ chế revocation/denylist nào cần phối hợp hay không.

Không đụng tới các token/grant chưa liên quan chỉ vì đang thay khóa ký. Ngược lại, không bỏ sót một loại JWT ít dùng nhưng có TTL dài.

### Bước 2 — Tạo keypair B bằng công cụ đáng tin

Sinh khóa với thuật toán, kích thước, policy và cryptographic provider được tổ chức phê duyệt. Ưu tiên lưu private key trong **KMS/HSM** hoặc keystore bảo vệ, có ACL tối thiểu và audit.

Không:

- Tạo private key bằng chuỗi ngẫu nhiên tự chế hoặc timestamp.
- Commit private key vào Git hay Docker image.
- Gửi private key trong chat, incident ticket hoặc telemetry.
- Dùng chung private signing key giữa production và staging.
- Lặp lại `kid` của key A cho vật liệu khóa B.

Một record cấu hình khái niệm:

```yaml
issuer: https://auth.example
signing:
  current_kid: as-signing-key-2026-a
  next_kid: as-signing-key-2026-b
  algorithm: RS256
  private_key_ref: kms://prod/oauth/signing/as-signing-key-2026-b
  jwks_publication: https://auth.example/.well-known/jwks.json
```

Đây là **cấu hình minh họa**, không phải schema của một Authorization Server cụ thể.

### Bước 3 — Publish public key B

Đăng ký/công bố **JWK B** tại địa chỉ tin cậy và giữ JWK A. Kiểm tra:

- JWKS trả JSON có cấu trúc hợp lệ, chỉ chứa **public fields**.
- `kid` của A và B khác nhau, không có key collision.
- `kty`, `use`, `alg` và đường tin cậy tương thích verifier.
- Bản ghi DNS/TLS/metadata phục vụ JWKS đúng origin/issuer.
- Các node AS và CDN/cache trả cùng phiên bản tập khóa phù hợp.
- Không rút A trước thời hạn đã duyệt.

Nếu verifier sử dụng **metadata discovery** (ví dụ RFC 8414/OIDC discovery), URL JWKS được lấy từ metadata của **issuer đã được cấu hình tin cậy**. Không dựa vào một link tùy ý do token lạ đưa vào.

### Bước 4 — Chờ/kiểm tra propagation

Vì RS có thể cache JWKS trong vài phút, công bố B **không đồng nghĩa** tất cả verifier đã biết B ngay. Dùng một trong các cách:

- Chờ ít nhất khoảng thời gian cache thực tế theo chính sách.
- Gửi sự kiện refresh cache đáng tin cho RS/gateway.
- Kiểm tra canary verifier ở mỗi region/instance.
- Cho phép verifier refresh JWKS có giới hạn khi gặp `kid` mới, **không phát truy vấn vô hạn**.

Mục tiêu là chứng minh verifier có khả năng tìm và tin B **trước khi tăng tỉ lệ token ký bằng B**.

### Bước 5 — Canary ký bằng B

Phát hành một lượng nhỏ token/assertion bằng B trong môi trường/đường canary được kiểm soát. Kiểm tra:

- JWT có protected header `kid=B` và `alg` thuộc allowlist.
- Signature verify PASS ở những verifier mục tiêu.
- Issuer, audience, token type và thời hạn đúng hợp đồng.
- Scope và object-level authorization vẫn hoạt động.
- Không có lỗi `unknown kid` hoặc `invalid signature` bất thường.
- Cache JWKS phản ứng đúng khi thấy B.

Canary phải kiểm tra **hành vi verifier**, không chỉ việc AS có thể tự ký và verify token nó vừa tạo.

### Bước 6 — Chuyển AS signer sang B

Cập nhật cấu hình signer để token mới dùng B. Với nhiều replica AS, cần kiểm soát rollout, phiên bản cấu hình và metric tỷ lệ ký A/B. Nếu tồn tại rolling overlap có cả A lẫn B cùng ký, RS phải đang có **cả hai verification keys**.

Sau khi B ổn định, chuyển A sang **verify-only**: không ký token mới với A nhưng vẫn cho phép xác minh token cũ còn hạn theo policy.

### Bước 7 — Retire public key A đúng thời điểm

Chỉ gỡ A khi:

1. Không còn signer nào đang ký A.
2. Thời gian từ **token cuối cùng ký A** đã vượt **lifetime tối đa liên quan**.
3. Đã tính clock skew, thời gian truyền/queue và các verifier cache khác biệt.
4. Các hệ thống ít sử dụng và vùng dự phòng đã được kiểm tra.
5. Không có yêu cầu lưu khả năng verify các chứng từ/JWT lịch sử theo chính sách sản phẩm; nếu cần, cơ chế xác minh lưu trữ phải được thiết kế riêng, không nhất thiết giữ key trực tuyến vô hạn.
6. Có kế hoạch xử lý rollback đã được duyệt.

Kết thúc bằng **negative test**: token mới giả mạo hoặc ký bởi A sau ngày retire không được AS coi hợp lệ chỉ vì `kid=A` từng có trong JWKS. Với JWT ký A còn hạn và không phải compromise, việc retire A phải theo đúng deadline đã tính để tránh gián đoạn bất ngờ.

### Bước 8 — Thu hồi quyền dùng private key A

Khóa bí mật A phải được **disable/delete/retire** theo policy tại KMS/HSM, secrets manager hoặc keystore. Chỉ gỡ JWK A khỏi JWKS nhưng để private key A còn được một service không cần thiết dùng để ký sẽ tạo rủi ro.

Lưu audit metadata: owner, key version, operation ID, mốc publish/switch/retire, kiểm thử và người phê duyệt. **Không lưu private key hoặc raw JWT credential trong audit**.

## 7. Ví dụ timeline hoàn chỉnh

Giả sử AS phát hành JWT có lifetime tối đa **10 phút**, RS cache JWKS tối đa **2 phút**, chính sách cho phép clock skew **30 giây**, và không có token loại khác ký A có TTL dài hơn.

| Thời điểm | Hành động | Key A | Key B |
| --- | --- | --- | --- |
| 09:00 | Ban đầu | Ký + verify | Chưa công bố |
| 09:05 | Publish public key B | Ký + verify | Verify-ready |
| 09:08 | Đã xác minh RS thấy B | Ký + verify | Verify-ready |
| 09:10 | AS chuyển sang ký B | Ngừng ký mới, verify-only | Ký + verify |
| 09:20 | JWT ký A lần cuối về lý thuyết đã hết 10 phút | Kiểm tra thêm skew/cache | Ký + verify |
| Sau ngưỡng được duyệt | Retire A theo policy | Ngừng tin/thu hồi | Ký + verify |

Các con số trên **chỉ để minh họa**, không phải thời gian chuẩn. Trong thực tế, cần tính từ **thời điểm cuối thực sự có token ký A**, không phải thời điểm mong muốn trên kế hoạch, và phải xét các loại token dùng cùng signing key.

### 7.1. Công thức xác định thời điểm ngừng verify A

Một chính sách bảo thủ có thể viết:

```text
lastTokenSignedWithA = recordedLastSigningTime(A)
maxApplicableTokenTtl = maximumTtlAcrossAllTokenTypesUsingA
allowedClockSkew = configuredSmallSkew
deliveryOrQueueAllowance = approvedOperationalAllowance

earliestPlannedRetireA =
    lastTokenSignedWithA
    + maxApplicableTokenTtl
    + allowedClockSkew
    + deliveryOrQueueAllowance
```

Đây là mô hình tính deadline, **không phải điều khoản bắt buộc của RFC**. Các verifier có thể cache key A riêng, nhưng điều đó không có nghĩa AS nên giữ khóa A vô hạn. Nếu token lifetime không được biết/giới hạn, cần giải quyết lỗ hổng policy trước khi lên kế hoạch retire.

### 7.2. Khi nhiều AS replicas ký không đồng nhất

Giả sử một node AS đã chuyển B, nhưng một node khác vẫn ký A sau mốc `T_switch`. Nếu operator tính `lastTokenSignedWithA` bằng mốc config rollout thay vì sự kiện thực, key A có thể bị retire quá sớm.

Cần đo thực tế:

- Số token phát hành theo `kid` và instance.
- Thời điểm cuối phát hành bằng A.
- Lệch cấu hình giữa các node, vùng và failover.
- Loại token/TTL dài nhất còn sử dụng A.

## 8. JWKS caching: nguồn gây gián đoạn phổ biến nhất

Resource Server thường **cache JWKS** để tránh tải khóa công khai cho mọi request. Điều này hữu ích nhưng tạo ra những tình huống:

| Tình huống | Rủi ro | Hành vi mong muốn |
| --- | --- | --- |
| JWKS mới có B, verifier còn cache chỉ A | Token ký B bị từ chối | Publish trước; refresh cache có giới hạn |
| RS thấy `kid` chưa biết | Không có key để verify | Thử refresh JWKS từ issuer tin cậy theo throttle, nếu vẫn thiếu thì deny |
| JWKS endpoint tạm lỗi | Verifier không tải được key mới | Không tự tin token chưa verify; dùng cache key còn trong chính sách nếu an toàn |
| AS bỏ A trước khi token A hết hạn | Token còn hạn bị 401 | Giữ verify-only A đúng deadline |
| Key A bị compromise nhưng RS cache A lâu | Token giả ký A có thể được nhận | Emergency invalidation/denylist, giảm cache windows |
| Attacker gửi vô số `kid` ngẫu nhiên | RS liên tục fetch JWKS, gây DoS | Single-flight, rate limit, cooldown/negative caching phù hợp |
| JWKS của issuer X bị dùng cho issuer Y | Cross-issuer trust confusion | Namespace cache theo issuer và trust profile |
| `alg` do JWT chọn ngoài allowlist | Algorithm confusion/downgrade | Verifier áp allowlist cứng theo policy |

### 8.1. Không refresh JWKS mỗi khi gặp token lạ

Một attacker không có key hợp lệ có thể gửi hàng nghìn JWT với `kid` ngẫu nhiên. Nếu mỗi `kid` dẫn đến một HTTP fetch mới, hệ thống bị **JWKS refresh storm**.

Cần:

1. JWKS URI được cấu hình từ **issuer đáng tin**.
2. Giới hạn thời gian và kích thước HTTP response.
3. Dùng cache với TTL hợp lý và chính sách refresh.
4. Dùng **single-flight** để nhiều request đồng thời chia sẻ một lần fetch.
5. Rate-limit refresh khi `kid` lạ, có cooldown ngắn khi gặp nhiều miss.
6. Không sử dụng key từ host hoặc redirect không được tin cậy.
7. Nếu key vẫn không có hoặc chữ ký verify fail, **từ chối token**.

### 8.2. Cache JWKS khác cache introspection

| Cache | Dùng cho | Chứa gì? | Điều phải quản lý |
| --- | --- | --- | --- |
| **JWKS cache** | Xác minh JWT chữ ký | Các public keys theo issuer | Publish/switch/retire, `kid`, algorithm allowlist |
| **Introspection cache** | Kiểm tra opaque token | `active`, `aud`, `scope`, `exp` | TTL, revocation latency, context caller |
| **Token/client cache** | Tái sử dụng token đã cấp | Access/refresh token và hạn dự kiến | Expiration, refresh rotation, owner/context |
| **Object authorization cache** | Quyền trên bản ghi | Quan hệ user/tenant/resource | Invalidation khi quyền thay đổi |

**Đừng dùng TTL JWKS làm TTL của opaque token**, hoặc cho rằng cập nhật JWKS làm AS/RS xóa `active: true` trong introspection cache.

## 9. Xác minh JWT đúng cách khi khóa luân chuyển

Một pipeline tối thiểu đối với **JWT access token**:

```mermaid
flowchart TD
    A["Nhận JWT access token"] --> B{"Issuer/loại token từ cấu hình tin cậy?"}
    B -->|Không| X["Từ chối"]
    B -->|Có| C["Đọc protected header trong phạm vi hạn chế"]
    C --> D{"alg/kid/type có hợp đồng hợp lệ?"}
    D -->|Không| X
    D -->|Có| E["Chọn public key từ JWKS của đúng issuer"]
    E --> F{"Verify chữ ký thành công?"}
    F -->|Không| X
    F -->|Có| G{"iss, aud, exp, nbf, profile hợp lệ?"}
    G -->|Không| X
    G -->|Có| H{"scope và sender constraint hợp lệ?"}
    H -->|Không| X
    H -->|Có| I{"Principal có quyền với tài nguyên?"}
    I -->|Không| X
    I -->|Có| J["ALLOW"]
```

**Không xem JSON payload đã decode là claims đáng tin trước khi verify chữ ký**. Không kiểm tra issuer bằng cách chỉ nhìn hostname từ JWT mà dùng nó làm JWKS URL.

### 9.1. Pseudocode verifier

```text
function verifyJwtAccessToken(jwt, resourcePolicy):
    if jwt exceeds configured size:
        return DENY

    protectedHeader = parseHeaderWithLimits(jwt)
    if protectedHeader.alg not in resourcePolicy.allowedAlgorithms:
        return DENY
    if protectedHeader.kid missing or malformed under local profile:
        return DENY

    issuerProfile = trustedIssuerConfiguration(resourcePolicy.issuer)
    if issuerProfile absent:
        return DENY

    publicKey = trustedJwksCache.find(
        issuer = issuerProfile.issuerId,
        kid = protectedHeader.kid,
        alg = protectedHeader.alg
    )

    if publicKey absent:
        trustedJwksCache.refreshOnceWithinRateLimit(issuerProfile)
        publicKey = trustedJwksCache.find(...)

    if publicKey absent:
        return DENY

    claims = libraryVerifySignatureAndDecode(jwt, publicKey)
    if signature invalid:
        return DENY

    if claims.iss != issuerProfile.expectedIssuer:
        return DENY
    if resourcePolicy.expectedAudience not in claims.aud:
        return DENY
    if tokenExpiredOrNotYetValid(claims, trustedClock):
        return DENY
    if wrongTokenTypeOrProfile(claims, protectedHeader):
        return DENY
    if !scopesContainRequiredAction(claims.scope, resourcePolicy):
        return DENY

    return CONTINUE_TO_PRINCIPAL_TENANT_AND_OBJECT_AUTHORIZATION
```

Đây là **pseudocode**, không thay thế thư viện JWT/JWS được kiểm thử. Với token có nhiều audience, parser phải hỗ trợ định dạng `aud` phù hợp và so khớp **định danh nguyên vẹn**, không prefix. Khi profile cho phép thiếu `kid` trong tình huống đặc biệt, verifier cần cơ chế chọn khóa tin cậy tương đương; không tự động “thử mọi khóa cho đến khi chữ ký đúng” như một chính sách chung không được kiểm soát.

### 9.2. Các rủi ro thuật toán phải chặn

- Không chấp nhận `alg: "none"` cho JWT cần chữ ký.
- Không tự chuyển giữa **HMAC và RSA/EC** chỉ vì header khai thuật toán khác.
- Không dùng một public key RSA như HMAC secret do thuật toán nhầm lẫn.
- Không tự tin `jwk`/`jku`/`x5u` do JWT cung cấp để làm nguồn trust.
- Không dùng cùng một key/trust policy cho những token **khác mục đích** nếu profile yêu cầu phân tách.
- Không bỏ qua issuer/audience/typ sau khi verify chữ ký.
- Không chấp nhận khóa đã bị retire/compromised chỉ vì client gửi `kid` trùng.

Thực hành này gắn với **RFC 8725 — JSON Web Token Best Current Practices**.

## 10. Rotation khi nghi ngờ private signing key bị lộ

**Periodic rotation** và **emergency rotation** có mục tiêu khác nhau.

Nếu **private key A đã bị lộ**, attacker có thể ký JWT mới có chữ ký hợp lệ với key A. Giữ A ở trạng thái verify-only tới hết lifetime của những token đã cấp có thể khiến **token giả** vẫn qua chữ ký. Trong trường hợp này, **không được giữ overlap thông thường chỉ vì muốn tránh gián đoạn**.

Một response plan:

1. **Xác định compromise**: key ID, issuer, môi trường, loại token bị ảnh hưởng, thời gian phát hiện.
2. **Ngừng ký với A ngay**; chặn mọi workload còn khả năng sử dụng private key A.
3. **Sinh B bằng hạ tầng tin cậy độc lập**, bảo vệ private key ở KMS/HSM, đăng public key B.
4. **Gỡ/deny key A** trên các verifier theo khả năng, vô hiệu hóa cache JWKS cũ và đẩy cấu hình khẩn cấp.
5. **Đánh giá token đã ký A**: token hợp lệ lẫn token có thể bị giả mạo đều có thể không phân biệt chỉ bằng chữ ký, nên có thể phải yêu cầu cấp token mới.
6. **Xem xét thu hồi/denylist/grant state** và session, tùy loại token và khả năng AS/RS.
7. **Đo thời gian mọi RS/RP ngừng chấp nhận A**; không coi đổi cấu hình trên một node là đủ.
8. **Thông báo và điều tra** theo quy trình sự cố, giữ audit metadata không chứa key/credential.
9. **Không rollback về A đã bị compromise** khi xảy ra lỗi, kể cả nếu việc chuyển B gây gián đoạn.

### 10.1. Nếu RS đã cache A thì sao?

Việc AS xóa A khỏi JWKS **không đảm bảo verifier đã cache A lập tức loại bỏ key A**. Một số thư viện có thể dùng cached key tới TTL hoặc lâu hơn theo cấu hình.

Do đó cần có **khả năng thu hồi trust** tại RS/gateway: đẩy key denylist hoặc cấu hình loại bỏ A, invalidation cache, tăng tần suất refresh có kiểm soát và chặn key compromised cho đến khi các node đã đồng bộ.

Nếu không có cơ chế hạ tầng để loại bỏ key bị lộ nhanh, đó là **rủi ro kiến trúc cần nhận diện trước** chứ không phải chờ đến lúc xảy ra sự cố mới xử lý.

### 10.2. Khóa ký bị lộ khác access token bị lộ

| Sự cố | Đối tượng bị lộ | Biện pháp trọng tâm |
| --- | --- | --- |
| **Một Bearer access token bị lộ** | Chuỗi token cụ thể | Revoke token/grant, giảm hiệu lực cache, bảo vệ nguồn rò rỉ |
| **Private signing key AS bị lộ** | Khả năng tạo token giả cho issuer/profile | Rotate/revoke key, chặn verify key cũ, đánh giá tất cả token ký bằng A |
| **Private key `private_key_jwt` của client bị lộ** | Khả năng tạo assertion giả để xác thực client | Disable client verification key cũ ở AS, cấp khóa mới, điều tra token có thể đã xin |
| **DPoP key bị lộ** | Khả năng tạo proof ràng buộc khóa | Cấp token mới theo key mới, revoke token cũ, xử lý trust |
| **Opaque token MAC/encryption key bị lộ** | Khả năng giả mạo/đọc token tùy thiết kế | Rotate internal key, ngừng accept key cũ, thu hồi token liên quan nếu cần |

Mức độ và phạm vi ảnh hưởng của một signing-key compromise có thể **rộng hơn nhiều** so với rò rỉ một access token.

## 11. Trường hợp opaque token dùng HMAC/encryption nội bộ

Một token “opaque” đối với RS **không bắt buộc** là reference token thuần ngẫu nhiên. AS có thể dùng một định dạng nội bộ có MAC/AEAD hoặc ký một cấu trúc mà RS không được phép parse.

Ví dụ kiến trúc khái niệm:

```text
Opaque token presented to RS
          |
          v
AS internal parser
          |
          +-- key version A -> verify/decrypt legacy token
          |
          +-- key version B -> verify/decrypt new token
          |
          v
Check token state / exp / revocation / grant
          |
          v
Introspection response: active + metadata
```

Với mô hình đó, rotation khóa **có thể trực tiếp ảnh hưởng tới token còn hạn**, nhưng cơ chế là **nội bộ AS**. RS không tự lấy JWKS rồi tìm key của chuỗi opaque.

### 11.1. Migration với nhiều key version

Một runbook nội bộ:

1. Tạo key B trong KMS/HSM và phân phối tới các node AS.
2. Đảm bảo AS biết **verify/decrypt token A và B** theo format/version đã thiết kế.
3. Chuyển **phát hành token mới** sang key B.
4. Giữ khả năng verify/decrypt token A trong cửa sổ cần thiết nếu A chưa compromise.
5. Ràng buộc thời hạn chấp nhận A với expiration tối đa của token cũ.
6. Thu hồi/retire A và kiểm tra mọi AS node từ chối token dùng A sau cutoff.
7. Nếu A compromise, có thể phải **vô hiệu hóa token legacy ngay** và yêu cầu cấp lại.

Việc gắn key version vào opaque token là **chi tiết implementation**: không biến nó thành trường mà RS có quyền suy luận hoặc gửi về để quyết định. Dùng **authenticated integrity** và kiểm soát chặt kích thước/parser để tránh các kiểu tấn công vào định dạng token.

### 11.2. Trường hợp lưu token dưới dạng HMAC/hash

Một hệ thống có thể chỉ lưu **hash/HMAC của opaque token** trong database để tránh lưu raw Bearer credential.

Nếu key HMAC dùng tạo lookup key bị rotation, cần thiết kế đường tra cứu legacy:

```text
Token T -> HMAC(key A, T) -> record cũ
Token T -> HMAC(key B, T) -> record mới
```

Không được tự động xóa key A trước khi bản ghi còn hạn được migrate hoặc expired, nếu điều đó làm AS **không thể tìm token đang hợp lệ**. Nếu chuyển sang tra nhiều key version tạm thời, phải giới hạn thời gian và giám sát. Với rò rỉ key HMAC, đánh giá threat model riêng: nó **không giống** lộ private key ký JWT của AS.

### 11.3. Không trộn khóa

Không dùng cùng bí mật cho:

- HMAC lookup token database.
- Signing key JWT.
- Token encryption/AEAD.
- Cache fingerprint HMAC.
- Client secret.

Phân tách theo mục đích và môi trường giúp giới hạn phạm vi sự cố, giảm lỗi rotation chéo và đơn giản hóa quyền truy cập.

## 12. Signed introspection response: điểm giao giữa rotation và opaque token

Nếu RS dùng RFC 7662 JSON response qua TLS, nó thường xác minh **nguồn AS qua TLS, endpoint cấu hình và caller authentication**, rồi xét `active` và metadata.

Nếu triển khai **RFC 9701**, AS có thể trả introspection response dạng JWT theo profile. Khi đó RS cần thêm **signature verification và các claims/protection được profile yêu cầu**.

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant JWKS as JWKS/Trusted Keys
    RS->>AS: Introspect opaque token
    AS->>AS: Tra cứu trạng thái token và policy
    AS->>AS: Ký response JWT bằng key B
    AS-->>RS: Signed JWT introspection response
    RS->>JWKS: Lấy/cached public key B của AS
    JWKS-->>RS: Key B
    RS->>RS: Verify JWT response + profile/issuer/audience/time
    RS->>RS: Đọc active, scope, aud từ metadata đáng tin
    RS->>RS: Kiểm tra quyền request
```

Ở đây, một **opaque access token vẫn opaque**, nhưng **response introspection có thể là JWT**. Khi rotate AS key, RS cần sẵn public key mới để verify **response**.

### 12.1. Những ranh giới không được nhầm

- `active` trong response không được tin nếu **JWT response chưa được verify** theo profile khi hệ thống chọn signed introspection.
- Với JSON response truyền thống, không bắt buộc tự thêm kiểm tra chữ ký JWT không tồn tại.
- `aud` của **response JWT** xác định bên nhận response theo profile, còn `aud` của **access token được introspect** xác định Resource Server mà token dành cho. **Hai lớp audience có thể khác nhau** và phải được xác minh đúng mục đích.
- Cache signed introspection response có **expiration/replay/trust policy của response** và **TTL trạng thái access token**; không đồng nhất hai mốc.
- Một signed response đã verify nhưng chứa `active: false` vẫn yêu cầu RS **từ chối access token**.
- Một signed response có `active: true` cũng không thay thế kiểm tra access-token scope, audience và quyền đối tượng.

### 12.2. Nếu AS công bố nhiều signing keys

Verifier của signed introspection response cũng cần:

- Public key B sẵn sàng trước khi AS ký B.
- Phân tách issuer và kiểu token/response phù hợp.
- Cache JWKS đúng vòng đời.
- Kiểm tra JWT signature và response profile trước khi đọc metadata.
- Không giữ key A lâu quá mức khi compromise.
- Đo lỗi signature/unknown `kid` riêng với lỗi `active: false`.

## 13. Rotation khóa của OAuth client với `private_key_jwt`

Trong client authentication bằng JWT assertion, **client giữ private key**, AS xác minh bằng public key mà client đã đăng ký.

Ví dụ header assertion:

```json
{
  "alg": "RS256",
  "kid": "reporting-client-key-b",
  "typ": "JWT"
}
```

Ví dụ claims minh họa:

```json
{
  "iss": "reporting-service",
  "sub": "reporting-service",
  "aud": "https://auth.example/oauth2/token",
  "iat": 1893455700,
  "exp": 1893455760,
  "jti": "unique-random-assertion-id"
}
```

Cần kiểm tra theo **RFC 7523/profile và AS policy**; ví dụ `aud` phải trỏ đúng AS token endpoint hay định danh được AS cho phép, không phải audience của Orders API.

Runbook:

1. Client tạo private/public keypair B.
2. Client đăng **public key B** vào trust registration/JWKS đã được AS liên kết với client ID.
3. Đợi AS nhận B (cache/metadata propagation).
4. Client thử ký assertion B và gọi endpoint qua canary.
5. Chuyển workload ký B; giữ verify A trong overlap có hạn nếu chính sách AS hỗ trợ.
6. Không cho client ký mới bằng A.
7. Sau khi assertion ký A hết hạn và workload đã chuyển, gỡ A khỏi trust.
8. Kiểm thử ký A sau cutoff bị từ chối, ký B hợp lệ được chấp nhận.

**Không dùng JWKS của AS để xác minh private_key_jwt client assertion** trừ khi kiến trúc cụ thể đăng ký đúng nguồn khóa; bên ký assertion là client, nên AS phải biết **khóa của client đó**.

### 13.1. Tác động tới opaque access token

Nếu client đổi key B và AS chấp nhận, client có thể **xin opaque access token mới** bằng client authentication. Access token opaque **đã cấp** không tự inactive chỉ vì khóa client A ngừng được dùng, trừ khi AS/grant policy quy định thu hồi.

Nếu key A bị lộ, attacker có thể đã dùng assertion để xin token. Do đó incident response phải xem xét **các access/refresh token và grant đã được cấp nhờ A**, không chỉ gỡ public key A.

## 14. Đừng nhầm khóa ký rotation với refresh token rotation

Hai quy trình khác nhau:

| Khía cạnh | Signing-key rotation | Refresh-token rotation |
| --- | --- | --- |
| Thứ được thay | Khóa ký/verify hoặc internal cryptographic key | **Chuỗi refresh token** do AS cấp |
| Mục tiêu chính | Giới hạn tuổi thọ khóa, thay trust material, ứng phó compromise | Giảm replay/reuse refresh token, quản lý token family |
| Bên xác minh | RS/RP/AS, tùy bên sở hữu signing key | AS |
| Overlap | A và B có thể cùng verify trong cửa sổ có hạn | RT cũ thường bị vô hiệu sau khi dùng trong rotation |
| Cache liên quan | JWKS/trust cache | Token store, session/grant state |
| Kết quả với opaque access token | Có thể không trực tiếp tác động | Có thể làm client lấy access token mới |
| Quyết định revoke | Key trust policy, có thể ảnh hưởng nhiều token | AS token family/grant policy |

Không dùng cách “giữ RT1 hoạt động để overlap RT2” như mặc định signing-key rollout; điều đó có thể làm vô hiệu mục tiêu phát hiện reuse của refresh-token rotation. Ngược lại, việc JWKS có cả A và B trong một giai đoạn là **bình thường** với key rollover định kỳ.

## 15. Tính đúng đắn khi có nhiều issuer và nhiều Resource Server

Một tổ chức có thể có:

```text
AS-A issuer = https://auth-a.example
AS-B issuer = https://auth-b.example

Orders RS audience = https://api.orders.example
Billing RS audience = https://api.billing.example
```

Sai lầm nghiêm trọng là có một cache keys chung theo `kid`:

```text
cache["key-1"] = publicKey
```

Nếu hai AS đều dùng `kid="key-1"`, verifier có thể chọn **khóa của issuer sai**.

Một khóa cache phù hợp hơn:

```text
cacheKey = (
    trustedIssuerId,
    jwksTrustProfile,
    kid,
    permittedAlgorithm
)
```

Đây là biểu diễn khái niệm, không bắt buộc cấu trúc thực tế. Điều quan trọng là **key trust được namespace theo issuer và token profile**, không chỉ `kid`.

### 15.1. Multi-audience vẫn cần exact matching

Token ký hợp lệ bởi AS-A có thể có:

```json
{
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

Orders RS chỉ được tiếp tục authorization nếu đúng audience Orders, có scope cần thiết, còn hạn và đủ quyền bản ghi. **Signing-key rotation không cho phép bỏ qua audience**, kể cả lúc verifier tạm chấp nhận cả A và B.

### 15.2. Gateway và backend phải cùng policy

Nếu gateway xác minh JWT chữ ký, backend không nên tin `X-Verified-User` do client trực tiếp gửi. Cần trust boundary: gateway xóa header giả, backend xác thực nguồn gateway hoặc dùng token nội bộ đáng tin và chặn đường bypass.

Nếu backend tự introspect opaque token thay vì verify JWT, JWKS rotation ở gateway **không đồng nghĩa** backend có thể tự bỏ token validation.

## 16. Runbook triển khai dưới dạng pseudocode

Giả sử hệ thống hỗ trợ cả hai public keys A/B trong JWKS và tất cả verifier có thể refresh.

```text
function rotateAsSigningKey(issuer, keyA):
    assert authorizedChangeOwner()
    assert allVerifierProfilesAndTokenTypesInventoried()

    keyB = kms.generateNewApprovedAsymmetricSigningKey()
    registry.registerPrivateKeyReference(issuer, keyB)
    registry.publishPublicJwk(issuer, keyB, uniqueKid = true)

    assert jwksIsPublicOnlyAndIssuerBound()
    assert verifiersCanDiscoverKeyBAcrossRegions()

    canary = asIssuer.issueTestToken(signer = keyB)
    assert everyRequiredVerifierValidates(canary)
    assert tokenClaimsAndAuthorizationAreCorrect(canary)

    asIssuer.switchSigningTo(keyB)
    metrics.observeSignatureAndKidErrors()

    if abnormalFailure:
        stopRollout()
        if keyA is NOT compromised and policy allows:
            rollbackSigningToAWhileBothKeysTrusted()
        else:
            continueSafeRecoveryWithKeyBOrFreshKeyC()
        return NOT_COMPLETED

    assert noSignerStillSignsWith(keyA)
    lastA = audit.lastObservedSigningTime(keyA)
    deadlineA = computeRetirementDeadline(
        lastA,
        longestRelevantTokenLifetime,
        allowedSmallClockSkew,
        operationalPropagationAllowance
    )

    afterPolicyDeadline(deadlineA):
        registry.unpublishPublicJwk(issuer, keyA)
        verifierFleet.invalidateTrustForKey(issuer, keyA)
        kms.disablePrivateSigningKey(keyA)
        assert keyARejectedAccordingToPolicy()
        audit.recordMetadataOnly()

    return COMPLETED
```

**Đây là pseudocode runbook**, không phải cách chạy rotation thực tế trong một function đồng bộ. Trong triển khai production cần operation ID, trạng thái bền vững, bảo vệ concurrent rotations, canary, rollback policy và các bước phê duyệt.

### 16.1. Nếu rotation controller bị lỗi giữa chừng

Có thể xảy ra:

- B đã được tạo nhưng chưa publish JWKS.
- JWKS đã có B nhưng signer vẫn ký A.
- Signer đã ký B nhưng một số verifier còn cache cũ.
- Node AS dự phòng vẫn ký A sau deadline.
- Khóa A đã bị unpublish nhưng job xử lý JWT lịch sử vẫn cần verify A.

Automation cần **idempotency**, trạng thái step có thể resume, quan sát phiên bản key và rollback phù hợp. Không tạo thêm vô hạn key B/C khi retry sau lỗi mạng.

### 16.2. Khi không thể rollback

Với compromise của A, rollback signer về A dù B gặp lỗi là **không an toàn**. Có thể cần:

- Dừng phát hành token mới trong phạm vi bị ảnh hưởng.
- Khôi phục trust và signer bằng key C mới được tạo trên hạ tầng sạch.
- Yêu cầu reauthentication/reauthorization và cấp token mới.
- Chặn key A tại RS/RP bằng cơ chế khẩn cấp.
- Chấp nhận và truyền thông gián đoạn có kiểm soát thay vì cho phép token giả.

## 17. Tình huống tổng hợp: hệ thống dùng opaque token, JWT ID token và signed introspection

Một ứng dụng dùng:

- **Opaque access token** để gọi Orders API.
- **JWT ID token** để hoàn thành OpenID Connect login tại BFF.
- **Signed introspection response** giữa AS và Orders RS theo RFC 9701.
- **Private-key JWT client assertion** để BFF xác thực khi đổi code/lấy token.

Có **ít nhất hai nhóm khóa ký độc lập**:

1. **AS signing keys** để ký ID token và signed introspection response nếu cùng một key policy; có thể dùng các key khác theo profile.
2. **BFF client assertion keys** để BFF ký `private_key_jwt`.

Khi **AS rotate key A → B**:

- BFF phải verify được **ID token** ký B.
- Orders RS phải verify được **signed introspection response** ký B.
- Opaque access token cũ **không tự trở thành inactive** chỉ vì AS đổi JWT signing key.
- Nếu introspection response là JSON RFC 7662 thông thường, RS chỉ cần trust TLS/caller authentication và metadata theo contract; **không cần cố verify JWT không tồn tại**.
- JWKS cache BFF và RS có thể có TTL khác nhau; phải kiểm thử cả hai.

Khi **BFF rotate client assertion key X → Y**:

- AS phải đăng ký/tin public key Y của BFF.
- BFF ký assertion bằng private key Y.
- Việc này không phải lý do để Orders RS thay public key của AS.
- Cần xem xét các token đã cấp nếu X bị lộ, nhưng không tự coi mỗi opaque token cũ là inactive nếu AS chưa đổi trạng thái.

### 17.1. Ví dụ lỗi gián đoạn hai đường độc lập

```text
09:00 AS publish key B
09:02 AS bắt đầu ký ID token + introspection JWT bằng B

BFF JWKS cache: đã nhận B  -> login hoạt động.
RS JWKS cache: chỉ có A    -> signed introspection verify fail.

Hệ quả:
  Người dùng đăng nhập thành công,
  nhưng Orders API không thể xác minh phản hồi introspection.
```

RS phải **từ chối request khi không verify được response JWT**, không bỏ qua chữ ký để phục vụ người dùng. Cách phòng lỗi là publish B sớm, kiểm tra propagation/canary ở mọi verifier và chỉ switch khi các đường quan trọng đã sẵn sàng.

## 18. Ma trận kiểm thử signing-key rotation

| Test case | Kết quả mong đợi |
| --- | --- |
| Ban đầu AS ký bằng A, RS đã tin A | JWT A hợp lệ và đúng claims được chấp nhận |
| Publish public key B nhưng AS vẫn ký A | JWT A vẫn verify; B đã discover được |
| AS ký JWT canary bằng B | Verifier tin B và kiểm tra đầy đủ claims |
| `kid=B` nhưng chữ ký sai | Từ chối |
| `kid` không tồn tại trong JWKS tin cậy | Refresh có giới hạn; vẫn thiếu thì từ chối |
| `kid` bị đặt là chuỗi URL gây tải host lạ | Không fetch URL do token cung cấp |
| Token có `alg=none` | Từ chối |
| JWT đổi RS256 thành HS256 trái policy | Từ chối algorithm confusion |
| JWT ký đúng nhưng issuer sai | Từ chối |
| JWT ký đúng nhưng audience Billing gửi Orders | Từ chối |
| JWT ký đúng, aud đúng nhưng thiếu scope | Từ chối thao tác |
| JWT ký đúng, đủ scope nhưng sai tenant/owner | Từ chối tài nguyên |
| JWT A còn hạn khi B bắt đầu ký | A vẫn verify trong overlap định kỳ |
| Token A hết hạn, A được retire theo policy | Không còn phụ thuộc A; token cũ bị từ chối |
| Một AS replica còn ký A sau switch | Metrics phát hiện; không retire sớm |
| JWKS CDN/region thiếu B | Canary phát hiện propagation failure |
| RS cache JWKS chỉ A, gặp B | Refresh theo bounded policy, không fail open |
| 10.000 JWT có `kid` ngẫu nhiên | Single-flight/rate limit chống refresh storm |
| Hai issuer cùng dùng `kid="key-1"` | Cache namespace đúng issuer, không dùng chéo khóa |
| Attacker đưa `jku` trỏ host lạ | Không tải khóa từ URL không đăng ký |
| Public JWKS lộ private key | Security test phát hiện lỗi nghiêm trọng |
| KMS/HSM private key B không có quyền phù hợp | Ký bị chặn; không fallback sang key compromise |
| Key A bị lộ trong khi có token còn hạn | Emergency key deny/invalidation, không giữ overlap thường |
| Verifier cache key A sau emergency revoke | Cơ chế trust invalidation chặn A theo SLO |
| Rotation controller crash sau publish B | Retry idempotent, không tạo key tràn lan |
| AS JWT signing key đổi, opaque reference token còn active | RS vẫn introspect opaque đúng contract |
| RS cố parse opaque token lấy `kid` | Kiểm thử phát hiện thiết kế sai |
| Opaque token HMAC/AEAD key A đổi sang B | AS xử lý token legacy đúng policy, không dùng khóa sai |
| HMAC lookup key rotate, record legacy chưa migrate | Lookup/revoke/expiry không mất tính nhất quán |
| RFC 7662 response HTTP JSON không ký | RS xác minh TLS/caller và `active`; không áp JWT verify giả |
| RFC 9701 signed introspection chuyển ký B | RS verify response B và chỉ sau đó tin metadata |
| Signed introspection response signature sai | RS fail closed, không dùng `active: true` |
| Signed introspection response `active: false` | RS từ chối access token dù chữ ký response đúng |
| Client `private_key_jwt` chuyển từ X sang Y | AS tin public key Y; assertion Y được chấp nhận |
| Client `private_key_jwt` assertion dùng X sau cutoff | AS từ chối theo policy |
| Client key X bị compromise và attacker đã xin opaque token | Điều tra/revoke token/grant liên quan |
| DPoP token bind key X được trình với key Y | RS từ chối khi binding không khớp |
| Rotation B làm JWT verify đúng nhưng policy API từ chối | Không biến signature validation thành ALLOW |
| Cache introspection active quá hạn `exp` | RS từ chối và cảnh báo TTL bug |
| AS outage, RS chưa biết key B | RS không tự cho phép JWT chưa verify |
| AS outage, opaque token không có cache trạng thái tin cậy | RS fail closed |
| Rollback về A chưa compromise trong overlap | Chỉ khi policy cho phép và verifier còn tin A |
| Rollback về A đã compromise | Bị quy trình chặn |
| Multi-region sau retire A | Không instance nào tiếp tục nhận A ngoài policy |

Kiểm thử phải bao gồm cả **JWT validation path** và **opaque introspection path** nếu hệ thống triển khai song song. Chỉ kiểm tra “JWKS có key B” là chưa đủ để chứng minh BFF, Resource Server và gateway thật sự xác minh được token theo đúng policy.

## 19. Observability và phản ứng vận hành

Các chỉ số nên có:

- **Số lượng token/assertion được ký theo `kid` và issuer**, không dùng raw JWT làm label.
- **Thời điểm phát hành cuối cùng bằng key A** trên mọi signer/region.
- **Tỷ lệ unknown `kid` và signature verification failure** theo verifier/issuer.
- **JWKS cache age, hit/miss, refresh count, rate-limit events**.
- **JWKS propagation delay** giữa publish và verifier nhìn thấy B.
- **Latency của token endpoint và signed introspection**, tách với lỗi access token inactive.
- **Tỷ lệ JWT reject do issuer/audience/exp/scope** để phân biệt với signature errors.
- **Số verifier vẫn chấp nhận key A sau cutoff**, cảnh báo ngay nếu đã compromise.
- **Số opaque token introspection `active: false`** và revoke-to-deny latency riêng.
- **KMS signing error, unauthorized key access và key version usage**.
- **Mismatch giữa current signer key và JWKS published keys**.
- **Những token/client/profile có lifetime lớn nhất** khiến key A chưa thể retire.

Audit ghi **key ID, operation ID, actor, approval, timestamps và trạng thái**, không ghi private key, client secret, raw access token hay refresh token.

### 19.1. Phân loại lỗi để không xử lý nhầm

| Triệu chứng | Khả năng | Hướng xử lý |
| --- | --- | --- |
| Nhiều JWT 401 ngay sau AS switch B | Verifier chưa thấy public key B | Kiểm tra JWKS/cache/canary, không tắt signature verification |
| Một số region lỗi, region khác OK | JWKS propagation hoặc cấu hình lệch | So version và cache TTL từng region |
| JWT A cũ bị từ chối trước `exp` | Key A bị retire sớm hoặc token có lỗi khác | Kiểm tra policy/last-signing deadline |
| Token ký sai `alg` | Signer/verifier profile lệch | Kiểm tra allowlist và rollout; không nới algorithm tùy tiện |
| Opaque token introspection vẫn `active: true` | JWKS rotation không tự revoke token | Xác minh trạng thái/grant nếu cần revoke |
| RFC 9701 response verify fail | Signed introspection dùng key mới/claim sai | Kiểm tra JWT response verifier và trust |
| RFC 7662 JSON introspection HTTP 401 | Credential caller RS sai | Xử lý client authentication, không kết luận token inactive |
| Hàng nghìn `kid` lạ | Token giả hoặc DoS | Rate-limit refresh, bounded cache miss |
| Private key A bị nghi lộ | Key compromise | Emergency revoke trust, đánh giá token ký A |
| KMS không ký được với B | Quyền/môi trường key sai | Khôi phục hạ tầng an toàn, không rollback về key bị lộ |

## 20. Checklist triển khai signing-key rotation

1. **Xác định khóa thực sự được sử dụng:** JWT access token, ID token, signed introspection, client assertion hay opaque internal MAC/encryption?
2. **Xác định chủ sở hữu khóa và verifier:** AS→RS, AS→OIDC client hay client→AS; không dùng nhầm JWKS.
3. **Kiểm kê mọi issuer, token type và TTL:** tính deadline từ thời điểm ký A cuối và lifetime dài nhất.
4. **Tạo key B an toàn:** thuật toán được phê duyệt, KMS/HSM, ACL tối thiểu, private key không vào JWKS.
5. **Dùng `kid` riêng và namespace issuer:** không dựa vào `kid` làm bằng chứng xác thực.
6. **Công bố public key B trước khi ký B:** kiểm tra JWKS và cache propagation ở mọi verifier.
7. **Canary end-to-end:** verify signature **và** issuer/audience/exp/scope/quyền dữ liệu.
8. **Chuyển signer có kiểm soát:** theo dõi node còn dùng A, không tính retire dựa trên lịch dự kiến.
9. **Giữ verify-only A có hạn khi rotation định kỳ:** không xóa sớm, cũng không kéo dài vô hạn.
10. **Compromise là ngoại lệ:** chặn A khẩn cấp, invalidate verifier cache và đánh giá token đã ký.
11. **Không nhầm JWKS cache với introspection cache:** hai nguồn dữ liệu và TTL khác nhau.
12. **Opaque token không tự parse:** RS tra introspection hoặc lookup trạng thái đáng tin, không đọc `kid` từ chuỗi opaque.
13. **Signed introspection nếu có:** verify response JWT trước khi tin `active`; kiểm tra audience của response và token đúng mục đích.
14. **Client `private_key_jwt` riêng:** AS đăng ký public key của client; không dùng AS signing key để suy thay.
15. **Quản lý DPoP/mTLS sender binding riêng:** chuyển key/cert có thể cần token mới ràng buộc với khóa mới.
16. **Bảo vệ trước JWKS DoS và key substitution:** issuer allowlist, bounded refresh, không fetch `jku` tùy ý.
17. **Phân biệt rotate và revoke:** signing-key rollover không tự thu hồi access/refresh token, session hay grant.
18. **Thử nghiệm sự cố và rollback:** key chưa lộ có thể rollback theo policy; key đã lộ tuyệt đối không bật lại.
19. **Giám sát phân tán:** signer usage, signature failures, cache age, cutoff và KMS errors.
20. **Fail closed:** không verify được chữ ký hay introspection không có bằng chứng tin cậy thì không cấp quyền.

**Kết luận:** **Khóa ký rotation** là quá trình có kế hoạch chuyển **nguồn tin cậy chữ ký** từ khóa A sang B. Với JWT, các bên xác minh cần biết public key mới trước khi AS ký, và thường giữ key cũ trong thời gian token cũ còn hợp lệ. Khi key cũ bị lộ, phải **ngừng tin key đó khẩn cấp** thay vì giữ overlap thông thường. Trong hệ thống **opaque access token**, Resource Server thường **không verify JWT signing key trên chuỗi token**; nó dùng introspection để kiểm tra `active`, audience, scope, expiration và quyền tài nguyên. Rotation chỉ ảnh hưởng trực tiếp khi AS dùng khóa liên quan tới **internal opaque token format, signed introspection hoặc các JWT/credential khác**. Nhận diện đúng ranh giới này giúp tránh vừa gây downtime, vừa tạo lỗ hổng chấp nhận token không đáng tin.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** vai trò Client, Authorization Server, Resource Server, access token và grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token và lỗi tại Resource Server.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` và metadata của opaque access token.
- **RFC 7515 — JSON Web Signature (JWS):** chữ ký JWT, protected header và xác minh.
- **RFC 7517 — JSON Web Key (JWK):** định dạng JWK/JWKS và thuộc tính khóa.
- **RFC 7518 — JSON Web Algorithms (JWA):** thuật toán JWS/JWE và loại khóa tương ứng.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp`, `iat` và ngữ nghĩa claims.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT client assertion.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovery/trust metadata của AS.
- **RFC 8725 — JSON Web Token Best Current Practices:** chống algorithm confusion, token type confusion và key substitution.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** profile và validation của JWT access token.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed introspection response profile.
- **RFC 7009 — OAuth 2.0 Token Revocation:** khác biệt giữa thu hồi token và đổi khóa ký.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** cert/key binding.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** khóa sender-constrained token.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** khuyến nghị bảo mật và quản lý token trong OAuth 2.0.
