# Chuyển từ opaque access token sang JWT trong OAuth 2.0

## 1. Tình huống: giảm tải introspection nhưng không được làm yếu xác thực

Một nền tảng có nhiều Resource Server (RS): `orders-api`, `billing-api` và `profile-api`. Hiện tại Authorization Server (AS) phát **opaque access token**. Mỗi RS xác minh Bearer token qua **RFC 7662 introspection**. Cách này giúp AS giữ trạng thái token tập trung và thu hồi có hiệu lực nhanh, nhưng mỗi cache miss tạo thêm network call, latency, phụ thuộc availability và tải cho AS.

Đội nền tảng muốn chuyển sang **JWT access token** để RS có thể xác minh chữ ký và claims tại chỗ bằng public key từ JWKS:

```text
Trước:
Client -> RS -> AS /introspect -> token state

Sau:
Client -> RS -> local JWT signature + claims validation
                     |
                     +-> JWKS public keys (cached/rotated)
```

Nếu chỉ đổi định dạng token và bỏ introspection, hệ thống có thể giảm độ trễ nhưng **mất khả năng biết ngay một JWT cụ thể vừa bị revoke**. Một JWT có chữ ký hợp lệ vẫn có thể được chấp nhận cho đến khi `exp` nếu RS chỉ kiểm chữ ký/claims offline.

Bài **“Chuyển từ opaque sang JWT”** thuộc chương **“Migration”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module học opaque access token trong OAuth 2.0, khác biệt với JWT, introspection, scope, audience, expiration, revocation, caching và khả năng chịu lỗi.

**Mục tiêu:** lập kế hoạch migration theo từng bước, xác định contract token, chạy song song an toàn, kiểm soát key lifecycle/revocation và có rollback mà không chấp nhận token không hợp lệ.

> **Nguyên tắc:** Chuyển từ opaque sang JWT là **thay đổi trust và revocation model**, không chỉ thay chuỗi token. RS phải xác minh chữ ký, issuer, audience, thời hạn và quyền theo đúng resource; rollout phải chứng minh cả đường cũ lẫn đường mới.

## 2. Opaque và JWT: hai cách biểu diễn access token

**Opaque access token** thường là một chuỗi tham chiếu không mang claims có thể đọc trực tiếp. RS gửi token tới AS introspection endpoint; AS trả trạng thái và metadata theo quyền của RS caller.

```text
otk_4f9b0e7a... (illustrative opaque reference)
```

**JWT access token** là một token có cấu trúc JWT, thường được ký dạng JWS. JWT có header, payload và signature; payload Base64URL encoded **không được mã hóa mặc định**, vì vậy người cầm token có thể đọc claims.

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

JWT **không tự là một access token**. OAuth 2.0 là framework cấp quyền; JWT là định dạng token. Khi phát JWT làm OAuth access token, cần tuân theo **JWT Profile for OAuth 2.0 Access Tokens (RFC 9068)** và contract của AS/RS.

| Khía cạnh | Opaque token + introspection | JWT access token offline validation |
| --- | --- | --- |
| Dữ liệu token | Reference, claims nằm tại AS | Claims nằm trong JWT payload |
| Xác minh | RS gọi AS, có thể cache | RS kiểm chữ ký và claims bằng trusted key |
| Phụ thuộc runtime | AS/network khi cache miss | Ít phụ thuộc AS nếu JWKS key đã cache |
| Revocation | AS có thể trả inactive ở lần introspection kế tiếp | Offline RS có thể tiếp tục chấp nhận đến exp nếu không có revoke channel |
| Độ trễ | Có network/cache miss cost | Thường thấp hơn, local crypto |
| Privacy | Ít lộ claims từ token string | Claims đọc được nếu JWS không mã hóa |
| Key lifecycle | RS introspection client credential + AS transport trust | Signing private key, JWKS public keys, rotation |
| Khả năng audit state | AS là nguồn trạng thái trung tâm | Cần thêm cơ chế nếu muốn biết trạng thái mới nhất |

**Không có định dạng nào luôn tốt hơn.** Chọn dựa vào latency, scale, revocation requirements, privacy, key management, multi-resource audience và khả năng vận hành.

## 3. Phân biệt JWT access token với ID token

Một lỗi migration nghiêm trọng là lấy **ID token** từ OpenID Connect login rồi gửi tới API như access token.

| Loại token | Dành cho ai? | Mục đích |
| --- | --- | --- |
| OAuth access token | Resource Server / API được nêu trong audience | Truy cập resource với scope/authority |
| OpenID Connect ID token | OIDC Client / relying party | Xác nhận sự kiện đăng nhập và danh tính user cho Client |
| Refresh token | Authorization Server token endpoint | Xin access token mới theo grant |

**ID token không thay thế access token.** Dù cả hai có thể là JWT và cùng chứa `sub`, API không được chấp nhận ID token chỉ vì chữ ký hợp lệ.

Với JWT access token theo RFC 9068, kiểm tra **`typ: at+jwt`** ở protected header và validation rules của access-token profile. Không dựa vào một claim tự đặt tên `token_type` hoặc chỉ kiểm ba phần dấu chấm.

**Không parse untrusted JWT payload để tự cấp quyền.** Header/payload chỉ là dữ liệu chưa tin cậy cho đến khi signature, issuer, audience, timestamps, token profile và policy được xác minh.

## 4. Khi nào nên cân nhắc migration?

Các động lực có thể hợp lý:

- Introspection QPS/latency tăng theo số RS và API traffic.
- AS/network outage làm nhiều RS không thể xác minh token mới sau cache miss.
- Nhiều RS ở nhiều region cần local verification và AS không thể scale tương ứng.
- Hệ thống có signing-key governance, JWKS distribution và rotation mature.
- Claims cần cho authorization có thể phát an toàn trong access token và được version hóa.

Nhưng **JWT không tự giải quyết**:

- Revocation tức thời cho từng token.
- Tenant/object-level authorization thay đổi liên tục.
- Privacy khi token chứa PII hoặc business metadata.
- Key compromise, JWKS outage hoặc signing key rotation.
- Audience isolation giữa nhiều APIs.
- Authorization state thay đổi sau khi token được phát.

### Decision table

| Điều kiện | Opaque thường phù hợp khi | JWT thường phù hợp khi |
| --- | --- | --- |
| Revocation | Cần trạng thái AS mới nhất | Chấp nhận TTL/revocation strategy rõ |
| Network | RS luôn có đường tới AS | RS cần local validation |
| Scale | Introspection có capacity đủ | RS scale lớn, JWKS phân phối tốt |
| Claims | Không muốn lộ metadata | Claims tối thiểu, không nhạy cảm |
| Key operations | Không muốn RS giữ token signing trust | Có KMS/HSM và rotation process |
| Consistency | Centralized state là ưu tiên | Signed snapshot trong thời hạn là chấp nhận được |

**Migration chỉ đáng làm khi tradeoff được chấp thuận bởi security owner, AS owner và các RS owners.** Nếu chỉ một service cần latency thấp, có thể thử JWT cho riêng audience đó thay vì chuyển toàn bộ hệ sinh thái.

## 5. Kiến trúc trước và sau migration

```mermaid
flowchart TB
    C[OAuth Client] --> AS[Authorization Server]
    AS -->|Opaque access token| C
    C -->|Bearer opaque| R[Resource Server]
    R -->|POST RFC7662| AS
    AS --> S[(Token / Grant State)]

    C2[OAuth Client] --> AS2[Authorization Server]
    AS2 -->|Signed JWT access token| C2
    C2 -->|Bearer JWT| R2[Resource Server]
    R2 -->|Fetch / cache JWKS public keys| J[JWKS endpoint]
    AS2 --> K[Signing key in KMS/HSM]
```

Trong kiến trúc JWT:

1. AS ký access token bằng **private signing key**.
2. AS công bố **public verification key** trong JWKS.
3. RS chỉ trust JWKS từ issuer được cấu hình tin cậy; không lấy URL key từ JWT header.
4. RS xác minh chữ ký bằng thuật toán được allowlist, kiểm claims và policy.
5. RS kiểm scope/authority, tenant/object và sender-binding trước khi cho phép operation.

**Private signing key không được phân phối cho RS hoặc Client.** RS chỉ cần public verification key cho thuật toán bất đối xứng. Nếu dùng thuật toán MAC đối xứng, mọi verifier có secret cũng có thể ký token; điều đó làm thay đổi trust boundary và thường không phù hợp cho nhiều RS độc lập.

## 6. Chuẩn hóa contract JWT access token trước khi phát hành

Đừng để mỗi RS tự suy diễn claims. AS và RS cần một **token contract** được version hóa.

