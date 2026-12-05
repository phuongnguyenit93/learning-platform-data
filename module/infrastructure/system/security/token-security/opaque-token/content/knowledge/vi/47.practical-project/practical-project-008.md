# Thêm cache introspection

> **Chương:** Dự án thực hành  
> **Bài học:** Thêm cache introspection  
> **Bối cảnh:** Xây dựng một Resource Server dùng OAuth 2.0 opaque access token, Spring Security và Authorization Server (AS) qua RFC 7662.
>
> **Mục tiêu dự án:** Bổ sung positive cache có giới hạn cho kết quả introspection để giảm tải AS và độ trễ request. Cache phải giữ nguyên security semantics: chỉ cache kết quả đã xác minh, giới hạn freshness bởi expiry/revocation budget, cô lập đúng issuer/resource/tenant context và fail closed khi không có trạng thái đã xác minh còn hiệu lực.

## 1. Kịch bản dự án

Bạn đang vận hành API `orders-service`. Client gửi opaque access token trong Bearer header. Resource Server hiện gọi AS introspection mỗi request:

```http
POST /oauth2/introspect
Authorization: Basic <orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

AS trả metadata token, ví dụ:

```json
{
  "active": true,
  "iss": "https://identity.example.internal",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "exp": 1796500200,
  "client_id": "web-client"
}
```

Khi traffic tăng, AS nhận quá nhiều introspection calls và latency của API tăng theo. Nhiệm vụ là thêm cache vào RS, giữ nguyên contract xác thực và đo được hiệu quả.

Trong bài lab, AS được xem là nguồn authoritative cho token state. Caffeine local cache là lớp tối ưu request path. Cache không được trở thành nguồn cấp quyền độc lập ngoài freshness policy.

## 2. Kết quả cần đạt

Sau dự án, hệ thống phải:
- Chỉ gọi AS khi không có positive cache entry còn fresh.
- Trả cùng principal/authorities khi cache hit và khi introspection trực tiếp.
- Không cache token inactive, malformed response hoặc dependency exception.
- Không dùng cache entry sau `exp`, TTL hoặc revocation freshness budget.
- Không chia sẻ entry giữa issuer, resource server, audience, tenant hoặc policy context khác nhau.
- Không log raw token, HMAC fingerprint hay RS client secret.
- Có unit/integration tests chứng minh cache hit, expiry, invalidation và AS outage behavior.
- Có metrics để so sánh logical lookups với outbound AS attempts.

## 3. Phạm vi và giả định

Bài tập giả định:
- Java và Spring Boot/Spring Security tương thích với phiên bản project đang quản lý.
- RS đã có remote `OpaqueTokenIntrospector` hoạt động.
- AS introspection endpoint đã bật TLS và RS caller authentication.
- API đã có issuer, audience/resource, scope và tenant policy rõ ràng.
- Bài lab triển khai **in-memory cache theo từng RS instance** bằng Caffeine.
- Cache chỉ giữ positive verified principal projection.
- Cache invalidation event là phần mở rộng; TTL là giới hạn freshness bắt buộc ngay cả khi event chưa hoạt động.

Không triển khai AS, không tự phát hành token, không thay đổi OAuth grant flow và không chuyển token sang JWT.

## 4. Sơ đồ kiến trúc trước và sau

Trước khi có cache:

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Orders RS
    participant A as Authorization Server
    C->>R: Bearer opaque token
    R->>A: Introspect
    A-->>R: active + claims
    R->>R: Validate token and authorize
    R-->>C: API response
```

Sau khi có cache:

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Orders RS
    participant K as Caffeine cache
    participant A as Authorization Server
    C->>R: Bearer opaque token
    R->>K: Lookup HMAC key
    alt Fresh verified entry
        K-->>R: Cached principal projection
    else Miss or expired
        R->>A: Authenticated introspection
        A-->>R: active + claims
        R->>R: Validate profile and freshness
        R->>K: Store bounded positive entry
    end
    R->>R: Scope, audience, tenant and object checks
    R-->>C: API response or deny
