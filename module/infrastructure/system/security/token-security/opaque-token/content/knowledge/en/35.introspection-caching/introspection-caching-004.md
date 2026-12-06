# Cache TTL

**TTL (Time To Live) cache** in **token introspection** is the duration a Resource Server (RS) is allowed to reuse the **access token verification result** received from the Authorization Server (AS), instead of calling the **RFC 7662** endpoint again for every request. A short TTL keeps token status, scopes, or permissions closer to the AS; a long TTL reduces latency and AS load but risks **continuing to accept tokens that have been revoked or whose permissions have changed**.

This is the **“TTL cache”** lesson in the **Introspection caching** chapter, module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The content is placed in the context of **opaque access tokens**: the RS cannot trust claims from the token string itself; it must verify via the AS or **verified** introspection metadata within the scope of the cache policy. The lesson distinguishes opaque tokens from JWTs, along with scope, audience, expiration, revocation, sender constraints, and resilience when the AS fails.

> **Unbreakable invariant:** **A cache hit only replaces the remote introspection call for the allowed duration; it does not grant additional permissions, does not extend the access token lifetime, and does not replace object-level authorization or sender proof for the current request.** According to **RFC 7662**, if an introspection response contains `exp`, it **MUST NOT** be cached beyond the `exp` instant. Do not use indefinite `stale-while-error` to bypass AS failures.

**Technical scope:** The Spring Security snippets use the Servlet stack, `OpaqueTokenIntrospector`, and the Caffeine library as examples. The TTL/timeout numbers are labeled as hypothetical; they are **not** universal security configurations. Custom validator classes, cache wrappers, and metadata formats vary by Spring Security version, AS, and organizational contract; every implementation must have integration/security tests.

## 1. Learning objectives

After completing this lesson, you will be able to:

1. Explain how **TTL introspection cache** differs from token lifetime, HTTP cache TTL, session lifetime, and refresh-token lifetime.
2. Cite the exact mandatory limit in RFC 7662 regarding `exp`.
3. Calculate **positive TTL** with an upper bound based on `exp`, max policy TTL, freshness/SLO, and safety margin.
4. Identify mismatches in **seconds vs milliseconds**, clock skew, null/wrong-type/expired timestamps, and slow AS response times.
5. Design a **cache key** that does not expose the Bearer token, partitioned by AS trust domain/RS identity/audience/policy.
6. Distinguish **positive**, **negative**, and **unknown/error** caches; avoid negative cache causing false lockouts and error cache becoming fail-open.
7. Calculate the delay for enforcing **revocation**, scope/tenant/role changes, and the shortcomings of fixed TTL.
8. Choose between local vs distributed cache, eviction, single-flight, capacity, concurrency, and propagation.
9. Create an `OpaqueTokenIntrospector` wrapper that does not cache past expiration and does not fabricate an authenticated principal.
10. Write tests using a fake clock, `now >= exp` boundary, revoke races, stampede, and AS outage.

## 2. Why does token introspection need a cache?

For an API receiving an opaque Bearer token:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

The Resource Server calls the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

The AS may return:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "orders-bff",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1924992000
}
```

If the client sends 100 consecutive requests, the RS calling the AS 100 times creates extra network latency, load on the database/token-state store, and the risk of cascading failures. A cache with a bounded TTL can reduce the number of network calls.

### The cost to pay

- When the AS revokes a token after an introspect call, the RS may continue trusting the `active:true` entry until the TTL expires.
- Role/scope/tenant metadata changes at the AS while the cache has not updated yet.
- An incorrect cache key can cause **cross-tenant/cross-resource authorization**.
- Caching past `exp` can allow an expired token.
- Failing open during an AS error can turn an old cache entry into a “permanent access pass”.

**Essence:** reducing latency and AS load in exchange for **bounding the freshness of security information**. This is a security policy decision, not merely performance tuning.

## 3. Diagram: where does the cache sit in the authentication path?

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant K as Verified Introspection Cache
    participant A as Trusted Authorization Server
    participant Z as Authorization / ACL
    C->>R: GET /api/orders + Bearer T
    R->>K: lookup(HMAC(T), AS, RS, policy)
    alt Cache HIT còn TTL và claims hợp lệ
        K-->>R: verified principal metadata
    else MISS / EXPIRED
        R->>A: authenticated POST /introspect, token=T
        A-->>R: active:true, scope, aud, exp, ...
        R->>R: Validate AS + resource policy
        R->>K: store positive with bounded TTL
    end
    R->>Z: Check scope, audience, tenant, sender proof, ACL
    Z-->>R: Allow / Deny
    R-->>C: Authorized response or security failure
```

The cache hit branch **does not require an AS network call**, yet still needs to check **expiration**, policy version, and request-dependent conditions if not already bound in the cache key. If the AS returns `active:false` or an error, a positive cache entry must not be created.

### Cache placement

| Location | Condition | Risk |
|---|---|---|
| Inside `OpaqueTokenIntrospector` wrapper | Easy to use with Spring Security Resource Server | Must handle TTL and metadata trust manually |
| Shared authentication service | Reused across multiple APIs | Cross-resource/trust context and single point of failure |
| Gateway trusted boundary | Reduces incoming AS calls | Downstream still needs a trust contract and domain ACL |
| Distributed Redis-like cache | Shared by multiple replicas | Network overhead, secret/metadata storage, invalidation |
| Per RS instance (Caffeine) | Simple, low latency | Revocation cache diverges, duplicate misses across nodes |

There is no single cache placement that fits every system. The deciding factors are **who verified the token, what the policy context is, and whom the cache serves**.

## 4. What does RFC 7662 say about caching and `exp`?

**RFC 7662, section 4 (*Security Considerations*)** allows the RS to cache introspection responses, but requires the design to balance load/latency against the risk of stale token state. When the response contains an `exp` parameter, it **must not be cached past that time**.

### Three constraint levels

1. **Mandatory standard:** If `exp` is present, the cached response **MUST NOT** exceed `exp`.
2. **Enterprise policy:** A max TTL much shorter than `exp` can be set (e.g., 15 seconds for sensitive routes).
3. **Additional freshness:** If scope/role/tenant changes can invalidate quickly, the TTL also needs to satisfy SLO or invalidation.

There is no RFC requirement that says “must cache” or “default TTL is 5 minutes”. An RS can **cache nothing** to prioritize freshness if AS capacity/latency allows.

### Distinguishing response from authentication

```text
RFC 7662 introspection response
   active: boolean
   scope/aud/sub/exp/other metadata

Resource Server validates + maps
   OAuth2AuthenticatedPrincipal
   SCOPE_orders:read
   local authorization policy

Cache may store:
   verified response/validated principal under exact trust context
```

**Only cache metadata verified against the current policy**, do not cache unverified JSON from an untrusted endpoint. `active:true` **does not automatically replace** issuer/audience/tenant checks if resource policy requires them.

## 5. Cache TTL differs from token expiration and refresh-token lifetime

| Term | Meaning | Decision |
|---|---|---|
| **Access token `exp`** | The token is no longer valid after the specified time | Token validation policy/AS |
| **Cache TTL** | How long a cache entry is allowed to be reused | RS cache + security policy |
| **Introspection freshness age** | How old the metadata is since verification | RS |
| **Refresh-token lifetime** | How long the credential used to request a new access token remains valid | AS/token endpoint |
| **Session timeout** | How long the browser/BFF session remains valid | Session layer |
| **HTTP response Cache-Control TTL** | How long a proxy/browser may cache an HTTP representation | HTTP caching semantics |
| **Cache idle timeout** | Entry is evicted if not accessed | Cache implementation |
| **Maximum authorization staleness** | Maximum duration stale permissions are tolerated | Security/business policy |

An access token with `exp` 30 minutes from now **does not mean** the introspection cache may be used for the full 30 minutes. Conversely, a 15-second TTL **does not cause the access token itself to expire after 15 seconds**; it only requires the RS to re-verify after that time.

### Three especially important concepts

- **Token exp** is the hard upper bound of the cache when the AS returns `exp`.
- **Max positive TTL** is the policy upper bound for a single verification.
- **Revocation enforcement delay** is the time from AS revocation until **all RS instances actually reject**; it usually depends on TTL and propagation/races, not strictly equaling TTL.

## 6. Bounded positive TTL formula

Notation:

- `t`: the instant the RS finishes receiving and verifying the introspection result, per a controlled clock.
- `E`: trusted token expiration instant from AS `exp`, if present.
- `P`: policy-defined max positive TTL.
- `F`: freshness limit for sensitive data, if different from `P`.
- `S`: non-negative safety margin for clock skew/processing delay.
- `D`: deadline computed from revocation/authorization policy, if present.

### Implementation formula

If `exp` is present and valid:

\[
TTL_{positive}=\max\big(0,\min(P,F,D,E-t-S)\big).
\]

If `F` or `D` is unused, omit them from the `min` operation. If `exp` is missing, **do not arbitrarily set E = infinity**; a specific policy must be chosen, such as no caching or using a very small TTL with a clear AS contract.

```text
valid metadata?
  no -> NO POSITIVE CACHE
is exp present?
  yes:
    exp_limit = exp - verified_now - safety_margin
    ttl = max(0, min(max_positive_ttl, freshness_ttl, exp_limit))
  no:
    ttl = 0, unless a documented AS profile authorizes bounded no-exp caching

return validated principal only when token is valid now;
cache only if ttl > 0
```

**Note:** `TTL=0` means **do not store in cache**, not automatically treating the token as inactive. If the RS contract requires `exp` and the AS does not provide it, policy may **reject the token**; this differs from “do not cache, yet accept the active token for the current request”.

## 7. TTL calculation examples: four cases

Suppose max positive TTL = **30 seconds**, margin = **2 seconds**:

| Remaining token time before `exp` | Formula | Cached TTL |
|---:|---:|---:|
| 600s | `min(30, 600−2)` | **30s** |
| 27s | `min(30, 27−2)` | **25s** |
| 3s | `min(30, 3−2)` | **1s** |
| 1s | `max(0, min(30, 1−2))` | **0s**, do not cache |
| 0s or negative | Token is no longer valid per `exp` | **Do not authenticate** |

**Two distinct points:** When 1 second remains and the margin is 2 seconds, cache TTL equals 0; policy may choose to **not cache while still processing the request** if `now < exp`, or reject if the margin is a validation requirement. **Cache safety margin** must be distinguished from **token validity leeway**; never use leeway to cache past `exp`.

## 8. How to extract `exp`: NumericDate seconds, not milliseconds

RFC 7662 describes `exp` as the expiration time in **seconds since the Unix epoch**. For example:

```json
{
  "active": true,
  "exp": 1924992000
}
```

`1924992000` is **seconds**, not milliseconds. Self-written code like:

```java
// KHÔNG AN TOÀN: nếu exp đang là seconds mà coi như milliseconds.
Instant expiry = Instant.ofEpochMilli(expSeconds);
```

will compute a date far off, potentially impacting TTL/denial. Other bugs include multiplying `exp` by `1000` twice or comparing `System.currentTimeMillis()` directly against seconds.

### Metadata in Spring Security

`OAuth2AuthenticatedPrincipal#getAttribute("exp")` may be normalized to `Instant` in modern implementations or have another type in tests/custom introspectors. Therefore do not cast blindly:

```java
Object exp = principal.getAttribute("exp");

if (exp instanceof Instant t) {
    // Ưu tiên Instant đã normalize.
} else if (exp instanceof Number seconds) {
    // Chỉ đổi từ epoch seconds nếu AS adapter contract xác nhận.
} else {
    // Missing/wrong type: chính sách rõ, không tự lấy số tùy ý.
}
```

**Do not accept the string `"1924992000"` via lenient indefinite parsing if the AS schema requires a number.** Reject malformed metadata before creating a long-lived entry.

## 9. Boundary: when `now >= exp`, do not authenticate

To avoid off-by-one errors:

```text
if now < exp:  token MAY be valid, subject to all other checks
if now == exp: token is expired
if now > exp:  token is expired
```

In Java:

```java
if (!clock.instant().isBefore(exp)) {
    throw new BadOpaqueTokenException("Token is expired");
}
```

**Do not use `now <= exp` to allow at the exact expiration instant**, and do not add one second to the cache due to “rounding” the TTL.

### When the AS still returns `active:true` near expiration

- The RS must still apply resource policy and check trusted `exp`.
- Cache TTL must not exceed `exp` even if the AS response arrives late.
- Test the exact boundary with a fake clock.
- If clock skew causes conflicting checks, handle skew through policy/time sync and conservative margin, not by extending cache past expiration.

## 10. Wall clock, monotonic time, and clock skew

Two different kinds of time:

| Clock | Used for | Be careful about |
|---|---|---|
| **Wall clock** (`Clock.instant()`, UTC) | Comparing against `exp`/`nbf`, revocation time | NTP adjustment/clock skew |
| **Monotonic ticker** (`System.nanoTime()`, Caffeine Ticker) | Measuring elapsed TTL duration | Cannot be compared directly to Unix epoch |
| **AS clock** | Deciding active status and issuing `exp` | May drift from the RS |
| **Cache server clock** | Expiration in Redis/distributed store | May differ from RS wall clock |

**Do not compare `nanoTime()` against `exp` epoch seconds**. Convert expiry into a TTL duration at the verified timestamp so the cache backend counts with a monotonic timer; simultaneously check `exp` against the wall clock on cache hit if policy requires avoiding clock jumps.

### Clock skew scenario

```text
AS clock = 10:00:00
RS clock = 09:59:55 (-5s skew)
exp       = 10:00:10

RS tính remaining = 15s, nhưng thực tế chỉ còn ~10s.
```

If cache TTL = remaining without a margin, the RS may continue using the cache **after the real `exp`**. NTP synchronization and safety margin/clock-drift monitoring are needed. **No margin can protect against unbounded clock skew**; if skew exceeds a threshold, consider failing closed.

## 11. Compute TTL when receiving the result, not before calling the AS

An introspection call can take 400 ms, 2 seconds, or longer. If `now` is captured **before** calling the AS to compute the TTL, the elapsed network time still gets added to the cache lifetime.

```text
t0 = 10:00:00  RS bắt đầu introspection
t1 = 10:00:02  AS response active:true, exp=10:00:10
Wrong remaining from t0 = 10s
Correct remaining from t1 = 8s
```

**Policy should compute TTL after the delegate finishes verification**, using that timestamp. If there is asynchronous cache propagation to Redis/replicas, recompute the remaining lifetime at store time or store a controlled **absolute expiresAt**. Do not send a 30-second duration through a 10-second queue and then set a 30-second TTL when writing to the cache.

### In-flight validation and races

Even if the initial response is active, the token can expire **while the request is being processed**. Depending on sensitivity:

- Check `exp` when receiving the response and when reading from the cache.
- Re-check `exp` right before critical domain actions if needed.
- For streams/long-running jobs, define a separate reauthorization policy.
- Do not treat a TTL cache as permanent proof for a job lasting many hours.

## 12. Missing `exp`: there is no reliable default TTL

RFC 7662 does not require the AS to always return `exp` for every token. A schema-valid response may look like:

```json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-bff"
}
```

This **does not tell the RS when the token will expire**. Options:

1. **Strict contract**: Orders API requires `exp`; missing → reject authentication.
2. **No-cache fallback**: AS guarantees validity but does not provide expiry; use principal for the current request, **do not store in cache**.
3. **Profile-bound TTL**: AS/RS have an explicit contract on safe token lifetime or max caching duration; pick a very short TTL under policy and monitoring.
4. **Unacceptable**: Treating a token missing `exp` as “never expires” and caching it for several hours.

**Do not infer TTL from `expires_in`** if that is only a client-side OAuth token response value and not verified introspection metadata. `exp`, `iat`, `nbf`, and `expires_in` have different semantics.

### Scope/tenant freshness considerations

Even if the AS states a token does not expire, user permissions can change. Caching without relying on token expiry while ignoring permissions also risks stale privileges. The AS contract must include when scope/roles/tenant metadata are updated and whether event invalidation exists.

## 13. `iat` and `nbf` do not directly determine TTL

- `iat` (*issued at*) is the time the token was issued.
- `nbf` (*not before*) is the time the token becomes usable per profile.
- `exp` (*expiration*) is the expiration boundary.
- Cache TTL is the lifetime **from successful verification until re-verification is needed**.

```text
issued_at ---- not_before ---- introspected_at ---- cache_expires ---- token_exp
  iat             nbf               t0                  t1              E
```

**Do not calculate TTL = `exp - iat`**: that is close to the token's full lifetime, not the remaining lifetime when the RS receives the response. With `nbf` in the future, the token is not valid **currently** if the profile requires checking this field; do not cache `active:true` and wait until after `nbf` to automatically allow it.

## 14. Positive cache: what can be cached?

A positive cache entry can contain:

```text
CacheKey:
  token_hmac_fingerprint
  trusted_as_id
  resource_server_id
  policy_version
  audience_or_trust_context

VerifiedEntry:
  principal_attributes (minimal, validated)
  authorities (scope mapping)
  checked_at
  token_expires_at
  cache_expires_at
  policy_revision
```

**Do not store the raw OAuth token** inside the entry unless necessary; the introspector cache wrapper only needs to return metadata/principal to Spring Security. Internal caches should also not become a source for exporting unbounded user PII.

### “Cache authentication” vs “Cache verified metadata”

- **Cache metadata/principal verified by the AS and RS**, then each request builds authentication following the Spring Security flow.
- **Do not cache a global `SecurityContext`** for reuse across users/threads.
- **Do not copy `BearerTokenAuthentication` from request A to request B**.
- If the token is sender-constrained, cached metadata does not replace **proof of possession for the current request**.
- If policy depends on `client_ip`/device/request method, do not use a per-token entry alone unless the context has been securely bound/verified.

## 15. Negative cache: should `active:false` be cached?

The AS may return:

```json
{"active":false}
```

Operationally, short negative caching can reduce repeated submissions of a token already verified as inactive, but the risks are:

- A newly issued token not yet known to a replica initially might become active shortly after.
- An AS response of `active:false` may reflect caller/resource context, and does not mean the token is globally invalid across every RS.
- The AS may resolve replication/state lag; a long negative TTL causes denial of service for valid tokens.
- If caching failures/malformed responses are treated as negative results, an outage could make the system “remember” valid tokens as invalid without basis.
- Negative cache keys/volume can be flooded by an attacker using random tokens.

### Illustrative policy

```text
positive TTL: 0..max_positive_ttl based on exp and freshness
negative TTL: OPTIONAL, very short, bounded, capacity-limited
unknown/error TTL: NEVER treated as a verified negative/positive result
```

**Do not build a negative cache from arbitrary exceptions**. If the Spring introspector throws `BadOpaqueTokenException`, one must accurately classify whether it came from a verified `active:false`/invalid conclusion or from local policy; avoid using a catch-all to cache `active:false`. Sensitive systems may choose **no negative-caching** for simplicity and accuracy.

## 16. Unknown, AS outage, and the fail-closed rule

When the RS calls the AS and encounters:

- TCP connect/read timeout.
- DNS/TLS/certificate failure.
- AS HTTP 5xx or 429.
- RS introspection credential failure.
- Malformed JSON response/wrong `active` type.
- Cache miss after positive entry TTL expires.

then **there is no reliable fresh verification result**.

```mermaid
flowchart TD
    T["Incoming Bearer token"] --> C{"Verified cache entry fresh?"}
    C -- "Có" --> P["Use only within TTL, exp, policy"]
    C -- "Không" --> A["Call trusted AS introspection"]
    A --> Q{"Verified active result?"}
    Q -- "active:true + policy valid" --> S["Store bounded positive entry"]
    Q -- "active:false" --> D["Deny invalid token"]
    Q -- "Transport / AS / protocol failure" --> U["Unknown"]
    U --> F["FAIL CLOSED: no authenticated principal"]
    P --> Z["Check request proof + scope + ACL"]
    S --> Z
```