Ví dụ JWT access token payload minh họa:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-17",
  "aud": ["https://orders.example.test"],
  "client_id": "web-orders",
  "iat": 1893455400,
  "exp": 1893456000,
  "jti": "jwt-test-7c9f",
  "scope": "orders.read orders.write"
}
```

Các claims quan trọng:

| Claim | Ý nghĩa | RS policy |
| --- | --- | --- |
| `iss` | Issuer | Exact trusted issuer, không tự tin issuer lạ |
| `sub` | Subject | Có thể là user hoặc principal tùy grant/profile |
| `aud` | Resource recipient | Phải bao gồm API hiện tại |
| `client_id` | OAuth Client đã xin token | Không nhầm với user `sub` |
| `iat` | Thời điểm phát | Dùng cho policy/diagnostics, kiểm hợp lý |
| `exp` | Thời điểm hết hạn | Bắt buộc validate |
| `jti` | Token identifier | Có thể hỗ trợ denylist/audit, không tự tạo revocation |
| `scope` | Granted scopes | Map đúng authority và route policy |

**RFC 9068 quy định profile và các yêu cầu claim/header cụ thể.** Ví dụ trên minh họa contract, không phải danh sách đầy đủ cho mọi grant. Kiểm chuẩn và profile thực tế, bao gồm `typ`, signature algorithm, `nbf` nếu dùng và claim semantics trước rollout.

Không đưa password, refresh token, signing secret, PII không cần thiết hoặc toàn bộ user profile vào JWT. **JWS signature đảm bảo integrity/authenticity, không che giấu payload**; nếu thật sự cần confidentiality, phải đánh giá JWE và hỗ trợ tương thích riêng.

## 7. Audience: một JWT không nên là chìa khóa vạn năng

Audience là một trong các ranh giới quan trọng nhất khi nhiều RS cùng trust một issuer.

```text
JWT T_orders:
  iss = https://auth.example.test
  aud = https://orders.example.test
  scope = orders.read

JWT T_billing:
  iss = https://auth.example.test
  aud = https://billing.example.test
  scope = billing.read
```

**orders-api phải reject T_billing**, kể cả:

- Chữ ký đúng.
- Issuer đúng.
- Subject giống user hiện tại.
- Token chưa hết hạn.
- AS là cùng một hệ thống.

Một audience rộng như `aud=["orders","billing","profile"]` làm tăng blast radius nếu token bị lộ. Hãy cấp audience hẹp theo resource, chỉ cho phép multi-audience khi architecture và policy thật sự cần.

**Không tin audience do Client gửi ngoài token hoặc suy từ hostname của request.** RS phải so với expected audience cấu hình tin cậy. Kiểm exact semantics của string/array theo contract; tránh substring match.

## 8. Scope và authority mapping phải giữ tương đương với opaque flow

Trước migration, introspection có thể trả:

```json
{
  "active": true,
  "scope": "orders.read orders.write",
  "aud": ["https://orders.example.test"]
}
```

Sau migration, JWT access token cần thể hiện **cùng quyền được cấp** theo contract:

```json
{
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read orders.write",
  "exp": 1893456000
}
```

Spring Resource Server thường map scope thành authorities có prefix `SCOPE_`, ví dụ `orders.read` → `SCOPE_orders.read`. Nếu opaque flow dùng custom claim/authority mapping, JWT flow phải tái hiện semantics đó một cách explicit.

**Không tự nâng scope khi chuyển format.** Ví dụ opaque token cũ chỉ có `orders.read` thì JWT tương ứng không được tự thêm `orders.write` chỉ vì Client hoặc RS converter có default role.

Test tương đương:

| Token | GET order | POST order |
| --- | --- | --- |
| Opaque active, `orders.read` | Allow nếu object policy đạt | Deny |
| JWT valid, `orders.read` | Cùng kết quả | Cùng kết quả |
| Opaque active, `orders.write` | Theo policy riêng | Allow nếu policy yêu cầu |
| JWT valid, `orders.write` | Cùng kết quả | Cùng kết quả |
| JWT đúng chữ ký, wrong audience | Deny | Deny |

**Authorization parity là điều kiện migration**, không phải chỉ JWT signature verification pass.

## 9. Expiration, not-before và clock policy

Một JWT access token thường có lifetime hữu hạn:

```text
iat = 12:00:00
exp = 12:10:00
token lifetime = 10 minutes
```

RS phải kiểm:

- `exp`: không chấp nhận token sau expiration.
- `nbf` nếu có: không chấp nhận trước thời điểm bắt đầu hiệu lực.
- Clock skew/leeway: cấu hình nhỏ, có lý do và đồng nhất giữa RS.
- `iat`: nếu policy dùng, từ chối issued-at bất hợp lý (quá xa tương lai hoặc lifetime vượt maximum).
- Lifetime: AS không cấp JWT access token quá dài so với security policy.

**Không dùng `iat` thay `exp`** và không chấp nhận JWT chỉ vì chữ ký đúng. Đồng hồ RS lệch có thể tạo false rejects hoặc cửa sổ chấp nhận quá hạn; phải monitor NTP/clock offset.

Khi JWT offline validation, **token không tự biến mất ở tất cả RS lúc user logout**. Nếu `exp` còn 9 phút và không có revocation mechanism, một RS có thể tiếp tục chấp nhận trong phần thời gian còn lại.

## 10. Revocation: thay đổi lớn nhất khi chuyển từ introspection

Với opaque token, AS có thể đánh dấu token inactive và RS nhìn thấy ở lần introspection kế tiếp (trừ cache staleness). Với JWT offline, chữ ký vẫn đúng sau khi AS revoke một token cụ thể.

Các lựa chọn:

| Cơ chế | Cách hoạt động | Tradeoff |
| --- | --- | --- |
| Short-lived JWT | Giới hạn `exp` ngắn | Revocation chậm tối đa gần lifetime còn lại |
| Denylist `jti` | RS tra trạng thái revoked | Thêm state/network/cache và đồng bộ |
| Token introspection cho JWT | RS vẫn hỏi AS trạng thái | Giảm lợi ích offline; có thể dùng cho operation nhạy cảm |
| User/grant version | RS so version với state hiện tại | Cần state lookup và version semantics |
| Signing key revoke | Ngừng trust một key | Có thể vô hiệu nhiều JWT cùng key, không chỉ một token |
| Back-channel invalidation | Push revoke event tới RS caches | Cần reliable delivery, ordering và replay/recovery |

**Không có một lựa chọn miễn phí.** Short TTL làm refresh traffic tăng; denylist thêm lookup; introspection giảm độ độc lập AS; key revocation có blast radius lớn. Chọn theo yêu cầu revoke của từng resource/operation.

## 11. Chọn chiến lược revocation theo mức độ nhạy cảm

Không phải mọi endpoint có cùng yêu cầu:

| Resource/operation | Chiến lược có thể cân nhắc | Lý do |
| --- | --- | --- |
| Đọc danh mục công khai theo user | JWT ngắn hạn offline | Rủi ro thấp, ưu tiên latency |
| Đọc đơn hàng cá nhân | JWT + short TTL + object authorization | Cần quyền theo user/order, có thể chấp nhận revoke window được duyệt |
| Thay đổi email/credential | Online grant/account state check | Nhạy cảm với account disable/revoke |
| Chuyển tiền/hoàn tiền | JWT signature + online authorization/revocation guard | Sai quyết định có tác động cao |
| Admin/privileged API | JWT ngắn hạn + online policy/denylist hoặc introspection | Cần thu hồi quyền nhanh |

**Một JWT hợp lệ không thay thế business authorization**. Token có thể còn chữ ký hợp lệ nhưng account đã bị disable, order đã chuyển owner, tenant đã suspend hoặc policy risk đã đổi.

Đối với endpoint nhạy cảm, có thể giữ **opaque token hoặc online introspection** trong một giai đoạn dài hơn, trong khi JWT được dùng cho APIs có revocation window phù hợp. Migration có thể **theo audience/route/client**, không bắt buộc all-or-nothing.

## 12. Signing keys và JWKS: RS tin public key nào?

AS ký JWT bằng private key. RS lấy public keys qua **JSON Web Key Set (JWKS)** từ endpoint tin cậy được cấu hình bởi issuer/discovery metadata.

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "as-signing-2026-02",
      "alg": "RS256",
      "n": "base64url-modulus",
      "e": "AQAB"
    }
  ]
}
```

Đây là JWKS minh họa, các giá trị public key đã được thay bằng placeholder. **Không bao giờ công bố private key parameters** (`d`, `p`, `q`, `dp`, `dq`, `qi`) trong JWKS public endpoint, logs hoặc repository.

RS cần:

1. Trust **issuer/JWKS URI từ cấu hình hoặc metadata đã xác minh**, không trust URL từ JWT header.
2. Chọn key bằng `kid` trong tập key đã fetch, nhưng `kid` là untrusted hint cho tới khi signature verify.
3. Verify signature với **algorithm allowlist** của deployment/profile.
4. Kiểm issuer, audience, exp/nbf và access-token profile.
5. Có cache JWKS, refresh policy và behavior khi unknown `kid`.

