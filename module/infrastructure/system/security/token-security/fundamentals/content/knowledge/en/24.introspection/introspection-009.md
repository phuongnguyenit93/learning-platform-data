# Never Cache Active Status for Too Long

At **10:00:00**, the Orders API calls the Authorization Server to introspect an **opaque access token**. The result returns **active=true**, the token has one hour left before expiration, and it carries the **orders:read** scope. The Orders API caches this result for **30 minutes** to cut latency. At **10:02:00**, an administrator discovers the token was leaked and **revokes that exact access token**. The Authorization Server updates its state to **active=false**, yet the Orders API keeps trusting the cached **active=true** entry until **10:30:00**. For those 28 minutes, anyone holding the leaked token can continue attempting to read data.

The flaw does not necessarily lie in the introspection endpoint: the Authorization Server returned the new state accurately. The flaw lies in **how long the Resource Server keeps reusing an old active state without re-checking**.

**Never cache active status for too long** is the principle of bounding the lag between **a token validity change at the Authorization Server** and **the moment the Resource Server stops accepting the token**. Caching reduces introspection call overhead, yet every second **active=true** stays cached contributes to a **stale authorization window** that must be evaluated and controlled.

This lesson belongs to the **Introspection** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on RFC 7662, cache lifetimes, revocation, JWT/opaque access tokens, refresh tokens, issuers, audiences, scopes, authentication between Resource Server and Authorization Server, and mitigations against stolen or replayed tokens in OAuth 2.0/OIDC.

After this lesson, you will be able to compute **bounds on the lifetime of an active result**, design secure cache keys, distinguish positive and negative caches, handle AS outages fail-closed, use revocation events to evict caches, and test that **no stale active survives past policy**.

## 1. What Trust Problem Does Introspection Solve?

In OAuth 2.0, the **Authorization Server (AS)** issues and manages token state; the **Resource Server (RS)** protects APIs; the **OAuth client** sends an access token to request access. When a token is **opaque** (preventing the RS from reading claims and state directly from the string), the RS can use **OAuth 2.0 Token Introspection (RFC 7662)** to ask the AS about the token.

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant RS as Orders API / Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders + Bearer access token
    RS->>AS: POST /introspect, RS auth + token
    AS->>AS: Check token, state, policy, and caller
    AS-->>RS: HTTP 200, active=true, scope/aud/exp...
    RS->>RS: Check issuer, audience, scope, and order permissions
    RS-->>C: Permitted data
~~~

| Role | What It Is Authorized to Do | What Must Not Be Inferred |
|---|---|---|
| **Authorization Server** | Issue, manage, and revoke tokens; expose introspection to permitted callers | Does not decide all object-level policies on behalf of the API |
| **Resource Server** | Verify access tokens and enforce authorization for requests | Must never treat a cached active state as permanent truth |
| **OAuth client** | Present access tokens to the right resource/audience | Must never send refresh tokens or ID tokens instead of access tokens |
| **Resource Owner / user** | May grant or revoke consent per policy | An active login session does not keep a revoked token valid |

**Introspection is not the token endpoint**: it checks the state of an already-issued token, rather than exchanging authorization codes or refresh tokens for new access tokens. **Introspection is also not Resource Server authorization**: the response helps the RS decide whether to trust the token in a given context, while permission to read a **specific order** stays with the API/policy engine.

## 2. RFC 7662: What Do `active=true` and `active=false` Truly Indicate?

A basic introspection request uses **POST** over TLS, **`application/x-www-form-urlencoded`**, and must be protected by the AS via suitable caller authentication/authorization.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=<opaque-access-token>&token_type_hint=access_token
~~~

**`token_type_hint`** advises the AS to locate the token more efficiently, **not proof that the token is genuinely an access token**. The AS must rely on trusted data/state to determine the token type and validity.

### Active Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "iss": "https://auth.example.org",
  "aud": "orders-api",
  "scope": "orders:read",
  "token_type": "Bearer",
  "iat": 1795400000,
  "exp": 1795403600
}
~~~

The example uses **synthetic timestamps**, not real tokens. RFC 7662 defines **active** as a boolean; other fields may appear depending on the token, AS, and contract. **`active=true`** indicates the AS deems the token active under its policy at the **moment of response**. It **does not guarantee** that status holds minutes later and **does not let** the RS skip checking audience, scope, or resource permissions.

### Inactive Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
~~~

**HTTP 200 with `active=false` is a valid introspection outcome**, neither "token permitted" nor a system error. Under RFC 7662, for tokens that are inactive, unknown, or not permitted for disclosure to the caller, the AS typically returns **`active=false`** without revealing further token metadata.

**HTTP 401** from the introspection endpoint usually means the **Resource Server/introspection caller failed authentication**, completely distinct from a user token returning **`active=false`**. Never turn HTTP 401/5xx errors from introspection into a positive cache entry.

**Especially:** metadata **`token_type=Bearer`** describes the OAuth token usage method; this value alone **is insufficient** to prove a token is an **access token rather than a refresh token**. The RS needs a trusted token-classification contract from the AS/profile and must reject wrong-purpose tokens even if some endpoint considers them active.

## 3. Why Does Caching `active=true` Open a Security Window?

Introspection lets the AS signal when a token was revoked, invalidated due to risk, or lost issuance eligibility. Yet the RS will miss that change while trusting a stale entry in its cache.

~~~mermaid
sequenceDiagram
    participant X as Token holder
    participant RS as Orders API + local cache
    participant AS as Authorization Server
    X->>RS: 10:00:00 Bearer AT1
    RS->>AS: Introspect AT1
    AS-->>RS: active=true, exp far away
    RS->>RS: Cache true with 30-min TTL (unsafe)
    Note over AS: 10:02:00 AT1 is revoked
    X->>RS: 10:05:00 reuse AT1
    RS->>RS: Cache hit active=true (stale)
    RS-->>X: Risk of granting access if other checks pass
    Note over RS: Cache expires only at 10:30:00
    RS->>AS: Re-introspect AT1
    AS-->>RS: active=false
    RS-->>X: Reject
~~~

The window length depends on **when the AS updates state** and **how long the RS continues trusting the positive entry**, plus replication, clock skew, refresh-ahead, and delayed invalidation. With fixed-TTL caches that do not extend on hits, **the maximum cache-induced stale window is normally capped by the remaining TTL**; if each hit renews the TTL, it can stretch much further.

| Scenario | Cause of Staleness | Consequence |
|---|---|---|
| Token revoked while entry remains active | RS has not re-queried AS | Stolen tokens keep working |
| Account disabled | AS updates status/grant while RS holds cache | Denied permissions take effect late |
| Scope/grant narrowed | Cached metadata still holds broad scopes | RS may authorize actions under old scopes |
| AS locks client for abuse | Client-bound entry stays valid at RS | Client keeps calling API until revalidation |
| RS uses sliding TTL | Every request renews active entry | Attacker traffic keeps stale state alive indefinitely |
| Distributed cache misses invalidation | Some RS nodes keep old active | Inconsistent unauthorized access across nodes |