```

Cache hit chỉ bỏ remote introspection call. RS vẫn chạy authorization checks cần thiết cho request hiện tại.

## 5. Luồng xử lý bắt buộc

1. Nhận Bearer token từ Spring Security filter chain.
2. Xác định trusted context: issuer registration, RS caller, audience/resource, tenant context và policy version.
3. Tạo cache key từ HMAC fingerprint của token kết hợp trusted context.
4. Tìm cache entry.
5. Nếu entry còn fresh, trả principal projection.
6. Nếu entry hết freshness, xóa bằng compare-and-remove rồi gọi remote introspector.
7. Delegate introspector xác minh token với AS.
8. Validator kiểm tra issuer, audience, expiry và profile bắt buộc.
9. Tạo immutable projection và tính `notAfter`.
10. Cache positive entry nếu còn freshness window.
11. Trả principal cho Spring Security tiếp tục xử lý authorities và authorization.
12. Nếu AS không trả được kết quả và không có fresh verified cache entry, propagate dependency failure theo error contract; không tạo principal.

## 6. Quyết định cache trong dự án

Dùng Caffeine local cache vì:
- API có thể truy cập cache trực tiếp trong process.
- Không cần network hop tới Redis cho mỗi lookup.
- Cache tự mất khi process restart, tránh phải restore snapshot cũ.
- Có giới hạn số entries và thống kê hit/miss.
- Có thể thử nghiệm TTL ngắn và fault behavior dễ dàng.

Giới hạn cần chấp nhận:
- Mỗi pod có cache riêng.
- Một token có thể bị introspect một lần trên mỗi pod sau cold start.
- Invalidation phải được gửi tới từng instance hoặc dùng generation/version chung.
- Restart/scale-out làm cache miss tăng tạm thời.
- Local cache không tự đồng bộ revocation giữa regions.

Nếu cần shared cache, đó là thay đổi kiến trúc riêng: cần HMAC key namespace, serialization allowlist, encryption/access control, schema version, cross-region invalidation và disaster recovery.

## 7. Chọn policy freshness trước khi viết code

Định nghĩa:
- `configuredTtl`: TTL cache tối đa do vận hành cấu hình.
- `exp`: thời điểm hết hạn được AS trả về và đã parse/validate.
- `maxRevocationAge`: cửa sổ tối đa cho phép dùng positive decision cũ.
- `clockSkewMargin`: khoảng an toàn trừ trước expiry.
- `now`: thời điểm RS xác minh xong response.

Tính:

\[
notAfter =
\min(now + configuredTtl,\ exp - clockSkewMargin,\ now + maxRevocationAge)
\]

Entry chỉ được dùng khi:

\[
now < notAfter
\]

Ví dụ:
- Configured TTL: 20 giây.
- Token còn hạn: 90 giây.
- Revocation budget: 5 giây.
- Safety margin: 1 giây.

Khi đó effective cache lifetime tối đa là 5 giây (và có thể ngắn hơn nếu token gần hết hạn). Không dùng sliding TTL để kéo dài positive decision sau mỗi cache hit.

`maxRevocationAge` là policy do security owner phê duyệt, không phải con số mặc định của RFC 7662. Nếu hệ thống yêu cầu revoke-to-deny trong 1 giây, TTL và event propagation phải đáp ứng budget đó.

## 8. Yêu cầu bảo mật của cache key

Không dùng raw token làm Redis/Caffeine key vì key có thể xuất hiện trong heap dump, diagnostics hoặc cache tooling.

Tạo fingerprint:

\[
fingerprint = HMAC\text{-}SHA256(cacheKeySecret,\ canonicalContext \Vert token)
\]

Context nên bao gồm:
- Issuer/trusted AS registration ID.
- Resource Server caller registration ID.
- Expected audience/resource.
- Tenant security domain nếu quyết định phụ thuộc tenant.
- Policy/projection version.
- Token value làm input HMAC.

Dùng canonical encoding có length-prefix hoặc encoding chuẩn để tránh hai bộ field khác nhau tạo cùng chuỗi nối. Secret HMAC phải được quản lý/rotate. Khi rotate key hoặc policy namespace, cache cũ tự trở thành unreachable và cold-start lại.

HMAC fingerprint vẫn là dữ liệu nhạy cảm có thể liên kết request; không log fingerprint và không dùng nó làm metric label.

## 9. Yêu cầu đối với principal projection

Cache object chỉ nên chứa những gì RS cần:
- Principal name ổn định.
- Attributes allowlist đã được xác minh.
- Authorities đã map.
- Issuer/resource context.
- Audience/resource.
- Expiry và absolute `notAfter`.
- Policy version.
- Revocation generation nếu có.

Không lưu toàn bộ response body nếu không cần. Không giữ mutable map/list do delegate trả về. Tạo immutable snapshot trước khi cache.

Với cache local, có thể giữ principal object trong memory nếu attributes và authorities bất biến. Nếu dùng Redis/shared cache, không serialize tùy tiện class Java; định nghĩa schema projection versioned và allowlist field rõ ràng.

## 10. Cấu trúc package gợi ý

```text
com.example.orders.security
  config/
    ResourceServerSecurityConfig.java
    IntrospectionCacheConfig.java
  introspection/
    CachingOpaqueTokenIntrospector.java
    CacheEntry.java
    CacheKeyFactory.java
    TrustedIntrospectionContext.java
    TokenProfileValidator.java
    PrincipalSnapshotFactory.java
    RevocationCacheEvictor.java
  observability/
    IntrospectionCacheMetrics.java
  web/
    AuthenticationFailureHandler.java

src/test/java/com/example/orders/security
  introspection/
    CachingOpaqueTokenIntrospectorTest.java
    CacheKeyFactoryTest.java
    TokenProfileValidatorTest.java
  integration/
    OpaqueIntrospectionCacheIntegrationTest.java
```

Có thể điều chỉnh package theo convention repository. Không tạo thêm module nếu project hiện tại không cần.

## 11. Dependencies

Giữ Spring Security OAuth2 Resource Server dependency mà ứng dụng đang dùng. Thêm Caffeine bằng dependency management của project.

Gradle minh họa:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("com.github.ben-manes.caffeine:caffeine")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Nếu project không quản lý version Caffeine qua BOM, khai báo version đã được platform approve. Không copy một version tùy ý vào project mà bỏ qua dependency constraints.

## 12. Cấu hình cache

Ví dụ cấu hình:

```yaml
security:
  opaque-introspection-cache:
    enabled: true
    maximum-size: 100000
    maximum-positive-ttl: 5s
    maximum-revocation-age: 5s
    clock-skew-margin: 1s
    key-namespace: orders-rs-v1
