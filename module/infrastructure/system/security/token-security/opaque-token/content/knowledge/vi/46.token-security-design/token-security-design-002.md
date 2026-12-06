# Chọn loại token cho hệ thống OAuth 2.0

## 1. Bài toán: chọn token dựa trên yêu cầu bảo mật và vận hành

Một nền tảng có nhiều API: orders-api, billing-api, profile-api và admin-api. Đội phát triển muốn dùng JWT vì không phải gọi Authorization Server (AS) ở mỗi request. Đội bảo mật lại muốn opaque access token vì có thể thu hồi tập trung và hạn chế dữ liệu lộ ra ngoài. Đội vận hành quan tâm latency, AS availability, cache và chi phí khi tăng traffic.

Không có một loại token tối ưu cho mọi hệ thống. Lựa chọn đúng phụ thuộc vào:

- **Revocation requirement:** token phải ngừng được chấp nhận nhanh tới mức nào?
- **Availability:** API có tiếp tục xác thực khi AS hoặc mạng tới AS bị lỗi không?
- **Privacy:** token có được phép mang claims mà Client/Resource Server có thể đọc không?
- **Trust distribution:** RS có thể quản lý signing keys, JWKS refresh và key rotation an toàn không?
- **Performance:** remote introspection, signature verification và state lookup có chi phí ra sao?
- **Operational maturity:** tổ chức có vận hành được cache, event invalidation, key lifecycle và incident response không?
- **Resource boundaries:** mỗi token dành cho API nào, scope nào và Client nào?

Bài **“Chọn loại token”** thuộc chương **“Thiết kế token security”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu module là hiểu opaque access token trong OAuth 2.0, phân biệt với JWT và cách Resource Server xác minh hiệu lực qua introspection; đồng thời thiết kế scope, audience, expiration, revocation, caching và resilience.

**Kết quả cần đạt:** đưa ra quyết định opaque/reference token hay JWT/self-contained access token cho từng resource, giải thích tradeoff, xác định contract AS–RS và nêu bằng chứng cần kiểm thử trước production.

## 2. Trước tiên phải phân biệt token type và token format

OAuth 2.0 định nghĩa vai trò và cách dùng token; JWT là một định dạng biểu diễn claims. Không nên xem “OAuth token” và “JWT” là hai loại đối lập hoàn toàn.

| Khái niệm | Vai trò |
| --- | --- |
| Access token | Credential Client gửi tới Resource Server để truy cập protected resource |
| Refresh token | Credential Client gửi tới AS token endpoint để xin access token mới |
| ID token | OIDC assertion dành cho Client về authentication event/user; không thay access token |
| Opaque/reference access token | Chuỗi token không tự mang claims có thể được RS xác minh; RS thường hỏi AS qua introspection |
| JWT access token | Access token dùng JWT claims; RS xác minh chữ ký và claims theo trust contract |
| JWS | JWT được ký hoặc MAC; payload thường có thể đọc, không tự được mã hóa |
| JWE | JWT được mã hóa; confidentiality phụ thuộc encryption profile/key handling |

Một opaque token có thể trông như chuỗi ngẫu nhiên, nhưng “không đọc được” không phải bằng chứng nó an toàn. Một JWT có ba đoạn cũng chưa chắc là access token hợp lệ. **Format classifier chỉ chọn validator; validator mới quyết định trust.**

### Không nhầm ba credential

- Client gửi **access token** tới API.
- Client gửi **refresh token** tới AS token endpoint.
- Client xử lý **ID token** theo OIDC authentication flow.

Gửi ID token tới API hoặc refresh token tới Resource Server là sai contract, dù chuỗi token có thể trông giống JWT.

## 3. Mô hình opaque/reference access token

Opaque/reference token là một reference tới trạng thái token do AS quản lý. RS không tự giải mã token để lấy quyền; RS gửi token tới introspection endpoint được cấu hình tin cậy.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    C->>A: Authorization grant
    A-->>C: Opaque access token T1
    C->>R: API request + Bearer T1
    R->>A: RFC 7662 introspection(T1)
    A-->>R: active + scope + aud + exp
    R->>R: Validate resource policy
    R-->>C: Protected response
```

AS là nguồn có thẩm quyền về token state. RS vẫn phải kiểm tra response đến từ đúng AS, đúng audience/resource, scope cần thiết, expiration và authorization nghiệp vụ.

**Opaque không có nghĩa “không cần validation”.** Nó chuyển phần xác minh trạng thái token sang AS; RS vẫn thực thi policy.

## 4. Mô hình JWT/self-contained access token

JWT access token thường chứa claims về issuer, subject, client, audience, scope và thời hạn. RS dùng public key đã tin cậy để xác minh chữ ký và claims mà không cần gọi AS cho mỗi request.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    participant J as JWKS endpoint
    participant R as Resource Server
    C->>A: Authorization grant
    A-->>C: Signed JWT access token
    R->>J: Fetch trusted public keys (startup/refresh)
    J-->>R: JWKS
    C->>R: API request + Bearer JWT
    R->>R: Verify signature, issuer, audience, time, profile
    R->>R: Check scope and business authorization
    R-->>C: Protected response
```

RS cần tin một issuer đã allowlist và JWKS URI được cấu hình đáng tin. Không tải key từ URL tùy ý do JWT header cung cấp. Signature hợp lệ không tự chứng minh audience, token profile, scope hoặc current revocation state.

**JWT offline validation không tự biết AS vừa revoke token.** Nếu cần revoke nhanh, phải thêm denylist, online state check, event invalidation hoặc một cơ chế tương đương.

## 5. So sánh opaque và JWT access token

