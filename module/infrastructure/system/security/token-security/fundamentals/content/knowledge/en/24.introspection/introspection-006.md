# Caching Introspection Results

Consider an Orders API receiving thousands of requests per second. Each request carries an **opaque access token**, and the API calls the authorization server's (AS) **OAuth 2.0 Token Introspection Endpoint** to check whether the token is still active. Making a network call on every request increases latency, burdens the AS, and allows an AS outage to cascade across APIs. To cut costs, the engineering team caches introspection results for 30 minutes.

The problem: a user's account is locked or the token is revoked **right after the first introspection**, yet the Orders API keeps reading cached `active=true` for 30 minutes. Any request bearing a stolen copy of the token can continue to be processed during that lag window. **Caching introspection results is a decision about revocation latency and the trust model, not merely a performance optimization.**

This lesson belongs to the **Introspection** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Module scope covers trust models and the lifecycle of JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, claims, scopes, audience, storage, revocation, and mitigating token theft/replay. The specific focus here is **how to safely cache introspection results at a resource server or gateway**: what to cache, how to structure keys and TTLs, when to re-verify, and the effects of revocation, network failures, and changing permissions. No single cache configuration fits all systems.

After this lesson, you will be able to:

- Interpret **RFC 7662** responses and distinguish `active=true` from the **final authorization decision**.
- Design cache keys that protect token confidentiality and isolate issuers, resources/audiences, and introspection contexts.
- Choose TTLs from **token `exp`, AS policies, risk level, and revocation-latency budgets**; never cache indefinitely.
- Distinguish caching positive results, `active=false`, transport errors, and introspection HTTP errors.
- Design **fail-closed behavior**, bounded caches, single-flight coalescing, cache stampede control, and invalidation.
- Avoid using stale introspection results to skip per-request checks for **scope, audience, tenant/object policy, and DPoP/mTLS proof**.
- Write Java-style pseudocode, metrics, test cases, and incident playbooks for AS slowdowns, leaked tokens, or revoked grants.

## 1. What Is Introspection in an OAuth 2.0 Architecture?

Under **RFC 7662 — OAuth 2.0 Token Introspection**, a **protected resource** such as the Orders API can query the AS regarding a token's status and metadata. The endpoint is protected by the AS; the RS submits the token over a trusted channel and receives a JSON response. For opaque tokens, this is the standard way for an RS to determine whether a token is valid, whom it belongs to, its scopes, and related constraints.

| Component | Responsibility | Example |
| --- | --- | --- |
| OAuth client | Obtains access tokens and calls resource APIs | Web BFF, mobile app, worker |
| Authorization server (AS) | Issues tokens, stores grant/revocation state, exposes introspection | `https://login.example.com` |
| Resource server (RS) | Verifies tokens and enforces resource permissions | `https://api.example.com/orders` |
| RS/gateway cache | Stores **introspected metadata** for a bounded duration | In-memory cache or protected shared cache |
| Business policy/entitlement | Decides which principal can act on which order/tenant | Owner/tenant policy, order state |

**Distinguish OAuth client authentication from RS authentication:** a client that logged in or holds an access token is not automatically authorized to call the introspection endpoint. The RS normally must **authenticate itself to the AS** via registered credentials/channels. External clients should never be allowed to call introspection arbitrarily to enumerate other users' token states.

### 1.1. A Normal Introspection Transaction

```http
POST /oauth2/introspect HTTP/1.1
Host: login.example.com
Authorization: Basic <resource-server-client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

`token_type_hint` is an **optional hint**, not sufficient proof for the AS to treat the token as an access token. The AS must verify the actual token type and validity itself. HTTP Basic here is merely one example of resource server authentication; mTLS, `private_key_jwt`, or other AS-supported methods may be used. Never place tokens in URLs/queries or log request bodies.

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "token_type": "Bearer",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000600
}
```

This response is an **example containing optional fields**, not a mandatory schema across every AS. Under RFC 7662, `active` is the core response field; `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, and others appear when the AS has them and permits disclosure per policy. `exp` is a **`NumericDate` in seconds**, not a lifetime counted from cache insertion.

### 1.2. `active=true` Is Not Equivalent to "Allowed to View Order 42"

Even when the AS returns `active=true`, the RS must still check:

1. The response came from a **trusted AS** over the configured introspection channel.
2. The token matches the **access token type and profile** expected by the RS; never treat refresh tokens or ID tokens as access tokens.
3. **Audience/resource binding**: the token targets the Orders API, not Billing.
4. **Scope** includes `orders.read` for the called endpoint.
5. **Time/state**: token is not expired, not before `nbf`, and valid per policy.
6. **Current business permissions**: is the user/tenant allowed to read Order 42?
7. **Sender constraint** if the token is DPoP/mTLS-bound: are the request's proof and certificate valid?

**Caching introspection is not caching a blanket "allow" answer for every URL.** The response helps the RS validate the credential, while the **authorization decision** must evaluate the current request.

## 2. Why Cache Introspection Results?

An uncached system may need **one network round trip to the AS per API request**. At high request rates, connection counts, TLS overhead, queueing, and network latency become bottlenecks.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant RS as Orders resource server
    participant CACHE as Introspection cache
    participant AS as Authorization server
    C->>RS: GET /orders/42 + Bearer AT
    RS->>CACHE: Lookup context-bound token key
    CACHE-->>RS: MISS
    RS->>AS: POST /introspect + RS authentication
    AS-->>RS: active=true + metadata + exp
    RS->>RS: Check issuer/aud/scope and policy
    RS->>CACHE: Cache metadata with bounded TTL
    RS-->>C: Result if authorized
    C->>RS: GET /orders/43 + same AT
    RS->>CACHE: Lookup same key
    CACHE-->>RS: HIT: validated introspection metadata
    RS->>RS: Check TTL + scope + Order 43 owner
    RS-->>C: Allow/deny for Order 43
```

Benefits:

- Reduces load on the AS/introspection endpoint.
- Lowers network latency on repeated API requests using the same access token.
- Cushions the AS during burst traffic from workloads.
- Improves operational resilience during brief AS slowdowns, **for as long as cached data remains acceptably fresh**.

In exchange, caching means the "token is still active" check **is no longer always up to date**. Tokens can be revoked after the entry is cached; permissions or tenant membership can change. Performance gains must therefore be weighed directly against **revocation latency**.

### 2.1. Saved Latency Is Not Free

Scale illustration, **not a real benchmark**:

- Orders API serves 8,000 requests/second.
- Uncached network introspection averages 20 ms/request.
- 80% of requests reuse recently introspected tokens.

At an 80% cache hit rate, AS call volume drops sharply, yet **never pick a long TTL merely to chase a higher hit rate**. For refund or admin-privilege endpoints, bounding how long a revoked token stays accepted matters more than saving 20 ms.

## 3. Can Introspection Responses Be Cached?

**RFC 7662 explicitly discusses caching introspection responses**: a resource server may cache them to improve performance, but must balance that against the **risk of stale state**. A revoked token may remain `active=true` in cache until the entry expires or is invalidated.

Design must evaluate simultaneously:

- **AS contract/cache directives**: does the AS permit retaining results; is `Cache-Control: no-store` or a similar restriction present?
- **Token `exp`** when provided: never cache past token expiration.
- **Revocation-latency targets** for the endpoint, data sensitivity, and organization.
- **Active invalidation capability** when the AS revokes/disables a user, client, or grant.
- **Freshness of claims/permissions**: scopes, audiences, and tenant entitlements can change after issuance.
- **Cache trustworthiness**: protecting against metadata tampering, PII exposure, and cross-issuer/tenant leaks.

**There is no RFC 7662 rule mandating a 5-minute or 1-hour cache.** Each system must determine its TTL based on its threat model and AS constraints.

### 3.1. Easy-to-Remember Safety Rules