**Private signing key không được phân phối cho RS hoặc Client.** RS chỉ cần public verification key cho thuật toán bất đối xứng. Nếu dùng thuật toán MAC đối xứng, mọi verifier có secret cũng có thể ký token; điều đó làm thay đổi trust boundary và thường không phù hợp cho nhiều RS độc lập.

## 13. Thuật toán ký: allowlist, không nhận algorithm từ token làm policy

Header JWT ví dụ:

```json
{
  "alg": "RS256",
  "kid": "as-signing-2026-02",
  "typ": "at+jwt"
}
```

Các quy tắc:

- **Chỉ cho phép thuật toán được cấu hình** (ví dụ RS256 theo profile/deployment), không chấp nhận `alg=none`.
- Không tự downgrade từ asymmetric signature sang HMAC nếu verify thất bại.
- Không dùng `kid` như đường dẫn/file/URL; chỉ lookup trong trusted JWKS.
- Không coi header/payload là tin cậy trước signature verification.
- Không cho token tự khai `jku`/`x5u` để RS tải key từ host do attacker kiểm soát.
- Không dùng cùng một trust configuration cho ID token và access token nếu validation profile khác nhau.

**Algorithm agility phải được quản trị qua config và rollout**, không phải qua bất kỳ giá trị `alg` nào Client đưa trong token.

Một JWT có ba segment hợp lệ về cú pháp vẫn có thể có chữ ký giả, issuer sai, audience sai, hết hạn hoặc không phải access token.

## 14. Key rotation: overlap có kiểm soát giữa key cũ và key mới

Một quy trình bình thường:

```mermaid
sequenceDiagram
    autonumber
    participant A as Authorization Server
    participant J as JWKS endpoint
    participant R as Resource Servers
    A->>J: Publish new public key K2
    R->>J: Refresh JWKS
    J-->>R: K1 + K2
    Note over R: RS trusts K1 and K2
    A->>A: Begin signing new JWTs with private K2
    A-->>R: JWT signed by K2
    Note over R: Verify with cached/refreshed K2
    A->>J: Retain K1 through overlap
    Note over A,J: Wait for old K1-signed tokens to expire
    A->>J: Remove K1 after approved retirement window
    R->>J: Refresh JWKS
    J-->>R: K2 only
```

**Thứ tự quan trọng:**

1. Tạo K2 trong KMS/HSM, private key chỉ AS signer được dùng.
2. Publish **K2 public key** lên JWKS trước khi phát JWT dùng K2.
3. Chờ cache/refresh propagation đủ cho mọi RS.
4. Chuyển AS signing sang K2.
5. Giữ K1 public key trong JWKS ít nhất **thời hạn token K1 dài nhất + clock skew + propagation/cache safety margin**.
6. Sau overlap, loại K1 theo change plan.

Nếu AS bắt đầu ký K2 trước khi RS có K2, unknown `kid` sẽ gây authentication failures. Nếu xóa K1 quá sớm, các JWT K1 còn hạn bị từ chối.

**Không rotate bằng cách xóa tất cả keys rồi publish lại**, trừ khi incident/key compromise yêu cầu và blast radius được chấp nhận.

## 15. Unknown kid, JWKS outage và refresh storm

Một JWT mới có `kid` chưa nằm trong cache:

```text
RS receives JWT with kid=K2
  -> no matching key in local JWKS cache
  -> refresh JWKS once (bounded/coalesced)
  -> if K2 appears, verify
  -> otherwise reject
```

Khi nhiều tokens cùng unknown `kid`, nếu mỗi request fetch JWKS độc lập, AS/JWKS endpoint có thể bị **refresh storm**. RS cần:

- Coalesce refreshes theo issuer.
- Rate-limit/negative-cache unknown `kid` trong thời gian ngắn có kiểm soát.
- Có HTTP connect/read/total deadlines.
- Dùng bounded retry và circuit/bulkhead.
- Giữ trusted cached keys trong outage theo policy, nhưng **không chấp nhận key chưa xác minh**.
- Alert unknown `kid` spike và JWKS fetch failures.

**Unknown kid không tự chứng minh token bị tấn công**: có thể là rollout key mới hoặc RS cache stale. Nhưng cũng không được chấp nhận token bằng cách bỏ signature verification khi JWKS down.

Một RS có thể tiếp tục verify token với **key đã tin cậy và còn trong local cache** khi JWKS endpoint tạm thời down, nếu policy/key status cho phép. Đây là availability tradeoff; key compromise/retirement cần **explicit invalidation/revoke-key channel** để cached key không được trust vô thời hạn.

## 16. Private-key compromise: key-level blast radius

Nếu private signing key K1 bị lộ:

- Attacker có thể ký JWT giả với `kid` K1 và issuer/claims giả.
- RS còn trust public K1 sẽ có thể verify chữ ký giả.
- Chỉ rút K1 khỏi JWKS không đảm bảo mọi RS nhận ngay; JWKS cache/refresh có thể giữ key.
- JWT đã ký hợp lệ bằng K1 cũng có thể bị ảnh hưởng cùng key.

**Incident response khác rotation thường:**

1. Xác nhận key alias/`kid` và scope compromise.
2. Dừng signer dùng K1, cô lập KMS/HSM identity và kiểm audit signing operations.
3. Phát K2 theo emergency key ceremony.
4. Phát tán **key revocation/denylist signal** hoặc buộc RS refresh/invalidate K1 theo policy.
5. Xác định RS pods/regions còn cache K1 và kiểm thời gian áp dụng.
6. Revoke/expire JWTs có thể bị forged, cân nhắc token lifetime và online validation.
7. Kiểm log/audit, token issuance và access patterns trong cửa sổ compromise.
8. Không chỉ dựa vào việc đổi `kid` ở AS; RS trust cache phải được cập nhật.

**Key rotation thường không phải revocation per-token**. Xóa một key có thể từ chối tất cả JWT còn sống được ký bằng key đó, trong khi revoke một `jti` cụ thể đòi hỏi state riêng hoặc online check.

## 17. JWT claims và privacy: đừng biến payload thành hồ sơ người dùng

JWT JWS payload được Base64URL encode, không mã hóa. Ai có token đều có thể đọc nội dung payload, kể cả token được gửi qua TLS.

Nên phát **claims tối thiểu**:

```json
{
  "iss": "https://auth.example.test",
  "sub": "opaque-subject-reference",
  "aud": ["https://orders.example.test"],
  "client_id": "web-orders",
  "scope": "orders.read",
  "iat": 1893455400,
  "exp": 1893456000,
  "jti": "random-token-id"
}
```

Không nhét:

- Email, số điện thoại, địa chỉ hoặc thông tin định danh không cần thiết.
- Số tài khoản, payment details, order history.
- Refresh token, password, session cookie, Client secret.
- Nội dung policy nội bộ hoặc dữ liệu tenant nhạy cảm.
- Private key, symmetric signing secret hoặc KMS references có thể lạm dụng.

**JWT signature không che giấu dữ liệu.** Nếu payload lộ qua browser storage, logs, traces, crash dumps hoặc URL, claims vẫn có thể đọc được. Hạn chế đưa token vào URL; Bearer token nên được gửi qua Authorization header trên TLS.

Nếu cần confidentiality, cân nhắc **JWE** theo threat model và compatibility; đừng tự encrypt payload bằng một custom format không được tiêu chuẩn hóa.

## 18. Migration inventory: lập bản đồ toàn bộ hệ sinh thái trước khi đổi

Trước khi code, liệt kê:

| Nhóm | Cần thu thập |
| --- | --- |
| OAuth Clients | grant types, client authentication, refresh behavior, token storage |
| Authorization Server | token issuance, introspection, revoke, consent, signing capability, JWKS |
| Resource Servers | audience, scope, validator, cache, error semantics, Spring version |
| Gateways/BFF | token forwarding, token exchange, header rewriting, caching |
| Service-to-service | client credentials, workload identity, sender binding |
| Multi-tenant | tenant isolation, issuer/audience mapping, authorization version |
| Observability | AS QPS, cache hit/miss, latency, revoke propagation, error taxonomy |
| Operations | key custody, secret rotation, incident response, release ownership |

**Không chỉ inventory số lượng API.** Phải biết token được gửi tới đâu, Client nào dùng, claim/authority mapping nào đang được tin, refresh tokens nằm ở đâu và service nào có thể cache principal.

### Bảng compatibility theo từng RS

```text
RS name | issuer | audience | scopes | opaque support | JWT support
orders  | auth-A | orders   | orders.* | yes | planned
billing | auth-A | billing  | billing.*| yes | no
profile | auth-B | profile  | profile.*| yes | pilot
```