**Caching active is a performance optimization paid for in freshness; it must never become the source of truth for revocation.**

## 4. No Single TTL Fits Every System

Choosing a TTL is a **risk-based** decision; no single number fits all tokens, APIs, and organizations.

| Context | Risk Profile | Direction |
|---|---|---|
| Reading low-sensitivity public data via internal API | Lower replay impact | Short TTL may be acceptable after review |
| Viewing personal data | Risk of data exposure | Short TTL; check scope/audience and current permissions |
| Payments, password changes, admin operations | High impact from late revocation | Consider **not caching active** or requiring fresh state checks |
| Very short-lived access tokens | Token close to `exp` | TTL must never exceed expiration |
| AS emits reliable revocation events | Can actively evict entries | Combine event invalidation **with** TTL as a safety bound |
| AS lacks invalidation events | Relies solely on re-polling | TTL must reflect maximum tolerable revocation lag |

**Illustrative policy example**, not a mandatory RFC lifetime:

~~~yaml
introspectionCachePolicy:
  positiveMaxTtlSeconds: 20
  negativeMaxTtlSeconds: 0
  expiresAtSafetyMarginSeconds: 3
  highRiskOperationsBypassPositiveCache: true
  slidingExpiration: false
  staleWhileRevalidateForActive: false
~~~

Do not read **20 seconds** as an "RFC 7662 standard"; it is merely one operational choice requiring testing. Security teams should define **revocation freshness SLOs**—for instance, high-risk actions must recognize revoked tokens within a very short window—and derive TTLs, invalidation, and failure modes accordingly.

**Never treat the access token's lifetime as the default cache TTL.** An access token with **1 hour left on `exp`** does not mean **`active=true` can be cached for 1 hour**: the token could be revoked in the very next second.

## 5. Computing Safe TTLs: Bounded by `exp` and Explicit Policy

Under **RFC 7662**, when an introspection response includes **`exp`**, caches **must not retain the result past `exp`**. Yet **`exp` is only a hard ceiling, not a recommended TTL**.

For a fully verified positive entry, you can compute:

\[
TTL_{\mathrm{positive}} =
\max\left(0,\ \min\left(T_{\mathrm{policy}},\
T_{\mathrm{exp}} - T_{\mathrm{now}} - \Delta_{\mathrm{safety}}\right)\right)
\]

Where:

- **T_policy:** maximum approved positive TTL, e.g., 20 seconds.
- **T_exp:** access token expiration timestamp from the AS, typically **`NumericDate`: Unix epoch seconds**.
- **T_now:** current time on a synchronized RS clock.
- **Δ_safety:** safety margin for clock skew, request processing, and rounding.

Example with **T_policy=20s, safety=3s**:

| Time Remaining Until `exp` | Max Positive Cache TTL per Example | Reason |
|---|---:|---|
| 1 hour | **20 seconds** | Policy cap dominates `exp` |
| 15 seconds | **12 seconds** | Avoids keeping entry too close to `exp` |
| 6 seconds | **3 seconds** | Very short remaining window |
| 2 seconds | **0 seconds** | Do not store positive entry |
| Expired | **0 seconds**, deny access | Token no longer valid |

### What If Introspection Does Not Return `exp`?

RFC 7662 allows certain metadata to be optional. When **`exp`** is missing, the RS **cannot read token expiration to compute a ceiling**. Under a strict policy, **do not positively cache** unless the AS–RS contract provides a trusted expiry source and an approved explicit cache bound. Never set infinite TTLs or defaults like **"1 day if `exp` unknown."**

### Interpreting Time Correctly

- `NumericDate` uses **seconds**, not milliseconds by default.
- Never mistake a future timestamp for a fresh lifetime if the RS clock is wrong.
- Never round a 4-second remaining lifetime up to one minute.
- Once cached, enforce **absolute/fixed expiration**, never extending on cache hits.
- Verify **token `exp` on every request**, even if a cache hit returns positive due to races or clock drift.
- If the AS sends **`Cache-Control: no-store`** or the contract forbids storage, obey that cache policy.

**Mistake to eliminate:** using **`min(exp, 24h)`** and keeping active until `exp`. The proper formula must include a **short cap specific to active status**.

## 6. Three Lifetimes That Must Not Be Conflated

Operations typically involve at least three distinct timeframes:

~~~text
Token lifetime:
  iat ----------------------------- exp

One introspection result lifetime:
            introspected -> cache expires

Authorization policy freshness:
              user/role/tenant permissions may change at any time
~~~

**Token lifetime**: an access token is issued with an expiration. Even before `exp`, it can be revoked if the AS/RS supports revocation state.

**Introspection cache TTL**: how long the RS reuses a snapshot of **`active` and metadata**. This TTL must be **less than or equal to the token's remaining lifetime**, and shorter still per risk policy.

**Business authorization freshness**: if a user is removed from a tenant or permission to view an order is withdrawn, policy may require reading current state **on every request**, even while the access token and cached introspection stay active. Caching active must never replace **ownership/tenant membership** checks when risk demands fresh enforcement.

A design might **cache active for 10 seconds** while still **reading object permissions per request**, or **skip caching active altogether** on money transfers. Not every problem demands the lowest possible TTL, but you must pinpoint what needs freshness.

## 7. Positive Caches and Negative Caches Carry Different Risks

**Positive caches** store **`active=true`** and related metadata. The primary risk is **continuing to accept revoked tokens or narrowed permissions**.

**Negative caches** store **`active=false`**. Done right, this does not grant unauthorized access, yet it can wrongly reject valid tokens right after state transitions due to replication lag, new issuance, or cross-region eventual consistency.

| Outcome Type | Should You Cache? | Guidance |
|---|---|---|
| **active=true**, complete claims & AS/RS contract | May cache **briefly with fixed TTL**, never past `exp` | Evaluate revocation freshness |
| **active=false** | Usually skip or ultra-short TTL per policy | Avoid delaying newly valid tokens in eventually consistent setups |
| **401 invalid introspection client** | **Never** cache as inactive or active | Fix RS-to-AS authentication |
| **5xx / timeout / network failure** | **Never** cache as `active=true`; do not treat as revoked | Handle unavailable dependency, typically fail closed |
| **Response missing `active` or schema-invalid JSON** | Do not cache | Treat as protocol/trust failure |
| **active=true yet invalid issuer/audience/type** | Do not store as valid positive credential | Reject request and investigate AS–RS contract |

**Never apply the same TTL to positive and negative caches simply because both are HTTP 200.** Cache entries must reflect **actual `active` values and completed checks**, not HTTP status codes alone.

If an organization caches **`active=false`** for a few seconds to curb token probing or AS load, test provisioning/replication lag and **denial-of-service** risks for legitimate users. Absent a specific need, **not caching negatives** is the easiest default to reason about.

