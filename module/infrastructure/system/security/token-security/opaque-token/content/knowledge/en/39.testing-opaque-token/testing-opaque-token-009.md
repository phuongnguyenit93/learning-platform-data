# Testing Caching

## Learning Objectives

The lesson **“Testing Caching”** belongs to the chapter **“Testing opaque token”** of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** and guides you through designing and verifying cache layers when a Resource Server (RS) validates an **opaque access token** via **OAuth 2.0 Token Introspection (RFC 7662)**. After this lesson, you will be able to:

- Distinguish **introspection result** caches, **API permission** caches, **membership/role** caches, **revocation** caches, and HTTP caches; knowing which layers may store data and which may not.
- Write tests for **positive caching** (active tokens), **negative caching** (inactive tokens), cache misses, hits, expiry, eviction, refresh, and cache invalidation.
- Use a **fake clock** to test TTL, exp/nbf, time boundaries, clock skew, exact zero TTL, absolute expiration, and non-renewal of TTL on reads.
- Ensure cached `active:true` **is never used past token expiration, tenant policy, audience, scope, or the approved validity period**.
- Prove that `active:false` is a valid AS outcome whereas **introspection caller HTTP 401/403, 429/5xx, DNS/TLS/timeouts, and malformed responses** are not inactive tokens.
- Measure and bound **revocation lag**, handling revoke events, logout, client disablement, membership changes, tenant offboarding, and policy versions.
- Verify **cache namespaces** by trusted issuer, RS caller, audience/resource, tenant, token profile, and policy context; preventing cross-resource/cross-tenant leakage.
- Evaluate concurrent requests, **single-flight**, cache stampedes, races between revocation and in-flight introspection, distributed caches, and AS/RS failover.
- Use a Spring Security `OpaqueTokenIntrospector` decorator and JUnit/HTTP stubs for **real tests** instead of only mocking principals with `opaqueToken()`.
- Run load/chaos tests, monitoring hit ratios, latency, cache age, revocation SLOs, and error classification without logging raw tokens.

> **Scope boundaries:** Caching is not a required part of RFC 7662; it is an **implementation decision** to reduce latency and introspection load. Timeouts, endpoints, scopes, token values, and SLO figures in this lesson are **illustrative fixtures**, not standard thresholds. Do not assume every Authorization Server (AS) returns `exp`, `aud`, or emits revoke events; the RS must agree on the metadata profile and error behavior with the AS. Testing caching **does not replace** testing audience/scope/object authorization on every request.

## 1. Why Is Testing Caching a Security Problem?

An opaque access token is a handle whose contents a Resource Server normally cannot read reliably on its own. With the introspection model, the RS asks the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL_GIA_LAP>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

The AS may return:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893492600
}
~~~

To reduce AS calls, the RS can cache part of the **verified metadata**. However, that introduces **two clocks**:

1. **The AS/token state clock:** a token can expire, be revoked, have its grant disabled, or experience membership changes.
2. **The RS cache clock:** `active:true` metadata can persist until the entry's TTL expires or invalidation arrives.

If tests only assert that the cache hit ratio rises, the RS may get faster while still accepting **revoked tokens**, wrong audiences, wrong tenants, or expired tokens. Therefore you must verify **safety alongside performance**.

### 1.1. Core Questions for Every Test

1. Does the cache key accurately identify the **token and trust context**?
2. Did the cached value genuinely come from a **trustworthy introspection response**?
3. Is the cache entry still **fresh within TTL** and the token still **valid per exp**?
4. Does the current request hold the appropriate audience, scope, tenant, sender proof, and object permission?
5. On revocation, policy changes, or AS unavailability, how long can cached evidence still be used?
6. Under concurrent requests, can a race cause a revoked token **to be put back into the cache**?
7. On a cache miss or invalid entry, does the RS **fail closed** instead of falling back to a stale principal?
8. Do logs/metrics leak raw opaque tokens or PII?

### 1.2. Three Competing Goals

| Goal | How caching helps | Risks to test |
|---|---|---|
| **Latency** | Cache hits save round-trips to the AS. | Cache hits skipping API authorization. |
| **Availability** | Unexpired cache hits can serve traffic during AS errors. | Stale-if-error extending active tokens past SLO. |
| **Revocation freshness** | Short TTLs/invalidation shrink the window accepting revoked tokens. | Long TTLs or replication lag widen the replay window. |

There is no universal “right TTL for every system”. Sensitive payment APIs may need very short TTLs or zero caching; public metadata APIs may accept a different TTL. The decision belongs in the **threat model and revocation SLO**.

## 2. Identify Exactly What Is Being Cached

A system may use the phrase “token cache” for many distinct kinds of data:

| Cache | Logical key | Value | Security owner |
|---|---|---|---|
| **Positive introspection** | Token + AS/RS caller/tenant/resource context. | Trusted active metadata, verification timestamp. | RS/Identity. |
| **Negative introspection** | Token + AS/caller/context. | AS-confirmed `active:false` outcome. | RS/Identity. |
| **Token acquisition cache** in OAuth Client | Client/resource/scope/grant context. | Access token issued by AS for outbound calls. | OAuth Client team. |
| **Membership/role cache** | Subject/client + tenant + policy version. | Current permissions, roles/entitlements. | Domain authorization. |
| **Object access decision cache** | Principal, action, object, tenant, policy version. | Allow/deny for object. | API/domain team. |
| **Gateway pre-auth cache** | Token/issuer/audience/caller context. | Trusted identity assertion. | Gateway/platform. |
| **Business data cache** | Tenant + object/resource ID. | Order/payment data. | Data/domain team. |
| **HTTP response cache** | Route/headers/cache policy. | Response body. | API/CDN. |

**In this lesson, the primary subject is RFC 7662 introspection results**, yet tests must catch other caches that could create bypasses. For example: token metadata is still valid, but the membership cache returns an ADMIN role from another tenant.

### 2.1. Do Not Cache a Raw Token as a “Permission Value”

An entry must never look like:

~~~text
cachedToken = "<RAW_BEARER_TOKEN>"
user = lastLoggedInUser
allow = true
~~~

Never use raw tokens as metric labels, log-visible keys, trace tags, or exception messages. If keying is needed, consider **HMAC with a protected secret** over the token + namespace, storing only the fingerprint in an ACL-protected cache. HMAC does not make a token inherently safe; the secret must rotate and stay out of dumps.

### 2.2. Do Not Cache an `allow` Result Across All Routes

The same token can hold `orders:read` without holding `orders:cancel`. Caching a “user authenticated” decision and skipping route policy can turn an allowed GET into an unauthorized order-canceling POST.

Safe approach: cache **trusted token metadata**, continue checking **route-level scopes**, tenant, and object/owner/action on every request; if authorization decisions themselves are cached, the key must include complete context and policy freshness under a dedicated threat model.

### 2.3. Positive and Negative Caches Do Not Share Errors

- **Positive cache:** An `active:true` result from the AS satisfying policy and TTL.
- **Negative cache:** An **HTTP 200 + Boolean `active:false`** result from a trusted AS, with TTL per the AS contract.
- **Not negative cache:** AS HTTP 401 due to wrong RS caller secret; HTTP 429, 5xx, TLS/DNS failures, timeouts, malformed schemas.
- **Not positive cache:** HTTP 200 with string `active="true"`, missing `active`, or response from the wrong endpoint.

## 3. Testing Architecture: Client, Resource Server, Cache, and AS

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer opaque token"| F["RS Bearer filter"]
    F --> A["Caching OpaqueTokenIntrospector"]
    A --> K[("Positive / negative cache")]
    A -->|"Cache miss"| B["Bounded AS HTTP client"]
    B -->|"RFC 7662"| AS["Trusted Authorization Server"]
    A --> P["Token metadata / principal"]
    P --> G["Audience + scope + tenant + domain policy"]
    G --> D[("Protected data")]
    AS -.->|"Revocation/invalidation, nếu có"| K
~~~

### 3.1. Cache Miss Path

1. Client sends `Authorization: Bearer tokenO`.
2. RS extracts a syntactically valid token.
3. Compute a secure cache key bound to the trusted issuer, caller, and policy context.
4. Cache miss.
5. Call the AS using the RS's caller credential, enforcing TLS/deadlines.
6. AS returns Boolean `active:true` or `active:false` (or technical error).
7. Cache only valid outcomes per policy/TTL; return metadata or the appropriate error.
8. API verifies audience, scope, and object permissions.

### 3.2. Cache Hit Path

1. Receive a token on a request and compute the same key.
2. A cache hit may only be used if **the entry is still within TTL, the token is not past exp, and the namespace matches**.
3. Return the verified metadata to the authentication provider.
4. The API **still verifies** audience, scope, sender binding if needed, tenant, and current object permissions.
5. Do **not** call the AS on a valid hit, unless policy requires fresh introspection for sensitive actions.

### 3.3. AS Unavailable Path

- Cache miss or expired TTL: **no fresh evidence**; fail closed.
- Unexpired cache hit: metadata may be used per **approved policy**, without skipping token/route/business checks.
- AS HTTP 401 caller error: do not infer the user token is inactive.
- AS 5xx/timeout: never cache the error as `active:false` and never synthesize a default principal.
- Active cache hit whose token `exp` has passed: reject even when the AS is unavailable.

### 3.4. Sequence Diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant Cache as Introspection Cache
    participant AS as Authorization Server

    C->>RS: Bearer Token O
    RS->>Cache: lookup(issuer, caller, token)
    Cache-->>RS: MISS
    RS->>AS: POST introspect Token O
    AS-->>RS: active=true exp=... scope=...
    RS->>Cache: put trusted metadata, bounded TTL
    RS-->>C: Response after route/object policy

    C->>RS: Bearer Token O again
    RS->>Cache: lookup(...)
    Cache-->>RS: HIT fresh active
    RS-->>C: Response after route/object policy

    Note over AS,RS: AS may revoke Token O during TTL.
    C->>RS: Bearer Token O after cache expiry
    RS->>Cache: lookup(...)
    Cache-->>RS: EXPIRED
    RS->>AS: POST introspect Token O
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
~~~

## 4. Standardize Test Fixtures Before Measuring Cache Behavior

### 4.1. Synthetic Tokens and Contexts

| Fixture | AS response | Use in tests |
|---|---|---|
| `token-active-orders` | active:true, aud=orders-api, scope=orders:read, future exp. | Positive cache, TTL. |
| `token-active-refund` | active:true, aud=payments-api, scope=payments:refund. | Audience isolation, privileged routes. |
| `token-revoked` | active:false. | Negative cache, revocation. |
| `token-no-exp` | active:true, missing exp. | TTL policy when AS omits exp. |
| `token-near-exp` | active:true, exp only seconds from now. | Never cache past exp. |
| `token-tenant-a` | active:true, tenant_id=tenant-a. | Cross-tenant cache isolation. |
| `token-sender-bound` | active:true, sender binding metadata. | Per-request DPoP/mTLS proof. |
| `token-malformed` | `active="true"` or missing active. | Never cache malformed results. |
| `token-unknown` | active:false (visible to caller). | Negative cache. |

Token names are only placeholders. For AS stubs, use **test credentials**, never production access tokens, RS client secrets, or PII in the repository.

### 4.2. Fix the Clock and Use Absolute Instants

Example:

~~~text
T0 = 2030-01-01T00:00:00Z  (fake clock)
approvedPositiveTTL = 30s
approvedNegativeTTL = 5s
token expires at T0 + 12s
AS state initially active=true
~~~

A good cache test **does not sleep for 30 seconds**; instead it uses a fake clock to advance time deterministically and reproducibly inside unit tests.

### 4.3. Fake Clock Must Be an Injected Dependency

Do not write:

~~~java
// Anti-pattern: unit test khó điều khiển time và dễ flaky.
Instant now = Instant.now();
Thread.sleep(30000);
~~~

Inject a `Clock` or the cache implementation's `Ticker` through its constructor. If the cache library uses an internal **monotonic timer**, mock a separate monotonic ticker; if checking JWT/introspection `exp` in UTC, use the injected UTC Clock. Tests must make clear that **monotonic TTL** and **Unix timestamps/wall clocks** are never conflated.

