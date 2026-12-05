# Cache phân tán cho opaque token introspection: Redis, TTL, revocation và tính nhất quán

Một hệ thống OAuth 2.0 dùng **opaque access token** thường yêu cầu **Resource Server (RS)** gọi **Authorization Server (AS)** qua **token introspection (RFC 7662)** để biết token có `active` hay không, thuộc `audience` nào, có `scope` gì và đã hết hạn/thu hồi chưa. Nếu có nhiều instance RS, mỗi request đều hỏi AS thì băng thông, số kết nối, độ trễ và rủi ro AS bị quá tải tăng lên. **Cache phân tán** giúp nhiều replica chia sẻ kết quả introspection đã được xác minh, nhưng đồng thời tạo ra một **cửa sổ mà dữ liệu quyền có thể cũ**.

Trong chương **Introspection caching** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, **Cache phân tán** không đơn giản là thêm Redis rồi đặt `TTL=60s`. Đây là bài toán kết hợp **bảo mật token, trạng thái thu hồi, tính nhất quán liên vùng, isolation theo caller, concurrency và khả năng chịu lỗi**. Một token có thể được AS thu hồi sau khi kết quả `active:true` đã vào cache; hai RS có thể thấy phiên bản khác nhau; một lời gọi introspection đang bay có thể ghi lại dữ liệu active **sau** khi sự kiện thu hồi đã xóa cache.

> **Bất biến quan trọng:** Cache chỉ được tái sử dụng **bằng chứng xác minh do AS đáng tin tạo ra, còn trong hạn theo policy**. Nó không phải nguồn cấp token, không quyết định grant và không được “cứu” token khi AS/Redis lỗi bằng cách tự tạo `active:true`. **RFC 7662 nêu rõ kết quả có `exp` không được cache vượt thời điểm `exp`.** Với một token sender-constrained, cache introspection cũng **không thay** kiểm DPoP/mTLS proof trên từng HTTP request.

Bài sử dụng Spring Security Servlet/MVC và ví dụ Redis/Spring Data Redis, nhưng các nguyên tắc áp dụng tương tự cho Go, .NET, Node.js, gateway và các kiểu distributed cache khác. Các đoạn code phân biệt rõ **mẫu có thể tích hợp** và **pseudocode cần hiện thực theo hạ tầng**; không coi đoạn mã minh họa là một hệ thống revocation hoàn chỉnh.

## 1. Cache phân tán là gì trong luồng xác thực opaque token?

Một **cache cục bộ** nằm trong JVM của một RS replica; một **cache phân tán** được nhiều replica truy cập qua mạng, thường là Redis hoặc cụm cache tương đương.

| Kiểu | Nơi lưu | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Không cache** | Mỗi request gọi AS | Tối đa hóa độ mới từ AS | Latency, chi phí và phụ thuộc AS |
| **L1 local** | Memory từng RS pod | Nhanh, không cần network | Mỗi pod stale khác nhau; invalidation khó |
| **L2 distributed** | Redis/cụm cache dùng chung | Chia sẻ hit giữa nhiều pod, TTL tập trung | Thêm phụ thuộc Redis, consistency và privacy |
| **L1 + L2** | Local trước, Redis sau | Giảm tải Redis/AS | Hai tầng TTL + invalidation, phức tạp hơn |
| **Authoritative token store** | AS/token database | Nguồn trạng thái grant/revoke | **Không đồng nhất** với cache ở RS |

Ví dụ bốn pod Orders API cùng phục vụ T1. Không có shared cache, cả bốn có thể introspect T1 gần như đồng thời. Với L2 Redis, pod A xác minh rồi lưu metadata ngắn hạn; các pod khác dùng record đã xác minh **trong đúng phạm vi policy được cho phép**.

**Không mặc định Spring Security opaque Resource Server có Redis cache hoặc revocation invalidation tích hợp.** `OpaqueTokenIntrospector` là interface xác minh token; muốn caching phải thiết kế/wire implementation hoặc decorator phù hợp, rồi kiểm chứng trên đúng Spring Security version.

## 2. Kiến trúc nhiều RS replica và các ranh giới tin cậy

```mermaid
flowchart LR
    CLIENT["OAuth Client"] --> GW["Trusted Gateway / TLS"]
    GW --> R1["RS pod A"]
    GW --> R2["RS pod B"]
    GW --> R3["RS pod C"]
    R1 --> REDIS[("Redis distributed introspection cache")]
    R2 --> REDIS
    R3 --> REDIS
    R1 --> AS["Authorization Server /introspect"]
    R2 --> AS
    R3 --> AS
    AS --> DB[("Authoritative token/grant store")]
    AS --> OUTBOX["Revocation outbox / event stream"]
    OUTBOX -. "Authenticated invalidation" .-> REDIS
```

**Bốn miền dữ liệu khác nhau:**

1. **Raw access token** do client gửi là **bearer secret**, không phải một cache key được phép log.
2. **AS token/grant store** là nguồn trạng thái có thẩm quyền cho `active`, revoke, expiry và scope/audience.
3. **RS distributed cache** là bản sao **có thời hạn**, có thể stale; được dùng làm bằng chứng trong giới hạn AS–RS policy.
4. **RS authorization** quyết định API scope, audience, tenant, object ownership tại request hiện tại; không được bỏ qua chỉ vì cache hit.

Một Redis shared cluster có thể phục vụ nhiều ứng dụng, nhưng điều đó **không cho phép** metadata token của RS A tự động được sử dụng hoặc xem bởi RS B. Introspection theo RFC 7662 có thể giới hạn metadata theo **authenticated caller**; cache phải bảo toàn ranh giới này.

## 3. RFC 7662 cho phép cache đến đâu?

**RFC 7662 mục 4 — Security Considerations** cho phép Resource Server cache introspection response và yêu cầu cân nhắc trade-off về tính cập nhật/chi phí. Các điểm cốt lõi:

- Cache ngắn → tăng số lần hỏi AS nhưng giảm thời gian dùng thông tin token cũ.
- Cache dài → giảm traffic AS nhưng tăng cửa sổ **revoked token vẫn được RS chấp nhận**.
- Môi trường nhạy cảm có thể **không cache** để giảm nguy cơ stale information.
- Nếu response có field `exp`, RS **MUST NOT cache vượt thời điểm `exp`**.
- Response `active:false` không cho biết vì sao token bị từ chối: invalid, unknown, expired, revoked hoặc caller không được quyền xem token.

### Hai trục “thành công” khác nhau

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

HTTP 200 nghĩa là **query introspection được xử lý ở tầng giao thức**; nó **không** có nghĩa token active. AS HTTP 401 do **RS introspection credential** sai lại là lỗi caller authentication, không phải bằng chứng access token của client đã bị thu hồi.

**Không cache HTTP 200 như `active:true` mà không parse `active` Boolean.** Không cache AS timeout, 401 client credentials, TLS error hay HTTP 5xx như kết quả `active:false`. Việc cache phải dựa trên **kết luận token đã được xác minh** và source đáng tin.

## 4. Mục tiêu thiết kế và bất biến bảo mật

Trước khi chọn Redis/TTL, viết một bản **cache contract**:

| Bất biến | Yêu cầu triển khai | Test chứng minh |
| --- | --- | --- |
| **Bounded freshness** | Không dùng positive result sau expiry/TTL | Clock test và Redis TTL test |
| **No cross-token reuse** | Hai token cùng `sub` không chia sẻ record quyền | Token A/B khác scope |
| **Caller isolation** | Phân vùng theo AS/issuer và RS introspection caller | RS A không đọc metadata RS B |
| **No fail-open** | Cache/AS outage không tự tạo principal | Fault injection |
| **Revocation bound** | Stale window có SLO và invalidation khi khả thi | Revoke trên mọi pod/vùng |
| **Cache value integrity** | Metadata không bị client hoặc pod ít quyền tùy ý sửa | ACL/AEAD/integrity tests |
| **Per-request authorization** | Cache hit vẫn kiểm audience/scope/object | Sai audience/tenant |
| **Sender proof validation** | DPoP/mTLS kiểm riêng mỗi request | Token đúng nhưng proof sai |
| **No secret leakage** | Cache key/log/metrics không lộ raw token | Redaction tests |
| **Failure isolation** | Redis/AS lỗi không gây unbounded retry/stampede | Load/chaos tests |

**Một giới hạn cần thừa nhận:** chỉ dùng Redis TTL và async invalidation **không thể hứa revoke tức thì tuyệt đối trên toàn vùng**. Nếu một nghiệp vụ đòi thu hồi gần như tức thời, cần AS online validation, trusted revocation ledger/generation store nhất quán mạnh, hoặc cơ chế đảm bảo tương đương.

## 5. Chọn kiến trúc: shared Redis, per-region Redis hay L1+L2?

| Kiến trúc | Độ trễ | Invalidation | Điểm yếu |
| --- | --- | --- | --- |
| **Một Redis cluster cho tất cả pod cùng vùng** | Thường thấp trong vùng | Một điểm invalidation tập trung | Redis outage ảnh hưởng mọi pod |
| **Redis riêng mỗi vùng** | Tốt cho dữ liệu cục bộ | Cần event fan-out và reconcile vùng | Event lag, clock, network partition |
| **L1 local + L2 Redis cùng vùng** | Tốt nhất ở hot token | Xóa L2 chưa chắc xóa L1 | Hai độ trễ revoke phải tính cộng |
| **Redis active/passive với failover** | Phụ thuộc failover | Cần kiểm replica lag/old snapshot | Record bị revoke có thể tái xuất hiện |
| **Không cache cho high-risk routes** | Chậm hơn | AS trực tiếp | AS availability/capacity trở thành critical path |