## 8. Cache Keys Must Represent the Exact Trust Context

A cache keyed solely by **user ID** or **`client_id`** is broken: one user or client can hold **multiple access tokens** with distinct audiences, scopes, expirations, grants, and statuses. Revoking token A does not mean token B is revoked, and **token A being active does not prove token B is active**.

A logical positive cache key might include:

~~~text
namespace / environment
trusted_authorization_server_id / issuer
introspection_client_id (identity of the querying Resource Server)
resource_server_id / expected_audience
token_fingerprint
policy_or_contract_version (if it affects returned metadata)
~~~

**`token_fingerprint`** should be derived via **HMAC-SHA-256 with a system secret** over the **exact full token string**, never the raw bearer token:

~~~text
cacheKey =
    "intro:v1:" +
    issuerId + ":" +
    introspectionCallerId + ":" +
    resourceServerId + ":" +
    HMAC_SHA256(cacheKeySecret, rawAccessToken)
~~~

This is an illustrative design, not an RFC 7662 required format. HMAC reduces the chance of cache keys becoming usable bearer credential copies if keys/metrics leak; **protect the HMAC key**. Unkeyed hashes can still serve as linkable user/token identifiers and require evaluation against threat models and retention.

### Why Context Matters

An AS can **filter or tailor introspection responses per caller**. For the same token, RS-A may see different metadata than RS-B. If both share one cache entry keyed only by token string, RS-B could receive undisclosed scopes/subjects or accept an active verdict invalid for its own audience.

**Cache keys do not enforce audience checks on their own.** Even when the key contains **`resourceServerId`**, the RS must still **verify `aud`/resource binding** in the response or via an AS-verified contract. If the AS omits audience, you need a **trusted contract guaranteeing introspection authorization binds the token to this RS**; never infer `active=true` means the token works at any API.

### What Not to Do

- Never put full bearer tokens into **Redis keys, log labels, metric tags**, or URLs.
- Never share one cached result across **multiple issuers** if identical token strings occur.
- Never treat `token_type_hint` as proof a token is an access token.
- Never share caches between production and staging.
- Never serialize sensitive metadata into caches lacking proper access controls or encryption.
- Never turn every request into a unique cache miss by adding random request IDs to keys; key by **stable verified trust contexts**.

## 9. JWTs vs. Opaque Access Tokens: What Needs Caching?

**Opaque access tokens** typically force the RS to query the AS or a trusted state store for status and permissions. Short caches reduce latency at the cost of slower revocation visibility.

**Self-contained JWT access tokens** let the RS verify signatures, **`iss`, `aud`, `exp`, `nbf`**, and profile claims locally. The RS may skip introspection per JWT, yet when **early revocation** is required, it can add introspection, revocation lookups, denylists, or token/grant epochs depending on design.

| Token | Verifiable Locally at RS | Freshness Risk |
|---|---|---|
| **Opaque access token** | Introspection/state source; scope/aud/policy | Positive cache stale after AS revocation |
| **JWT access token** | Signature, issuer, audience, lifetime, claims | JWT stays valid by signature/exp after revocation without state updates |
| **Refresh token** | **Not** an RS access token | Must go to AS/token endpoint; RS rejects wrong purpose |
| **OIDC ID token** | For OIDC client to verify login | RS must not accept as access token even with valid JWT signature |

**Never use short TTLs to paper over broken validation.** A validly signed JWT with the **wrong `aud`**, an active opaque token meant for another API, or an ID token presented as Bearer must be rejected **immediately**, not "cached for 5 seconds."

For self-contained JWTs, **caching parsing/signature checks** and **caching revocation/introspection state** are different optimizations. Caching an `authorized=true` verdict that bundles resource policy increases staleness risk and requires resource/action/policy keys—usually inappropriate. Prefer caching **short-lived token evidence** and running **policy evaluation** separately.

## 10. What Must Still Be Checked on Every Cache Hit?

An `active=true` cache hit **is not the final Allow decision**.

~~~mermaid
flowchart TD
    A["API receives Bearer token"] --> B{"Valid token format/transport?"}
    B -->|No| X["Reject"]
    B -->|Yes| C["Build cache key with issuer/RS/caller/token HMAC"]
    C --> D{"Positive entry within TTL?"}
    D -->|Yes| E["Use verified metadata"]
    D -->|No| F["Introspect over TLS to trusted AS"]
    F --> G{"Valid HTTP/protocol/active?"}
    G -->|No| X
    G -->|Yes| H["Check issuer, audience, token type, exp, nbf"]
    H --> I["May store short, fixed-TTL positive entry"]
    I --> E
    E --> J{"Token unexpired, right scope/audience/client context?"}
    J -->|No| X
    J -->|Yes| K{"Current resource/tenant policy allows?"}
    K -->|No| X
    K -->|Yes| L["Allow request"]
~~~

**Minimum** steps per token contract:

1. Accept only **access tokens** at APIs; never substitute ID tokens, refresh tokens, or authorization codes.
2. Determine AS/issuer **from trusted configuration**, never from unverified fields inside tokens.
3. Use cached entries only for the **exact token and trust context** before TTL expiry.
4. Check **`exp`/`nbf`** against trusted sources/profiles; reject expired tokens even if a buggy cache entry survives.
5. Verify **audience** matches the RS and **scope** covers the API method.
6. Verify **client/subject/tenant** and **object-level authorization** against current policy as needed.
7. Never reuse an Allow cached from reading **order-1** to permit reading **order-2** merely due to the same token.

**`active=true` answers token status**, not "may this user delete order-99?"

## 11. Token Revocation and Cache Invalidation Must Work Together

When an access token is **directly revoked**, the AS updates introspection status to **`active=false`**. Yet the RS learns the new state only by re-querying or receiving reliable notifications.

~~~mermaid
sequenceDiagram
    participant U as User/Admin
    participant AS as Authorization Server
    participant E as Event channel
    participant RS as Resource Server + Cache
    U->>AS: Revoke token AT1
    AS->>AS: Commit revoked state
    AS-->>U: Confirm per workflow
    AS->>E: Publish token/grant invalidation post-commit
    E-->>RS: Invalidate token fingerprint / grant epoch
    RS->>RS: Evict related active entry
    Note over RS: TTL expiration remains safety bound if event drops
    RS->>AS: Next request re-introspects
    AS-->>RS: active=false
    RS-->>U: Reject revoked token
~~~

**Event invalidation speeds up freshness; never use it as an excuse for infinite TTLs.** Events can be dropped, delayed, reordered, redelivered late, or miss an RS node. Short TTLs remain the **fallback ceiling**; for instant revocation guarantees on sensitive actions, the RS needs consistent state sources/re-verification.

### Distinguishing Types of Revocation

