# Caching Active Responses

**Chapter:** Introspection caching  
**Lesson:** Cache active response  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Language:** English

In OAuth 2.0, an **opaque access token** is typically a character string that the Resource Server (RS) cannot decode on its own to determine state, permissions, and lifetime. The RS sends the token to the **Authorization Server (AS)** via **RFC 7662 Token Introspection**. The AS is the authoritative source of verification for token state. If every request calls the AS, the system easily incurs additional latency, network dependency, and load pressure. One optimization is to **cache positive introspection results**—that is, responses indicating `"active": true`—for a short, controlled duration.

This lesson focuses precisely on **caching active responses**: when an `active:true` result is stored, what is stored, how the cache key is structured, what must bound the TTL, why the cache may temporarily accept a revoked token, and how to integrate Spring Security `OpaqueTokenIntrospector` without losing protection mechanisms.

The context of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** is understanding opaque tokens compared to JWTs, scope, audience, lifetime, revocation, caching, and fault tolerance. Those topics appear here **from the caching perspective**: a token that is `active:true` at the time of introspection does **not** mean permanently active, does not mean sufficient permissions for every API, and does not mean valid proof-of-possession on every request.

> **Inviolable rule:** a cached `active:true` is only **verification evidence with an expiration time, within a defined trust context**. It cannot outlive the token `exp`, must not be used as permanent permission, must not turn an AS error into “allow through”, and does not replace scope/audience/object authorization or DPoP/mTLS proof checks on the current request.

**Example scope:** Spring Boot 3.x, Spring Security 6.x, Java 17+, Servlet Resource Server; HTTP caching and Java Caffeine are illustrative techniques only. API/constructor names may differ in newer versions; before production deployment, verify against the actual Spring Security/Javadoc and dependencies. All tokens, URLs, TTLs, keys, and service identities are examples.

## Learning Objectives

1. Distinguish **positive active-response cache** from negative cache, JWT verification cache, and ordinary HTTP cache.
2. Read `active`, `exp`, `aud`, `scope`, `iss`, `cnf` from an RFC 7662 response and understand the trust lifetime.
3. Write a safe TTL formula: bounds from AS, RS, token expiry, and clock margin.
4. Model the post-revocation acceptance window, AS replica lag, and revocation SLA commitments.
5. Design cache keys that avoid exposing raw bearer tokens and avoid mixing issuer, audience, client, and authorization policy.
6. Separate caching **token validity evidence** from authorization decisions on route/tenant/object.
7. Build a custom `OpaqueTokenIntrospector` decorator and a Caffeine cache with per-entry expiration, single-flight, and size limits.
8. Handle AS unavailable, cache miss, timeout, `active:false`, HTTP 429/503, and malformed responses using **fail closed**.
9. Know the limits of caching with sender-constrained mTLS/DPoP, multi-region, multi-tenant, and revocation eventing.
10. Measure cache hit/miss, p99, stale revocation, overload, and privacy; implement a test matrix/incident runbook.

---

## 1. How does an introspection request work?

The client calls the API:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
```

The RS sends a **POST form-urlencoded** request to the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
```

The AS may respond:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "subject-orders-42",
  "client_id": "orders-frontend",
  "exp": 1893456900
}
```

`active` is a **required boolean** in the introspection response per RFC 7662. `exp`, `scope`, `aud`, `iss`, `sub`, `client_id` are **optional per the standard**, but may become required fields under the AS–RS contract. On the wire, `exp` is a NumericDate measured in **Unix seconds**, unlike JavaScript milliseconds; the Spring adapter may convert it to `Instant`.

**Do not use HTTP status 200 as proof that a token is active**: the AS also returns HTTP 200 with:

```json
{"active": false}
```

to indicate an inactive token.

### 1.1. Why is caching needed?

Suppose an RS receives 1,000 API requests/second and every request requires introspection. If the AS has an average latency of 50 ms, calling the AS will consume many concurrent connections, increase p95/p99 latency, and create a dependency on every request.

A token called repeatedly 100 times in 5 seconds can use **one cached active response** if the contract, TTL, and policy allow it. However, this optimization **trades off between performance/availability and revocation enforcement delay**.

### 1.2. Where do Opaque and JWT differ in the caching story?

| Token type | Common RS verification method | Caching issue |
| --- | --- | --- |
| **Opaque** | Call AS introspection or an authoritative state lookup source | Cached response may become stale after revocation |
| **Signed JWT** | Verify signature + iss/aud/exp locally; may check additional status | JWKS cache differs from token-status cache; valid signature does not prove not revoked |
| **Opaque sender-constrained** | Introspection **and** request proof/certificate | Cache token metadata but **do not cache proof decision** for subsequent requests |

Do not conflate “caching introspection response” with “caching JWT signature verification results”, and do not downgrade an mTLS/DPoP token to Bearer just because metadata is already in the cache.

## 2. What exactly does an active response prove?

The AS returning `active:true` means that according to **the introspection contract and the state currently seen by the AS**, the token is considered active at that moment. It does **not** automatically prove:

- The current RS matches the right audience.
- The token has the exact scope required by the endpoint.
- The user has permission on the specific `order_id`, tenant, or data.
- An mTLS/DPoP-bound token was presented with a valid proof/certificate on the current request.
- The token will not be revoked right after the response.
- The token is still active across all AS replicas/regions during a replication incident.
- The same token is allowed to be introspected by another RS caller or in another tenant.

### 2.1. Validity, authorization, and proof are three different steps

```mermaid
flowchart TD
    R["Request Bearer T"] --> K["Trusted cache key: issuer + RS + policy + HMAC(T)"]
    K --> HIT{"Fresh cached active evidence?"}
    HIT -->|Không| AS["AS Token Introspection"]
    AS --> ACTIVE{"active=true + valid schema?"}
    ACTIVE -->|Không| DENY["Reject / unavailable, no success"]
    ACTIVE -->|Có| SAVE["Validate context, store bounded active evidence"]
    HIT -->|Có| CONTEXT["Re-check current policy / expiry"]
    SAVE --> CONTEXT
    CONTEXT --> POF{"Required sender proof valid on this request?"}
    POF -->|Không| DENY
    POF -->|Có| SCOPE["Check route/method scope"]
    SCOPE --> DOMAIN["Check tenant, ownership and object policy"]
    DOMAIN --> DONE["Authorized business operation"]
```

In the diagram, “cached active evidence” is **not** a global `AuthorizationDecision(ALLOW)` object. Authorization still runs on every request.

### 2.2. Authorities from scope do not persist forever on their own

If the cache holds a principal with `SCOPE_orders:read`, this authority is only trusted **while the token evidence is unexpired and matches the policy version**. If the AS revokes the token, the token expiry is reached, or the RS changes its scope mapping policy, the old cached authority cannot be used indefinitely.

## 3. Positive cache and negative cache

| Type | Source data | Goal | Principle |
| --- | --- | --- | --- |
| **Positive / active-response cache** | HTTP 200 + `active:true` and metadata meeting the contract | Reduce AS calls for repeated active tokens | Strict TTL, bounded by `exp`, revocation risk |
| **Negative / inactive cache** | HTTP 200 + `active:false` from a trusted AS | Reduce repeated invalid token checks | Usually very short TTL, bounded memory |
| **Transport error cache** | Timeout/429/5xx/TLS/error schema | **Not a token verdict** | Do not turn into active/inactive |
| **Authorization decision cache** | Result of `hasAuthority` or object policy | Not equivalent to introspection cache | If present, must be keyed by resource/action/subject, separate invalidation |
| **Directory membership cache** | Domain identity/tenant state | Reduce business lookups | Not the same source of truth as token status |
| **JWKS cache** | Public keys for JWT signature | Optimize JWT verification | Does not provide a token revocation verdict |

**The scope of this lesson stores only verified `active:true`.** A negative cache is an auxiliary architecture that can be considered, but it should not be mixed into the same ambiguous boolean state.

### 3.1. Do not create a negative cache from AS errors

```text
AS 200 {"active": false}
    -> verified inactive; deny, optional bounded negative cache.

AS 429 Too Many Requests
    -> verification unavailable; no positive or negative token verdict.

AS 503 / timeout / bad TLS / bad JSON
    -> verification unavailable; fail closed without a fake verdict.
```

If the HTTP client converts all exceptions into `false`, the data will be wrong, customers will be wrongly rejected, and outages can be masked by a long negative cache.

## 4. Minimum conditions before caching `active:true`

A response **is eligible for positive caching only** when:

1. **Trusted AS endpoint/caller:** HTTPS verified peer, endpoint from server-side configuration, RS caller authenticated/authorized by the AS.
2. **Valid response:** `active` must be **boolean true**, valid JSON/protocol, not merely HTTP 2xx.
3. **Correct token context:** issuer/audience/token type and required metadata per the RS contract are verified.
4. **Known expiry:** a trusted `exp` is present or a separate TTL contract exists; the token is not at/past expiry.
5. **Correct scope policy:** derived authorities come only from real scopes and the RS allowlist; never self-grant.
6. **Contains no unauthorized data:** the cached response must be a safe projection per the RS caller and privacy contract.
7. **Finite cache lifetime:** TTL does not exceed token expiry and revocation policy.
8. **Cache key isolates trust domain:** issuer, RS identity, audience/tenant/policy if they can affect the verdict.
9. **Reads from cache still have guards:** expiry/policy version/request proof/route authorization are checked.
10. **Resource limits exist:** reasonable size, concurrency, memory/serialization, eviction, and metrics.

If the AS returns active true but **the token's audience is Billing**, the Orders API must not store and use that principal as “Orders authorized”. Raw metadata could be kept in an isolated cache, **but an Orders authentication success must not be issued**.

### 4.1. Optional RFC 7662 fields and the RS contract

| Field | RFC 7662 | In the illustrative Orders cache | If missing |
| --- | --- | --- | --- |
| `active` | Required | Must be true | Reject response |
| `iss` | Optional | Required | Reject per contract |
| `aud` | Optional | Required containing `orders-api` | Reject per contract |
| `exp` | Optional | Required for caching | Do not cache; if Orders requires exp then reject |
| `scope` | Optional | Needed if route requires scope | Do not self-grant scope |
| `sub` / `client_id` | Optional | Needed per user/workload profile | Reject if identity is required by policy |
| `cnf` | Token profile extension | Required for bound-token profile | Bound route rejects when missing |

Do not infer from `exp` being optional in the RFC that a token has no expiry or that a cached active response can be stored indefinitely.

## 5. Computing cache TTL from token expiry and policy

This is **the most important part** of positive caching.

Suppose:

- `t_now`: the time when the RS receives/completes the introspection result according to a trusted clock.
- `t_exp`: absolute expiry of the token, in Unix seconds on the wire.
- `TTL_rs`: cache limit from RS policy, for example 5 seconds.
- `TTL_as`: cache/response limit specified by the AS–RS contract, if any.
- `margin`: safety interval subtracting clock skew, network delay, and timestamp uncertainty.
- `TTL_risk`: maximum lifetime determined by the resource's revocation/security policy.

Upper-bound formula:

\[
TTL_{\mathrm{positive}} =
\max\left(0,\min\left(
TTL_{\mathrm{rs}},
TTL_{\mathrm{as}},
TTL_{\mathrm{risk}},
t_{\mathrm{exp}} - t_{\mathrm{now}} - margin
\right)\right)
\]

Only use `TTL_as` if the contract truly defines that limit; **do not invent a value from a header that has no effect in the app**. The remaining limits must also be non-negative and finite.

### 5.1. Example 1 — token has plenty of time left, cache at most 5 seconds

```text
now:             12:00:00 UTC
token expires:   12:15:00 UTC
RS max TTL:      5 seconds
AS contract TTL: 10 seconds
risk max TTL:    8 seconds
safety margin:   1 second

effective positive TTL: min(5,10,8,899) = 5 seconds
```

This is a decision to **cache for 5 seconds**, not to extend the token until 12:00:05 if the token was already revoked at the AS earlier. Caching only means the RS can avoid asking the AS again for the allowed 5 seconds.

### 5.2. Example 2 — token about to expire

```text
now:             12:00:00 UTC
token expires:   12:00:04 UTC
RS max TTL:      30 seconds
AS contract TTL: 30 seconds
risk max TTL:    10 seconds
safety margin:   1 second