1. **Do not cache if prohibited by the AS/policy** or if safe freshness cannot be determined.
2. **Never cache past `exp`** or beyond limits permitted by the AS.
3. **Never cache indefinitely when `exp` is missing**; use a policy-approved low TTL or skip caching.
4. **Never reuse an expired `active=true` entry** when the introspection endpoint fails, absent a very explicit risk-accepted mechanism that still stays within validity limits.
5. **Never cache business authorization decisions** like "reading all orders is allowed" solely based on token status.

## 4. States That Must Be Distinguished Before Caching

| Scenario | HTTP/Response | Meaning | Recommended Cache Rule |
| --- | --- | --- | --- |
| Active token, valid response | HTTP 200 + `active: true` | AS confirms token active in queried context | May cache **briefly and with bindings** |
| Inactive token | HTTP 200 + `active: false` | Token not active in introspection context | **Do not cache** or cache negatively very briefly |
| RS fails authentication to AS | HTTP 401/403 | **Introspection caller** invalid/unauthorized | **Never** cache as token inactive |
| AS rate limit | HTTP 429 | Service throttling requests | Never cache as `active=false`; backoff/circuit breaker |
| AS failure | HTTP 5xx | Token status unknown | Never cache as fake allow/deny |
| Timeout/DNS/TLS error | No trusted response | Token status unknown | **Never** create an `active=false` entry |
| HTTP 200 yet bad JSON/missing `active` | Invalid introspection response | No proof token is valid | Do not cache; fail closed |
| Valid response yet wrong audience | HTTP 200 + `active=true`, different `aud` | Token not meant for this RS | Deny; never share cache to validate at another RS |

### 4.1. `active=false` Differs from System Errors

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

This is a **valid introspection result** for an inactive token or one for which the AS discloses no details in this context. Per RFC 7662, an inactive response typically needs only `active=false`; do not expect the AS to explain "expired vs. revoked," avoiding information leakage.

Conversely, timeouts or HTTP 503 are **not** `active=false`. Caching network errors as "invalid token" for minutes can cause **mass logouts or self-inflicted denial of service via false negative caching**.

### 4.2. Newly Minted Token Before AS Replication Syncs

A newly issued token might briefly return `active=false` on an AS replica due to eventual consistency in a particular deployment. Long negative caching can keep rejecting a valid token even after the replica catches up. Therefore, **avoid negative caching or use an ultra-short TTL** if the threat model permits, while never assuming a token will soon become valid and allowing access before the AS confirms it.

## 5. Caching Positive and Negative Results

**Positive caching** stores verified trusted info for `active=true`. It boosts performance at the cost of **staleness/revocation risk**.

**Negative caching** stores `active=false` to curb AS load during brute force or token probing. While helpful, it risks **prolonged false-negatives** during AS replication lag or state transitions, and can be exploited to cause cache flooding with millions of fake tokens.

| Entry Type | Benefit | Risk | Approach |
| --- | --- | --- | --- |
| Positive `active=true` | Cuts calls for reused valid tokens | Revoked tokens work within TTL | Bound by `exp`, AS policy, revocation budget |
| Negative `active=false` | Cuts repeated calls for invalid tokens | DoS/collision/cache flood, state may change | **No cache** or very short TTL, memory-bounded |
| Error/unknown | No trustworthy authorization benefit | Turns errors into allow/deny | **Never store as a token decision** |

### 5.1. Negative Caching Without Creating New Attack Channels

If negative caching is used:

- Ensure it comes from a genuine **HTTP 200 + `active=false` from a trusted AS**.
- Keep TTL shorter than positive TTL if appropriate under explicit policy.
- Cache keys must still include issuer/RS authorization context.
- Bound size/eviction per client/IP/rate limit so attackers cannot fill the cache.
- Never share a negative entry from one context into another when introspection policy depends on the caller.
- Never turn AS errors or RS HTTP 401s into `active=false`.

**Negative caching does not replace rate limiting at the API/AS** and is not a standalone anti-brute-force control.

## 6. TTL: Bounded by `exp` and Revocation Budget

This is the most critical security decision. Given an `active=true` response with `exp`, remaining token lifetime is:

```text
remaining_token_lifetime = exp_epoch_seconds - trusted_current_epoch_seconds
```

A conservative policy:

```text
positive_cache_ttl =
    max(0, min(
        configured_max_cache_ttl,
        token_exp - now - clock_skew_margin,
        AS_permitted_cache_ttl,
        revocation_latency_budget
    ))
```

This formula **illustrates policy**, not a mandatory RFC formula. Each bound must actually exist; if an essential bound is unknown, pick a safe short TTL or **do not cache**. `AS_permitted_cache_ttl` may come from cache headers/contracts or organizational policy—never invent an arbitrary default.

### 6.1. TTL Examples

| Context | Remaining `exp` | Configured Max TTL | Revocation Budget | Example Max Positive TTL |
| --- | --- | --- | --- | --- |
| General read-only API | 10 min | 60 s | 60 s | ≤60 s, minus clock skew/AS policy |
| Sensitive refund API | 10 min | 30 s | 5 s | ≤5 s; may need per-request introspection |
| Near-expiry token | 3 s | 60 s | 60 s | ≤3 s, usually minus safety margin |
| Expired token | 0 | 60 s | 60 s | **0: no positive cache / deny** |
| Response missing `exp` | Unknown | 60 s | 10 s | Cache only if policy defines safe TTL; conservative default is **do not cache** |

These timings are **architectural decision examples only**, not mandatory RFC 7662 guidelines or absolute prescriptions. An "immediate" revocation requirement cannot rely on any non-zero cache TTL alone.

### 6.2. Do Not Misread `exp`

`exp` is usually a **Unix timestamp in seconds**, not "seconds from response." For example, `exp=1795000600` is a timestamp, not a command to cache for 1.795 billion seconds.

```text
WRONG:
    ttl = exp

WRONG:
    ttl = token.expires_in captured from an old authorization request

RIGHT IN PRINCIPLE:
    remaining = exp_epoch_seconds - now_epoch_seconds
    ttl = min(remaining - margin, cache_policy_limit, revocation_limit)
```

The RS must handle bounded clock skew and use a **monotonic timer/expiry deadline** to enforce entry lifetime after computing TTL, preventing NTP/time jumps from extending caches.

### 6.3. Cache TTL Is Not Access-Token TTL

An access token may live 15 minutes while its introspection cache is allowed only 10 seconds. Cache expiry **does not expire the token**; it simply forces the RS to **re-query the AS**. Conversely, a token past `exp` must be rejected even if a buggy cache entry remains.

### 6.4. Enforcing Revocation SLAs Must Include Propagation Delay

If the organization requires revoked tokens to stop working within **at most 10 seconds**, a 10-second TTL **may still fail** if the AS takes several seconds to propagate state across replicas. Account for:

```text
worst_case_revocation_delay
  ≈ AS_replication_or_event_delay
  + cache_staleness_window
  + request/in-flight_processing_allowance
```

This is a **conceptual estimate**, not an exact timing formula for all systems. Verify the real SLA with failure tests and end-to-end observability; for highly sensitive financial operations, **independent per-transaction denylist/state checks** may be needed.

## 7. Cache Keys Must Reflect Trust Boundaries

**Never use a bare token string as the key to reuse responses across every API/issuer** if introspection policy depends on the caller. The same token may be handled differently by the AS depending on **resource server credentials, tenant, token family/profile, or introspection context**.

An internal cache key might contain:

```text
CacheKey = (
    trusted_issuer_id,
    introspection_policy_version,
    authenticated_resource_server_identity,
    expected_resource_identifier,
    token_type_context,
    HMAC(cache_key_secret, raw_access_token)
)
```

This is a **recommended design**, not an RFC 7662 key-format requirement. If the AS guarantees introspection outputs are completely independent of the RS caller, some dimensions can be tuned under contract; otherwise **never drop security dimensions merely to raise hit ratios**.

### 7.1. Why Not Use Raw Tokens as Cache Keys?

- Debuggers/cache diagnostics may list keys.
- Shared cache snapshots/eviction logs/metrics may inadvertently expose bearer tokens.
- A token copied from a cache key could be replayed directly against the API.