| Event | Effect on Tokens | What Cache Must Know |
|---|---|---|
| Revoke **AT1 directly** | AT1 is no longer active per AS policy | Evict cache for **AT1**, not just per user |
| Revoke **refresh token RT1** | Blocks obtaining future ATs from RT1/grant | **Does not automatically** mark already-issued ATs inactive unless AS revokes them |
| Revoke **authorization grant** | May invalidate related tokens depending on AS | Understand lineage and invalidation policy |
| User logs out of browser | Ends one login session | Does not equate to revoking all OAuth access/refresh tokens |
| Client disabled | AS can block new and existing tokens per policy | RS needs token/grant state if early revocation required |
| AS signing key compromised | Breaks trust anchor for JWTs signed by that key | Requires issuer/key trust action, not just clearing one token entry |

**RFC 7009** covers the token revocation endpoint; **RFC 7662** covers introspection. They are related yet distinct capabilities. When sizing cache staleness, verify **whether the AS actually marks that token inactive or only blocks future refreshes**.

## 12. Event Invalidation Across Multi-Node Resource Server Clusters

An RS cluster may span multiple applications, instances, and cache tiers:

~~~text
API gateway cache
    |
    +-- Orders API node A: in-memory cache
    +-- Orders API node B: in-memory cache
    +-- Orders API node C: in-memory cache
                |
                +-- Optional shared Redis cache
~~~

When the AS emits a revocation event, one instance may evict its entry while another that missed the event keeps accepting the token for the rest of its TTL.

Technical mitigations:

- **Versioned invalidation / grant epochs**: when grant policies change, attach version/state to caches and refresh from trusted sources where applicable.
- **Outbox pattern**: emit events consistently after committing revocation so commits never succeed while notifications vanish.
- **Idempotent handlers**: duplicate revocation events must never restore active state.
- **Event ordering**: stale "active" events must never overwrite newer revoked states; use monotonic revisions/epochs where available.
- **Cache namespaces**: prevent staging invalidations from hitting production, or issuer A from affecting issuer B.
- **Hard TTL**: active entries expire even if events never arrive.
- **No sliding renewal**: cache hits never extend active lifetime.

### Watch Out for Stale Repopulation

A subtle race:

~~~text
T0: RS request R1 starts introspection for AT1.
T1: AS revokes AT1 and emits cache eviction event.
T2: RS receives event and evicts AT1.
T3: R1's stale active=true response arrives late.
T4: RS writes active=true back into cache.
~~~

Simply "deleting from cache on event" fails if an in-flight introspection **repopulates stale data**. Use **generation/revision fences**, token/grant revocation epochs, or state re-checks before accepting late responses. Without versioning, a **short hard TTL** bounds exposure yet cannot guarantee **zero-stale post-event**.

**Distinguish trusted events from client-sent signals.** Never let arbitrary HTTP requests carrying "invalidate token X" wipe system-wide caches; invalidation channels require source authentication, authorization, and anti-abuse controls.

## 13. Protecting the Introspection Endpoint and Cache Data

An API can set ultra-short TTLs and still be insecure if it queries the **wrong Authorization Server**, uses leaked introspection credentials, or trusts forged responses.

### Channel and Caller Identity

1. RS uses the **introspection endpoint URL from trusted issuer/metadata config**, never pulling unverified URLs from JWTs or client requests.
2. Call the endpoint over **TLS** with certificate/server identity verification.
3. RS **authenticates** to the AS via registered, permitted methods: client credentials, mTLS, or system-specific mechanisms.
4. AS verifies **caller permission to introspect that token type/resource**, never disclosing to arbitrary holders of a token string.
5. Never place raw tokens in **query strings** or unprotected debug headers/logs; standard RFC 7662 requests use **form bodies**.
6. Avoid returning excessive sensitive metadata; enforce **least disclosure** where profiles/ASs support it.

**Introspection responses can carry `sub`, `client_id`, `scope`, `aud`, and timestamps**, making them privacy- and access-sensitive data. Caches storing those responses need ACLs, encryption at rest when appropriate, bounded TTLs/retention, and audits. Never export these fields as high-cardinality metric labels containing personal data.

### Protecting Key Sources and Issuer Identity

If a system accepts JWTs from multiple issuers, never let an unverified token's **`iss`** field route dynamically to an arbitrary introspection URL. Maintain an **issuer allowlist**, trusted resource/tenant mappings, and contracted AS selection. Prevent SSRF via self-declared URLs or JWKS fetches from unverified sources.

### Introspection Auth Failures Differ from Access Token Failures

Example: RS sends a revoked introspection credential:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{
  "error": "invalid_client"
}
~~~

This is illustrative; error schemas vary by AS/profile. **Never turn HTTP 401 from the introspection endpoint into `active=false` and negatively cache for hours**: record an **AS dependency authentication failure**, deny based on inability to verify the token, and fix config/credentials. Nor may you reuse stale cached positive entries to "work around" lost introspection authorization.

## 14. When the Authorization Server Is Slow or Unreachable

This is where **fail-open** bugs easily creep in:

~~~text
if introspectionTimeout:
    allowBecauseTokenLookedActiveYesterday()
~~~

This is dangerous: attackers can keep revoked tokens working by triggering infrastructure failures, or the system extends access indefinitely during AS outages.

### Default Policy Should Fail Closed

If the RS **lacks a valid positive result within TTL and trust context** and cannot reach the AS, **never allow access on an unverified token**. The RS can return an appropriate status like **503 Service Unavailable** during temporary auth dependency outages rather than equating an outage with bad user credentials. Exact HTTP codes vary by gateway/framework; what matters is **never executing the protected action**.

| State | Safe Behavior |
|---|---|
| Cache hit **`active=true`**, within TTL, policy permits caching | May proceed to check claims/business permissions per approved risk |
| Cache miss, AS returns valid **`active=true`** | Check audience/type/scope/`exp`; cache briefly if permitted |
| Cache miss, AS returns **`active=false`** | Reject; negative cache only briefly per policy or none |
| Cache miss, AS timeout/5xx | **Deny request**; return dependency error with bounded retries |
| Positive cache expired, AS timeout | **Never use stale entry** by default |
| AS returns response missing `active` or metadata | Never guess true; reject/log protocol error |
| Invalid AS/issuer cert or introspection credentials | Fail closed; never fall back to untrusted endpoints |

### Is Stale Usage Ever Allowed During Outages?

Some systems may have special availability requirements, e.g., low-sensitivity features serving cached read data, yet **allowing access on stale active is a security exception**, never the default. Any approved exception must document **API scope**, **max stale TTL**, **activation conditions**, **replay/revocation assessment**, **decision owner**, and **outage testing**. Never apply casually to payments, privilege changes, personal data, or administrative operations.

**Circuit breakers** shed load when the AS fails, yet must never mean **"AS down ⇒ allow."** Bulkheads, short timeouts, and backoff protect system resources; **they do not replace token state**.

## 15. Preventing Cache Stampedes Without Extending Access

For high-frequency access tokens, a 10–20s TTL can cause many concurrent requests to miss simultaneously and hammer introspection—a **thundering herd / cache stampede**.