effective positive TTL: min(30,30,10,3) = 3 seconds
```

**Wrong:** storing the token for 30 seconds just because the cache configuration is 30s.  
**Right:** cache for at most 3 seconds, and check `now < exp` on every use.

### 5.3. Example 3 — expiry has been reached

```text
now = 12:00:00 UTC
exp = 12:00:00 UTC

TTL_positive = 0
=> Không phục vụ cached active; token đã hết hạn.
```

Do not use `<=` or an arbitrary grace period to accept a token at `now == exp`. If the AS and RS have clock skew, synchronize NTP and subtract a safety margin; **do not add time past expiry** just to reduce errors.

### 5.4. Do not confuse Unix seconds with JavaScript milliseconds

```json
{"active":true,"exp":1893456900}
```

This is Unix seconds. In Java:

```java
Instant expiry = Instant.ofEpochSecond(1893456900L);
```

In JavaScript:

```javascript
const expiryMs = expSeconds * 1000;
const expiresAt = new Date(expiryMs);
```

If `exp` is read as milliseconds, the system will miscalculate expiry severely. Numbers and boundaries must be tested.

### 5.5. Missing `exp`: cache or not?

RFC 7662 does not require `exp`, so valid systems can return `active:true` without `exp`.

Two policies:

- **Recommended for sensitive APIs:** if `exp` is missing, **do not positive-cache**; if the contract requires expiry, **reject the token**.
- **Only when a clear AS–RS contract exists:** allow a very-short TTL based on another authoritative source, knowing the token type/lifecycle, revocation window, and route type; with security review/tests. Do not treat the token as “active indefinitely”.

**Do not use a 24-hour default** just to fill in a missing `exp`.

## 6. Clocks, deadlines, and calculating trust lifetime

A distributed system has a **wall clock** and a **monotonic clock**:

- `Instant.now()`/Unix seconds are used to compare against absolute `exp`.
- Monotonic time is used to measure TTL intervals, timeouts, latency, and cache eviction with less sensitivity to wall-clock jumps.
- Caffeine uses a monotonic ticker for internal expiration; you should still check the token's **absolute expiry** when returning cached evidence.

### 6.1. The clock skew problem

If the AS and RS clocks differ by 2 seconds, a cached token near expiry can be accepted past expiration. A 1-second margin is **not enough** if skew is 2 seconds. Choose the margin from clock sync/delay SLOs, not arbitrarily.

### 6.2. Response transit time

The AS may introspect at `t1`, and the RS receives the response at `t2` after network latency. If TTL is calculated from `t1` while the cache entry is created at `t2`, elapsed transit must be subtracted (or use `exp-now` at cache insertion time). Do not stretch “verified 2 seconds ago” into “just verified right now” when revocation freshness is strict.

### 6.3. Bound response lifetime with an absolute timestamp

Instead of storing only `duration=5s`, keep:

```text
verified_at = 2026-12-05T03:00:00Z
cache_until = 2026-12-05T03:00:05Z
token_exp   = 2026-12-05T03:01:00Z
policy_version = v7
trusted_as = auth-prod
rs_identity = orders-rs
```

On a cache hit, check `now < cache_until` and `now < token_exp`, with the cache key matching the context. This makes the guard explicit even if the cache backend has not evicted the entry yet.

## 7. How does revocation make an active cache stale?

Suppose token T is active at 10:00:00, and the RS caches the verdict for 10 seconds. The AS revokes T at 10:00:03. If the RS receives a second request at 10:00:05, **the cached `active:true` is still valid under the cache policy but differs from the AS's new state source**.

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Token State

    CL->>RS: Bearer T (10:00:00)
    RS->>AS: POST introspect T
    AS->>DB: Read T
    DB-->>AS: active=true
    AS-->>RS: active=true, exp=10:15
    Note over RS: Cache positive TTL = 10s
    AS->>DB: Revoke T (10:00:03)
    DB-->>AS: Commit revoked
    CL->>RS: Bearer T (10:00:05)
    Note over RS: Cached active still fresh until 10:00:10
    RS-->>CL: Có thể authorize nếu mọi policy khác đạt
    CL->>RS: Bearer T (10:00:11)
    RS->>AS: Re-introspect sau TTL
    AS-->>RS: active=false
    RS-->>CL: Reject token
```

**Implication:** caching `active:true` can **delay revocation enforcement by up to approximately the TTL** under good AS consistency when revocation occurs right after introspection. In practice, delay also includes **AS read replica lag, event propagation, clock error, network/retries, RS instances/regions, and queue processing**.

### 7.1. Do not promise “immediate revocation” if using a positive cache

If policy requires revocation under 1 second, a 30-second cache **conflicts** unless there is reliable **invalidation push** and strict enforcement. Choose TTL according to business/security risk appetite, not just p99.

### 7.2. Revocation latency model

An empirical upper bound can be described as:

\[
L_{\mathrm{revoke}} \approx
L_{\mathrm{AS\ state}} +
L_{\mathrm{replica}} +
L_{\mathrm{RS\ cache}} +
L_{\mathrm{invalidation}}
\]

This is an **analytical framework**, not a general formula where all components can simply be summed mechanically: propagation/caching can happen in parallel, and the latency distribution depends on topology. You must **measure end-to-end from revocation commit until all RSs reject**.

### 7.3. Stale AS replica

Even if the RS cache is only 2 seconds, if an AS replica returns `active:true` for another 60 seconds after revocation, the RS can continue to “refresh” the stale verdict cache. **Reducing RS TTL does not automatically solve AS consistency**. For sensitive revocations, the AS must have read-after-write/strong-consistency or an appropriate invalidation design.

## 8. Choosing TTL by API type and risk

There is no single number for all APIs.

| Pattern/route | Illustrative positive TTL | Risks to evaluate |
| --- | --- | --- |
| Low-sensitivity read-only content | Short, possibly a few seconds to tens of seconds if policy allows | Cache reduces load, larger revocation lag |
| Orders containing customer data | Lower TTL, independent ownership check | Compromised token remains usable within cache window |
| Billing/payment initiation | Very short TTL or frequent introspection | AS latency/availability must keep up |
| Password or permission change endpoints | May require fresh check/reauthorization | Revocation/suspension takes effect in time |
| mTLS/DPoP-bound token | May cache `cnf` metadata per TTL | **Still verify proof/cert on every request** |
| Machine-to-machine high-throughput | TTL per access-token lifecycle and revocation SLA | Single-flight/capacity/AS quotas |
| Multi-region deployment | Cross-region TTL and invalidation per SLA | Split brain, stale replicas, async events |

These values are **policy illustrations**, not standards. A route with `risk max TTL = 0` should not positive-cache, even if other routes use 5 seconds.

## 9. Cache key: the same token in different contexts must map to different entries

A key that is just the raw token:

```text
redis["tok_ABC123"] = {"active": true, "scope": "orders:read"}
```

is **inappropriate** because the raw bearer token is exposed through key listing, monitoring, backups, logs, or incident dumps.

A key using `SHA256(raw_token)` reduces direct visibility but still carries linkage/correlation risks and may be insufficient when token entropy is low. You should use **HMAC-SHA256 with a separate secret**, along with a trusted namespace:

```text
cache_key =
    trusted_issuer_id + ":" +
    resource_server_identity + ":" +
    expected_audience + ":" +
    token_profile + ":" +
    policy_version + ":" +
    HEX(HMAC_SHA256(local_cache_secret, raw_opaque_token))
```

### 9.1. Why are these namespace components included?

| Component | What error does it prevent? |
| --- | --- |
| Trusted issuer ID | Prevents using a token from AS A at AS B |
| RS introspection caller identity | AS may return different metadata per caller authorization |
| Expected audience/resource | Prevents using an Orders verdict at Billing |
| Tenant/profile context | Prevents reusing a user principal in another workload or tenant |
| Validator/policy version | Prevents using authorities mapped under an old policy |
| HMAC token digest | Prevents exposing raw tokens in cache keys |
| Deployment/environment | Prevents using dev/staging cache in production |

**Do not take issuer/tenant/audience for the cache key from unverified headers**. Namespace values must come from server-side trusted routing/config or verified policy.

### 9.2. The HMAC key also needs protection and rotation

The cache HMAC secret must be kept in a secret manager, with ACLs, rotation, and domain separation. Do not use the AS client secret as the HMAC secret merely for convenience. When changing the HMAC secret, old entries may become unreachable; a controlled flush/rolling cutover mechanism is needed, without falling back to raw token keys.

### 9.3. Do not store the full token in the entry

Even when the key is HMACed, a value:

```json
{
  "raw_token": "<OPAQUE_TOKEN>",
  "active": true
}
```

still leaks the credential. Only cache the **verified minimal metadata** needed; do not cache HTTP Authorization headers, Basic caller credentials, request logs, or full PII/AS responses if unnecessary.

## 10. Which metadata should be cached?

An Orders RS needs the following data per the AS contract:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "orders-subject-42",
  "exp": 1893456900
}
```

In the cache, you can hold an **immutable verified snapshot**:

```text
CachedActiveEvidence:
    issuer              = trusted AS issuer
    audience            = orders-api
    subject             = resource-scoped subject ID
    scopes              = [orders:read]
    tokenExpiresAt      = Instant(1893456900 seconds)
    verifiedAt          = trusted timestamp
    cacheUntil          = verifiedAt + effective TTL
    validationPolicy    = v7
```

It is not strictly necessary to store `active:true` again as a separate field if the cache entry type **only represents a verified positive verdict** and cannot be constructed from errors.

### 10.1. Minimal metadata does not mean stripping security checks

If the token profile is mTLS/DPoP, `cnf` must be retained/supplied for the **request-level sender proof verifier** to compare. Do not strip `cnf` and accept the token as plain Bearer just to “minimize data”.

### 10.2. Avoid shared mutable principals

An `OAuth2AuthenticatedPrincipal` can contain mutable nested maps/collections. If the cache keeps a reference and a downstream component modifies attributes, other requests could receive altered data. Create a snapshot with **defensive copies** for collections/nested structures or an immutable type-safe model.

### 10.3. Scope and business permissions

Caching `scope=orders:read` does not grant permission to read every order. `hasAuthority("SCOPE_orders:read")` runs at the route level, while checking order owner/tenant resides in the business service. If the scope mapping policy changes, the cache key must contain the policy version or apply the new validation/mapping on every cache hit.

## 11. Three strategies for placing caching in Spring Security

```text
Strategy A — cache AS-backed introspection result only:
    AS-backed Introspector -> Caching decorator -> Policy validator
    Pros: metadata cache reusable khi policy cập nhật
    Cons: phải validate policy trên mỗi cache hit

Strategy B — cache validated principal theo resource:
    AS-backed Introspector -> Policy validator -> Caching decorator
    Pros: cache hit nhanh hơn
    Cons: cache key/version phải phản ánh policy; token-profile constraints riêng

Strategy C — cache final "ALLOW" authorization decision:
    Not equivalent to introspection caching
    High risk: action/resource/tenant/ownership/revocation changes
    Avoid unless mô hình hóa đầy đủ context và invalidation.
```

This lesson prefers **Strategy B** for an Orders RS with a fixed issuer/audience/profile/policy: cache the **validated** principal, while **always** running route/method/object checks and sender proof checks on every request. When the policy changes, bump `policyVersion` or invalidate all entries.

### 11.1. Do not rely on a nonexistent property as a safeguard

The example below **is not a built-in caching property guaranteed to take effect** across all Spring Boot/Spring Security versions:

```properties
spring.security.oauth2.resourceserver.opaquetoken.cache-ttl=30s
```

Spring Boot has standard built-in keys to configure the AS introspection URI, client-id, and client-secret. Positive caching requires a **concrete cache decorator/adapter** or caching mechanism actually wired by the application. Do not just declare `cache-ttl` in YAML and assume you have a revocation SLA.

### 11.2. Caching via an `OpaqueTokenIntrospector` decorator

```mermaid
flowchart TD
    F["BearerTokenAuthenticationFilter"] --> P["OpaqueTokenAuthenticationProvider"]
    P --> C["CachedActiveIntrospector"]
    C --> CACHE[("Bounded Caffeine cache")]
    CACHE -->|hit, fresh| PRINCIPAL["Verified minimal principal"]
    CACHE -->|miss| D["Trusted AS-backed delegate"]
    D -->|"RFC 7662 POST"| AS["Authorization Server"]
    AS --> D
    D --> V["Validate active + issuer + aud + exp + profile + scopes"]
    V -->|success| CACHE
    V -->|failure| DENY["Throw; no positive cache"]
    PRINCIPAL --> P
    P --> AUTHZ["Route/method/object policy per request"]