| Tiêu chí | Opaque/reference | JWT/self-contained |
| --- | --- | --- |
| Nguồn trạng thái | AS token state qua introspection | Claims đã ký; state bổ sung nếu cần |
| Remote call | Thường có khi cache miss | Không cần mỗi request nếu offline |
| Revocation | AS có thể đổi active state; cache/event lag vẫn tồn tại | Offline RS thường chấp nhận tới exp nếu không có state check |
| Availability | Phụ thuộc AS/network khi cần introspection | Có thể xác minh bằng cached trusted key |
| Latency | Network + AS lookup khi miss | Parse + signature/claims validation |
| AS load | Tăng theo introspection misses | Chủ yếu issuance, JWKS refresh và optional online checks |
| Data exposure | Token string không tự tiết lộ claims | JWS payload thường đọc được |
| Key operations | RS giữ introspection caller credential | AS bảo vệ private key; RS phân phối/cache public keys |
| Cache | Cache introspection result và revocation state | Cache JWKS; denylist/online state nếu dùng |
| Failure modes | AS timeout, replica lag, stale positive cache | JWKS outage, unknown kid, key rotation, stale denylist |
| Multi-resource | Introspection response có thể áp resource-specific policy | Audience phải ràng buộc đúng resource |
| Operational complexity | AS availability, credentials, cache freshness | Signing keys, JWKS, profile validation, revocation strategy |

Không có cột nào luôn tốt hơn. So sánh phải dùng cùng workload, cùng security requirement và cùng failure assumptions.

## 6. Decision matrix theo yêu cầu hệ thống

| Yêu cầu nổi bật | Hướng lựa chọn thường phù hợp | Điều kiện bắt buộc |
| --- | --- | --- |
| Revoke tập trung, nhanh | Opaque/reference | Introspection availability, cache TTL và propagation SLO |
| RS cần xác minh offline khi AS gián đoạn | JWT | JWKS/key cache tin cậy, expiry và key compromise plan |
| Claims nhạy cảm không nên xuất hiện trong token | Opaque/reference hoặc JWT claims tối thiểu/JWE phù hợp | Data minimization; không coi JWS là encrypted |
| Rất nhiều API request, AS capacity hạn chế | JWT có thể phù hợp | Key lifecycle, issuer/audience/profile validation và revocation tradeoff |
| AS đã có token state tập trung và RS luôn online | Opaque/reference có thể phù hợp | AS HA, bounded timeout, circuit breaker và observability |
| Public Client/mobile, token dễ bị lộ | Cả hai đều có thể dùng | Short lifetime, secure storage, sender constraint nếu phù hợp |
| Admin/financial operation cần current state | Opaque hoặc JWT + online authorization/revocation check | Check gần điểm commit; không chỉ dựa offline signature |
| Nhiều issuer/resource độc lập | Cả hai, quyết định theo resource | Issuer allowlist, audience isolation và key/credential partition |

**Bảng là gợi ý ban đầu, không phải quy tắc tự động.** Ví dụ JWT có thể phù hợp cho high-volume read API, trong khi opaque hoặc online state check phù hợp cho admin operation cùng hệ thống.

## 7. Bắt đầu từ risk model, không bắt đầu từ framework

Trước khi chọn token, xác định:

1. Tài sản được bảo vệ: dữ liệu, tiền, hồ sơ, secrets, quyền admin.
2. Actor: Client hợp lệ, user, service account, attacker có token bị đánh cắp.
3. Threat: bearer replay, token theft, wrong audience, privilege escalation, key compromise, stale revocation.
4. Impact: đọc trái phép, thay đổi dữ liệu, giao dịch không hợp lệ, cross-tenant access.
5. Required response: thời gian tối đa để token bị revoke ngừng được chấp nhận.
6. Failure policy: API làm gì khi AS, JWKS, database, event bus hoặc network lỗi?

Ví dụ:

```text
orders.read:
  impact: medium
  revoke objective: bounded, e.g. 30 seconds
  availability: tolerate short AS outage

admin.user.disable:
  impact: high
  revoke objective: near-real-time
  availability: require current authorization state
```

Các con số chỉ là ví dụ. Owner bảo mật và product phải thống nhất risk acceptance trước khi cấu hình TTL hoặc cache.

## 8. Revocation requirement là driver quan trọng

Hãy hỏi chính xác “revoke nhanh” nghĩa là gì:

- Từ lúc user bấm logout?
- Từ lúc AS commit revoke state?
- Từ lúc event được publish?
- Từ lúc RS cuối cùng reject request mới?
- Có bao gồm request đã authenticate nhưng transaction chưa commit không?

Định nghĩa SLO bằng mốc có thể đo:

```text
revocation_staleness =
  last_successful_new_authentication_at_any_RS
  - authoritative_revocation_commit_at
```

Ví dụ một API đọc thông thường có SLO nội bộ 5 giây:

```text
AS commit revoke:                12:00:00.000
Last RS pod accepts new request: 12:00:03.200
Observed staleness:              3.2 seconds
SLO:                             <= 5 seconds
Result:                          PASS
```

Đây là **ví dụ SLO do hệ thống lựa chọn**, không phải thời hạn bắt buộc trong RFC 7009 hoặc RFC 7662. Một API chuyển tiền/admin có thể cần kiểm tra online mạnh hơn; một API đọc ít rủi ro có thể chấp nhận cửa sổ khác sau khi threat model được duyệt.

Opaque token thường thuận lợi khi cần hỏi AS về current state, nhưng positive cache có thể làm stale acceptance. JWT offline thường có residual window tới exp nếu không có state propagation. **Không loại nào bảo đảm revoke tức thì nếu architecture không có cơ chế và kiểm thử tương ứng.**

## 9. Privacy: JWT payload không phải nơi giấu dữ liệu

JWS ký claims để kiểm integrity/authenticity; payload thường Base64URL-encoded và có thể đọc được. Không đưa password, secret, access credential khác, dữ liệu cá nhân không cần thiết hoặc dữ liệu nhạy cảm vào JWS payload.

Opaque token giảm việc lộ claims trực tiếp trong token string, nhưng:

- Introspection response vẫn chứa metadata nhạy cảm.
- RS có thể log hoặc cache response không an toàn.
- Token store và audit logs vẫn cần access control/retention.
- Token raw vẫn là bearer credential và cần bảo vệ.