**Do not do:** `catch (Exception) return cachedPrincipalEvenIfExpired()`, `return principalWithReadScope()`, or `anyRequest().permitAll()` during an AS outage.

### Unexpired cache during an outage

A **verified positive cache entry whose TTL has not expired** may continue to be used if security policy accepts it; however, do not auto-extend it, do not cache `active:true` from an incomplete response, and do not bypass `exp`/sender proof.

## 17. Choose TTL based on sensitivity, not just throughput

There is no single TTL value right for every Resource Server. **Hypothetical examples for discussion**, not standard recommendations:

| API group | TTL considerations | Additional mechanisms |
|---|---|---|
| Lightly personalized public catalog | A small TTL may be acceptable per threat model | Do not store unnecessary metadata |
| User read-only orders | Bounded TTL, per-request object ACL | Audience, tenant, owner |
| Payments/money transfers | Very short TTL or no cache | Step-up, risk/transaction policy |
| Admin role change/user disable | Very short TTL, active invalidation | Role revision, privileged session state |
| Machine-to-machine with narrow scope | TTL per SLA and revoke policy | Client identity and workload scope |
| Multi-million RPS data-plane | Cache necessary but requires freshness contract | Sharding, push revocation, resource capacity |

**Point to clarify with risk owners:** “TTL = 30 seconds” does not mean a revoked token will be rejected in **exactly** 30 seconds on every instance, because of AS propagation, in-flight requests, and distributed clocks. TTL is **one component** of enforcement lag.

### Per-route or per-scope policy

If `/api/payments/transfer` requires fresher state than `/api/orders`, then **a single shared 60-second positive cache** may not satisfy both.

Options:

1. Set the shared TTL according to the most sensitive route: simple, but increases AS load.
2. Partition cache/policy context by resource and risk tier; do not reuse stale cache from a looser policy.
3. For sensitive operations, require fresh introspection right at the decision point or add a separate authorization verification.

**Do not trust a `risk_tier` claim from the client to decide whether to lengthen TTL**. Risk tier must come from trusted Resource Server policy.

## 18. How does TTL affect revocation enforcement lag?

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant K as Cache
    participant AS as Authorization Server
    RS->>AS: t=00 introspect(T)
    AS-->>RS: active=true, exp=t+600s
    RS->>K: cache positive TTL 30s
    Note over AS: t=05 revoke T
    RS->>K: t=15 lookup T
    K-->>RS: verified active=true still fresh
    Note over RS: Có thể allow nếu policy chấp nhận freshness window
    RS->>K: t=31 lookup T
    K-->>RS: MISS (expired)
    RS->>AS: re-introspect(T)
    AS-->>RS: active=false
    RS-->>RS: deny
```

Suppose the AS revokes a token at `r` and the RS cached it at `t0` with TTL `P`:

```text
cache expiry time (idealized) = t0 + P
revoke time                  = r
remaining cache window       = max(0, (t0 + P) - r)
```

**This is an approximate upper-bound for a single cache entry**, excluding propagation, in-flight calls, clock drift, and request processing. When `r` is right after `t0`, the window is close to `P`.

### System-wide enforcement delay

```text
enforcement_delay ≈
  AS revocation visibility lag
  + worst remaining cache TTL across RS
  + bounded in-flight/race window
  + other authorization data freshness
```

The components **do not necessarily add sequentially**; the formula is a conservative model. A system needing revocation faster than max TTL cannot rely on **TTL cache alone**: it must have invalidation, event streams, online checks, a very short TTL, or a dedicated stateful policy design.

## 19. Revocation push/invalidation does not replace conservative TTL

The AS can emit an event:

```json
{
  "event": "access_token.revoked",
  "token_ref": "opaque-event-reference",
  "revision": 1042
}
```

This is an **illustrative schema**, not the RFC 7009 standard format. Some organizations use a back-channel/event bus for the RS to invalidate caches.

### Design requirements

- Events must be authenticated, with provenance and authorization for subscribers.
- `token_ref` is mapped to the cache fingerprint **without revealing the raw token**.
- Ordering/revision or idempotency to prevent replay and out-of-order delivery.
- If an event is lost, TTL remains the **fallback freshness bound**.
- All RS nodes and cache layers must be invalidated.
- AS replicas share the same revoke state or have measured lag.
- Prevent late-arriving events from overwriting newer entries under old policy.
- Support resynchronization when a subscriber restarts/comes back online.

**Push invalidation only improves freshness when delivery works**; it does not allow setting an infinite TTL. If the revoke SLO is 2 seconds and the event bus takes 10 seconds, a 30-second cache can still keep a revoked token until the TTL ends.

## 20. Cache key must not be the raw access token

Unsafe examples:

```java
cache.put(token, principal);               // Token có thể lộ qua heap/debugger
redis.get("opaque-token:" + token);         // Raw token xuất hiện trong key/monitoring
metrics.tag("token", token);                // Cardinality và credential leak
```

**An access token is a Bearer credential**: anyone holding it can reuse it until blocked by policy. Avoid storing plain-text tokens in keys, logs, metrics, exceptions, or APM.

### HMAC fingerprint

```text
cache_digest = HMAC-SHA-256(secret_cache_key, raw_access_token)
cache_key    = trusted_context + ":" + hex(cache_digest)
```

Why is HMAC better than plain `SHA-256(token)`?

- Has a secret key specific to the RS/cache domain, making cross-environment correlation harder if keys differ.
- Reduces precomputed guessing/linkability risk when token entropy is lower than desired.
- Prevents digests of the same token from unintentionally colliding across multiple trust domains.

**An HMAC fingerprint is not an access token**, yet it can still be **activity-linkable data**; access, lifecycle, and retention must be protected. If the key is exposed, rotate it and invalidate the cache according to plan. Do not reuse the same HMAC key for JWT signing, data encryption, or other purposes.

### Illustrative code

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class CacheTokenFingerprint {

    private final SecretKey hmacKey;

    public CacheTokenFingerprint(SecretKey hmacKey) {
        this.hmacKey = hmacKey;
    }

    public String fingerprint(String rawToken) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(hmacKey);
            return HexFormat.of().formatHex(
                mac.doFinal(rawToken.getBytes(StandardCharsets.UTF_8))
            );
        } catch (java.security.GeneralSecurityException ex) {
            throw new IllegalStateException(
                "HMAC fingerprint unavailable", ex);
        }
    }
}
```

**Java 17+** has `HexFormat`. The key must come from KMS/secret manager and have high entropy; the snippet does not define key lifecycle/rotation. Do not log exceptions containing raw tokens.

## 21. Cache key must include trust and authorization context

Token fingerprint **is not always enough**. Per RFC 7662, the AS can determine `active` in the **context of the resource server performing introspection**. A different AS or different RS credential may receive a different answer for the same token string.

### Partitioning example

```text
Key = (
  as_trust_domain,
  rs_client_identity,
  intended_audience,
  tenant_or_resource_policy_scope,
  policy_version,
  HMAC(token)
)
```

Not every deployment needs all fields; **include every factor that can alter the verification result or permissions**.

### Risk table

| Missing key factor | Risk |
|---|---|
| AS/issuer trust domain | Token collision or AS-A result used at AS-B |
| RS caller identity | AS may return `active:true` for RS-A but `active:false` for RS-B |
| Audience/resource | Token for Billing reused at Orders |
| Tenant security context | Role/membership mapping leaked across tenants |
| Policy version | Old entry holds permissions exceeding new policy |
| Token fingerprint | Principal of one token applied to another token |
| Actor/session binding when contract requires | Session or proof context misused |

**Do not take tenant/audience from an unauthenticated header** to construct the key in order to “select” a principal. The cache key must rely on **trusted configuration or verified context**. For request-context-specific introspection, design the cache to be used only after metadata/binding are thoroughly checked.

### Be careful with key changes in real time

If the RS switches policy from v1 to v2, every v1 entry must become a miss/invalidate. Do not base `policy_version` on a random timestamp causing a 0% hit ratio, nor keep the old version after policy deployment.

## 22. Local Caffeine and distributed Redis: which architecture to choose?

| Criterion | Local in-memory Caffeine | Distributed cache Redis-like |
|---|---|---|
| Latency | Very low, no extra network hop | Adds network dependency |
| Hit ratio across multiple RS replicas | Per-node separate, prone to duplicate misses | Can be shared |
| Invalidation | Broadcast to all nodes or TTL | Central invalidation relatively easier |
| Memory | RS process RAM | Cache service RAM |
| Fault isolation | Cache failure usually isolated to one node | Cache outage can affect the entire system |
| Data exposure | Heap dump, debug, crash report | Redis ACL, transport encryption, persistence |
| Time semantics | Monotonic in-process expiry | Server TTL/clock/replication semantics |
| Rate-limit/token spray | Each node needs bounded entries | Needs bounded keys/memory policies |
| Multi-region | Not shared | Sharing involves latency/consistency trade-offs |

**Without a cache, AS traffic = cache misses**. If 12 RS replicas all lack entry T, 12 concurrent introspection calls can occur. A distributed cache reduces duplicates, but does not by itself solve **new-token stampedes** or the AS returning stale state.

### Pragmatic choices

- Start with no-cache or a short local cache when security requires and capacity allows.
- Add a distributed cache once **trust partitioning, TTL contracts, revocation SLOs, and security controls** are in place.
- Do not put sensitive token metadata into a public shared cache.
- Even when Redis returns an entry, the RS must still enforce audience/scope/ACL/sender constraints.

## 23. Fixed TTL vs per-entry dynamic TTL

**Common mistake:**

```java
Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofMinutes(10))
    .build();
```