### 4.4. Testing Effective TTL Calculation

With valid `exp` metadata:

\[
TTL_{effective} = \max(0,\min(TTL_{approved}, exp - now))
\]

If other freshness bounds apply:

\[
TTL_{effective} = \max(0, \min(TTL_{approved},exp-now,policyDeadline-now))
\]

If the AS omits `exp`, policy must supply an approved finite TTL and handle token state appropriately; **never treat missing exp as infinite lifetime**. If `exp ≤ now`, the entry must not be active or cached for reuse.

### 4.5. Expectations to Define Clearly

- Cache uses an **absolute TTL from verification time**, never extended on each cache hit unless a trustworthy revalidation mechanism is designed.
- TTL and exp use **boundary comparisons**: `now == expiresAt` must be considered expired.
- Cache TTL operates in seconds/ms with accurate conversion; test precision rounding.
- Token `exp` from the AS must be parsed as a valid integer timestamp; never blindly coerce strings.
- Stored metadata should include `verifiedAt` and `expiresAt` to observe freshness; avoid logging tokens.
- AS HTTP 200 does not equal `active:true`; schema validation runs before caching.

## 5. Classify Introspection Outcomes Before Caching

This is the most critical section for test semantics:

| HTTP/response from AS | Outcome | Cache? | RS handling |
|---|---|---|---|
| 200, Boolean `active:true`, valid metadata | **ACTIVE** | Positive caching allowed within TTL/exp. | Still check aud/scope/tenant/object. |
| 200, Boolean `active:false` | **INACTIVE** | Short negative caching allowed. | Reject token, typically 401 invalid_token. |
| 200, String `active:"true"` | **MALFORMED** | No positive/negative caching. | Fail closed, contract alert. |
| 200, missing `active` | **MALFORMED** | Do not cache. | Fail closed, no principal. |
| 200, HTML/login page | **MALFORMED/WRONG ENDPOINT** | Do not cache. | Fail closed; diagnose AS/proxy. |
| 401/403 from AS when RS caller invalid | **CALLER AUTH FAILURE** | Never cache as inactive token. | Fail closed, inspect credential. |
| 429 from AS | **RATE LIMITED** | Do not cache token outcome. | Bounded retry/backoff per contract. |
| 5xx from AS | **DEPENDENCY FAILURE** | Do not cache token outcome. | Fail closed if no valid cached entry exists. |
| DNS/TLS/connect/read timeout | **UNVERIFIABLE** | Do not cache token outcome. | Fail closed; never fake active. |
| 200, active:true but wrong aud | **TOKEN NOT ALLOWED AT THIS RS** | Do not cache as positive authorization for that RS; metadata may be cached if policy separates checks. | Reject wrong audience. |
| 200, active:true but missing required scope | **TOKEN NOT ALLOWED FOR ACTION** | Metadata may be cached; never cache a global allow. | 403 insufficient_scope (when auth valid). |
| 200, active:true but tenant mismatch | **CROSS-TENANT DENIAL** | Never use response to grant access to another tenant. | Reject cross-tenant; namespace isolation. |

**Note:** The AS may return `active:false` for a token the caller is not permitted to inspect per RFC 7662/privacy policy. Caller A's negative cache must never be used as a globally inactive verdict for caller B.

## 6. Testing Positive Caching: Miss, Hit, and Revalidation

### 6.1. Test P01 — First Miss, Subsequent Hits

Fixture:

~~~text
T0 = 2030-01-01T00:00:00Z
Token = token-active-orders
AS: HTTP 200 active=true, aud=orders-api,
    scope=orders:read, exp=T0+120s
Approved positive TTL = 20s
~~~

| Step | Clock | Request | Cumulative AS calls | Expectation |
|---|---|---|---|---|
| 1 | T0 | GET /orders/1, Token O | 1 | Miss → AS active → route/object policy. |
| 2 | T0+1s | GET /orders/2, Token O | 1 | Hit, yet order 2 permission still checked separately. |
| 3 | T0+19.999s | GET /orders/3, Token O | 1 | Hit within TTL. |
| 4 | **T0+20s** | GET /orders/4, Token O | 2 | Entry expired, re-introspect. |

**Assertions:** exact AS call count; cache hit does not skip domain object checks; at exact `now == expiresAt`, no longer fresh. Do not assert HTTP 200 with a dummy object if domain authorization has not been set up.

### 6.2. Test P02 — Hits Must Not Extend TTL

~~~text
T0:        AS validates token; cache expires at T0+20s
T0+18s:    cache HIT; expiresAt must remain T0+20s
T0+19.9s:  cache HIT; expiresAt remains unchanged
T0+20s:    cache EXPIRED
~~~

A common bug is **sliding expiration**: resetting `expiresAt=now+TTL` on each hit, allowing active metadata to live indefinitely when the token is called continually. If a system intentionally uses sliding TTL, it needs revalidation/an absolute max age and a clear revocation SLO; never treat cache hits as fresh evidence from the AS.

### 6.3. Test P03 — Same Token, Two Routes, Different Scopes

Token holds `orders:read` but not `orders:cancel`. Two requests:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <TOKEN_O>
~~~

~~~http
POST /api/orders/123/cancel HTTP/1.1
Authorization: Bearer <TOKEN_O>
~~~

The AS may be called only once thanks to caching, yet GET must still check owner/order and POST **is rejected for insufficient scope**. Never cache a global conclusion “authenticated = allowed for any route”.

### 6.4. Test P04 — Active But Wrong Audience

AS returns `active:true` with `aud=["payments-api"]` when Token O is sent to orders-api:

- RS rejects wrong audience despite AS returning active.
- Never return a principal granted orders-api permissions.
- If the caching layer stores **raw verified metadata**, every hit must still check audience; alternatively policy opts not to store tokens not intended for this RS.
- Never turn a cached allow at payments-api into an allow at orders-api.

### 6.5. Test P05 — Membership Changes While Token Remains Active

~~~text
T0: user-42 có VIEWER tại tenant-a, token active cached
T0+5s: user-42 bị xóa membership tenant-a
T0+6s: introspection cache HIT active
Expected: domain permission bị từ chối ngay hoặc trong
          membership freshness SLO đã phê duyệt
~~~

The introspection cache does not replace a membership/role cache. If the system requires immediate revocation, implement invalidation or fresh membership checks per business policy.

### 6.6. Test P06 — Route Policy Changes

Initially the endpoint requires `orders:read`; after deployment it requires `orders:sensitive-read`. Tests show cached metadata still holds `orders:read` but **must not** turn into the new permission. If cached authorization decisions exist, they require policy versions or invalidation. Test rolling deployments with mixed policy versions.

## 7. Testing TTL with a Fake Clock and Boundary Instants

### 7.1. Time Matrix

Suppose TTL=30s and token exp=T0+100s.

| Case | Clock | Expectation |
|---|---|---|
| T01 | T0 (no entry yet) | Miss, call AS. |
| T02 | T0+1ns | Hit while entry remains fresh. |
| T03 | T0+29.999s | Hit. |
| **T04** | **T0+30s** | **Expired** on equality boundary. |
| T05 | T0+30.001s | Miss, re-introspect. |
| T06 | Wall clock jumps backward | Never extends TTL if using a monotonic ticker. |
| T07 | TTL=0 | Caching disabled, no positive reuse. |
| T08 | Negative TTL | Reject invalid config or clamp per documented policy. |
| T09 | Huge TTL / integer overflow | Reject/clamp, never cache forever. |
| T10 | Timezone change | TTL/exp unchanged because time is UTC/monotonic. |
| T11 | Continuous hits before TTL | Does not extend fixed expiry. |
| T12 | Cache eviction before TTL | Safe re-introspection, never fail-open. |

### 7.2. Inject Clock/Ticker Instead of Thread.sleep

~~~java
Clock base = Clock.fixed(
    Instant.parse("2030-01-01T00:00:00Z"), ZoneOffset.UTC);

// Test pseudocode: MutableClock and IntrospectionCache
// are project-specific test helpers.
MutableClock clock = new MutableClock(base);
IntrospectionCache cache =
    new IntrospectionCache(clock, Duration.ofSeconds(30));

clock.advance(Duration.ofSeconds(30));
assertFalse(cache.hasFreshEntry(cacheKey));
~~~

**`MutableClock` and `IntrospectionCache` are hypothetical classes**, not built-in Java/Spring classes. If a cache library uses its own monotonic ticker (like many Caffeine implementations), inject the ticker or fake time source directly into the cache; a separate application `Clock` **does not automatically control** vendor cache expiration.

Avoid `Thread.sleep(30_000)` tests because they are slow, flaky, and cannot reliably test exact equality boundaries. Use a few short-TTL integration tests against real Redis/libraries solely to confirm wire behavior.

### 7.3. Wall Clock vs Monotonic Duration

- Cache TTL should be measured using a **monotonic** time source where appropriate to prevent clock drift.
- `exp` from introspection is an absolute instant; compare using UTC `Instant`.
- Test RS clock backward/forward jumps and NTP corrections.
- Never allow a clock rollback to “revive” an expired entry.
- AS/RS clock skew tolerance is a policy that must be bounded, not a way to extend the token revocation window.

### 7.4. Slow AS Responses and TTL Computation

~~~text
T0: request introspection được gửi
T0+3s: AS response active=true tới RS
Token expires at T0+4s
~~~

If the RS caches for 30s starting from T0, it could extend validity past exp. Tests must compute remaining exp at the moment of **receiving/checking the response**, caching at most the remaining 1s, and never caching if the response arrives after exp. Requests exceeding the overall deadline must not succeed or cache late responses outside recovery policy.

## 8. Testing exp, nbf, iat, and Time-Based Validity

### 8.1. Exp Shorter Than TTL

~~~text
T0 = 2030-01-01T00:00:00Z
positiveTTL = 30s
exp = T0+12s
effectiveTTL = min(30s,12s) = 12s
~~~

Assertions: T0+10s may hit; **T0+12s** must be expired; T0+13s must never issue a principal, even if the AS is down; the positive entry must not survive to T0+30s.

### 8.2. Already-Expired Exp

An AS response has `active:true` yet `exp` is already in the past per the RS Clock. When the contract requires `exp` validation, the RS must deny and never insert a positive entry with negative/overflowing TTL. Test both `now == exp` and `now > exp`.

### 8.3. Missing exp

RFC 7662 does not require `exp` to be present. Test two distinct policies:

1. **Strict profile:** AS omits `exp` → reject schema/contract.
2. **AS-managed state:** accept `active:true` without exp, yet cache TTL remains finite and approved; revalidate frequently.

Never treat `exp=null` as infinite lifetime.

### 8.4. Nbf and Negative TTL

~~~text
T0: token not valid until nbf=T0+10s
T0+9s: deny under nbf policy
T0+10s: time condition met; still need active/aud/scope
~~~

If the AS returns `active:false` before `nbf`, an overly long negative cache can deny the token even after it becomes valid; test consistently with the AS token lifecycle. Never cache “allow” before `nbf` for later reuse.

### 8.5. Iat Is Not Expiration

`iat` is the issuance timestamp per the metadata contract and cannot substitute for `exp` or AS revocation state. Test an unexpired token with an old `iat`, a recently issued `iat` token that was revoked, and token lifecycle/version differences.

### 8.6. Seconds vs Milliseconds

~~~text
expSeconds = 1893492600        // Unix seconds
nowMillis  = 1893492000000     // Unix milliseconds
~~~

Comparing mismatched units causes false denials or effectively infinite active validity. Test parser integer ranges and `Instant.ofEpochSecond(...)`, never casually casting integers as milliseconds.

## 9. Testing Negative Caching and `active:false`

### 9.1. Valid Negative Outcome

AS returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

The RS can store a negative outcome for a short approved TTL, e.g. 3s. Test:

~~~text
T0:     Token X -> AS active=false, AS call count=1
T0+1s:  Token X -> cached inactive, AS call count=1
T0+3s:  Negative expired -> AS called again
~~~

The API response may be 401 `invalid_token`; do **not** return 503 when a fresh inactive verdict is present.

### 9.2. Negative Caching Also Risks False Denials