JWE có thể cung cấp confidentiality nếu encryption profile/key management đúng, nhưng tăng complexity. **Không chọn JWE chỉ để thay data minimization.** Ưu tiên chỉ đưa claims mà resource thật sự cần.

## 10. Availability: xác thực có thể phụ thuộc dịch vụ nào?

Với opaque:

- AS introspection endpoint phải có HA, TLS và caller authentication.
- RS cần bounded connect/read timeout, connection pool và circuit breaker.
- Positive cache có thể giảm dependency nhưng tạo revocation staleness.
- Khi AS không thể xác minh, không được biến lỗi thành active=true.

Với JWT:

- RS có thể tiếp tục dùng public keys đã tin cậy trong cache khi JWKS endpoint tạm thời down, theo key policy.
- kid chưa biết mà không lấy được JWKS mới thì phải reject.
- Không bỏ signature verification khi JWKS outage.
- Nếu cần revocation online, JWT path vẫn phụ thuộc state service/event/denylist.

**JWT giảm remote call cho authentication không đồng nghĩa hệ thống không còn dependency.** Business authorization, tenant lookup, account status và revocation có thể vẫn cần dữ liệu online.

## 11. Performance: so sánh chi phí đúng cách

Opaque request có thể tốn:

```text
Bearer extraction
+ cache lookup
+ (cache miss ? network introspection + AS state lookup : 0)
+ response validation
+ scope/audience/business authorization
```

JWT request có thể tốn:

```text
Bearer extraction
+ JWT parse
+ signature verification
+ issuer/audience/time/profile validation
+ (revocation/tenant lookup if required)
+ scope/business authorization
```

Benchmark phải đo p50/p95/p99, throughput, CPU, heap/GC, network, AS QPS, JWKS refresh và revocation staleness. Đừng tắt audience/issuer/expiry checks để làm JWT nhanh hơn; đừng cache opaque quá lâu chỉ để giảm AS QPS.

## 12. Cache là một phần của security design

Opaque positive cache lưu snapshot active=true. TTL càng dài, AS QPS càng thấp nhưng revoke staleness có thể càng lớn. Cần hard maximum age, không dùng expire-after-access để kéo dài positive state vô hạn, và kiểm exp trên mỗi hit nếu AS contract cung cấp expiry.

JWT thường cache JWKS/public keys. Đây là cache **trust key**, không phải cache kết luận token active. Cần refresh policy, unknown-kid behavior, coalescing để tránh refresh storm, overlap khi rotate keys và emergency invalidation khi key compromise.

Nếu JWT dùng denylist hoặc account/grant version, đó lại là một cache/state path khác với JWKS. Đừng gộp freshness của key với freshness của revocation.

## 13. Scope và authority phải có semantics giống nhau

Chọn opaque hay JWT không được làm thay đổi quyền mà Client nhận:

```text
Opaque introspection:
  active=true
  scope="orders.read orders.write"
  aud=["https://orders.example.test"]

JWT access token:
  iss="https://auth.example.test"
  aud=["https://orders.example.test"]
  scope="orders.read orders.write"
```

RS cần map scope thành authority theo cùng semantics. Không tự nâng orders.read thành orders.write, không dùng scope từ ID token, không coi role ở Client là quyền API.

**Authentication thành công chỉ tạo principal đã xác minh.** Authorization vẫn kiểm scope, audience, tenant membership, object ownership và policy nghiệp vụ.

## 14. Audience: giới hạn token vào đúng Resource Server

Mỗi resource nên xác định expected audience. orders-api không được chấp nhận token chỉ dành cho billing-api dù cùng issuer hoặc signing key.

Với opaque, AS introspection contract cần trả audience/resource metadata đủ để RS kiểm. Với JWT, RS xác minh chữ ký và claim aud theo exact resource policy.

Không dùng wildcard audience rộng để đơn giản hóa Client migration. Nếu Client gọi nhiều APIs, xem xét token riêng theo resource hoặc token exchange theo architecture.

## 15. Expiration và lifetime: token sống bao lâu?

Access token lifetime phải cân bằng:

- Short lifetime giảm thời gian replay nếu token bị lộ.
- Opaque introspection cho phép state revoke cập nhật sớm hơn, nhưng cache/replication vẫn tạo lag.
- JWT offline có thể tiếp tục được chấp nhận tới exp nếu không có online state.
- Token quá ngắn làm tăng refresh traffic, AS load và trải nghiệm Client.
- Token quá dài tăng blast radius của credential bị lộ.

AS phải enforce maximum lifetime; RS phải kiểm expiration theo contract. exp trong JWT dùng NumericDate; exp trong opaque introspection response là metadata AS nếu được phát hành. Không giả định RFC 7662 bắt buộc mọi AS phải trả exp.

## 16. Sender-constrained token: khi Bearer risk quá cao

Nếu token có thể bị copy/replay, đánh giá:

- **DPoP (RFC 9449):** Client tạo proof gắn với public key; RS kiểm proof, token binding, method/URI, thời gian, nonce và replay policy.
- **mTLS-bound access token (RFC 8705):** token gắn certificate; enforcement point kiểm certificate hiện tại và confirmation claim.

Sender constraint có thể kết hợp với opaque hoặc JWT tùy AS/RS support. Nó không thay thế expiry, scope, audience hoặc revocation. Nếu key/certificate bị compromise, token vẫn có thể bị sử dụng bởi attacker có proof tương ứng.

## 17. Chọn opaque khi nào?

Opaque/reference token thường là ứng viên tốt khi:

- AS cần giữ token state tập trung và muốn RS hỏi current active status.
- Revocation trước expiry là yêu cầu thường xuyên.
- Claims không nên được expose trực tiếp cho Client hoặc intermediaries.
- RS luôn có kết nối tin cậy tới AS, hoặc đã có cache/failure policy rõ.
- AS có thể đáp ứng introspection QPS, availability và latency.
- Resource cần policy tập trung thay đổi nhanh theo grant/account state.