For a token with only 5 seconds remaining before `exp`, a fixed 10 minutes risks violating RFC 7662 if the cache is used beyond `exp`. One could add a runtime exp check to avoid **using** an expired entry, yet the cache still **stores the response** past `exp`, violating the “MUST NOT be cached beyond exp” constraint. Therefore TTL should be computed per entry and evicted on time.

### Per-entry expiry

```text
token A: exp in 8s  -> TTL at most ~8s minus margin
token B: exp in 1h  -> TTL at most policy maximum, e.g. 30s
token C: exp absent -> no-cache by default, or contract-specific
```

The Caffeine library provides `Expiry<K,V>` to set **per-entry duration**, and `expireAfterRead` can preserve the remaining duration to **avoid sliding TTL**.

### Dangerous sliding TTL

If every token usage refreshes the 30-second TTL:

```text
t=00 AS verifies active:true
t=20 cache read -> extends expiry to t=50
t=40 cache read -> extends expiry to t=70
...
```

The AS may have already revoked the token at `t=05` while the RS keeps extending the cache with traffic until `t=70` or longer. **Positive introspection TTL must have an upper bound from validation time**, not extended on every cache hit. If a cache library has `expireAfterAccess`, do not use it as the primary freshness rule for auth tokens.

## 24. Read path must verify expiration and policy version

Even when the cache backend auto-expires, a safe read path can check:

```text
entry = cache.get(key)
if entry absent:
    introspect again
else if now >= entry.token_exp:
    invalidate; DENY
else if now >= entry.cache_deadline:
    invalidate; re-introspect (or fail closed)
else if entry.policy_version != current:
    invalidate; re-introspect
else:
    return verified attributes, then apply request-specific policy
```

**Do not leave backend TTL as the sole layer of defense**: TTL computed by a library, negative duration/overflow, clock jumps, or stale replication can allow an entry to persist longer than intended. Defense-in-depth checks prevent granting permissions from an expired entry.

### Do not force a positive minimum TTL

```java
// NGUY HIỂM: làm token chỉ còn 1ms được cache ít nhất 5s.
long ttlMs = Math.max(5000, calculatedTtlMs);
```

Replace with zero when negative and **skip storing the entry**. The `exp` clock check still runs at request usage time.

## 25. Stampede and per-fingerprint single-flight

When entry T expires and 500 requests using T arrive simultaneously, cache misses can trigger 500 AS calls.

```mermaid
flowchart LR
    R1["Request 1"] --> K["Key HMAC(T), context"]
    R2["Request 2"] --> K
    R3["Request 3"] --> K
    K --> S{"Single-flight for verified key?"}
    S -- "Có" --> I["1 introspection in flight"]
    S -- "Không" --> N["N concurrent introspection calls"]
    I --> A["Trusted AS"]
    N --> A
```

**Single-flight**/coalescing can make multiple callers wait on the same result, but:

- Only coalesce when **token and trust/policy context are equivalent**.
- There must be an overall deadline for each waiter.
- An AS timeout must not turn into an authenticated principal.
- Single-flight keys must have a cardinality limit to prevent token spray.
- Do not hold a global synchronized lock across all tokens.
- If the AS returns `active:false`, all waiters must be rejected.
- A token revoked while an older load is still running can race with invalidation; epoch/fencing or ensuring the load does not reinsert stale data after revocation is needed.

**Atomic cache `get(key, loader)`** usually reduces stampedes **per node/key**, not across multiple replicas or unique-token floods.

## 26. Token spray: cache does not replace rate limits and capacity controls

An attacker can send millions of distinct Bearer strings to miss every cache entry:

```text
Authorization: Bearer random-token-0001
Authorization: Bearer random-token-0002
Authorization: Bearer random-token-0003
...
```

With unique random tokens, single-flight **does not help**. If the cache is unbounded per token, you also risk memory exhaustion.

### Minimum requirements

- Limit token length and reasonable input format before HMAC/calling the AS.
- Rate limiting by client/network/API policy, not just by token HMAC.
- `maximumSize`/memory budget for the cache; do not create unbounded keys.
- Concurrent call cap/bulkhead to the AS, bounded queue.
- Timeout/retry budget for introspection.
- Do not negative-cache every random token for hours.
- Measure hit/miss, unique-key rate, and eviction rate.
- Do not log raw invalid tokens or full HMAC fingerprints to debug token spray.

**Positive caching for verified active tokens** is less prone to key flooding than negative caching, yet still requires quotas and bounded capacity.

## 27. Spring Security example: Caffeine wrapper with `exp`-bounded TTL

Goal: cache **only principals verified by the delegate**, tie TTL to `exp`, **no sliding TTL**, enforce maximum size, and never use the raw token as the key. This example uses **Java 17+** and the **Caffeine** library provided via application dependencies.

### Dependencies

```xml
<!-- Chọn version thông qua BOM hoặc dependency management của dự án. -->
<dependency>
  <groupId>com.github.ben-manes.caffeine</groupId>
  <artifactId>caffeine</artifactId>
</dependency>
```

This is a **bounded sample implementation**: it only allows tokens with `exp` of type `Instant`/`Long`/`Integer` per contract, and has a fixed trusted namespace in the bean. Audience/issuer fields must be validated **in the delegate chain before caching**; request-specific sender proof and ACL must be re-checked **after a cache hit**.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class BoundedTtlOpaqueIntrospector
        implements OpaqueTokenIntrospector {

    private record Key(String policyNamespace, String tokenHmac) {}

    private record Entry(
        OAuth2AuthenticatedPrincipal principal,
        Instant tokenExpiresAt,
        Instant cacheDeadline,
        long ttlNanos
    ) {}

    private final OpaqueTokenIntrospector validatedDelegate;
    private final CacheTokenFingerprint fingerprint;
    private final Clock clock;
    private final String trustedPolicyNamespace;
    private final Duration maxPositiveTtl;
    private final Duration safetyMargin;
    private final Cache<Key, Entry> cache;

    public BoundedTtlOpaqueIntrospector(
        OpaqueTokenIntrospector validatedDelegate,
        CacheTokenFingerprint fingerprint,
        Clock clock,
        String trustedPolicyNamespace,
        Duration maxPositiveTtl,
        Duration safetyMargin
    ) {
        this.validatedDelegate = Objects.requireNonNull(validatedDelegate);
        this.fingerprint = Objects.requireNonNull(fingerprint);
        this.clock = Objects.requireNonNull(clock);
        this.trustedPolicyNamespace =
            Objects.requireNonNull(trustedPolicyNamespace);

        if (trustedPolicyNamespace.isBlank()
                || maxPositiveTtl.isNegative()
                || maxPositiveTtl.compareTo(Duration.ofHours(1)) > 0
                || safetyMargin.isNegative()) {
            throw new IllegalArgumentException("Invalid cache policy");
        }

        this.maxPositiveTtl = maxPositiveTtl;
        this.safetyMargin = safetyMargin;

        this.cache = Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfter(new Expiry<Key, Entry>() {
                @Override
                public long expireAfterCreate(
                    Key key, Entry value, long currentTime
                ) {
                    return value.ttlNanos();
                }

                @Override
                public long expireAfterUpdate(
                    Key key, Entry value,
                    long currentTime, long currentDuration
                ) {
                    return value.ttlNanos();
                }

                @Override
                public long expireAfterRead(
                    Key key, Entry value,
                    long currentTime, long currentDuration
                ) {
                    // No sliding TTL on repeated reads.
                    return currentDuration;
                }
            })
            .build();
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Missing Bearer token");
        }

        Key key = new Key(
            trustedPolicyNamespace,
            fingerprint.fingerprint(token)
        );

        // Atomic per-key loading helps on-node stampede.
        // Delegate exception is propagated; no positive cache on failure.
        Entry entry = cache.get(key, ignored -> loadValidated(token));

        Instant now = clock.instant();
        if (!now.isBefore(entry.tokenExpiresAt())) {
            cache.invalidate(key);
            throw new BadOpaqueTokenException("Expired Bearer token");
        }

        // Additional wall-clock deadline check, besides Caffeine Ticker.
        // ttl=0 means load is allowed for the current request, not retained.
        if (entry.ttlNanos() > 0L
                && !now.isBefore(entry.cacheDeadline())) {
            cache.invalidate(key);
            return loadValidated(token).principal(); // no stale reuse
        }

        return entry.principal();
    }

    private Entry loadValidated(String token) {
        // Must validate active + trusted AS + resource policy in delegate.
        OAuth2AuthenticatedPrincipal principal =
            validatedDelegate.introspect(token);

        Instant now = clock.instant(); // AFTER remote validation
        Instant exp = requiredExpiration(principal);

        if (!now.isBefore(exp)) {
            throw new BadOpaqueTokenException("Expired Bearer token");
        }

        Instant conservativeExpiry = exp.minus(safetyMargin);
        Duration remaining = Duration.between(now, conservativeExpiry);
        Duration ttl = remaining.isNegative()
            ? Duration.ZERO
            : remaining.compareTo(maxPositiveTtl) < 0
                ? remaining
                : maxPositiveTtl;

        return new Entry(
            principal,
            exp,
            now.plus(ttl),
            ttl.toNanos()
        );
    }

    private static Instant requiredExpiration(
        OAuth2AuthenticatedPrincipal principal
    ) {
        Object raw = principal.getAttribute("exp");

        if (raw instanceof Instant instant) {
            return instant;
        }
        if (raw instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (raw instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }

        throw new BadOpaqueTokenException(
            "Required exp metadata missing or wrong type"
        );
    }
}
```

### Reading this example properly

- `validatedDelegate` must be an introspector that actually calls the AS and checks **active, issuer, audience, and required metadata**; **do not** pass a delegate that returns an arbitrary principal.
- Caffeine's `Cache.get(key, mappingFunction)` performs an atomic load per key within one instance, helping reduce local stampedes. It **does not** reduce unique-key token spray or stampedes across multiple RS replicas.
- `expireAfterCreate` uses the duration from metadata verified **after** the network call.
- `expireAfterRead` returns `currentDuration` so it **does not extend TTL on reads**.
- `TTL=0` creates an unretained entry, yet the **current request** can still use the principal if `now < exp`. If policy requires rejecting within some margin before expiration, another explicit validator is needed.
- `tokenExpiresAt` and `cacheDeadline` are re-checked on the path returning the principal.
- There is no catch-all returning a principal when the AS fails; delegate errors **propagate** and fail closed.

### Limitations still to complete

1. This code **requires `exp`**. If the AS profile omits it, you must explicitly decide reject/no-cache, not copy the sample and remove the check.
2. `maxPositiveTtl` is capped at 1 hour in the example to avoid `toNanos()` overflow; **1 hour is not a recommended TTL**. Production typically uses a much shorter policy.
3. Does not support distributed invalidation, AS event ordering/fencing, or cross-node caching.
4. Does not verify mTLS/DPoP sender proof per HTTP request.
5. Does not replace domain ACL, tenant membership, or policy changed between requests.
6. Does not apply retries, HTTP timeouts, overall deadlines, or circuit breaker/bulkhead.
7. `Instant#minus` can overflow with abnormal timestamps; production validators need upper/lower bounds for `exp`, sane token lifetimes, and exception mapping.
8. Use only a dedicated HMAC key and **controlled** namespace; do not let users choose the AS/policy namespace.
9. Caffeine holds metadata in RAM: set `maximumSize`, monitor memory/evictions, avoid unnecessary credentials/PII.
10. Production must have tests simulating time, token revocation, concurrent loads, and bean wiring.