If AS replica A initially returns `active:false` but authoritative state later becomes `active:true` (for example activation timing/token replication), a long negative TTL can temporarily reject a valid token. That is an **availability/freshness** risk, not privilege escalation. Test that once negative TTL expires, requests re-verify instead of being permanently denied by fingerprint.

### 9.3. AS HTTP 401 Caller Must **Not** Become Negative Cache

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

Expectation: never write `active:false`, never conclude the user token is revoked; report a caller auth/config error and fail closed on cache miss. Once the RS caller secret is fixed, the next request **must be able to query the AS** without being blocked by a stale negative cache entry.

### 9.4. 429/5xx/Timeout Are Also Not Inactive

For HTTP 429/503, DNS/TLS errors, connect/read timeouts, or malformed HTTP 200 JSON:

- Never cache as inactive or active token.
- Never return `invalid_token` simply because the AS is unavailable.
- Bounded retry/backoff may apply for transient errors per policy, without infinite replay.
- When the AS recovers, a clean introspection path and breaker recovery must work.
- Circuit breaker state itself must never be mixed with token cache entries.

### 9.5. Caller-Specific Negative Results at the AS

~~~text
orders-rs introspects Token P -> AS returns active=false
payments-rs introspects Token P -> AS returns active=true
~~~

The AS may intentionally hide token state outside a caller's authorization. Test negative cache isolation by **RS caller + issuer**; `orders-rs` outcomes must never globally deny other callers.

## 10. Cache Keys, Issuer, Tenant, and Audience Isolation

### 10.1. Keys Bound to Trust Context

~~~text
namespace = {
    trustedIssuerId,
    introspectionCallerId,
    resourceServerId,
    requestedTenantId,
    tokenTypePolicy,
    validationPolicyVersion
}

key = HMAC_SHA256(cacheSecret, encodeLengthPrefixed(namespace, rawToken))

value = { verifiedMetadata, verifiedAt, expiresAt }
~~~

This is a conceptual schema, not an RFC standard. If only **raw verified metadata** is cached and audience is checked independently per request, the namespace can adapt to AS/caller policy; never cache a global `allow=true` shared across routes/resources.

### 10.2. Isolation Matrix

| Test | Two contexts with the same raw token | Expectation |
|---|---|---|
| K01 | Issuer A vs issuer B | Never reuse entries cross-issuer. |
| K02 | orders-rs vs payments-rs | Never share metadata cross-caller when AS policy differs. |
| K03 | tenant-a vs tenant-b | Never escalate privileges cross-tenant. |
| K04 | orders-api vs payments-api | Never use cached authorization allow from orders for payments. |
| K05 | Policy version 1 vs version 2 | Proper revalidation/invalidation. |
| K06 | GET read vs POST refund | Never use cached read allow for refund. |
| K07 | Same subject, different token/scope | Never key solely by subject. |
| K08 | Matching raw token prefix | No prefix matching; hash entire token. |
| K09 | Empty/malformed token | Never cache a shared anonymous/empty-token principal. |
| K10 | Case-sensitive opaque token bytes | Never lowercase the token. |
| K11 | Cache HMAC secret rotation | Safe handling of key versions/old entries. |
| K12 | Suspended/offboarded tenant | Lifecycle denial despite active cache. |

### 10.3. HMAC Tests and Sensitive Data

- Identical token + namespace + HMAC secret → stable key.
- Changing one byte of the token, issuer, caller, or tenant → different key.
- Rotating HMAC secret → different digest; never revive stale entries against policy.
- Never write raw tokens, HMAC secrets, or full introspection principals to logs.
- Cache values may hold subject/client/tenant PII; require ACLs, retention, encryption policies, and dump restrictions.
- Never put token fingerprints into metric labels causing high cardinality or user correlation.

**An HMAC key does not encrypt metadata.** Separating results by namespace and protecting secrets are two distinct layers of defense.
## 11. Testing Token Revocation and Revocation Lag

### 11.1. Cache Hits After Revocation: Measurable Window

~~~text
T0:     AS introspects Token O -> active=true
        RS caches until T0+20s
T0+5s:  AS commits revocation of Token O
T0+6s:  Client presents Token O again
T0+20s: RS cache expires, introspects again
~~~

Without revoke events and when policy permits positive caching, the RS **may continue using stale evidence** up to TTL. This is **revocation detection lag**, which must be defined as a security SLO. Tests must measure from the moment the AS commits revocation until **all required RS instances** stop accepting the token.

### 11.2. R01 — Revocation Without Events

1. AS stub returns active:true with valid audience/scope/exp.
2. RS caches metadata for TTL.
3. Switch AS stub to active:false at T0+5s.
4. Check response at T0+6s per approved cache freshness policy.
5. Advance fake clock to exact TTL expiry.
6. Send a new request; assert the AS is queried again and returns inactive.
7. Assert the domain service is never invoked after denial.
8. Assert revocation detection lag stays within the approved bound.

Do not claim instantaneous revocation if the architecture lacks invalidation.

### 11.3. R02 — Revoke Events

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant E as Trusted revocation event bus
    participant A as Resource Server A
    participant B as Resource Server B

    AS->>AS: Commit revoke Token O
    AS-->>E: Authenticated revoke event
    E-->>A: Event: issuer/token-id/version
    E-->>B: Event: issuer/token-id/version
    A->>A: Invalidate positive cache
    B->>B: Invalidate positive cache
    Note over A,B: Fresh checks required after invalidation
~~~

The event schema is an **optional architectural choice**; RFC 7662 does not mandate events. Test **duplicate, reordered, delayed, missing, and malicious** events; consumer crashes before/after ack; all pods/regions; issuer/tenant namespaces; avoid placing raw Bearer tokens inside events unnecessarily.

### 11.4. R03 — Active Response Arriving After Revoke Invalidation

~~~text
T0:     Request A starts AS introspection, response blocked.
T0+1s:  AS commits revoke O, invalidation reaches RS.
T0+2s:  RS invalidates O and advances generation/epoch.
T0+3s:  Blocked AS response arrives with old active=true.
BUG:    RS caches old active=true after invalidation.
~~~

You need a test holding the AS response on a latch, delivering a revoke event, and then releasing the HTTP response. **Must never repopulate the stale positive entry.** One mechanism:

~~~text
g = generation(key) before AS call
response = introspect(token)
atomicPutOnlyIfGenerationUnchanged(key, g, response, ttl)
~~~

You must still close the race between **checking generation and putting**; operations should be atomic/CAS or carry an authoritative version. Local fencing alone does not guarantee instantaneous cross-region revocation if an event never arrives; bounded TTLs remain essential.

### 11.5. R04 — AS Failover to a Replica Unaware of Revocation

Revoke in AS region A, failover introspection to unsynchronized B. B may return `active:true` even though A just revoked. Test:

- State lag inside the AS cluster.
- Positive cache from B honors appropriate TTL/freshness policy.
- Never route an issuer A token to an unfamiliar issuer C.
- Measure worst-case end-to-end lag across AS replicas **and** RS caches.
- HTTP 200 health on a replica does not prove revocation consistency.

### 11.6. Membership and Token-Exchange Descendants

Revoking Token O **does not automatically** revoke an exchanged descendant Token I or alter membership cached at the RS. Test grant/session lineage per the AS contract. If a user is removed from a tenant, still-active token metadata cannot guarantee current roles; enforce fresh membership authorization or invalidate the appropriate cache.

## 12. Testing Concurrency and Single-Flight

### 12.1. C01 — 100 Concurrent Cache Misses for the Same Token

~~~text
100 concurrent requests for Token O
Cache initially empty
AS stub waits 200ms behind a barrier
Single-flight key = token + trusted issuer/caller/resource context
~~~

Expected if the implementation uses single-flight:

- One in-flight AS call per cache key/context, not 100.
- Followers await the outcome under aligned deadline/cancellation policies.
- Once AS returns active, **every request** still executes its own route/object authorization.
- Cache put does not drop revocation generation fences.
- The in-flight map is cleaned up across success, error, and cancellation.

### 12.2. C02 — Do Not Coalesce Cross-Tenant/Caller

Same token string, yet context A is `issuer-A/orders-rs/tenant-a` and B is `issuer-B/payments-rs/tenant-b`. Must never merge into one in-flight task, and never use A's cached response as evidence for B. Test both contexts with independent AS stubs/caller identities.

### 12.3. C03 — 100 Concurrent Inactive Tokens

When the AS returns HTTP 200 active:false:

- All requests are denied.
- Negative caching/single-flight can shed load within policy TTL.
- Inactive is a **valid token denial**, not a technical AS failure tripping breakers.
- Never leak token/subject in error bodies.
- Each caller/issuer context keeps its own negative cache.

### 12.4. C04 — Concurrent AS Outage

With 100 requests and an AS timeout:

- Never cache technical errors as active:false.
- Never create a default authenticated principal.
- Bounded retries/deadlines, connection pools, and bulkheads.
- Never multiply attempts unboundedly by follower count.
- Exceptions/futures are cleaned up; when the AS recovers, verification resumes.
- Never pin Servlet threads or memory indefinitely.

### 12.5. C05 — Leader Cancellation and Races

Test leader Client cancelling its request, new followers joining, late AS responses, cache writes occurring after cancellation, followers with remaining deadlines, and revoke events arriving mid-flight. Each case needs a clear lifecycle; **never reuse cached exceptions permanently**. If using Reactor/WebFlux, test cancellation and non-blocking behavior separately.

### 12.6. Cache Stampede After Simultaneous TTL Expiry

~~~text
10,000 cached tokens expire near T0+30s.
10,000 clients request again near T0+31s.
AS receives a sudden large revalidation burst.
~~~

Mitigations can include TTL jitter **never exceeding exp/revocation bounds**, bounded concurrency, coalescing, and backpressure. Test jitter with a deterministic random seed for reproducibility; measure AS calls, queue sizes, p95/p99, and failures, not merely hit ratios.

## 13. Testing Distributed Caches Across Multiple Pods/Regions

### 13.1. L1/L2 Caches Risk Resetting TTL

~~~text
RS Pod A -- L1 cache --+
                       +-- L2 Redis cache -- AS
RS Pod B -- L1 cache --+
~~~

Entry verified by AS at T0 with TTL=30s. Pod B reads L2 at T0+25s and writes L1 with a fresh 30s TTL → the entry could live until T0+55s: **wrong**.

Test with absolute expiry:

~~~text
verifiedAt = T0
expiresAt = T0+30s
L2 -> L1 promotion at T0+25s
L1 expiresAt must be <= T0+30s
~~~

### 13.2. D01 — Revocation Across All Pods

Pods A/B hold Token O entries. AS revokes and emits an event. Pod A invalidates quickly; B receives slowly. Test:

- B stops accepting past the approved revocation window.
- B never repopulates a stale entry from L2 after invalidation.
- Duplicate/reordered events never cause “revival”.
- All pods share compatible HMAC key/policy versions for invalidation.

### 13.3. D02 — Redis Unavailable

L2 down:

- Unexpired L1 positive hits may continue per policy.
- L1 misses may call the AS directly under limits or fail closed.
- Never use stale L2 entries beyond TTL.
- AS calls stay within capacity; circuits/bulkheads stay bounded.
- Both Redis and AS down → fail closed when no fresh trusted evidence remains.

### 13.4. D03 — AS Failover with Token-State Replication Lag

Use only AS replicas within the trusted issuer/token authority meeting consistency SLOs. Test revocation at AS region A while AS B has not yet received it, with RS pods in both regions introspecting/caching metadata; measure **worst-case reject latency**, not the best region's average.

### 13.5. D04 — Rolling Deployment Cache Schemas

Versions V1 and V2 may serialize principals differently:

- Reject cached metadata with malformed/unknown schemas.
- Cache versions/policy namespaces are controlled across rollouts/rollbacks.
- Never reuse V1 cached allows if V2 changed route scopes.
- Never deserialize untrusted cache values into Java objects susceptible to gadgets.
- V2 never adds default roles when fields are missing.

### 13.6. D05 — Eviction and Cache-Size Denial of Service

An attacker sends many random token strings to induce cache misses/negative entries. Test max cache entries, memory pressure, eviction, HTTP size limits, AS request throttling, negative TTL, and key length. Eviction only increases revalidation load and **never alters access rights**. Never use token fingerprints as high-cardinality metric labels.

