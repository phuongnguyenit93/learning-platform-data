# Adding Introspection Caching

> **Chapter:** Hands-On Project  
> **Lesson:** Adding Introspection Caching  
> **Context:** Building a Resource Server using OAuth 2.0 opaque access tokens, Spring Security, and an Authorization Server (AS) via RFC 7662.
>
> **Project Goal:** Add a bounded positive cache for introspection results to reduce AS load and request latency. The cache must preserve security semantics: cache only verified results, bound freshness by the expiry/revocation budget, isolate issuer/resource/tenant contexts properly, and fail closed when no valid verified state exists.

## 1. Project Scenario

You are operating the `orders-service` API. Clients send opaque access tokens in the Bearer header. The Resource Server currently calls AS introspection on every request:

```http
POST /oauth2/introspect
Authorization: Basic <orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

The AS returns token metadata, for example:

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

As traffic grows, the AS receives too many introspection calls and API latency increases accordingly. Your task is to add a cache to the RS, preserve the authentication contract, and measure the effect.

In this lab, the AS is treated as the authoritative source for token state. The Caffeine local cache is an optimization layer on the request path. The cache must not become an independent source of permission grants outside the freshness policy.

## 2. Expected Outcomes

After the project, the system must:
- Call the AS only when no fresh positive cache entry exists.
- Return the same principal/authorities on a cache hit as on direct introspection.
- Never cache inactive tokens, malformed responses, or dependency exceptions.
- Never use a cache entry past `exp`, the TTL, or the revocation freshness budget.
- Never share entries across different issuers, resource servers, audiences, tenants, or policy contexts.
- Never log raw tokens, HMAC fingerprints, or RS client secrets.
- Have unit/integration tests proving cache hits, expiry, invalidation, and AS outage behavior.
- Have metrics to compare logical lookups against outbound AS attempts.

## 3. Scope and Assumptions

The exercise assumes:
- Java and Spring Boot/Spring Security compatible with the version managed by your project.
- The RS already has a working remote `OpaqueTokenIntrospector`.
- The AS introspection endpoint has TLS and RS caller authentication enabled.
- The API already has clear issuer, audience/resource, scope, and tenant policies.
- The lab implements a **per-RS-instance in-memory cache** using Caffeine.
- The cache stores only positive verified principal projections.
- Cache invalidation events are an extension; TTL is a mandatory freshness bound even when events are not active.

Do not implement an AS, do not issue tokens yourself, do not modify OAuth grant flows, and do not switch tokens to JWT.

## 4. Before-and-After Architecture Diagrams

Before caching:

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

After caching:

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

A cache hit only skips the remote introspection call. The RS still runs all required authorization checks for the current request.

## 5. Mandatory Processing Flow

1. Receive the Bearer token from the Spring Security filter chain.
2. Determine the trusted context: issuer registration, RS caller, audience/resource, tenant context, and policy version.
3. Build the cache key from the HMAC fingerprint of the token combined with the trusted context.
4. Look up the cache entry.
5. If the entry is still fresh, return the principal projection.
6. If the entry's freshness has expired, remove it via compare-and-remove and then call the remote introspector.
7. The delegate introspector verifies the token with the AS.
8. The validator checks issuer, audience, expiry, and the required profile.
9. Create an immutable projection and compute `notAfter`.
10. Cache the positive entry if a freshness window remains.
11. Return the principal to Spring Security to continue processing authorities and authorization.
12. If the AS fails to return a result and no fresh verified cache entry exists, propagate the dependency failure per the error contract; do not create a principal.

## 6. Cache Decisions in the Project

Use a Caffeine local cache because:
- The API can access the cache directly in-process.
- No network hop to Redis is needed per lookup.
- The cache is cleared automatically when the process restarts, avoiding stale snapshot restoration.
- It has entry count limits and hit/miss statistics.
- Short TTLs and fault behavior can be tested easily.

Accepted trade-offs:
- Each pod has its own cache.
- A token may be introspected once per pod after a cold start.
- Invalidation must be sent to each instance or use a shared generation/version.
- Restarts/scale-outs temporarily increase cache misses.
- A local cache does not automatically synchronize revocations across regions.

If a shared cache is needed, that is a separate architectural change requiring an HMAC key namespace, serialization allowlist, encryption/access control, schema versioning, cross-region invalidation, and disaster recovery.

## 7. Choose the Freshness Policy Before Coding

Definitions:
- `configuredTtl`: maximum cache TTL configured by operations.
- `exp`: expiration timestamp returned by the AS and parsed/validated.
- `maxRevocationAge`: maximum window allowed to use a cached positive decision.
- `clockSkewMargin`: safety margin subtracted before expiry.
- `now`: timestamp when the RS finishes verifying the response.

Compute:

\[
notAfter =
\min(now + configuredTtl,\ exp - clockSkewMargin,\ now + maxRevocationAge)
\]

An entry may only be used when:

\[
now < notAfter
\]

Example:
- Configured TTL: 20 seconds.
- Remaining token lifetime: 90 seconds.
- Revocation budget: 5 seconds.
- Safety margin: 1 second.

Then the effective maximum cache lifetime is 5 seconds (and may be shorter if the token is close to expiring). Do not use a sliding TTL to extend a positive decision on each cache hit.

`maxRevocationAge` is a policy approved by the security owner, not an RFC 7662 default. If the system requires revoke-to-deny within 1 second, both TTL and event propagation must meet that budget.

## 8. Cache Key Security Requirements

Do not use raw tokens as Redis/Caffeine keys because keys can appear in heap dumps, diagnostics, or cache tooling.

Create a fingerprint:

\[
fingerprint = HMAC\text{-}SHA256(cacheKeySecret,\ canonicalContext \Vert token)
\]

The context should include:
- Issuer/trusted AS registration ID.
- Resource Server caller registration ID.
- Expected audience/resource.
- Tenant security domain if decisions depend on the tenant.
- Policy/projection version.
- The token value as HMAC input.

Use canonical encoding with length prefixes or standard encoding to prevent two different field sets from producing the same concatenated string. The HMAC secret must be managed/rotated. When rotating the key or policy namespace, old cache entries automatically become unreachable and cold-start again.

An HMAC fingerprint is still sensitive data that can correlate requests; do not log fingerprints and do not use them as metric labels.

## 9. Requirements for the Principal Projection

The cached object should hold only what the RS needs:
- Stable principal name.
- Verified allowlisted attributes.
- Mapped authorities.
- Issuer/resource context.
- Audience/resource.
- Expiry and absolute `notAfter`.
- Policy version.
- Revocation generation if present.

Do not store the entire response body unnecessarily. Do not retain mutable maps/lists returned by the delegate. Create an immutable snapshot before caching.

With a local cache, the principal object can be kept in memory if attributes and authorities are immutable. If using Redis/shared cache, do not serialize arbitrary Java classes; define a versioned projection schema and explicit field allowlist.

## 10. Suggested Package Structure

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

You can adjust packages to match repository conventions. Do not create extra modules if the current project does not need them.

## 11. Dependencies

Keep the Spring Security OAuth2 Resource Server dependency the application already uses. Add Caffeine through the project's dependency management.

Illustrative Gradle:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("com.github.ben-manes.caffeine:caffeine")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

If the project does not manage the Caffeine version via a BOM, declare a platform-approved version. Do not copy an arbitrary version into the project while bypassing dependency constraints.

## 12. Cache Configuration

Example configuration:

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

The values above are only lab configuration. Production must be based on the revoke-to-deny budget, token lifetime, traffic, memory budget, and AS capacity.

Validate at startup:
- TTL must be positive.
- Revocation age must be positive and must not exceed security policy.
- Clock skew margin must be non-negative.
- Maximum size must be bounded.
- Namespace/policy version must be non-empty.
- HMAC secret must have sufficient entropy and be rotatable.
- When the cache is disabled, it must call the delegate directly.

Do not allow client requests to control TTL, cache namespace, or audience.

## 13. Initializing the Caffeine Cache

Example:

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

Caffeine `expireAfterWrite` is a global hard upper bound. Each `CacheEntry` still must check `notAfter` itself, because token expiry and revocation budgets can be shorter than the global TTL.

Cache size needs to be dimensioned according to the number of active tokens used within the freshness window and memory per entry. Do not leave the cache unbounded.

## 14. Immutable Cache Entry

An entry can be represented as:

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

`principal` must be an immutable snapshot created by `PrincipalSnapshotFactory`. Do not cache a mutable object whose authorities/attributes could be modified by one request and affect subsequent requests.

Do not use `createdAt + ttl` instead of absolute `notAfter` when a hard bound by `exp` is required.

## 15. Creating an Immutable Principal Snapshot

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

This is a skeleton. Adjust the allowlist to match the actual AS response. If an attribute contains nested mutable maps/lists, perform a deep immutable copy or convert it to a domain value type. Do not copy a claim just because it exists in the response.

## 16. Parsing Expiry Strictly

`exp` is a point-in-time timestamp, not a direct TTL. The parser must know the data types used by the introspector/converter.

An extractor can accept the agreed types:
- `Instant`.
- `Date`.
- `Number` epoch seconds if the AS contract specifies so.

Do not guess epoch milliseconds vs. seconds based on the magnitude of the number. Do not accept strings without an explicit timezone. If `exp` is missing in a profile that requires expiry, reject the response or disallow caching per published policy.

Test boundaries: exp in the past, exp equal to `now`, exp below the safety margin, exp parse overflow, and clock skew.

## 17. Cache Key Factory Using HMAC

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

Create a new `Mac` per call because `Mac` is not thread-safe. In real code, validate inputs and protect the secret byte array. `TrustedIntrospectionContext` must be built from verified server-side configuration/routing/membership, never taken directly from untrusted request headers.

## 18. Trusted Context Must Not Be Taken Blindly from Token Requests

Example record:

```java
public record TrustedIntrospectionContext(
        String issuerId,
        String resourceServerId,
        String audience,
        String tenantId,
        String policyVersion) {
}
```

Value sources:
- `issuerId`: AS registration configured/selected by the RS via a trusted resolver.
- `resourceServerId`: client registration of the RS when calling introspection.
- `audience`: resource protected by the endpoint/service.
- `tenantId`: tenant resolved from trusted route/membership context.
- `policyVersion`: version of the claim mapper/authorization projection.

Do not take `audience` or `tenantId` from a client-sent header and use it directly as a trust boundary. For multi-tenant endpoints, resolve and authorize the tenant before looking up the cache under that context.

## 19. Token Profile Validator

The validator is responsible for checking:
- Issuer matches the trusted registration.
- Audience/resource contains the current API.
- Expiry exists and is still valid.
- Scopes/claims have the expected types and profile.
- Subject/client identity has the required fields.
- Tenant binding (if included in the token profile).
- Sender-binding metadata (if using mTLS/DPoP).

The Spring introspector handles the active state per its implementation. The application validator adds API-specific policies. Do not assume `active=true` means the token has the right audience or sufficient scopes.

The validator should return the parsed expiry:

```java
interface TokenProfileValidator {
    Instant validateAndGetExpiry(
        OAuth2AuthenticatedPrincipal principal,
        TrustedIntrospectionContext context,
        Instant now);
}
```

If validation fails, do not write to the cache. Token/profile errors are mapped according to the authentication policy; dependency errors from the AS must remain in a separate category.

## 20. CachingOpaqueTokenIntrospector

This is the core of the lab:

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

The skeleton needs constructors, imports, null/config validation, and helper types. Adapt `TrustedContextResolver` to the application's request lifecycle; if the introspector is called outside a request scope, pass the context explicitly rather than using an uncontrolled ThreadLocal.

Key points:
- Cache hits return only entries that are still fresh.
- Stale entries are removed via compare-and-remove.
- `Cache.get` helps coalesce concurrent loads for the same key on cache misses.
- Delegate exceptions must never be turned into a principal, and error mapping must preserve proper semantics.
- Never cache inactive responses or dependency failures.
- `notAfter` is hard-bounded by TTL, expiry, and revocation age.
- The principal is snapshotted before storage.

In production, inspect races between cache invalidation events and in-flight loads. If an event can revoke a token while a load is running, generation/fencing and conditional writes are required; do not rely on this skeleton alone to claim instant push revocation.

## 21. Handling active:false and Exceptions

With Spring's `OpaqueTokenIntrospector`, an inactive token is typically represented by an authentication exception rather than an `active=false` principal.

Rules:
- Inactive token: deny per Bearer invalid-token semantics.
- AS timeout/5xx/TLS/network error: dependency failure; do not cache.
- AS caller 401/403: RS-to-AS credential/permission failure; do not turn into user invalid-token.
- Malformed introspection response: protocol failure; fail closed.
- Missing scope after authentication: authorization denial.
- Wrong audience/issuer: reject token profile.

Never catch every `Exception` and return `null`, a default principal, or empty authorities. If you need to map dependency errors to 502/503/504, use a typed failure adapter/handler suited to your Spring Security version and integration-test it through the filter chain.

## 22. Wiring the Decorator into Spring Security

Keep the remote introspector as the delegate and wrap it with the cache decorator:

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

`RemoteIntrospectionClient` is an illustrative adapter representing the existing remote introspector. In a real application, inject the introspector bean configured with the AS URI and RS client authentication. Avoid circular dependencies when auto-configuration also registers an `OpaqueTokenIntrospector`.

Authority mapping must be consistent between cache hits and cache misses. For example, scope `orders:read` is typically mapped to authority `SCOPE_orders:read` by Spring Resource Server convention; check the actual mapper in the version you are using.

## 23. Remote Introspection Configuration Must Still Be Secure

Example properties:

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

Verify property names against your Spring Boot version. Use proper TLS trust, dedicated RS caller credentials, least-privilege introspection permissions, and a secret manager. Never commit secrets, never log Authorization headers, and never forward RS Basic challenges to API clients.

The cache only reduces remote calls; it does not replace RS authentication to the AS when introspection is needed.

## 24. Explicit Invalidation on Revocation

Provide an internal API to evict entries under a trusted context:

```java
public void evict(String token, TrustedIntrospectionContext context) {
    String key = keyFactory.create(context, token);
    cache.invalidate(key);
}
```

Only trusted revocation handlers/event consumers may call this method. Do not expose an endpoint allowing clients to submit arbitrary tokens to evict or cause cache DoS.

If the AS event only carries a token identifier:
- Use an identifier/fingerprint agreed upon between the AS and RS.
- Do not assume an opaque token can be decoded to extract `jti`.
- You can invalidate by issuer/tenant generation when the exact per-token key cannot be determined.
- Events must be authenticated, integrity-protected, versioned, and idempotent.

A local Caffeine cache requires broadcasting invalidations to all pods. Without broadcast, TTL remains the hard upper bound and revoke-to-deny cannot be faster than the freshness policy.

## 25. Preventing Races Between Revocation and Cache Writes

Scenario:
1. The RS starts introspection.
2. The AS returns `active=true`.
3. The AS commits a revocation and the event consumer invalidates the key.
4. The stale active response arrives late and writes back to the cache.

Without a fence, the token could be resurrected in the cache.

Advanced handling:
- Per-token or per-issuer revocation generation.
- Capture the generation before the remote call.
- Before writing to the cache, verify the generation has not changed.
- Include the generation in the cache key/entry.
- Conditional write/CAS.
- Older events must never decrement the generation.
- Test the race using a latch/barrier.

A hard TTL bound is still required because events can be delayed or lost. Invalidation events reduce revocation latency; they do not remove the freshness cap requirement.

## 26. Is a Negative Cache Needed?

The lab defaults to **not caching negative results**.

Reasons:
- An inactive AS response can result from an unknown, expired, or revoked token, or caller/resource context.
- Newly issued tokens may not yet be consistently replicated across all AS nodes.
- A negative cache can preserve false denials after state changes.
- The Spring introspector may throw an exception instead of returning a principal.

If there is a need to reduce repeated invalid-token traffic, design a dedicated negative cache:
- Very short TTL.
- Keyed with the same trusted context.
- Cache only verified `active:false` results.
- Never cache AS 401/403/429/5xx/timeout/protocol errors.
- Test token issuance/replication lag.
- Bound cache size to prevent attackers from creating unbounded keys.

Do not merge a negative cache with a dependency-failure cache.

## 27. Disabling Cache and Kill Switch

There must be a configuration to disable the cache safely:
- Cache disabled → call the remote introspector directly.
- Do not change issuer/audience/scope validation.
- Do not keep stale entries after disabling.
- Able to invalidate the entire cache namespace.
- Have a metric showing the active mode.
- Mode changes have an audit/config version.

The kill switch only reverts to remote verification. If the AS cannot handle the capacity, requests may become slow or unavailable; never switch to fail-open.

## 28. Unit Test: Cache Hit Calls AS Only Once

Use a mock delegate and a verified principal fixture:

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

Additional tests:
- Authorities remain intact.
- Allowlisted attributes remain intact.
- Cache keys differ when issuer/audience/tenant/policy differs.
- Raw token does not appear in keys.
- Stale entries are removed.
- Cache size never exceeds the maximum.
- Disabled cache calls the delegate every time.

## 29. Unit Test: Expiry and Freshness Boundaries

Use a controllable `Clock` to avoid `Thread.sleep()`:

| Point in Time | Expected |
| --- | --- |
| Before `notAfter` | Cache hit |
| Exactly `notAfter` | Cache miss |
| After `notAfter` | Cache miss |
| After `exp` | Token rejected |
| Within clock-skew safety margin | Do not cache/deny per policy |
| Past max revocation age | Do not use positive entry |
| Policy version changed | Old cache key/entry is not used |

Verify the formula with fixed timestamps. Do not rely on random test-runner timing.

## 30. Unit Test: Dependency Failures Are Not Cached

Example:
- First call: delegate times out.
- Next request: delegate succeeds and returns active.
- The second request must call the delegate again because the first did not create a cache entry.

Assert:
- No principal is returned on timeout.
- No positive cache entry is created from an exception.
- Error category is preserved for mapping.
- The `active` result metric is not incremented on timeout.

Do the same for AS caller 401/403, 429, 503, and malformed responses. Do not simulate all failures with a single exception message.

## 31. Integration Test: Using a Real AS HTTP Stub

Use WireMock/MockWebServer or an equivalent test server:
- Stub `/oauth2/introspect`.
- Verify RS caller authentication.
- Return an active response with scope/audience/exp.
- Send two requests through the actual `SecurityFilterChain`.
- Assert the stub receives one introspection call while the cache is fresh.
- Advance the clock/expire the cache and assert a second call.
- Return active:false and verify the API denies.
- Return 503 and verify the dependency failure contract.

**Do not rely solely on the `opaqueToken()` MockMvc test helper** when the goal is testing introspection/caching: that helper can synthesize a pre-built authentication and bypass the remote introspector. Real requests must go through the filter/provider/introspector pipeline.

## 32. Integration Test: Authorization Still Runs on Cache Hits

A cache hit only proves the token was verified within the freshness window. Every request still must:
- Check scopes/authorities.
- Check audience/resource policy.
- Check tenant membership.
- Check owner/ACL.
- Check object state/business rules.
- Check DPoP/mTLS proof for the current request if required by the profile.

Write tests with the same token:
- Reading an order of tenant A: allow.
- Reading an order of tenant B: deny.
- Calling a write endpoint with only read scope: deny.
- Sending an invalid sender-constrained proof: deny.

If a cache hit bypasses the checks above, the architecture is broken.

## 33. Concurrency Tests and Single-Flight

On concurrent cache misses:
- 100 requests with the same token should not trigger 100 AS calls if the cache loader coalesces properly.
- Different tokens still run concurrently but must be bounded.
- A failing loader must not write a success cache entry.
- Cancellation/timeout must not leave a partial principal in the cache.
- Invalidation races must not let stale responses resurrect entries.

Caffeine `Cache.get(key, mappingFunction)` performs atomic per-key loading. If an implementation separates get/put manually, it needs separate single-flight handling or must accept duplicate calls within measured bounds.

Also test multi-pod cold starts: local single-flight only deduplicates within one process, not across the entire cluster.

## 34. Load Testing and Calculating Outbound AS Calls

Let:
- \(\lambda_r\): protected requests/second.
- \(h\): positive cache hit ratio.
- \(a\): average attempts per miss.
- \(\lambda_{AS}\): outbound AS attempts/second.

Approximately:

\[
\lambda_{AS} = \lambda_r \times (1-h) \times a
\]

Example:
- 2,000 requests/s.
- 85% hit ratio.
- 1.0 attempt/miss.

\[
2,000 \times 0.15 = 300\ AS\ calls/s
\]

Compared to remote introspection on every request, AS load drops from about 2,000 down to 300 calls/s in the assumed workload. Real results depend on token reuse, TTL, cache eviction, pod count, and traffic distribution.

Measure:
- Cache hits/misses.
- AS calls/s and attempts/miss.
- End-to-end p50/p95/p99.
- Cache memory/evictions.
- Pool pending/in-flight requests.
- Error ratio by category.
- Revocation-to-deny time.

## 35. Fault Injection: AS Outage

Scenarios:
1. Cache miss + AS timeout.
2. Cache miss + AS 503.
3. Fresh positive cache + AS 503.
4. Cache entry just past `notAfter` + AS 503.
5. Caffeine cache cleared + AS 503.
6. Wrong AS caller credentials.
7. Malformed introspection response.

Expectations:
- Cache misses do not create a principal when the AS does not respond.
- Fresh positive entries may be used only within the policy freshness budget.
- Entries past freshness are not used.
- AS errors are not converted into active:false.
- No protected side effects occur when a request is unauthenticated.
- API responses are mapped per the dependency contract without exposing AS internals.

## 36. Metrics and Logs

Suggested metrics:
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

Labels must be bounded. Never use raw tokens, token fingerprints, subjects, emails, or arbitrary tenant IDs.

Structured logs may contain:
- Service/issuer group.
- Outcome category.
- Cache hit/miss/stale.
- Duration.
- Attempt number.
- Policy version.
- Request/trace ID.
- Deployment version.

Never log Authorization headers, raw tokens, HMAC fingerprints, RS Basic secrets, introspection request bodies, or raw AS responses.

## 37. Phased Rollout

1. **Baseline:** measure AS calls/s and latency before caching.
2. **Shadow:** build keys and compute TTLs without using cache decisions; compare metrics.
3. **Canary:** enable the cache for a slice of traffic/instances.
4. **Compare:** compare principals/authorities and authorization outcomes against the remote baseline in a test-safe environment.
5. **Expand:** increase traffic once freshness/revocation tests pass.
6. **Observe:** monitor hit ratio, p99, AS load, evictions, and revoke-to-deny.
7. **Rollback:** disable the cache, invalidate the namespace, and revert to remote introspection.
8. **Review:** confirm AS capacity can handle remote-only mode before production rollout.

Never run shadow introspection by sending raw tokens to an unallowlisted AS/host. The shadow path must not produce business side effects.

## 38. Rollback and Kill Switch

Rollback must:
- Disable the decorator or switch to the remote delegate.
- Leave grant/token formats unchanged.
- Preserve issuer/audience/scope/tenant validation.
- Clear the cache namespace if projection/policy has issues.
- Limit retries to avoid overloading the AS.
- Monitor AS latency/capacity while the cache is disabled.
- Allow re-enabling after fixes and regression tests pass.

If the AS lacks capacity for full traffic when the cache is off, the rollout must have a capacity or rate-limiting plan. Never treat fail-open as a rollback strategy.

## 39. Acceptance Criteria

The project passes only when:
- [ ] HMAC cache keys contain no raw tokens.
- [ ] Key namespace isolates issuer/RS/audience/tenant/policy.
- [ ] Cache stores only positive verified immutable principal projections.
- [ ] TTL is hard-bounded by configured TTL, expiry, clock-skew margin, and revocation age.
- [ ] No sliding TTL extends past `notAfter`.
- [ ] Active:false and dependency failures are not conflated in caching.
- [ ] AS timeout/503 on a cache miss creates no principal.
- [ ] Fresh cache is used strictly per policy during temporary AS unavailability.
- [ ] Stale/expired cache entries are never used.
- [ ] Scope, audience, tenant, and object authorization still run on cache hits.
- [ ] Invalidation path and race/generation tests exist if events are used.
- [ ] Unit, integration, concurrency, and fault-injection tests exist.
- [ ] Metrics distinguish logical lookups, cache results, and AS HTTP attempts.
- [ ] Logs contain no tokens/secrets/fingerprints.
- [ ] Canary, rollback, and AS capacity plans exist.

## 40. Deliverables

Submit:
1. `CachingOpaqueTokenIntrospector` and helper types.
2. Caffeine configuration with maximum size and expiry bounds.
3. HMAC `CacheKeyFactory` with the trusted context model.
4. Token profile validator and immutable principal snapshot.
5. Spring Security wiring.
6. Unit tests for hit/miss/expiry/context/failure.
7. Integration tests through the actual filter chain and AS HTTP stub.
8. Concurrency/fault-injection test results.
9. Dashboard or metric snapshot comparing baseline vs. cache.
10. A short ADR documenting TTL/revocation budgets, failure semantics, and residual risks.
11. Runbook for disabling the cache/AS outage/revocation invalidation.

## 41. Self-Check Questions

**1. Why cache only positive introspection results?**  
Because this is a minimal lab; inactive states and dependency failures have different semantics, and a negative cache requires its own policy.

**2. Why not cache AS timeout exceptions?**  
A timeout does not prove a token is inactive; caching it as inactive would misrepresent token state.

**3. Why do cache keys use HMAC?**  
To keep raw bearer tokens out of cache keys and tooling, while binding keys to trusted context.

**4. Why do keys include issuer and audience?**  
To prevent reusing results across different trust/resource contexts.

**5. Why must the TTL be shorter than the token's remaining lifetime?**  
So a cache entry never outlives expiry.

**6. Why must the TTL be capped by the revocation budget?**  
Because a stale positive decision could continue granting access after revocation.

**7. Why not use sliding expiration?**  
Because continuous requests could extend a positive decision beyond the approved freshness window.

**8. Is a Caffeine local cache shared across pods?**  
No. Each process has its own cache; broadcast invalidation or a shared-cache architecture is required.

**9. Why is an immutable principal projection important?**  
To prevent a request from mutating attributes/authorities inside a shared entry.

**10. When the AS is down but a cache entry is still fresh, can it be used?**  
Only when policy permits and the entry remains within hard freshness/expiry/revocation bounds.

**11. When there is a cache miss and the AS is down?**  
Without verified state, fail closed; do not create a principal.

**12. Why check audience after introspection?**  
An active token does not automatically mean the token was issued for the current API.

**13. Why must cache hits still check tenant/ACL?**  
Authentication does not replace authorization based on resource/business context.

**14. How does `Cache.get` help when multiple requests miss simultaneously?**  
Caffeine coalesces loads per key within the same process; it does not eliminate duplicates across pods.

**15. Are invalidation events enough to replace TTL?**  
No. Events can be delayed or lost; TTL/freshness caps and reconciliation are still necessary.

**16. What is the dangerous race between revocation and cache writes?**  
An old active response can arrive after invalidation and write the positive entry back.

**17. Why is the `opaqueToken()` test helper insufficient?**  
It can construct a pre-authenticated principal and bypass the real introspector/cache.

**18. Which metrics show whether the cache is effective?**  
Hit ratio, AS calls/s, attempts/miss, p95/p99, and evictions/memory.

**19. What can turning off the cache affect?**  
The AS receives nearly all introspection traffic again and API latency depends on remote calls.

**20. Core principle?**  
**A cache is only a temporary copy of a verified introspection decision. Cache keys must capture the right trust context, principals must be immutable, and TTLs must be capped by expiry and the revocation budget. On a cache miss where the AS does not respond, grant no access; on a cache hit, still run authorization for the current request.**

## 42. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response, active state, and caching considerations.
- [RFC 7662 section 2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active and token metadata.
- [RFC 7662 section 4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): security considerations when caching responses.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer tokens and error semantics.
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
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): retry amplification, load shedding, and overload control.

> **Expected Outcome:** The RS reduces introspection calls in workloads with token reuse, while every cache hit remains bounded by clear freshness limits. A positive entry never lives past `notAfter`; inactive tokens and dependency errors are not conflated; revocation events have invalidation/fencing if implemented; cache misses when the AS is unavailable create no principal. **Without fresh verified state, grant no access.**