Một issuer có thể phục vụ nhiều audiences; **mỗi RS phải kiểm đúng expected audience**. Đừng bật JWT globally nếu có RS chưa được nâng cấp hoặc issuer trust không giống nhau.

## 19. Định nghĩa token version và contract migration

AS và RS cần thống nhất:

- JWT access token theo **RFC 9068** hay custom profile được document rõ.
- Issuer URI, audience values, algorithm allowlist, `kid` và JWKS URI.
- Claim types/semantics: `sub`, `client_id`, `scope`, `exp`, `iat`, `jti`, `cnf` khi có.
- Maximum lifetime, clock skew, `nbf` policy.
- Token type/header validation (ví dụ `typ=at+jwt` theo profile).
- Client grant nào được phát JWT; grant nào vẫn dùng opaque.
- Revocation/denylist/back-channel policy.
- Error mapping và log redaction.

**Versioning không nên chỉ dựa vào việc đếm dấu chấm**. Opaque token có thể chứa dấu chấm; một chuỗi ba segment chưa chắc là JWT tin cậy. RS phải chọn validator qua **explicit issuer/client/resource configuration hoặc routing contract**, rồi xác minh chặt chẽ.

Không dùng JWT header untrusted `jku`/`iss` để tự tìm issuer hoặc JWKS URL. Nếu hỗ trợ nhiều issuers, map theo **trusted request/resource context** và allowlist issuer, sau đó validator của issuer đó phải kiểm claim `iss` chính xác.

## 20. Migration strategy: expand, migrate, contract

Một rollout an toàn chia thành ba giai đoạn:

```mermaid
flowchart LR
    E[Expand] --> M[Migrate]
    M --> C[Contract]
    E --> E1[RS can validate JWT; AS can issue JWT; old opaque remains]
    M --> M1[Canary Clients/RS; compare outcomes; shift issuance]
    C --> C1[Stop new opaque issuance; drain old tokens; retire introspection]
```

**Expand:**

- AS có thể phát JWT theo audience/Client pilot, đồng thời opaque flow cũ vẫn chạy.
- RS triển khai validator JWT và JWKS caching nhưng chưa bắt buộc mọi Client dùng JWT.
- Test key rotation, issuer/audience, claims, revocation and rollback.

**Migrate:**

- Chuyển từng Client hoặc audience theo canary.
- RS chấp nhận đúng hai profile token đã được cấu hình, không accept “anything that parses”.
- Theo dõi auth parity, invalid-token, AS introspection QPS, JWKS errors, latency và revocation SLO.

**Contract:**

- Dừng phát opaque token mới cho scope đã migrate.
- Chờ token opaque cũ hết hạn hoặc revoke theo kế hoạch.
- Giữ introspection endpoint và RS support trong overlap/rollback window.
- Chỉ retire opaque path sau khi **không còn legitimate opaque token traffic** và tất cả consumers đã chuyển.

**Không gộp cả ba giai đoạn vào một release flag duy nhất.** Mỗi bước phải có exit criteria, owner, telemetry và rollback decision.

## 21. Dual acceptance: RS hỗ trợ opaque và JWT trong giai đoạn overlap

Trong giai đoạn migration, Client cũ có thể vẫn gửi opaque token trong khi Client pilot gửi JWT. RS phải hỗ trợ **hai authentication mechanisms có policy tách biệt**, nhưng dùng chung authorization contract khi có thể.

```mermaid
flowchart TD
    R[Protected request with Bearer token] --> C{Configured token-format route}
    C -->|Opaque profile| O[Opaque AuthenticationManager]
    C -->|JWT profile| J[JWT AuthenticationManager]
    O --> I[RFC7662 introspection]
    J --> V[Signature + JWKS + claims validation]
    I --> P[Common principal/authority contract]
    V --> P
    P --> A[Scope, tenant, object, sender policy]
    A --> D[Allow or deny]
```

**Điều kiện bắt buộc:**

- Mỗi format có **validator riêng** và cấu hình trust riêng.
- Opaque manager không được tự cấp Authentication khi introspection lỗi.
- JWT manager không được fallback sang opaque khi signature/claims invalid.
- Cả hai phải map scope/principal theo semantics đã kiểm chứng.
- Expected issuer/audience được ràng buộc với resource/client configuration.
- Unknown/ambiguous format phải reject.

### Chọn format như thế nào?

Ưu tiên:

1. **Tách endpoint/audience hoặc deployment** nếu architecture cho phép; routing dễ audit nhất.
2. Nếu cùng endpoint, dùng **explicit issuance/routing contract** đã được AS và RS thống nhất.
3. Nếu phải phân loại từ token string, chỉ dùng để chọn giữa **các validator cố định, allowlisted**; format classifier không cấp quyền.
4. Sau khi một validator được chọn và thất bại, **reject**, không thử validator khác để “cứu” request.

**Không chỉ đếm dấu chấm rồi coi token là JWT hợp lệ.** Một chuỗi opaque có thể có dấu chấm, và JWT có thể bị giả mạo. Chọn candidate validator là bước routing; signature/issuer/audience/profile validation mới quyết định trust.

## 22. Tránh validator fallback và token-confusion

Một anti-pattern:

```text
try JWT validation
if signature fails:
    try opaque introspection
if introspection fails:
    allow if token has known subject
```

Đây là thiết kế nguy hiểm. Token có thể bị thử qua nhiều trust paths; một lỗi signature không được diễn giải thành lý do để tin token ở validator khác.

**Thiết kế đúng:**

```text
candidate = deterministic, trusted routing rule(request/token profile)

if candidate == JWT:
    validate JWT completely
    any failure -> reject
else if candidate == OPAQUE:
    introspect through configured trusted AS
    any failure -> reject
else:
    reject unknown/ambiguous format
```

Các kiểm thử phải có:

- JWT signature invalid không được introspect như opaque.
- JWT issuer/audience sai không được thử qua manager khác.
- Opaque token invalid không được parse thành JWT rồi nhận principal giả.
- Token format không rõ bị từ chối.
- Client không thể chọn validator bằng untrusted query parameter/header.
- Một JWT dành cho billing không được dùng ở orders dù cùng AS.

**Không dùng claim `iss` chưa xác minh để tải một JWKS URL tùy ý.** Nếu nhiều issuers, chỉ map đến issuer trong trusted registry, rồi decoder kiểm signature và `iss` chính xác.

## 23. Spring Security 6: cấu hình JWT Resource Server độc lập

Một cấu hình JWT-only cho RS có issuer và audience cố định:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;

import java.util.List;

@Configuration
class OrdersJwtConfiguration {
  private static final String ISSUER =
      "https://auth.example.test";
  private static final String AUDIENCE =
      "https://orders.example.test";

  @Bean
  JwtDecoder ordersJwtDecoder() {
    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri("https://auth.example.test/.well-known/jwks.json")
        .jwsAlgorithm(SignatureAlgorithm.RS256)
        .build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(ISSUER);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains(AUDIENCE)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token",
                    "Required audience is missing", null));

    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
        issuerAndTime, audience));
    return decoder;
  }
}
```

Đây là **mẫu Spring Security 6.x** cho JWT JWS với **RS256 allowlisted**, JWKS URI cố định và audience check riêng. Dependencies/imports phải khớp version cụ thể; production cần TLS validation, bounded HTTP timeouts, JWKS cache/refresh policy và key rotation.

Trong filter chain:

```java
http.oauth2ResourceServer(oauth2 -> oauth2
    .jwt(jwt -> jwt.decoder(ordersJwtDecoder)));
```

**Issuer validator không thay audience validator.** Mặc định của decoder không nên được hiểu là đã kiểm đúng audience cho từng API. Tương tự, signature valid không tự bảo đảm `typ` là access token profile; bổ sung validator/decoder policy phù hợp với RFC 9068 và AS contract.

## 24. Spring Security 6: opaque validator vẫn chạy trong overlap

Một cấu hình opaque-only riêng:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OrdersOpaqueConfiguration {
  @Bean
  OpaqueTokenIntrospector ordersOpaqueIntrospector() {
    return new NimbusOpaqueTokenIntrospector(
        "https://auth.example.test/oauth2/introspect",
        "orders-rs",
        "synthetic-placeholder-from-secret-manager");
  }
}
```

**Không hard-code secret** như placeholder trong production; lấy từ secret manager/credential provider và bảo vệ khỏi logs. Trong ứng dụng thật, dùng properties/typed config.

Trong filter chain:

```java
http.oauth2ResourceServer(oauth2 -> oauth2
    .opaqueToken(opaque -> opaque
        .introspector(ordersOpaqueIntrospector)));
```

Đây là hai ví dụ **độc lập**. Một chain JWT-only không tự hỗ trợ opaque, và một chain opaque-only không tự hỗ trợ JWT. Khi dual acceptance, phải có **manager resolver hoặc route separation** được kiểm thử.