## 14. Spring Security: Designing `CachingOpaqueTokenIntrospector`

### 14.1. Position in the Filter Chain

~~~mermaid
flowchart TD
    A["Authorization: Bearer token"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["OpaqueTokenAuthenticationProvider"]
    C --> D["CachingOpaqueTokenIntrospector"]
    D --> E{"Cache entry fresh?"}
    E -->|"Hit"| F["Trusted metadata"]
    E -->|"Miss"| G["Delegate OpaqueTokenIntrospector"]
    G --> H["Trusted AS RFC 7662 HTTP"]
    H --> I["Validate active and profile"]
    I --> J["Put positive/negative under policy"]
    J --> F
    F --> K["Audience, scope, tenant, sender and object policy"]
~~~

Concrete implementations belong to **your application or an approved library**; RFC 7662 itself does not define a cache. Spring Security defines `OpaqueTokenIntrospector` with:

~~~java
OAuth2AuthenticatedPrincipal introspect(String token);
~~~

### 14.2. Decorator Pseudocode

~~~text
function introspect(rawToken, trustedContext):
    reject missing or malformed Bearer credential
    require trusted issuer/RS caller/resource policy
    key = hmacCacheKey(trustedContext, rawToken)
    now = clock.instant()

    entry = cache.get(key)
    if entry != null AND entry.expiresAt > now:
        if entry.active:
            return validateTrustedMetadata(entry, trustedContext, now)
        else:
            throw InvalidAccessToken

    generation = invalidationFence.current(key)
    result = boundedTrustedASIntrospection(rawToken, trustedContext)

    if result is timeout, caller401, AS5xx or malformed:
        throw AuthorizationDependencyUnavailable

    if result.active == false:
        putNegativeIfAllowed(key, generation, negativeTTL)
        throw InvalidAccessToken

    require result.active is Boolean true
    metadata = validateIssuerAudienceTenantTokenTypeAndTime(result)
    expiresAt = min(now + approvedTTL, expIfKnown, otherFreshnessLimits)

    if expiresAt <= now:
        throw InvalidAccessToken

    cache.atomicPutIfGenerationUnchanged(key, generation,
        Positive(metadata, expiresAt))
    return validateTrustedMetadata(metadata, trustedContext, now)
~~~

This is **pseudocode**, not a built-in Spring Java API. You must specifically verify metadata schemas, TLS, concurrency, HMAC key secrets, negative TTL, and invalidation atomicity.

### 14.3. Do Not Cache the Request `SecurityContext`

Cache **immutable token metadata** rather than storing entire `SecurityContext`, `HttpServletRequest`, or request-bound mutable `Authentication` objects. The same token on two routes/objects still requires scope, tenant, and object authorization; reusing stale request objects risks cross-thread or cross-tenant identity leaks.

### 14.4. Exception Semantics

- Genuinely inactive/invalid token → authentication denied, typically 401 `invalid_token`.
- Active token missing scope → 403 `insufficient_scope` per Bearer policy.
- AS caller HTTP 401, 429/5xx/timeout → **unverifiable**, fail closed, possibly 503 via custom mapping.
- **Throwing a custom RuntimeException does not guarantee Spring returns 503**; test the real filter/entry point.

### 14.5. Servlet vs Reactive

Servlet uses `OpaqueTokenIntrospector`; WebFlux uses `ReactiveOpaqueTokenIntrospector`. Reactor non-blocking HTTP/cancellation/virtual time must be tested separately; never run a blocking HTTP client on the event loop and never rely on Servlet ThreadLocals to pass tenant context inside a reactive pipeline.

## 15. Designing Test Seams: Clock, AS Stub, and Cache Adapter

### 15.1. Dependencies You Must Control

A cache is hard to test if its implementation calls `Instant.now()` directly, builds its own HTTP client to a real AS, hits production Redis, or uses static singleton principals. Separate at minimum:

| Dependency | Test double | What is measurable |
|---|---|---|
| Clock or monotonic ticker | MutableClock / FakeTicker | TTL, exp, equality boundaries. |
| Delegate introspector | Mock `OpaqueTokenIntrospector` | Call counts, positive/negative/outage. |
| RFC 7662 HTTP | WireMock/MockWebServer or AS stub | Basic caller credentials, form fields, status/schema, timeouts. |
| Cache store | Test in-memory, test Redis instance | Eviction, TTL, serialization, failures. |
| Revocation event consumer | Trusted fake event publisher | Invalidation, duplicates/reordering/loss. |
| Tenant/issuer registry | Immutable test config | Namespace/isolation and URL allowlist. |
| Authorization service | Fake membership/object policy | Never treating metadata cache as route allow. |
| Metrics sink | In-memory meter/spy | Hit/miss, errors, age without leaking tokens. |

**Do not use a single mock** to claim networking, Spring filters, cache policy, Redis TTL, revocation, and concurrency have all been tested.

### 15.2. A Controllable `MutableClock` in JUnit

Java 17 test helper example:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant start) {
        this(new AtomicReference<>(Objects.requireNonNull(start)),
             ZoneOffset.UTC);
    }

    private MutableClock(
            AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    public void advance(Duration amount) {
        current.updateAndGet(value -> value.plus(amount));
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableClock(current, newZone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
~~~

This is a **user-defined test helper**. In production, if a cache vendor uses a nano-time/monotonic ticker, inject **the cache vendor's own timer**, not just the application `Clock`.

### 15.3. JUnit/Mockito: Verifying a Cache Hit Does Not Call the Delegate

The illustration below uses `CachingOpaqueTokenIntrospector` and `InMemoryCacheStore` as **application classes you implement yourself**, so it is not directly copy-paste runnable unless your project defines those two classes.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class IntrospectionCacheUnitTest {

    @Test
    void secondRequestHitsCacheWithoutCallingAsAgain() {
        Instant start = Instant.parse("2030-01-01T00:00:00Z");
        MutableClock clock = new MutableClock(start);

        OpaqueTokenIntrospector delegate =
                mock(OpaqueTokenIntrospector.class);

        OAuth2AuthenticatedPrincipal active =
                new DefaultOAuth2AuthenticatedPrincipal(
                    "user-42",
                    Map.of(
                        "sub", "user-42",
                        "aud", List.of("orders-api"),
                        "scope", "orders:read",
                        "exp", start.plusSeconds(120).getEpochSecond()),
                    List.of(new SimpleGrantedAuthority(
                        "SCOPE_orders:read")));

        when(delegate.introspect("test-token-o"))
                .thenReturn(active);

        // These are project-specific components, not Spring APIs.
        var cache = new CachingOpaqueTokenIntrospector(
            delegate,
            new InMemoryCacheStore(),
            clock,
            Duration.ofSeconds(20),
            TestTrustedContext.ordersIssuerAndCaller());

        cache.introspect("test-token-o");
        clock.advance(Duration.ofSeconds(1));
        cache.introspect("test-token-o");

        verify(delegate, times(1)).introspect("test-token-o");
    }
}
~~~

**Caveat:** If the cache implementation uses a different time source, `clock.advance(...)` above will not affect TTL. Verify dependency injection/caching adapters. `TestTrustedContext` is also an application fixture you must define.

### 15.4. JUnit Test for Expiration at the Exact Boundary

Unit test idea:

~~~java
// Pseudocode using the same test setup:
cache.introspect("test-token-o"); // T0 => AS call #1

clock.advance(Duration.ofSeconds(19));
cache.introspect("test-token-o"); // HIT => still call #1

clock.advance(Duration.ofSeconds(1));
cache.introspect("test-token-o"); // T0+20s => call #2

verify(delegate, times(2)).introspect("test-token-o");
~~~

If the implementation checks `now > expiresAt` instead of `now >= expiresAt`, testing right at T0+20s catches the extra hit.

### 15.5. Unit Tests When the Principal Lacks Attributes

Construct principals/AS metadata missing `exp`, with wrong `aud`, empty scope, missing `sub`, or wrong field types. Confirm:

- Implementation **never injects default roles/scopes**.
- Missing exp follows the AS profile contract.
- Audience/tenant validation still executes on cache hits.
- Exception logs never expose raw tokens/claims.
- Map/list attributes are snapshotted/immutable or deep-copied appropriately when cached if upstream supplies mutable containers.
- Thread A cannot mutate authorities on a cached principal read by thread B.

### 15.6. Avoiding Time-of-Check / Time-of-Use Bugs

A request might check the cache at T0+19.999s while the business action commits at T0+20.1s after TTL expires. TTL defines **how long auth evidence is considered fresh at check time**, not automatic transaction authorization.

For sensitive actions, reauthorization at commit/transaction boundaries may be necessary. Test policy **per action**, without promising in-flight requests automatically abort the instant TTL expires or revocation occurs.

## 16. HTTP Integration: AS Stub and RFC 7662 Responses

### 16.1. Why Mocking the Delegate Is Not Enough

When mocking `OpaqueTokenIntrospector`, tests do not prove:

- HTTP POST targets the right introspection URI.
- `Content-Type: application/x-www-form-urlencoded` and the `token` field are correct.
- RS caller Basic/mTLS/private_key_jwt credential is valid.
- AS `active:false` responses are parsed properly.
- Caller HTTP 401 is distinct from Bearer invalid_token.
- HTTP 429/5xx/timeouts are classified properly.
- TLS, redirects, schema, and connection pool deadlines are bounded.

You need an **HTTP stub** running at a test endpoint to verify wiring.

### 16.2. Required AS Stub Response Fixtures

**Active token:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-test",
  "exp": 1893492600
}
~~~

**Inactive token:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**Wrong caller credential:**

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

**AS outage:**

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"error":"temporarily_unavailable"}
~~~

Test `exp` should be generated from the **Clock fixture** or relative time, never hardcoding a timestamp already expired when tests run. Never use real tokens/credentials.

### 16.3. Expected HTTP Calls: Positive Cache

~~~text
Given:  Active token O, positive TTL=20s.
When:   Send request O at T0; again at T0+5s.
Then:   AS stub receives exactly ONE POST introspection.
        Both requests still run route/object authorization.
When:   Advance clock to T0+20s, send O again.
Then:   AS stub receives the SECOND POST.
~~~

If AS calls already equal 2 before TTL, the cache key context may be unstable, TTL miscalculated, or the cache not wired. If AS calls remain 1 after TTL, suspect a stale cache bug.

### 16.4. Expected HTTP Calls: Negative Cache

~~~text
Given:  AS returns HTTP 200 active=false for Token X.
When:   Send X twice inside approved negative TTL.
Then:   Both are denied; AS calls according to negative caching policy.
When:   Negative TTL expires, AS state changes to active=true.
Then:   RS revalidates (not permanently globally denied).
~~~

### 16.5. Testing AS 401 Caller

~~~text
Given:  Cache miss, AS rejects RS caller Basic secret with HTTP 401.
When:   Request with syntactically valid Bearer Token O.
Then:   RS creates no authenticated principal.
        No cache entry active:false is stored.
        AS caller error is recorded as dependency/config failure.
When:   Caller secret fixed and AS returns active=true.
Then:   New request can introspect and be assessed normally.
~~~

Do not assert `invalid_token` on an AS caller HTTP 401 error if the API contract distinguishes dependency outages.

### 16.6. Testing Real Timeouts and Deadlines

An HTTP stub intentionally delaying responses past the configured timeout:

- Capture elapsed client-visible latency.
- Count AS calls/retry attempts.
- Ensure zero principals/domain actions when state is unknown.
- Ensure connections/threads/futures are released.
- Ensure zero positive/negative token outcomes are cached from timeouts.
- Verify new introspections succeed after AS recovery.
- For HTTP 429, respect retry budgets/`Retry-After` when applicable; never overload the AS.

### 16.7. Separating Introspection Caching from HTTP Caching

The AS HTTP endpoint may return `Cache-Control: no-store`. The RS application may still manage an **in-memory metadata cache** under its own security policy; intermediate proxy HTTP response caches must never share token introspection responses across callers.

Tests:

- No public/shared CDN caches store introspection responses.
- HTTP clients/proxies never log `token=...` bodies.
- Credentialed POST responses are never reused across callers by an intermediate proxy.
- If AS/proxy directives or contracts prohibit caching altogether, honor them.
- Cache design reviews clearly identify **at which layer** the cache lives and who may read it.

## 17. Spring Security Filter Integration: Still Enforce Authorization

### 17.1. Testing with Real Bearer Headers

A MockMvc-style test:

~~~java
mvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer test-token-o"))
   .andExpect(status().isOk());
~~~

Only assert 200 when the AS stub, scope, audience, and domain ownership fixtures are all configured. Tests must verify **the exact `OpaqueTokenIntrospector` used by the Resource Server filter chain** is the caching decorator.

### 17.2. Checking Scope After a Cache Hit

~~~text
AS returns active=true, aud=orders-api, scope=orders:read

Request #1: GET /api/orders/123
  -> introspection miss, may return 200 if object authorized

Request #2: POST /api/orders/123/cancel
  -> introspection cache HIT
  -> 403 insufficient_scope
  -> no order cancellation service call
~~~

This catches the bug “authenticated once → allow all routes”.

### 17.3. Checking Audience After a Cache Hit

Token P active with aud=payments-api and scope=orders:read (deliberately conflicting). Send to orders-api twice; assert **both denied**, with zero cached allows. Never let the first wrong-audience request be rejected properly while the subsequent cache hit skips the check.

### 17.4. Checking Tenant/Object After a Cache Hit

~~~text
Token A: tenant_id=tenant-a, scope=orders:read
Request #1: /t/tenant-a/orders/1 -> authorized object
Request #2: /t/tenant-b/orders/1 -> must deny
Request #3: /t/tenant-a/orders/2 (owned by other user) -> deny
~~~

If cache keys use only subject or authentication state, cross-tenant/IDOR flaws arise easily. Test responses do not leak object existence in error details.

### 17.5. MockMvc `opaqueToken()` Helper Does Not Test Caching

~~~java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

This helper can **inject a fake Authentication directly**, bypassing Bearer extraction and AS HTTP introspection. It is useful for route authorization tests, yet **proves nothing about cache hits/misses/TTL/AS callers/timeouts**.

Keep two independent test suites:

1. **Mock principal tests:** are scope/object rules right?
2. **Bearer HTTP + AS stub tests:** do the filter, introspector, and cache actually work?

### 17.6. Missing Bearer Token Has No Valid Cache Lookup

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
~~~

A protected Bearer-only route requires a 401 Bearer challenge; **never call the AS and never reuse the “most recent token” in cache**. Test reset/request isolation across reused Servlet threads and HTTP connections so no cached principal leaks across requests.


## 18. Load Testing: Measuring Performance Alongside Security Invariants

### 18.1. Hit Ratio Is a Supporting Metric, Not the Only Criterion

~~~text
hit_ratio = cache_hits / (cache_hits + cache_misses)
as_calls_per_request = total_introspection_calls / protected_requests
~~~

A 99% hit ratio may yield high throughput yet remain **unsafe** if revoked tokens are accepted longer than policy allows. Thus every performance run must also track:

- Unauthorized acceptance rate (**security failures**, target 0 in tests).
- Revocation propagation p95/p99/worst case.
- Maximum cache metadata age/TTL compliance.
- Cache hit/miss per **approved context**, not by token label.
- AS request rate/caller 401/429/5xx, timeouts, retry amplification.
- RS p50/p95/p99 latency, threads, connection pools, queues.
- Distributed cache memory, eviction, hit ratio across active/inactive outcomes.
- Single-flight coalescing, active in-flight tasks, cancellations.
- AS recovery time and post-half-open bursts.

### 18.2. Controlled RPS Load Scenario

Hypothetical example:

~~~text
600 protected requests/second
1,000 distinct active tokens
Positive TTL 20s
AS p95 response latency 100ms
10% requests target privileged endpoints requiring fresh validation
~~~

You cannot calculate AS traffic purely from RPS and TTL: **token reuse distribution**, route policy, cache size, negative rates, concurrency, and the fraction of privileged fresh-check endpoints govern load.

Load tests must record **token cardinality**, request mix, and caching policy. Use generated token fixtures / test AS instances, never production traffic containing raw user tokens outside approved environments.

### 18.3. Calculating Retry Amplification

If the RS allows one additional retry for transient AS errors:

~~~text
1 API request with cold token:
    attempt #1 -> 503
    attempt #2 -> 503
Total AS calls = 2
~~~

If Gateway, RS, and HTTP client all retry independently, attempts multiply. Test across layers to confirm **a single retry owner or shared budget**, with a finite overall deadline; the positive cache must never “heal” errors by accepting unverified tokens.

### 18.4. Attack Test with High-Cardinality Random Tokens

Attacker sends 20,000 random Bearer strings, all returning active:false from the AS:

- Negative cache must not grow memory unboundedly.
- AS throttling and request rate limiting must not trigger a global outage.
- Circuit breaker must not treat active:false as a technical AS failure.
- One invalid token must not hold locks across all other tokens.
- Metric labels must not use raw tokens or HMAC fingerprints.
- HMAC CPU/JSON parser/timeouts remain bounded.
- Cache eviction must not turn invalid into valid.

### 18.5. Cache Warmup During Deployment

When rolling-deploying 20 RS pods, fresh L1 caches start cold. Scenarios to test:

1. New pods receive traffic via canary/ramp-up.
2. AS load increases smoothly without an instant 20× spike.
3. L2 Redis infrastructure (if used) is verified for TTL/namespaces.
4. Breakers/bulkheads do not lock out the entire system.
5. New pods never bypass validation just to meet SLOs.
6. Stale cache entries from V1 deployment are not misapplied under V2 policy.

### 18.6. Cache Metrics Should Use Low-Cardinality Labels

Example loggable event:

~~~json
{
  "component": "opaque_introspection_cache",
  "resource_server": "orders-api",
  "as_cluster": "auth-production",
  "outcome": "miss",
  "introspection_result_class": "active",
  "latency_bucket": "50-100ms",
  "cache_age_bucket": "0-5s",
  "policy_version": "v3"
}
~~~

Do not include tokens, subjects, emails, RS Basic secrets, sensitive raw `tenant_id`s, or full AS responses in metrics. For incident tracing, use correlation IDs/secure audit logs with retention/ACLs, never tokens as correlation keys.

## 19. Chaos/Fault Injection: Break Dependencies Without Breaking Authorization

### 19.1. Incident Matrix

| Fault injection | Test path | Safe outcome |
|---|---|---|
| AS read timeout | Cold cache miss | No access granted; bounded deadline. |
| AS 503 | Fresh positive cache | May continue per policy; still check aud/scope/object. |
| AS 503 | Expired cache | Fail closed, no default stale-if-error. |
| AS caller 401 | Cache miss | Classify caller auth error, not active:false. |
| AS HTTP 200 malformed | Cache miss | No positive/negative cache entry. |
| Redis unavailable | Fresh L1 | Use only unexpired entries per policy. |
| Redis unavailable | L1 miss | Bounded AS call or fail closed. |
| Event bus partition | Delayed revoke events | TTL/revocation SLO caps worst case. |
| Stale AS replica | AS failover | Measure revocation consistency, never trust foreign issuers. |
| Pod killed mid-request | Single-flight/locks | Bounded cleanup/retries, no stale principal reuse. |
| Clock rollback | TTL/exp checks | Monotonic TTL, never revive expired entries. |
| Membership DB unavailable | Domain authorization | Never treat cached active token as current tenant roles. |

### 19.2. Do Not Replace Logic Tests with Chaos

A broad chaos test returning 503 during an outage does not prove:

- `active:false` is not cached as an error.
- Cache TTL equality boundaries are right.
- Cache keys isolate issuer/tenant/caller.
- Revoke event races cannot repopulate stale positives.
- DPoP/mTLS proofs are still verified on every request.
- Wrong-audience tokens are never accepted.

Hence the test pyramid includes **deterministic unit**, **HTTP integration**, **Spring filter/domain integration**, **concurrency/distributed**, and **staging chaos** layers. Each layer owns distinct responsibilities.

### 19.3. Never Disrupt Production to Prove Caching

Run controlled faults in test/staging environments using generated tokens. If an organization holds a production game day, require owners, change control, and safety guardrails; never intentionally revoke production user tokens or take down the AS outside approved operations.

### 19.4. AS Dependency Budgets and Fail Closed

On cache miss, an RS calls the AS with:

~~~text
connect timeout <= configured budget
read timeout <= configured budget
overall deadline = bounded API auth budget
retry count = bounded and classification-aware
circuit/bulkhead = bounded
~~~

Exact numbers come from SLOs/load profiles, never a blind “3 retries × 3 seconds”. If budget runs out, **never** create a principal from an unauthenticated request; error translation can map to 503 per the API contract.

### 19.5. Recovery Testing

1. AS outage lasts longer than cache TTL.
2. Cold/expired RS requests fail closed.
3. AS recovers, breaker allows limited half-open probes.
4. New cache entries are created solely from valid introspection responses.
5. No stampede when thousands of requests resume together.
6. Previously inactive tokens remain denied.
7. Wrong audience/tenant/scope are checked on cache hits.
8. Metrics/latencies return to SLO; zero credentials in logs.

## 20. Case Study A: Revoking a Token While 30 Seconds Remain in Cache

### 20.1. Context

An `orders-api` caches successful introspection for 30 seconds to reduce AS load. Token O has:

~~~text
aud = orders-api
scope = orders:read
exp = T0 + 600 seconds
Cache entry lifetime = 30 seconds
~~~

User logs out or AS revokes the token at T0+5s.

### 20.2. Timeline

~~~text
10:00:00   Request #1 Token O, AS active=true, RS caches to 10:00:30.
10:00:05   AS revoke commits.
10:00:06   Request #2 Token O, RS cache hit.
10:00:30   Cache expired; request #3 introspects.
10:00:30   AS active=false, RS returns invalid_token denial.
~~~

### 20.3. A Serious Mistake

A developer implements sliding TTL: every cache hit adds 30s. If the user calls the API every 10s, the active cache entry can stay alive until `exp` (or longer if `exp` is forgotten), creating severe logout/revocation lag.

Tests must verify both **fixed expiresAt** and **end-to-end revocation SLO**. If the product requires logout to take effect immediately, apply event invalidation/short TTL/fresh validation policies accordingly.

### 20.4. Test Criteria

- Exactly 1 AS call for Token O within 30s if hitting non-fresh-required routes.
- Cache hits never extend `expiresAt`.
- After `expiresAt`, the RS queries the AS or fails closed.
- When AS returns `active:false`, the token is rejected.
- If event invalidation exists, entries are removed/tombstoned and races cannot repopulate.
- Never share HMAC/Redis keys with `payments-api`.
- Order object authorization still runs on every cache hit.
- Logs never record raw Token O.

### 20.5. Lesson

**Caching is not purely a speed optimization: it sets an upper bound on revocation detection latency when invalidation is absent.** Tests must verify the organization understands and accepts that upper bound.

## 21. Case Study B: AS Outage Cached as Inactive Causing a Refresh Storm

### 21.1. Context

The RS has a custom wrapper catching every exception during introspection:

~~~java
// ANTIPATTERN: gộp lỗi dependency với token inactive.
try {
    return delegate.introspect(token);
} catch (Exception error) {
    negativeCache.put(key, "inactive");
    throw new BadOpaqueTokenException("Token revoked");
}
~~~

A single AS HTTP 401 caused by an unsynchronized RS caller secret rotation results in every token getting negative-cached for 5 minutes.

### 21.2. Consequences

- User tokens remain active yet the API returns 401 `invalid_token`.
- Client SDKs refresh/re-login repeatedly thinking tokens were revoked.
- AS token issuance takes heavy extra load before the caller credential is even fixed.
- Negative cache keeps denying users even after the secret is updated.
- Monitoring reports rising inactive verdicts while the real root cause is caller auth failure.

### 21.3. Design Fix

Classify explicitly:

~~~text
RFC 7662 HTTP 200, active=false  -> Valid inactive, optional negative cache.
RFC 7662 HTTP 200, active=true   -> Valid active, bounded positive cache.
AS HTTP 401/403 caller           -> Caller authentication/config error.
AS HTTP 429/5xx                  -> Technical dependency error.
DNS/TLS/timeout                  -> Technical dependency error.
Malformed JSON / active type     -> Contract error.
~~~

Only negative-cache valid `active:false`. On dependency errors, fail closed yet **do not forge token state**; the HTTP status can be 503 if the API error mapper is designed appropriately.

### 21.4. Reproduction Test

1. AS stub returns HTTP 401 `invalid_client`.
2. Send Token O; assert zero principals and zero negative entries.
3. Switch AS stub to HTTP 200 active:true for the same Token O.
4. Resend; assert AS is called and the token can pass policy.
5. For genuine `active:false`, assert accurate negative TTL.
6. Verify Client retry/refresh budgets do not trigger storms.
7. Test RS caller secret rotation on a single pod and isolate blast radius.
8. Verify metrics track `as_caller_auth_failure` separately from `token_inactive`.

### 21.5. Lesson

**“Fail closed” does not mean “every error is an invalid token”.** Caching misclassified errors can prolong outages long after the AS recovers.

## 22. Case Study C: Multi-Tenant Cache Using the Wrong Namespace

### 22.1. Context

A shared AS serves `tenant-a` and `tenant-b` for the same `orders-api`. User-42 holds roles:

~~~text
tenant-a: ORDER_ADMIN
tenant-b: ORDER_VIEWER
~~~

The RS uses a global cache keyed by `sub=user-42` storing `role=ORDER_ADMIN` after a tenant-a request.

### 22.2. Attack Path

~~~text
Request A: Token A, tenant-a, ADMIN -> cache allow for user-42
Request B: Token B, tenant-b, VIEWER -> cache hit "user-42 ADMIN"
BUG:       Request B can perform tenant-b admin action
~~~

This is **authorization cache contamination**, not merely an introspection cache bug. Token B may be completely active and scoped to the right tenant, yet **a role from another tenant** must never be used.

### 22.3. Defenses and Tests

- Introspection metadata keyed by token + issuer/RS caller/tenant context.
- Membership/role cache keyed by **subject + tenant + policy version**.
- Object permission cache keyed by subject/tenant/object/action/policy version.
- RS validates audience/scope and tenant binding on every request.
- Test the same subject across two tenants, two tokens, and different roles; run sequentially and concurrently.
- Eliminate lingering global static/ThreadLocal principals.
- When tenant-a roles change, invalidation must not wrongly clear or expose tenant-b rights.
- Tenant offboarding prevents cached active tokens from bypassing tenant lifecycle policy.

### 22.4. Lesson

**Getting token cache TTL right is not enough if authorization cache keys are wrong.** A complete cache test suite verifies boundaries between token metadata, membership, and domain object permissions.


## 23. End-to-End Opaque-Token Cache Test Matrix from Unit to Chaos

**Convention:** Durations, HTTP responses, and cache policies below are **illustrative expectations** to turn into concrete test cases. Specific Spring Security error codes depend on configuration/version; always test no false grants, no data leaks, and clean AS outcome classification.

### 23.1. Positive Caching and Time

| ID | Scenario | Expected result |
|---|---|---|
| **CP01** | Active token, cold cache. | AS called once, metadata cached within approved TTL. |
| **CP02** | Same token/context called second time within TTL. | Cache hit; AS call count unchanged. |
| **CP03** | Cache hit but different route missing scope. | 403 insufficient_scope, no bypass. |
| **CP04** | Cache hit but object belongs to another owner/tenant. | Domain deny 403/404; no leak. |
| **CP05** | Cache hit just before TTL boundary. | Hit while entry still has remaining time. |
| **CP06** | **now == expiresAt**. | Expired, no hit. |
| **CP07** | now past TTL. | Re-introspect or fail closed if AS down. |
| **CP08** | Multiple consecutive cache hits. | Never resets fixed `expiresAt`. |
| **CP09** | Approved TTL=0. | Zero positive cache reuse. |
| **CP10** | Negative/overflowing TTL config. | Reject/clamp per documented safe policy. |
| **CP11** | Cache entry evicted before TTL. | Revalidate; never auto-grant access. |
| **CP12** | Cache library ticker differs from application Clock. | Test exact time-source interaction. |
| **CP13** | RS wall clock jumps backward. | Never revives expired entry. |
| **CP14** | Timezone changes. | Absolute TTL/exp behavior unchanged. |
| **CP15** | Token exp=T0+12s, TTL=30s. | Cache expiry never exceeds T0+12s. |
| **CP16** | now==token exp. | Reject expired token. |
| **CP17** | AS active:true but exp already passed. | Reject per temporal contract. |
| **CP18** | AS response arrives after token exp. | Do not cache positive entry. |
| **CP19** | Missing exp when strict profile requires exp. | Contract deny, no positive cache. |
| **CP20** | Missing exp when AS-managed profile allows it. | Approved finite TTL; never infinite. |
| **CP21** | exp is String/NaN/out-of-range. | No unsafe coercion, reject malformed contract. |
| **CP22** | Exp uses Unix seconds but code assumes milliseconds. | Test catches conversion bug. |
| **CP23** | Future nbf. | Never grant access before nbf per policy. |
| **CP24** | Fresh iat yet revoked token. | Never treat iat as proof of active state. |

### 23.2. Negative Caching and Error Classification

| ID | Scenario | Expected result |
|---|---|---|
| **CN25** | AS HTTP 200, Boolean active:false. | Optional negative cache with dedicated TTL. |
| **CN26** | Active:false within negative TTL. | Deny, AS call count matches policy. |
| **CN27** | Exact moment negative TTL expires. | Re-introspect or deny per freshness policy, never hold stale. |
| **CN28** | Token becomes active:true after negative TTL. | Revalidation detects it, no infinite denial. |
| **CN29** | AS HTTP 200 String active:"false". | Invalid schema; never negative-cache. |
| **CN30** | AS HTTP 200 missing active. | Invalid schema; no positive/negative cache. |
| **CN31** | AS HTTP 200 HTML/login page. | Reject wrong endpoint/schema. |
| **CN32** | AS HTTP 401 caller invalid_client. | Fail closed; **never** negative-cache token. |
| **CN33** | AS HTTP 403 caller unauthorized. | Fail closed, never mark inactive. |
| **CN34** | AS HTTP 429. | Rate-limit classification, bounded retry, no token-state cache. |
| **CN35** | AS HTTP 500/502/503/504. | Technical error, no token-state cache. |
| **CN36** | DNS/TLS/connect/read timeout. | Unverifiable, fail closed, no token-state cache. |
| **CN37** | Caller A's negative cache queried by caller B. | Never reuse cross-caller. |
| **CN38** | Active:false counted as breaker error. | Regression test catches classifier bug. |
| **CN39** | Technical errors cached 5 minutes as inactive. | Regression test catches outage amplification. |
| **CN40** | AS recovers after caller secret rotation. | Can re-introspect without sticky cached errors. |

### 23.3. Trust Boundaries and Authorization

| ID | Scenario | Expected result |
|---|---|---|
| **CK41** | Same opaque bytes across issuer A/B. | Never reuse cross-issuer. |
| **CK42** | Same token with orders-rs/payments-rs callers. | Never reuse metadata when caller policy differs. |
| **CK43** | Token aud=payments-api sent to orders-api. | Reject despite cached active. |
| **CK44** | Token tenant-a sent to tenant-b route. | Reject despite cached active. |
| **CK45** | Token scope=orders:read used on cancel route. | Scope deny despite cache hit. |
| **CK46** | Token right tenant, object owned by another tenant. | Domain/RLS deny. |
| **CK47** | Same subject, ADMIN tenant-a, VIEWER tenant-b. | Never reuse admin role. |
| **CK48** | Policy version changes between hits. | New policy applied or invalidated. |
| **CK49** | Refresh token presented to Resource Server. | Never accepted as an active access token. |
| **CK50** | Sender-constrained token missing DPoP proof. | Deny; never use cached binding to skip proof. |
| **CK51** | mTLS-bound token using a different cert. | Deny binding. |
| **CK52** | Cache key uses subject only, omitting token. | Regression catches contamination. |
| **CK53** | Empty/malformed Bearer header. | Never read last token cache or create principal. |
| **CK54** | Opaque token bytes lowercased/trimmed. | Never mutate token identity. |
| **CK55** | HMAC key rotated. | Safe key/version handling; stale entries never revive. |
| **CK56** | Logs/metrics contain raw token or secret. | Redaction test FAILS on exposure. |

### 23.4. Revocation, Invalidation, and Races

| ID | Scenario | Expected result |
|---|---|---|
| **CR57** | AS revokes during positive TTL, no events. | Measured lag stays within approved SLO. |
| **CR58** | Revoke event reaches all RS pods. | Cache entries invalidated in proper namespace. |
| **CR59** | Event arrives late at one pod. | Worst-case lag measured. |
| **CR60** | Duplicate revoke event. | Idempotent, never crashes or revives entry. |
| **CR61** | Out-of-order revoke events. | Version/generation never flips state wrongly. |
| **CR62** | Forged revoke event. | Reject unverified event provenance or fail safe. |
| **CR63** | Event bus drops message. | Finite TTL still caps worst-case upper bound. |
| **CR64** | Active introspection response arrives after revoke event. | Never repopulates stale positive entry. |
| **CR65** | Race between generation check and cache put. | CAS/atomic fence protects invariant. |
| **CR66** | Token family/grant revoked vs exchanged descendant. | Follow AS lineage policy, do not assume automatic invalidation. |
| **CR67** | Membership revoked while token cache active. | Membership freshness policy denies within SLO. |
| **CR68** | Tenant offboarded while cache active. | Tenant lifecycle denial. |

### 23.5. Concurrency, Distributed Cache, and Recovery

| ID | Scenario | Expected result |
|---|---|---|
| **CC69** | 100 requests same token, cold cache. | Single-flight per policy, AS calls bounded. |
| **CC70** | 100 requests same active:false token. | No principal, no breaker technical-error increment. |
| **CC71** | 100 requests same token during AS timeout. | No sticky cached error, bounded retries/deadlines. |
| **CC72** | Same raw token, 2 callers/issuers. | Never coalesce tasks cross-context. |
| **CC73** | Leader cancels while followers wait. | Proper cleanup and consistency. |
| **CC74** | Revoke occurs mid-flight in single-flight. | Zero stale cache repopulation. |
| **CC75** | 10k entries expire simultaneously. | Bounded stampede/AS load. |
| **CC76** | L2 entry has 5s left, promoted to L1. | L1 does not reset TTL to a full 30s. |
| **CC77** | Redis down while L1 has TTL remaining. | Fresh entries usable per policy. |
| **CC78** | Redis down and L1 miss. | Bounded AS call or fail closed. |
| **CC79** | AS down and positive cache expired. | Fail closed, no stale-if-error. |
| **CC80** | AS region failover with replica revoke lag. | Worst-case revocation propagation measured. |
| **CC81** | Rolling deploy with differing V1/V2 cache schemas. | Versioned decode/invalidate, no grants from wrong schema. |
| **CC82** | Cache max-size/eviction under token flood. | Bounded memory, no privilege escalation. |
| **CC83** | Cache entry metadata modified externally. | Reject tampered/untrusted values; no principal. |
| **CC84** | AS recovers after outage. | Bounded half-open probes, no recovery stampede. |

### 23.6. End-to-End HTTP / Spring Security

| ID | Scenario | Expected result |
|---|---|---|
| **CE85** | No Authorization header on protected route. | 401 Bearer challenge; zero cache/AS token lookups. |
| **CE86** | Bearer active Token O, cache miss. | AS stub receives POST form and valid RS credential. |
| **CE87** | Bearer Token O, cache hit. | AS stub call count does not increase. |
| **CE88** | Bearer Token O, route missing scope. | 403 per scope policy despite cache hit. |
| **CE89** | Wrong AS caller Basic secret. | Dependency error; never becomes invalid_token. |
| **CE90** | AS HTTP 200 active:false. | 401 invalid_token, not caller-error. |
| **CE91** | AS unavailable, cache miss. | Fail closed; HTTP dependency mapping per contract. |
| **CE92** | Spring MockMvc `opaqueToken()` passes yet cache bean unwired. | HTTP Bearer + AS stub test catches missing wiring. |
| **CE93** | Gateway caches token O while backend expects token P. | Zero parser/identity confusion; obeys trust contract. |
| **CE94** | Public health route without Bearer. | Public route works; protected APIs never fail open. |
| **CE95** | L1 cache hit while current order permission was revoked. | Object-domain authorization denies. |
| **CE96** | AS redirects to untrusted host. | Never forwards raw token/RS caller secret; fail closed. |

### 23.7. General Acceptance Criteria

A test suite passes only when:

- **No credential is ever authorized outside issuer/audience/scope/tenant/expiry/sender/object policy.**
- Cache hits/misses and AS call counts are measured accurately at time boundaries.
- Technical errors are never converted into positive or negative token outcomes.
- Revocation lag is measured, has an owner, and falls within the approved SLO.
- Concurrent races never repopulate stale positive caches after invalidation.
- Cross-caller/issuer/tenant/RS contamination equals **0** in tests.
- AS/Redis outages never result in fail-open behavior.
- Metrics/logs never leak Bearer tokens, caller secrets, or unnecessary PII.
- CI runs reproducible test layers instead of relying on real sleeps or waiting for random incidents.


## 24. Runbook: When Introspection Caching Causes Security or Availability Failures

### 24.1. Symptom Triage

| Symptom | Likely cause | Investigation priority |
|---|---|---|
| Revoked token still succeeds against API | Overly long TTL, sliding expiry, AS replica lag, dropped invalidation event. | Measure entry age/exp and revoke→reject timeline. |
| Expired token still yields a principal | TTL not capped to exp, seconds/ms bug, clock rollback. | Fake clock/temporal tests and cache put code. |
| Missing scope yet POST succeeds after GET cache hit | Globally cached authenticated/allow decision. | Post-cache route policy; cached authorities. |
| Tenant-a token works at tenant-b | Cache key missing tenant, shared subject role cache, wrong route validator. | Cache namespaces/tenant binding/DB RLS. |
| AS caller 401 yet Clients receive invalid_token | Technical error negative-cached or wrong exception mapper. | Outcome classifier/RS secret rotation. |
| AS recovered yet tokens remain denied | Cached AS failures/overly long negative TTL. | Negative cache entries/caller-specific namespaces. |
| Every request calls AS despite caching enabled | Unstable key encoding, TTL=0, key version drift, or unwired bean. | Cache hit metrics/call counts/RS filter wiring. |
| AS load spikes right after deployment | Cold L1 caches, mass expiry, missing coalescing. | Cache population/single-flight/AS capacity. |
| HTTP threads fill up when AS is slow | Unbounded timeouts/retries/pools/bulkheads. | Connection pool, deadlines, and queue metrics. |
| Redis invalidated yet one pod still accepts token | Stale L1, missed event, TTL reset, repopulation race. | Pod-specific cache age/event offsets/generation. |
| Cache memory grows with random invalid tokens | Unbounded negative cache, high-cardinality keys. | Capacity limits/eviction/rate limits. |
| Logs contain Bearer tokens or caller secrets | HTTP debug/cache tracing, Redis key logging. | Security incident/rotation/redaction. |

### 24.2. 16-Step Response Procedure

1. **Scope impact:** RS/service, API route/action, tenant, issuer/AS cluster, region, timestamps, and release.
2. **Identify cache type:** positive/negative introspection, membership, authorization decision, gateway, L1/L2.
3. **Never enable fail-open:** keep Bearer validation, audience, scope, and tenant/object policy enforced even while AS/Redis fail.
4. **Check HTTP outcome from AS:** proper Boolean `active:true/false`, or caller 401, 429/5xx, timeout, malformed?
5. **Inspect cache key namespace:** issuer, RS caller, tenant, resource, policy version, and token type.
6. **Inspect entry timestamps:** `verifiedAt`, `expiresAt`, approved TTL, `exp`, clock source.
7. **Inspect negative entries:** did anything cache technical errors as inactive?
8. **Inspect revoke commits and propagation:** event logs (without raw tokens), AS replicas, L1/L2 invalidation.
9. **Check races:** did an active AS response arrive after a revoke event without an atomic check/put fence?
10. **Check Spring wiring:** is `SecurityFilterChain` using the right custom `CachingOpaqueTokenIntrospector` bean?
11. **Check domain policies:** do scope/tenant/object decisions run on cache hits?
12. **Check AS traffic:** hit/miss/coalescing, retries, breakers/bulkheads, stampedes after TTL/deploy.
13. **Canary with test tokens:** active/false/wrong audience/missing scope/expired/AS outage.
14. **If credentials leaked:** halt logging/egress, assess rotation/revocation and copies inside caches/backups.
15. **Controlled recovery:** invalidate affected namespaces/keys, verify AS HA consistency, canary rollout.
16. **Postmortem:** security impact, detection lag SLO, regression tests, owners, and process changes.

### 24.3. When Cache Accepts a Revoked Token

Priority actions:

- If unauthorized data access or token replay is indicated, follow your security incident plan.
- Temporarily **disable caching** or reduce TTL via change control if AS capacity permits; never assume disabling cache is harmless under heavy load.
- Invalidate relevant positive entries via protected keys/fingerprints; never paste raw tokens into incident tickets.
- Check which pods/regions still hold entries and which AS replicas still return active.
- If the revoke event consumer failed, restore event delivery/fencing and controlled replay.
- Check cache-key HMAC versions; after key rotation, old entries may linger in L1/Redis.
- Measure from revoke commit to **last accept**, not just when one pod started denying.
- Add regression tests reproducing the root cause (sliding TTL, TTL reset, race, namespace, replica lag).

### 24.4. When Cache Causes Legitimate Tokens to Be Denied

If the AS returned caller 401 or 503 and a wrapper negative-cached it:

1. Separate **AS HTTP status** from `active:false` inside the body.
2. Check RS caller secret/cert/registration.
3. Purge false-negative cache entries cleanly by controlled namespace/version.
4. Ensure technical errors can no longer be recorded as `inactive`.
5. Test after AS recovery that valid tokens re-verify cleanly.
6. Monitor Client refresh/login storms and curb retry amplification.
7. Never convert exceptions into `active:true` merely to bring back 200 responses.

### 24.5. When Redis Is Unavailable

- If L1 cache remains fresh per TTL/exp, requests can proceed per policy.
- On cache miss when AS is available, call AS with bounded deadlines/capacity; watch AS overload.
- If both Redis and AS are down, protected cache-miss requests must fail closed.
- Never serve stale entries from backups/restores past `expiresAt`.
- Never enable `permitAll` or a fixed default principal.
- Restore Redis with clock/TTL integrity tests and versioned cache formats.
- Recover traffic gradually to prevent stampedes.

### 24.6. When Raw Opaque Tokens Are Found Exposed in Cache/Logs

An exposed opaque Bearer token can still be replayed to the matching audience during its lifetime. Assess:

- Which tokens/callers/tenants were exposed, timestamps, and retention.
- How much longer access tokens remain active/unexpired, and whether the AS can revoke them.
- Whether RS introspection caller Basic/mTLS/private_key_jwt secrets leaked alongside tokens.
- Logs, APM, Redis snapshots, heap dumps, queues, exports, and backups.
- Whether sender-bound tokens (DPoP/mTLS) were used and whether proof keys were exposed.
- Which rotation/revocation actions incident policy demands and how revocation caches are affected.
- Replay blast radius: exact issuer/audience/tenant; do not assume every token accesses every API.
- Store evidence via correlation IDs/restricted access; never include raw tokens in reports.

## 25. Checklist for Designing, Implementing, and Testing Caching

### 25.1. Introspection Contract

- [ ] AS and RS agree on introspection URI, auth method, metadata profile, and errors.
- [ ] Cache uses only outcomes **from a trusted AS** over verified TLS/issuer/caller.
- [ ] `active` is verified as strict Boolean, never coerced from String.
- [ ] HTTP 200 `active:false` is distinct from caller HTTP 401/429/5xx/timeouts.
- [ ] `aud`, `scope`, `iss`, `exp`, token type, and tenant claims follow the contract.
- [ ] Refresh tokens are never accepted as Bearer access tokens at the RS.
- [ ] Sender-bound DPoP/mTLS tokens verify proofs per request according to profile.
- [ ] No-Bearer requests never query the AS or fetch previously cached principals.

### 25.2. Positive Cache

- [ ] Positive entries store only valid metadata/token evidence.
- [ ] TTL is finite and aligned with revocation SLO and API sensitivity.
- [ ] TTL never exceeds token `exp` or approved freshness bounds.
- [ ] `now == expiresAt` is treated as expired.
- [ ] Cache hits never reset fixed expiry.
- [ ] Missing `exp` follows an explicit AS contract.
- [ ] Token `exp`/`nbf`/`iat` are parsed with the right type and unit.
- [ ] Cache hits still verify scope, audience, tenant, object, and current membership.
- [ ] `allow=true` is never cached globally across all routes/actions.
- [ ] Mutable principals/metadata are safe from cross-thread mutation.
- [ ] Cache values containing PII obey minimization/ACL/retention policies.

### 25.3. Negative Cache and Technical Errors

- [ ] Only valid `active:false` outcomes are cached when permitted by policy.
- [ ] Negative TTL and max size are dedicated and bounded.
- [ ] Timeouts, AS caller 401/403, 429/5xx, and malformed responses are never cached as inactive.
- [ ] Negative cache keys isolate issuer/RS caller/tenant contexts.
- [ ] Upon AS recovery, revalidation works cleanly as soon as negative TTL ends.
- [ ] Valid inactive tokens are never counted as technical AS failures in breakers.
- [ ] Client-visible error classification does not provoke refresh/login storms.

### 25.4. Cache Keys and Trust Isolation

- [ ] Keys distinguish full raw tokens; no prefix or subject-only keys.
- [ ] Appropriate trusted issuer/AS caller/resource/tenant/policy contexts are unambiguously encoded.
- [ ] Caller A's cache is never used as evidence for caller B when AS policies differ.
- [ ] `orders-api` cached metadata never grants `payments-api` access.
- [ ] Tenant-a tokens cannot be used in tenant-b even with matching subject/AS.
- [ ] HMAC secrets/key versions are protected and rotated with tests.
- [ ] No raw tokens or high-cardinality token fingerprints appear in logs/metric labels.
- [ ] Redis/shared caches have proper ACLs/serialization/retention.
- [ ] Policy version bumps/tenant offboarding invalidate stale cached permissions.

### 25.5. Revocation and Concurrency

- [ ] Approved revocation freshness SLO exists and worst-case lag is measured.
- [ ] Revocation tests cover no-event, fast-event, and delayed/dropped-event cases.
- [ ] Invalidation reaches all relevant pods/regions/caches.
- [ ] Duplicate/reordered/forged events are handled safely.
- [ ] In-flight active AS responses never repopulate stale entries after revocation.
- [ ] Generation/version fences and cache-put atomicity are tested.
- [ ] Single-flight coalesces solely within matching issuer/caller/token namespaces.
- [ ] Follower/leader cancellations, errors, and timeouts clean up in-flight state.
- [ ] Post-TTL and rolling-deploy thundering herds have load tests.
- [ ] L1/L2 cache promotion never resets absolute expiry.
- [ ] Redis unavailable / AS unavailable never creates fail-open paths.
- [ ] AS replica failover is tested for token-state consistency.

### 25.6. Spring Security and HTTP Tests

- [ ] The `OpaqueTokenIntrospector` decorator is genuinely wired into `SecurityFilterChain`.
- [ ] Unit tests use fake Clock/Ticker for boundaries, never long real sleeps.
- [ ] HTTP AS stub tests POST forms, RS caller secrets, and active false/errors.
- [ ] Spring MockMvc sends `Authorization: Bearer test-token` through real filters.
- [ ] The `opaqueToken()` helper is scoped strictly to authorization tests, not HTTP/cache tests.
- [ ] Active tokens with right scope/aud are allowed only when object policy succeeds.
- [ ] Cache hit missing scope → 403, zero business side effects.
- [ ] Cache hit wrong audience/tenant → deny.
- [ ] Expired token → deny even if still present in cache.
- [ ] AS caller HTTP 401/503/timeout → fail closed, exact error contract.
- [ ] Custom 503 exception mapping is integration-tested for your version.
- [ ] WebFlux (if used) employs reactive caches/clients without blocking the event loop.

### 25.7. CI/CD, Monitoring, and Operations

- [ ] CI runs unit boundary tests and HTTP AS stub tests.
- [ ] Staging runs concurrency/Redis/chaos suites on an approved schedule.
- [ ] Regression tests deliberately attempt cross-issuer/cross-tenant contamination.
- [ ] Load tests report AS calls per request, hit/miss, p95/p99, memory/queues.
- [ ] Metrics separate `active:false`, technical dependency errors, and caller auth failures.
- [ ] SLOs measure revoke commit→last RS rejection, not merely averages.
- [ ] No raw Bearer tokens, secrets, or PII appear in dashboards/traces.
- [ ] Runbooks exist for stale active caches, false negative caches, Redis/AS outages, and credential leaks.
- [ ] Secret rotation, policy version bumps, and cache invalidation support canary/rollback.
- [ ] Cache size, key length, and negative-entry budgets limit token-guessing DoS.


## 26. Common Misconceptions and Anti-Patterns

| Misconception | Correct understanding |
|---|---|
| “RFC 7662 requires the RS to cache introspection.” | Caching is an implementation choice, not required by the RFC. |
| “Once active, a token stays active until exp.” | Grants can be revoked/disabled before exp. |
| “AS returning HTTP 200 means the token is active.” | RFC 7662 uses HTTP 200 with `active:false`. |
| “With a cache, checking exp is unnecessary.” | Positive caches must never exceed profile expiry. |
| “Cache TTL=30s means the token expires in 30s.” | Cache TTL and token lifetime are separate bounds. |
| “Higher cache hit ratio always means safer.” | High hits prove nothing about revocation freshness or scope/tenant policy. |
| “Each cache hit can extend expiry by 30s.” | Sliding TTL without revalidation prolongs stale active tokens. |
| “No exp in AS response means the token never expires.” | Exp is optional; AS profiles/RS cache policy must remain bounded. |
| “Nbf and iat can replace exp.” | Nbf is not-before, iat is issued-at; neither replaces expiry. |
| “Unix timestamp seconds and milliseconds are identical.” | Unit mismatches cause severe security bugs. |
| “Testing TTL with Thread.sleep is enough.” | Slow/flaky, poor at equality boundaries; prefer fake Clock/Ticker. |
| “Application Fake Clock controls Redis/Caffeine TTLs.” | You must control the cache implementation's actual time source. |
| “Cached active metadata grants access to every route.” | Scope/object/tenant policy is still needed per request. |
| “Read-scoped token can cancel if cache hits.” | Missing scope must deny even with fresh cached metadata. |
| “Audience checks aren't needed on cache hits.” | Cached active does not turn a payments token into an orders token. |
| “Shared AS means every RS shares cache keys by token.” | Caller/issuer/audience/tenant boundaries can differ. |
| “Keying by sub suffices since a user has one identity.” | Users have multiple tokens/tenants/roles/scopes and sessions. |
| “Hashing the raw token equals encryption.” | Hashing/HMAC does not protect cached metadata values; ACLs/retention are still needed. |
| “Opaque tokens are hard to guess so logging hashes/fingerprints is harmless.” | Logs/metrics create correlation/PII risks; raw tokens are credentials. |
| “HTTP 401 from introspection means inactive token.” | Could be a wrong RS caller credential; token remains unverified. |
| “AS timeout should negative-cache active:false.” | Timeout is a technical error with zero evidence of an inactive token. |
| “AS 503 should positive-cache active=true to boost uptime.” | That is a fail-open security bypass. |
| “Fail closed means every error becomes invalid_token.” | Fail closed means granting no access; technical outages have separate error semantics. |
| “active:false is an AS failure for the circuit breaker.” | It is a valid denial; counting it as an error enables token-guessing DoS. |
| “Negative caching is harmless since it only denies.” | Long TTLs cause false denials after AS/replica recovery. |
| “Every caller sees the same active verdict for a token.” | The AS may mask metadata/state depending on caller authorization. |
| “Revoke commit at AS means all RS instances already deny.” | Replica/cache/event lag creates a detection window. |
| “Once an invalidation event arrives, stale entries are gone forever.” | In-flight active responses can repopulate after events without fencing. |
| “Deleting the key suffices; atomicity isn't needed.” | Check-then-put races can revive stale caches. |
| “Sending one revoke event to pod A is enough.” | All relevant pods/caches/regions require policy propagation. |
| “L1 cache can reset TTL when loading from L2.” | Must never exceed absolute freshness from AS validation time. |
| “Redis down means serving stale entries indefinitely is fine.” | Once TTL expires, evidence is missing; fail closed. |
| “When circuit breaker opens, skip token checks.” | Breakers shed AS calls; they never manufacture auth evidence. |
| “Single-flight keyed by raw token is enough.” | Must include issuer/caller/tenant/resource trust context. |
| “100 concurrent misses naturally make 100 AS calls.” | Can coalesce/bulkhead; test capacity policy properly. |
| “Coalescing succeeded means all requests get the same action.” | Share introspection only, never share object authorization. |
| “Cache eviction is a security bug because tokens vanish.” | Eviction triggers revalidation, granting zero new rights; AS load is the operational risk. |
| “JWT tests and opaque tests are identical.” | Local JWT verification differs from remote opaque introspection/caller errors/caches. |
| “MockMvc opaqueToken() suffices to prove caching.” | The helper injects a principal, skipping AS calls and caches. |
| “Having an AS stub removes the need to test the Spring filter chain.” | Beans may be unwired or Bearer resolvers bypassed. |
| “HTTP 503 happens automatically when introspector throws RuntimeException.” | Mapping/entry point/filters must be implemented and tested per version. |
| “A read-only GET skips object policy on cache hits.” | GET can still read PII or another user's records. |
| “DPoP/mTLS proof was cached once the token returned active.” | Sender proof/binding requires validation per profile and current request. |
| “Cached user role in tenant-a works for tenant-b.” | Role caches must bind tenant/policy, never take global max roles. |
| “Without a token, fall back to the last cached principal.” | That is authentication bypass and cross-request leakage. |
| “AS failover replica returning 200 proves revocation works.” | Token-state consistency and revoke-lag tests are still required. |
| “Load tests only need latency and hit ratio.” | Must measure unauthorized accepts, revoke SLO, AS errors, and zero leaks. |
| “Adding retries always improves AS outages.” | Retry storms can overload AS/RS; use bounded budgets. |
| “HTTP cache no-store is identical to an app introspection cache.” | Separate HTTP intermediaries, app caches, and AS/RS contracts. |
| “Testing cache once before deploy is enough.” | Secret rotations, AS policy, schemas, multi-region, and concurrency evolve behavior. |

## 27. Self-Check Questions

1. Why do opaque access tokens commonly require RFC 7662 introspection at the Resource Server?
2. Is introspection caching required by RFC 7662?
3. How does a positive introspection cache differ from a negative cache?
4. Why is HTTP 200 from introspection alone not enough to prove a token is active?
5. When the AS returns `active:false`, how may the cache handle it?
6. When the AS returns caller HTTP 401, why must the token not be negative-cached?
7. How does an AS timeout differ from a revoked token?
8. Why must cache hits continue verifying audience and scope?
9. When a token only holds `orders:read`, why must a cache hit not permit `orders:cancel`?
10. When a token with audience `payments-api` is sent to `orders-api`, what is the right outcome?
11. Why should membership/role caches not be keyed solely by user subject?
12. How do caching token metadata and caching business authorization decisions differ?
13. Explain approved positive TTL and token expiration with a numerical example.
14. With a 30s TTL and only 12s remaining until exp, what should the effective expiration be?
15. At `now == expiresAt`, is the cache entry still considered fresh?
16. Why can a sliding cache TTL extend revocation lag?
17. How do you design a test proving hits do not reset absolute `expiresAt`?
18. How do fake `Clock` and monotonic `Ticker` differ in cache testing?
19. Why is `Thread.sleep(30000)` unsuitable for boundary unit tests?
20. If an active AS response arrives after token `exp`, what should the RS do?
21. When the AS omits `exp`, what two valid policies must be distinguished?
22. What risks come from mixing up Unix seconds and milliseconds?
23. When the AS returns `nbf` in the future, what condition must the cache obey?
24. Can `iat` replace active/revocation state?
25. Why can briefly caching AS `active:false` still cause false denials?
26. If AS caller A gets inactive, may caller B reuse that negative entry?
27. Name the components that belong in a cache key namespace.
28. Why can keying solely by raw token cause issuer/caller confusion?
29. What does an HMAC token fingerprint protect, and what does it not protect?
30. When rotating HMAC secrets, how should old caches and invalidation be tested?
31. If one token appears across two tenants, what caching policy prevents cross-tenant acceptance?
32. Token revoked at T0+5s while cache expires at T0+30s: how large can revocation lag be?
33. Why does a positive cache hit after revocation not prove AS revocation failed?
34. Which components in a distributed RS architecture must receive invalidation events?
35. Reconstruct the timeline of an in-flight active response arriving **after** a revoke event.
36. How does generation/version fencing prevent stale repopulation?
37. Why does non-atomic check-generation-then-put still leave a race?
38. Does revoking an original token automatically revoke exchanged descendant tokens?
39. Why must you measure last RS rejection rather than first RS rejection when reporting revocation SLOs?
40. What is single-flight and how does it reduce AS load during cold caches?
41. Why must single-flight keys include trust context instead of only the token string?
42. Should 100 concurrent requests with the same inactive token trip the circuit breaker?
43. If the leader request cancels, what cleanup must the single-flight implementation perform?
44. Should AS outages be cached as `active:false`?
45. How can cache stampedes occur during rolling deploys or when 10k entries expire together?
46. What security bounds govern TTL jitter?
47. In an L1/L2 architecture, why must promoting an entry at second 25 not reset TTL to a full 30 seconds?
48. When Redis is down yet AS is healthy, what fail-safe options exist?
49. When both Redis and AS are down, which metadata may the RS still use to serve requests?
50. When AS fails over to a replica that has not yet received a revocation, what must be tested?
51. What methods does a JUnit fake `Clock` need to control time?
52. Why does a Mockito mock introspector fail to test HTTP caller authentication?
53. Which AS stub responses are needed to distinguish active/false/401/503/timeout?
54. How does testing the real Spring Security filter chain differ from the `opaqueToken()` helper?
55. May a request lacking a Bearer header reuse the previous request's cached principal?
56. When an RS cache hits active yet the domain object's owner changed, where is access decided?
57. Can a sender-bound DPoP/mTLS access token skip proof verification on an introspection cache hit?
58. Which metrics prove caching is effective without extending revocation past SLO?
59. When discovering that AS caller errors were negative-cached, in what order should the runbook respond?
60. Write acceptance criteria for an opaque-token introspection cache covering TTL boundaries, exp, negative errors, issuer/tenant isolation, revoke races, AS outages, 100 concurrent requests, and Redis L2 expiration.

**Remember:** Testing caching for **opaque access tokens** proves far more than fewer **RFC 7662 introspection** calls. Proper tests ensure **cached active metadata carries finite TTLs, never outlives exp/revocation freshness, never mixes issuer/RS caller/audience/tenant, and never skips route/domain authorization**. Only **HTTP 200 + Boolean active:false** from a trusted AS justifies negative caching; **AS caller 401, 429/5xx, TLS/DNS/timeouts, or malformed JSON must never be converted into inactive tokens**. Use **fake Clock/Ticker**, HTTP AS stubs, Spring Security Bearer filter integration, revocation race tests, concurrency/single-flight, L1/L2 TTLs, and chaos tests. When unexpired evidence is lacking, **fail closed**, never reuse stale principals, never log raw tokens, and measure end-to-end revocation propagation SLOs.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Reactive Opaque Tokens](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html)
- [Spring Boot Reference — Security and OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