**L2 Redis không biến dữ liệu thành strongly consistent token truth**. Redis replication, failover, multi-master và event buses có ngữ nghĩa riêng. Dù một Redis write có ACK, điều đó **không đồng nghĩa** mọi RS/region đã nhận invalidation. Nếu đọc replica bất đồng bộ, RS có thể thấy một positive entry cũ sau khi primary đã xóa.

**Gợi ý quy hoạch:** bắt đầu với shared cache **trong cùng trust boundary/region**, kiểm TTL/revocation SLO rồi mới nhân rộng. Chỉ thêm L1 nếu đo được lợi ích và có cơ chế invalidation/quản trị rủi ro rõ; không đưa L1 vào chỉ vì Redis network call “vẫn còn vài millisecond”.

## 6. Cache key: đừng dùng token nguyên văn, user ID hay client ID

Một cache key sai:

```text
introspection:user-123
introspection:Bearer opq_secret_token_abc
introspection:client_id=sales-portal
```

Những key này gây rủi ro:

- `sub` hoặc `client_id` **không xác định duy nhất token**: một user có thể có nhiều token khác scope, audience, expiration và sender binding.
- Raw Bearer token trong Redis key có thể bị lộ qua monitoring, command tracing, key scans, backups, slowlog, ACL audit và incident exports.
- Cùng token string ở nhiều AS/caller contexts **không bảo đảm cùng metadata**.

### Key được thiết kế có chủ đích

```text
H = BASE64URL_NO_PADDING(HMAC-SHA256(cacheKeySecret, rawAccessToken))

KEY = oi:v4:<trustedIssuerId>:<trustedRsCallerId>:<policyProjectionVersion>:<H>
```

**Ý nghĩa các phần:**

- `oi:v4` là namespace/schema version.
- `trustedIssuerId` được lấy từ **cấu hình RS/server trusted routing**, không từ `X-Issuer` do client khai.
- `trustedRsCallerId` là identity RS được AS cho phép introspect, **khác** `client_id` của ứng dụng OAuth được cấp token.
- `policyProjectionVersion` cho phép tách cache khi field projection/authority policy thay đổi.
- `H` là **HMAC token fingerprint** dùng bí mật riêng cho cache key.

Không coi HMAC key là “mã hóa value”: nó chỉ bảo vệ việc dẫn xuất khóa và chống đoán token từ key tốt hơn một hash thường. **Payload của cache vẫn cần bảo vệ riêng**; người có quyền ghi value có thể làm sai metadata nếu không có kiểm soát integrity.

## 7. Java: tạo token fingerprint bằng HMAC-SHA256

Ví dụ một helper độc lập với Spring Security:

```java
package example.security;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CacheTokenFingerprint {
    private final byte[] hmacKey; // Từ secret manager; không log.

    public CacheTokenFingerprint(byte[] secretKeyBytes) {
        Objects.requireNonNull(secretKeyBytes, "cache HMAC key");
        if (secretKeyBytes.length < 32) {
            throw new IllegalArgumentException("HMAC key must be strong");
        }
        this.hmacKey = secretKeyBytes.clone();
    }

    public String of(String rawToken) {
        if (rawToken == null || rawToken.isEmpty()) {
            throw new IllegalArgumentException("token required");
        }
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                rawToken.getBytes(StandardCharsets.US_ASCII));
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(digest);
        } catch (java.security.GeneralSecurityException e) {
            throw new IllegalStateException("HMAC unavailable", e);
        }
    }
}
```

**Phạm vi mẫu:** OAuth Bearer token theo RFC 6750 thuộc ký tự ASCII; implementation cần validate header/parser trước khi gọi helper. Code minh họa tự clone key lúc khởi tạo, nhưng vận hành thực phải có **secret manager, key version, rotation và memory hygiene**.

**Không dùng token fingerprint làm log/metric label**: dù không phải raw token, nó là định danh ổn định có thể liên kết request/identity và tạo high-cardinality. Key string chỉ nên xuất hiện **bên trong cache**, không ra URL, response hoặc công cụ quan sát không được phân quyền.

## 8. Giá trị cache cần lưu những gì?

**Không serialize `Authentication`/`SecurityContext`/`OAuth2AuthenticatedPrincipal` mặc định nguyên object Java**. Những object đó phụ thuộc implementation class/version, có thể chứa credential hoặc metadata không cần; Java native serialization còn tạo bề mặt deserialization nguy hiểm.

Một projection **có schema tường minh**:

```json
{
  "schemaVersion": 4,
  "issuerId": "issuer-a",
  "rsCallerId": "orders-introspection-client",
  "policyVersion": "orders-v7",
  "active": true,
  "verifiedAtEpochMs": 1790000000000,
  "cacheExpiresAtEpochMs": 1790000008000,
  "tokenExpiresAtEpochMs": 1790000100000,
  "principalName": "user-123",
  "subject": "user-123",
  "clientId": "sales-portal",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "confirmation": {"jkt": "PUBLIC_KEY_THUMBPRINT_PLACEHOLDER"}
}
```

**Giá trị thời gian chỉ minh họa.** `verifiedAt` là thời điểm introspection được hoàn tất/AS trả lời tin cậy, còn `cacheExpiresAt` là **hạn tuyệt đối của cached evidence**, không phải thời điểm hết hạn token. `tokenExpiresAt` phản ánh `exp` của AS nếu có. Một số AS trả `scope` dưới dạng chuỗi trên HTTP nhưng thư viện chuẩn hóa thành `Collection<String>`.

### Cần đảm bảo gì khi serialize?

1. Chỉ lưu **field cần cho RS**, không lưu raw token, refresh token, introspection Basic credential, access token ID nhạy cảm hoặc full AS JSON nếu không cần.
2. Field `aud`, `sub`, `scope`, `exp` và `cnf` phải được **validate schema** theo hợp đồng và không tự tạo khi thiếu.
3. Các field cần cho quyền object/tenant phải có **provenance** đáng tin; không lấy từ query/header client.
4. Cache payload cần **integrity**: Redis ACL/TLS + giới hạn writers; khi trust boundary cần, dùng **AEAD/MAC có quản lý key** với AAD gắn namespace/issuer/caller/policy.
5. Khi decode, **không bật Jackson default typing/polymorphic deserialization cho JSON chưa tin cậy**.
6. `schemaVersion` và `policyVersion` phải được kiểm; không “cố” decode định dạng lạ rồi cho phép.
7. Nếu projection không thể giữ đủ `cnf`/audience hoặc actor/tenant metadata cần thiết, **không cache** loại token đó cho đến khi contract đã rõ.

**Trong cached record, `active:true` không đủ.** Phải kiểm absolute validity, issuer, caller và policy version **trước khi** tạo lại principal.

## 9. Tính TTL theo `exp` và revocation SLO, không theo cảm giác

Với positive introspection cache, đặt:

- `t_verified`: thời điểm kết quả `active:true` hoàn tất xác minh.
- `T_policy`: TTL tối đa do security policy cho RS/operation.
- `T_revoke`: mức tối đa của stale window được chấp nhận cho AS/RS.
- `t_exp`: thời điểm token `exp` nếu AS cung cấp.
- `delta`: safety margin cho clock skew, network delay và xử lý.

**Hạn cache tuyệt đối**:

\[
t_{\text{cache-end}} = \min\left(
t_{\text{verified}} + T_{\text{policy}},
t_{\text{verified}} + T_{\text{revoke}},
t_{\text{exp}} - \delta
\right)
\]

Nếu `exp` không có, **không** được xem token có hạn vô tận: ứng dụng phải có contract rõ về thời hạn và TTL cho profile đó, hoặc **bỏ positive cache**. Khi `t_cache-end ≤ now`, không ghi cache và phải áp token-level expiration policy nếu cần.

**Lưu ý:** `T_revoke` phải là **phần thời gian dành cho cache trong tổng revocation SLO**, sau khi đã tính ngân sách cho AS state/replica lag, sự kiện, đồng hồ và các cache tầng khác. Không đặt `T_revoke` bằng toàn bộ SLO rồi cộng thêm event delay, vì như vậy thực tế có thể vượt SLO.

### Ví dụ tính toán

Trường hợp giả định:

```text
AS trả active=true lúc 10:00:00
exp của token lúc 10:00:50
T_policy = 20 giây
T_revoke = 12 giây
delta    = 2 giây

Hạn theo policy  = 10:00:20
Hạn theo revoke  = 10:00:12
Hạn theo exp     = 10:00:48
=> cacheExpiresAt = 10:00:12
=> TTL tại 10:00:02 = 10 giây, không phải 12 giây.
```

**Đặt TTL ở thời điểm ghi**, trừ đi thời gian đã trôi kể từ khi xác minh. Không mỗi lần cache hit lại `EXPIRE key 12s` hoặc ghi cùng record với TTL mới, vì như vậy tạo **sliding expiration** và kéo dài cửa sổ sử dụng token bị revoke.

**Clock skew:** hệ thống phải dùng synchronized clocks và kiểm cả epoch timestamp trong payload. TTL của Redis dựa vào server; kiểm absolute `cacheExpiresAt` và `exp` trong ứng dụng giúp chống việc key còn tồn tại ngoài giới hạn do failover/config/skew. Nếu không tin đồng hồ, chọn fail-closed.

## 10. Java: tính cache deadline có giới hạn và kiểm exp

Một ví dụ tính TTL từ response đã chuẩn hóa; dùng `Instant` hoặc epoch seconds theo schema của introspector:

```java
package example.security;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

final class PositiveCacheTtl {

    static Optional<Instant> deadline(
        Instant verifiedAt,
        Instant tokenExpiresAt,
        Duration maxPolicyTtl,
        Duration revocationTtl,
        Duration skewSafety,
        Clock clock
    ) {
        if (tokenExpiresAt == null) {
            return Optional.empty(); // No exp: không cache theo policy này.
        }
        if (maxPolicyTtl.isZero() || maxPolicyTtl.isNegative()
                || revocationTtl.isZero() || revocationTtl.isNegative()) {
            return Optional.empty();
        }
        Instant deadline = verifiedAt.plus(maxPolicyTtl);
        Instant revocationDeadline = verifiedAt.plus(revocationTtl);
        Instant expirationDeadline = tokenExpiresAt.minus(skewSafety);
        if (revocationDeadline.isBefore(deadline)) deadline = revocationDeadline;
        if (expirationDeadline.isBefore(deadline)) deadline = expirationDeadline;

        return Instant.now(clock).isBefore(deadline)
            ? Optional.of(deadline) : Optional.empty();
    }

    static Optional<Duration> ttl(
        Instant verifiedAt, Instant tokenExpiresAt,
        Duration maxPolicyTtl, Duration revocationTtl,
        Duration skewSafety, Clock clock
    ) {
        return deadline(
            verifiedAt, tokenExpiresAt, maxPolicyTtl,
            revocationTtl, skewSafety, clock
        ).map(end -> Duration.between(Instant.now(clock), end))
         .filter(d -> !d.isZero() && !d.isNegative()); // Java 17.
    }
}
```

**Lưu ý:** Code sử dụng `Duration.isNegative()` và `Duration.isZero()` để tương thích Java 17 (không dùng `Duration.isPositive()` có từ Java 18). Các ví dụ là **thuật toán minh họa**; production cần bảo vệ overflow, null, negative skew, response `exp` quá lớn/sai kiểu và chính sách về `nbf`. Quan trọng là **không được ghi Redis một TTL lớn hơn thời gian còn lại đến hạn tuyệt đối**.

## 11. Positive cache và negative cache có semantics khác nhau

| Loại record | Nguồn hợp lệ | TTL gợi ý theo policy | Hành vi khi hit |
| --- | --- | --- | --- |
| **Positive** | AS trả `active:true`, metadata đủ contract | Giới hạn bởi `exp`, revoke SLO | Tạo principal từ record đã xác minh, tiếp tục authorization |
| **Negative** | AS trả `active:false` cho request được xác thực | Ngắn, giới hạn size/rate | Từ chối token; không tiết lộ lý do |
| **Dependency failure** | Timeout, TLS, AS 401 caller, 429/5xx | **Không phải token-state cache entry** | Không cấp quyền, dependency unavailable |
| **Malformed response** | Thiếu `active`/JSON sai kiểu | **Không tạo positive/negative** | Không cấp quyền, alert contract |
| **Policy denial** | Audience/scope/object không đạt | Không lưu như AS token state | Xử lý tại RS, không gây nhầm cross-RS |

**AS trả `active:false` là thành công của remote call**, dù token bị từ chối. Đừng chuyển mọi negative result thành lỗi hạ tầng để circuit breaker OPEN khi có nhiều request dùng token sai.

### Vì sao negative cache cần bảo vệ riêng?

Attacker có thể gửi hàng triệu token ngẫu nhiên. Nếu mỗi `active:false` tạo một record dài hạn, Redis bị **cache pollution/DoS**. Giới hạn **maximum entries, per-caller rate limits, short TTL, admission policy** và không lưu metadata về token không tồn tại.

**Không tự suy `active:false` luôn vĩnh viễn:** một số token chưa tới `nbf` hoặc có visibility policy khác có thể trở thành active sau đó. Vì vậy negative cache phải có TTL thận trọng và căn cứ AS contract.

## 12. Spring Security: cache nên bọc OpaqueTokenIntrospector thế nào?

Interface cốt lõi:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@FunctionalInterface
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Đây là chữ ký chính, không phải bản sao đầy đủ source Spring Security. **Trả về principal đồng nghĩa token đã được xác minh hợp lệ trong context**. Vì vậy một distributed cache decorator **phải kiểm record còn hiệu lực/đúng context trước khi trả principal**, không chỉ vì `Redis GET` có dữ liệu.

Spring Security có `SpringOpaqueTokenIntrospector` (builder `withIntrospectionUri` từ các bản hiện đại, 6.5+) gọi AS theo RFC 7662. Một bố cục ít xâm lấn:

```text
BearerTokenAuthenticationFilter
  -> OpaqueTokenAuthenticationProvider
     -> TokenPolicyDecorator               (issuer/audience/expiry, authorities)
        -> DistributedCachingIntrospector   (cache-aside)
           -> SpringOpaqueTokenIntrospector (HTTPS POST introspection)
```

**Không cache toàn bộ `SecurityContext`**, không cache default-constructed `BearerTokenAuthentication` có raw token và không lưu framework `Authentication` giữa các request. Cache một **verified projection**, rồi dựng principal/phân quyền theo contract và chính sách RS đang chạy.

## 13. Mẫu Java cache-aside: tách codec, transport và chính sách

Thiết kế một decorator với các trách nhiệm rõ:

- **`CacheKeyFactory`** dẫn xuất HMAC key từ token và namespace được cấu hình.
- **`VerifiedRecordCodec`** chuyển principal đã xác minh thành **typed, integrity-checked payload**; kiểm schema/issuer/caller/absolute deadlines khi decode.
- **`StringRedisTemplate`** lưu/đọc value với TTL atomically.
- **`delegate`** là AS introspector.
- **`Clock`** giúp unit test TTL và expiry.

```java
package example.security;

import java.time.Duration;
import java.time.Instant;
import java.time.Clock;
import java.util.Objects;
import java.util.Optional;

import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class DistributedCachingIntrospector implements OpaqueTokenIntrospector {

    // Contract bắt buộc của codec:
    // - projection typed, chỉ thuộc tính AS-verified được phép;
    // - authentication/integrity check cho value khi cần;
    // - kiểm schema, issuer, RS caller, policyVersion;
    // - kiểm absolute cacheExpiresAt, exp, audience/confirmation fields;
    // - decode không chấp nhận Java default typing hoặc class tùy ý.
    public interface VerifiedRecordCodec {
        Optional<OAuth2AuthenticatedPrincipal> decodeValid(
            String value, Instant now);
        String encode(OAuth2AuthenticatedPrincipal principal,
            Instant verifiedAt, Instant cacheExpiresAt);
        Optional<Instant> tokenExpiration(OAuth2AuthenticatedPrincipal principal);
    }

    public interface CacheKeyFactory {
        String forToken(String rawToken);
    }

    private final OpaqueTokenIntrospector delegate;
    private final StringRedisTemplate redis;
    private final VerifiedRecordCodec codec;
    private final CacheKeyFactory keys;
    private final Clock clock;
    private final Duration maxPositiveTtl;
    private final Duration revokeBudget;
    private final Duration skew;

    public DistributedCachingIntrospector(
        OpaqueTokenIntrospector delegate,
        StringRedisTemplate redis,
        VerifiedRecordCodec codec,
        CacheKeyFactory keys,
        Clock clock,
        Duration maxPositiveTtl,
        Duration revokeBudget,
        Duration skew
    ) {
        this.delegate = Objects.requireNonNull(delegate);
        this.redis = Objects.requireNonNull(redis);
        this.codec = Objects.requireNonNull(codec);
        this.keys = Objects.requireNonNull(keys);
        this.clock = Objects.requireNonNull(clock);
        this.maxPositiveTtl = Objects.requireNonNull(maxPositiveTtl);
        this.revokeBudget = Objects.requireNonNull(revokeBudget);
        this.skew = Objects.requireNonNull(skew);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        String key = keys.forToken(token); // HMAC namespace; never raw token.
        try {
            String payload = redis.opsForValue().get(key);
            if (payload != null) {
                Optional<OAuth2AuthenticatedPrincipal> cached =
                    codec.decodeValid(payload, Instant.now(clock));
                if (cached.isPresent()) {
                    return cached.get(); // Chỉ verified, unexpired projection.
                }
            }
        } catch (DataAccessException cacheUnavailable) {
            // Availability policy: thử AS trực tiếp nếu được phép.
            // Không lấy stale payload hoặc tự tạo principal.
        }

        // Nếu AS trả active:false hoặc lỗi: exception được propagate.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        Instant verifiedAt = Instant.now(clock);

        Optional<Instant> tokenExpiry = codec.tokenExpiration(verified);
        if (tokenExpiry.isEmpty()) {
            return verified; // Contract chọn không cache khi thiếu exp.
        }
        Optional<Instant> cacheDeadline = PositiveCacheTtl.deadline(
            verifiedAt, tokenExpiry.get(),
            maxPositiveTtl, revokeBudget, skew, clock);

        if (cacheDeadline.isPresent()) {
            String safeValue = codec.encode(
                verified, verifiedAt, cacheDeadline.get());
            // Tính TTL sát lúc ghi, không reset absolute deadline.
            Duration remaining = Duration.between(
                Instant.now(clock), cacheDeadline.get());
            if (remaining.isNegative() || remaining.isZero()) {
                return verified;
            }
            try {
                // Redis SET với expiry trong một lệnh; không sliding refresh.
                redis.opsForValue().set(key, safeValue, remaining);
            } catch (DataAccessException cacheUnavailable) {
                // AS vừa xác minh thành công: có thể dùng verified cho request này.
            }
        }
        return verified;
    }
}
```