## 25. Dual AuthenticationManagerResolver: routing giữa validator đã cấu hình

Spring Resource Server cho phép dùng `AuthenticationManagerResolver` để chọn manager theo request. Mô hình:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.AuthenticationManagerResolver;

final class MigrationAuthenticationManagerResolver
    implements AuthenticationManagerResolver<HttpServletRequest> {

  private final AuthenticationManager opaqueManager;
  private final AuthenticationManager jwtManager;
  private final TrustedTokenFormatClassifier classifier;

  MigrationAuthenticationManagerResolver(
      AuthenticationManager opaqueManager,
      AuthenticationManager jwtManager,
      TrustedTokenFormatClassifier classifier) {
    this.opaqueManager = opaqueManager;
    this.jwtManager = jwtManager;
    this.classifier = classifier;
  }

  @Override
  public AuthenticationManager resolve(HttpServletRequest request) {
    return switch (classifier.classify(request)) {
      case OPAQUE -> opaqueManager;
      case JWT -> jwtManager;
      case UNKNOWN, AMBIGUOUS -> authentication -> {
        throw new org.springframework.security.authentication
            .BadCredentialsException("Unsupported access-token profile");
      };
    };
  }
}
```

`TrustedTokenFormatClassifier` là **application-specific interface**, không phải Spring API:

```java
enum TokenFormat { OPAQUE, JWT, UNKNOWN, AMBIGUOUS }

interface TrustedTokenFormatClassifier {
  TokenFormat classify(HttpServletRequest request);
}
```

Gắn resolver vào Resource Server:

```java
http.oauth2ResourceServer(oauth2 -> oauth2
    .authenticationManagerResolver(migrationAuthenticationManagerResolver));
```

**Đây là skeleton kiến trúc**, chưa triển khai token extraction/routing classifier. Không copy classifier đơn giản chỉ đếm dấu chấm vào production. Ưu tiên route theo endpoint/audience/client rollout config; nếu phân loại theo token string, phải chọn manager cố định, reject ambiguous và **không fallback khi manager đã chọn thất bại**.

Một custom resolver có thể bị gọi cho nhiều request; cấu hình phải thread-safe, manager/decoder tái sử dụng, không tạo HTTP client/JWKS fetcher mới cho mỗi request.

## 26. Common principal contract: giữ authorization behavior nhất quán

Hai token formats có thể map thành một **principal model nội bộ**:

```text
AuthenticatedPrincipal:
  issuer
  subject
  clientId
  audience/resource
  scopes/authorities
  expiry
  tokenProfile
  senderBinding metadata (if any)
```

Nhưng phải giữ **source provenance**:

| Field | Opaque source | JWT source | Guard |
| --- | --- | --- | --- |
| Issuer | Introspection metadata | Signed claim | Exact allowlisted issuer |
| Audience | Introspection metadata | Signed claim | Contains expected resource |
| Subject | Introspection metadata | Signed claim | Grant/profile semantics |
| Scope | Introspection metadata | Signed claim | Same authority mapping |
| Expiry | Introspection metadata | Signed claim | Hard time check |
| Client ID | AS metadata | Signed claim | Do not confuse with subject |
| Sender binding | Introspection metadata | Signed `cnf` claim | Verify request proof/certificate |

**Không merge claims từ JWT và opaque result thành một principal mà không kiểm consistency.** Ví dụ cùng `sub` nhưng khác issuer hoặc tenant không mặc nhiên là cùng identity.

Principal common model không được loại bỏ token format khỏi telemetry. Trong rollout, cần biết request được authenticate bằng **opaque hay JWT** để đo parity và rollback.

## 27. Shadow validation: so sánh kết quả mà không cấp quyền từ shadow path

Một cách rollout là **shadow validation**: RS nhận token opaque như production, sau đó thử xác minh JWT candidate hoặc kiểm AS có thể phát JWT tương đương trong test/pilot. Nhưng shadow path không được thay security decision chính.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as RS
    participant O as Existing opaque path
    participant J as Shadow JWT validator
    C->>R: Bearer opaque T
    R->>O: Primary authentication
    O-->>R: Trusted principal or reject
    R->>J: Shadow validation only if test token/profile exists
    J-->>R: Shadow outcome, no authority grant
    R->>R: Record bounded comparison result
    R-->>C: Decision from primary path only
```

Trong shadow mode:

- **Chỉ primary path quyết định allow/deny**.
- Shadow failure được ghi metrics, không được biến thành fallback allow.
- Không gửi opaque token tới JWT decoder như một cách so sánh nếu token không phải JWT.
- So sánh claims/authorities bằng **synthetic fixtures hoặc cùng grant/token issuance context**.
- Không ghi raw tokens vào shadow logs.

Một cách so sánh khác là **AS phát cả opaque và JWT token cho test identity/grant riêng**, rồi kiểm hai RS paths tạo principal/authority tương đương. Không giả định hai token có cùng `jti` hoặc token string.

**Shadow validation không chứng minh revocation parity** nếu JWT path offline. Cần revoke test riêng với cùng thời điểm commit và đo last acceptance.

## 28. Canary rollout: bắt đầu với một audience/Client nhỏ

Ví dụ rollout theo cohort:

| Phase | Client/audience | AS issuance | RS acceptance | Exit criteria |
| --- | --- | --- | --- | --- |
| 0 | Internal test | Opaque | Opaque | Baseline correctness/latency |
| 1 | Test client + orders sandbox | Opaque + JWT test | Both in sandbox | Contract/key/revoke tests pass |
| 2 | 1% orders pilot | JWT for pilot | Opaque + JWT | No auth parity/security regression |
| 3 | 10–25% orders pilot | JWT | Opaque + JWT | p99, JWKS, refresh, revoke SLO stable |
| 4 | 50–100% eligible orders clients | JWT | Opaque + JWT | All supported consumers migrated |
| 5 | Orders only | Stop new opaque issue | JWT primary, opaque overlap | No legitimate old token traffic |

Các phần trăm là **ví dụ**. Không mở canary chỉ dựa vào số request; cần chọn **đại diện grant types, clients, regions và risk tiers**.

### Guardrails

- Feature flag theo **Client/audience/resource** có owner, audit và expiry date.
- Giới hạn cohort, có kill switch để dừng phát JWT mới.
- Không dùng flag từ Client request tự chọn token validator.
- Không xóa opaque introspection trước khi token cũ drain.
- Không thay đổi **scope/consent semantics** cùng lúc nếu không cần.
- Theo dõi **JWT signature failures, unknown kid, wrong issuer/aud, opaque introspection errors, auth parity, revocation staleness, AS/JWKS load**.

## 29. Dual issuance: hai token cho cùng grant cần quản lý thế nào?

Một giai đoạn có thể cần AS phát opaque và JWT cho cùng user/grant. Cần quy định:

- Cả hai token có **quyền tương đương** hay mỗi token dành cho resource khác nhau?
- Hai tokens có chung lifetime/expiry policy hay khác?
- Revocation một token có revoke token kia/grant family không?
- Refresh rotation có tạo cả hai cùng lúc không?
- Client lưu token nào cho API nào và tránh gửi nhầm?
- Token exchange/downstream propagation có chuyển đúng audience không?

Ví dụ:

```text
Grant G1 for user-17:
  opaque T_O -> aud=orders, scope=orders.read, exp=12:10
  JWT   T_J -> aud=orders, scope=orders.read, exp=12:10

Revocation policy:
  revoke grant G1 -> both token forms become unusable
  revoke T_O only -> behavior explicitly defined
  revoke T_J only -> behavior explicitly defined
```

**Không mặc định AS tự đồng bộ revoke giữa hai token forms.** Cần grant/token relationship được lưu và tested. Nếu cùng quyền nhưng expiry khác nhau, token sống lâu hơn có thể tạo một lỗ hổng rollback.

Dual issuance làm tăng token issuance, refresh state, storage và observability. Chỉ bật khi có **mục tiêu migration/test rõ**, không phát song song vô thời hạn.

## 30. Client migration: giữ refresh token và access token tách biệt

Client không được:

- Gửi **refresh token** tới RS.
- Lưu access token JWT vào URL hoặc logs.
- Giải mã JWT payload rồi tự coi claims là policy được tin cậy.
- Dùng ID token thay access token.
- Gửi token orders sang billing nếu audience không cho phép.
- Retry refresh vô hạn khi RS trả lỗi introspection/JWKS.

Client cần:

1. Lưu access token theo platform secure storage phù hợp.
2. Biết token profile/audience được cấp cho resource nào theo contract.
3. Refresh theo response/token lifecycle, dùng single-flight nếu nhiều requests cùng refresh.
4. Xử lý `401 invalid_token` đúng; không refresh vô hạn với `403 insufficient_scope`.
5. Khi đổi format, không tự sửa JWT claims/header; nhận token mới từ AS.
6. Xóa local token theo logout/revoke policy, hiểu rằng offline JWT có thể còn hiệu lực ở RS cho đến khi expiry/revocation mechanism áp dụng.