**Do not treat the illustrative code snippet as a QA-ed security product**. It provides a structure for review; it needs completion, compilation, and testing against the project's API version.

## 28. Wiring the wrapper into Spring Security: one right bean, no circular dependencies

Spring Boot may provide a default `OpaqueTokenIntrospector` when no custom bean exists. When you create a wrapper, **do not inject the wrapper into its own factory**, and do not assume `@Primary` beats an explicit `.introspector(explicitBean)` in the DSL.

### Explicitly named bean graph

```java
@Configuration(proxyBeanMethods = false)
public class CachedIntrospectionConfiguration {

    @Bean("remoteIntrospector")
    OpaqueTokenIntrospector remote(
        IntrospectionSettings settings
    ) {
        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri(settings.uri().toString())
            .clientId(settings.clientId())
            .clientSecret(settings.clientSecret())
            .build();
    }

    @Bean("cachedIntrospector")
    OpaqueTokenIntrospector cached(
        @Qualifier("remoteIntrospector")
        OpaqueTokenIntrospector remote,
        CacheTokenFingerprint fingerprint,
        Clock clock,
        IntrospectionSettings settings
    ) {
        // remote phải được bọc thêm validator issuer/audience trước đây
        // hoặc validator được tích hợp vào delegate chain tương ứng.
        OpaqueTokenIntrospector validatedDelegate =
            resourceBoundValidator(remote, settings);

        return new BoundedTtlOpaqueIntrospector(
            validatedDelegate,
            fingerprint,
            clock,
            settings.trustedPolicyNamespace(),
            settings.maxPositiveTtl(),
            settings.safetyMargin()
        );
    }

    @Bean
    SecurityFilterChain api(
        HttpSecurity http,
        @Qualifier("cachedIntrospector")
        OpaqueTokenIntrospector introspector
    ) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(introspector)
                )
            )
            .build();
    }
}
```

`IntrospectionSettings` and `resourceBoundValidator(...)` are **application-specific placeholders**, and must be implemented with config validation, HTTPS/trust, required AS metadata, and tests. Imports are omitted to focus on bean wiring; do not treat this as a standalone compilable class.

### Suggested configuration properties

```yaml
security:
  opaque-introspection:
    uri: https://auth.example.com/oauth2/introspect
    client-id: orders-rs
    client-secret: ${RS_INTROSPECTION_SECRET}
    trusted-policy-namespace: "as-main:orders-rs:orders-api:policy-v3"
    max-positive-ttl: 20s
    safety-margin: 2s
    max-cache-entries: 50000
```

Production needs `@ConfigurationProperties` binding typed `Duration`, validating positive values, HTTPS URIs, and secrets. **The `client-secret` parameter is only an environment placeholder**; do not store literal secrets.

**Two introspectors of the same type** in the bean graph must be selected with explicit `@Qualifier`/DSL. An integration test sending a raw Bearer token through the filter verifies **the cached bean is actually used**, not merely present in the `ApplicationContext`.

## 29. Multi-tenant/multi-AS: can they share a cache?

For example, a Resource Server serving tenants A/B with different Authorization Servers:

```text
tenant-a -> AS-A, issuer A, scope orders:read
tenant-b -> AS-B, issuer B, scope orders:read
```

An opaque token **does not declare a trusted issuer itself**. Do not:

1. Read `iss` from an unverified opaque string to select a cache.
2. Try the token sequentially against every AS until one AS returns `active:true`.
3. Cache by token HMAC without partitioning AS/tenant/resource.
4. Accept `X-Tenant=tenant-b` and then reuse tenant A's authentication.
5. Use scope `orders:read` from AS-A as permission for tenant B.

### Safe strategy

- Determine the trust domain from **verified** route/host/client registration/gateway context, not arbitrary headers.
- Have dedicated introspector/AS credentials per trust domain.
- Cache namespace includes **AS ID, RS identity, audience, tenant policy version**, if the result depends on them.
- Check `aud`, issuer/trust anchor, and tenant at verification time.
- If sharing a distributed cache, enforce ACL/keys/expiration per tenant.
- When changing AS, invalidate the old cache namespace; do not treat AS-A's cache as “proof” for AS-B.
- Have integration tests for identical token strings or simulated HMAC collisions via a test adapter.

**Do not optimize hit ratio by merging trust domains**; that is how credential confusion is created.

## 30. Redis TTL: “can be stored” differs from “allowed to be used”

For a distributed cache, typically:

```text
HMAC token fingerprint -> key
validated metadata      -> value
TTL seconds/milliseconds -> backend expiry
```

### Writing TTL as a bounded duration

```text
after trusted AS response:
  now = trusted RS clock
  exp = trusted response exp
  ttl = min(policy_max, exp-now-safety)
  if ttl <= 0: do not write
  else SET key value PX ttlMillis
```

**This is Redis pseudocode**, not commands to run manually. TTL conversion must avoid rounding **up**: if 501 ms remain, do not store 1 second due to rounding. Do not use `SET key value EX 1` via ceiling when only 300 ms remain on the token.

### Rules on cache hit

Even if Redis returns a value:
- Check `tokenExpiresAt` and `cacheDeadline` from the entry against the RS clock.
- Verify AS/RS/policy namespace and value integrity.
- Do not trust a cache record that a less-privileged tenant/service could write.
- Do not accept `exp`/authority from caller-controlled values.
- Do not use `PEXPIRE` on every read to create a sliding TTL.
- If entry metadata is encrypted, verify integrity/AEAD and manage keys.
- When Redis is unavailable, the RS may use a valid verified local cache if policy permits; **do not fabricate a principal**.

### Replication, eviction, and consistency

A Redis replica may lag or fail over; an entry invalidated on the primary might still exist on a replica depending on topology. If revocation requires strong enforcement, **revocation tombstones/revision/fencing** must be designed, or distributed caching avoided for especially sensitive decisions.

**TTL does not solve all consistency**. An early-evicted entry only causes extra AS traffic, whereas an entry stored too long or “resurrected” after invalidation can grant wrong permissions.

## 31. Cache invalidation race and stale write resurrection

A race condition to test:

```text
t=00  Request A gọi AS cho T; AS thấy active=true
t=05  AS revoke T
t=06  Event revocation tới RS; RS invalidate key T
t=10  Response cũ của A đến RS; A cache active=true
t=12  Request B cache hit từ entry A => nguy cơ sử dụng token revoked
```

**`cache.invalidate(key)` alone is insufficient** if an older in-flight request can reinsert a positive entry after invalidation.

### Countermeasures

1. Each token/context has an **epoch/revision or generation** updated by invalidation.
2. Before calling the AS, record generation `g0`.
3. After receiving `active:true`, only store if generation still equals `g0`.
4. If the AS provides a token-state/revocation revision, enforce not accepting an older state.
5. A revocation tombstone must live long enough to block in-flight stale writes, and must not have a TTL shorter than the race window.
6. If ordering guarantees do not exist, choose a very short TTL or re-verify when in doubt.
7. Test A/B requests + revoke event on a deterministic schedule, without relying on random sleeps.

### Multi-node note

A local epoch only prevents races within a single node. Distributed caches require atomic compare-and-set or controlled scripts, along with appropriate event ordering/replication semantics. **Do not extend an “instant revocation” guarantee just because the code has an invalidation callback**.

## 32. Scope, role, and tenant metadata change independently of `exp`

A token may have 30 minutes left before `exp` while the `admin` role was just revoked in the business directory. The AS might:

- Return `active:false` after the change, if token policy allows.
- Continue returning `active:true` while reducing scope or role extensions.
- Only update role/membership in another service unknown to introspection.

**Therefore `cache_expiresAt < token_exp` is necessary but not sufficient.**

### Two layers of freshness

| Decision | Update source | Freshness strategy |
|---|---|---|
| Token active/expired/revoked | AS token store | Introspection TTL / revocation event |
| Token scope (if mutable) | AS policy | TTL / version + introspection |
| User role/tenant membership | IAM/domain directory | Independent ACL cache + revision/TTL |
| Object owner/ACL | Domain database | Query-time check / domain cache policy |
| mTLS/DPoP proof | Current request | Verify per request, do not cache proof globally |
| Risk/transaction approval | Transaction service | Fresh decision per risk tier |