```

Prefer letting Spring Security handle HTTP token extraction, the authentication provider, and `SecurityContext`. The custom decorator only adds **active evidence caching**; do not rewrite the entire security filter.

## 12. Adding a cache library and application properties

A popular choice is **Caffeine** for in-JVM local caching. This is an additional library; Spring Boot/Security **does not automatically cache every active introspection response** solely from three opaque-token properties.

Maven dependency example:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
  <dependency>
    <groupId>com.github.ben-manes.caffeine</groupId>
    <artifactId>caffeine</artifactId>
  </dependency>
</dependencies>
```

Use the Caffeine version managed by the application's dependency management. With Java 17+, Caffeine 3.x is one option, but verify the exact API of the pinned version.

### 12.1. application.yml

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}

app:
  security:
    introspection-cache:
      enabled: true
      max-ttl: 5s
      safety-margin: 1s
      max-entries: 10000
      expected-issuer: https://auth.example.test
      expected-audience: orders-api
      policy-version: v7
      # Cache HMAC key lấy riêng từ secret manager, không commit key.
```

**`app.security.introspection-cache.*` is a CUSTOM application-defined namespace**. These keys **have no effect** until `@ConfigurationProperties`/validator, beans, and Caffeine wiring actually use them. `enabled:true` does not mean “Spring automatically enables caching”.

### 12.2. Purpose of a cache entry

A good entry needs enough information to re-evaluate on a cache hit:

```java
import java.time.Instant;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

record ActiveEvidence(
    OAuth2AuthenticatedPrincipal principal,
    Instant tokenExpiresAt,
    Instant cacheUntil,
    boolean cacheable
) {}
```

- `principal` is a validated and data-minimized snapshot.
- `tokenExpiresAt` serves as the absolute expiry guard.
- `cacheUntil` is the deadline of the **active evidence**; not necessarily equal to `exp`.
- `cacheable` indicates whether the entry has enough positive TTL to retain. A token near expiry can still be verified **for the current request** but is not worth caching.

Do not let the entry contain the raw bearer token or AS client secret.

## 13. Java: `OpaqueTokenIntrospector` cache decorator

This is **an adaptable illustrative implementation** for Servlet Spring Security 6.x and Caffeine 3.x. It deliberately chooses the Orders contract:

- The delegate is an **AS-backed introspector** that has verified `active:true`; AS 429/503/`active:false` throws an exception and **does not return a valid principal**.
- The token must have the correct `iss`, `aud` containing Orders, and `exp` in the future.
- The example accepts **Bearer-only**; if `cnf` is present, reject it so sender-binding proof is not skipped.
- Scopes are parsed and intersected with the Orders allowlist; do not copy roles from the delegate.
- `maxTtl` is already the **minimum** among the AS contract limit, RS cache budget, and risk limit.
- Bounded local cache, per-key loading via Caffeine `Cache.get`; exceptions do not become cached active entries.
- The HMAC secret is injected separately, has sufficient entropy, and does not appear in logs.
- Clock guards still check on cache hit, even if the cache engine has not evicted the entry yet.

### 13.1. Java code

```java
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.DateTimeException;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class CachedActiveOrdersIntrospector
        implements OpaqueTokenIntrospector {

    private static final Set<String> ALLOWED_SCOPES =
        Set.of("orders:read", "orders:write");

    private final OpaqueTokenIntrospector delegate;
    private final Cache<String, ActiveEvidence> cache;
    private final Clock clock;
    private final Duration maxTtl;
    private final Duration safetyMargin;
    private final String expectedIssuer;
    private final String expectedAudience;
    private final String cacheNamespace;
    private final byte[] hmacKey;

    public CachedActiveOrdersIntrospector(
            OpaqueTokenIntrospector delegate,
            Clock clock,
            String expectedIssuer,
            String expectedAudience,
            String rsCallerIdentity,
            String policyVersion,
            Duration maxTtl,
            Duration safetyMargin,
            long maxEntries,
            byte[] hmacKey) {

        this.delegate = Objects.requireNonNull(delegate);
        this.clock = Objects.requireNonNull(clock);
        this.expectedIssuer = Objects.requireNonNull(expectedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.maxTtl = Objects.requireNonNull(maxTtl);
        this.safetyMargin = Objects.requireNonNull(safetyMargin);
        this.hmacKey = Objects.requireNonNull(hmacKey).clone();

        if (expectedIssuer.isBlank() || expectedAudience.isBlank()
                || rsCallerIdentity == null || rsCallerIdentity.isBlank()
                || policyVersion == null || policyVersion.isBlank()) {
            throw new IllegalArgumentException(
                "Trusted issuer, audience, caller and policy required");
        }
        if (maxTtl.isNegative()
                || maxTtl.compareTo(Duration.ofHours(1)) > 0
                || safetyMargin.isNegative()
                || maxEntries <= 0 || this.hmacKey.length < 32) {
            throw new IllegalArgumentException(
                "Invalid cache bounds or HMAC key");
        }

        // Các phần namespace từ trusted SERVER configuration,
        // không lấy từ X-Issuer, X-Tenant hay raw client headers.
        this.cacheNamespace = String.join(":",
            expectedIssuer, rsCallerIdentity,
            expectedAudience, "bearer-only", policyVersion);

        this.cache = Caffeine.newBuilder()
            .maximumSize(maxEntries)
            .expireAfter(new Expiry<String, ActiveEvidence>() {

                @Override
                public long expireAfterCreate(
                        String key, ActiveEvidence value,
                        long currentTime) {
                    if (!value.cacheable()) {
                        return 0L;
                    }
                    Duration remaining = Duration.between(
                        clock.instant(), value.cacheUntil());
                    return remaining.isNegative()
                        ? 0L : remaining.toNanos();
                }

                @Override
                public long expireAfterUpdate(
                        String key, ActiveEvidence value,
                        long currentTime, long currentDuration) {
                    // Cache example không refresh entry khi read/update.
                    return currentDuration;
                }

                @Override
                public long expireAfterRead(
                        String key, ActiveEvidence value,
                        long currentTime, long currentDuration) {
                    // Sliding TTL sẽ kéo dài stale verdict: KHÔNG làm.
                    return currentDuration;
                }
            })
            .build();
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Empty access token");
        }

        String cacheKey = cacheNamespace + ":" + hmacDigest(token);

        // Caffeine Cache.get() tải một key atomically trong
        // cùng JVM, giúp gom đồng thời cùng-token cache misses.
        // AS errors/active:false khiến delegate throw; KHÔNG cache.
        ActiveEvidence entry = cache.get(
            cacheKey, ignored -> loadVerifiedActive(token));

        Instant now = clock.instant();

        // Bảo vệ tuyệt đối dù Caffeine eviction có delay.
        if (!now.isBefore(entry.tokenExpiresAt())) {
            cache.asMap().remove(cacheKey, entry);
            throw new BadOpaqueTokenException("Token expired");
        }

        // Nếu wall clock đổi hoặc entry stale bất thường,
        // remove và yêu cầu AS xác minh LẠI; không dùng cached active.
        if (entry.cacheable() && !now.isBefore(entry.cacheUntil())) {
            cache.asMap().remove(cacheKey, entry);
            ActiveEvidence fresh = loadVerifiedActive(token);
            if (!clock.instant().isBefore(fresh.tokenExpiresAt())) {
                throw new BadOpaqueTokenException("Token expired");
            }
            return fresh.principal();
        }

        // Nếu TTL quá ngắn để cache, entry.cacheable=false.
        // expireAfterCreate=0, nhưng request vừa được AS xác minh
        // vẫn dùng principal miễn token chưa hết hạn.
        return entry.principal();
    }

    private ActiveEvidence loadVerifiedActive(String token) {
        // Delegate chỉ trả principal nếu RFC 7662 active=true.
        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(token);

        if (verified == null) {
            throw new BadOpaqueTokenException("No verified principal");
        }

        Object rawIssuer = verified.getAttribute("iss");
        if (!(rawIssuer instanceof String issuer)
                || !expectedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException("Wrong issuer");
        }

        if (!audienceMatches(
                verified.getAttribute("aud"), expectedAudience)) {
            throw new BadOpaqueTokenException("Wrong audience");
        }

        Instant expiresAt = parseExpiry(
            verified.getAttribute("exp"));

        Instant now = clock.instant();
        if (expiresAt == null || !now.isBefore(expiresAt)) {
            throw new BadOpaqueTokenException(
                "Missing or expired exp");
        }

        // Bearer-only illustrative contract.
        // mTLS/DPoP require another proof-aware pipeline.
        if (verified.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Bound token requires sender proof");
        }

        String subject = stringOrNull(verified.getAttribute("sub"));
        String clientId = stringOrNull(
            verified.getAttribute("client_id"));
        String name = subject != null ? subject : clientId;

        if (name == null) {
            throw new BadOpaqueTokenException(
                "Principal identity unavailable");
        }

        Set<String> granted = parseScopes(
            verified.getAttribute("scope"));

        Set<String> resourceScopes = new LinkedHashSet<>();
        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : ALLOWED_SCOPES) {
            if (granted.contains(scope)) {
                resourceScopes.add(scope);
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }

        // Immutable-value projection. Không copy full AS JSON,
        // email, username, jti hay delegate ROLE_ADMIN.
        Map<String, Object> attrs = new LinkedHashMap<>();
        attrs.put("iss", expectedIssuer);
        attrs.put("aud", List.of(expectedAudience));
        attrs.put("exp", expiresAt);
        attrs.put("scope", String.join(" ", resourceScopes));
        if (subject != null) {
            attrs.put("sub", subject);
        } else {
            attrs.put("client_id", clientId);
        }

        OAuth2AuthenticatedPrincipal minimal =
            new DefaultOAuth2AuthenticatedPrincipal(
                name, attrs, authorities);

        // Validity của token và cache là hai thời hạn KHÁC nhau.
        Duration leftMinusMargin = Duration.between(
            now, expiresAt.minus(safetyMargin));

        boolean eligible = !leftMinusMargin.isNegative()
            && !leftMinusMargin.isZero();

        Duration ttl = eligible
            ? minDuration(maxTtl, leftMinusMargin)
            : Duration.ZERO;

        Instant cacheUntil = now.plus(ttl);
        return new ActiveEvidence(
            minimal, expiresAt, cacheUntil, !ttl.isZero());
    }

    private static Duration minDuration(Duration a, Duration b) {
        return a.compareTo(b) <= 0 ? a : b;
    }

    private static String stringOrNull(Object value) {
        return value instanceof String s && !s.isBlank()
            ? s : null;
    }

    private static boolean audienceMatches(
            Object raw, String expected) {
        if (raw instanceof String s) {
            return expected.equals(s);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(
                v -> v instanceof String s && expected.equals(s));
        }
        return false;
    }

    private static Instant parseExpiry(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        try {
            if (raw instanceof Long seconds) {
                return Instant.ofEpochSecond(seconds);
            }
            if (raw instanceof Integer seconds) {
                return Instant.ofEpochSecond(seconds.longValue());
            }
        } catch (DateTimeException e) {
            throw new BadOpaqueTokenException(
                "Invalid expiry");
        }
        return null;
    }

    private static Set<String> parseScopes(Object raw) {
        if (raw == null) {
            return Set.of();
        }
        Set<String> result = new LinkedHashSet<>();
        if (raw instanceof String s) {
            if (s.isBlank()) {
                return result;
            }
            for (String part : s.trim().split(" +")) {
                checkScope(part);
                result.add(part);
            }
            return result;
        }
        if (raw instanceof Collection<?> values) {
            for (Object item : values) {
                if (!(item instanceof String part)) {
                    throw new BadOpaqueTokenException(
                        "Invalid scope representation");
                }
                checkScope(part);
                result.add(part);
            }
            return result;
        }
        throw new BadOpaqueTokenException(
            "Unsupported scope type");
    }

    private static void checkScope(String scope) {
        // Hẹp theo naming contract Orders, KHÔNG phải
        // toàn bộ cú pháp scope-token hợp lệ RFC 6749.
        if (!scope.matches("[A-Za-z0-9:._-]+")) {
            throw new BadOpaqueTokenException(
                "Invalid scope syntax");
        }
    }

    private String hmacDigest(String rawToken) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                rawToken.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(digest);
        } catch (GeneralSecurityException e) {
            // Không log rawToken hoặc secret.
            throw new IllegalStateException(
                "Cache key derivation unavailable", e);
        }
    }
}
```

### 13.2. What this code **intentionally does not do**

- Does not read the HTTP token from the request; the Spring Security Bearer filter does that.
- Does not create a default-allow **AuthorizationManager** on a cache hit.
- Does not store the raw bearer token in the cache key/value.
- Does not cache `active:false`, HTTP 429/503/timeouts, or exceptions.
- Does not treat a token missing `exp` as valid for caching; per the example's **Orders contract**, tokens missing `exp` are rejected.
- Does not implement distributed caching/AS replica consistency; this is **in-process** Caffeine.
- Does not validate mTLS/DPoP proof; bound tokens are **rejected** in the Bearer-only profile.
- Does not configure caller/transport timeouts because those belong to the AS-backed delegate HTTP client.
- Does not share the Caffeine cache of another RS or another issuer.
- Does not define per-URL/object policies inside the cache; route/object authorization continues to run on every request.
- Does not log the HMAC digest as a token fingerprint.
- Does not claim interface/constructor compatibility across every Spring Security version.
- When `maxTtl=Duration.ZERO`, this is **no-positive-cache mode**: the delegate still verifies the token for the current request, but the entry has 0 expiration and is not retained for subsequent requests. Do not confuse disabling the cache with allowing tokens without introspection.

### 13.3. This code does not assume Caffeine understands token expiry

`expireAfterCreate` receives an entry that already has `cacheUntil`, then converts it to nanoseconds for the internal ticker. `expireAfterRead` **does not extend TTL**. If the cache API version changes, do not arbitrarily replace this with `expireAfterAccess(30s)`: **sliding expiration** can keep an active verdict alive for a very long time just because the token is used continuously.

### 13.4. Race between cache eviction and the clock

Even after Caffeine returns an entry, the code re-checks `now < exp` and `now < cacheUntil`. If the entry is no longer valid, it removes by **key + value** and calls the delegate again when appropriate. A token near expiry can be used for the request just introspected, but **is not retained as cached active** when TTL is no longer positive.

### 13.5. When the AS does not return `exp`

The example code **rejects** because the Orders contract requires expiry; this **is not a mandatory requirement of every RFC 7662 response**. If the architecture allows tokens without `exp`, separate:
- The token validation layer per the AS response (which may succeed for the current request).
- The cache policy layer returning `no-cache` when expiry evidence is absent.
- Do not use an infinite default expiry.

### 13.6. Prefer structured types and input bounds

The code focuses on cache semantics and does not present all hardening. Production needs additionally: token/header length bounds before introspection; maximum JSON response size; strict metadata schema normalization; audience/issuer allowlist; trust CA; AS caller auth; metric-safe errors; cache/clock tests, dependency resilience, and cache-HMAC key lifecycle.

## 14. Registering the decorator in Spring Security

When using a custom `OpaqueTokenIntrospector`, some Spring Boot auto-configurations will **back off** for a bean of the same type. Therefore, **explicitly create the AS-backed delegate**.

Example for **Spring Security 6.x versions that still support the following constructor**:

```java
import java.time.Clock;
import java.time.Duration;
import java.nio.charset.StandardCharsets;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String endpoint,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${OAUTH2_CACHE_HMAC_SECRET}")
            String cacheKeySecret) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                endpoint, clientId, clientSecret);

        // Mã demo: secret phải được cấp từ secret manager;
        // không commit literal, phải đủ entropy thực và rotation.
        byte[] hmacKey = cacheKeySecret.getBytes(
            StandardCharsets.UTF_8);

        return new CachedActiveOrdersIntrospector(
            delegate,
            Clock.systemUTC(),
            "https://auth.example.test",
            "orders-api",
            clientId,
            "v7",
            Duration.ofSeconds(5),
            Duration.ofSeconds(1),
            10_000L,
            hmacKey);
    }
}
```

**Compatibility note:** some newer versions may replace/deprecate `NimbusOpaqueTokenIntrospector` with another implementation/builder. Check the exact version's Javadoc; **do not** treat an example constructor as a permanent API contract.

**Secret note:** the `OAUTH2_CACHE_HMAC_SECRET` variable must be a **random secret with sufficient entropy, at least 32 bytes after decoding**, and distinct from the AS caller secret. If the secret is provided in Base64, **decode Base64 first**; do not use raw textual Base64 as the key without reviewing key management.

### 14.1. SecurityFilterChain using `SCOPE_*`

```java
@Bean
SecurityFilterChain api(
        HttpSecurity http,
        OpaqueTokenIntrospector opaqueTokenIntrospector)
        throws Exception {

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque ->
                opaque.introspector(opaqueTokenIntrospector)))
        .build();
}
```

This is a method placed in a configuration class with imports `HttpSecurity`, `HttpMethod`, and `SecurityFilterChain`. There must be **another chain or default deny** for routes outside the matcher; and check CSRF/session policy according to a bearer-only or browser-cookie model. Do not have only a `@WithMockUser` test and claim that introspection caching works.

### 14.2. Separate the cache bean from AS caller credentials

If multiple RSs share the AS, each RS should have its own introspection caller identity/secret and policy namespace. The AS may return **different metadata projections per caller**, so do not reuse a cached full principal between Orders and Billing.

### 14.3. Do not create a circular dependency

Wrong:

```java
@Bean
OpaqueTokenIntrospector custom(OpaqueTokenIntrospector delegate) {
    return token -> cacheOrDelegate(delegate, token);
}
```

If that is the only bean, the dependency can point to itself. Create the delegate explicitly or set clear qualifiers, then verify the actual filter chain wiring.

## 15. A cache hit must still run request authorization

An easily confused boundary:

```text
Authenticated token cache hit:
    "AS từng xác minh token còn active cho đúng issuer/audience
     và evidence này vẫn trong khoảng TTL đã duyệt."