One mitigation:

~~~text
request A --> cache miss ---+
request B --> cache miss ----> single-flight by cache key --> AS introspect
request C --> cache miss ---+                                 |
                                                             v
                                                One verified response
                                                             |
                        +------------------------------------+
                        |            |            |
                      A uses       B uses       C uses
                      same result within valid trust context
~~~

**Single-flight** coalesces only concurrent requests **checking the exact same token and trust context**. It **never** caches responses indefinitely or lets requests waiting for one token receive validation meant for another token.

Performance techniques to combine:

- **Bounded in-flight coalescing**: cap waiters per key and total keys to prevent unbounded memory growth.
- **Connection pooling** and appropriate TLS session reuse.
- **Short, bounded caches** with memory caps and eviction.
- **Throttling/rate limiting** invalid/random tokens so the AS is not used as an oracle.
- **Backpressure** and bounded concurrent introspection calls during AS slowdowns.
- **Per-RS local caches** instead of overly broad shared caches when isolating security contexts.
- **Batching** only when explicitly supported by an endpoint/profile contract; never stuff multiple tokens into a single standard RFC 7662 request.

### Why Refresh-Ahead / `stale-while-revalidate` Needs Care

Caching libraries often offer **stale-while-revalidate**: serving stale data immediately while refreshing asynchronously in the background. For public content, that works well. For **`active=true`**, it can **keep allowing revoked tokens** during revalidation.

Never enable `stale-while-revalidate` on **`active`** status merely because it works well for CDNs. If **prefetching before TTL expiry** is desired, update only from a **newly verified response**, enforce a **hard maximum age**, and never renew entries simply on cache hits. If the refresh check fails, never "refresh the TTL" on stale data.

**Rising AS latency is never a valid reason to blindly extend active TTLs.** Optimize introspection architecture, connections, coalescing, or token design rather than widening credential-abuse windows.

## 16. Java: Function Computing TTL Respecting `exp` and Policy

The example below illustrates **computing positive cache lifetime**, assuming the introspection response already passed schema, AS source, token type, audience, and scope checks per contract. Uses **Java 17+** with a testable clock.

~~~java
import java.time.Duration;
import java.time.Instant;

public final class IntrospectionCacheTtl {
    private IntrospectionCacheTtl() {}

    public static Duration positiveTtl(
            boolean active,
            Long expEpochSeconds,
            Instant now,
            Duration policyMaximum,
            Duration safetyMargin
    ) {
        // Never cache inactive, responses missing exp, or disabled policies.
        if (!active || expEpochSeconds == null
                || policyMaximum.isZero() || policyMaximum.isNegative()) {
            return Duration.ZERO;
        }
        if (safetyMargin.isNegative()) {
            throw new IllegalArgumentException("Negative safety margin");
        }

        Instant expiresAt;
        try {
            expiresAt = Instant.ofEpochSecond(expEpochSeconds);
        } catch (RuntimeException invalidTimestamp) {
            return Duration.ZERO;
        }

        // Subtract safety margin upfront: never accept results too close to exp.
        Duration remaining = Duration.between(now.plus(safetyMargin), expiresAt);
        if (remaining.isZero() || remaining.isNegative()) {
            return Duration.ZERO;
        }
        return remaining.compareTo(policyMaximum) < 0
                ? remaining
                : policyMaximum;
    }
}
~~~

### Testing the TTL Function

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class IntrospectionCacheTtlTest {
    private final Instant now = Instant.ofEpochSecond(1_800_000_000L);
    private final Duration policyMax = Duration.ofSeconds(20);
    private final Duration margin = Duration.ofSeconds(3);

    @Test
    void longLivedTokenStillUsesShortPolicyTtl() {
        assertEquals(Duration.ofSeconds(20),
            IntrospectionCacheTtl.positiveTtl(
                true, now.getEpochSecond() + 3600,
                now, policyMax, margin));
    }

    @Test
    void expBeforePolicyLimitTightensTtl() {
        assertEquals(Duration.ofSeconds(12),
            IntrospectionCacheTtl.positiveTtl(
                true, now.getEpochSecond() + 15,
                now, policyMax, margin));
    }

    @Test
    void tooCloseToExpirationDoesNotCache() {
        assertEquals(Duration.ZERO,
            IntrospectionCacheTtl.positiveTtl(
                true, now.getEpochSecond() + 2,
                now, policyMax, margin));
    }

    @Test
    void inactiveOrNoExpiryIsNotPositiveCached() {
        assertEquals(Duration.ZERO,
            IntrospectionCacheTtl.positiveTtl(
                false, now.getEpochSecond() + 3600,
                now, policyMax, margin));
        assertEquals(Duration.ZERO,
            IntrospectionCacheTtl.positiveTtl(
                true, null, now, policyMax, margin));
    }
}
~~~

This is a **unit test of the TTL calculation**, not a test proving the AS revoked a token. Also run integration tests against a **real test introspection endpoint** proving the RS drops stale entries on time and never elevates privileges from positive caches.

### Implementation Details to Remember

- **`expEpochSeconds`** must come from a **trusted introspection response** parsed as a strict number, never from a client-decoded JWT payload.
- The function does not check issuer, audience, token purpose, or scope itself; verify those before inserting a positive cache entry.
- When **`exp` is absent**, the example skips caching. Another system might define a contract with a tight hard TTL and sufficient trusted guarantees.
- When storing in cache, treat TTL as a **fixed expiration from verification time**. If a cache library offers **`expireAfterAccess`**, never use it instead of **`expireAfterWrite`/absolute expiration** for active caches.
- Compute TTL using synchronized wall clock, then enforce entry age via a **monotonic clock** to prevent wall-clock adjustments from extending entries.
- Redis cache TTLs may round to whole seconds; near `exp`, prefer **not caching** over rounding up past the ceiling.

## 17. Java: Never Return Allow Directly from Cached Active

Service-style Java pseudocode for a Resource Server:

~~~java
// PSEUDOCODE: interfaces and types are assumed to exist.
// Illustrates check ordering only, not a complete OAuth library.