**Do not unconditionally map every extension claim `role=admin` to `ROLE_ADMIN`**, and do not let a revoked role linger because of introspection caching.

## 33. Caching with sender-constrained access tokens

OAuth 2.0 can use **mTLS certificate-bound tokens** (RFC 8705) or **DPoP** (RFC 9449). AS introspection can return `cnf`:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1924992000,
  "cnf": {
    "x5t#S256": "<certificate-thumbprint>"
  }
}
```

A cache hit only says **token T was previously verified by the AS**; it does not prove the current HTTP request came from the legitimate sender.

### Every request still requires

- mTLS: verify the real TLS client certificate, comparing its thumbprint with token `cnf.x5t#S256`.
- DPoP: verify the proof signature, `htu`/`htm`, `iat`, `jti`, nonce when required, and `cnf.jkt`.
- Do not trust `X-Client-Cert`/`X-DPoP` self-asserted by an Internet client unless the gateway has verified/stripped headers.
- Do not cache a “sender check OK” result across all HTTP requests from the token HMAC alone.
- If the AS response changes `cnf` or binding policy, TTL/invalidation must reflect it.

**`OpaqueTokenIntrospector#introspect(String)` does not directly receive full request certificate/DPoP context**, so proof verification must live in the appropriate filter/gateway/authorization integration.

## 34. Caching and long-running requests/streams

A `GET /api/export` request might start at 10:00 with a valid token, while the job runs until 12:00; the token expires at 10:10.

Questions:

- Is checking the token before **enqueueing the job** sufficient?
- Who owns the job after the token expires/is revoked?
- Is re-authorization needed before releasing the file/export?
- Do downstream workers have their own workload identity/authorization contract?
- For long-lived WebSocket/SSE streams, is reauth/token expiry specified?

**Do not use a cache hit at start time as an indefinite license**. A job can have its own authorization grant, audit/provenance, and lifecycle. If domain policy intends for the job to complete even if the access token expires after enqueueing, that must be an **explicitly documented decision**, not a side effect of cache TTL.

## 35. Observability: must measure freshness, not just cache hit ratio

`hitRatio=99%` is a good performance metric, yet does not say whether the cache is **accepting revoked tokens** or metadata past `exp`. Monitor both cache activity and security boundaries.

| Suggested metric | Purpose |
|---|---|
| `introspection_cache_hit_total` | Count of verified cache hits |
| `introspection_cache_miss_total` | Miss due to absence/expiration/policy change |
| `introspection_cache_eviction_total` | Pressure from maximum size/memory |
| `introspection_cache_entry_ttl_seconds` | Distribution of granted TTL on insert |
| `introspection_cache_entry_age_seconds` | How old metadata is upon hit |
| `introspection_cache_expired_rejected_total` | Count of expired entries blocked |
| `introspection_as_requests_total` | Actual AS calls, categorized by trust domain |
| `introspection_as_latency_seconds` | Latency p50/p95/p99 |
| `introspection_as_errors_total` | Timeout/DNS/TLS/5xx/protocol errors |
| `introspection_singleflight_waiters` | Coalescing level per key |
| `introspection_unique_token_rate` | Token spray indicator |
| `introspection_revocation_enforcement_lag_seconds` | Revoke → RS deny |
| `cache_invalidation_lag_seconds` | Event → all RS nodes receive and remove entry |
| `authz_domain_denied_total` | Scope passed but domain ACL denied |

These are **suggested metric names**, not built-in features available entirely out of the box in Spring Security. Tag metrics by **AS logical ID, resource, policy version, region, outcome**; do not attach raw tokens, full HMAC fingerprints, `sub`, emails, or full URLs as labels.

### Minimal audit event

```json
{
  "event": "oauth.introspection.cache",
  "resource_server": "orders-api",
  "as_id": "auth-main",
  "outcome": "verified_hit",
  "policy_version": "v3",
  "entry_age_ms": 1200,
  "remaining_ttl_ms": 8800,
  "request_id": "req-a531"
}
```

**Critical alert:** Cache hits after token `exp` or cache deadline must be 0; positive TTL exceeding policy, invalidation lag, or revocation enforcement delay exceeding SLO is a potential security incident, even when API 5xx is 0.

## 36. Testing TTL with fake Clock and fake Ticker

**Do not test TTL with `Thread.sleep(30_000)`**: it is both slow and flaky. An effective cache needs two kinds of time:

- **Wall clock** `Clock`: compare `exp`, compute TTL after introspection, check absolute deadline.
- **Monotonic ticker** `Caffeine Ticker`: count expiration duration inside the cache.

### Test scenario

```text
Given:
  fake wall clock = 2027-01-01T10:00:00Z
  fake ticker = 0 ns
  AS returns active:true, exp at 10:00:20Z
  maxPositiveTtl = 30s
  safetyMargin = 2s

First introspect T:
  computed TTL = 18s, AS calls = 1

Advance Clock and Ticker by 17s:
  introspect T -> cache hit
  AS calls = 1

Advance both by 1s:
  introspect T -> cache miss; AS called again

At exact token exp (10:00:20Z):
  reject even if cache backend has stale metadata
```

Depending on library version, use a `FakeTicker`/`Ticker` test implementation or a controllable ticker. **The API name `FakeTicker` is not always present in production artifacts**; you can use Caffeine's test fixture or create your own `Ticker`.

### Boundary

| Clock when RS receives token | exp | Result |
|---|---|---|
| `now < exp−margin` | Future | Bounded positive cache |
| `now == exp−margin` | Very near future | TTL=0 |
| `now < exp` but within margin | Near future | Do not cache; request follows validation policy |
| `now == exp` | Equal | Reject |
| `now > exp` | Past | Reject |
| `exp` wrong type | Unknown | Reject/no-cache per profile |
| `exp` missing | Unknown lifetime | Reject/no-cache per contract |
| Wall clock jumps backward | Unstable | Detect skew; do not extend TTL per faulty clock |

**Do not advance only the fake Clock and conclude Caffeine expired:** backend expiration relies on the ticker. Conversely, a cache entry still present when the Clock passes exp must be rejected by the runtime check.

## 37. Integration tests with raw Bearer and AS stub

A `MockMvc` test using `opaqueToken()` creates a fake principal to test authorization; **it does not invoke introspection**. To test TTL caching properly:

1. Send a **real** `Authorization: Bearer opaque-test-T` **through the Spring filter chain**.
2. Use `OpaqueTokenIntrospector` or an AS HTTP stub with explicit `active:true`, `aud`, `scope`, `exp`.
3. Wire the real custom cache wrapper and fake clock/ticker.
4. Assert AS call count; cache hits must reduce remote calls.
5. Assert issuer/audience/tenant/ACL, not just 200.
6. After TTL, AS stub switches to `active:false` → request denied.
7. Test AS outage with an unexpired cache hit and an expired cache miss, without failing open.
8. Test invalidation races and cross-node cache if applicable.

### Scenario A — Hit then expire

```text
t=0:
  GET /api/orders/42 with Bearer T
  AS returns active:true; exp in 600s
  store positive cache for 20s
  AS calls = 1

t=5:
  same request, same trust context
  cache HIT -> AS calls still 1
  domain ACL still runs

t=21:
  cache expired
  AS returns active:false
  request denied, no handler side effect
  AS calls = 2
```

### Scenario B — AS outage

```text
t=0:  AS active:true, verified cache until t=20
t=10: AS unavailable; if cache policy permits, entry is usable
t=21: cache expired; no verified fresh response
       => FAIL CLOSED, no authenticated principal
```

**Do not replace 401/503 with 200 to “increase availability”**. The exact HTTP status on AS timeout depends on the entry point/handler, yet without a valid principal the domain handler does not run.

### Scenario C — Revocation SLO

```text
t=0:  cache T positive for 20s
t=2:  AS revokes T
t=5:  RS may still accept cached T if policy permits 20s window
t=21: RS MUST not reuse the old cache entry
       AS active:false -> deny
```

If the security requirement is revocation within 2 seconds, **a 20-second TTL is unsuitable** unless there is a strong invalidation mechanism that actually meets the SLO.

## 38. 80-test-case matrix for TTL introspection cache

This is a **test plan** to implement at the appropriate unit/HTTP integration/fault-injection layer. HTTP status codes depend on the application contract; the invariants are not granting unauthorized access, not leaking tokens, and not using entries past their deadline.