**Client không phải nơi xác minh chữ ký để quyết định API access**; RS là enforcement point. Client decode JWT để hiển thị UX không biến payload thành trusted authorization source.

## 31. Test contract trước khi test throughput

Trước canary, cần một bộ contract tests dùng **cùng test vectors** cho AS, opaque RS validator và JWT RS validator.

| Vector | Opaque result | JWT result | Expected authorization |
| --- | --- | --- | --- |
| Active, đúng issuer/audience, `orders.read` | `active:true` | Valid signature/claims | GET có thể allow |
| Revoked | `active:false` | Denylist/online state hoặc hết hạn theo strategy | Deny theo revoke contract |
| Expired | Inactive/exp guard | `exp` guard reject | Deny |
| Wrong issuer | Reject theo AS/RS trust contract | `iss` validator reject | Deny |
| Wrong audience | Reject theo RS resource policy | `aud` validator reject | Deny |
| Missing required scope | Active but no authority | Valid JWT but no authority | 403 |
| Wrong tenant/object owner | Authentication success | Authentication success | Business deny |
| Wrong sender proof | Binding check fail | Binding check fail | Deny |
| Malformed token | Introspection/format reject | Decoder reject | 401 |
| AS/JWKS unavailable | Opaque miss fail closed | JWT key cache policy, unknown kid fail closed | No unverified allow |

**Đừng chỉ test token happy path.** Những case wrong issuer/audience, missing scope, expired, revoked và object/tenant mismatch mới chứng minh migration không làm rộng quyền.

### So sánh principal

Với cùng một test grant/identity:

```text
OpaquePrincipal:
  issuer, subject, clientId, audience, authorities, expiry

JwtPrincipal:
  issuer, subject, clientId, audience, authorities, expiry

Compare:
  normalized subject semantics
  resource/audience
  exact scope authorities
  expiry boundary
  sender-binding metadata
```

Nếu AS dùng `sub` khác nhau giữa hai grant/token formats, phải có **identity mapping contract**; không tự so sánh display name/email để kết luận cùng user.

## 32. Test JWT signature, profile và claims validation

JWT RS cần các negative tests:

- Signature bị sửa một byte.
- Ký bằng key không nằm trong trusted JWKS.
- `kid` unknown hoặc duplicate/conflicting key selection.
- `alg=none`, thuật toán ngoài allowlist hoặc downgrade attempt.
- `iss` sai hoặc issuer chưa được allowlist.
- `aud` thiếu resource hiện tại hoặc chỉ chứa audience khác.
- `exp` đã qua, `nbf` ở tương lai ngoài leeway, `iat` bất hợp lý theo policy.
- Token là ID token, không phải access token profile.
- `typ` không khớp profile được yêu cầu.
- Required claims missing hoặc sai kiểu (string vs array/number).
- `scope` không có authority cần thiết.
- `jku`/`x5u` từ token không được dùng để tải key tùy ý.

**Test chữ ký valid nhưng audience sai** là đặc biệt quan trọng: một verifier chỉ kiểm signature có thể PASS sai.

### JWKS lifecycle tests

1. K1 hiện diện, JWT K1 được verify.
2. Publish K2 trước khi AS ký K2.
3. RS refresh JWKS và nhận cả K1/K2.
4. JWT K2 được verify sau rollout.
5. JWT K1 vẫn verify trong overlap khi còn hợp lệ.
6. K1 bị loại sau thời hạn drain và RS refresh.
7. JWKS timeout với cached trusted K2: behavior theo policy.
8. Unknown `kid` khi JWKS down: reject, không bypass.
9. Key compromise: emergency invalidation đến tất cả RS regions.

**Không dùng test-only static public key trong production config** rồi cho rằng JWKS rotation đã được test. Cần test endpoint/cache/refresh thực hoặc integration environment tương đương.

## 33. Test revocation parity: JWT cần strategy thực thi

Nếu JWT offline chỉ dùng `exp`, test phải đo **worst-case revoke window**, không tuyên bố revoke tức thời.

Một test sequence:

```text
t0: issue JWT T, exp=t0+10m
t1: verify T accepted at all RS pods
t2: revoke grant/token at AS
t3: probe T against each RS
t4: record last successful NEW authentication

revocation staleness = t4 - t2
```

Nếu dùng `jti` denylist:

- AS phải phát revoke event hoặc RS phải tra state đáng tin.
- Denylist entry sống ít nhất tới `exp` (hoặc policy cần thiết).
- Cache denylist không được cho phép positive state stale vô hạn.
- Event delivery cần retry, idempotency, ordering/replay và region recovery.
- Unknown/unavailable denylist state phải theo **fail-closed policy** cho operations nhạy cảm.

Nếu dùng short-lived JWT:

- Kiểm maximum lifetime ở AS, không chỉ Client.
- RS hard-check `exp` mọi request.
- Đo thời gian từ revoke tới khi token tự hết hạn.
- Client refresh không được tạo storm sau AS outage.

Nếu giữ introspection cho một số operations:

- JWT signature/claims vẫn phải valid.
- Introspection status bổ sung revocation/current-state decision.
- HTTP 200 `active:false` reject; timeout không được coi inactive hay active.
- Kiểm rõ AS caller auth, error mapping và cache budget.

**JWT ký đúng nhưng đã revoke vẫn có thể được offline RS chấp nhận nếu strategy không có state propagation.** Đây là giới hạn kiến trúc phải được chấp thuận, không phải bug có thể giải quyết bằng thêm một claim `revoked` vào JWT cũ.

## 34. Performance benchmark: đo toàn bộ chi phí sau migration

Opaque và JWT có chi phí khác nhau:

| Thành phần | Opaque + introspection | JWT offline |
| --- | --- | --- |
| Token parsing | Bearer + token string | JWT parse/claim decode |
| Crypto | TLS/network, có thể cache | Signature verification |
| Remote call | AS introspection khi miss | JWKS fetch khi refresh/unknown kid |
| State lookup | AS token store | Thường không có, trừ denylist/online policy |
| Cache | Introspection response | JWKS/public keys, optional denylist |
| Revocation | Central status + cache lag | TTL/denylist/event/online check |
| Memory | Principal snapshots | JWKS keys, validators, optional state |

Benchmark workload phải có:

- Warm và cold RS pods.
- Nhiều issuers/audiences và key rotation.
- Realistic JWT payload sizes/claims.
- High QPS, concurrency, request bursts.
- JWKS endpoint latency/outage và unknown `kid`.
- AS introspection latency/error baseline.
- Revocation event propagation và denylist hit.
- JWT signature verification CPU, allocation/GC.
- Protected API DB/business latency để tránh gán nhầm bottleneck.

**Đo p50/p95/p99, throughput, CPU, heap/GC, network, AS QPS và security staleness.** Một JWT path nhanh hơn 2 ms nhưng tạo 5 phút revoke exposure có thể không đáp ứng risk policy.

### Ví dụ mô hình latency

```text
Opaque auth:
  local cache lookup
  + (cache miss ? network introspection + AS lookup : 0)
  + claim/authority policy

JWT auth:
  JWT parsing
  + signature verification
  + claims/profile validation
  + (unknown kid/JWKS refresh ? network : 0)
  + authorization policy
  + (revocation lookup if required ? network/cache : 0)
```

**Không benchmark JWT bằng cách tắt audience/issuer/expiry validators** hoặc dùng một public key hard-code để bỏ chi phí JWKS management mà production vẫn cần.

## 35. Rollback: giữ đường cũ đủ lâu để quay lại an toàn

Rollback không chỉ là đổi một feature flag. Phải xác định:

- AS còn khả năng phát opaque token hay không.
- RS còn introspection endpoint, credentials và network policy không.
- Opaque tokens đã cấp còn hạn bao lâu.
- JWT đã phát có được RS cũ chấp nhận không; nếu không, Client cần lấy token opaque mới.
- JWT signing keys/JWKS có thể bị retire hay phải giữ cho JWT còn hạn.
- Refresh token/grant state có thể tiếp tục refresh ra opaque hay đã chuyển hẳn.
- Cache/denylist/revocation event có tương thích khi chuyển ngược không.

### Rollback sequence minh họa

```mermaid
flowchart TD
    A[JWT canary regression] --> B[Stop new JWT issuance for cohort]
    B --> C[Route cohort to opaque issuance]
    C --> D[RS keeps JWT validator during JWT drain]
    D --> E[Client refreshes through approved opaque grant]
    E --> F[Monitor opaque introspection and revoke SLO]
    F --> G[After all JWTs expire/revoke, retire JWT path]
```