public AuthorizationDecision authorize(
        HttpRequest request,
        ProtectedResource resource
) {
    String bearer = extractBearerWithoutLogging(request);
    TrustedIssuerConfig issuer = issuerRouter.resolveFromTrustedConfiguration(
        request, resource
    );

    CacheKey key = cacheKeyFactory.hmacKey(
        issuer.id(),
        introspectionCaller.identity(),
        resource.expectedAudience(),
        bearer
    );

    VerifiedTokenMetadata token = positiveCache.getIfFresh(key);
    if (token == null) {
        IntrospectionResponse response =
            introspectionClient.postToTrustedEndpoint(issuer, bearer);

        if (!response.isValidProtocolResponse() || !response.isActive()) {
            return AuthorizationDecision.reject();
        }
        token = tokenVerifier.verifyTrustedIntrospectionResult(
            issuer, resource.expectedAudience(), response
        );

        Duration ttl = ttlPolicy.positiveTtl(
            token.isActive(),
            token.expEpochSeconds(),
            clock.instant(),
            Duration.ofSeconds(20),
            Duration.ofSeconds(3)
        );
        if (!ttl.isZero()) {
            positiveCache.putFixedTtl(key, token, ttl);
        }
    }

    // Mandatory even on cache hits:
    if (!token.isAccessTokenFor(resource)
            || token.isExpired(clock.instant())
            || !token.hasRequiredScope(request.operation())) {
        return AuthorizationDecision.reject();
    }
    if (!currentAuthorizationPolicy.mayAccess(
            token.subject(), token.clientId(),
            resource.tenant(), resource.objectId(),
            request.operation())) {
        return AuthorizationDecision.reject();
    }
    return AuthorizationDecision.allow();
}
~~~

**The types and APIs above do not exist out of the box**: use a maintained OAuth/RS framework. Specifically, **`isAccessTokenFor(resource)`** requires an AS–RS contract distinguishing token purpose and audience; **`isActive()`** reflects AS-verified source data, never a client-supplied boolean. **`introspectionClient`** must separate network `401`/`5xx`/timeouts from **`active=false`** responses rather than calling **`reject()`** in a way that mislabels an AS outage as permanent missing permissions.

### Java HMAC Cache Fingerprint

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public static String tokenFingerprint(byte[] hmacKey, String rawToken)
        throws Exception {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
    byte[] digest = mac.doFinal(
        rawToken.getBytes(StandardCharsets.UTF_8)
    );
    return HexFormat.of().formatHex(digest);
}
~~~

This standalone method **must be placed inside a class** to compile. **`hmacKey`** must come from a secure secret/key manager, never hardcoded in source or embedded in cache keys. The fingerprint is just **one component** of the cache key; also namespace by issuer, environment, caller, and resource context. Cached values remain sensitive even without raw bearer tokens.

### When the AS Returns `active=false`

Reject the token and delete any corresponding positive entry. **Never retain an old `active=true` entry when the AS just returned `active=false`.** With trusted invalidation events, also prevent late-arriving stale introspection responses from writing `true` back.

## 18. Never Cache All Business Permissions Along with Active

A common API mistake:

~~~text
cache[token] = {
  active: true,
  canReadAnyOrder: true
}
~~~

If a user could read **order-1** at 10:00, that **does not prove** they can read **order-2**, or remain in `tenant-A` at 10:05. Caching an **authorization result** stripped of resource/action/tenant context creates **Broken Object Level Authorization (BOLA)**.

### Separating Two Types of Caches

| Cache | Content | Recommendation |
|---|---|---|
| **Token introspection cache** | Active status and token metadata from AS | Short TTL, issuer/RS-bound, never past `exp` |
| **Business data cache** | Order data or API response bodies | Independent TTL and distribution ACLs; never use active to bypass authz |
| **Authorization decision cache** | Policy verdicts by subject, tenant, action, resource | Only with full keys and invalidation; usually ultra-short TTL or uncached |
| **JWT verification key cache (JWKS)** | AS public keys | Managed per key rotation/trust policy; **never** equate key TTL with active token TTL |

An access token with **`aud=orders-api, scope=orders:read`** still forbids reading another tenant's orders. For sensitive systems, check **current membership**, resource state, and ABAC/RBAC policy per request; introspection cache provides **identity/token evidence** only.

**Never renew an active cache entry when business operations succeed.** Reading orders 100 times grants the token zero extra lifetime.

## 19. Rate Limiting and the Cost of Ultra-Short TTLs

Skipping caches or setting multi-second TTLs can generate heavy AS load. That is a **real performance engineering problem** that must not be ignored—yet it must be solved through measurement rather than blindly bumping TTLs to 30 minutes without review.

### Simple Estimation

Suppose an RS handles 2,000 requests/second across ~100 actively reused access tokens; with a 20-second TTL and effective cache coalescing, introspection volume for those tokens stays a tiny fraction of total API requests. Yet if every request carries a **brand-new/random** token, nearly every request misses cache.

Therefore:

- Monitor **cache hit ratio** and **distinct token fingerprint counts** over time without collecting raw tokens.
- Apply **rate limits** to introspection per caller/tenant/client and abnormal patterns.
- Bound response sizes, connection pools, timeouts, and concurrency.
- Shed overload with **backpressure**, never by **allowing stale**.
- If the AS cannot meet demand, re-evaluate architectures such as short-TTL JWTs + revocation mechanisms, or a dedicated centralized state service with defined SLAs.

### Watch Cardinality and Cache Eviction

An attacker can send millions of fake bearer strings. If the RS allocates unbounded negative cache entries or token-keyed metric labels, memory exhausts. **Cache size caps**, HMAC keys, negative cache policies, and input limits are mandatory infrastructure protections.

**Never drop cache validation just to boost hit rates.** A cache's value is reducing redundant checks within an **approved freshness window**, not inflating hit-rate dashboards.

## 20. Observing Revocation Lag Without Logging Credentials

To verify "never cache too long," operations must measure **actual freshness**, not merely configured TTLs:

| Metric | What It Shows | Notes |
|---|---|---|
| **positive_cache_ttl_configured** | Policy TTL ceiling currently applied | Split by environment/API risk tier |
| **introspection_cache_hit_ratio** | Cache efficiency | Not a standalone security metric |
| **active_result_age_at_use** | Age of active verdict when RS relies on it | Histogram; never log tokens |
| **revocation_detection_latency** | Time from AS commit revoke to RS denial | Measured safely in tests/canaries |
| **introspection_latency** | AS/network latency | Separate p50/p95/p99 |
| **introspection_error_rate** | 401/403/5xx/timeouts/schema errors | Never lump `active=false` into infra errors |
| **invalidation_delivery_lag** | Delivery delay of revoke events to RS nodes | Separate lost vs. delayed events |
| **stale_repopulation_prevented** | Late stale responses blocked post-invalidation | Exposes concurrency races |
| **positive_cache_entries_without_exp** | Tokens lacking expiry ceiling | Should stay uncached per example policy |

A safe audit event:

~~~json
{
  "event": "introspection_cache_entry_rejected",
  "resource_server": "orders-api",
  "issuer_ref": "auth-main",
  "reason": "POSITIVE_TTL_EXPIRED",
  "decision": "REVALIDATE_REQUIRED",
  "request_id": "req-example-331",
  "cache_entry_age_ms_bucket": "10000-20000"
}
~~~

Never put **raw access tokens**, refresh tokens, authorization headers, introspection request bodies, or full claim responses into logs/metrics. When correlation is needed, use **request IDs** or protected HMAC token fingerprints, keeping fingerprints out of public metric labels.

### When Measuring Freshness