```

Các giá trị trên chỉ là cấu hình lab. Production phải dựa trên revoke-to-deny budget, token lifetime, traffic, memory budget và AS capacity.

Validate lúc startup:
- TTL phải dương.
- Revocation age phải dương và không vượt security policy.
- Clock skew margin không âm.
- Maximum size có giới hạn.
- Namespace/policy version không rỗng.
- HMAC secret đủ entropy và có thể rotate.
- Cache disabled phải gọi delegate trực tiếp.

Không cho client request tự điều khiển TTL, cache namespace hoặc audience.

## 13. Khởi tạo Caffeine cache

Ví dụ:

```java
@Configuration
class IntrospectionCacheConfig {

    @Bean
    Cache<String, CacheEntry> introspectionCache(
            IntrospectionCacheProperties properties) {

        return Caffeine.newBuilder()
            .maximumSize(properties.maximumSize())
            .expireAfterWrite(properties.maximumPositiveTtl())
            .recordStats()
            .build();
    }
}
```

Caffeine `expireAfterWrite` là hard upper bound chung. Mỗi `CacheEntry` vẫn phải tự kiểm tra `notAfter`, vì token expiry và revocation budget có thể ngắn hơn TTL chung.

Cache size cần dimension theo số token active được dùng trong freshness window và memory per entry. Không để cache unbounded.

## 14. Cache entry bất biến

Một entry có thể được biểu diễn:

```java
public record CacheEntry(
        OAuth2AuthenticatedPrincipal principal,
        Instant notAfter,
        String policyVersion) {

    public boolean isFresh(Instant now, String expectedPolicyVersion) {
        return now.isBefore(notAfter)
            && policyVersion.equals(expectedPolicyVersion);
    }
}
```

`principal` phải là snapshot bất biến do `PrincipalSnapshotFactory` tạo. Không cache object mutable có thể bị một request thay authorities/attributes và ảnh hưởng request sau.

Không dùng `createdAt + ttl` thay cho absolute `notAfter` nếu cần hard-bound bởi `exp`.

## 15. Tạo immutable principal snapshot

Skeleton:

```java
final class PrincipalSnapshotFactory {

    OAuth2AuthenticatedPrincipal snapshot(
            OAuth2AuthenticatedPrincipal source) {

        Map<String, Object> allowed = new HashMap<>();

        copyIfPresent(source, allowed, "sub");
        copyIfPresent(source, allowed, "iss");
        copyIfPresent(source, allowed, "aud");
        copyIfPresent(source, allowed, "scope");
        copyIfPresent(source, allowed, "exp");
        copyIfPresent(source, allowed, "client_id");

        return new DefaultOAuth2AuthenticatedPrincipal(
            source.getName(),
            Map.copyOf(allowed),
            List.copyOf(source.getAuthorities())
        );
    }

    private void copyIfPresent(
            OAuth2AuthenticatedPrincipal source,
            Map<String, Object> target,
            String name) {

        Object value = source.getAttributes().get(name);
        if (value != null) {
            target.put(name, immutableValue(value));
        }
    }

    private Object immutableValue(Object value) {
        if (value instanceof List<?> list) {
            return List.copyOf(list);
        }
        return value;
    }
}
```

Đây là skeleton. Điều chỉnh allowlist theo AS response thực tế. Nếu attribute có nested mutable map/list, cần deep immutable copy hoặc chuyển thành domain value type. Không copy claim chỉ vì nó có trong response.

## 16. Parse expiry một cách nghiêm ngặt

`exp` là mốc thời gian, không phải TTL trực tiếp. Parser phải biết kiểu dữ liệu do introspector/converter đang dùng.

Một extractor có thể chấp nhận các kiểu đã thống nhất:
- `Instant`.
- `Date`.
- `Number` epoch seconds nếu AS contract quy định như vậy.

Không tự đoán epoch milliseconds hay seconds dựa trên độ lớn của con số. Không chấp nhận string không rõ timezone. Nếu thiếu `exp` trong profile yêu cầu expiry, reject response hoặc không cho cache theo policy đã công bố.

Test boundary: exp ở quá khứ, exp đúng `now`, exp chỉ còn dưới safety margin, exp parse overflow và clock skew.

## 17. Cache key factory dùng HMAC

Skeleton:

```java
final class CacheKeyFactory {

    private final byte[] secret;
    private final String namespace;

    CacheKeyFactory(byte[] secret, String namespace) {
        this.secret = secret.clone();
        this.namespace = namespace;
    }