When indexing by token, use an **HMAC with a managed secret** as the internal key/fingerprint, combined with domain separation by issuer/RS context. Never print fingerprints **openly into logs**; hashes can still act as tracking identifiers.

### 7.2. HMAC Keys and Rotation

Secrets used for cache-key HMACs must be protected separately from client secrets/tokens and follow a rotation policy. During key rotation, older cache entries naturally miss and age out; never retain raw tokens just to "recompute hashes."

### 7.3. Preventing Key Collisions and Cache Poisoning

Never truncate tokens to a few leading/trailing characters or key solely by `client_id`. Two bearer tokens from the same client can have **different scopes, audiences, expirations, or subjects**. Avoid unnamespaced hashes or overly short truncated digests prone to collisions.

**Cache poisoning** occurs when an attacker manipulates keys or metadata so that an `active=true` result for token A applies to token B or context B. The cache must ingest metadata **exclusively from verified introspection responses**, never pulling `active=true`/`scope` from external client-supplied HTTP headers.

## 8. Context Binding: Issuer, Audience, Scope, and Tenant

Example system containing:

| RS | Expected Audience | Required Scope | Tenant Policy |
| --- | --- | --- | --- |
| Orders | `https://api.example.com/orders` | `orders.read` | Order belongs to permitted tenant |
| Billing | `https://api.example.com/billing` | `billing.invoices.read` | Invoice belongs to permitted tenant |
| Refunds | `https://api.example.com/refunds` | `refunds.create` | Approval rights / limits |

An `active=true` introspection response from Orders **is insufficient for Billing to allow access**, even when both RSs share an AS and the same access token string.

### 8.1. Audience May Be Absent from Introspection Responses

RFC 7662 does not force every AS to return `aud`. If audience metadata is absent, the RS must rely on a **trusted contract** guaranteeing the token is bound to the right resource context. **`active=true` alone does not prove the token is for this API.**

Never work around this by reading `aud` from an OAuth-client-supplied request field and trusting it. Resource binding must originate from a **trusted AS/registration/token profile/policy**.

### 8.2. Scope Must Be Checked Per Endpoint

`active=true, scope=orders.read` may permit accessing `GET /orders/42` if object policy allows, yet **must not** permit `POST /orders/42/cancel` requiring `orders.cancel`. Never cache a value as `authorized=true` across the entire Orders API.

### 8.3. Tenant and Object Permissions Can Change Immediately

Cached token introspection shows `sub=user-42`, yet the user is removed from tenant A between two requests. Relying solely on cached scopes grants excess access. You must:

- Check tenant/owner against current policy when handling requests.
- If policies themselves are cached, give them their **own lifecycle/TTL/invalidation**, never merging blindly into the introspection TTL.
- For sensitive resources, evaluate policy at operation/transaction time and audit.

**Authentication status and object-level authorization belong to two distinct cache layers.**

## 9. What to Cache: Minimal Metadata, Not Everything from the AS

A cache entry should hold **just enough metadata for the RS to make contracted token-validation decisions**, while minimizing PII storage:

```text
CachedIntrospectionEntry {
    active: true,
    trusted_issuer: "https://login.example.com",
    token_profile: "oauth-access-token",
    audience_or_trusted_resource_binding: "https://api.example.com/orders",
    client_id: "orders-web",
    subject: "user-42",
    scopes: ["orders.read"],
    issued_at: ...,
    not_before: ...,
    token_expires_at: ...,
    validated_at: ...,
    cache_expires_at_monotonic: ...,
    policy_version: ...
}
```

This is an **illustrative schema**. Not every AS supplies every field, and **never populate trusted values if the AS did not confirm them**. The cache can store structured records + validation metadata without serializing the entire raw JSON introspection response with unused claims.

### 9.1. Avoid Caching Excess PII

If the RS needs only `sub`, `client_id`, `scope`, `aud`, and lifetimes, avoid storing `email`, physical addresses, `name`, or other sensitive details merely because the response carried them. Maintain retention policies, memory-dump hygiene, backup protection, and access audits for distributed caches.

### 9.2. Cache Entries Must Be Immutable During Their TTL

No request should mutate `scopes` in a shared cache; when policy changes, **invalidate/revalidate** rather than allowing in-place privilege modifications. Prefer immutable records and keep introspection results separate from mutable authorization decisions.

## 10. Cache Placement: Per Instance, Gateway, or Distributed Cache?

| Location | Pros | Cons | When Suitable |
| --- | --- | --- | --- |
| In-memory per RS instance | Fast, no extra hop, natural isolation | Multiple cache copies, cold misses on scale-out, uneven revocation | Small/medium APIs, very short TTLs |
| Gateway-level cache | Reduces introspection across services | Easy to mix API contexts if keys are shared; gateway becomes central choke point | Gateway enforces per-route **token profile/audience** |
| Distributed cache (Redis or equivalent) | Shared hits, coordinated eviction | Cache holds sensitive metadata, network dependency, ACLs, key rotation | Multi-instance setups with mature security ops |
| Hybrid local + distributed | Fast hits plus sharing | Harder two-tier TTL/invalidation, cumulative stale windows | High load with sophisticated controls |
| No cache | Freshest token state as of AS call | Higher latency and AS dependency | Ultra-sensitive endpoints or near-instant revocation needs |

### 10.1. Two Cache Tiers Must Not Accidentally Double the TTL

If a distributed cache retains a response for 60 seconds and a local cache fetches it and **resets the TTL to 60 seconds**, the token could stay accepted for nearly **120 seconds** after real introspection. Propagate an **absolute/origin expiry deadline** across tiers:

```text
introspected_at = T0
absolute_cache_expiry = T0 + approved_TTL

Local cache receives entry at T0 + 50s:
    local_remaining = absolute_cache_expiry - now
    DO NOT reset TTL to approved_TTL
```

When serialized/distributed, store the normalized timestamp alongside policy and clock-skew margins; use a monotonic countdown locally after computing remaining lifetime. **An entry's lifetime must never regenerate on every hop.**

### 10.2. A Gateway Does Not Replace Business Authorization

A gateway cache can pass verified identity context to backends over a trusted channel. Backends must still enforce object/tenant permissions. Never let browsers submit `X-Verified-Subject` or `X-Verified-Scope` headers trusted by the gateway. If a service is reachable directly bypassing the gateway, it must verify upstream identity/credentials itself or rely on trusted network blocking.

## 11. Cache Stampede, Single-Flight, and Bounded Concurrency

When a heavily used access token's cache TTL expires, thousands of requests can miss simultaneously and **flood AS introspection** (cache stampede). A mitigation pattern:

1. Look up the bound key in cache.
2. On hit and **unexpired**, proceed with validation/request policies.
3. On miss, **only one worker** in the instance/group calls the AS for that key (**single-flight**).
4. Other requests wait for the result within a bounded timeout.
5. On valid response, store **one** entry with the computed TTL and share the metadata with waiting requests.
6. On AS failure, all requests **fail closed** per policy; never synthesize a fake allow entry.

```mermaid
flowchart TD
    R[Bearer token request] --> K[Build cache key with issuer/RS/token]
    K --> H{Unexpired entry exists?}
    H -->|Yes| V[Check resource/scope/tenant/proof on request]
    H -->|No| SF{Introspection in flight for same key?}
    SF -->|Yes| W[Wait on single-flight with timeout]
    SF -->|No| I[POST introspection to trusted AS]
    I --> RESP{HTTP 200 + valid JSON?}
    RESP -->|No| FAIL[Fail closed, never cache error as token state]
    RESP -->|Yes| TTL[Check active + bindings + TTL policy]
    TTL --> C[Bounded cache or skip caching]
    C --> V
    W --> V
    V --> AUTH{Token + request permissions valid?}
    AUTH -->|Yes| ALLOW[Allow]
    AUTH -->|No| DENY[Deny]
```

**The diagram illustrates the baseline flow**; inactive and timeout branches must be explicitly handled in code. Shared single-flight must never cause a request from another tenant/RS to **wait on and mistakenly reuse** a response from a different introspection context.