Timestamps for **revoke committed** at the AS and **first rejected by RS** must be measured in verifiable test conditions. Never rely on browser-reported timestamps as proof. Measure across **sustained cache hits, multi-node RSs, late events, AS timeouts, and clock skew**.

## 21. Practical Scenario: Orders API with Three Verification Layers

Assume:

~~~text
Authorization Server:
  issuer = https://auth.example.org

Resource Server:
  orders-api
  requires scope orders:read

Opaque access token AT1:
  sub = user-42
  aud = orders-api
  scope = orders:read
  exp = 11:00:00

Cache policy:
  max positive TTL = 20 seconds
  safety margin = 3 seconds
  no sliding expiration
~~~

### A. Valid Token, User Reads Own Order

At 10:00:00, RS introspects AT1; AS returns **active=true** with trusted metadata. RS creates an entry capped at 20 seconds. When the client requests `order-17`, RS checks **tenant/ownership** and grants access if current policy allows.

### B. AT1 Is Revoked at 10:00:07

Without invalidation, the RS's active entry has up to ~13 seconds remaining. **That is the designed stale window**, not "instant revocation." If business requires recognizing revocation within 5 seconds, a 20-second TTL **fails**. Lower TTL, add guaranteed invalidation, or check live at sensitive APIs.

### C. User Loses Tenant Access at 10:00:09

Even while the token remains **`active=true`**, the RS should verify **current tenant policy** if tenant changes must apply immediately. Cached introspection cannot detect every business permission change.

### D. Token Approaching Expiration

At 10:59:50, the token has 10 seconds left. With `safety=3s`, max positive TTL drops to **7 seconds**, not 20 seconds. Mistaking seconds for milliseconds when reading `exp` could cache entries for millennia—a bug that must be tested.

### E. AS Failure at 11:00:01

AT1 is past `exp`, and the active entry must also be expired. The RS **must not** allow API calls based on the 10:59:50 result. If another token misses cache while the AS fails, handle via **fail-closed policy**, never granting default access.

### F. Attacker Sends Refresh Token RT1 to Orders API

The RS must reject because RT1 is a credential for calling the **token endpoint**, not an API access token. Even if an AS returns **`active=true`** for another token class, the RS cannot skip token-purpose checks.

## 22. Test Matrix for Active Caching and Introspection

| ID | Case | Expected Result |
|---|---|---|
| **S01** | AS returns `active=true`, distant `exp`, valid issuer/aud/type/scope | RS may cache positive at most `policyMaxTTL` |
| **S02** | Cache hit before hard TTL, valid object permissions | RS still checks policy and permits if authorized |
| **S03** | Cache miss post-TTL, AS returns `active=false` | RS rejects |
| **S04** | Trusted revocation event arrives at target node | Matching cache entry evicted |
| **S05** | Valid JWT access token verified locally for signature/claims | JWT path still follows its own revocation policy |
| **F01** | Token `exp` in 1 hour, cache policy 20 seconds | Never caches active for 1 hour |
| **F02** | Token has 5s left, safety margin 3s | Positive TTL never exceeds 2s |
| **F03** | Token expired yet cache entry un-evicted due to race | RS rejects based on `exp` |
| **F04** | Introspection lacks `exp`, policy requires `exp` to cache | No positive cache entry created |
| **F05** | Introspection `exp` wrong type / milliseconds vs. seconds | Rejects invalid TTL |
| **F06** | 100 consecutive cache hits | **Never extends hard TTL** of active entry |
| **F07** | AS revokes AT1 directly while cache active | RS stops accepting within committed freshness/TTL policy |
| **F08** | AS revokes RT1 while AT1 remains valid per AS | Never assume RT revoke makes AT1 inactive; match AS state |
| **F09** | AS returns `active=false` with HTTP 200 | RS rejects; never treats 200 as Allow |
| **F10** | AS introspection returns HTTP 401 due to wrong RS credentials | Fails closed; never caches as inactive or reuses stale active |
| **F11** | AS returns 5xx or timeout on cache miss | Denies access; reports proper dependency failure |
| **F12** | Positive cache expires right as AS times out | Never uses stale entry by default |
| **F13** | Introspection response missing `active` or non-boolean | Rejects/logs protocol error |
| **F14** | Token active yet wrong `aud=payments-api` | Orders API rejects |
| **F15** | Token active yet untrusted issuer | Rejects |
| **F16** | Token active, valid `aud`, missing `orders:read` | Rejects insufficient scope |
| **F17** | Token active, valid scope, order in different tenant | Object-level policy rejects |
| **F18** | Refresh/ID token presented as Bearer to RS | Rejects wrong purpose |
| **F19** | `token_type_hint=access_token` for non-access token | Never replaces token-purpose verification |
| **F20** | Identical token string tested under two issuers/trust contexts | Cache entries isolated, no cross-issuer state bleed |
| **F21** | RS-A and RS-B have different audiences/caller identities | No shared metadata/active entry across contexts |
| **F22** | User/client holds two access tokens, one revoked | Cache keyed by token avoids revoking/confusing the other |
| **F23** | Raw bearer token accidentally used as Redis key | Test catches and forbids that storage/logging |
| **F24** | Attacker sends thousands of random tokens | Cache bounded; negative cache never exhausts memory |
| **F25** | Concurrent cache misses for same token and context | Single-flight deduplicates; never grants Allow if AS says inactive |
| **F26** | Invalidation event arrives while old introspection runs | Never repopulates `true` post-event if immediate guarantee required |
| **F27** | One RS node misses revocation event | Entry expires at hard TTL, never living forever |
| **F28** | Same-revision event delivered multiple times | Idempotent handler, never reactivates token |
| **F29** | Older event arrives after newer event | Revision/epoch protects state; active never overwrites revoked |
| **F30** | JWKS/client registry/introspection endpoint unverifiable | Fails closed; never uses caller-supplied URLs/keys |
| **F31** | Cached entry `active=true` while newer policy forbids action | Current authorization policy still denies |
| **F32** | AS returns `no-store` or contract bars caching | Positive response not cached against policy |
| **F33** | Token near `exp` with rounded-up cache TTL | No entry lives past `exp` |
| **F34** | User signs out yet OAuth token not revoked at AS | RS follows actual token/policy state; never equates all logouts with revoke |
| **F35** | Negative cache TTL too long during slow backend sync | Test catches false rejections; negative TTL tuned per policy |
| **F36** | Sensitive API configured to bypass positive cache | Every request verifies fresh state per contract |
| **F37** | Multi-node revocation detection latency measurement | Latency within committed SLA, not just config inspection |
| **F38** | Gateway/APM/debug enabled during introspection | Zero raw tokens/`Authorization`/bodies/sensitive claims logged |

### Mandatory Integration Test: Revocation Between Two Cache Hits

~~~text
Given:
    Access token AT1 valid for orders-api.
    AS introspection returns active=true, exp in 15 minutes.
    RS caches positive with policyMax=20 seconds.