    String create(TrustedIntrospectionContext context, String token) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));

            String canonical = canonicalize(context, token);
            byte[] digest = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));

            return namespace + ":"
                + Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(digest);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "Unable to calculate introspection cache key", ex);
        }
    }

    private String canonicalize(
            TrustedIntrospectionContext context,
            String token) {

        StringBuilder out = new StringBuilder();
        append(out, context.issuerId());
        append(out, context.resourceServerId());
        append(out, context.audience());
        append(out, context.tenantId());
        append(out, context.policyVersion());
        append(out, token);
        return out.toString();
    }

    private void append(StringBuilder out, String value) {
        out.append(value.length()).append(':').append(value);
    }
}
```

Tạo `Mac` mới cho mỗi call vì `Mac` không thread-safe. Trong code thực tế, validate input và bảo vệ secret byte array. `TrustedIntrospectionContext` phải được tạo từ server-side configuration/routing/membership đã xác minh, không lấy trực tiếp từ untrusted request header.

## 18. Trusted context không được lấy từ token request một cách mù quáng

Ví dụ record:

```java
public record TrustedIntrospectionContext(
        String issuerId,
        String resourceServerId,
        String audience,
        String tenantId,
        String policyVersion) {
}
```

Nguồn giá trị:
- `issuerId`: AS registration mà RS đã cấu hình/chọn qua trusted resolver.
- `resourceServerId`: client registration của RS khi gọi introspection.
- `audience`: resource mà endpoint/service đang bảo vệ.
- `tenantId`: tenant đã được resolve từ trusted route/membership context.
- `policyVersion`: version của claim mapper/authorization projection.

Không lấy `audience` hoặc `tenantId` từ header do client gửi rồi dùng trực tiếp làm trust boundary. Nếu endpoint đa tenant, resolve và authorize tenant trước khi lookup cache theo context đó.

## 19. Token profile validator

Validator chịu trách nhiệm kiểm tra:
- Issuer đúng trusted registration.
- Audience/resource chứa API hiện tại.
- Expiry tồn tại và còn hiệu lực.
- Scope/claim có đúng kiểu và profile mong đợi.
- Subject/client identity có đủ field.
- Tenant binding (nếu token profile có).
- Sender-binding metadata (nếu dùng mTLS/DPoP).

Spring introspector xử lý active state theo implementation. Application validator bổ sung policy riêng của API. Không giả định `active=true` đồng nghĩa token đúng audience hoặc đủ scope.

Validator nên trả expiry đã parse:

```java
interface TokenProfileValidator {
    Instant validateAndGetExpiry(
        OAuth2AuthenticatedPrincipal principal,
        TrustedIntrospectionContext context,
        Instant now);
}
```

Nếu validation thất bại, không ghi cache. Lỗi token/profile được map theo authentication policy; dependency errors từ AS phải giữ category riêng.

## 20. CachingOpaqueTokenIntrospector

Đây là phần trung tâm của bài lab:

```java
public final class CachingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Cache<String, CacheEntry> cache;
    private final CacheKeyFactory keyFactory;
    private final PrincipalSnapshotFactory snapshots;
    private final TokenProfileValidator validator;
    private final TrustedContextResolver contexts;
    private final Clock clock;
    private final Duration maximumPositiveTtl;
    private final Duration maximumRevocationAge;
    private final Duration clockSkewMargin;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        TrustedIntrospectionContext context = contexts.current();
        String key = keyFactory.create(context, token);
        Instant now = clock.instant();

        CacheEntry cached = cache.getIfPresent(key);
        if (cached != null
                && cached.isFresh(now, context.policyVersion())) {
            return cached.principal();
        }

        if (cached != null) {
            cache.asMap().remove(key, cached);
        }

        // Caffeine Cache.get coalesces concurrent loads for the same key.
        CacheEntry loaded = cache.get(key, ignored ->
            loadAndBuildEntry(token, context));

        if (!loaded.isFresh(clock.instant(), context.policyVersion())) {
            cache.asMap().remove(key, loaded);
            throw invalidToken("Token verification freshness window elapsed");
        }

        return loaded.principal();
    }

    private CacheEntry loadAndBuildEntry(
            String token,
            TrustedIntrospectionContext context) {

        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(token);

        Instant now = clock.instant();
        Instant expiry =
            validator.validateAndGetExpiry(verified, context, now);

        Instant notAfter = min(
            now.plus(maximumPositiveTtl),
            expiry.minus(clockSkewMargin),
            now.plus(maximumRevocationAge)
        );

        if (!notAfter.isAfter(now)) {
            throw invalidToken("Token is expired or outside cache safety window");
        }

        OAuth2AuthenticatedPrincipal snapshot =
            snapshots.snapshot(verified);

        return new CacheEntry(snapshot, notAfter, context.policyVersion());
    }

    private OAuth2AuthenticationException invalidToken(String message) {
        OAuth2Error error = new OAuth2Error(
            OAuth2ErrorCodes.INVALID_TOKEN,
            message,
            null);
        return new OAuth2AuthenticationException(error);
    }

    private Instant min(Instant a, Instant b, Instant c) {
        return a.isBefore(b)
            ? (a.isBefore(c) ? a : c)
            : (b.isBefore(c) ? b : c);
    }
}
```

Skeleton cần constructor, imports, null/config validation và các helper type. Hãy điều chỉnh `TrustedContextResolver` theo lifecycle request của ứng dụng; nếu introspector được gọi ngoài request scope thì context phải được truyền tường minh, không dùng ThreadLocal thiếu kiểm soát.

Điểm quan trọng:
- Cache hit chỉ trả entry còn fresh.
- Entry stale bị compare-and-remove.
- `Cache.get` hỗ trợ coalesce concurrent loads cho cùng key khi cache miss.
- Delegate exception không được biến thành principal và mapping lỗi cần giữ đúng semantics.
- Không cache response inactive hay dependency failure.
- `notAfter` bị hard-bound bởi TTL, expiry và revocation age.
- Principal được snapshot trước khi lưu.

Trong production, kiểm tra race giữa cache invalidation event và in-flight load. Nếu event có thể revoke token trong lúc load đang chạy, cần generation/fence và conditional write; không dựa vào đoạn skeleton này để tuyên bố push revocation tức thời.

## 21. Xử lý active:false và exception

Với Spring `OpaqueTokenIntrospector`, token inactive thường được biểu diễn bằng authentication exception thay vì principal `active=false`.

Quy tắc:
- Token inactive: deny theo Bearer invalid-token semantics.
- AS timeout/5xx/TLS/network error: dependency failure; không cache.
- AS caller 401/403: RS-to-AS credential/permission failure; không biến thành user token invalid.
- Malformed introspection response: protocol failure; fail closed.
- Scope thiếu sau authentication: authorization denial.
- Wrong audience/issuer: reject token profile.

Không catch mọi `Exception` rồi trả `null`, principal mặc định hoặc empty authorities. Nếu cần map dependency error ra 502/503/504, dùng typed failure adapter/handler phù hợp Spring Security version và integration-test qua filter chain.

## 22. Wire decorator vào Spring Security

Giữ remote introspector làm delegate và bọc nó bằng cache decorator:

```java
@Bean
@Qualifier("remoteOpaqueTokenIntrospector")
OpaqueTokenIntrospector remoteOpaqueTokenIntrospector(
        RemoteIntrospectionClient client) {
    return client.asOpaqueTokenIntrospector();
}