**Đây là skeleton có extension interfaces, không phải implementation production hoàn chỉnh.** `VerifiedRecordCodec` và `CacheKeyFactory` phải được hiện thực, test và bảo vệ secret, schema, integrity. Mã cố ý **không tự triển khai negative cache, lock chống stampede hoặc revocation fencing** — các lớp đó cần atomics ở những mục sau.

### Hai điều cần sửa trước khi dùng trong môi trường yêu cầu strict invalidation

1. Đoạn `redis.opsForValue().set(...)` có thể tạo **stale write sau revoke**; production phải dùng **version/generation CAS + tombstone hoặc kênh invalidation authoritative** ở mục 18–19, thay vì ghi vô điều kiện.
2. `cacheDeadline` được tính **một lần** và ghi trong payload, còn Redis TTL được tính lại sát lệnh `SET`. Trong production cần thêm safety margin cho thời gian xử lý/network giữa tính `remaining` và Redis thực thi; tuyệt đối không cộng lại TTL khi retry write. Cần kiểm `cacheExpiresAt` độc lập lúc đọc.

**Cache write failure** không phải bằng chứng token invalid. Nếu AS đã xác minh token ngay trước đó và chính sách cho phép, request hiện tại có thể tiếp tục; nhưng nếu hệ thống dùng Redis để kiểm **revocation marker bắt buộc**, việc bỏ qua Redis sẽ **không** an toàn. Trường hợp strict revocation phải fail-closed khi không đọc được marker.

## 14. Triển khai codec: chỉ dữ liệu typed, không deserialize Authentication

Một contract cấu trúc record (Java record Java 17+):

```java
import java.time.Instant;
import java.util.List;

record VerifiedTokenCacheRecord(
    int schemaVersion,
    String issuerId,
    String rsCallerId,
    String policyVersion,
    Instant verifiedAt,
    Instant cacheExpiresAt,
    Instant tokenExpiresAt,
    String principalName,
    String subject,
    String clientId,
    List<String> audiences,
    List<String> scopes,
    String confirmationJkt,
    String confirmationCertificateThumbprint
) {}
```

**Codec cần kiểm dữ liệu trước khi `new DefaultOAuth2AuthenticatedPrincipal(...)`**:

1. `schemaVersion` đúng số được hỗ trợ; không tự fallback schema cũ không rõ.
2. `issuerId`, `rsCallerId`, `policyVersion` trùng trusted configuration **chứ không trùng header client**.
3. `now.isBefore(cacheExpiresAt)` và `now.isBefore(tokenExpiresAt - safetySkew)`; không dựa vào Redis `PTTL` đơn độc.
4. Scope/audience theo **exact strings** và schema phù hợp; không substring hay custom role từ giá trị tự khai.
5. Chỉ tạo authorities từ `scope` đã xác minh, ví dụ `SCOPE_orders.read`; custom permission mapping phải có allowlist.
6. `cnf.jkt` hoặc `cnf["x5t#S256"]` được giữ nếu token sender-constrained; **không** coi có `cnf` là proof đã hợp lệ.
7. Không truyền payload có type/class từ JSON vào Jackson `enableDefaultTyping`.
8. Integrity: xác minh MAC/AEAD tag nếu cache value nằm trong một trust boundary không tuyệt đối.

**Một cached value không có `active` hợp lệ hoặc thiếu dữ liệu cần cho RS phải bị reject** và có thể xóa best-effort rồi hỏi AS. Không sửa dữ liệu thiếu bằng `Map.put("scope","*")` hay gán audience từ HTTP Host.

## 15. Spring Boot wiring với Redis và introspector

Với Spring Boot ứng dụng Servlet:

```xml
<!-- Fragment dependencies, versions do BOM tương thích quản lý. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
```

Ví dụ cấu hình (tên Redis property cần theo Spring Boot version):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
  data:
    redis:
      host: cache.internal.example.test
      port: 6379
      ssl:
        enabled: true
app:
  security:
    expected-audience: orders-api
    introspection-cache:
      positive-ttl: 12s
      revocation-budget: 12s
      expiry-skew: 2s
      policy-version: orders-v7
```

**Đây là mẫu cấu hình**, không phải lời khẳng định Boot tự tạo distributed introspection cache khi có Redis starter. `app.security.introspection-cache.*` là **properties ứng dụng tự định nghĩa và phải bind vào bean**. Redis client cần authentication/ACL, TLS verification, connect/command timeout và secret management phù hợp; chỉ bật `ssl.enabled` không thay mọi bước hardening.

Đường dây bean điển hình:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Value;
import java.time.Clock;
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionCacheConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        StringRedisTemplate redis,
        DistributedCachingIntrospector.VerifiedRecordCodec codec,
        DistributedCachingIntrospector.CacheKeyFactory keys,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String introspectionUri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String introspectionClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String introspectionClientSecret,
        @Value("${app.security.introspection-cache.positive-ttl}")
        Duration maxPositiveTtl,
        @Value("${app.security.introspection-cache.revocation-budget}")
        Duration revocationBudget,
        @Value("${app.security.introspection-cache.expiry-skew}")
        Duration expirySkew) {

        // Codec và key factory là beans có implementation thực tế riêng.
        OpaqueTokenIntrospector asDelegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(introspectionUri)
            .clientId(introspectionClientId)
            .clientSecret(introspectionClientSecret)
            .build();

        return new DistributedCachingIntrospector(
            asDelegate, redis, codec, keys, Clock.systemUTC(),
            maxPositiveTtl, revocationBudget, expirySkew);
    }
}
```

**Đây là wiring minh họa có chữ ký đầy đủ**, nhưng cần tự triển khai và đăng ký **`VerifiedRecordCodec` và `CacheKeyFactory`**, nạp HMAC/AEAD secrets an toàn và bổ sung fencing nếu dùng event-based revoke. Có thể chuyển `@Value` sang `@ConfigurationProperties` có validation. Builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` có trong Spring Security 6.5+; bản cũ hoặc stack reactive phải chọn API tương ứng. **Không** tự tạo bean cache rồi cho `SecurityFilterChain` lại dùng `introspector(...)` khác; phải test filter chain thực sự gọi wrapper.

## 16. Cache stampede và distributed single-flight

Khi một hot token hết TTL, **100 RS threads** cùng nhìn thấy miss rồi mỗi thread gọi AS. Đây là **cache stampede**; Redis dùng chung không tự ngăn nó.

```mermaid
sequenceDiagram
    autonumber
    participant A as RS pod A
    participant B as RS pod B
    participant R as Redis
    participant AS as Authorization Server
    A->>R: GET key T1 -> miss
    B->>R: GET key T1 -> miss
    A->>R: SET lock:T1 nonceA NX PX 2000
    R-->>A: acquired
    B->>R: SET lock:T1 nonceB NX PX 2000
    R-->>B: not acquired
    A->>AS: Introspect T1 (bounded timeout)
    AS-->>A: active=true
    A->>R: conditional write positive entry + TTL
    A->>R: release lock if owner nonceA
    B->>R: bounded poll/read cache
    R-->>B: verified entry if still valid
```

### Redis SET NX PX

```redis
SET oi:{fingerprint}:lock random-owner-nonce NX PX 2000
```

Ý nghĩa: chỉ tạo lock nếu key chưa tồn tại (**NX**), đồng thời đặt thời hạn **PX** để lock không tồn tại mãi khi pod chết. Đây là **gợi ý kỹ thuật**, không tự giải quyết lỗi cache value, revoke race hoặc consistency khi failover.

**Không làm**:

- Lock không TTL rồi để crash tạo deadlock.
- Khi không lấy được lock, chờ mãi hoặc trả cached positive đã hết hạn.
- Chỉ một lock theo mọi token, làm nghẽn toàn API.
- Dùng raw token trong tên lock hoặc log.
- Tạo retries liên tục mỗi vài millisecond từ mọi pod khiến Redis/AS quá tải.

**Nếu lock không lấy được và cache vẫn miss:** thử đọc/poll có **deadline rất ngắn**; nếu đến deadline chưa có verified entry, theo budget có thể **gọi AS trực tiếp giới hạn concurrency** hoặc trả dependency unavailable. **Không tạo principal từ dữ liệu chưa xác minh**.

## 17. Phát hành lock: tránh xóa lock của pod khác

Khi TTL của lock A hết trước khi AS trả lời, B có thể giành lock mới. A không được `DEL` lock một cách mù quáng vì sẽ xóa lock của B.

Một Lua script minh họa:

```lua
-- KEYS[1] = lock key, ARGV[1] = owner nonce của caller
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Các Redis phiên bản mới có khả năng conditional delete tương đương, nhưng **cần kiểm version và semantics**. Nếu dùng Lua/transaction trên Redis Cluster, các key tham gia thao tác atomic phải nằm **cùng hash slot** khi áp dụng nhiều keys.

**Dù release lock an toàn, vẫn chưa ngăn stale write:** một AS result được trả về từ trước khi revoke có thể được pod ghi sau khi event invalidation đã xóa cache. Vì vậy cần **fencing/versioning/tombstone** thay vì chỉ dựa vào single-flight lock.

## 18. Race condition quan trọng nhất: stale fill sau revoke

Kịch bản:

```mermaid
sequenceDiagram
    autonumber
    participant A as RS pod A
    participant AS as Authorization Server
    participant E as Revocation consumer
    participant R as Redis
    A->>R: Cache miss cho T1
    A->>AS: POST introspect T1
    AS-->>A: active=true (snapshot trước revoke)
    AS->>AS: Revoke T1 commit
    AS-->>E: Revocation event
    E->>R: DEL cached-positive:T1
    Note over R: Cache không còn T1
    A->>R: SET cached-positive:T1 active=true TTL=20s
    Note over R: Stale entry được tái tạo SAU revoke!
```