### 11.1. Backpressure and AS Rate Limits

Alongside single-flight, enforce:

- Bounded thread pools, queues, and concurrency semaphores.
- HTTP connection pools, request timeouts, circuit breakers, and bounded retries.
- Rate limits on token-guessing/bot traffic at the gateway, preventing attackers from forcing the AS to introspect fake tokens.
- Avoid synchronized retry storms on AS `429`/`503`; use bounded backoff with jitter.
- Protect caches with max size, eviction policies, and tenant/client quotas as appropriate.

### 11.2. Can Pre-Warming/Refresh-Ahead Keep a Token Alive Longer?

If every "cache refresh" resets the TTL without re-checking the AS, revoked tokens stay valid forever. **Refresh-ahead must genuinely call introspection**, receive a fresh response, and still never extend past token `exp`/policy.

Never allow an incomplete background refresh to turn an expired entry into "temporarily valid" unless the system explicitly has a risk-accepted stale-data mechanism.

## 12. AS Outages: Unexpired Cache Hits vs. Cache Misses Must Differ

When the AS cannot introspect:

| Scenario | Fresh Evidence of Active Token? | Safe Decision |
| --- | --- | --- |
| Cache hit within TTL/policy | **Yes**, within accepted stale window | May proceed, still checking per-request authorization |
| Cache miss | **No** | Deny; return appropriate error, e.g. 503/401 per failure contract |
| Expired cache entry | **No longer** | Do not use to allow |
| `active=false` inside permitted negative cache | Recent evidence token is inactive | Deny; never "allow because AS is down" |
| HTTP 401 wrong RS introspection credentials | No trustworthy token status | Fix RS authentication; never bypass auth as fallback |

### 12.1. Fail Closed While Distinguishing Operational Errors

**Fail closed** means **never granting access without sufficient evidence**, not necessarily returning 401 for every outage. If the introspection endpoint is down and the RS cannot check the token, returning `503` accurately communicates an **unavailable dependency**, keeping clients from deleting valid credentials as they would on rejection.

The API must never have a `try/catch` turning exceptions into `active=true` or skipping authentication to preserve uptime.

### 12.2. Is `stale-while-revalidate` Appropriate?

In static HTTP content caching, `stale-while-revalidate` sometimes makes sense. For **authentication status**, **allowing access via an expired-TTL entry is a security decision** that can defeat revocation goals. **Prohibit by default**; if a system intentionally accepts an extra stale window, it requires:

- Explicitly authorized scopes/audiences/endpoints.
- Measurable absolute stale bounds, never exceeding token `exp`.
- Written approval/risk acceptance.
- Metrics/alerts and revocation-outage testing.
- Exclusion of payments, privilege changes, highly sensitive data, or endpoints needing rapid revocation.

**Never label a mechanism that serves expired cache entries as "fail closed."**

## 13. Revocation and Proactive Invalidation

RFC 7009 defines how to ask the AS to revoke tokens; however, **RS caches do not automatically learn about revocations** merely because the AS updated its state.

Options:

1. **Short TTLs:** simple; caps staleness window by TTL plus propagation delays.
2. **Invalidation events from the AS:** protected pub/sub or event bus pushing token/grant revocation events to RSs/caches.
3. **Version/epoch checks:** AS or entitlement store exposes a policy version included in cache keys/values; version bumps trigger misses.
4. **Denylists by token ID/credential fingerprint:** RS checks supplementary state for sensitive tokens.
5. **No caching** on endpoints where acceptance of revoked tokens must remain near zero.

### 13.1. Event-Driven Invalidation Is Not an Absolute Guarantee

An event can be:

- Delayed, lost, or delivered out of order.
- Delivered to only a subset of RS instances.
- Processed after a request has already begun.
- Mismatched against cache keys when introspection responses span multiple contexts.

Require delivery/retry guarantees, idempotent handlers, ordering/version semantics, and a **TTL fallback**. Never claim "instant" revocation if your deployment cannot measure and guarantee it.

### 13.2. Avoid Putting Raw Bearer Tokens in Revoke Events

Events can carry a **token identifier** or HMAC fingerprint per security contract rather than broadcasting plaintext bearer tokens to every subscriber. Cache instances must share the algorithm/secret domain if invalidating by fingerprint; never mistake a digest for an authorization credential.

### 13.3. Client Secret Rotation and Already-Issued Tokens

Disabling a client secret stops **minting new tokens**, yet already-issued access tokens may remain `active=true` until revoked or expired per policy. RS caching prolongs acceptance even further. Maintain an **incident revocation + cache invalidation** plan for credential compromises.

## 14. Cached Introspection vs. Offline JWT Validation

Do not confuse **introspection caching** with **JWKS caching** or **JWT validation caching**.

| Mechanism | What Does RS Do? | Freshness on Token Revocation | What Must Not Be Skipped |
| --- | --- | --- | --- |
| Opaque token + per-request introspection | AS evaluates `active` and metadata each call | Depends on AS update and network; near real-time | Resource/scope/tenant policy |
| Opaque token + cached introspection | RS reuses earlier AS metadata | **Delayed up to cache TTL/invalidation + AS propagation** | Expiry, audience, scope, per-request permissions |
| Offline JWT access token | RS verifies signature/claims from token | May remain valid until `exp` without state/denylist | JWT type/alg/issuer/audience/scope/tenant |
| JWT access token + policy introspection | RS checks JWT and queries AS state | Depends on caching and introspection contract | Do not treat introspection as replacing signature if profile requires |
| JWKS cache | RS holds **public signing keys** | Says nothing about whether tokens were revoked | JWT validity/time, key rotation, token type/audience |

A 1-hour JWKS cache **does not mean** an introspection cache may also live 1 hour. JWKS caching only saves downloading signing keys; it holds neither `active` status nor per-token scopes.

### 14.1. Revocation Goals Change Architectural Choices

If the product must block revoked tokens within seconds, architectures relying **solely on offline JWTs** or **multi-minute introspection cache TTLs** may fall short. You may need per-request AS introspection, reliable denylists/event invalidation, or extra sender-binding/transaction authorization.

Conversely, a low-sensitivity read-only API with ultra-short-lived access tokens may accept a **short cache window** to shed load. This decision must be approved by the **security owner and operations team** based on risk, not latency benchmarks alone.

## 15. Proof-Bound Tokens: Cache `active`, Verify Proof Every Request

**DPoP-bound** (RFC 9449) and **mTLS certificate-bound** (RFC 8705) access tokens mitigate replay of copied bearer tokens.

Suppose the introspection response contains confirmation metadata binding the token to a key/certificate, typically via `cnf` per profile. The cache can store the token's **verified metadata** and `cnf` for its valid lifetime, yet **must never cache "DPoP proof valid"** and reuse that across subsequent requests.

### 15.1. DPoP Proofs Must Be Evaluated on Each HTTP Request

For DPoP, the RS per profile must verify:

- The `DPoP` proof JWT is signed by the matching key.
- The key in the proof matches the access token's **`cnf.jkt`**.
- `htm` matches the HTTP method and `htu` matches the normalized target URI per profile.
- `iat`/nonce/`jti` satisfy the freshness window and anti-replay policy.
- `ath` binds the proof to the **presented access token**.

**You cannot store cached `active=true` and skip all proof checks.** The same access token may be used across many valid requests, yet **every request requires a valid proof**. A DPoP proof's `jti` needs its own replay tracking per policy; it is not the access token's `jti` and does not replace token-state caching.

### 15.2. mTLS-Bound Tokens

The RS or trusted TLS terminator must verify the certificate binding of the **current connection/request** against `cnf.x5t#S256` or equivalent profile metadata. Cached introspection metadata does not prove today's caller still uses the same certificate.

### 15.3. Cache Keys with Sender Binding

Cache keys should capture token/RS/issuer context; cached values store sender constraints. **Never simply hash the access token and mark "authenticated=true" for anyone presenting that token.** Proving possession of the sender key/certificate is always a per-request condition.

## 16. Do Not Equate HTTP Caching Headers with Application Caches