@Bean
OpaqueTokenIntrospector cachingOpaqueTokenIntrospector(
        @Qualifier("remoteOpaqueTokenIntrospector")
        OpaqueTokenIntrospector remote,
        Cache<String, CacheEntry> cache,
        CacheKeyFactory keys,
        PrincipalSnapshotFactory snapshots,
        TokenProfileValidator validator,
        TrustedContextResolver contexts,
        Clock clock,
        IntrospectionCacheProperties properties) {

    return new CachingOpaqueTokenIntrospector(
        remote, cache, keys, snapshots, validator, contexts,
        clock, properties.maximumPositiveTtl(),
        properties.maximumRevocationAge(),
        properties.clockSkewMargin());
}

@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector cachingOpaqueTokenIntrospector)
        throws Exception {

    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .requestMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(cachingOpaqueTokenIntrospector)))
        .build();
}
```

`RemoteIntrospectionClient` là adapter minh họa đại diện cho remote introspector đang có. Trong ứng dụng thật, inject bean introspector đã cấu hình bằng AS URI và RS client authentication. Tránh tạo vòng dependency khi auto-configuration cũng đang đăng ký `OpaqueTokenIntrospector`.

Authorities mapping phải nhất quán giữa cache hit và cache miss. Ví dụ scope `orders:read` thường được map thành authority `SCOPE_orders:read` theo convention của Spring Resource Server; kiểm tra mapper thực tế của phiên bản đang dùng.

## 23. Cấu hình remote introspection vẫn phải an toàn

Ví dụ properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://as.example.internal/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
```

Tên properties cần kiểm theo Spring Boot version. Dùng TLS trust đúng, RS caller credential riêng, quyền introspection tối thiểu và secret manager. Không commit secret, không log Authorization header và không forward RS Basic challenge tới API client.

Cache chỉ giảm remote calls; nó không thay authentication của RS với AS khi cần introspect.

## 24. Explicit invalidation khi revoke

Cần có API nội bộ để xóa entry theo trusted context:

```java
public void evict(String token, TrustedIntrospectionContext context) {
    String key = keyFactory.create(context, token);
    cache.invalidate(key);
}
```

Chỉ trusted revocation handler/event consumer được gọi method này. Không expose endpoint cho client tự truyền token bất kỳ để evict hoặc làm cache DoS.

Nếu AS event chỉ có token identifier:
- Dùng identifier/fingerprint đã thống nhất giữa AS và RS.
- Không giả định opaque token có thể decode để lấy `jti`.
- Có thể invalidate theo issuer/tenant generation khi không thể xác định đúng per-token key.
- Event phải authenticated, integrity-protected, versioned và idempotent.

Local Caffeine cache cần broadcast invalidation tới mọi pod. Nếu không có broadcast, TTL vẫn là hard upper bound và revoke-to-deny không thể nhanh hơn freshness policy.

## 25. Chống race giữa revoke và cache write

Tình huống:
1. RS bắt đầu introspection.
2. AS trả `active=true`.
3. AS commit revoke và event consumer invalidate key.
4. Response active cũ đến trễ, ghi lại cache.

Nếu không có fence, token có thể bị hồi sinh trong cache.

Cách xử lý nâng cao:
- Per-token hoặc per-issuer revocation generation.
- Load capture generation trước remote call.
- Trước cache write, kiểm generation chưa đổi.
- Cache key/entry chứa generation.
- Conditional write/CAS.
- Event cũ không được giảm generation.
- Test race với latch/barrier.

TTL hard bound vẫn cần thiết vì event có thể trễ/mất. Invalidation event giảm latency revoke; nó không xóa yêu cầu freshness cap.

## 26. Negative cache có cần không?

Bài lab mặc định **không cache negative result**.