**Chỉ `DEL` cache key khi nhận event là chưa đủ.** Nếu có request đang introspect hoặc đang chờ lock, nó có thể viết lại cached positive sau khi invalidate. Một giải pháp thường dùng là **generation/fencing token**:

1. Trước khi gọi AS, đọc **generation `g0`** của token/context trong store tin cậy.
2. Khi AS revoke và event được xử lý, consumer **tăng generation** và đánh dấu **tombstone/revoked**, rồi xóa positive entry.
3. Trước khi ghi `active:true` vào cache, writer dùng **atomic compare-and-set**: chỉ ghi nếu generation vẫn bằng `g0` **và không có tombstone**.
4. Nếu generation thay đổi hoặc có tombstone, **không ghi positive**; tùy rủi ro có thể yêu cầu introspect lại hoặc từ chối cho request đó.

**Giới hạn quan trọng:** một AS revoke event **chưa được gửi hoặc chưa tới vùng đó** thì Redis không thể biết thay đổi. Fencing chỉ giải quyết **race sau khi store đã ghi nhận invalidation**, không tự cung cấp “revoke ngay lập tức toàn cầu”. TTL vẫn phải giới hạn stale window và cần đo lag của event pipeline.

## 19. Pseudocode: generation, tombstone và atomic write

Giả sử ba Redis keys cho một token/context đã HMAC:

```text
oi:v4:<issuer>:<caller>:{<fingerprint>}:positive    -> verified result
oi:v4:<issuer>:<caller>:{<fingerprint>}:generation  -> monotonic integer
oi:v4:<issuer>:<caller>:{<fingerprint>}:revoked     -> tombstone marker
```

**Các thành phần trong `{...}` là Redis Cluster hash tag**, giúp keys của **cùng token/context** thuộc cùng hash slot cho Lua atomic operation; `fingerprint` là HMAC output, không phải raw token. `issuer`/`caller` trong ví dụ là trusted, normalized identifiers; production cần kèm cả policy/issuance version khi phù hợp để tránh key collision. Dù các token ở hai issuer có thể cùng slot, **prefix vẫn tạo key khác nhau**; không được quên prefix này khi tính/cache invalidation.

### Luồng ghi positive an toàn hơn

```text
g0 = redis.GET(generationKey) OR 0

verified = AS.introspect(rawToken)  # remote call đáng tin
if verified.active != true:
    reject

result = redis.EVAL(atomicWriteIfUnchanged,
                    positiveKey, generationKey, revokedKey,
                    expectedGeneration=g0,
                    serializedVerifiedRecord,
                    remainingTtlMs)

if result == 0:
    # Có invalidate/revoke đồng thời hoặc state không chắc chắn.
    # Không lưu active result; recheck AS hoặc fail closed theo policy.
    reject_or_reverify
else:
    # Vẫn cần kiểm aud/scope/object khi request đi vào API.
    continue_authorization
```

### Atomic script minh họa

```lua
-- KEYS[1] positiveKey, KEYS[2] generationKey, KEYS[3] revokedKey
-- ARGV[1] expectedGeneration, ARGV[2] cache payload
-- ARGV[3] remainingTtlMs (đã tính nhỏ hơn absolute deadline)
local current = redis.call("GET", KEYS[2])
if not current then current = "0" end
if current ~= ARGV[1] then return 0 end
if redis.call("EXISTS", KEYS[3]) == 1 then return 0 end
local ttl = tonumber(ARGV[3])
if not ttl or ttl <= 0 then return 0 end
redis.call("SET", KEYS[1], ARGV[2], "PX", ttl)
return 1
```

### Atomic invalidation minh họa

```lua
-- KEYS[1] positiveKey, KEYS[2] generationKey, KEYS[3] revokedKey
-- ARGV[1] tombstoneTtlMs (>= token remaining lifetime + race margin)
redis.call("INCR", KEYS[2])
redis.call("PSETEX", KEYS[3], ARGV[1], "1")
redis.call("DEL", KEYS[1])
return 1
```

**Cảnh báo triển khai:**

- `generationKey` phải có vòng đời bảo đảm **không quay về 0 khi writer cũ còn chạy**; nếu key hết hạn/reset, có rủi ro **ABA**. Dùng monotonic durable generation/version hoặc TTL/bounded in-flight window đủ dài, và test.
- Tombstone TTL phải bao phủ thời gian token còn có thể được AS công nhận, độ trễ event/in-flight và nguy cơ key reuse. Không dùng tombstone hết quá sớm rồi chấp nhận record cũ.
- Redis Cluster atomic scripts yêu cầu keys cùng hash slot; không dùng transaction trải nhiều slot rồi giả định atomic.
- Nếu AS phát hành lại **cùng raw token value** sau revoke (không nên), cần issuance version/token identifier để tách thế hệ.
- Nếu Redis failover phục hồi snapshot cũ, generation/tombstone có thể mất; với SLO nghiêm ngặt cần durable ledger/AS source-of-truth check, không chỉ Redis volatile cache.
- Pseudocode **chưa phải implementation production đầy đủ**: thiếu idempotency, outbox delivery, authenticated event signature, lease/retry/observability, và mapping policy khác nhau.

## 20. Sự kiện revoke, outbox và idempotent invalidation

**Không nên** gửi raw bearer token trên message bus chỉ để tìm cache key. AS có thể công bố **token handle được bảo vệ**, token ID đã cấp hoặc một mapping key mà chỉ trusted invalidation consumers giải được. Các event cần:

| Field | Vai trò |
| --- | --- |
| `eventId` | Idempotency/deduplication cho at-least-once delivery |
| `issuerId` | Chọn đúng AS/trust namespace |
| `tokenId` hoặc protected cache reference | Xác định entry cần vô hiệu hóa mà **không phát raw token** |
| `revokedAt` | Audit và đo propagation lag |
| `generation` / sequence | Bỏ event cũ, giữ monotonic state |
| `grantId` / token family (nếu có quyền) | Invalidate nhiều token sau grant revoke |
| Authenticated producer metadata | Không tin event giả từ bên ngoài |

**AS commit trước rồi publish** là thứ tự cần bảo đảm bằng **transactional outbox hoặc cơ chế tương đương**. Nếu publish trước DB commit, RS có thể xóa cache nhưng AS vẫn trả active từ replica cũ và writer lấp lại. Nếu DB commit rồi publish thất bại, token bị revoke nhưng RS chưa biết; outbox cho phép retry bền vững.

**Idempotent consumer:** event trùng không được hạ generation hoặc “unrevoke” token. Với sự kiện theo thứ tự không đảm bảo, dùng monotonic sequence/version theo token/grant. **Pub/sub mất message không đủ** để đảm bảo revocation; có thể dùng durable stream/queue và **periodic reconciliation**.

**Đừng tự khẳng định revoke event bảo đảm tuyệt đối:** các event đến trễ, consumer lag, partition hoặc Redis failover vẫn làm stale cache có thể tồn tại trong TTL. Đo và công bố **thời gian tối đa được chấp nhận**, không thay bằng lời hứa “realtime” vô điều kiện.

## 21. Multi-region: cùng token nhưng có thể hai câu trả lời

Giả sử có hai vùng:

```text
Region A: RS-A -> Redis-A -> AS replica-A
Region B: RS-B -> Redis-B -> AS replica-B
Revocation event bus phân phối từ AS primary đến cả hai vùng.
```

Khi token T1 bị revoke, có thể:

- Redis-A đã xóa positive, Redis-B chưa nhận sự kiện.
- AS replica-A trả `active:false`, AS replica-B còn nhìn grant cũ vì replication lag.
- RS-B đọc Redis-B positive cũ và cho phép trong TTL.
- Event đến B nhưng writer đang bay lấp lại `active:true` nếu thiếu fencing.
- Failover sang Redis replica cũ làm key revoked tưởng đã xóa **tái xuất hiện**.

| Vấn đề đa vùng | Biện pháp |
| --- | --- |
| Event propagation lag | Durable stream, monitored consumer lag, reconciliation |
| AS replica consistency | AS bảo đảm token-state semantics và chịu trách nhiệm `active` |
| L1/L2 stale nhiều tầng | TTL L1 nhỏ hơn/equal L2, event invalidation và local deadline check |
| Redis failover/data resurrection | Absolute `cacheExpiresAt`, durable revocation ledger nếu cần |
| Region isolation | Key namespace theo issuer/caller/policy; ACL theo tenancy |
| Network partition | Không fail-open; cache hit chỉ trong TTL đã duyệt |
| Clock skew | NTP, safety margin, absolute expiry check; fail-closed nếu không chắc |
| Event order/duplicate | Monotonic generation và idempotent consumer |

**Không cố đảm bảo global revocation “ngay lập tức” chỉ bằng hai Redis clusters async**. Nếu operation nhạy cảm không chịu được propagation delay, cần **fresh authoritative validation** hoặc hệ thống trạng thái thu hồi có consistency mạnh.

## 22. Redis outage và AS outage: ma trận fail-closed