When:
    t0: call Orders API, RS introspects and caches active.
    t0+5s: revoke AT1 ITSELF at AS; verify AS returns active=false.
    t0+6s: call Orders API again with AT1.
    t0+21s: call Orders API again with AT1.

Then:
    Request t0+6s may fall within stale window if policy permits.
    Request t0+21s must be rejected once cache TTL expired and AS inactive,
        or rejected earlier via invalidation.
    Continuous cache hits never extend active indefinitely.
    No API data leaks past policy-permitted lag.
~~~

**Expected timings must reflect real clocks and implementation bounds**: in this example, the entry is created at `t0` with a 20s TTL; avoid flaky tests from scheduler/network jitter, yet never "fix" a failing test by relaxing the security TTL. If the system requires **revocation visibility within 5 seconds**, the `t0+6s` test **must reject**, and your TTL/invalidation design must satisfy that SLO.

### Concurrency Integration Test When a Revoke Event Arrives

~~~text
Given:
    AT1 active at t0, RS starts introspection request R1.
When:
    AS revokes AT1 and emits event with generation G2.
    RS receives event G2, invalidates cache.
    R1's stale response (generation G1) arrives late, active=true.
Then:
    R1 must not write positive entry G1 back if
        immediate generation-based invalidation is required.
    Requests after the event must not rely on the stale entry.
~~~

If your implementation lacks generation fencing, document the **guarantee limit** and real hard TTL bound; never claim "real-time revocation" merely because Kafka/Redis pubsub was added.

## 23. Pre-Production Checklist for Active Caching

1. **Definition:** Is **`active=true`** understood as AS status at check time, not permanent authorization?
2. **Trusted source:** Does the RS call only introspection endpoints of configured/trusted issuers over TLS?
3. **Caller auth:** Does the RS use AS-permitted credentials/methods and does AS verify introspection permissions?
4. **HTTP semantics:** Is **200 `active=false`** treated as inactive, distinct from 401/5xx errors?
5. **Token kind:** Does the API reject refresh tokens, ID tokens, and codes, accepting only contracted access tokens?
6. **Audience/scope:** Do cache hits still enforce `aud`, `scope`, `exp`, `nbf`, `issuer`, and client context?
7. **Object-level authorization:** Are tenant, resource ownership, roles, and current policies verified properly?
8. **Positive TTL:** Is there a risk-based hard max **not exceeding `exp`** minus safety margin?
9. **Missing `exp`:** Explicit policy defaulting to no positive caching without a trusted expiry cap?
10. **Negative cache:** Separated from active TTL; network/401 errors never cached as token state?
11. **Fixed expiry:** Cache hits never extend positive entry lifetimes; `stale-while-revalidate` off by default?
12. **Cache key:** Includes trusted issuer/environment, introspection caller, resource context, and HMAC token fingerprint?
13. **Cache storage:** No raw bearer tokens in keys/logs; cache metadata protected by ACLs/retention?
14. **Revocation:** Clear token/grant mapping, properly distinguishing AT vs. RT/session revocation?
15. **Invalidation:** Trusted, idempotent events with hard TTL fallback and stale-repopulation protection if needed?
16. **Distributed nodes:** All RSs/cache tiers bounded in freshness; tested for missed events?
17. **AS outage:** Cache misses/expired entries fail closed when AS unavailable, never auto-Allow?
18. **Availability:** Single-flight, timeouts, bulkheads, rate limits, and bounded caches protecting AS?
19. **High-risk endpoints:** Bypassing cache or enforcing stricter TTLs per risk?
20. **Metrics:** Tracking active age at use, introspection errors, and revocation lag without logging credentials?
21. **Tests:** Positive, negative, time boundary, stale post-revoke, concurrent invalidate, multi-issuer, and tenant tests?
22. **Operations:** Config rollback for TTLs, key/AS compromise response plan, and SLO dashboards?
23. **Governance:** TTLs and stale exceptions approved with documented assurance levels, rather than one global TTL?

## 24. Self-Assessment Questions

**1. Is HTTP 200 from introspection enough to permit an API request?** No. The response could be **`active=false`**; even `active=true` requires checking audience, scope, token type, lifetime, and resource policy.

**2. If a token's `exp` is one hour away, is caching `active=true` for one hour safe?** Not by default. Tokens can be revoked before `exp`; active TTL needs a separate short risk-based cap.

**3. Under RFC 7662, if introspection returns `exp`, may caches retain entries past `exp`?** No. `exp` is a hard limit; policy TTLs usually must be much shorter.

**4. If the AS does not return `exp`, what is the conservative choice?** Skip positive caching unless a trusted lifetime ceiling and explicit policy exist; never cache indefinitely.

**5. Why avoid sliding expiration for `active=true`?** Because each incoming request can extend the stale entry, allowing revoked tokens to remain accepted for a very long time.

**6. Can `active=false` be returned with HTTP 200?** Yes. That is a valid introspection response, not proof the token is active.

**7. Does an HTTP 401 from introspection mean the user's token was revoked?** No. It may indicate an RS/introspection caller authentication error; keep it distinct from **`active=false`**.

**8. Should active results be cached under `user_id` or `client_id` keys?** No. Each token has its own status; keys must bind the exact token and issuer/RS trust context.

**9. Does clearing caches on revocation events alone guarantee instant revocation?** Not by default. Events can drop or lag, and late-arriving introspection responses can repopulate `active=true`; hard TTLs and fencing are needed where required.

**10. If the AS times out and the active cache TTL expired, should the RS let the request pass?** Under fail-closed defaults: **no**. AS outages warrant appropriate dependency errors, never extending credentials automatically.

**11. Does revoking a refresh token immediately turn all old access tokens `active=false`?** Not by default. You must know which **access tokens** the AS revokes and whether the RS checks early revocation.

**12. Can a Resource Server substitute cached `active=true` for permission checks on each order?** No. Active is token status; permission to view a specific order needs policy/ownership/tenant checks.

**13. Can a stolen bearer access token be replayed within the cache TTL?** Yes. Stale caches widen abuse windows; alongside TTLs, you need secure storage, scoped audiences/TTLs, sender constraints like DPoP/mTLS where appropriate, and revocation policies.

**14. Which test proves most clearly that active caching does not linger too long?** Revoke a token between two cache hits, measure time until RS rejection across nodes, and confirm no sliding expiration or policy-violating stale repopulation occurs.

**Remember:** **`active=true` in introspection is a point-in-time statement, not a permanent access license.** When caching, the Resource Server must bound storage via **short risk-based hard positive TTLs**, **never exceeding `exp`**, never renewing on hits, isolating caches by **issuer/caller/resource/token**, and pairing **revocation invalidation** with fallback TTLs. Distinguish **`active=false`, AS errors, wrong-purpose tokens, and resource permissions**; default to **fail closed** when valid evidence is absent. Caching cuts load, yet freshness policies and permission checks dictate how fast revoked tokens lose access.