Điều kiện để lựa chọn này thành công:

- Introspection endpoint có HA, TLS và client authentication.
- active, aud, scope, iss, exp contract rõ.
- Timeout/circuit breaker/fail-closed semantics.
- Positive cache TTL nằm trong revocation SLO.
- Không log raw token; HMAC/reference cache key được bảo vệ.
- Multi-region invalidation và replica lag được đo.

## 18. Chọn JWT access token khi nào?

JWT access token thường là ứng viên tốt khi:

- RS cần xác minh offline và không muốn introspection mỗi request.
- AS có signing-key infrastructure trưởng thành.
- Token claims có thể tối thiểu hóa và không chứa dữ liệu cần giữ bí mật.
- Revocation window tới expiry hoặc một cơ chế state bổ sung được chấp thuận.
- JWKS distribution, key rotation, unknown-kid và emergency compromise có runbook.
- RS có thể enforce đúng issuer, audience, token profile, time claims và scope.

Điều kiện để lựa chọn này thành công:

- Private key được bảo vệ bằng KMS/HSM hoặc cơ chế tương đương.
- Algorithm allowlist cố định, không tin alg từ token.
- JWKS URI được cấu hình tin cậy theo issuer allowlist.
- Kiểm signature, iss, aud, exp, nbf, access-token profile và scope.
- Có strategy cho revoke/disable account nếu offline JWT không đủ.
- Không coi ID token là access token.

## 19. Khi nào hybrid là quyết định hợp lý?

Một tổ chức có thể dùng **opaque cho admin/billing operations** cần current state và **JWT cho high-volume read APIs** cần offline validation. Quyết định phải theo từng resource/audience và risk tier.

```mermaid
flowchart TD
    A[Client requests access token] --> B{Resource risk and operating needs}
    B -->|Current state / fast revoke| O[Opaque reference token]
    B -->|Offline validation / high volume| J[JWT access token]
    O --> I[RS introspection + bounded cache]
    J --> V[RS signature + claims validation]
    I --> P[Common authorization policy]
    V --> P
    P --> D[Scope, audience, tenant, object, sender checks]
    D --> R[Allow or deny]
```

Hybrid không có nghĩa RS thử mọi validator cho cùng token tới khi một validator chấp nhận. Mỗi cohort/resource phải có routing contract rõ; khi validator được chọn thất bại thì reject, không fallback.

## 20. Các dấu hiệu cho thấy chưa nên chọn JWT offline

Hãy dừng lại và giải quyết các điểm sau trước:

- Không có owner cho private signing key.
- Không có JWKS endpoint/rotation runbook.
- RS không kiểm audience hoặc issuer chính xác.
- Không biết token là access token hay ID token.
- Revocation cần tức thì nhưng không có denylist/online state/event.
- Claims chứa PII/secret mà không có privacy review.
- kid unknown gây mỗi request fetch JWKS.
- Không có kế hoạch key compromise/emergency invalidation.
- RS dùng một decoder generic cho nhiều issuer mà không partition trust.
- Client có thể tự chọn issuer/JWKS URL qua request parameter.

**JWT không tự động an toàn hơn opaque.** Nó chỉ chuyển nơi đặt trust và một phần trách nhiệm vận hành từ introspection state sang signing-key/claim validation.

## 21. Dùng scoring model để biến preference thành quyết định có thể review

Khi nhiều nhóm bất đồng, dùng scoring model để ghi rõ tiêu chí và trọng số. Ví dụ dưới đây minh họa một hệ thống có yêu cầu revoke khá nghiêm ngặt:

| Tiêu chí | Trọng số | Opaque (1–5) | JWT offline (1–5) |
| --- | ---: | ---: | ---: |
| Revoke nhanh/current state | 30% | 5 | 2 |
| Availability khi AS down | 15% | 2 | 5 |
| Privacy của claims | 15% | 5 | 3 |
| Latency/throughput | 15% | 3 | 5 |
| Operational maturity hiện tại | 15% | 4 | 2 |
| Scale AS/JWKS dependency | 10% | 3 | 4 |

Điểm tổng:

```text
score = sum(weight_i * rating_i)

opaque = 0.30*5 + 0.15*2 + 0.15*5
       + 0.15*3 + 0.15*4 + 0.10*3
       = 3.90

jwt    = 0.30*2 + 0.15*5 + 0.15*3
       + 0.15*5 + 0.15*2 + 0.10*4
       = 3.25
```

Điểm số không thay security review. Một tiêu chí hard constraint như “admin revoke trong 2 giây” không thể bị bù bởi latency tốt ở tiêu chí khác. Dùng scoring để minh bạch tradeoff, sau đó kiểm hard constraints riêng.

## 22. Ví dụ quyết định cho ba API khác nhau

| Resource | Yêu cầu | Lựa chọn gợi ý | Lý do/điều kiện |
| --- | --- | --- | --- |
| orders-read-api | QPS cao, read-only, chịu được revoke window đã duyệt | JWT access token | Offline validation giảm AS calls; lifetime ngắn và audience chặt |
| billing-refund-api | Giao dịch tài chính, account/grant state phải current | Opaque hoặc JWT + online authorization check | Kiểm trạng thái gần transaction commit; không chỉ signature |
| profile-api | Dữ liệu cá nhân, cần hạn chế claims exposure | Opaque hoặc JWT tối giản/JWE theo contract | Data minimization và privacy review; introspection response vẫn phải bảo vệ |

Đây là ví dụ thiết kế, không phải khuyến nghị chung cho mọi billing/profile system. Cần xác định transaction semantics, AS availability, data classification và revoke SLO thực tế.

**Một module có thể dùng nhiều token profiles.** Điều quan trọng là mỗi resource có trust contract riêng, không phải toàn bộ hệ thống phải đồng nhất một format.

## 23. Quyết định theo resource và audience, không theo “toàn công ty”

Tạo một record cho từng resource:

```yaml
resources:
  orders-api:
    audience: https://orders.example.test
    access-token-profile: jwt
    issuer: https://auth.example.test
    max-lifetime: 5m
    revocation-mode: short-lived
  admin-api:
    audience: https://admin.example.test
    access-token-profile: opaque
    issuer: https://auth.example.test
    max-positive-cache-age: 2s
    revocation-mode: introspection-plus-invalidation
```

Đây là **decision record minh họa**, không phải schema OAuth/Spring chuẩn. Giá trị 5 phút và 2 giây chỉ là ví dụ, phải xuất phát từ risk/SLO. Policy thật cần schema validation, owner, audit, rollout version và secrets management.

Khi tách resource:

- Mỗi RS có expected audience cụ thể.
- Mỗi issuer được allowlist riêng.
- Opaque introspection caller credentials tách theo RS/resource.
- JWKS cache partition theo issuer, không chỉ theo kid.
- Scope names và semantics được quản lý theo API contract.
- Một resource retire opaque không được vô tình tắt introspection của resource khác.

## 24. Multi-issuer và multi-tenant: không gom trust chỉ vì cùng format

Một hệ thống có thể nhận token từ nhiều AS:

```text
orders-api:
  trusted issuer: auth-customer
  audience: orders

partner-api:
  trusted issuer: auth-partner
  audience: partner-api

admin-api:
  trusted issuer: auth-workforce
  audience: admin
```

Các nguyên tắc:

- Chỉ trust issuer được cấu hình allowlist.
- Không lấy issuer/JWKS URI tùy ý từ untrusted request để fetch keys.
- Cùng một kid ở hai issuer không có nghĩa là cùng public key.
- JWT decoder/JWKS cache phải tách theo issuer.
- Opaque introspection phải gọi đúng AS và dùng credential của đúng RS.
- Tenant claim phải được xác minh từ trust source; authorization vẫn kiểm tenant membership và object ownership.
- Không cho Client tự chọn tenant/audience bằng header để nâng quyền.

**Format không tạo trust relationship.** Một JWT ký đúng bởi issuer không nằm trong allowlist vẫn phải bị reject.

## 25. Viết token contract trước khi triển khai

AS và RS cần thống nhất contract có version:

| Trường | Opaque introspection | JWT access token |
| --- | --- | --- |
| Issuer | AS identity/configured endpoint | iss claim và trusted issuer |
| Subject | sub nếu AS cung cấp | sub claim |
| Client | client_id theo AS contract | client_id hoặc profile claim đã thống nhất |
| Audience | aud/resource metadata | aud claim |
| Scope | scope metadata | scope claim |
| Expiration | exp nếu contract yêu cầu | exp claim |
| Token profile | AS endpoint/contract | typ/profile claims theo access-token profile |
| Sender binding | cnf/binding metadata nếu hỗ trợ | cnf claim theo profile |
| Revocation | AS active state | TTL/denylist/online check/event |

Contract phải định nghĩa:

1. Issuer exact value và trust configuration.
2. Audience semantics: string/array, matching rules và resource aliases.
3. Scope delimiter, case sensitivity, naming và mapping.
4. Subject/client identity semantics.
5. Required/optional claims và kiểu dữ liệu.
6. Clock skew, expiration và maximum lifetime.
7. Access-token profile, ví dụ RFC 9068 nếu AS/RS áp dụng.
8. Revocation behavior và SLO.
9. Sender-constraining behavior nếu có.
10. Versioning, backward compatibility và deprecation.

**Không để RS đoán claim name hoặc scope mapping.** Nếu AS đổi contract, cần versioning và rollout có kiểm soát.

## 26. Chọn JWT profile và claims tối thiểu

Nếu chọn JWT access token, hãy chọn profile cụ thể. **RFC 9068** định nghĩa JWT Profile for OAuth 2.0 Access Tokens. OIDC ID token là một loại token khác với mục đích khác; không thay thế access-token profile.

Claims thường cần xem xét:

| Claim | Mục đích | Guard |
| --- | --- | --- |
| iss | Ai phát token | Exact trusted issuer |
| sub | Subject được token đại diện | Identity semantics rõ |
| aud | Resource nhận token | Expected audience |
| exp | Hạn cuối | Reject khi hết hạn |
| nbf | Chưa có hiệu lực trước thời điểm | Validate với bounded skew |
| iat | Thời điểm phát | Lifetime/age policy nếu cần |
| jti | Token identifier | Chỉ hữu ích cho denylist nếu có state |
| client_id | Client đã xin token | Không nhầm với sub |
| scope | Quyền được cấp | Map sang authorities có kiểm soát |
| cnf | Sender binding | Verify proof/certificate mỗi request |

Không nhét email, phone, address, full profile hoặc dữ liệu nghiệp vụ vào JWT chỉ vì tiện truy cập. Claims có thể được đọc bởi bên sở hữu token. Nếu resource cần dữ liệu thay đổi nhanh, truy vấn domain service thay vì dùng claim cũ làm nguồn sự thật.

## 27. Spring Security 6: cấu hình opaque Resource Server

Ví dụ cấu hình properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: secret-manager-injected-at-runtime
```

Secret phải được cấp qua secret manager/workload identity phù hợp, không commit vào repository. Cấu hình thật cần TLS verification, timeout, connection pool, credential rotation và error mapping.

Filter chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersOpaqueSecurity {
  @Bean
  SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(opaque -> {}))
        .build();
  }
}
```

Đây là mẫu Servlet API cho API stateless nhận Bearer token qua Authorization header; chỉ disable CSRF khi API không dựa vào browser cookie/session. Nếu có cookie-based authentication, cần giữ và cấu hình CSRF phù hợp. Chain chỉ match orders path; ứng dụng cần chain khác bảo vệ phần còn lại.

Mặc định mapping authority từ scope cần được kiểm với AS response. Nếu claim format hoặc scope mapping khác, dùng custom introspector/converter có test. Không tạo Authentication khi introspection timeout hoặc response inactive.