| Redis | AS | Cache data | Quyết định có thể chấp nhận |
| --- | --- | --- | --- |
| Healthy | Healthy | Hit positive chưa TTL | Có thể dùng record hợp lệ và tiếp tục authorization |
| Healthy | Healthy | Miss | Gọi AS, kiểm active, cache với TTL khi đủ contract |
| Healthy | AS timeout | Hit positive còn TTL | Có thể dùng **nếu policy đã duyệt**, không extend |
| Healthy | AS timeout | Miss/hết TTL | **Không cấp quyền**, dependency unavailable |
| Healthy | AS trả active:false | Miss | **401**; negative cache ngắn nếu policy cho phép |
| Redis down | AS healthy | Không đọc cache được | Có thể introspect **trực tiếp** nếu Redis chỉ là optimization |
| Redis down | AS down | Không đọc cache được | **Không cấp quyền**, có thể 503 |
| Redis down | AS healthy | Revocation tombstone bắt buộc ở Redis | **Không bypass tombstone**, phải fail-closed hoặc dùng nguồn authoritative khác |
| Redis stale replica | AS healthy | Positive không chắc đúng version | Không coi cache là nguồn tin cậy; revalidate |
| Redis data corrupted | AS healthy | Schema/MAC sai | Không tạo principal; loại record và kiểm AS |

**Lỗi Redis không phải `BadOpaqueTokenException`**: nó không chứng minh token inactive. **Lỗi AS cũng không phải `active:false`**. Cả hai đều không được “cứu” bằng principal mặc định.

### Circuit breaker đặt quanh AS

Một **CircuitBreaker** nên đếm **AS timeout/5xx/TLS**, không đếm token `active:false` như hạ tầng lỗi. Cache hit không cần đi qua breaker AS. Khi breaker OPEN và cache miss, RS **không có bằng chứng mới**; fail closed. Retry phải bounded và không retry token invalid hoặc client credential 401.

## 23. Audience, scope, principal và quyền object vẫn phải kiểm

Ví dụ T1:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "sales-portal",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Ngay cả cache hit:

```mermaid
flowchart TD
    H["Cache hit verified record"] --> TTL{"Cache deadline + exp còn hạn?"}
    TTL -- "Không" --> MISS["Không dùng cached principal"]
    TTL -- "Có" --> ASID{"Issuer/RS caller/policy version đúng?"}
    ASID -- "Không" --> MISS
    ASID -- "Có" --> AUD{"aud bao gồm orders-api?"}
    AUD -- "Không" --> DENY["Reject wrong audience"]
    AUD -- "Có" --> SCOPE{"SCOPE_orders.read đúng operation?"}
    SCOPE -- "Không" --> FORBIDDEN["403 insufficient_scope"]
    SCOPE -- "Có" --> OBJ{"Đúng user/tenant/order owner?"}
    OBJ -- "Không" --> DOMAIN["403/404 theo domain policy"]
    OBJ -- "Có" --> OK["Allow theo business logic"]
```

**Không cache “quyền vào `/orders/42`” vô thời hạn theo token**. Quyền đối tượng có thể thay đổi độc lập với token grant. Domain authorization phải đọc dữ liệu hiện tại hoặc có cache domain riêng được thiết kế consistency/SLO tương ứng.

**Client Credentials token không luôn có user subject**. `client_id` trong introspection response là OAuth client, khác RS introspection caller credential. Không tự gán `sub=client_id` rồi dùng làm quyền sở hữu order.

## 24. DPoP/mTLS: distributed cache không thay sender proof

Một opaque token có thể được AS sender-constrain:

- **DPoP (RFC 9449)**: metadata `cnf.jkt`; RS kiểm **DPoP proof JWT** ký bằng private key trên request hiện tại, kiểm `htm`, `htu`, `iat`, `jti`, `ath` và nonce khi cần.
- **mTLS (RFC 8705)**: metadata `cnf["x5t#S256"]`; RS kiểm client certificate đã được xác minh và thumbprint khớp.

**Cached introspection record** có thể chứa `cnf` đã xác minh, nhưng:

1. `cnf.jkt` chỉ là **ràng buộc token với public key**, không chứng minh client hiện tại có private key.
2. DPoP proof `jti` cần replay cache/atomic check **riêng theo mỗi request**; không cache “proof valid” một lần rồi dùng lại.
3. Header client certificate từ Internet **không đáng tin**; cần trusted TLS gateway context.
4. Nếu cache codec làm mất `cnf`, **không downgrade sender-bound token thành Bearer**.
5. Token active đã cache vẫn bị từ chối nếu proof sai/expired/replayed.

**Hai loại cache khác nhau:** distributed **introspection cache** lưu token state với TTL theo revoke SLO; **DPoP replay store** lưu proof `jti`/nonce trong cửa sổ chống replay và cần atomicity riêng. Đừng dùng cùng key/TTL semantics tùy tiện.

## 25. Privacy, encryption và Redis security hardening

Distributed cache thường có nhiều operator, pods và công cụ backup tiếp cận hơn local memory. Một lỗi ACL có thể cho phép actor ghi metadata `active:true` hoặc đọc dữ liệu chủ thể.

| Lớp bảo vệ | Điều cần làm |
| --- | --- |
| **Network** | Redis private endpoint, firewall/allowlist, TLS verify, không expose Internet |
| **Authentication** | Redis ACL user theo app/service, credential rotation, TLS/mTLS nếu áp dụng |
| **Authorization** | Read/write chỉ prefix của RS, không cho `KEYS *`/admin commands không cần |
| **Data minimization** | Chỉ lưu trusted projection cần cho AS–RS contract |
| **Data integrity** | AEAD/MAC cho record nếu trust boundary yêu cầu; strict schema/version |
| **At-rest encryption** | Storage snapshot/backups mã hóa, hạn chế operator access |
| **Secrets** | HMAC/AEAD keys trong secret manager, có key version/rotation |
| **Logs/APM** | Redact command args, raw token, cache value, subject/client/tenant |
| **Eviction** | Không dựa vào Redis eviction để “làm token invalid”; miss phải re-introspect |
| **Retention** | TTL phù hợp, backup retention/privacy deletion requirements |

### HMAC key rotation

Đổi HMAC secret sẽ đổi fingerprint/key; nên dùng **namespace version mới** và chấp nhận cold-cache miss/AS load spike có kiểm soát. **Không** thử đoán token cũ từ cache key, không dump toàn Redis để migrate sang key mới. Với key rotation, cân nhắc TTL ngắn, rollout per region và AS quota.

**Redis key HMAC không bảo vệ cache value khỏi sửa đổi.** Nếu actor có thể ghi value, nó có thể thay scope/audience/exp trong record. Để chống dữ liệu giả, cần **ACL writers đáng tin** và khi phù hợp dùng **authenticated serialization** (AEAD với AAD gắn issuer/caller/policy/key version).

## 26. Monitoring, SLO và kiểm toán cache phân tán

| Chỉ số | Ý nghĩa | Sai lầm cần tránh |
| --- | --- | --- |
| `cache_hit_total{result=positive/negative}` | Hit ratio, hiệu quả | Không gắn token/user/client ID |
| `cache_miss_total` | Lượng call có thể tới AS | Không nhầm miss với token invalid |
| `cache_decode_rejected_total` | Record sai schema/deadline/MAC | Không auto accept malformed data |
| `cache_write_skipped_total{reason}` | TTL≤0, stale generation, missing exp | Reason dùng allowlist cố định |
| `cache_stampede_lock_contention` | Mức đồng thời trên hot keys | Không ghi raw key vào metric |
| `introspection_request_total{outcome}` | active/inactive/timeout/AS 401 | AS `active:false` là remote-call success |
| `introspection_latency_seconds` | AS availability/performance | Tách hit vs remote call |
| `redis_command_latency_seconds` | Phụ thuộc Redis | Kết hợp pool saturation |
| `revocation_event_lag_seconds` | Độ trễ từ AS commit đến invalidate | Đo theo mọi region |
| `revoked_token_acceptance_window` | Thời gian RS còn nhận token sau revoke | Mục tiêu SLO bảo mật |
| `cache_tombstone_conflict_total` | Stale fill bị fencing chặn | Kiểm duplicate/out-of-order event |
| `redis_failover_total` | Rủi ro record resurrection | Kiểm generation persistence |

**Không lấy P95 cache hit latency làm bằng chứng revocation an toàn**. Latency tốt có thể đi kèm stale authorization. Cần đo **từ lúc AS commit revoke đến lúc mọi RS trong phạm vi từ chối token**, bao gồm L1/L2, replica lag, events và region failover.

### Alert gợi ý

- Positive cache hit rate bất thường giảm, AS RPS tăng đột biến.
- Redis pool saturation/timeout, AS circuit breaker OPEN đồng thời.
- Revocation event consumer lag vượt ngân sách.
- Nhiều stale generation write bị reject, khả năng event race tăng.
- Redis failover/restore khi chưa xác minh tombstone consistency.
- L1 hoặc Redis instance có positive entry quá absolute deadline.
- Log hoặc metrics xuất hiện raw Bearer token/client secret.

## 27. Unit test TTL, key isolation và codec

Các unit tests phải kiểm **logic chính** mà không cần dựng AS/Redis thật. Bảng:

| Unit test | Kết quả kỳ vọng |
| --- | --- |
| HMAC cùng token/key | Fingerprint deterministic |
| Token T1 khác T2 | Cache keys khác nhau |
| Cùng token nhưng issuer khác | Namespace key khác nhau |
| Cùng token nhưng RS caller khác | Cache keys khác nhau |
| Key rotation/version mới | Cold-cache namespace khác |
| `t_exp` sát hiện tại | TTL bị cắt, không vượt `exp` |
| `exp` đã qua | Không cache; token-level validation phải reject |
| `exp` thiếu và policy yêu cầu | Không positive cache |
| `maxPolicyTtl` dài hơn revoke budget | Dùng revoke budget ngắn hơn |
| Value có `cacheExpiresAt` trong quá khứ | Decode từ chối dù Redis key còn |
| Value có wrong `issuerId` | Không tạo principal |
| Value có wrong `policyVersion` | Không tạo principal |
| Cache value JSON sai schema | Không tạo Authentication; revalidate hoặc error |
| Scope unknown | Không tự sinh `ROLE_ADMIN` |
| `cnf` cần cho DPoP nhưng codec bỏ mất | Test fail/không cache |
| Cache store lỗi nhưng AS vừa xác minh thành công | Có thể dùng kết quả AS theo policy optimization |
| Redis dùng cho revocation ledger bắt buộc nhưng không đọc được | **Fail-closed**, không bypass |