| # | Scenario | Expected |
|---:|---|---|
| 1 | Active token, 600s left on exp, max TTL 30s | TTL ≤30s |
| 2 | 10s left on exp, max TTL 30s, margin 2s | TTL ≤8s |
| 3 | 2s left on exp, margin 2s | TTL=0, do not cache |
| 4 | 1ms left on exp, margin 2s | TTL=0; current request per policy |
| 5 | `now == exp` | Reject |
| 6 | `now > exp` | Reject |
| 7 | `exp` NumericDate epoch seconds | Parsed correctly |
| 8 | `exp` interpreted as milliseconds | Test detects |
| 9 | `exp` is normalized `Instant` | Parsed correctly |
| 10 | `exp` is schema-invalid string | Reject |
| 11 | `exp` fractional number | Reject per strict contract |
| 12 | Missing `exp`, strict AS profile | Reject |
| 13 | Missing `exp`, no-cache AS profile | Do not store |
| 14 | Extremely far `exp` overflowing `toNanos` | Bounded TTL/validation |
| 15 | Expires during slow AS response | Do not authenticate when response returns |
| 16 | TTL computed before network call | Test fails; must compute after validation |
| 17 | Expired AS response | Do not insert |
| 18 | Clock advances, ticker stays still | Wall-clock guard blocks |
| 19 | Ticker advances, Clock stays still | Caffeine eviction works properly |
| 20 | RS clock 5s behind AS | Safety/skew policy |
| 21 | RS clock jumps backward | Do not extend TTL indefinitely |
| 22 | Safety margin makes TTL negative | Clamp to 0 |
| 23 | TTL=0 while `now < exp` | Request may be valid, but do not cache |
| 24 | Fixed 10m TTL when token expires in 5s | Security test fails |
| 25 | Sliding `expireAfterAccess` extends TTL | Security test fails |
| 26 | `expireAfterRead` returns currentDuration | Does not extend TTL |
| 27 | AS `active:false` | No positive cache |
| 28 | AS `active:"true"` wrong type | Reject |
| 29 | AS HTTP 500 | Unknown, fail closed |
| 30 | AS timeout | Do not cache fake positive auth |
| 31 | AS HTTP 401 due to RS credential | Do not infer token expired |
| 32 | AS malformed JSON | Do not cache |
| 33 | Missing Bearer | Do not introspect, no null key |
| 34 | Malformed Bearer | Do not create principal |
| 35 | Token scope Orders read | Correct authority |
| 36 | Missing scope on GET Orders | Authorization deny |
| 37 | Token has right scope but Billing audience | Deny |
| 38 | Untrusted issuer | Deny |
| 39 | Wrong tenant | Domain policy deny |
| 40 | Order from another tenant | No data leak despite cache hit |
| 41 | Raw Bearer token as Redis key | Security test fails |
| 42 | HMAC fingerprint + trusted namespace | Does not leak token |
| 43 | Rotate HMAC key | Old entries not misused |
| 44 | Same token AS-A vs AS-B | Separated namespaces |
| 45 | Same token/AS, different RS client | Do not reuse wrong context |
| 46 | Different Orders/Billing audiences | Do not cross-use |
| 47 | Policy version v3→v4 | v3 entry invalid/miss |
| 48 | Client sends arbitrary `X-Tenant` | Does not select another permission cache |
| 49 | Client sends arbitrary `X-Issuer` | Does not select another AS |
| 50 | 100 requests with same token on one node | Bounded single-flight |
| 51 | 100 requests across 10 nodes | Measure cross-node duplicate misses |
| 52 | AS active:false during coalesced load | All callers denied |
| 53 | AS timeout during coalesced load | No caller gets fake principal |
| 54 | 1 million random tokens | Rate limit, bounded capacity |
| 55 | 1h negative cache for all junk tokens | DoS/policy test fails |
| 56 | AS replication lag causes temporary `active:false` | Negative TTL does not lock out long |
| 57 | Unknown error cached as `active:false` | Classification fails |
| 58 | Stale positive when AS is down | Do not auto-extend |
| 59 | Verified entry within TTL when AS is down | Use per policy |
| 60 | Revoke within TTL | Measure enforcement lag |
| 61 | Invalidation arrives before delayed active response | No stale reinsert |
| 62 | Lost invalidation event | TTL still bounds |
| 63 | Events arrive out of order | Revision/fencing |
| 64 | Redis replica retains invalidated entry | Do not claim immediate revoke |
| 65 | Redis returns cache entry past deadline | RS rejects |
| 66 | Redis PX TTL rounded up | Test detects exceeding `exp` |
| 67 | Redis PEXPIRE on every read | No sliding TTL |
| 68 | Redis outage | No fake authentication |
| 69 | Early cache memory eviction | Only increases AS misses |
| 70 | RS restart, local cache empty | Normal AS validation |
| 71 | mTLS-bound token, different cert | Deny despite cache hit |
| 72 | Wrong/missing DPoP proof | Deny despite cache hit |
| 73 | Serialize entire principal in `/me` | Privacy test fails |
| 74 | Logs record raw token/full fingerprint | Redaction test fails |
| 75 | Metrics tagged by access token | Security/cardinality fails |
| 76 | Job longer than access token lifetime | Reauthorization policy |
| 77 | `MockMvc.opaqueToken()` passes while introspector broken | Raw Bearer test detects |
| 78 | DSL chain uses different introspector than cached bean | Wiring test fails |
| 79 | Framework/cache upgrade changes expiry behavior | Fake clock/ticker regression |
| 80 | Production enables `allowAllIntrospector` | Startup/security test fails |

### Acceptance criteria

```text
For every protected HTTP request:
  no principal from unknown/malformed/inactive credential
  no positive cache usage at/after exp or cache_deadline
  issuer/audience/scope/tenant requirements preserved
  sender proof checked for each bound-token request
  domain ACL/ownership still enforced
  errors/AS outage do not fail-open
  raw tokens and RS credentials absent from logs and responses
```

Cache tests must assert **AS call count, TTL duration, decision, and business side effects**, not just a single HTTP 200/401. For rapidly changing permissions, revocation/authorization freshness must be measured on **every RS replica**.

## 39. Case study: 5-minute cache TTL delays token revocation

### Context

A Resource Server uses opaque tokens to read order information. The AS supports RFC 7662 and allows immediate token revocation via an admin console. The RS has a fixed configuration:

```text
Positive cache TTL: 300 seconds
Access token lifetime: 900 seconds
Max acceptable revocation enforcement delay: 15 seconds
Instances: 10 RS replicas
```

**All numbers are illustrative and hypothetical.**

### Timeline

```text
10:00:00  RS-1 introspects T: active=true; exp=10:15:00
10:00:00  RS-1 caches T with TTL 300s
10:00:05  Security admin revokes T
10:01:00  Client reuses T, RS-1 cache HIT; request may still succeed
10:03:00  Client reuses T, RS-1 cache HIT; request may still succeed
10:05:00  Cache expires
10:05:01  RS-1 introspects T, AS returns active=false
```

**Calculation:**

```text
Configured positive TTL:          300s
Revocation at +5s
Potential stale window:           300 - 5 = 295s
Required revoke enforcement SLO:  15s

RESULT: design VIOLATES revoke SLO even if token exp is 15 minutes.
```

### Why couldn't `exp` save it?

The token still had 15 minutes before expiration, and the 5-minute cache TTL **did not exceed `exp`**. Under the RFC 7662 boundary, that might not violate the `exp` constraint; **yet it still violates the business requirement of revocation within 15 seconds**. The standard permitting caching does not mean every cache duration satisfies the threat model.

### Grounded fixes

1. Choose positive TTL **≤ a fraction of 15s**, subtracting budget for AS propagation and in-flight races; e.g., only consider 5s **after measuring**.
2. If AS capacity cannot handle a low TTL, design authenticated push invalidation with revision/tombstones, **do not** raise TTL by default.
3. Classify sensitive routes to use a shorter/no-cache policy.
4. Verify multiple replicas simultaneously, not just RS-1.
5. Record scope/audience/tenant context and event-state revision.
6. Test AS state replication: if a revoke event is visible on the primary while another replica still shows active, a short TTL alone is still insufficient.
7. Alert on `revocation_enforcement_delay` exceeding SLO, not just AS p99 latency.
8. Do not let `refreshAfterWrite` or stale-while-error extend permissions after revocation.

**Conclusion:** `TTL ≤ exp` is a **mandatory minimum bound**, not the entire definition of “safe”.

## 40. Case study: optimizing AS load with a 20-second TTL while staying fail closed

An API system receives **12,000 requests/second**. On average 15% of requests belong to tokens without a verified cache entry or with an expired TTL.

```text
API incoming RPS:                 12,000
Cache misses:                     15%
Estimated AS introspection RPS:   1,800
AS baseline capacity:             2,500 RPS
Positive cache TTL cap:           20s
```

This is a **capacity illustration**, not an exact forecast; workload/key reuse, parallel requests, retries, local vs distributed caches, and AS service time make reality vary.

### New problem: AS outage

The AS is unavailable for 45 seconds. Some cache entries still have 20 seconds of TTL, then expire.

The **mistake** is adding:

```text
if AS unavailable:
    extend cached active result by 5 minutes
```

This grants access based on stale metadata many times longer than policy, especially if a token is revoked during the outage.

### Better design

- Cache hit within TTL: can be used per policy.
- Cache miss or expired entry: **fail closed**, do not create a principal.
- Circuit breaker and bounded timeouts reduce AS load during outages.
- Bulkhead/rate limit prevents token spray from breaking AS recovery.
- Distinguish `dependency_unavailable` from `active:false` in metrics/client error mapping.
- When the AS recovers, reopen requests with limited half-open concurrency instead of flooding backlog retries.
- Cache TTL must rely on `exp` and trusted policy; do not use a fixed maxPositiveTtl if only a few seconds remain on the token.
- Revalidate domain ACL on every request.
- Size AS capacity/HA for the target miss rate during outage/recovery.

### Comparison table

| Decision | Availability | Security correctness |
|---|---|---|
| Verified cache within TTL | Reduces AS load | Accepts bounded revocation lag |
| Use stale cache past TTL when AS is down | Increases 200 responses | May fail-open and exceed SLO |
| Fail closed on cache miss | May return more 5xx/401 | Does not grant access without proof |
| Reduce TTL to 0 | Increases AS load | Higher freshness, AS needs sufficient capacity |
| Cache + secure invalidation event | Better balance possible | Depends on event delivery/revision correctness |
| Offline JWT instead of opaque | Fewer per-request AS calls | Different revocation/claims freshness trade-offs |

**There is no free lunch**: increasing cache TTL for availability must be approved as a threat-model change, not unreviewed config tuning.

## 41. Implementation checklist for introspection TTL cache

### Authentication and AS contract

- [ ] Identify the RFC 7662 endpoint and ensure RS→AS client authentication is protected by TLS.
- [ ] Do not self-parse opaque tokens for claims to skip introspection.
- [ ] Only positive-cache when the AS verified `active:true` and resource policy passes.
- [ ] Validate required issuer/trust anchor, audience, exp, scope, and tenant before storing.
- [ ] Distinguish active, inactive, missing, malformed tokens, and AS unknown/network errors.
- [ ] Parse `exp` accurately as NumericDate seconds or a validated normalized schema.
- [ ] `now >= exp` rejects the token; do not allow caching past `exp`.
- [ ] Missing `exp` has an explicit strict/no-cache contract; do not infer an infinite lifetime.
- [ ] Check `nbf`/`iat` per AS profile if relevant.
- [ ] Do not call AS introspection when the Bearer token is absent.