Authorization của request:
    "Request này có đúng scope, tenant, object, method, action
     và sender proof tại thời điểm xử lý không?"
```

A token with `scope="orders:read"`, even with 1000 active cache hits, must not access a POST route requiring `SCOPE_orders:write`.

### 15.1. Object-level policy is not token caching

```text
Token:
    active=true
    scope=orders:read
    sub=user-42

Request:
    GET /api/orders/123

Authorization:
    has SCOPE_orders:read?
    Does user-42 own order 123 or have tenant delegation?
```

If the user's membership/owner mapping is removed, cached token status **does not guarantee** permission still exists. You must read/check the authoritative domain authorization source, or cache separately with corresponding SLA/invalidation.

### 15.2. Role/authority mapping policy changes

If today `orders:read` has one interpretation and tomorrow scope permissions change, an old cached principal may still hold `SCOPE_*` mapped under the old policy. Solution: `policyVersion` in the cache namespace and invalidation; do not try to preserve the cache across a security policy deployment change.

### 15.3. Data minimization does not replace proof

If a route requires `cnf` to verify mTLS/DPoP, do not strip `cnf` in the projection and consider “scope matches” sufficient. The section 13 code example **intentionally rejects bound tokens**; for a real bound profile, there must be a separate pipeline retaining metadata and checking request proof.

## 16. Single-flight: preventing multiple concurrent introspections for the same token

When 1,000 requests with the same token T arrive at the RS right when the cache expires, if the implementation does:

```text
if cache miss:
    call AS
    cache result
```

without synchronization, it can generate **1,000 duplicate AS requests**.

Caffeine `Cache.get(key, mappingFunction)` supports atomic per-key computation within **the same cache instance/JVM**, allowing only one thread to execute the loader for the same key during contention.

### 16.1. What single-flight resolves

```mermaid
sequenceDiagram
    participant A as Request A (Token T)
    participant B as Request B (Token T)
    participant C as Request C (Token T)
    participant Cache as Caffeine
    participant AS as Authorization Server

    A->>Cache: get(key T)
    B->>Cache: get(key T)
    C->>Cache: get(key T)
    Cache->>AS: Một introspection in-flight
    AS-->>Cache: verified active response
    Cache-->>A: entry T
    Cache-->>B: entry T
    Cache-->>C: entry T
```

This mechanism reduces duplicate work, does **not** automatically rate-limit requests with **different keys**, and does **not** guarantee cross-pod single-flight.

### 16.2. What about 1,000 different tokens?

```text
Attacker sends T1...T1000, each unique.
Cache hit ratio ~0, no same-key coalescing.
=> AS still sees many introspection calls.
```

Pre-auth request size/rate limits, per-AS/RS caller concurrency quotas, timeouts, bounded retries, AS fairness, and admission control are needed. **Do not skip token verification** during overload.

### 16.3. In a multi-pod deployment

Local Caffeine only single-flights **per pod**. With 10 pods, the same token can cause up to 10 concurrent AS introspections when cold. A distributed lease/lock can reduce duplicate requests but increases complexity and failure modes. Do not use a distributed lock without timeout/owner fencing; when the lock service fails, **do not** fall back to accept.

## 17. Load shedding, timeout, retry, and circuit breaker

A positive cache can help when the AS is slow, **but must not mask an outage with stale active past TTL**.

Necessary controls:

- Bounded HTTP connect/read deadlines.
- Connection pool and max in-flight introspection.
- Retry budget, exponential backoff/jitter if appropriate for the AS error contract.
- Circuit breaker/throttling so you do not push additional load when the AS is overloaded.
- Same-key single-flight to reduce duplicate lookups.
- Gateway/RS rate limits for token spraying.
- AS per-RS caller quota/fair-share.
- Metrics for cache miss, in-flight, AS p95/p99, and fail-open audit.

### 17.1. Do not retry `active:false`

Verified inactive is a verdict, not a timeout. Retrying each inactive token multiple times amplifies load during token spraying.

### 17.2. Do not cache `503` as `active:true` or `active:false`

```text
AS timeout / HTTP 503:
    if fresh positive cache and policy permits:
        serve within its existing TTL (not extended).
    else:
        fail closed; return configured temporary error.

Never:
    extend TTL by 5 minutes because AS is down.
    synthesize principal with SCOPE_orders:read.
    convert AS outage to "active:false" negative cache forever.