### Unit test kiểm TTL bằng Clock cố định

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PositiveCacheTtlTest {

    @Test
    void cacheTtlIsCappedByRevocationBudgetAndExp() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);

        var result = PositiveCacheTtl.ttl(
            now,
            now.plusSeconds(60),
            Duration.ofSeconds(30),
            Duration.ofSeconds(8),
            Duration.ofSeconds(2),
            clock);

        assertTrue(result.isPresent());
        assertEquals(Duration.ofSeconds(8), result.get());
    }

    @Test
    void neverCachesBeyondExpirationSafetyMargin() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);

        var result = PositiveCacheTtl.ttl(
            now, now.plusSeconds(3),
            Duration.ofSeconds(30),
            Duration.ofSeconds(20),
            Duration.ofSeconds(2),
            clock);

        assertEquals(Duration.ofSeconds(1), result.orElseThrow());
    }

    @Test
    void missingExpirationDisablesPositiveCache() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);

        assertTrue(PositiveCacheTtl.ttl(
            now, null,
            Duration.ofSeconds(30),
            Duration.ofSeconds(20),
            Duration.ofSeconds(2),
            clock).isEmpty());
    }
}
```

**Cần bổ sung integration tests** cho TTL atomics/Redis command semantics và hệ thống AS thật/stub; unit test Clock không chứng minh đồng hồ Redis và các pod đồng bộ.

## 28. Integration test Redis + AS stub và fault injection

```mermaid
sequenceDiagram
    autonumber
    participant T as Test runner
    participant A as RS pod A
    participant B as RS pod B
    participant R as Test Redis
    participant AS as Introspection stub
    T->>A: Bearer T_ACTIVE
    A->>R: Cache miss
    A->>AS: POST introspect T_ACTIVE
    AS-->>A: active=true, aud=orders-api, exp, scope
    A->>R: SET verified projection + TTL
    T->>B: Bearer T_ACTIVE
    B->>R: Cache hit verified entry
    Note over AS: Chỉ một AS query (nếu single-flight hiệu lực)
    T->>AS: Revoke T_ACTIVE (trên stub state)
    AS-->>R: Invalidation event / generation bump
    T->>B: Bearer T_ACTIVE sau invalidate
    B->>R: Cache miss/tombstone
    B->>AS: Recheck hoặc reject theo revocation policy
    AS-->>B: active=false
    B-->>T: 401 invalid_token
```

**Một suite integration hợp lệ cần:**

1. **Dùng HTTP qua SecurityFilterChain thật**, không `with(opaqueToken())` để giả lập Authentication; test latter không kiểm introspection/cache.
2. Có **Redis thật trong test environment** hoặc instance tương đương mô phỏng chính xác TTL, Lua và atomicity; in-memory fake chỉ đủ unit test.
3. Có AS stub nhận đúng POST và **credential của RS introspection caller**, không phải production secret.
4. RS pod A introspect T1; RS pod B hit L2 và **không gọi AS nữa** trong TTL nếu scope/caller contract giống nhau.
5. RS A và RS B thuộc **caller/policy khác** thì không lấy chung principal dù token string giống.
6. Token active khác aud/scope bị policy RS từ chối sau cache hit.
7. AS trả `active:false` → không tạo positive entry; negative cache nếu bật phải bounded.
8. Cache TTL hết → gọi AS lại; AS đã revoke → request bị từ chối.
9. AS timeout, cache hit còn TTL → hành vi theo policy; miss → fail-closed.
10. Redis down, AS healthy → có thể direct verify nếu Redis không có mandatory tombstone policy.
11. Redis down, AS down → không tạo `Authentication`.
12. Trong lúc AS call đang bay, invalidate event đến → stale writer bị **CAS generation** chặn.
13. Redis replica lag/failover → không phục hồi quyền ngoài cache deadline/revocation policy.
14. Sender-bound token: cache hit nhưng thiếu DPoP/mTLS proof vẫn bị từ chối.
15. Logs, Redis keys, metrics không chứa raw token/secret.

**Không chỉ test happy path.** Phần khó nhất của cache phân tán là **interleavings**: sự kiện revoke, AS response, Redis invalidation, writer timeout, Redis primary failover và sự thay đổi policy version.

## 29. Ma trận kiểm thử bảo mật và consistency

| Test | Kết quả mong đợi |
| --- | --- |
| Token active lần đầu | AS xác minh, positive record có TTL |
| Token active lần hai trên pod khác | Hit L2, không bỏ policy |
| Token revoked nhưng positive còn TTL | Chỉ chấp nhận trong SLO đã phê duyệt |
| Token revoked, positive TTL hết | Không tiếp tục cấp quyền |
| Token expired nhưng Redis key chưa hết | Local absolute deadline check từ chối |
| T1/T2 cùng `sub`, scope khác | Không trộn cached authority |
| Token T1 cùng value giữa issuer A/B | Namespace isolation |
| Một token, introspection caller A/B khác | Metadata không lộ chéo |
| Token có `aud=billing-api` tại Orders RS | Reject dù cache hit |
| Scope thiếu `orders.write` gọi POST | 403 dù token active |
| Object khác tenant | 403/404 dù token có `orders.read` |
| AS active:false | Không lưu positive record |
| AS 401 vì RS credential sai | Không negative-cache như token invalid |
| AS HTTP 429/5xx/timeout | Không tạo positive/negative state giả |
| Cache JSON malformed/MAC invalid | Không tạo principal; kiểm AS hoặc fail-closed |
| Cache key bằng raw access token | Security audit fail |
| `HMAC` key bị rotate | Namespace version đúng và không log |
| Redis SET không expiry | Test fail, key phải có TTL |
| Cache hit tự refresh TTL | Test fail, hạn tuyệt đối không trượt |
| Redis eviction một entry | Miss → re-introspection, không tự deny như revoked |
| Single-flight lock có TTL | Crash không giữ lock mãi |
| Lock owner A hết hạn, B giành lock | A không xóa lock B |
| 1000 pod threads miss cùng T1 | Bounded AS calls và concurrency |
| Revoke event đến trong khi AS call bay | Stale fill bị generation fence chặn |
| Revoke event tới trước DB commit | Test phát hiện sai outbox ordering |
| Event duplicate hoặc out-of-order | Consumer idempotent/monotonic |
| Generation key hết hạn và quay về 0 | Không ABA stale write |
| Tombstone hết quá sớm | Không được phục hồi quyền token revoked |
| Redis failover phục hồi old positive | Deadline/revocation ledger chặn hoặc fail-closed |
| Region B nhận revoke event muộn | Propagation lag đo vào SLO |
| L1 hit sau L2 invalidate | L1 TTL/invalidation bảo đảm stale window |
| AS unavailable, cache miss | Verification unavailable, không cấp quyền |
| Redis unavailable, AS available | Verify direct nếu cache chỉ optimization |
| Redis unavailable và mandatory tombstone | Không bypass ledger |
| DPoP-bound token cached, proof sai | Reject request |
| mTLS-bound token cached, cert giả | Reject request |
| Authentication serialization chứa raw Bearer | Test fail, projection typed |
| Monitoring labels chứa token ID | Test fail, cardinality/privacy |
| Deploy policy version mới | Không đọc record cũ trái policy |
| High-risk endpoint yêu cầu fresh validation | Cache hit không bypass fresh policy |

**Tất cả tests cần token synthetic, metadata giả và môi trường được phê duyệt**. Không gửi bearer credential production lên hệ thống cache test, logging/tracing hoặc các công cụ benchmark không bảo đảm ranh giới truy cập.

## 30. Tình huống xuyên suốt: hai vùng và một token bị thu hồi

Giả sử AS phát T1 cho Orders API:

```text
T1:
  active = true
  aud    = orders-api
  scope  = orders.read
  sub    = user-123
  exp    = 10:03:00

Cache policy:
  maxPositiveTtl = 20 giây
  revokeBudget   = 10 giây
  skewSafety     = 2 giây