An introspection endpoint may return headers:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": true, "scope": "orders.read", "exp": 1795000600}
```

`Cache-Control: no-store` indicates the response **must not be stored by HTTP caches under HTTP caching semantics**. If the AS returns this directive or its contract forbids retention, **do not build an application-level cache to bypass the policy**. Confirm caching permission with the AS/security owner. RFC 7662 notes that resource servers may cache, not that HTTP cache directives and provider security requirements can be ignored.

### 16.1. `max-age` Is Insufficient for Token Caching

Suppose the AS returns `Cache-Control: max-age=60`. The RS must still cut off the entry earlier if:

- Token `exp` has only 5 seconds left.
- Revocation policy requires 2 seconds.
- Metadata fails resource or token-type matching.
- Current user/tenant policy denies access.

Effective TTL must take the **minimum** of all binding limits, not simply copy `max-age` into cache.

### 16.2. Never Let CDNs/Shared Proxies Store Raw Introspection Data

The endpoint handles sensitive tokens and metadata; never route it through public edge CDNs or shared proxies lacking authorization context. Any shared internal cache requires authentication, TLS, ACLs, and proper encryption/retention.

### 16.3. `Vary` Does Not Replace a Security Cache Key

An HTTP proxy might apply `Vary` on certain headers, yet the RS's application cache must explicitly include **introspection caller identity, issuer, audience, and token fingerprint** in keys whenever they affect responses. Never rely on the `/introspect` URL and generic `Vary` headers to guarantee data isolation.

## 17. Java-Style Pseudocode: Secure Caching Introspection Service

In Java, prefer a trusted OAuth 2.0 Resource Server/Introspection SDK, layering caching via the framework's proper interface. Below is **Java-style pseudocode** illustrating security requirements; classes such as `TrustedIntrospectionClient`, `ExpiringCache`, and `BusinessPolicy` are **fictional abstractions**, not Java SE APIs.

```java
final class CachingAccessTokenIntrospector {
    private final TrustedIntrospectionClient asClient;
    private final ProtectedHmacKey cacheKeySecret;
    private final ExpiringCache<CacheKey, CachedEntry> cache;
    private final SingleFlight<CacheKey, IntrospectionResult> inFlight;
    private final Clock clock;
    private final SecurityPolicy policy;

    VerifiedTokenContext verifyForResource(
            String rawToken,
            TrustedIssuer issuer,
            ResourceContext resource
    ) {
        requireNonBlankBoundedToken(rawToken);
        CacheKey key = CacheKey.of(
            issuer.identifier(),
            resource.authenticatedIntrospectionClientId(),
            resource.expectedAudience(),
            policy.version(),
            cacheKeySecret.hmac(rawToken)
        );

        // Cache layer must return MISS when entry is expired.
        CachedEntry cached = cache.getIfUnexpired(key);
        IntrospectionResult result;

        if (cached != null) {
            result = cached.verifiedResult();
        } else {
            result = inFlight.oneCallPerKey(key, () -> {
                // AS client handles own auth, TLS, and timeout.
                IntrospectionResult fresh =
                    asClient.introspect(rawToken, issuer, resource);
                requireTrustedSchemaAndActiveBoolean(fresh);

                // Cache only per confirmed AS directive/policy.
                Duration ttl = policy.computeAllowedTtl(
                    fresh, clock.instant(), resource
                );
                if (!ttl.isZeroOrNegative()) {
                    cache.putWithBoundedTtl(
                        key,
                        CachedEntry.of(fresh, policy.version()),
                        ttl
                    );
                }
                return fresh;
            });
        }

        if (!result.isActive()) {
            throw new InvalidAccessToken();
        }

        // These steps MUST NOT be skipped on cache hits.
        requireAccessTokenType(result, resource);
        requireIssuerAndAudience(result, issuer, resource);
        requireNotExpiredOrPremature(result, clock.instant());
        return VerifiedTokenContext.fromTrustedResult(result);
    }
}
```

In the application/request handler:

```java
HttpResponse getOrder(HttpRequest request, String orderId) {
    VerifiedTokenContext token = cachingIntrospector.verifyForResource(
        request.requireBearerToken(),
        configuredIssuer,
        ordersResourceContext
    );

    // Scope must be checked per request (do not cache "allow GET" per token).
    if (!token.scopes().contains("orders.read")) {
        return forbiddenInsufficientScope("orders.read");
    }

    // Current request's sender constraint must be checked.
    proofVerifier.verifyIfBound(
        token.senderBinding(),
        request
    );

    Order order = orders.find(orderId);
    if (order == null) return notFound();

    // Current data permissions are not equivalent to cached active=true.
    if (!businessPolicy.canRead(
            token.subject(), token.clientId(), order)) {
        return forbiddenOrNotFoundPerPolicy();
    }
    return ok(businessPolicy.allowedOrderFields(order, token));
}
```

**Intentional point of the pseudocode:** the cache returns only a **verified introspection result with an expiration**. It **never returns "request authorized."** Every request still verifies scope, object policy, and proof/certificate if present.

### 17.1. Implementing Timeout/Error Handling

An actual `asClient.introspect(...)` must distinguish:

- **Valid HTTP 200**: parse boolean `active`; cache only per policy.
- **HTTP 401/403**: RS introspection authentication/permission error; do not treat token as inactive.
- **HTTP 429/5xx/transport timeout**: no reliable token status; fail closed, bounded retries.
- **Malformed JSON or missing `active`**: fail closed, never create positive entries.

Never write `catch (Exception e) { return activeTrue; }`. On infrastructure failures, the resource server can return **503** rather than claiming the token is definitely invalid, helping incident responders classify failures properly.

### 17.2. Never Trust Scope/Routing from Raw Requests

`resource.expectedAudience()` must come from **trusted route/RS configuration**, not an external client's `X-Audience` header. `issuer` must likewise come from trusted configuration; never read arbitrary URLs inside a token to select the AS introspection endpoint.

### 17.3. Single-Flight Scope

Single-flight must key by the **full cache key**, not just the bearer token fingerprint if the same token can be introspected under multiple security contexts. An in-flight call can time out or cancel; ensure the in-flight entry is cleaned up on every exit path so subsequent requests do not **hang forever**.

### 17.4. Clocks and Expiration

When deriving TTL from `exp`, use a synchronized wall clock with a **safety margin**. Once a TTL is chosen, the cache implementation should measure entry lifetime via monotonic time or a stable deadline rather than relying solely on a clock that can jump backward.

## 18. Example Policy Pseudo-Configuration for Two APIs

An organization can set different cache policies by resource/risk:

```yaml
# Illustrative PSEUDOCONFIG, not syntax for a specific SDK/framework.
introspection_cache_policies:
  orders_read_api:
    trusted_issuer: https://login.example.com
    expected_audience: https://api.example.com/orders
    token_type: oauth_access_token
    positive_max_ttl_seconds: 15
    negative_max_ttl_seconds: 1
    require_exp_for_positive_cache: true
    reject_stale_on_as_error: true
    max_entries_per_instance: 10000
    enforce_object_authorization_per_request: true
  refunds_api:
    trusted_issuer: https://login.example.com
    expected_audience: https://api.example.com/refunds
    token_type: oauth_access_token
    positive_max_ttl_seconds: 0
    negative_max_ttl_seconds: 0
    reject_stale_on_as_error: true
    enforce_object_authorization_per_request: true
    require_transaction_risk_checks: true