**Không gỡ JWT public key ngay khi stop issuance** nếu JWT đã phát còn hạn và có Client/RS hợp lệ vẫn dùng. Nếu key compromise là nguyên nhân rollback, đây là emergency security incident và có thể cần invalidate key ngay, chấp nhận blast radius.

**Không rollback bằng cách chấp nhận mọi Bearer token không xác định**. Mỗi format phải đi qua validator đúng và mọi failure đều deny.

## 36. Token coexistence và drain: khi nào có thể retire opaque?

Một token cũ có thể còn sống sau khi AS dừng phát token mới. Vì vậy **stop issuance** không đồng nghĩa **stop acceptance** ngay.

Ví dụ:

```text
Day 0: stop opaque issuance for orders cohort
Day 0–N: accept old opaque tokens until exp/revoke policy
Day N: last legitimate opaque token expired/revoked
Day N+: remove opaque manager and introspection caller credentials
```

Trước khi retire:

1. Telemetry theo token format cho thấy **opaque traffic = 0** trong thời gian đủ dài.
2. Không có Client legacy, batch job, service-to-service hoặc gateway còn gửi opaque.
3. Opaque token max lifetime + clock skew + retry/queue windows đã qua.
4. Refresh token flows không còn phát opaque cho cohort đó.
5. Rollback window được đóng theo change approval.
6. Security tests chứng minh JWT-only RS không chấp nhận opaque token.
7. AS introspection credentials và endpoint access được retire theo secret/IAM lifecycle.
8. Runbook, dashboards, client docs và ownership được cập nhật.

**Đừng retire introspection global** nếu một audience/RS khác vẫn dùng opaque. Decommission theo **issuer/client/resource cohort**.

## 37. Multi-resource và multi-tenant: migration không làm rộng audience

Một AS có thể phát token cho nhiều resources:

```text
orders-api:
  iss=auth-A
  aud=orders
  scope=orders.read

billing-api:
  iss=auth-A
  aud=billing
  scope=billing.read

profile-api:
  iss=auth-B
  aud=profile
  scope=profile.read
```

JWT migration cần giữ từng boundary:

- RS orders chỉ trust issuer/audience được cấu hình.
- Token billing không dùng ở orders dù cùng key/issuer.
- Multi-tenant claims chỉ có ý nghĩa khi AS contract ký và RS xác minh; tenant authorization vẫn kiểm membership/resource.
- Không dùng một `JwtDecoder` generic cho mọi issuer rồi bỏ audience validator.
- JWKS cache partition theo issuer; không chia sẻ key trust chỉ vì cùng tên `kid`.
- Key rotation một issuer không được làm đổi trust của issuer khác.

**`kid` không globally unique.** Cùng `kid` ở hai issuers có thể là hai public keys khác nhau; luôn lookup trong **issuer-specific trusted JWKS**.

Nếu Client cần gọi nhiều APIs, ưu tiên token riêng theo audience hoặc token exchange theo architecture. Một JWT multi-audience rộng làm tăng blast radius và khó kiểm soát quyền giữa resource owners.

## 38. Các lỗi migration thường gặp

1. Chuyển sang JWT nhưng giữ claims quá nhiều, lộ PII vì payload không mã hóa.
2. Dùng ID token thay access token.
3. Chỉ verify signature, bỏ issuer/audience/exp.
4. Tin `alg` hoặc `jku` do token gửi.
5. Dùng key từ JWKS issuer chưa allowlist.
6. Bỏ `typ`/access-token profile validation.
7. Scope mapping khác opaque flow làm rộng quyền.
8. `client_id` bị nhầm với `sub`.
9. Audience dùng wildcard hoặc chứa mọi APIs.
10. Xóa signing key cũ trước khi JWT cũ hết hạn.
11. Bắt đầu ký K2 trước khi RS fetch JWKS K2.
12. Unknown `kid` làm mỗi request fetch JWKS, tạo storm.
13. JWKS outage thì bỏ signature verification.
14. Cho JWT signature fail fallback qua opaque introspection.
15. Dựa vào số dấu chấm mà cấp trust cho token.
16. Dùng untrusted `iss` để fetch arbitrary JWKS URI.
17. Kết luận key rotation tương đương per-token revocation.
18. Không có revoke strategy cho JWT offline.
19. Nói JWT logout có hiệu lực ngay mà không có denylist/online state.
20. Cache JWT validation và quên recheck `exp`.
21. Không test `nbf`/clock skew/`iat` lifetime.
22. Refresh token và access token bị trộn.
23. Dual issuance nhưng không định nghĩa revoke relationship.
24. Feature flag cho Client tự chọn validator.
25. Shadow validation được dùng để quyết định allow dù primary path fail.
26. Không có common principal/authority parity tests.
27. Chuyển tất cả clients cùng lúc, không canary.
28. Retire opaque endpoint trước khi tokens cũ drain.
29. Rollback bỏ JWT key trong khi token còn sống, gây outage.
30. Giữ signing private key trong RS hoặc repository.
31. Dùng MAC secret chung cho nhiều RS độc lập mà không đánh giá trust boundary.
32. Không test token wrong audience nhưng signature valid.
33. Không test cross-tenant/object authorization.
34. Không kiểm DPoP/mTLS proof mỗi request sau migration.
35. Không monitor JWKS refresh, unknown kid, key age và signing failures.
36. Log raw JWT, access token hoặc authorization header.
37. Dùng JWT payload làm authorization source ở Client.
38. Tối ưu latency bằng cách tăng token lifetime ngoài policy.
39. Coi `active:false` opaque và JWT signature invalid là cùng một lỗi không phân loại.
40. Đánh dấu migration hoàn tất khi chỉ AS đã phát JWT, trong khi RS/Client legacy vẫn còn.

## 39. Checklist production và runbook migration

### 39.1. Checklist trước khi bắt đầu

| Hạng mục | Bằng chứng cần có |
| --- | --- |
| Business reason rõ? | Baseline AS QPS, p95/p99, availability và target |
| Revocation requirement được owner chấp thuận? | Revocation SLO và threat model |
| Inventory Clients/RS/gateways đầy đủ? | Owner, issuer, audience, grant matrix |
| JWT access-token profile được chọn? | RFC 9068 hoặc contract được document |
| Claims minimal và privacy-reviewed? | Token sample + data classification |
| Issuer/audience/scope contract thống nhất? | Test vectors và API owners signoff |
| Signing key nằm trong KMS/HSM? | Key custody and audit evidence |
| Algorithm allowlist cố định? | Negative tests for alg confusion |
| JWKS URI trusted và TLS verified? | Configuration review |
| Rotation overlap có timeline? | K1/K2 drill |
| Unknown kid refresh có coalescing/bounds? | JWKS outage/load tests |
| JWT validator check typ/iss/aud/exp? | Negative integration tests |
| Opaque path còn hoạt động trong overlap? | Real introspection tests |
| Dual routing không fallback? | Token-confusion tests |
| Principal/scope parity? | Opaque/JWT contract tests |
| Revocation strategy có triển khai? | AS commit→RS last-accept tests |
| Client refresh/lifecycle đã nâng cấp? | Client integration tests |
| DPoP/mTLS binding được giữ? | Sender-proof/cert tests nếu áp dụng |
| Telemetry không lộ credentials? | Log/trace/metric scan |
| Canary, rollback và drain criteria rõ? | Approved release plan |

### 39.2. Runbook khi JWT invalid spike sau rollout

1. Xác định cohort, issuer, audience, region, RS version và thời điểm deploy.
2. Phân loại: signature invalid, unknown `kid`, JWKS fetch error, issuer/audience/exp/typ failure, scope denial.
3. So JWKS key set và AS active signing `kid`; kiểm K2 đã publish trước khi signer chuyển chưa.
4. Kiểm clock drift và NumericDate units; không nới expiry một cách tùy tiện.
5. Kiểm Client có gửi **access token** đúng audience hay nhầm ID/refresh token.
6. Kiểm dual resolver chọn đúng validator; không fallback giữa managers.
7. Nếu JWKS endpoint down, giữ trusted cached keys theo policy; reject unknown keys.
8. Dừng mở rộng canary/issuance cohort; rollback issuance nếu contract regression.
9. Giữ JWT validator cho JWT còn hạn nếu không có key compromise; không xóa key tùy tiện.
10. Chạy lại active/revoked/wrong-aud/expired test vectors và kiểm security invariants.

### 39.3. Runbook khi revoke nhưng JWT vẫn được chấp nhận