## 28. Spring Security 6: JWT decoder phải kiểm issuer và audience

Ví dụ decoder dùng JWKS URI cố định, allowlist RS256, issuer validator và audience validator:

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

@Configuration
class OrdersJwtConfiguration {
  private static final String ISSUER = "https://auth.example.test";
  private static final String AUDIENCE = "https://orders.example.test";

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

Đây là ví dụ cho JWT JWS RS256. Production cần kiểm tra Spring Security version, bounded JWKS HTTP timeouts, cache/refresh policy, token access profile và các claim bắt buộc theo contract. Issuer/time validator mặc định không thay audience validator.

Trong filter chain:

```java
http.oauth2ResourceServer(oauth2 -> oauth2
    .jwt(jwt -> jwt.decoder(ordersJwtDecoder)));
```

**Signature valid nhưng audience sai phải bị reject.** Với access-token profile như RFC 9068, thêm profile/type validator phù hợp; không chấp nhận ID token chỉ vì nó cũng là JWT ký bởi cùng issuer.

## 29. Hybrid deployment: tách route/manager và không fallback

Nếu cùng một ứng dụng cần dual acceptance trong migration, ưu tiên tách route/resource hoặc dùng resolver với routing rule tin cậy. Không để Client gửi query parameter hoặc header tùy ý để chọn validator.

```text
Trusted routing decision:
  orders-v1 cohort -> configured opaque manager
  orders-v2 cohort -> configured JWT manager
  unknown/ambiguous -> reject

After manager selected:
  validation success -> continue
  validation failure -> reject
  never try the other manager as fallback
```

Candidate selection không phải validation. Không chỉ đếm dấu chấm trong token để quyết định tin JWT; opaque token có thể chứa dấu chấm. Nếu phải phân loại theo token string, classifier chỉ chọn một validator đã allowlist, reject ambiguous và không cấp quyền.

Khi migration kết thúc, xóa manager/credentials không còn dùng và test rằng legacy token bị reject trên mọi filter chain/gateway.

## 30. Failure policy: thiết kế behavior trước khi outage xảy ra

| Dependency/failure | Opaque | JWT offline |
| --- | --- | --- |
| AS introspection timeout | Cache miss: không tạo principal; fail closed | Không ảnh hưởng signature path nếu không cần online state |
| AS trả active=false | Reject | Chỉ biết nếu có online/denylist path |
| JWKS endpoint down | Không liên quan trực tiếp | Dùng cached trusted key theo policy; unknown kid reject |
| Revocation event lag | Positive cache có thể stale | Denylist/version state có thể stale |
| Local cache cold | Introspection call tăng | Signature verification và có thể JWKS fetch |
| Clock drift | Ảnh hưởng exp check nếu có | Ảnh hưởng exp/nbf/iat validation |
| Region partition | Introspection availability/replica policy | Cached keys có thể tiếp tục verify; online state có thể fail |

Đặt connect/read timeout, circuit breaker, bulkhead và bounded retry. Tránh retry storm khi AS down. **Fail closed** nghĩa không cấp quyền khi không thể xác minh theo policy; error response có thể là 401 invalid_token hoặc dependency-unavailable theo contract, không giả mạo trạng thái token.

## 31. Key management và JWKS: chi phí đi kèm JWT

Nếu chọn JWT:

- Private signing key chỉ nằm trong AS signing boundary/KMS/HSM phù hợp.
- RS chỉ cần public keys; không phân phối private key tới Resource Server.
- Algorithm allowlist được cấu hình cố định.
- JWKS URI lấy từ issuer trust configuration, không lấy từ untrusted token header.
- K1/K2 rotation có overlap: publish K2, RS fetch, AS switch signer, giữ K1 tới khi JWT K1 drain.
- Unknown kid gây refresh có coalescing và rate limit.
- Key compromise có emergency invalidation/incident runbook.
- Key cache được partition theo issuer.

**Key rotation không tương đương per-token revocation.** Thu hồi key có thể làm mọi token ký bằng key đó mất hiệu lực, gây blast radius lớn. Để revoke một JWT cụ thể, cần denylist/online state hoặc chờ exp.

## 32. Client handling: token format không làm thay đổi nguyên tắc lưu trữ

Client cần:

1. Chỉ gửi access token tới đúng resource/audience.
2. Giữ refresh token tại nơi bảo vệ phù hợp với loại Client.
3. Không lưu token trong URL, logs, analytics hoặc crash report.
4. Không dùng ID token thay access token.
5. Không tự decode JWT rồi tin claims để quyết định quyền API.
6. Refresh có single-flight/rotation handling để tránh race.
7. Xử lý 401 invalid_token khác 403 insufficient_scope.
8. Không retry refresh vô hạn khi AS lỗi.
9. Khi đổi token profile, nhận token mới từ AS; không sửa header/claims.
10. Xóa local credentials khi logout và gọi server-side revocation theo policy.

Public Client không thể bảo vệ client secret theo cách confidential Client làm; sử dụng authorization code với PKCE và các biện pháp phù hợp. Token format không thay thế Client authentication/authorization flow đúng.

## 33. Observability: đo chất lượng lựa chọn sau production

Metric taxonomy gợi ý (tên do ứng dụng định nghĩa):

```text
oauth_rs_authentication_attempts_total{
  resource_server, token_profile, outcome, reason_class
}

oauth_rs_introspection_latency_seconds{
  resource_server, outcome
}

oauth_rs_introspection_cache{
  resource_server, result="hit|miss|expired|invalidated"
}

oauth_rs_jwks_refresh_total{
  issuer_profile, result
}

oauth_rs_unknown_kid_total{issuer_profile}
oauth_rs_revocation_staleness_seconds{resource_server, region}
```

Không đưa raw token, subject, email, session ID, secret hoặc dynamic tenant ID vào metric labels. Dùng label hữu hạn và privacy-reviewed. Dashboard cần có:

- p50/p95/p99 auth latency theo token profile.
- Introspection QPS, AS errors, cache hit/miss và positive entry age.
- JWKS refresh, unknown kid, key age và signature failures.
- Revocation staleness trên mọi region.
- 401 invalid_token tách khỏi 403 insufficient_scope.
- Wrong issuer/audience/profile rejection.
- Dependency availability và circuit breaker state.

**Không dùng token profile metric đơn lẻ để kết luận bảo mật tốt.** Tăng JWT acceptance có thể che audience validator bị bỏ qua; cần negative test/probe và audit.

## 34. Test strategy: kiểm cả positive và negative contract

### Opaque test vectors

- Active token, đúng issuer/audience/scope.
- active=false sau revoke.
- Expired token hoặc thiếu expiry nếu contract yêu cầu.
- Wrong audience/issuer.
- Thiếu scope.
- AS timeout, 429, 5xx, caller credential invalid.
- Replica lag, stale positive cache, invalidation event duplicate/lost.
- In-flight loader hoàn tất sau revoke.
- Token U độc lập vẫn hoạt động sau khi revoke T1.

### JWT test vectors

- Signature hợp lệ với trusted key.
- Signature bị sửa hoặc key không nằm trong JWKS.
- Unknown kid và JWKS outage.
- Wrong issuer, wrong audience.
- Expired, nbf ở tương lai, iat/lifetime sai policy.
- ID token thay access token; profile/type sai.
- Algorithm ngoài allowlist hoặc alg none.
- Scope thiếu, tenant/object mismatch.
- jti denylist/online revoke path.
- Key rotation K1/K2 và emergency compromise.

### Parity tests

Với cùng test grant/identity, so sánh:

| Field | Opaque result | JWT result |
| --- | --- | --- |
| Issuer | AS metadata | iss |
| Subject | sub | sub |
| Client | client_id | client_id/profile claim |
| Audience | aud/resource metadata | aud |
| Authorities | scope mapping | scope mapping |
| Expiry | exp theo contract | exp |
| Sender binding | binding metadata | cnf/profile claim |

Không so sánh display name/email để kết luận hai principal cùng identity. Nếu subject semantics khác, cần identity mapping contract.

## 35. Benchmark: so sánh cùng điều kiện production

Workload cần:

- Cold/warm pods và cache hit/miss distribution thực tế.
- Request concurrency, burst và QPS đại diện.
- Token payload size/claim count realistic.
- Nhiều issuer/audience và key rotation.
- AS introspection latency/replica lag/outage.
- JWKS timeout/unknown kid/key refresh.
- Revoke event/denylist lookup nếu JWT cần online state.
- Business database/tenant authorization latency.

Đo p50/p95/p99, throughput, CPU, heap/GC, network, AS QPS, JWKS traffic, error rate và revoke staleness. Không benchmark bằng cách tắt issuer/audience/expiry validation hoặc tăng token lifetime ngoài security policy.

**Kết quả phải gồm cả performance và security freshness.** Một đường JWT nhanh hơn nhưng không đáp ứng revoke SLO không phải lựa chọn đạt yêu cầu.

## 36. Migration và coexistence: thay đổi từng resource

Một migration an toàn thường gồm:

1. Inventory Client, AS, RS, gateway, issuer, audience và grant.
2. Chốt token contract, revocation SLO, privacy và failure policy.
3. Chuẩn bị JWT signing/JWKS hoặc opaque introspection HA.
4. Test positive/negative vectors và principal/scope parity.
5. Bật token profile cho một cohort nhỏ.
6. Dual acceptance trong overlap với routing rõ và không fallback.
7. Stop legacy issuance, drain token cũ theo lifetime/revoke/cache budget.
8. Stop legacy acceptance theo cohort.
9. Gỡ credentials/cache/dependency chỉ khi không còn consumer.
10. Giữ rollback window, dashboards và owner.

Không retire introspection toàn cục nếu resource khác còn opaque. Không dừng chấp nhận token cũ trước khi thông báo và có cutoff được duyệt, trừ security incident yêu cầu hard revoke.

## 37. Incident response: xử lý theo loại token

### Opaque token bị lộ hoặc revoke không có hiệu lực

1. Revoke token/grant tại AS theo scope cần thiết.
2. Xác nhận authoritative commit.
3. Invalidate/tombstone mọi positive cache và event consumer.
4. Probe tất cả RS/gateway/regions.
5. Đo last successful new authentication và compare SLO.
6. Nếu stale acceptance vượt budget, xử lý như security incident.

### JWT signing key bị compromise

1. Kích hoạt emergency key response.
2. Ngừng ký bằng key bị compromise.
3. Publish trust/key status update và làm RS refresh/invalidate theo cơ chế đã thiết kế.
4. Xác định token/issuer/resource bị ảnh hưởng.
5. Rotate key và kiểm unknown-kid/JWKS cache.
6. Re-issue tokens/reauthenticate theo incident policy.
7. Không mở lại key/path bị compromise chỉ để giảm outage.

### JWT cụ thể cần revoke

Nếu offline RS chỉ kiểm chữ ký và exp, token có thể vẫn được chấp nhận đến exp. Dùng jti denylist, grant/account version hoặc online state check nếu security requirement cần revoke sớm. Không revoke signing key chung để chặn một token đơn lẻ nếu chưa đánh giá blast radius.

## 38. Anti-pattern khi chọn token

1. **Chọn JWT vì “nhanh hơn” mà không tính revocation.** Có thể vi phạm security SLO.
2. **Chọn opaque vì “an toàn hơn” mà không vận hành AS HA.** Introspection trở thành điểm lỗi.
3. **Coi JWT payload là encrypted.** JWS payload thường đọc được.
4. **Dùng ID token cho API.** Sai token purpose/profile.
5. **Chỉ kiểm signature.** Bỏ issuer/audience/time/profile.
6. **Tin alg/JWKS URL từ token.** Tạo algorithm/key injection risk.
7. **Audience wildcard cho mọi API.** Tăng blast radius.
8. **Cache opaque active=true quá lâu.** Revoke staleness tăng.
9. **Fail open khi AS timeout.** Không thể xác minh nhưng vẫn cấp quyền.
10. **JWT offline nhưng tuyên bố revoke tức thì.** Không có state propagation.
11. **Dùng một token cho mọi resource.** Khó giữ audience boundary.
12. **Chọn token type toàn công ty mà không xét risk từng API.** Có thể chọn sai cho admin/financial path.
13. **Không có issuer allowlist.** Trust có thể bị điều khiển từ request.
14. **Dùng một kid làm key identity toàn cục.** Kid chỉ có ý nghĩa trong issuer/JWKS context.
15. **Không có key rotation overlap.** K2 rollout có thể gây outage.
16. **Không có emergency key compromise plan.** Không biết containment khi private key lộ.
17. **Đưa PII/secret vào JWT.** Lộ dữ liệu qua token.
18. **Dùng subject làm cache key.** Trộn token scope/audience/state.
19. **Cho validator fallback khi validation thất bại.** Token confusion.
20. **Đánh giá chỉ bằng benchmark latency.** Bỏ qua privacy, revocation, availability và vận hành.

## 39. Câu hỏi tự kiểm tra và bài tập thiết kế

### Câu hỏi tự kiểm tra

1. OAuth access token và JWT khác nhau ở khái niệm nào?
2. Vì sao JWT không tự đồng nghĩa với access token?
3. Opaque/reference token được RS xác minh như thế nào?
4. RFC 7662 active biểu diễn điều gì?
5. JWT offline validation cần những trust inputs nào?
6. Vì sao signature valid chưa đủ để authorize?
7. JWS payload có được mã hóa mặc định không?
8. Khi nào JWE có thể cần thiết?
9. Vì sao opaque token không tự động bảo đảm revoke tức thì?
10. Vì sao JWT offline có thể tiếp tục được chấp nhận sau revoke?
11. Cache positive ảnh hưởng revoke SLO ra sao?
12. JWKS cache khác introspection cache ở điểm nào?
13. Vì sao issuer/audience phải được kiểm riêng?
14. Vì sao cùng kid ở hai issuer không thể dùng chung trust?
15. Khi nào chọn opaque cho admin API?
16. Khi nào JWT phù hợp cho high-volume read API?
17. Khi nào hybrid là hợp lý?
18. Vì sao hybrid không được fallback giữa validator?
19. Refresh token khác access token ra sao?
20. DPoP/mTLS giảm threat nào và không giải quyết threat nào?
21. Những failure modes nào phải có trong token decision record?
22. Cách đo revocation staleness end-to-end?
23. Khi nào cache positive phải fail closed?
24. Token profile RFC 9068 giải quyết mục tiêu gì?
25. Những test vectors nào chứng minh audience isolation?

### Bài tập: chọn token cho ba resource

Giả định:

```text
AS:
  issuer=https://auth.lab.example
  supports RFC 7662 introspection
  supports JWT access tokens and JWKS

Resource servers:
  catalog-api: read-only, high QPS
  payment-api: refund and transfer operations
  admin-api: disable account and rotate credentials

Requirements:
  catalog can tolerate a bounded 30-second revoke window
  payment/admin need current authorization at transaction commit
  no API accepts a token for another audience
  no raw token or PII in logs
  JWKS and introspection failures have explicit behavior
```

**Nộp 8 đầu ra:**

1. Token choice cho từng resource và lý do.
2. Risk matrix/threat model.
3. Issuer/audience/scope/token profile contract.
4. Expiration và revocation SLO.
5. Cache/failure policy cho opaque và JWT paths.
6. Key lifecycle/JWKS plan nếu dùng JWT.
7. Spring Security configuration/test vectors cho mỗi RS.
8. Decision record có tradeoff, assumptions, owners và điều kiện review lại.

## 40. Checklist quyết định và ghi nhớ

### Checklist trước khi chốt

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Token là access token hay ID/refresh token? | OAuth/OIDC flow contract |
| Resource nào nhận token? | Exact audience |
| Issuer nào được trust? | Allowlist và key/AS configuration |
| Revoke cần nhanh tới mức nào? | SLO từ AS commit tới last RS acceptance |
| AS outage thì xử lý thế nào? | Timeout/circuit/fail-closed policy |
| JWT signing/JWKS đã trưởng thành? | Key custody, rotation, emergency runbook |
| Claims có lộ dữ liệu nhạy cảm? | Data minimization/privacy review |
| Scope mapping có nhất quán? | AS–RS contract và parity tests |
| Cache có đúng freshness budget? | Hard TTL, invalidation, expiry guard |
| Sender binding có cần không? | Threat model và proof tests |
| Có nhiều issuers/resources? | Partition trust theo issuer/audience |
| Performance được đo đúng? | Comparable p95/p99 + revoke freshness |
| Rollback/migration có rõ? | Cohort, drain, no-fallback, owner |

### Ghi nhớ

**Chọn loại token là quyết định kiến trúc dựa trên risk, revocation, availability, privacy, performance và năng lực vận hành.** Opaque/reference token cho RS hỏi AS về current token state qua introspection, nhưng tạo remote dependency và cache/replica staleness. JWT access token cho phép RS xác minh offline bằng public key đã tin cậy, nhưng cần signing-key/JWKS lifecycle, issuer/audience/profile/time validation và revocation strategy bổ sung nếu cần chặn sớm. JWT không tự là OAuth access token; ID token và refresh token có mục đích riêng. **Không có lựa chọn an toàn chỉ nhờ format**: mọi resource phải có audience/scope contract, token lifetime, failure policy, privacy controls và test evidence. Có thể dùng hybrid theo từng resource/risk tier, nhưng routing phải rõ và không fallback giữa validators. Hãy chốt hard constraints trước, benchmark sau, rồi review lại quyết định khi traffic, threat model hoặc vận hành thay đổi.