### TTL and time

- [ ] Max positive TTL has a policy owner, not a random default.
- [ ] Compute TTL **after** AS validation completes, not before the network call.
- [ ] TTL ≤ remaining `exp` minus safety margin.
- [ ] TTL also obeys freshness/authorization/revocation constraints.
- [ ] Negative TTL is clamped to 0; do not force a minimum positive TTL.
- [ ] Fake clock tests exist for exact `exp` and near expiration.
- [ ] Monotonic ticker tests exist for cache expiration.
- [ ] Do not use sliding `expireAfterAccess`/`refreshAfterWrite` to extend stale results indefinitely.
- [ ] Runtime check `cacheDeadline`/`tokenExpiresAt` and policy version on cache hit.
- [ ] Drift monitoring and clock synchronization exist; handle clock skew exceeding thresholds.

### Cache key and storage

- [ ] Do not use the raw Bearer token as a Redis/cache key/metric label.
- [ ] HMAC fingerprint uses a dedicated key with lifecycle/rotation.
- [ ] Namespace includes necessary AS trust domain, RS/audience/policy context.
- [ ] Do not take critical context from unauthenticated headers/client input.
- [ ] Entries keep only verified and necessary metadata, minimizing PII.
- [ ] Local/distributed caches have size/memory/TTL bounds.
- [ ] Redis uses ACL, TLS, and integrity/encryption per threat model.
- [ ] No global cache holding `SecurityContext`/Authentication of past requests.
- [ ] Do not serialize the entire principal out to a `/me` endpoint.
- [ ] Have an invalidation plan when AS secrets/keys, policies, or metadata contracts change.

### Revocation and authorization

- [ ] Have an SLO for **revocation enforcement lag**, tested across multiple RS replicas.
- [ ] Push invalidation has authenticated provenance and revision/tombstone.
- [ ] Tests verify stale in-flight responses after a revoke event do not reinsert.
- [ ] Scope/role/tenant changes have their own freshness/invalidation policy.
- [ ] Domain ACL/ownership is checked on the current request.
- [ ] mTLS/DPoP sender proof is verified for the current request even on a cache hit.
- [ ] Background jobs/streaming have a clear reauthorization policy.
- [ ] Do not treat an AS outage as `active:false`/expired without proof.
- [ ] Do not fabricate a principal/`SCOPE_...` from catch-all exceptions.
- [ ] Do not auto-extend stale cache due to an outage.

### Load and operations

- [ ] Single-flight limits cache stampedes per token/context on a node.
- [ ] Cross-node duplicate miss rate is measured/bounded.
- [ ] Token spray is mitigated with rate limits, bounded queues, and capacity.
- [ ] HTTP client has connect/read/overall timeouts and bounded circuit breaker/bulkhead.
- [ ] Negative caching is a separate, short/bounded policy if used.
- [ ] Unknown/error caching **never becomes a verified positive**.
- [ ] Metrics by outcome, TTL, age, eviction, cache miss, and AS latency.
- [ ] Do not log raw tokens, RS secrets, `token=...` introspection bodies, or full cache fingerprints.
- [ ] Dashboards/alerts exist for TTL exceeding policy, revoke lag, and stale cache access.
- [ ] Runbook exists to roll back cache config to **deny-safe** behavior.

### Testing

- [ ] Unit test formula `min(P, exp−now−S)` with a fake clock.
- [ ] Test `exp` absent/wrong type/seconds vs milliseconds/near boundary.
- [ ] Test cache hit/miss/expiry and non-sliding TTL.
- [ ] Test AS `active:false` does not create a positive entry.
- [ ] Test AS timeout/HTTP 5xx and cache expiry fail closed.
- [ ] Test local concurrency single-flight and unique-key token spray.
- [ ] Test multi-AS/RS/audience/tenant/policy namespace isolation.
- [ ] Test revoke event loss/delay/race/out-of-order.
- [ ] Test Redis TTL precision/replication if using a distributed cache.
- [ ] Test proof-of-possession for mTLS/DPoP-bound tokens.
- [ ] Test Raw Bearer → `SecurityFilterChain` → cached introspector → AS stub.
- [ ] Test tenant/object ACL and zero business side effects on rejected requests.
- [ ] Test Caffeine/Spring Boot/Security version upgrades with a regression suite.

## 42. 20 self-check questions

**1. Does an introspection cache TTL mean the token will expire after the TTL?**

No. TTL only indicates how long the RS is allowed to reuse the introspection result; `exp` is the token expiration time issued by the AS.

**2. What does RFC 7662 require if an introspection response contains `exp`?**

The response must not be cached **beyond the `exp` time**. A shorter cache may be needed for revocation/role freshness.

**3. Which factors should a positive TTL formula consider?**

Policy max TTL, remaining lifetime until `exp`, safety margin, freshness, and revocation SLO; clamp to 0 when no duration remains.

**4. If a token has 5 seconds left before exp and max TTL is 60 seconds, may it be cached for 60 seconds?**

No. TTL must be shorter than the remaining time until exp, minus the policy safety margin.

**5. Why must TTL be computed after introspection returns?**

Network/AS processing time has elapsed. Computing before the call makes the cache live longer than the verified information.

**6. What should be done if the AS returns `active:true` without `exp`?**

Apply the AS–RS contract: reject if exp is required, or do not cache if the active token is still accepted. Do not infer an infinite TTL.

**7. Why cannot `scope` replace domain ACL?**

`SCOPE_orders:read` is only coarse-grained access; it does not prove the caller is allowed to read every order of every tenant.

**8. Should a raw access token be stored as a Redis key?**

No. A raw Bearer token is a credential; use an HMAC fingerprint and trusted namespace, and protect keys/secrets.

**9. Why might HMAC(token) alone be insufficient as a cache key?**

The introspection result can depend on the AS trust domain, RS caller, resource audience, tenant, and policy version.

**10. How do positive cache and negative cache differ?**

Positive only stores verified-active token results within TTL; negative may briefly store `active:false` per policy, but must avoid false denials/DoS and must not cache unknown errors.

**11. Does an AS timeout mean the token is `active:false`?**

No. The token state is **unknown**; fail closed if there is no unexpired verified entry allowed by policy.

**12. May TTL be extended on every cache hit?**

Not for introspection freshness. Sliding TTL can hold stale state indefinitely and prevent revocations from being seen.

**13. If cache TTL is 30 seconds, will revocation be enforced in exactly 30 seconds?**

Not guaranteed. There are also AS propagation, multiple RS replicas, clock skew, in-flight races, and domain metadata freshness.

**14. Does push invalidation allow a cache without a TTL?**

It should not. Event loss/delay/reordering can leave stale entries; TTL remains an important fallback bound.

**15. Why must the cache guard against stale writes after a revoke event?**

An introspection request started before revocation can return `active:true` late and re-write the entry after the cache has already been invalidated.

**16. When an mTLS/DPoP token is cached, can proof verification on new requests be skipped?**

No. Cached metadata does not prove the current sender possesses the key/certificate.

**17. Is Caffeine `expireAfterAccess` suitable as the primary freshness rule?**

No. It can extend lifetime based on reads; use fixed-after-verification or non-sliding per-entry expiry.

**18. Why are both fake `Clock` and fake `Ticker` needed in tests?**

`Clock` is used to compare wall-clock `exp`; `Ticker` counts monotonic TTL inside the cache backend. Controlling only one can miss bugs.

**19. Does `MockMvc.opaqueToken()` test real cache/introspection networking?**

No. It creates a mock principal. A raw Bearer header + real filter/cache wrapper + mock AS/test introspector is needed.

**20. What are important metrics besides hit ratio?**

Actual granted TTL, entry age, AS miss/call rates, invalid/unknown outcomes, evictions, stale cache rejections, and revocation enforcement delay.

## Key takeaways

**TTL cache is the freshness bound of opaque token verification results, not token expiration or a self-authorizing mechanism.** An RS may cache introspection per RFC 7662 to reduce AS calls, yet must **not cache responses past `exp`**, compute TTL from the **verified instant**, set a max TTL aligned with security SLOs, manage clock skew, and **not extend TTL per cache hit**.

**Only cache data verified from a trusted AS, under the exact AS/RS/audience/policy context.** Cache keys should use HMAC fingerprints instead of raw tokens, local/distributed caches need size/TTL/invalidation bounds, and expired/unknown results must never turn into authenticated principals. Revoke/role/tenant changes need **freshness policies and propagation/race testing**; request-specific sender proof and domain ACLs must still be checked separately.

**When the AS is unavailable**, only use verified entries **still within TTL** if policy permits; misses/expired entries must **fail closed**. A sound design is verified with fake clock/ticker, raw Bearer integration tests, 80 test cases, revocation lag telemetry, and business side-effect assertions — not just cache hit rate.

### References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Security Considerations, caching stale information, `exp` cache upper bound requirement.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, principal, scope, and custom bean.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` and reactive integration.
- [Caffeine — Official Repository](https://github.com/ben-manes/caffeine): `Caffeine`, maximum size, variable expiration.
- [Caffeine — `Expiry<K,V>` Java API](https://www.javadoc.io/doc/com.github.ben-manes.caffeine/caffeine/latest/com.github.benmanes.caffeine/com/github/benmanes/caffeine/cache/Expiry.html): `expireAfterCreate`, `expireAfterRead`, `expireAfterUpdate`.
- [Spring Security — HTTP Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain`, `hasAuthority`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth token security.
- [RFC 8705 — OAuth 2.0 Mutual-TLS / Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449).

**Implementation note:** The Java/Caffeine examples are architectural illustrations requiring version-appropriate dependencies, imports, typed settings, trusted policy validators, key management, test harnesses, and exception mapping before running in production. This is a **STEP 4** technical lesson, not yet the **in-depth STEP 6 Content QA** pass.