Lý do:
- AS response inactive có thể do token unknown, expired, revoked hoặc caller/resource context.
- Token mới cấp có thể chưa được replicate nhất quán ở mọi AS node.
- Negative cache có thể giữ false denial sau khi state thay đổi.
- Spring introspector có thể throw exception thay vì trả principal.

Nếu có nhu cầu giảm repeated invalid-token traffic, thiết kế negative cache riêng:
- TTL rất ngắn.
- Key cùng trusted context.
- Chỉ cache kết quả `active:false` đã xác minh.
- Không cache AS 401/403/429/5xx/timeout/protocol errors.
- Có test token issuance/replication lag.
- Có giới hạn size để chống attacker tạo vô hạn keys.

Không gộp negative cache với dependency-failure cache.

## 27. Cache disabled và kill switch

Cần cấu hình tắt cache an toàn:
- Cache disabled → gọi remote introspector trực tiếp.
- Không thay đổi issuer/audience/scope validation.
- Không giữ stale entries sau khi disable.
- Có thể invalidate toàn bộ cache namespace.
- Có metric thể hiện mode hiện tại.
- Thay đổi mode có audit/config version.

Kill switch chỉ chuyển về remote verification. Nếu AS không đáp ứng capacity, request có thể bị chậm hoặc unavailable; không được chuyển sang fail-open.

## 28. Unit test: cache hit chỉ gọi AS một lần

Dùng mock delegate và principal fixture đã xác minh:

```java
@Test
void reusesFreshPositiveEntry() {
    when(delegate.introspect(TOKEN)).thenReturn(principal);

    var first = caching.introspect(TOKEN);
    var second = caching.introspect(TOKEN);

    assertThat(second.getName()).isEqualTo(first.getName());
    verify(delegate, times(1)).introspect(TOKEN);
}
```

Test thêm:
- Authorities giữ nguyên.
- Attributes allowlist giữ nguyên.
- Cache key khác nhau khi issuer/audience/tenant/policy khác.
- Raw token không xuất hiện trong key.
- Entry stale bị remove.
- Cache size không vượt maximum.
- Cache disabled gọi delegate mỗi lần.

## 29. Unit test: expiry và freshness boundary

Dùng `Clock` có thể điều khiển để tránh `Thread.sleep()`:

| Thời điểm | Kỳ vọng |
| --- | --- |
| Trước `notAfter` | Cache hit |
| Đúng `notAfter` | Cache miss |
| Sau `notAfter` | Cache miss |
| Sau `exp` | Token bị reject |
| Trong clock-skew safety margin | Không cache/deny theo policy |
| Sau max revocation age | Không dùng positive entry |
| Policy version đổi | Cache key/entry cũ không được dùng |

Kiểm tra công thức bằng các mốc thời gian cố định. Không dựa vào timing ngẫu nhiên của test runner.

## 30. Unit test: dependency failure không được cache

Ví dụ:
- Delegate timeout lần đầu.
- Request tiếp theo delegate được và trả active.
- Lần thứ hai phải gọi delegate lại vì lần đầu không tạo cache entry.

Assert:
- Không có principal được trả trong lần timeout.
- Không có cache entry positive từ exception.
- Error category được giữ để mapping.
- Không tăng `active` result metric cho timeout.

Làm tương tự với AS caller 401/403, 429, 503 và malformed response. Không giả lập mọi failure bằng một exception message duy nhất.

## 31. Integration test: dùng AS HTTP stub thật

Dùng WireMock/MockWebServer hoặc test server tương đương:
- Stub `/oauth2/introspect`.
- Kiểm RS caller authentication.
- Trả response active với scope/audience/exp.
- Gửi hai request qua actual `SecurityFilterChain`.
- Assert stub nhận một introspection call khi cache còn fresh.
- Advance clock/expire cache và assert call thứ hai.
- Trả active:false rồi xác minh API deny.
- Trả 503 và xác minh dependency failure contract.

**Không chỉ dùng `opaqueToken()` MockMvc test helper** khi mục tiêu là kiểm tra introspection/cache: helper đó có thể tạo authentication đã có sẵn và bỏ qua remote introspector. Cần request thật đi qua filter/provider/introspector pipeline.

## 32. Integration test: authorization vẫn chạy trên cache hit

Một cache hit chỉ chứng minh token đã được xác minh trong freshness window. Mỗi request vẫn phải:
- Check scope/authority.
- Check audience/resource policy.
- Check tenant membership.
- Check owner/ACL.
- Check object state/business rules.
- Check DPoP/mTLS proof cho request hiện tại nếu profile yêu cầu.

Tạo test cùng một token:
- Đọc order của tenant A: allow.
- Đọc order tenant B: deny.
- Gọi write endpoint khi chỉ có read scope: deny.
- Gửi proof sender-constrained sai: deny.

Nếu cache hit làm bỏ qua các check trên, kiến trúc sai.

## 33. Concurrency test và single-flight

Khi cache miss đồng thời:
- 100 request cùng token không nên tạo 100 AS calls nếu cache loader coalesce đúng.
- Token khác nhau vẫn có concurrency nhưng phải bị giới hạn.
- Một loader lỗi không được ghi cache success.
- Cancellation/timeout không được làm cache chứa partial principal.
- Invalidation race không được để response cũ hồi sinh entry.