```

| Thời điểm | Region A | Region B | Hệ quả |
| --- | --- | --- | --- |
| **10:00:00** | AS xác minh T1, Redis-A lưu `active:true` đến **10:00:10** | Chưa có record | Cached evidence hợp lệ tối đa 10 giây |
| **10:00:02** | Cache hit | AS xác minh T1, Redis-B lưu đến **10:00:12** | Hai vùng có cache deadline **khác nhau** |
| **10:00:04** | AS commit revoke T1 | Event đang được chuyển | AS là nguồn thu hồi có thẩm quyền |
| **10:00:05** | Nhận event: tombstone/generation/invalidate | Chưa nhận event | A ngăn stale fill; B có thể còn cache |
| **10:00:08** | T1 bị từ chối theo marker/AS policy | B vẫn cache hit trong TTL | Có **revocation lag** ở vùng B |
| **10:00:10** | Entry A vốn cũng hết TTL | B vẫn còn đến **10:00:12** nếu chưa invalidated | TTL không đồng bộ giữa vùng |
| **10:00:11** | A tiếp tục từ chối | B nhận revoke event, xóa positive và ghi marker | Cả hai vùng từ chối T1 |
| **10:00:13** | Nếu AS/Redis lỗi, không cấp quyền mới | Tương tự | Không fallback stale `active:true` |

**Kết luận quan trọng:** tạm tính vùng B còn chấp nhận T1 đến 10:00:11 → **7 giây sau AS commit**. Nếu event mất hoàn toàn, TTL của B đến 10:00:12 → **8 giây sau commit** trong kịch bản này, thuộc `revokeBudget=10s`. Nhưng điều đó **chỉ đúng nếu Redis không có old record resurrection, L1 không gia hạn TTL, clock đúng và AS state consistency phù hợp**.

SLO thu hồi **không thể chỉ đo từ TTL config**. Cần test toàn luồng và mọi vùng, bao gồm retry/event, cache failover, policy version, request in-flight và thời điểm AS thực sự commit revoke.

## 31. Runbook khi cache phân tán làm chậm thu hồi hoặc gây AS storm

### Bước 1 — Xác định phạm vi

Theo correlation IDs/AS cluster/region, xem cache hit rate, Redis command latency, positive TTL, missing exp, revocation event lag, AS introspection QPS và circuit-breaker state. Không dùng raw token/key trong dashboard.

### Bước 2 — Phân loại sự cố

- **AS storm**: nhiều pod cùng miss, lock không hoạt động hoặc TTL quá ngắn/đồng bộ.
- **Stale authorization**: cache deadline quá dài, L1 quên invalidate, AS replica lag, event chưa đến, hoặc writer lấp lại sau `DEL`.
- **Cross-context leak**: key thiếu issuer/RS caller/policy version, codec chứa metadata quá rộng.
- **Fail-open**: AS/Redis lỗi nhưng code trả principal stale hoặc mặc định.
- **Data resurrection**: Redis failover/restore đưa positive record hoặc generation cũ trở lại.

### Bước 3 — Khống chế an toàn

Giảm retries, bật bulkhead, giới hạn AS introspection concurrency, sửa single-flight và TTL theo SLO. Với nghi ngờ stale grant, **không dùng cache cũ**; có thể tạm chuyển sang AS authoritative online verification nếu AS chịu tải và network tin cậy, hoặc **fail-closed** khi không đảm bảo. Không `permitAll()`, không tự tạo `SCOPE_*`.

### Bước 4 — Kiểm revocation propagation

Đo thời điểm AS commit, outbox publish, event consumer ack, Redis invalidation, L1 invalidation và request cuối còn chấp nhận token. Kiểm **stale fill** bằng concurrency tests, monotonic generation, tombstone retention và event dedup.

### Bước 5 — Khôi phục có kiểm chứng

Sau khi sửa lỗi, chạy AS-stub + Redis multi-pod tests, thử revoke khi AS call đang bay, Redis failover và network partition. Nếu cần flush cache, phải **dự báo AS load** và rollout có rate limit; xóa toàn bộ Redis một lần có thể gây cache stampede toàn hệ thống.

### Bước 6 — Ghi nhận và ngăn tái diễn

Xác định security impact theo audience/scope/tenant/operations, thời gian stale và số request trong cửa sổ. Bổ sung dashboard revoke SLO, test race, event lag alert và runbook key rotation. Không ghi raw token/client secret vào incident ticket.

## 32. Checklist triển khai trước production

- [ ] Cache là **optimization có TTL**, không thay authoritative token/grant store của AS.
- [ ] Đã quyết định kiến trúc L1/L2/shared/per-region dựa trên **revocation SLO** và failure domains.
- [ ] Key dùng **HMAC token fingerprint**, tách issuer, RS caller, policy/schema version.
- [ ] Không key bằng raw token, `sub`, `client_id` hay chỉ theo user.
- [ ] Cached value là typed projection, không serialize `Authentication` hoặc Java object tùy ý.
- [ ] Value có absolute `verifiedAt`/`cacheExpiresAt`/`exp` và kiểm schema/integrity ở read.
- [ ] Positive TTL **không vượt `exp`** theo RFC 7662, giới hạn bởi policy/revoke SLO và skew margin.
- [ ] Cache hit **không** làm TTL reset/sliding.
- [ ] Token thiếu `exp` theo contract này **không được cache positive**; không suy vô hạn.
- [ ] Negative cache nếu bật có TTL ngắn, size limits; không cache AS transport/client credential error như token state.
- [ ] Redis `SET` lưu payload và expiry atomically; không để key tồn tại mãi.
- [ ] Có giải pháp cache stampede **single-flight/bounded concurrency**, lock owner nonce và TTL.
- [ ] Lock release xác nhận owner; không `DEL` mù.
- [ ] Revocation event từ AS có outbox/durable delivery, authentication, idempotency/sequence.
- [ ] Có generation/tombstone/CAS nếu policy cần tránh **stale fill sau revoke**.
- [ ] Tombstone/generation không hết hạn trước in-flight/expiry risk; không ABA.
- [ ] Multi-region event lag, AS replica consistency và Redis failover đã được fault-test.
- [ ] Redis down + AS healthy: direct verify chỉ khi Redis không phải mandatory revocation ledger.
- [ ] Redis/AS down: không tạo `Authentication` hoặc kéo dài cache quá hạn.
- [ ] Khi AS circuit breaker OPEN, chỉ cache hit còn TTL mới có thể tiếp tục theo policy.
- [ ] Audience, scope, tenant, object authorization được áp lại mỗi request.
- [ ] DPoP/mTLS sender proof được kiểm **mỗi request**, không lưu proof valid chung theo token.
- [ ] Redis TLS/ACL, at-rest encryption, value integrity và key rotation được quản lý.
- [ ] Metrics không chứa token/fingerprint/user IDs; có revoke propagation SLO dashboard.
- [ ] Unit tests, AS stub integration, Redis atomic Lua tests, multi-pod/region chaos tests đều đạt.

## 33. Câu hỏi tự kiểm tra

1. Cache phân tán khác local cache trong Spring Resource Server ở điểm nào?
2. RFC 7662 cho phép cache response introspection trong điều kiện nào, và giới hạn bắt buộc khi response có `exp` là gì?
3. Tại sao `cacheKey=sub` sai nếu user có hai token scope khác nhau?
4. HMAC key giúp gì cho token fingerprint, và tại sao nó **không** tự bảo vệ cache value?
5. Vì sao key phải tách issuer/AS, RS introspection caller và policy version?
6. Positive cache khác negative cache về nguồn dữ liệu và TTL ra sao?
7. Khi AS trả `active:false`, điều đó có chứng minh token đã revoke không?
8. Vì sao AS timeout không được negative-cache như `active:false`?
9. Nếu Redis còn key nhưng `cacheExpiresAt` đã qua, RS có được tạo principal không?
10. Tại sao Redis hit không được `EXPIRE` lại với TTL ban đầu?
11. Nếu cache codec bỏ field `cnf.jkt` của DPoP-bound token, rủi ro là gì?
12. Cache stampede xảy ra thế nào khi cùng lúc 100 pods miss một hot token?
13. `SET key value NX PX 2000` giúp gì; vì sao lock vẫn không giải quyết stale fill?
14. Tại sao release lock phải kiểm owner nonce trước `DEL`?
15. Trình tự nào khiến một cache positive bị ghi lại **sau** revocation event đã xóa?
16. Generation/fencing CAS bảo vệ stale write trong điều kiện nào và **không** giải quyết được điều gì?
17. Vì sao chỉ dùng Redis Pub/Sub mà không có outbox/reconciliation có thể mất invalidation?
18. Khi Redis-A nhận revoke nhưng Redis-B chưa nhận, phải đo revocation SLO như thế nào?
19. Khi Redis hỏng nhưng AS còn hoạt động, có thể direct introspection trong trường hợp nào?
20. Nếu Redis được dùng làm **mandatory revocation ledger**, vì sao không được bỏ qua nó khi Redis down?
21. Vì sao cached token có đủ `SCOPE_orders.read` vẫn phải kiểm object owner?
22. DPoP `jti` replay store và distributed introspection cache khác nhau thế nào?
23. Redis failover có thể khiến positive entry bị revoke “sống lại” theo cách nào?
24. Tại sao `with(opaqueToken())` của MockMvc không chứng minh Redis/introspection cache đang hoạt động?
25. Những metrics nào phản ánh trực tiếp rủi ro stale authorization thay vì chỉ hiệu năng?

**Ghi nhớ:** **Cache phân tán làm giảm tải introspection cho nhiều Resource Server replica nhưng tạo hệ thống trạng thái bảo mật có độ trễ**. Muốn dùng an toàn, phải **cache đúng token/issuer/RS caller, chỉ lưu metadata đã xác minh, giới hạn TTL theo `exp` và revocation SLO, chống cache stampede, chống stale write sau revoke bằng fencing/invalidation có kiểm soát, và không fail-open khi AS/Redis gặp lỗi**. Redis không thay AS, positive cache không thay quyền theo tenant/object, và cached `cnf` không thay proof DPoP/mTLS trên từng request. **Luôn kiểm thử nhiều pod, nhiều vùng, Redis failover và revoke race** thay vì chỉ đo hit ratio.

**Tài liệu chính thức và RFC tham khảo:**

- RFC 7662 — *OAuth 2.0 Token Introspection*, mục 4 về caching: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth2 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *OpaqueTokenIntrospector API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html
- Spring Data Redis — *Reference Documentation*: https://docs.spring.io/spring-data/redis/reference/
- Redis — *SET command (NX/PX/EX)*: https://redis.io/docs/latest/commands/set/
- Redis — *EXPIRE command*: https://redis.io/docs/latest/commands/expire/
- Redis — *Transactions and scripting*: https://redis.io/docs/latest/develop/interact/transactions/
- Redis — *Cluster specification*: https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/