1. Xác nhận AS authoritative revoke commit và loại revoke (token, grant, refresh family).
2. Kiểm JWT offline path có denylist/online state/event không; nếu chỉ `exp`, xác định revoke window đã được chấp thuận.
3. Probe từng RS pod/region bằng test token; ghi last successful new authentication.
4. Kiểm denylist cache/consumer lag, stale positive, event ordering và replica consistency.
5. Nếu key compromise, xử lý theo emergency key invalidation; nếu revoke per-token, không xóa key dùng chung một cách thiếu cân nhắc.
6. Contain theo policy, không bypass authentication để khôi phục availability.
7. Đo lại revocation staleness, kiểm token U unrelated và chạy regression tests.
8. Ghi rõ nếu kiến trúc hiện tại **không thể đáp ứng immediate revoke**, cập nhật design/SLO với security owner.

### 39.4. Exit criteria để đóng migration

- JWT issuance đã bật cho toàn bộ cohort trong phạm vi.
- Mọi RS liên quan verify signature/issuer/audience/profile đúng.
- Scope, tenant/object authorization tương đương opaque path.
- Key rotation và emergency key invalidation đã được diễn tập.
- Revocation behavior đúng SLO đã được phê duyệt.
- JWT/opaque overlap đã drain, không còn legitimate legacy traffic.
- Client refresh/logout/error handling ổn định.
- AS introspection credentials/path chỉ retire khi không còn consumer.
- Dashboard/runbooks/owners/documentation được cập nhật.
- Security, platform, RS và Client owners cùng sign off.

**“JWT issuance thành công” không phải migration complete.** Completion bao gồm mọi consumer, revocation/key lifecycle, rollback/drain và bằng chứng authorization không rộng hơn trước.

## 40. Câu hỏi tự kiểm tra, bài tập và ghi nhớ

### 40.1. Câu hỏi tự kiểm tra

1. Opaque access token khác JWT access token ở đâu về cách RS xác minh?
2. Vì sao JWT là định dạng token chứ không tự là OAuth access token?
3. RFC 9068 giải quyết vai trò gì trong JWT access token profile?
4. Vì sao ID token không thay access token dù cùng là JWT?
5. JWT JWS payload có được mã hóa mặc định không?
6. Vì sao signature valid chưa đủ để RS cho phép request?
7. `iss` và `aud` khác nhau như thế nào?
8. Vì sao orders-api phải reject JWT có audience billing?
9. Scope mapping phải được so sánh như thế nào giữa opaque và JWT?
10. `sub` khác `client_id` ở điểm nào?
11. `exp`, `nbf` và `iat` có vai trò gì?
12. JWT offline validation làm thay đổi revocation semantics như thế nào?
13. Short-lived JWT và `jti` denylist có tradeoff gì?
14. Vì sao revoke một signing key có blast radius lớn hơn revoke một `jti`?
15. JWKS là gì và RS lấy trust anchor từ đâu?
16. Vì sao RS không được tin `jku`/`x5u` do JWT gửi?
17. Vì sao thuật toán ký phải có allowlist?
18. Thứ tự publish K2, RS refresh JWKS và AS switch signer phải ra sao?
19. Giữ K1 trong overlap bao lâu?
20. Unknown `kid` khi JWKS outage cần xử lý thế nào?
21. Key compromise khác key rotation thường ở đâu?
22. Claims nào nên được tối thiểu hóa vì JWT payload có thể đọc?
23. Vì sao migration inventory phải gồm Client, RS, gateway và service-to-service?
24. Tại sao không chọn validator bằng cách đếm dấu chấm rồi cấp trust?
25. Vì sao không fallback sang opaque sau khi JWT signature validation fail?
26. `AuthenticationManagerResolver` hỗ trợ dual acceptance theo mô hình nào?
27. Vì sao common principal model vẫn cần giữ token format provenance?
28. Shadow validation có được quyết định allow/deny cho Client không?
29. Canary theo Client/audience cần những guardrails nào?
30. Dual issuance cần định nghĩa revoke relationship giữa hai tokens ra sao?
31. Khi stop opaque issuance, vì sao RS vẫn cần chấp nhận opaque token cũ trong overlap?
32. Khi nào được retire introspection endpoint?
33. Vì sao rollback không nên xóa JWT public key ngay nếu token còn hạn?
34. JWT cache cần hard-check `exp` trên mọi request không?
35. Test nào chứng minh JWT đúng signature nhưng wrong audience bị reject?
36. Làm sao đo revoke staleness trên tất cả RS pods/regions?
37. Khi JWT invalid spike, phân biệt unknown kid với wrong audience thế nào?
38. Tại sao Client không được dùng JWT payload tự quyết định authorization?
39. Những bằng chứng nào cần có trước khi migration complete?
40. Khi nào nên giữ opaque token cho một số resources thay vì chuyển toàn bộ?

### 40.2. Bài tập: migrate orders-api theo từng cohort

Giả định:

```text
Authorization Server:
  issuer = https://auth.test.example
  current opaque introspection = /oauth2/introspect
  planned JWT access token profile = RFC 9068
  JWKS = https://auth.test.example/.well-known/jwks.json
  signing algorithm = RS256

Resource Server:
  orders-api, Spring Boot 3.x / Spring Security 6.x
  audience = https://orders.test.example
  scopes = orders.read, orders.write

Clients:
  web-orders (confidential BFF)
  mobile-orders (public client)
  batch-orders (machine client)

Security requirements:
  issuer and audience exact match
  exp enforced on every request
  object/tenant authorization unchanged
  revocation staleness <= 5 seconds for admin operations
  standard read operations have an approved short revocation window

Rollout:
  sandbox -> 1% -> 10% -> 50% -> 100%
  opaque acceptance remains during drain window
```

**Nộp 12 đầu ra:**

1. **Decision record**: vì sao chuyển, vì sao giữ/loại opaque cho từng resource, tradeoff latency/revocation/privacy.
2. **Token contract**: header/claims, RFC 9068 profile, issuer, audience, scope, lifetime, algorithm và key IDs.
3. **Threat model**: key compromise, wrong audience, token confusion, stale revocation, PII disclosure, JWKS outage.
4. **JWKS/key lifecycle plan**: K1/K2 overlap, cache refresh, unknown kid, emergency invalidation và owner.
5. **RS JWT validator config** với issuer/audience/algorithm/profile validation; opaque validator còn chạy riêng trong overlap.
6. **Dual routing design** dùng route separation hoặc trusted AuthenticationManagerResolver, không fallback khi validation fail.
7. **Principal/scope parity tests** cho positive và negative token vectors.
8. **Revocation design/test** cho read và admin operations, đo AS commit→last RS acceptance.
9. **Client migration plan** cho web/mobile/batch, refresh, logout, audience và token storage.
10. **Canary/rollback/drain plan** với feature flags, exit criteria, telemetry và emergency key compromise path.
11. **Performance/observability plan**: RS p95/p99, AS introspection QPS, JWKS refresh, unknown kid, signature failures, revoke staleness.
12. **Completion evidence**: all RS/Clients migrated, opaque traffic drained, introspection retirement approved, security owners sign off.

### 40.3. Tiêu chí PASS

Migration design đạt khi:

- **JWT access token profile** được xác định rõ; không dùng ID token thay thế.
- RS xác minh **signature, algorithm, issuer, audience, time claims và access-token profile**.
- Claims tối thiểu, không lộ PII/secret; scope/authority không rộng hơn opaque flow.
- JWKS trust, key rotation, unknown `kid` và emergency key compromise có kế hoạch/test.
- Revocation window được đo và chấp thuận; operations nhạy cảm có cơ chế online state khi cần.
- Dual acceptance chọn đúng validator và **không fallback sau lỗi**.
- Shadow/canary không thay security decision chính.
- Rollback giữ đúng token validators/key overlap và không accept token unknown.
- Opaque path chỉ retire sau khi token cũ drain và mọi consumer chuyển.
- Có test wrong issuer/audience, expired/revoked, scope, tenant/object và sender binding.

**Ghi nhớ:** **Chuyển từ opaque sang JWT** thay đổi nơi đặt trust: opaque thường dựa vào **AS introspection và trạng thái token tập trung**, còn JWT access token cho phép RS **xác minh chữ ký và claims offline** bằng public key tin cậy. JWT theo **RFC 9068** không phải ID token; RS phải kiểm **signature/algorithm, issuer, audience, exp/nbf, token profile và scope**, rồi tiếp tục authorization tenant/object/sender-binding. **Revocation là tradeoff lớn**: JWT offline vẫn có thể được chấp nhận sau revoke cho đến `exp` nếu không có denylist, online check hoặc invalidation channel. **JWKS, signing-key rotation/compromise, claims privacy và cache freshness** trở thành trách nhiệm vận hành. Rollout an toàn theo **expand → migrate → contract**, dual validators không fallback, canary theo Client/audience, rollback/drain có kế hoạch và chỉ retire opaque khi mọi consumers đã chuyển. **Migration chỉ hoàn tất khi hiệu năng tốt hơn mà issuer/audience boundaries, authorization parity và revocation guarantees vẫn được chứng minh.**