Caffeine `Cache.get(key, mappingFunction)` có atomic loading theo key. Nếu implementation tách get/put thủ công, cần single-flight riêng hoặc chấp nhận duplicate calls trong giới hạn đã đo.

Test cả cold-start nhiều pods: local single-flight chỉ giảm duplicate trong một process, không coalesce trên toàn cluster.

## 34. Load test và cách tính outbound AS calls

Gọi:
- \(\lambda_r\): protected requests/second.
- \(h\): positive cache hit ratio.
- \(a\): average attempts per miss.
- \(\lambda_{AS}\): outbound AS attempts/second.

Xấp xỉ:

\[
\lambda_{AS} = \lambda_r \times (1-h) \times a
\]

Ví dụ:
- 2.000 requests/s.
- Hit ratio 85%.
- 1,0 attempt/miss.

\[
2.000 \times 0,15 = 300\ AS\ calls/s
\]

So với remote introspection mỗi request, tải AS giảm từ khoảng 2.000 xuống 300 calls/s trong workload giả định. Kết quả thật phụ thuộc token reuse, TTL, cache eviction, pod count và traffic distribution.

Đo:
- Cache hit/miss.
- AS calls/s và attempts/miss.
- p50/p95/p99 end-to-end.
- Cache memory/evictions.
- Pool pending/in-flight.
- Error ratio theo category.
- Revocation-to-deny time.

## 35. Fault injection: AS outage

Các tình huống:
1. Cache miss + AS timeout.
2. Cache miss + AS 503.
3. Fresh positive cache + AS 503.
4. Cache entry vừa hết `notAfter` + AS 503.
5. Caffeine cache bị clear + AS 503.
6. AS caller credential sai.
7. Malformed introspection response.

Kỳ vọng:
- Cache miss không tạo principal khi AS không trả lời.
- Fresh positive entry có thể được dùng chỉ trong policy freshness budget.
- Entry hết freshness không được dùng.
- AS error không bị biến thành active:false.
- Không có protected side effect khi request không authenticated.
- API response được map theo dependency contract và không lộ AS internals.

## 36. Metrics và logs

Metrics gợi ý:
```text
oauth_introspection_cache_requests_total{result}
oauth_introspection_cache_entry_age_seconds
oauth_introspection_remote_calls_total{outcome}
oauth_introspection_remote_duration_seconds
oauth_introspection_inflight
oauth_introspection_cache_evictions_total
oauth_introspection_cache_size
oauth_introspection_revocation_invalidations_total
oauth_introspection_stale_entry_rejections_total
```

Labels phải bounded. Không dùng raw token, token fingerprint, subject, email hoặc arbitrary tenant ID.

Structured log có thể chứa:
- Service/issuer group.
- Outcome category.
- Cache hit/miss/stale.
- Duration.
- Attempt number.
- Policy version.
- Request/trace ID.
- Deployment version.

Không log Authorization header, raw token, HMAC fingerprint, RS Basic secret, introspection request body hoặc raw AS response.

## 37. Rollout theo từng giai đoạn

1. **Baseline:** đo AS calls/s và latency khi chưa có cache.
2. **Shadow:** tạo key và tính TTL nhưng chưa dùng cache decision; so sánh metrics.
3. **Canary:** bật cache cho một phần traffic/instances.
4. **Compare:** so principal/authorities và authorization outcome với remote baseline trong test-safe environment.
5. **Expand:** tăng traffic nếu freshness/revocation tests pass.
6. **Observe:** theo dõi hit ratio, p99, AS load, evictions và revoke-to-deny.
7. **Rollback:** disable cache, invalidate namespace và quay về remote introspection.
8. **Review:** xác nhận AS capacity chịu được remote-only mode trước khi production rollout.

Không chạy shadow introspection bằng cách gửi raw token tới một AS/host chưa được allowlist. Shadow path không được tạo business side effects.

## 38. Rollback và kill switch

Rollback phải:
- Tắt decorator hoặc chuyển sang remote delegate.
- Không đổi grant/token format.
- Giữ nguyên issuer/audience/scope/tenant validation.
- Xóa cache namespace nếu projection/policy có vấn đề.
- Hạn chế retry để tránh AS overload.
- Theo dõi AS latency/capacity khi cache bị tắt.
- Có thể bật lại sau khi fix và chạy regression tests.

Nếu AS không đủ capacity để nhận full traffic khi cache tắt, rollout phải có kế hoạch capacity hoặc rate limiting. Không lấy fail-open làm rollback strategy.

## 39. Acceptance criteria

Dự án chỉ đạt khi:
- [ ] Cache key HMAC không chứa raw token.
- [ ] Key namespace cô lập issuer/RS/audience/tenant/policy.
- [ ] Cache chỉ chứa positive verified immutable principal projection.
- [ ] TTL bị hard-bound bởi configured TTL, expiry, clock-skew margin và revocation age.
- [ ] Không có sliding TTL vượt `notAfter`.
- [ ] Active:false và dependency failures không bị cache lẫn nhau.
- [ ] AS timeout/503 khi cache miss không tạo principal.
- [ ] Fresh cache được dùng đúng policy khi AS tạm unavailable.
- [ ] Cache stale/expired không được dùng.
- [ ] Scope, audience, tenant và object authorization vẫn chạy trên cache hit.
- [ ] Có invalidation path và test race/generation nếu dùng event.
- [ ] Có unit, integration, concurrency và fault-injection tests.
- [ ] Metrics phân biệt logical lookup, cache result và AS HTTP attempt.
- [ ] Logs không có token/secret/fingerprint.
- [ ] Có canary, rollback và AS capacity plan.