```

### 17.3. A circuit breaker must not replace the token verifier

A circuit breaker can only decide **whether to attempt calling the AS right now** or “dependency unavailable”; it has no authority to return `active:true`. A healthy circuit also does not prove a token is active.

### 17.4. Return codes per API contract

| Scenario | Meaning | RS behavior |
| --- | --- | --- |
| `active:false` from AS | Token verified inactive | 401/`invalid_token` when appropriate |
| `active:true` with right context but missing scope | Authenticated, missing permission | 403/`insufficient_scope` when appropriate |
| Wrong audience/issuer | Token invalid for RS | Reject authentication |
| HTTP 429/503/timeout from AS | Unable to verify token | Fail closed; temporary error if custom handler supports it |
| Fresh cache hit, `exp` remaining, policy matches | Active evidence still within TTL | Continue authorization |
| Cache expired, AS unavailable | No fresh evidence | Do not grant permission |
| TLS trust mismatch | AS connection untrusted | Do not fall back to HTTP or another host |

**A 503 status code from the Resource Server is not guaranteed by default for all introspection errors in every Spring Security version**; you must write exception translation and test the appropriate HTTP response. Do not do so by letting the request enter the business handler.

## 18. Multi-issuer, multi-tenant, and caller-specific introspection

An opaque token does not necessarily contain a parseable issuer. An RS can serve multiple ASs, but choosing the AS must be based on **server-side trusted routing/registry**.

### 18.1. Route-based trust example

```text
/api/orders/**  -> AS A, rsCaller orders-rs, aud orders-api
/api/billing/** -> AS B, rsCaller billing-rs, aud billing-api
```

You can use SecurityFilterChains or AuthenticationManagerResolver per server-controlled route. Do not take `X-Issuer` or `X-Introspection-URI` supplied by the client and send the raw token and client secret to the new endpoint.

### 18.2. The AS may return metadata per RS caller

Even for the same token T, the AS may restrict `scope`, `sub`, or other attributes based on caller A/B's authorization. The cache key must distinguish **the authenticated RS caller** to avoid leaking metadata cross-service.

### 18.3. Tenant isolation

Tenant can be a domain attribute that varies by request/resource, not necessarily determined solely from the token. If caching shared token validity in an RS and using it across multiple tenants, **do not** cache a tenant A access decision as tenant B permission. Tenant/object policy must be checked separately; if caching projections per tenant, the key must bind the trusted tenant context and policy.

## 19. Sender-constrained tokens on cache hit

### 19.1. mTLS certificate-bound opaque token

The AS may return:

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {"x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"}
}
```

The cache may keep `cnf.x5t#S256` for the RS to compare against **the current request's verified TLS client certificate**. If the certificate differs, deny even when `active:true` is still fresh.

### 19.2. DPoP-bound opaque token

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "cnf": {"jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT"}
}
```

Every request must verify signature, key thumbprint, `htm`, `htu`, `iat`, `jti` replay prevention, `ath` access-token hash, and nonce if required by the profile. A cached `active:true` verdict **does not** prove the new request's proof.

### 19.3. `introspect(String token)` lacks request context

Spring `OpaqueTokenIntrospector` receives only the token string, not the certificate/DPoP header by default. Therefore token caching and the proof verifier must **be coordinated in the request pipeline**. Do not put `proof_verified=true` in the cached principal without a current proof.

### 19.4. Gateway TLS termination

If TLS terminates at the gateway, only trust client certificate assertions from an authenticated gateway/mesh over a protected hop; any public `X-Client-Cert` must be sanitized. Do not cache a client-supplied header as binding evidence.

## 20. How to set HTTP Cache-Control?

A common point of confusion: **RFC 7662 allows an RS to consider caching introspection results according to policy**, whereas HTTP caching semantics (`Cache-Control`, `no-store`, `private`, `max-age`) can constrain response storage in proxies/HTTP caches.

- `Cache-Control: no-store` states that HTTP caches must not store the response as a normal HTTP cache; do not automatically ignore it just because application code uses Caffeine.
- If the AS contract **forbids storing introspection metadata**, do not build an application cache against the contract.
- If the AS allows the RS to hold a short-lived verified result, there must be a **clear policy** separating the authorized RS in-process evidence cache from HTTP intermediaries; carefully review HTTP cache directives and data handling requirements.
- Do not let CDNs/shared proxies cache introspection JSON by raw token URL/query, or serve the response to another RS caller.
- The HTTP `max-age` header must not be used to extend a cached result past `exp`/revocation SLA.
- When the contract is unclear, choose **not to cache**, verify with the AS, and work with the AS owner to establish the caching policy.

### 20.1. Token in POST form and intermediaries

Even though the request uses POST, HTTP traffic may be logged by WAFs, reverse proxies, service meshes, or APMs. The `token` form parameter and caller credentials must be masked. Do not assume “internal only” is sufficient protection.

### 20.2. Do not treat `Cache-Control` as revocation push

A `max-age=5` only describes freshness for appropriate caching; the AS can still revoke the token before 5 seconds. If immediate revocation is required, invalidation/consistency design is needed, not just HTTP headers.

## 21. Unit testing cache lifetime before testing Spring

When implementing security caching, test **the formula and timestamps** independently before testing Spring filters.

### 21.1. Boundary cases to include

| Assumption | Maximum allowed TTL | Reason |
| --- | ---: | --- |
| Max TTL 5s, 900s left to exp, margin 1s | 5s | RS limit is tightest |
| Max TTL 30s, 4s left to exp, margin 1s | 3s | Must not exceed exp |
| Max TTL 30s, 1s left to exp, margin 1s | 0s | Do not cache |
| Max TTL 5s, exp equals now | 0s | Token expired |
| Max TTL 5s, exp in the past | 0s | Do not cache |
| AS grants 2s TTL, RS allows 5s | 2s | AS contract is tighter |
| Risk max TTL 0s | 0s | Route requires fresh AS check |
| `exp` missing, contract requires exp | Reject | No evidence per policy |
| `exp` missing, AS policy allows | 0s if no-cache chosen | Do not infer infinite token |
| Cache hit after `cacheUntil` | Fresh introspection or fail closed | Do not use stale active |
| Token `exp` before `cacheUntil` due to bug | Reject | Absolute expiry guard |
| Clock jumps backward | Do not extend expiry on anomalous wall clock | Clock health + monotonic TTL |
| Token revoked after cache insert | Remaining cache TTL may be stale | Measure/test revocation SLA |

### 21.2. Java: pure TTL calculation function

Extracting the TTL policy into an easily unit-testable function helps reduce future bugs.

```java
import java.time.Duration;
import java.time.Instant;

static Duration positiveTtl(
        Instant now,
        Instant exp,
        Duration maxTtl,
        Duration safetyMargin) {

    if (now == null || exp == null || maxTtl == null
            || safetyMargin == null
            || maxTtl.isNegative()
            || safetyMargin.isNegative()) {
        throw new IllegalArgumentException("Invalid cache policy");
    }

    Duration timeToExpiryMinusMargin =
        Duration.between(now, exp).minus(safetyMargin);

    if (timeToExpiryMinusMargin.isZero()
            || timeToExpiryMinusMargin.isNegative()) {
        return Duration.ZERO;
    }
    return maxTtl.compareTo(timeToExpiryMinusMargin) <= 0
        ? maxTtl : timeToExpiryMinusMargin;
}
```

**Note:** this is an illustrative utility and does not include AS-specific TTL, per-route varying risk TTL, or malformed `exp` schema checks. When integrating, pass **the minimum of the valid limits** into `maxTtl`. Do not accept negative limits and do not round minutes in ways that push TTL past expiry.

### 21.3. JUnit boundary tests

```java
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ActiveTtlPolicyTest {
    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    @Test
    void respectsMaxTtlWhenTokenLongLived() {
        assertEquals(
            Duration.ofSeconds(5),
            positiveTtl(NOW, NOW.plusSeconds(900),
                Duration.ofSeconds(5), Duration.ofSeconds(1)));
    }

    @Test
    void shortensTtlNearTokenExpiry() {
        assertEquals(
            Duration.ofSeconds(3),
            positiveTtl(NOW, NOW.plusSeconds(4),
                Duration.ofSeconds(30), Duration.ofSeconds(1)));
    }

    @Test
    void doesNotCacheAfterExpiryBoundary() {
        assertEquals(
            Duration.ZERO,
            positiveTtl(NOW, NOW,
                Duration.ofSeconds(30), Duration.ofSeconds(1)));
    }

    @Test
    void doesNotCacheWithinMargin() {
        assertEquals(
            Duration.ZERO,
            positiveTtl(NOW, NOW.plusMillis(900),
                Duration.ofSeconds(30), Duration.ofSeconds(1)));
    }
}
```

Place the utility and test in the same class/package or add static imports per the project. This is code illustrating the TTL policy, not a class already built/compiled in the workspace.

## 22. Unit testing the cache decorator with a synthetic principal

The most important unit test for positive caching: **two introspections of the same token, in the same context and within the unexpired TTL, result in only one AS delegate invocation**.

### 22.1. Fixed clock fixture

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class CachedActiveOrdersIntrospectorTest {

    static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    static OAuth2AuthenticatedPrincipal active() {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "subject-42",
            Map.of(
                "iss", "https://auth.example.test",
                "aud", List.of("orders-api"),
                "exp", NOW.plusSeconds(300),
                "scope", "orders:read",
                "sub", "subject-42"),
            List.of());
    }

    static CachedActiveOrdersIntrospector wrapper(
            OpaqueTokenIntrospector delegate) {
        byte[] syntheticCacheKey = new byte[32];
        java.util.Arrays.fill(syntheticCacheKey, (byte) 7);
        // TEST ONLY. Production secret must be random and protected.
        return new CachedActiveOrdersIntrospector(
            delegate,
            Clock.fixed(NOW, ZoneOffset.UTC),
            "https://auth.example.test", "orders-api",
            "orders-rs", "test-policy-v1",
            Duration.ofSeconds(5), Duration.ofSeconds(1),
            100L, syntheticCacheKey);
    }

    @Test
    void twoCallsShareFreshActiveEvidence() {
        AtomicInteger calls = new AtomicInteger();
        OpaqueTokenIntrospector delegate = token -> {
            calls.incrementAndGet();
            return active();
        };

        var cache = wrapper(delegate);
        assertNotNull(cache.introspect("synthetic-token-T"));
        assertNotNull(cache.introspect("synthetic-token-T"));

        assertEquals(1, calls.get());
    }

    @Test
    void differentTokensDoNotShareAnEntry() {
        AtomicInteger calls = new AtomicInteger();
        var cache = wrapper(token -> {
            calls.incrementAndGet();
            return active();
        });

        cache.introspect("synthetic-token-A");
        cache.introspect("synthetic-token-B");
        assertEquals(2, calls.get());
    }

    @Test
    void invalidAudienceIsNotCachedAsActive() {
        AtomicInteger calls = new AtomicInteger();
        var badPrincipal = new DefaultOAuth2AuthenticatedPrincipal(
            "subject-42",
            Map.of(
                "iss", "https://auth.example.test",
                "aud", List.of("billing-api"),
                "exp", NOW.plusSeconds(300),
                "scope", "orders:read",
                "sub", "subject-42"),
            List.of());

        var cache = wrapper(token -> {
            calls.incrementAndGet();
            return badPrincipal;
        });

        assertThrows(BadOpaqueTokenException.class, () ->
            cache.introspect("synthetic-token-A"));
        assertThrows(BadOpaqueTokenException.class, () ->
            cache.introspect("synthetic-token-A"));
        assertEquals(2, calls.get()); // lỗi không tạo active entry
    }
}
```

**Unit test limitation:** `token -> active()` assumes the delegate has already verified the token, so it does not test RFC 7662 HTTP, AS caller identity, `active:false` parsing, or TLS. AS contract tests in section 23 are required. The synthetic test HMAC key is **not** a template for a production secret.

### 22.2. Testing clock advance and stale cache

To test `cacheUntil`, use a controllable `Clock` in unit tests (test-only), alongside a Caffeine ticker or wall-clock guard:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;

final class MutableTestClock extends Clock {
    private Instant now;

    MutableTestClock(Instant start) {
        this.now = start;
    }

    void advance(Duration delta) {
        this.now = this.now.plus(delta);
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return this; // TEST ONLY, không phải general-purpose Clock.
    }

    @Override
    public Instant instant() {
        return now;
    }
}
```

Assertion pattern:

```text
Given AS returned active at t0, cacheUntil=t0+5s
When fixed/test clock moves to t0+6s
Then cached active must not be returned without a new AS verdict.
If AS is unavailable, protected request must not succeed.
```

When using a separate Caffeine ticker to control tests, do not confuse **time-to-evict** with **token absolute expiry**; both require guards. A test that simply waits with `Thread.sleep(6000)` is slow, flaky, and insufficient to prove boundaries.

## 23. HTTP integration test: a cache miss must actually introspect

Unit tests do not prove that the Spring HTTP client sends the token properly to the AS. Use WireMock/MockWebServer or an isolated test AS to simulate RFC 7662.

### 23.1. Verify the request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.test.example.test
Authorization: Basic <SYNTHETIC_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_SYNTHETIC_TOKEN>
```

Must confirm:

1. URI comes from trusted config, not from token/query/header.
2. RS caller authentication follows the AS contract; the credential is not the API client's Bearer token.
3. POST form, not passing the token in the URL query.
4. HTTPS, trusted CA/hostname verification, and redirect policy.
5. HTTP 200 + `active:true` with valid metadata → positive cache if TTL permits.
6. HTTP 200 + `active:false` → do not create an authenticated principal.
7. HTTP 401 due to invalid RS caller credentials → do not authoritatively infer the token is inactive.
8. HTTP 429/503, timeout, and malformed response → no positive entry.
9. Wrong token scope/audience/exp → no positive entry for Orders.
10. Request/response logs do not contain the raw token, secret, or full profile.

### 23.2. Test AS active response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"iss":"https://auth.example.test","aud":["orders-api"],"scope":"orders:read","exp":1893456900,"sub":"subject-42"}
```

### 23.3. Test AS inactive response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

### 23.4. AS overloaded response

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

AS overload **is not `active:false`**. If cache miss, deny/unavailable; if fresh positive evidence is permitted for use, do not extend its TTL based on this error.

### 23.5. AS response without `exp`

In the Orders contract used in section 13's code, the token is rejected before caching. Another contract may allow a one-time token **without positive-caching** when `exp` is missing. Tests must reflect the contract clearly and not fabricate `exp`.

## 24. Spring MVC/MockMvc: prove the cache does not bypass scope

With Spring Security Servlet, use HTTP tests going through `BearerTokenAuthenticationFilter`, not just bean tests.

```java
// PSEUDOCODE: cần MockMvc với Spring Security filters,
// AS test stub, Orders controller, business policy fixtures.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-write-token"))
    .andExpect(status().isOk());
```

**Important:** scope denial must be verified for the right cause. A 403 on POST can be caused by CSRF when the app has CSRF protection enabled, or by object ownership. To test `insufficient_scope`, use fixtures with an active token, valid aud/exp, proper CSRF, and an object policy that does not block beforehand.

### 24.1. `@WithMockUser` does not test caching

`@WithMockUser` pre-populates an authentication context in tests; it can **bypass token introspection completely**. To prove `Cache.get` is called and AS calls drop, tests must include `Authorization: Bearer ...`, a test AS server, and request/latency counters.

### 24.2. Test multiple filter chains

If `securityMatcher("/api/orders/**")` only protects Orders, every other route needs an appropriate chain. Tests must not have a broad `permitAll` chain catching first and preventing cached introspection logic from running.

### 24.3. Do not return the cached principal in the response

A controller should not echo the full `OAuth2AuthenticatedPrincipal.getAttributes()` because it can expose `sub`, audience, and scope/tenant metadata. Use a business DTO per authorization policy.

## 25. Testing infrastructure failures, revocation, and response semantics

Do not evaluate cache safety solely by hit ratio. Negative and chaos scenarios must be tested:

| Failure | Required outcome |
| --- | --- |
| AS returns `active:false` after revocation | Do not create a new active cache entry; deny |
| Token revoked while entry still has TTL | Record enforcement lag per policy; do not extend TTL |
| Token revoked, cache TTL expired | Re-introspect, deny once AS is updated |
| AS replica stale after revocation | Detect via end-to-end tests/metrics |
| AS timeout, cache miss | Do not grant permission |
| AS timeout, fresh active cache hit | Use only within approved TTL, still run authorization |
| AS timeout, cache expired | Do not use stale active |
| AS HTTP 429/503 | Do not record a positive/negative token verdict |
| AS returns string `"true"` for `active` | Reject schema |
| AS returns HTTP 200 missing `active` | Reject |
| Invalid HMAC secret | Fail startup/key generation; do not turn raw token into key |
| Cache backend unavailable | Fail closed or call AS directly within deadline, do not grant fake |
| Caffeine eviction delay | Absolute `now < exp/cacheUntil` guard still rejects |
| Policy version changes | Old-version cache is not used |
| RS caller credential rotates | Old credential retired on time, projection not reused |
| Clock skew exceeds margin | Detected by security monitors/tests |
| Wrong mTLS/DPoP proof on cache hit | Request is still rejected |
| Valid OAuth scope but wrong order tenant | Business authorization still denies |

### 25.1. No default “stale-while-revalidate” for authorization

For public CDN content, serving stale may be acceptable. For an **active token verdict**, a “stale-while-revalidate” pattern for protected APIs is usually **inappropriate** because it can let a revoked token through. Only an explicit security policy and an approved risk model can consider exceptions; the example in this lesson **does not allow serving stale**.

### 25.2. Negative cache when `active:false`

This is a positive-cache lesson, but if a negative cache exists, ensure it **does not corrupt semantics**: `active:false` may be cached briefly and boundedly per AS contract; `503` is not `active:false`. Nearly infinite garbage tokens can turn a negative cache into a memory DoS vector.

## 26. Performance testing: cache hit ratio is not the only metric

### 26.1. Important metrics

- AS introspection QPS before/after caching.
- Positive cache hit/miss, eviction, size, and TTL distribution.
- AS p50/p95/p99 latency, timeout/error rate.
- RS p50/p95/p99 latency (route-specific).
- Number of in-flight introspections and cache-key contention.
- AS caller credential auth failures, 429/5xx.
- Rate of rejected wrong audience/issuer/expired/schema.
- End-to-end revocation enforcement lag by resource/region.
- DPoP/mTLS proof failures do not drop after enabling caching.
- JVM heap usage/GC pressure from cache values.
- CPU overhead of HMAC keying, JSON normalization, and policy validation.

### 26.2. Understanding hit ratio properly

```text
1000 requests/s
800 safe positive-cache hits/s
200 misses/s

Approximate AS calls/s after cache ≈ 200,
assuming no retries, no other RS instances and no background refresh.
```

This is an **illustrative estimate**, not a real measurement. If 10 pods are all cold or the delegate retries, AS load can be higher.

### 26.3. High hit ratio but broken security

A cache storing `active:true` for one hour can achieve a 99.9% hit ratio while keeping revoked tokens alive far too long. **Do not optimize hit ratio by abandoning TTL/revocation requirements.**

### 26.4. Cache values and the privacy budget

AS responses contain PII. Retaining more fields and entries increases the exposure surface in heap snapshots, support dumps, and distributed cache backups. Calculate the memory budget/retention, not only the entry count.

## 27. Multi-region/distributed cache: latency and trust boundaries

### 27.1. Local cache vs shared Redis

| Architecture | Advantages | Risks / conditions |
| --- | --- | --- |
| **Local Caffeine per RS instance** | Fastest cache hit, no network, easy TTL | Duplicate misses across pods, harder invalidation |
| **Shared Redis / distributed cache** | Can reduce duplicate AS calls, centralized invalidation | Network dependence, credentials/data at rest, tenant isolation |
| **Hybrid local + distributed** | Good latency + shared metadata | Two TTL layers, complex consistency/invalidation |
| **No positive cache** | Fresh AS check per request, smaller revocation lag if AS is consistent | Stronger dependence on AS QPS/latency/availability |

With a distributed cache, encryption at rest/in transit, RBAC, namespaces, key rotation, deletion, and retention policies are mandatory. **The HMAC key does not automatically encrypt cached values**; if values contain PII, separate controls are needed.

### 27.2. TTL must not be refreshed when one pod reads from another

A common bug:

```text
Pod A caches active at t0, absolute deadline t0+5s.
Pod B reads at t0+4s and sets its own TTL to 5s.
=> Evidence now lives until t0+9s (WRONG).
```

When using multi-level caches, preserve the **absolute `cacheUntil`** from the original introspection; other layers may only use remaining TTL = `cacheUntil-now`. Do not reset from 5 seconds on each hop.

### 27.3. Invalidation events can be lost/out-of-order

The AS may publish a “revoked T” event. The RS invalidates the HMAC-keyed entry if the event→cache key mapping is trusted and matches the token ID/context. However:
- event delivery may be delayed/lost/duplicated;
- RS instances/regions may not have received it yet;
- grant revocation can affect multiple access tokens;
- old/new token rotations occur close together;
- cache eviction does not replace AS state consistency.

Therefore, **TTL is needed as an independent safety bound**, rather than relying solely on the event bus.

### 27.4. Cross-region failover

If one region uses a stale AS read replica, cache hit/miss behavior can differ from another region. Test revoking at the authoritative source, then send the token to each RS region and measure when they reject. Do not claim “global immediate revocation” without evidence.

## 28. Privacy, logging, and secret management

### 28.1. Greatest danger: token leakage through observability

Do not log:

- Raw `Authorization: Bearer` header.
- `token=...` in the introspection POST form body.
- AS `Authorization: Basic` caller credential.
- Raw opaque token as a Redis key, trace span attribute, or error message.
- `sub`, `jti`, email, DPoP `jti`, or HMAC token fingerprint as metric labels.
- Full `OAuth2AuthenticatedPrincipal` on cache miss/hit.
- Full AS introspection JSON without passing through a field allowlist.

### 28.2. Safe logging

```json
{
  "event": "oauth.introspection_cache",
  "service": "orders-rs",
  "route_group": "orders-read",
  "outcome": "positive_hit",
  "as_alias": "auth-prod",
  "policy_version": "v7",
  "request_id": "req-782"
}
```

Outcome reason enums can include `positive_hit`, `positive_miss`, `inactive`, `wrong_audience`, `expired`, `as_timeout`, `as_429`, `cache_error`. Do not attach token/subject IDs to distinguish requests.

### 28.3. Secret rotation and cache clearing

The cache HMAC key is a separate secret. When rotating:
- Old keys may not map to new keys; flush old entries or use governed bounded dual-read if truly necessary.
- Do not fall back to `SHA256(raw_token)` or raw token keys to avoid misses.
- Do not use the RS client secret as the HMAC key when rotation could compromise secret data or unexpectedly extend permissions.
- When rotating AS caller credentials, ensure every RS instance has switched before retiring the old credential; cache hits can **mask a pod still using the old caller credential**. Test cache misses per instance to verify the new AS caller works.

### 28.4. Do not separate caching from authentication auditing

On a positive cache hit, the RS may not call the AS on that request. Security audits must record **cached evidence** and the policy version sufficiently for investigation, without storing the raw token. AS audits see only cache misses and cannot assume every API request was introspected.

## 29. Matrix of 80 active-response cache test scenarios

The items below are **test cases to implement**, not claims that they have already run automatically. Each ID should have a test name, evidence, owner, and result in CI/staging.

| # | Test scenario | Required outcome |
| ---: | --- | --- |
| 1 | AS HTTP 200 + `active:true` with valid context | May create positive entry |
| 2 | AS HTTP 200 + `active:false` | Must not create positive entry |
| 3 | AS HTTP 200 missing `active` | Reject protocol |
| 4 | AS `active:"true"` as String | Reject, do not coerce to bool |
| 5 | AS returns malformed JSON | Must not create active entry |
| 6 | AS HTTP 401 due to invalid RS caller credential | Do not grant permission; alert caller auth |
| 7 | AS HTTP 403 because caller is unauthorized to introspect | Do not leak metadata; fail closed |
| 8 | AS HTTP 429 | Do not cache as active/inactive |
| 9 | AS HTTP 503 | Do not create fake verdict |
| 10 | AS timeout | Do not create fake cached principal |
| 11 | AS TLS hostname mismatch | Do not send secret to untrusted peer |
| 12 | AS redirect to unknown host | Do not send raw token/caller secret |
| 13 | Correct token issuer | Continue if other metadata passes |
| 14 | Wrong token issuer | Reject; no positive cache for RS |
| 15 | `iss` missing when required by contract | Reject |
| 16 | Token audience contains Orders | Continue |
| 17 | Token audience has only Billing | Reject before caching |
| 18 | `aud` has wrong type | Reject |
| 19 | `exp` is a future Instant | Compute TTL correctly |
| 20 | `exp` is future Unix seconds | Normalize unit correctly |
| 21 | `exp` is Unix milliseconds used as seconds | Test catches wrong unit |
| 22 | `exp` missing in Orders contract | Reject / no positive cache |
| 23 | `exp` equals `now` | Reject/token expired |
| 24 | `exp` before now | Reject/token expired |
| 25 | `exp` 4s left, margin 1s, max TTL 30s | Cache at most 3s |
| 26 | `exp` 1s left, margin 1s | TTL 0, no positive caching |
| 27 | `exp` 900s left, max TTL 5s | TTL 5s |
| 28 | AS cache limit 2s, RS max 5s | Max TTL 2s |
| 29 | Risk policy max TTL 0 | Do not positive-cache |
| 30 | Negative/invalid max TTL config | Startup validation rejects |
| 31 | Cache entry within TTL, future exp | Cache hit may be used |
| 32 | Cache entry past `cacheUntil` | Do not use stale |
| 33 | Cache entry within TTL but `exp` passed | Do not use |
| 34 | Clock jumps backward | Do not extend token expiry against policy |
| 35 | Clock skew exceeds margin | Alert/test fails; improve sync |
| 36 | Cache read frequently | Do not reset sliding TTL |
| 37 | Token used at two different resources | Separate cache namespaces |
| 38 | Same token string at two issuers | No cross-issuer hit |
| 39 | RS callers A and B have different metadata projections | Do not share cache entry |
| 40 | Policy version v7 → v8 | Do not reuse v7 authority |
| 41 | Scope `orders:read` | Map `SCOPE_orders:read` |
| 42 | Scope `orders:reader` | Do not map to read |
| 43 | Scope `payroll:admin` at Orders | Do not grant Payroll authority |
| 44 | Delegate returns `ROLE_ADMIN` outside policy | Do not copy privilege |
| 45 | Token has right scope but wrong tenant | Domain authorization denies |
| 46 | Token has right scope but wrong owner | Domain authorization denies |
| 47 | Read token calls POST requiring write | 403 insufficient scope even on cache hit |
| 48 | Token loses permission under new domain policy | Authorization checks current policy |
| 49 | Token revoked immediately after cache insert | Measure stale window per SLA |
| 50 | Token revoked and cache expired | AS active=false → deny |
| 51 | AS replica stale after revocation | Test records end-to-end lag |
| 52 | AS revocation event lost | TTL still limits exposure |
| 53 | Duplicate AS revocation event | Invalidation is idempotent |
| 54 | Distributed cache copies entry to another pod | Do not reset absolute `cacheUntil` |
| 55 | Cache memory capacity exceeds bound | Eviction operates |
| 56 | Attacker sends many random tokens | Rate/inflight limits protect AS |
| 57 | 100 requests with same token on one pod | Single-flight reduces duplicate AS calls |
| 58 | N pods same token cold cache | Measure duplicate AS calls across pods |
| 59 | Cache-key HMAC secret wrong length | Fail fast, do not use raw token key |
| 60 | Cache key contains raw token | Privacy test fails |
| 61 | Cache entry stores raw Authorization header | Privacy test fails |
| 62 | Cache value contains unnecessary full AS PII | Projection policy test fails |
| 63 | Raw token in logs/traces | Secret redaction test fails |
| 64 | Token hash/HMAC fingerprint as metric label | Privacy/cardinality test fails |
| 65 | Cache backend unavailable, AS reachable | AS fallback within deadline if designed |
| 66 | Cache backend unavailable, AS unreachable | Do not grant permission |
| 67 | Fresh cache hit while AS is down | Use only within TTL/policy, do not extend |
| 68 | Cache expired and AS down | Deny/unavailable |
| 69 | AS Retry-After 429 | Bounded backoff within deadline |
| 70 | AS active false retried repeatedly | Test prevents retry amplification |
| 71 | mTLS token active but different cert | Request binding rejects |
| 72 | mTLS token active, cert missing | Bound route rejects |
| 73 | DPoP token active but proof missing | Bound route rejects |
| 74 | DPoP proof wrong `ath` | Reject even on cache hit |
| 75 | DPoP `jti` replay across pods | Replay check rejects |
| 76 | Client spoofs `X-Client-Cert` | Do not trust public header |
| 77 | Client supplies `X-Introspection-URI` | No SSRF/token exfiltration |
| 78 | `@WithMockUser` passes but Bearer filter is wrong | HTTP integration catches it |
| 79 | Spring Security/Caffeine upgrade changes API/TTL behavior | Regression tests catch it |
| 80 | Emergency revocation incident needs multi-region cache purge | Runbook and telemetry confirm completion |

### 29.1. Test coverage needs multiple layers

- **Unit TTL policy:** time boundaries, no sliding TTL, seconds/milliseconds, invalid config.
- **Unit decorator:** cache hit/miss, fixed clock, HMAC key namespace, negative exceptions not cached, scope projection.
- **AS contract integration:** RFC 7662 HTTP POST, caller credentials, active true/false, schema, TLS, response cache policy.
- **Spring MVC/E2E:** real Bearer filter, 401/403, chain ordering, method/object authorization.
- **Concurrent/load:** duplicate tokens, random token spraying, AS retry budget, max entries, cross-pod cold cache.
- **Chaos/revocation:** AS DB/replica lag, regional outages, lost invalidation events, revocation enforcement lag.
- **Privacy/security:** raw tokens and PII do not enter logs, metrics, cache keys, snapshots, or traces.
- **Sender proof:** mTLS/DPoP request validation still runs on every cache hit.

## 30. Given–When–Then for positive caching

```gherkin
Feature: Cache verified active token introspection response an toàn

  Scenario: Cache active response trong TTL
    Given AS xác nhận token T active cho orders-api
    And T có issuer đúng và exp còn 15 phút
    And RS cấu hình positive TTL 5 giây
    When client gửi T hai lần trong 5 giây
    Then AS chỉ cần được gọi một lần trên cùng cache instance
    And cả hai request vẫn phải qua scope và object authorization

  Scenario: Không cache inactive response như active
    Given AS trả HTTP 200 với {"active": false}
    When RS introspect token T
    Then RS từ chối token
    And không có positive cache entry cho T

  Scenario: TTL không vượt expiry
    Given T được AS xác minh active
    And T còn 4 giây trước exp
    And RS safety margin là 1 giây
    And RS max positive TTL là 30 giây
    When RS cache active evidence
    Then cache lifetime không vượt 3 giây

  Scenario: Revoke sớm có cửa sổ stale giới hạn
    Given T vừa được AS xác minh active và cache trong 5 giây
    When AS revoke T ngay sau đó
    Then hệ thống ghi nhận revocation enforcement lag
    And RS không phục vụ cached evidence sau cacheUntil
    And lần introspection mới sau revoke trả inactive

  Scenario: AS down và cache hết hạn
    Given T từng được cache active nhưng entry đã hết TTL
    And AS HTTP 503
    When client dùng lại T
    Then RS không tạo authenticated principal
    And business handler không chạy

  Scenario: AS down nhưng evidence vẫn fresh
    Given T có positive cache entry còn trong TTL policy
    And T chưa qua exp
    And AS đang unreachable
    When client dùng lại T
    Then RS chỉ có thể dùng fresh evidence trong TTL hiện tại
    And RS vẫn kiểm scope, tenant và object ownership

  Scenario: Cache không dùng lẫn issuer
    Given AS A và AS B có trust contexts khác nhau
    And một token string trùng nhau xuất hiện ở cả hai contexts
    When RS của AS B xác minh token
    Then RS không dùng active entry thuộc AS A

  Scenario: Cache không gia hạn khi đọc liên tục
    Given T có cacheUntil tại 10:00:05
    When T được đọc liên tục trước 10:00:05
    Then cacheUntil vẫn là 10:00:05
    And request lúc 10:00:06 cần evidence mới

  Scenario: DPoP proof vẫn được kiểm mỗi request
    Given T active cache hit với cnf.jkt đã xác minh
    And DPoP proof trên request mới có ath sai
    When RS xử lý request
    Then request bị từ chối dù token metadata còn fresh

  Scenario: Token bị chặn theo object policy dù cache hit
    Given T active có scope orders:read
    And T có positive cache entry hợp lệ
    And order 123 thuộc tenant khác
    When client đọc order 123
    Then object authorization từ chối

  Scenario: Cache không làm lộ credentials
    Given RS có HMAC key riêng để tạo cache key
    When T được cache rồi truy xuất
    Then cache key và logs không chứa raw bearer token
    And cache value không chứa RS caller secret
```

Gherkin is a **behavioral specification**; fixtures, an AS stub, a clock/ticker test harness, and assertions are still needed to make it an executable test.

## 31. Case study: Orders, Billing, and Reports sharing an AS

**Architectural assumptions:**

- AS at `https://auth.example.test` verifies opaque access tokens via RFC 7662.
- Orders API has `aud=orders-api`, scopes `orders:read/orders:write`.
- Billing API has `aud=billing-api`, scopes `payments:read/payments:approve`, and mTLS-bound tokens.
- Reports API has `aud=reports-api`, scope `reports:read`, Client Credentials flow.
- Each RS has **separate introspection caller credentials**; the AS may return only metadata appropriate to the caller.
- The AS can revoke tokens before `exp`. Resource Servers run across multiple pods/regions.

### 31.1. Three different illustrative configurations

| RS | Illustrative max positive TTL | Context key | Additional checks |
| --- | --- | --- | --- |
| Orders | 5s | issuer + orders-rs + orders-api + policy v7 | Order owner/tenant |
| Billing | 0–2s depending on security risk | issuer + billing-rs + billing-api + policy v12 | mTLS cert proof per request, transaction policy |
| Reports | 10s if revocation SLA allows | issuer + reports-rs + reports-api + policy v3 | Workload identity/quota |

These TTLs are **assumptions for explanation**, not blanket recommendations for every production system.

### 31.2. Scenario A — Valid Orders cache hit

A client sends an Orders token with `scope=orders:read`, and the AS returns active true with a future `exp`. Orders caches for 5 seconds, using an HMAC cache key and the Orders trust context. A second request within the TTL **does not need to call the AS**, yet the `hasAuthority("SCOPE_orders:read")` route check and order tenant policy still run.

### 31.3. Scenario B — Billing token used at Orders

A Billing token is active and holds powerful Billing scopes. If Orders used the cached `active:true` verdict from Billing without checking `aud`, that would be **cross-resource token substitution**. Separate cache namespaces and verify audience before creating the principal.

### 31.4. Scenario C — Billing cache hit but wrong certificate

Billing has cached valid `cnf.x5t#S256` metadata. A later request uses a different certificate. **Do not** accept merely because `active:true` is still cached. Verify certificate binding on every request.

### 31.5. Scenario D — Reports token revoked and stale AS replica

Reports uses a 10s cache. The AS revokes the token; after 10s the RS has a cache miss, but the AS replica is still stale and returns active true. The RS caches the wrong verdict again. Reducing the cache to 5s may not solve it. AS state consistency/invalidation and end-to-end revocation lag measurement are needed.

### 31.6. Scenario E — Token spraying causes 100% cache misses

An attacker sends thousands of random tokens; each token is distinct, so Caffeine misses and single-flight cannot coalesce them. The AS becomes overloaded, potentially dragging down Billing and Reports. Pre-auth admission, per-RS caller fairness, concurrency caps, rate limiting, bounded retries, and AS capacity are needed; **do not disable introspection**.

### 31.7. Scenario F — Policy changes during deployment

Orders gives scope `orders:read` new semantics or changes authority mapping. If the cache key does not carry the policy version, old cached principals could continue granting permissions under the old semantics. Update the version and invalidate, and test on every instance. Do not restart only one pod.

### 31.8. Acceptance criteria for cache rollout

- AS calls actually drop for repeated-token traffic without breaking 401/403 behavior.
- All positive entries have bounded TTL, never past `exp`.
- Active cache entries of one RS/issuer never serve another RS/issuer.
- Wrong issuer/audience/invalid schema is never cached.
- AS outage + expired entry never reaches the handler.
- Revocation enforcement lag fits the risk SLA across all regions.
- mTLS/DPoP proof still runs on cache hits.
- Logs/traces/cache keys never leak bearer tokens or AS caller credentials.

## 32. Positive-cache anti-patterns

| Anti-pattern | Risk | Mitigation |
| --- | --- | --- |
| Check only HTTP 200 and cache active | HTTP 200 can carry `active:false` | Parse boolean `active` |
| Cache tokens without `exp` indefinitely | Revocation/expiry bypass | No-cache or explicit contract |
| Cache with 1-hour TTL for high hit ratio | Large revocation lag | Risk/AS/expiry upper bound |
| Use `expireAfterAccess` and refresh on every hit | Can keep stale active forever | Absolute cacheUntil |
| Cache 503 as `active:true` | Fail-open | Unavailable ≠ verified |
| Cache 503 as `active:false` | False negative/outage masking | Classify errors |
| When AS is down, extend `cacheUntil` | Stale token accepted | Do not extend |
| Reset TTL when copying Redis→local | Evidence outlives deadline | Preserve absolute deadline |
| Cache key is just raw token | Credential leak | HMAC + namespace |
| Use plain token fingerprint as log label | Correlation/privacy leak | Safe reason enums |
| Share one cache across all issuers | Cross-AS confusion | Issuer separation |
| Share caller projections | Metadata leak | RS caller namespace |
| Skip audience validation because AS returned active | Cross-resource substitution | Verify aud |
| Copy delegate's `ROLE_ADMIN` | Privilege elevation | Scoped authority mapping |
| Cache final `ALLOW` for all objects | BOLA/IDOR | Authorization per request |
| Strip `cnf` from cached entry on bound routes | DPoP/mTLS downgrade | Preserve/check proof |
| Treat `cnf` in cache as current proof | Replay bypass | Request-level verification |
| Unbounded cache entry count/size | Memory DoS | Bounds/eviction |
| Unbounded cache misses | Token spraying | Rate/concurrency cap |
| Retry `active:false` repeatedly | AS load amplification | Do not retry inactive |
| Use AS caller secret as HMAC key | Key coupling/rotation issues | Separate cache key secret |
| Enable caching solely via custom property | False assurance | Actual bean + integration test |
| Custom bean injects itself | Circular dependency/wrong wiring | Explicit delegate |
| Use `@WithMockUser` to measure introspection | Skips bearer filter | Real Bearer integration |
| Test POST 403 caused by CSRF and conclude scope deny | False confidence | Verify exact reason |
| Log full cached principal | PII/credential disclosure | Minimal projection |
| Do not measure revocation lag after rollout | Unknown security trade-off | End-to-end telemetry |

## 33. Runbook when enabling/changing positive caching

### 33.1. Before deployment

1. Confirm the AS–RS contract, introspection endpoint/caller authorization, fields, and token profiles.
2. Define resource-by-resource **revocation SLAs**, risk TTLs, and AS caching permissions.
3. Confirm `exp` representation/clock accuracy/safety margin.
4. Choose metadata to cache; drop unnecessary PII/secrets.
5. Design the cache key by issuer, RS, audience, profile, policy version, and HMAC.
6. Decide local vs distributed/hybrid cache, capacity/eviction/invalidation.
7. Ensure independent request-level mTLS/DPoP proof and domain authorization.
8. Confirm AS replica consistency and how to measure revocation propagation.
9. Design timeouts, retry budgets, rate/concurrency guards, and error taxonomy.
10. Review secret manager, HMAC rotation, and logging/metrics privacy.

### 33.2. Unit and integration before rollout

1. Test TTL min/expiry/clock skew; test no sliding expiration.
2. Test active true/false/malformed responses from an AS HTTP stub.
3. Test cache hit/miss for same token and different tokens.
4. Test wrong issuer/audience/scope/policy version.
5. Test AS 401, 429, 503, timeout/TLS, and expired cache.
6. Test Bearer filter + SecurityFilterChain + 401/403.
7. Test token revocation + AS replica lag and cache invalidation.
8. Test Redis/local tier absolute `cacheUntil` when needed.
9. Test mTLS/DPoP proof on cache hit.
10. Test that raw tokens/PII do not appear in logs, traces, or cache keys.

### 33.3. Production canary

1. Enable caching on a subset of RS instances/traffic.
2. Compare p50/p95/p99, AS QPS, cache hit/miss, error rates, and heap usage.
3. Run synthetic active/inactive/wrong-audience tokens.
4. Test short AS outages in test/staging environments or controlled fault injection, without disrupting production arbitrarily.
5. Measure revocation lag per region against acceptance thresholds.
6. Verify pods use the right AS caller secret and HMAC key revisions.
7. Monitor cache entry/eviction counts, cache miss storms, and auth failure taxonomy.
8. Expand rollout only after both security and performance criteria pass.

### 33.4. When an emergency revocation incident occurs

- Authoritatively revoke the token/grant at the AS; do not merely delete a cache entry.
- Invalidate local/distributed caches at the affected RSs using an evidenced mechanism.
- If invalidation cannot be guaranteed, temporarily **disable positive caching or set TTL to 0** on the affected resources (via tested config/deploy).
- Ensure AS replicas/regions have converged and no longer emit active true for the revoked token.
- Test a synthetic token or dedicated test token to confirm the enforcement path; do not put raw victim tokens in logs.
- Do not keep `stale-while-revalidate` for token status.
- Record the incident timeline, affected regions, revocation commit time, deny time, and corrective actions.

### 33.5. Rollback

Rolling back a cache version must never mean opening access: you can revert to **uncached introspection** if the AS has sufficient capacity. If rolling back the binary makes the HMAC secret/caller credentials incompatible, coordinate secret rotation and cache invalidation. Do not serve cached active entries with old code missing audience/expiry validation.

## 34. Implementation checklist

### Token and AS

- [ ] Fixed AS endpoint and proper TLS trust; caller credentials protected.
- [ ] `active` must be boolean true before positive-caching.
- [ ] Wrong issuer/audience/expired/invalid responses do not create positive entries.
- [ ] `exp` has a clear contract; never cache indefinitely.
- [ ] AS read replica lag and revocation SLA are understood/measured.
- [ ] HTTP caching directives and AS caching policy are respected.

### TTL and cache engine

- [ ] Effective TTL is the min of RS, AS, risk, and `exp-now-margin`.
- [ ] `cacheUntil` is an absolute deadline, not refreshed on access.
- [ ] Positive TTL never exceeds `exp`, even under clock drift.
- [ ] Caffeine/Redis max entries/size, eviction, and TTL are all tested.
- [ ] Cache key does not contain raw bearer token; uses a separate HMAC secret.
- [ ] Cache namespace isolates issuer, RS caller, audience/profile/policy.
- [ ] Policy version/secret rotation has an invalidation/rollout plan.
- [ ] Cache misses have concurrency/rate limits.
- [ ] Single-flight is treated as instance-scoped unless distributed coordination exists.

### Authentication and authorization

- [ ] Spring Security Bearer filter uses the custom introspector properly.
- [ ] Scope authorities come only from AS-verified grants + RS allowlist.
- [ ] `SCOPE_*`/route/method checks still run on every request.
- [ ] Tenant/object ownership is still checked independently.
- [ ] mTLS/DPoP proof is not cached as “pass” for subsequent requests.
- [ ] Multi-issuer/tenant/trust boundaries are not collapsed by the cache.

### Resilience, privacy, and operations

- [ ] `active:false` is distinct from AS/transport unavailable.
- [ ] AS 429/503/timeout does not generate fake cached active/inactive.
- [ ] Expired cache + AS outage always fails closed.
- [ ] Metrics exist for AS QPS, p99, cache hit, eviction, and revocation enforcement lag.
- [ ] Logs/traces/metrics contain no raw tokens, HMAC fingerprints, PII, or caller secrets.
- [ ] Fault-injection and E2E tests cover exact 401/403 reasons.
- [ ] Emergency revocation invalidation runbook and rollout rollback plan exist.
- [ ] Regression tests cover Spring Security/Caffeine upgrades.

## 35. Self-check questions

1. Why must the RS call introspection for an opaque token?
2. What does `active:true` prove and what does it **not** prove?
3. How does a positive cache differ from a negative cache and a JWT JWKS cache?
4. Should HTTP 200 + `active:false` be positive-cached?
5. Which field does RFC 7662 require, and is `exp` required?
6. Why can a token active at 10:00:00 still be revoked at 10:00:01?
7. Which bounds should the positive-cache TTL take the minimum of?
8. Why must caching not cross `exp` even if the configured TTL is still long?
9. When `exp` has only 4 seconds left and the margin is 1 second, what is the maximum TTL?
10. Why must the cache key use HMAC instead of the raw token?
11. What privacy/correlation limitations does plain SHA-256 of the token have?
12. Why must issuer/RS caller/audience/policy version appear in the cache key?
13. Why should a client-declared `X-Issuer` not be used to choose the AS/cache namespace?
14. Does a cached `SCOPE_orders:read` grant permission to read every order?
15. When the scope mapping policy changes, what must happen to old cached principals?
16. What risk does sliding TTL/`expireAfterAccess` pose to an active verdict?
17. Caffeine uses a monotonic ticker, so why is checking `now < exp` still necessary?
18. If the AS returns `active:true` without `exp`, when is caching allowed?
19. How does AS HTTP 503 differ from `active:false`?
20. Why must an AS outage never synthesize a fake successful `Authentication`?
21. When a cache entry's TTL expires while the AS is down, what must the RS do?
22. On a cache hit, must audience/scope/tenant/proof still be checked?
23. What must `cnf.x5t#S256` in a cached response be compared against?
24. Which fields must a DPoP proof be checked against on every request?
25. How does single-flight help when 500 requests arrive with the same token?
26. Does single-flight prevent 500 different random tokens?
27. When using 10 pods with local caches, can duplicate AS calls still happen?
28. Why does lowering RS TTL not necessarily reduce revocation lag when an AS replica is stale?
29. Why must a distributed cache preserve the absolute `cacheUntil` across layers?
30. If an invalidation event is lost, which component bounds stale exposure?
31. What can HMAC secret rotation do to old cache entries?
32. Why should the full introspection response or raw `Authorization` header never be logged?
33. Which metrics measure performance and which are mandatory to evaluate security?
34. Why can a 99.9% cache hit ratio be a sign of an unsafe configuration?
35. Does `@WithMockUser` prove that introspection caching works?
36. How do you test for 403 due to `insufficient_scope` rather than 403 due to CSRF?
37. How do AS HTTP caching directives affect application cache policy?
38. What is a safe rollback plan when positive caching causes revocation-lag risk?
39. When choosing TTLs for Billing and Reports, what factors can make them differ?
40. What characterizes a positive introspection cache that is both fast and fail closed?

## 36. Key takeaways

**Caching active responses is a conditional optimization**, not a replacement for OAuth verification. For opaque access tokens, the RS may remember that the AS returned `active:true` **for a specific token and trust context**, but only within a short, controlled TTL.

**Most important invariants:**

- Positive-cache **only** active results verified by an AS-backed delegate with validated metadata/context.
- `TTL` must not exceed `exp` or AS/RS/risk policy; no sliding expiration extending the verdict.
- Cache keys must HMAC the token and isolate issuer, RS caller, audience/profile, and policy version.
- Do not cache `active:false` as active; do not turn timeouts/429/503 into token verdicts.
- AS revocation can make cached `active:true` stale. End-to-end revocation lag must be designed/measured, including AS replicas and multi-region.
- A cache hit never skips scope/route, tenant/object authorization, or mTLS/DPoP proof on the current request.
- Cache hit ratio and latency improvements are only **half** of success; the other half is correct permissions, privacy, fail-closed behavior, and meeting the revocation SLA.

Concise model:

```text
Bearer opaque token
    -> trusted scoped/HMAC positive-cache lookup
         -> FRESH verified active evidence ? use within TTL
         -> MISS ? AS RFC 7662 introspection
                    -> active=true + trusted metadata => cache within limits
                    -> active=false => reject
                    -> unavailable => fail closed
    -> current token/context/expiry safeguards
    -> request sender proof when required
    -> scope/method + tenant/object authorization
    -> protected business operation
```

**Do not optimize by granting access when the source of truth cannot be verified.** A safe cache must know **when to stop trusting the cache**.

### Standards and references

**OAuth / token standards:**

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, `exp`, caller protection, and caching security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiry.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, scopes, grants, and token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, `invalid_token`, and `insufficient_scope`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and sender constraint.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP binding, proof, and replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat mitigation.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Cache-Control`, `no-store`, and HTTP cache semantics.

**Spring Security / Spring Boot / Caffeine:**

- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, principal, and custom introspector.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): provider, `SecurityContext`, and authentication.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): scope authorities and route authorization.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): configuration/autoconfiguration.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties and secrets.
- [Caffeine GitHub — High Performance Java Caching Library](https://github.com/ben-manes/caffeine): cache API, size limits, and eviction.
- [Caffeine Wiki — Expiration](https://github.com/ben-manes/caffeine/wiki/Eviction): time-based expiration and size-based eviction.

*The URIs, tokens, identities, TTL second counts, Java/Caffeine code, and metrics in this lesson are examples only. Verify against the AS caching contract and the Spring Security/Caffeine APIs of the deployed version, run tests in a test environment, and continue technical Content QA/refactoring at STEP 6. The current step is only STEP 4 content authoring.*