```

**Numbers illustrate risk tiering only**, not universal TTL recommendations. AS policies and `exp` may shorten TTLs further; `positive_max_ttl_seconds=0` means **do not cache positive results**, not that tokens are rejected when introspection returns valid active.

### 18.1. Do Not Configure Caching as "All Tokens = 300s"

A single setting across Orders, Refunds, Admin, and UserInfo ignores differing data sensitivity and revocation requirements. Establish **policy owners** and test each endpoint/resource tier.

### 18.2. When Using a Framework with Built-In Caching

Never assume a framework already caches introspection or meets your revocation SLA. Inspect the OAuth2 resource-server library's contract:

- Which introspection HTTP client is invoked?
- At what layer are results cached and how is TTL calculated?
- Are AS HTTP cache headers honored?
- Are token scope/audience/type validated on cache hits?
- When simulating key/token revocation, does it fail closed during an AS outage?

**Framework integration is where you insert controls**, not proof that policy is already enforced correctly.

## 19. Cache Security: Secrets, PII, Isolation, and Access Control

An introspection cache holds data useful to an attacker:

- Validity state of access tokens.
- Subject/client/tenant identifiers.
- Scopes and resource identifiers.
- Potentially sensitive identity claims.
- Metadata enabling inference about login sessions or user behavior.

### 19.1. Threats in a Distributed Cache

| Threat | Consequence | Control |
| --- | --- | --- |
| Cache dump/log contains raw tokens | Bearer token theft | HMAC keys; never store raw tokens in keys/values |
| Cache value tampered to `active=true` | Authentication bypass | ACLs, encrypted transport, trusted writers, integrity controls |
| RS A's entry reused at RS B | Audience/caller confusion | Key namespacing by RS/issuer/resource |
| Overly long cache backups | PII and token-metadata retention | TTL/retention, encryption, policy-compliant backup deletion |
| Exposed cache network | Credential enumeration, cache manipulation | Private network + auth/TLS/ACLs |
| Redis/shared store outage | Stale/inconsistent results | Fail closed, bounded retries, health/incident plan |
| Admin/debug tool lists keys | Token correlation, session tracking | Restricted diagnostics, redaction |
| Unbounded cache | Memory exhaustion/DoS | Max size, eviction, quotas, rate limiting |

### 19.2. Conditions to Reuse a Cache Entry

Not merely `key found`. The RS must confirm:

- The entry was created via the **trusted introspection path**.
- The entry **has not exceeded TTL or token `exp`**.
- Same **issuer, RS identity, resource audience, and token context**.
- Same **policy/cache schema version** or safe compatibility.
- The value carries all metadata required for token type, issuer, audience, and scope checks.

If any contract-required field is missing, **fail closed/re-introspect**, never assuming allow.

## 20. Monitoring: Optimizing Hit Rate Without Optimizing the Wrong Goal

Track performance and security on the same dashboard:

| Metric | Meaning | Alert |
| --- | --- | --- |
| `introspection_requests_total` | Total RS calls to AS | Sudden spikes / bot traffic |
| `introspection_cache_hit_ratio` | Hit ratio; broken down by RS/policy | Hits rising due to improperly extended TTL |
| `introspection_cache_ttl_seconds` | Distribution of chosen effective TTLs | Entries outliving policy/`exp` |
| `introspection_active_false_total` | Count of inactive responses | Token probing, revocation patterns |
| `introspection_http_error_total` | 401/403/429/5xx from AS | RS auth failures, AS outages |
| `introspection_timeout_total` | Network timeouts | Dependency degradation |
| `single_flight_waiters` | Requests waiting on shared introspection | Stampedes, bottlenecks |
| `cache_eviction_total` | Entries evicted from cache | Undersized cache / flooding |
| `stale_entry_rejected_total` | Expired entries rejected from use | Confirms fail-closed enforcement |
| `revocation_propagation_seconds` | Delay from revoke to API denial | Revocation SLA breach |
| `authz_denials_by_reason` | Wrong audience/scope/object vs. inactive | Avoid lumping all denials into "invalid token" |

**Never place raw tokens or full introspection JSON into metric labels**: it causes unbounded cardinality and leaks credentials and PII. Use allowed issuer/route/policy/error categories and safe correlation IDs.

### 20.1. Distinguishing Cache Hits from Authorization Allows

A cache hit can still lead to **403** when scope or data permissions are missing. Metrics should separate:

```text
cache outcome: HIT | MISS | EXPIRED | EVICTED
introspection outcome: ACTIVE | INACTIVE | ERROR
resource decision: ALLOW | DENY_SCOPE | DENY_OBJECT | DENY_AUDIENCE
```

If a dashboard counts only `cache_hit = success`, operations may miss that the API mistakenly cached **allow decisions**.

### 20.2. End-to-End Revocation Latency Tests

A controlled probe:

1. AS mints a short-lived test token for a test resource.
2. RS introspects and populates a positive cache entry.
3. AS revokes the token at time T.
4. Send test requests at a reasonable cadence.
5. Measure when the RS begins **rejecting** the token.
6. Compare against expected SLA, TTL, AS propagation, and event invalidation.

Never use real user tokens or generate unauthorized load against production. For sensitive data, use staging and test fixtures unable to grant real privileges.

## 21. Case Study A — Orders API Accepts Revoked Token Due to Long TTL

**Context:** Orders API caches `active=true` for 15 minutes. The user logs out and the access token is revoked at the AS in minute one. An attacker copied the bearer token beforehand.

**Problem:** Orders API keeps hitting the cached result, `orders.read` scope stays unchanged, and the token remains accepted until TTL expires even though the AS would return `active=false` if queried again.

**Remediation:**

1. Choose TTLs from revocation budgets and `exp`; e.g., cap at 10 seconds instead of 15 minutes if needed.
2. Evaluate AS event invalidation or denylists for critical incidents.
3. RS still enforces current owner/tenant policies rather than cached allows.
4. Alert when revocation propagation exceeds targets.
5. Never promise "logout revokes immediately" while RS caches still honor the token.

**Lesson:** Caching `active=true` creates an **access window** even after revocation. Disclose and test that window's bounds.

## 22. Case Study B — Introspection AS Returns 503, API Switches to Fail-Open

**Context:** The AS is overloaded. The resource server gets cache misses yet returns HTTP 200 to all requests because a developer wrote:

```java
try {
    return introspect(token);
} catch (Exception ignored) {
    return TokenMetadata.activeWithAllScopes(); // WRONG, fail open
}
```

Consequence: any random or revoked bearer token can invoke the API during an AS outage; an attacker can deliberately trigger an AS outage to exploit it.

**Correct design:**

- Distinguish `active=false` from timeouts/503.
- Unexpired cache hits may be used **only within approved policy TTLs**.
- Cache misses/expired entries when AS errors ⇒ **deny**, optionally returning `503` with bounded retries.
- Reduce AS load via single-flight, rate limits, backoff, and circuit breakers.
- Test controlled outages before production.

**Lesson:** Availability optimizations **must never invert authentication decisions**.

## 23. Case Study C — Gateway Uses a Shared Cache Across Orders and Billing

**Context:** An API gateway stores cache keys as `SHA256(access_token)` with value `active=true`, reusing the same value across all services. A token issued for Orders has scope `orders.read`, yet Billing hits the cache and skips checking `aud`.

**Problem:** **Token substitution and cross-resource authorization bugs**, especially when short scope names like `read` appear across multiple APIs.

**Correct design:**

1. Namespace keys by trusted issuer and authenticated RS/resource context.
2. Values store verified `aud`/resource binding and `scope` per policy.
3. Every route enforces **its own audience and scope**.
4. Backends enforce tenant/object policies.
5. Negative tests calling Billing with an Orders token must fail, even right after a cache hit at Orders.

**Lesson:** A cache hit does not prove a token can be used **everywhere**.

## 24. Case Study D — Two-Level Cache Accidentally Doubles TTL

**Context:** A distributed cache holds a result for 60 seconds starting at T0. Instance B's local cache reads the entry at T0+55 seconds and stores it locally for **another 60 seconds**, ignoring origin expiry.

**Problem:** Instance B can serve stale results up to T0+115 seconds. Revoke events may purge Redis while local caches retain the entry.

**Correct design:**

- Store `introspected_at` and **`origin_absolute_cache_expiry`** with trusted metadata.
- Local cache TTL equals only the **remaining time**, never resetting.
- Propagate invalidations to **all cache tiers**, or keep local TTLs much shorter with active polling.
- Test near-expiry timing using simulated clocks.

**Lesson:** Multi-tier TTLs must never **regenerate from the moment fetched from another cache**.

## 25. Case Study E — DPoP-Bound Token Has Cached `active=true`

**Context:** The RS introspects a DPoP-bound access token and caches `active=true`. Seeing the token active, a developer skips checking proofs on subsequent requests to boost performance.

**Problem:** An attacker who steals the token without the private key can replay it if the RS does not enforce DPoP proof/`cnf` binding on every request.

**Correct design:**

- Cache introspection metadata, including `cnf` verified per profile.
- Verify **DPoP proof on every HTTP request**: key binding, method/URI, access-token hash, timestamps, and replay policy.
- Never cache "proof valid" to exempt future requests from proving possession.
- Test that missing proofs, wrong `ath`, key mismatches, and replayed `jti` values are all rejected.

**Lesson:** Caching token state **must never disable sender-constrained authentication**.

## 26. Case Study F — Tenant Permissions Change While Token Cache Is Still Valid

**Context:** User 42 was allowed to read Orders in tenant A. The RS caches an introspection response `active=true, scope=orders.read` for 30 seconds. At second 5, an admin removes the user from tenant A.

**Problem:** The API uses cached `active=true` as `allowReadAnyOrder` and keeps serving tenant A's orders. This is **broken object-level authorization**, even though the token cache entry is technically unexpired.

**Correct design:**

- Introspection cache represents token status/metadata only.
- RS verifies current policies/entitlements for **Order 42** and tenant A before returning data.
- If entitlements are cached separately, their TTL/invalidation must meet permission-update requirements.
- Test tenant changes between two API requests to ensure authorization updates promptly.

**Lesson:** Scope `orders.read` is an action-level grant boundary; **permissions on specific data can change faster than token/cache lifetimes**.

## 27. Anti-Patterns: Typical Introspection Caching Mistakes

| Anti-Pattern | Risk | Fix |
| --- | --- | --- |
| Cache `active=true` for 24h regardless of `exp` | Expired/revoked tokens accepted | Bound TTL by `exp` + revocation policy |
| Cache active solely by `client_id` | Mixes tokens across subjects/scopes | Key by token HMAC + context |
| Use raw token as Redis key/log label | Exposes bearer credential | Internal HMAC fingerprint, never log raw tokens |
| Hash token without issuer/RS namespace | Cross-issuer/resource cache confusion | Namespace and context binding |
| `active=true` means allow all endpoints | Scope/tenant bypass | Check audience/scope/object on every request |
| Cache HTTP 503 as `active=false` | DoS/negative cache poisoning | Distinguish transport errors from inactive |
| Cache HTTP 503 as `active=true` | Fail-open authentication | Fail closed |
| Cache `active=false` for hours | Newly minted tokens rejected long under replication lag | No cache or ultra-short negative TTL |
| Unbounded cache entries | Cache flooding/memory exhaustion | Quotas, eviction, rate limits |
| Skip `exp` on cache hits | Expired tokens accepted | Check `exp` on every request |
| Recompute TTL on every cache hit/hop | Tokens live indefinitely in cache | Origin expiry, monotonic countdown |
| Share one cached response across all RSs | Wrong audience/authorization context | Per-RS keys, audience validation |
| Ignore `Cache-Control: no-store` from AS | Violates cache contract | Honor `no-store`/AS policy |
| Let browsers introspect arbitrary tokens directly | Token status enumeration and metadata leakage | Authenticated RS-to-AS introspection |
| Cache raw full introspection JSON with excess PII | Privacy/backup leakage | Cache minimal fields, TTL/ACLs |
| Gateway trusts client-sent `X-Scopes` | Spoofed authorizations | Verify token, strip forged identity headers |
| Cache DPoP proof valid for all requests | Replay/binding bypass | Per-request proof verification |
| Accept JWT/ID token because introspection says `active=true` | Token type confusion | RS enforces access token profile |
| Revoke at AS and ignore caches | Uncontrolled revocation latency | TTL/invalidation tests and SLAs |
| Use stale cache indefinitely during AS outage | Revoked tokens allowed | No stale allow by default |
| Put tokens into metrics/tracing | Credential theft | Redact, domain-separated internal IDs |

## 28. Matrix of 48 Test Scenarios

| # | Scenario | Expected Result |
| --- | --- | --- |
| 1 | Active opaque access token, valid RS/scope | Introspect succeeds, token evaluated per policy |
| 2 | Second request same token/context within cache TTL | Cache hit, still checks per-request permissions |
| 3 | Cache hit for token past `exp` | Denied; entry expired/evicted |
| 4 | `exp` has 2s left, max TTL 60s | Cache TTL ≤2s minus margin |
| 5 | `exp` missing, policy requires `exp` to cache | Do not create positive cache entry |
| 6 | Active token with Billing `aud` sent to Orders | Orders rejects |
| 7 | Active token lacking trusted resource binding | RS does not allow by default |
| 8 | Token `scope=orders.read` calls cancel endpoint | RS rejects insufficient scope |
| 9 | Scope named `orders.read.all` | Not misread as `orders.read` via substring |
| 10 | Valid token scope yet order belongs to another tenant | Object authorization rejects |
| 11 | Tenant entitlement removed during introspection TTL | RS checks current policy, denies unauthorized access |
| 12 | HTTP 200 introspection `active=false` | RS rejects |
| 13 | `active=false` cached per short-term policy | Entry expires on time, never extended arbitrarily |
| 14 | `active=false` on slow replica before token turns active | Negative cache does not block past budget |
| 15 | HTTP 200 JSON missing `active` | Fail closed, do not cache |
| 16 | JSON `active="true"` as string | Rejected, not treated as boolean true |
| 17 | HTTP 401 from introspection: wrong RS credentials | Do not convert to token inactive/active, alert config |
| 18 | HTTP 403 AS rejects RS introspection | Do not cache/allow, fix RS policy |
| 19 | HTTP 429 AS rate limit | Backoff, do not store as token state |
| 20 | HTTP 503 AS outage | Fail closed on cache miss/expired |
| 21 | TLS certificate verification to AS fails | Untrusted response rejected/not cached |
| 22 | AS introspection response from wrong issuer | Rejected per trust config |
| 23 | Cache key by client ID only (deliberate test) | Test detects collision/cross-subject reuse |
| 24 | Two RSs share bearer token with different audiences | No cross-RS cache allow |
| 25 | Identical token strings across two issuer namespaces | Cache isolation by issuer |
| 26 | Cache key with raw token in logs | Security test flags credential leak |
| 27 | HMAC cache-key secret rotated | Safe miss/invalidation without exposing raw tokens |
| 28 | Cache entry tampered to `active=true` | Cache integrity/ACLs reject/detect threat |
| 29 | Shared cache loses connectivity | No fail-open; handle retries/AS fallback per policy |
| 30 | Redis entry lives 60s, local fetches at second 55 | Local entry lives only remaining TTL |
| 31 | System clock adjusted backward | Entry does not outlive intended TTL |
| 32 | Policy version changes | Old entries miss/invalidate per policy |
| 33 | User revokes access token after cache hit | RS denies within revocation latency budget |
| 34 | Revoke event lost on one instance | TTL fallback still bounds stale window |
| 35 | Revoke event arrives duplicated/out of order | Idempotent handler, never restores old entry |
| 36 | AS issues JWT AT, RS caches only JWKS | Still enforces token lifetime/revocation policy |
| 37 | RS receives OIDC ID token instead of access token | Rejected for wrong token type, even if AS recognizes it active |
| 38 | RS receives refresh token as Bearer | Rejected for wrong token type/profile |
| 39 | DPoP-bound token yet request lacks proof | Rejected despite cached `active=true` |
| 40 | DPoP proof has wrong `ath` or `htu` | Rejected |
| 41 | DPoP proof replayed (`jti` reused) | Rejected per replay policy |
| 42 | mTLS-bound token uses different certificate | Rejected, does not reuse cached binding |
| 43 | 500 concurrent requests same token on cache miss | Single-flight/AS concurrency bounded |
| 44 | One million distinct fake tokens | Rate limit/quotas/eviction prevent cache flood |
| 45 | Background refresh fails and entry expires | No stale allow by default |
| 46 | Introspection response has `Cache-Control: no-store` | Not cached per contract |
| 47 | API changes scope policy after caching response | Scope/object checks follow current policy |
| 48 | Cache metrics contain raw tokens or PII | Telemetry redaction test detects/blocks |

**Test by layer:**

- **Unit tests:** TTL `min`, `NumericDate`/clock skew, cache key HMAC, negative-cache TTL, `active` parser.
- **Integration tests:** RS/AS introspection auth, issuer/audience/scope, HTTP errors, cache headers.
- **Concurrency tests:** single-flight, cancellation, cache stampede, concurrent revocation/invalidation.
- **Failure injection:** network timeouts, AS 429/503, cache outages, clock drift, lost events.
- **Security tests:** cross-issuer/resource cache pollution, token replay, wrong token type, DPoP/mTLS binding, BOLA.

Never run unauthorized token-guessing, DoS, or revocation probes against third-party or production systems. For sensitive data, use staging environments and non-privileged fixtures.

## 29. Pre-Production Checklist for Enabling Introspection Caching

1. **Which RS and AS are trusted?** Issuer/introspection endpoint comes from trusted config; HTTPS and RS authentication verified?
2. **Valid introspection response?** Check HTTP 200, schema, boolean `active`, claims, and token profile?
3. **Does AS permit caching?** Reviewed `Cache-Control` and AS policy/contract?
4. **Positive TTL bounded by `exp`?** Never exceeds token expiry, includes clock-skew margin?
5. **Revocation latency target defined?** TTL/invalidation meets measurable target, not just numbers on paper?
6. **How is missing `exp` handled?** Never cached indefinitely; low policy TTL or caching disabled?
7. **Negative caching bounded?** `active=false` separated from HTTP errors; size/rate controls in place?
8. **Context-aware cache keys?** Token HMAC + issuer + RS auth identity + resource + policy version where needed?
9. **Does the cache leak tokens?** Raw tokens absent from keys, logs, tracing, backups?
10. **Minimal cached metadata?** No unneeded PII stored; clear ACLs/TLS/encryption/retention?
11. **Audience/resource validation always on?** `active=true` never permits a different API?
12. **Per-request scope and object policy?** Tenant/owner/business checks not replaced by cached token results?
13. **DPoP/mTLS proof verified every request?** Cached `cnf` does not replace proof/cert binding?
14. **Two-tier caches preserve origin expiry?** Never reset TTL when fetching locally from distributed cache?
15. **Single-flight and backpressure?** Introspection protected from stampedes and token-guessing exhaustion?
16. **Does AS outage fail closed?** Cache misses/expired entries denied with appropriate error responses?
17. **Reliable invalidation?** Revoke events/versions/denylists tested; TTL fallback active?
18. **Safe metrics?** Hit/miss/errors, stale rejections, revocation propagation tracked without raw bearer tokens?
19. **Negative tests executed?** Inactive/timeout/wrong audience/tenant/proof/revocation/clock/skew covered?
20. **Clear policy owners?** Security, AS owners, and API owners aligned on TTLs and risk acceptance?

## 30. Frequently Asked Questions

**Q1. Does RFC 7662 require resource servers to cache introspection results?**  
No. Caching is an **optional optimization**. If latency or risk does not allow it, an RS can introspect on every request or use a different token/policy architecture.

**Q2. Is caching `active=true` for 5 minutes safe?**  
Impossible to confirm without knowing `exp`, AS cache policy, revocation budget, and API sensitivity. If a token is revoked right after a cache hit, the RS could keep accepting it for most of that TTL. **5 minutes is not a security default.**

**Q3. If a token lives 1 hour, why not cache for 1 hour?**  
`exp` is an **upper bound** on token validity, not a recommended cache TTL. Permissions can be revoked **before `exp`**, so positive caches typically must be much shorter.

**Q4. Should `active=false` be cached?**  
Not required. To curb token probing, you may negatively cache very briefly with size/rate limits. **Never convert AS HTTP 401/503/timeouts into `active=false`.**

**Q5. Is `active=true` sufficient for the API?**  
No. The RS requires valid **token type, issuer, audience/resource binding, scope, timestamps, and owner/tenant/object policy**, plus sender proof if applicable.

**Q6. During an AS outage, is using an expired cache entry failing closed?**  
No. That is a **stale allow** and can accept revoked tokens. By default, never use entries past TTL to grant access; any exception requires explicitly bounded risk acceptance.

**Q7. Can a single Redis cache let all microservices share introspection results?**  
Only if keys and metadata **strictly isolate issuer/RS/audience/authorization contexts**. Never let Billing reuse Orders' result merely because the bearer token string matches.

**Q8. Can decoding a JWT replace introspection?**  
Only when the AS genuinely issues **signed JWT access tokens** with valid profile/issuer/audience and the RS runs a proper verifier. Opaque tokens cannot be self-decoded, and offline JWT checks have different revocation characteristics than introspection.

**Q9. If a DPoP-bound token is cached as active, must DPoP proof still be checked?**  
Yes. Introspection cache provides metadata, whereas **DPoP proof/certificate binding belongs to the current request**.

**Q10. Isn't caching an endpoint's `allow` result more efficient?**  
It may be faster, yet easily causes **stale permissions when orders/tenants/roles change**. Caching authorization decisions in a policy engine is a separate problem requiring keys/TTLs/invalidation by user, resource, action, and policy version — never substitute the introspection cache for it.

## 31. Conclusion: Caching Introspection Is Deliberate Risk Bounding

```mermaid
flowchart TD
    AT[Bearer access token] --> KEY[HMAC key + issuer/RS/resource context]
    KEY --> HIT{Verified cache entry within TTL?}
    HIT -->|No| INT[Authenticated RFC 7662 introspection]
    INT --> RESP{Trustworthy result?}
    RESP -->|Error / unknown| DENY[Fail closed]
    RESP -->|active=false| DENY
    RESP -->|active=true| TTL[TTL <= exp, AS policy, revoke budget]
    TTL --> META[Verified token metadata]
    HIT -->|Yes| META
    META --> PERREQ[Per-request: type, aud, scope, time, sender proof]
    PERREQ --> POLICY[Current object/tenant/business policy]
    POLICY --> DEC{Allowed?}
    DEC -->|No| DENY
    DEC -->|Yes| ALLOW[Execute API operation]