## 40. Deliverables

Nộp:
1. `CachingOpaqueTokenIntrospector` và các helper types.
2. Caffeine configuration có maximum size và expiry bound.
3. HMAC `CacheKeyFactory` cùng trusted context model.
4. Token profile validator và immutable principal snapshot.
5. Spring Security wiring.
6. Unit tests cho hit/miss/expiry/context/failure.
7. Integration tests qua actual filter chain và AS HTTP stub.
8. Concurrency/fault-injection test results.
9. Dashboard hoặc metric snapshot baseline vs cache.
10. ADR ngắn ghi TTL/revocation budget, failure semantics và residual risks.
11. Runbook disable cache/AS outage/revocation invalidation.

## 41. Câu hỏi tự kiểm tra

**1. Vì sao chỉ cache positive introspection result?**  
Vì đây là bài lab tối thiểu; inactive và dependency failure có semantics khác nhau, negative cache cần policy riêng.

**2. Vì sao không cache exception AS timeout?**  
Timeout không chứng minh token inactive; cache nó thành inactive sẽ làm sai token state.

**3. Vì sao cache key dùng HMAC?**  
Để tránh raw bearer token xuất hiện trong cache key và tooling, đồng thời ràng buộc key với trusted context.

**4. Vì sao key gồm issuer và audience?**  
Để không reuse kết quả giữa các trust/resource contexts khác nhau.

**5. Vì sao TTL phải nhỏ hơn thời gian còn lại của token?**  
Để cache entry không sống qua expiry.

**6. Vì sao TTL phải bị chặn bởi revocation budget?**  
Vì positive decision cũ có thể tiếp tục cấp quyền sau revoke.

**7. Vì sao không dùng sliding expiration?**  
Vì request liên tục có thể kéo dài một positive decision vượt freshness window đã phê duyệt.

**8. Caffeine local cache có chia sẻ giữa pods không?**  
Không. Mỗi process có cache riêng; cần broadcast invalidation hoặc shared-cache architecture.

**9. Vì sao immutable principal projection quan trọng?**  
Tránh request thay đổi attributes/authorities trong entry dùng chung.

**10. Khi AS down nhưng cache entry còn fresh, có được dùng không?**  
Chỉ khi policy cho phép và entry vẫn trong hard freshness/expiry/revocation bound.

**11. Khi cache miss và AS down?**  
Không có verified state thì fail closed; không tạo principal.

**12. Vì sao cần kiểm audience sau introspection?**  
Token active không đồng nghĩa token được cấp cho API hiện tại.

**13. Vì sao cache hit vẫn cần kiểm tenant/ACL?**  
Authentication không thay thế authorization theo resource/business context.

**14. `Cache.get` có ích gì khi nhiều request cùng miss?**  
Caffeine coalesce load theo key trong cùng process; không giải quyết duplicate giữa pods.

**15. Invalidation event có đủ thay TTL không?**  
Không. Event có thể trễ/mất; TTL/freshness cap và reconciliation vẫn cần.

**16. Race nguy hiểm giữa revoke và cache write là gì?**  
Response active cũ có thể đến sau invalidation và ghi lại entry positive.

**17. Vì sao test helper `opaqueToken()` chưa đủ?**  
Nó có thể dựng Authentication sẵn và bỏ qua introspector/cache thật.

**18. Metrics nào cho biết cache hiệu quả?**  
Hit ratio, AS calls/s, attempts/miss, p95/p99 và eviction/memory.

**19. Tắt cache có thể ảnh hưởng gì?**  
AS nhận lại gần toàn bộ introspection traffic và API latency phụ thuộc remote call.

**20. Nguyên tắc cốt lõi?**  
**Cache chỉ là bản sao tạm thời của một quyết định introspection đã xác minh. Cache key phải đúng trust context, principal phải bất biến, TTL phải bị chặn bởi expiry và revocation budget. Cache miss mà AS không trả lời thì không cấp quyền; cache hit vẫn phải chạy authorization cho request hiện tại.**

## 42. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response, active state và caching considerations.
- [RFC 7662 section 2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active và token metadata.
- [RFC 7662 section 4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): security considerations khi cache response.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer token và error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation.
- [RFC 8707 — OAuth 2.0 Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience-specific tokens.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security recommendations.
- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector` and configuration.
- [Spring Security — Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): bearer filter/provider pipeline.
- [Caffeine Cache Wiki — Population](https://github.com/ben-manes/caffeine/wiki/Population): atomic cache loading and population patterns.
- [Caffeine Cache Wiki — Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction): size/time-based eviction.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): token/credential redaction.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default and object-level authorization.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): retry amplification, load shedding and overload control.

> **Kết quả mong đợi:** RS giảm được introspection calls trong workload có token reuse, nhưng mọi cache hit vẫn có giới hạn freshness rõ ràng. Một positive entry không bao giờ sống quá `notAfter`; token inactive và dependency errors không bị trộn; revoke event có invalidation/fence nếu triển khai; cache miss khi AS unavailable không tạo principal. **Không có verified state còn fresh thì không cấp quyền.**