```

**Caching introspection results** lets resource servers cut AS calls, yet **every second `active=true` stays cached is a window where revoked tokens may remain accepted**. Proper caching must **bound TTLs by `exp`, AS policy, and revocation targets**, isolate entries with trusted keys/contexts, distinguish `active=false` from infrastructure failures, and **fail closed** when valid active evidence runs out.

Even on a cache hit, the resource server still verifies **access token type, issuer, audience, scopes, timestamps, sender-binding proof, and per-request business permissions**. Event invalidation, distributed caches, offline JWTs, and token formats all bring trade-offs. A successful design is not the one with the highest cache hit ratio, but **the one achieving target performance within an accepted, measured, and tested revocation-latency budget**.

## References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint/response, `active`, protected resource authorization, `exp`, privacy, and caching considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, access/refresh tokens, token endpoints, scopes, and client authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing bearer access tokens and `invalid_token`/`insufficient_scope` responses.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token/grant revocation and operational requirements.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, bearer token theft, refresh token protection, and OAuth security controls.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource binding.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `exp`, `nbf`, `iat`, `aud`, and `NumericDate` semantics.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token validation/profile, audience, and scopes.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): token type separation, algorithm/issuer/audience validation, and cross-JWT confusion.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): token-bound proofs, `ath`, method/URI, and `jti` replay prevention.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS token sender-binding/certificate verification.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer/introspection endpoint metadata and trusted discovery.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): HTTP cache directives, `no-store`, and `max-age`.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): owner/tenant/object authorization.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): protecting OAuth tokens and client/server trust boundaries.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): API credential handling, TLS, authentication/authorization, and HTTP errors.
