# Cache Hit Ratio

## 1. Scenario: 98% cache hit, yet the Resource Server is still slow and carries security risk

A platform has `orders-api`, `billing-api`, and an Authorization Server (AS). The Resource Servers (RS) accept **opaque access tokens** via the Bearer header and call **RFC 7662 token introspection** when they need to verify token status. To reduce latency and AS load, the engineering team caches `active:true` results.

Dashboard after one week of deployment:

```text
orders-api, 10:00–10:05
  reported cache hit ratio:        98%
  protected API latency p99:     1.6 s
  AS introspection timeout rate:  1.8%
  revocation propagation:       12.0 s
  security budget (approved):    5.0 s
```

Why is **98% hit** still not enough to conclude the system is healthy?

- **2% of misses might land right on sensitive requests**, dominating p99 latency.
- The AS might be receiving **more retries** than cache misses, creating overload.
- The cache might be using `expireAfterAccess`, allowing a revoked token to be reused for too long.
- Hit ratio is calculated over **all lookups**, including millions of invalid token queries, inflating the number artificially.
- One pod has a 99% hit ratio while a newly scaled pod has 0%; an unweighted average is easily misleading.
- Hit ratio does not prove the cache key properly separates **issuer, audience, and tenant/trust context**.

The direct topic of this lesson is **“Cache hit ratio”**, in the **“Performance”** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The broader goal of the module is to understand OAuth 2.0 opaque tokens and distinguish JWTs, introspection, scopes, audience, expiration, revocation, caching, and fault tolerance.

**Practical objective:** measure cache hit ratio with the right denominator, relate it to **AS QPS, p95/p99, and infrastructure cost**, and especially **never trade off expiry/revocation or issuer/audience validation for a pretty metric**.

> **Key takeaway:** Cache hit ratio is an **indicator of cache efficiency**; it is not an indicator that **the token is still active**, **the request is authorized**, or **the AS/Resource Server is secure**.

## 2. Opaque access tokens: why cache introspection?

An **opaque token** is a value that the RS **is not expected by default to decode into claims**. In the common model, it is a random reference string; the AS holds token/grant state and provides **introspection** results to authorized RS callers.

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_example_T1
```

When the RS does not have a valid verification result, it calls the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-rs-caller-credential>
Content-Type: application/x-www-form-urlencoded

token=otk_example_T1
```

A successful response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "sub": "test-user-17",
  "scope": "orders.read",
  "exp": 1893456000
}
```

**RFC 7662 requires `active` in a successful response**. Other fields (such as `iss`, `aud`, `scope`, `exp`) are **optional per the RFC**, though an AS–RS contract may require a specific subset to protect a given resource.

Without caching, a request with a Bearer token typically incurs a network round trip to the AS; cost grows with API request rate and the number of RS instances. Caching can reduce repeated round trips **within an approved short window**.

**Do not use caching as an unbounded replacement for AS state verification.** An opaque token can be revoked before `exp`; caching `active:true` is a **snapshot**, not a guarantee that the AS will continue to treat the token as active.

## 3. Cache flow in a Resource Server

```mermaid
flowchart TD
    C[Client Bearer token] --> F[RS Bearer authentication]
    F --> Q{Cache lookup by trusted token context}
    Q -->|Positive hit within hard limits| V[Recheck exp and policy version]
    Q -->|Miss or expired entry| I[Trusted AS RFC7662 introspection]
    I --> A{Valid result?}
    A -->|active=true| P[Check issuer, audience, exp, grant profile]
    A -->|active=false| N[Reject token, optional bounded negative cache]
    A -->|timeout/5xx/caller failure| E[Fail closed, do not invent state]
    P --> W[Store positive snapshot with bounded TTL]
    W --> V
    V --> Z[Per-request scope, tenant, object, sender-binding checks]
    Z --> R[Allow or deny resource operation]
```

**Key points of the flow:**

1. A cache hit is only valid if the entry is still within **hard TTL**, has not reached `exp`, and matches the trust/policy context.
2. An `active:true` status from the AS is not sufficient on its own to bypass **audience, issuer, and object-level permissions**.
3. **AS `active:false` with HTTP 200** is still a protocol-valid introspection response, but the RS must not grant Authentication.
4. **AS timeout/5xx/HTTP 401 caused by RS caller secret** is not `active:false`; dependency errors must be classified separately and **fail closed**.
5. Per-request **DPoP/mTLS sender proofs** must not be skipped just because introspection metadata was cached.

## 4. What is cache hit ratio? Formula and measurement boundaries

For a consistently defined set of **eligible cache lookups**:

\[
\text{Hit ratio} = \frac{\text{Number of lookups returning a valid entry from cache}}{\text{Total eligible lookups}}.
\]

Over the same window:

\[
\text{Miss ratio}=1-\text{Hit ratio}.
\]

Example:

```text
eligible lookups:       100,000
valid positive hits:    84,000
cache misses:           16,000

positive hit ratio = 84,000 / 100,000 = 84%
miss ratio         = 16%
```

However, the calculation is only meaningful when you define:

- **Which lookups are eligible?** Only Bearer access tokens used for protected APIs, or every HTTP request including health/CORS?
- **How many lookups does one request perform?** Once at the Bearer filter, or multiple times within the same request?
- **Are negative cache hits counted?** If so, do they overstate AS savings for valid tokens?
- **Are stale entries counted as hits?** They must not be counted as **valid positive hits** even if a cache library reports a `hit` at the storage level.
- **Does a hit grant authorization?** Caching is only one step; authentication/authorization can still deny.

Therefore, always name metrics specifically enough, such as **`positive_valid_hit_ratio`**, **`negative_hit_ratio`**, **`lookup_hit_ratio`**. Do not plot an ill-defined “Cache hit %” line.

## 5. Classifying cache hits: valid positive, negative, stale, and bypass

| Scenario | Storage-level lookup | Security decision | Measurement recommendation |
| --- | --- | --- | --- |
| Entry `active:true`, within hard TTL and not expired | Hit | May proceed to policy checks | `positive_valid_hit` |
| Entry `active:false` validly negative-cached | Hit | Reject token | `negative_hit` |
| Entry `active:true` but `now>=exp` | Possible storage hit | **Do not accept** | `stale_rejected` + miss/revalidation per policy |
| Entry invalidated due to revocation | Miss | Call AS or reject per state event | `invalidated_lookup` |
| Entry from a different issuer/audience | Must not be treated as a usable hit | Do not misuse | `trust_context_mismatch` |
| Bearer header missing token | No lookup | Challenge per route policy | `no_credential` |
| Malformed Bearer syntax | Should not introspect | Reject request | `malformed_credential` |
| AS timeout when cache expired | Miss, load failed | **Fail closed** | `load_failure`/`verification_unavailable` |
| CORS preflight/public endpoint requiring no authentication | Bypass | Per route/CORS policy | Exclude from eligible denominator |

**Do not use raw Caffeine hit count as the sole security SLI.** Caffeine can report a storage-level entry hit before application policy blocks it due to expiration/binding. A security-safe metric must be measured **after the hard validity guard**.

**Caching `active:false`** can reduce load from repeated invalid tokens, but it does not mean authentication performance for legitimate users has improved. Separate negative hits so they do not mask a poor positive hit ratio.

## 6. Denominator: per lookup, per request, or per token?

Suppose there are 10,000 protected requests in one minute:

```text
10,000 HTTP protected requests
  1,000 anonymous/malformed -> no introspection lookup
  9,000 bearer authentication attempts
  8,700 eligible cache lookups
    8,000 positive hits
    500 negative hits
    200 misses
```

Different ratios:

| Calculation | Formula | Value |
| --- | --- | --- |
| Positive hit over eligible lookups | `8,000 / 8,700` | **91.95%** |
| Total storage hits over eligible lookups | `(8,000+500)/8,700` | **97.70%** |
| Positive hit over all protected HTTP requests | `8,000 / 10,000` | **80%** |
| Cache miss over eligible lookups | `200 / 8,700` | **2.30%** |

All of these numbers are correct **by their own definitions**, yet they answer different questions. If a dashboard shows 97.7% and the team assumes “97.7% of user requests are authenticated without the AS”, that conclusion is wrong.

A single user request can have **multiple internal authentication attempts** when an application calls nested services or retries. Therefore, **HTTP requests**, **logical verifications**, and **physical AS calls** must be defined separately.

## 7. Logical verification vs. physical AS introspection call

One RS logical verification can:

1. Return a valid cache hit, with no AS call.
2. Cache miss → one AS HTTP call.
3. Cache miss → one failed AS HTTP call → bounded retries, possibly two or three calls.
4. Cache miss → wait on another request's in-flight load (single-flight), creating no new call.

```text
1,000 logical token verifications
  850 cache positive hits
  100 cache misses satisfied by coalesced loads
   50 cache misses with separate HTTP loads

100 physical AS calls:
  50 leader calls (100 misses coalesced behind them)
  + 50 bounded retries
```

In the example above:

\[
H_\text{lookup}=850/1000=85\%.
\]

However, **AS calls saved** depends on **coalescing and retries**, not only `1-H`. The numbers above assume 100 waiters share 50 in-flight leader calls: 50 initial HTTP calls plus 50 retries. If every miss triggers multiple retries, outbound AS QPS can still rise even when the hit ratio is unchanged.

**Instrument:**

```text
oauth_rs_cache_lookups_total{result=...}
oauth_rs_verifications_total{outcome=...}
oauth_rs_introspection_http_attempts_total{outcome=...}
oauth_rs_inflight_load_waits_total
```

These are custom-designed metric names, **not emitted by Spring Security by default**. A logical/physical reconciliation table helps detect retry storms and duplicate loads.

## 8. Hit ratio across multiple cache layers: local L1 and shared L2

A two-layer architecture:

```mermaid
flowchart LR
    R1[RS pod 1] --> L1A[(L1 in-memory)]
    R2[RS pod 2] --> L1B[(L1 in-memory)]
    L1A --> L2[(L2 shared cache)]
    L1B --> L2
    L2 --> A[AS introspection]
```

Suppose `H1` is the **L1 hit ratio over all eligible lookups**, and `H2` is the **L2 hit ratio only over L1 misses**. When the layers are independent in lookup classification, the probability of **not having to call the AS** is:

\[
H_\text{combined}=H_1+(1-H_1)\,H_2.
\]

Example:

```text
H1 = 70% of all eligible lookups
H2 = 80% of L1 misses

combined hit = 70% + 30% × 80% = 94%
AS misses    = 6% of eligible lookups
```

**Do not take the average `(70%+80%)/2 = 75%`.** The denominators at the two layers are different.

### Model caveats

- Both layers must honor the same **issuer/audience/policy/expiry context**.
- An L2 hit does not permit L1 to cache for another full TTL; the **original hard deadline** must be preserved.
- A shared cache can become a bottleneck or a leak point for raw token metadata; it requires TLS/auth ACLs and retention limits.
- Negative hits, stale rejects, retries, and coalescing can cause the simple formula not to reflect the entire request flow.
- If an L1 miss does not always query L2 (policy bypass/rate limit), the denominator for `H2` must be **L2 eligible lookups**, and computed according to the actual flow.

## 9. Weighted aggregation: 99% on a small pod does not offset 30% on a large pod

Suppose there are three pods:

| Pod | Lookups / min | Hits | Hit ratio |
| --- | ---: | ---: | ---: |
| A | 100 | 99 | 99% |
| B | 100 | 95 | 95% |
| C | 9,800 | 2,940 | 30% |

Simple average of the three percentages:

\[
(99\%+95\%+30\%)/3 \approx 74{,}67\%.
\]

Whereas the real system:

\[
H_\text{global}=(99+95+2940)/(100+100+9800)=31{,}34\%.
\]

**Correct approach:** divide **total hits / total lookups** within the same scope/window, not an unweighted average of per-pod percentages.

At the same time, inspect **per-pod distributions**. If the aggregate is 94% while one region or customer tier has a 20% hit ratio along with terrible p99, the global figure can hide a localized outage.

In multi-tenant setups, avoid putting dynamic `tenant_id` into Prometheus labels; measure by **bounded service/region/tier** and use protected diagnostic tooling when deep analysis is needed.

## 10. Hit ratio is not enough: a three-dimensional metric set is needed

| Perspective | Metrics | Question answered |
| --- | --- | --- |
| **Cache efficiency** | Positive valid hit ratio, L1/L2 hits, evictions, load count | Is the cache avoiding work? |
| **Performance** | AS QPS, cache/AS p95/p99, CPU/DB, RS API p99 | Does saved work translate into latency/capacity? |
| **Security & correctness** | `active:false` rejects, hard `exp` checks, revocation staleness, wrong aud/iss, fail-closed | Is the cache using wrong permissions or expired state? |

A system with 90% valid hits but **0 cases of the cache accepting a token past the revoke deadline** can be better than one with 99.9% hits whose staleness violates policy.

**Optimization order:** establish security invariants first, choose a TTL and cache design that satisfy them, and only then optimize hit ratio and latency within approved bounds.

## 11. From hit ratio to Authorization Server load: estimation formula

If each eligible lookup **independently** generates exactly one AS call on a miss, with no retries and no single-flight, we have:

\[
\lambda_{\text{AS}}\approx \lambda_{\text{eligible}}\,(1-H).
\]

Suppose `orders-api` receives 20,000 Bearer-authenticated requests/s, one lookup per request:

| Valid hit ratio | Estimated AS calls/s | Reduction vs. no cache |
| --- | ---: | ---: |
| 0% | 20,000 | 0% |
| 50% | 10,000 | 50% |
| 80% | 4,000 | 80% |
| 90% | 2,000 | 90% |
| 95% | 1,000 | 95% |
| 99% | 200 | 99% |
| 99.5% | 100 | 99.5% |

This calculation is useful for **capacity planning**, but its assumptions must be stated. In practice:

\[
\lambda_{\text{AS physical}}
\approx \lambda_{\text{miss leader}}
\times \text{mean attempts per leader}.
\]

A **miss leader** is a load that actually calls the AS, not every waiter experiencing the miss. Retries, timeouts, circuit/bulkhead controls, connection pooling, and AS policy all change the outcome.

**Do not conclude that `H=99\%` means AS capacity requirements drop by 99% at all times.** A cluster-wide cache flush can immediately send the AS back near 20,000 req/s, far exceeding steady-state provisioned capacity.

## 12. From hit ratio to mean latency: accurate calculation, yet insufficient

A simple model:

\[
E[L] \approx H\,L_{\text{hit}}+(1-H)\,L_{\text{miss}},
\]

where:

- `L_hit` is authentication latency on a cache hit.
- `L_miss` includes cache lookup, the AS round trip, JSON parsing, and policy checks.
- This is an **approximate mean latency** at the auth stage, not full API response latency.

Example:

```text
Cache hit authentication duration:   0.4 ms
AS miss authentication duration:    80.0 ms
Positive hit ratio:                 90%

Expected auth mean:
  0.9 × 0.4 + 0.1 × 80 = 8.36 ms
```

When `H=99%`:

```text
Mean auth duration = 0.99×0.4 + 0.01×80
                   = 1.196 ms
```

This is a clear benefit of caching. However, **p99 cannot be computed as a weighted average of hit p99 and miss p99**. Mixture distributions have heavy tails; a small miss rate can still dominate p99.

## 13. Tail latency: why can 99% hit still have bad p99?

Suppose:

- 99% of requests have cache-hit latency ~0.4 ms.
- 1% of requests miss and wait 200–2,000 ms for the AS.

At **p99**, we are standing right on the boundary between the hit group and the miss group. If the hit ratio drops just from 99% to 98%, **a portion of requests at p99 fall into the miss group**. Tail latency can swing sharply depending on the distribution, network jitter, and request scheduling.

```text
H=99.0%: misses are 1.0% of lookups
H=98.0%: misses are 2.0% of lookups

AS physical calls roughly double for same eligible QPS
(nếu không coalescing/retries).
```

**Do not infer p99 solely from H and mean miss latency.** Measure actual histograms/traces covering hits, misses, and timeouts, then check:

1. RS inbound p95/p99 latency.
2. Cache hit vs. miss latency distributions.
3. RS→AS introspection p95/p99 and timeout rate.
4. AS DB/backend processing latency.
5. Whether the histogram includes failed/timed-out requests.

An AS timeout may **be excluded from the histogram of successful introspection**, making AS p99 look artificially good. **Error rate must be tracked alongside latency.**

## 14. TTL bounded by `exp`: performance must not extend token lifetime

An access token has `exp` as an absolute timestamp. Under a policy with no leeway:

\[
\text{expired}\Longleftrightarrow\text{now}\geq\text{exp}.
\]

Suppose token `T1` has 3 seconds left until `exp`, and the cache policy is 30 seconds:

```text
12:00:00  AS active=true, exp=12:00:03
12:00:00  RS inserts T1 in cache with configured max TTL=30s
12:00:03  token expired
12:00:10  token must not be accepted
```

**Wrong:** Using the positive entry until 12:00:30 simply because cache `expireAfterWrite(30s)` has not evicted it yet.

**Right:** Even if cache storage still holds the entry, a **request-specific hard guard** must verify `now < exp`. Better yet, use a **per-entry TTL** ≤ remaining lifetime to avoid holding unusable entries.

With an AS–RS contract providing a trustworthy `exp`:

\[
TTL_{\text{positive}}
\leq \min(TTL_{\text{configured}},\ \max(0,exp-now)).
\]

**`exp` is optional per RFC 7662.** If the RS requires expiry metadata, missing `exp` must be rejected per contract. If the AS only returns `active`, the RS needs a **conservative dedicated policy** (no cache or ultra-short TTL), rather than inventing `exp=now+10 years`.

**Clock skew** can cause the RS to think a token is not yet expired when the AS already treats it as expired, or vice versa. Synchronize clocks, use UTC `Instant`/NumericDate seconds, bound approved leeway, and test time units; do not increase TTL to “fix” skew.

## 15. TTL bounded by the revocation staleness budget

An opaque access token can **be revoked before `exp`**. If the RS retains an `active:true` snapshot, it may keep accepting the revoked token until the cache expires or receives invalidation.

Definition:

```text
revocation commit timestamp (authoritative AS): t_commit
last new RS authentication accepted using revoked T: t_last_accept

observed revocation staleness =
  max(0, t_last_accept - t_commit)
```

For example, the security team approves **≤5 seconds** under a defined topology/failure model:

```text
positive max TTL:          2 seconds
AS replication lag:        up to 1 second
network/queue uncertainty: up to 0.5 seconds
observed staleness target: 5 seconds
```

A 2-second TTL **does not by itself guarantee a 5-second revocation SLO** if an AS replica can return stale state indefinitely, or if an invalidation event is lost and an old loader reinserts a positive entry.

**Measure end-to-end:** AS commit → all RS pods eventually stop accepting **new authentications** using token T. Do not measure only cache eviction or RFC 7009 `POST /revoke` HTTP 200.

**There is no universal RFC requirement that every RS must revoke instantaneously**, because cache/replication characteristics differ. The system must document its **acceptable staleness level**, test it, and choose a compatible architecture. If **zero-staleness** is required, positive caching may not be appropriate for that operation.

## 16. Combined safety boundary: when can an entry be used?

A conceptual predicate:

```text
usable_positive_entry(entry, request, now) =
    entry.trusted_by_current_policy
    AND entry.source_is_trusted_AS
    AND entry.issuer_matches_trust_registry
    AND entry.audience_contains_current_RS
    AND entry.created_at + configured_hard_ttl > now
    AND entry.expires_at > now
    AND entry.revocation_policy_window_not_exceeded
    AND entry.not_invalidated_by_authoritative_event
    AND request_specific_binding/authorization_rechecked
```

This is **not an RFC formula**, but an architectural checklist. Several conditions require knowing **state version, issuer, and grant/tenant policy** from the AS–RS contract. Without sufficiently trustworthy information, do not turn a missing value into `true`.

**Key distinctions:**

- Cached metadata can confirm **previously known state**; it has no authority to bypass revocation/expiry.
- Scope in a cached principal authorizes **request-level authorization** when required by a route; it does not make the user the owner of every order.
- DPoP/mTLS sender-binding is a check **on the current request** (proof, cert), not something cached once and then skipped.
- If an account/tenant membership is revoked outside the token, the app may need a **separate authorization version/cache policy**, rather than assuming the opaque token cache resolves all business state.

## 17. Cache key: exact token identity, issuer, and resource context

**Do not use `sub` or `client_id` as the cache key** for token introspection results. The same subject/client can have multiple opaque tokens:

```text
Token T1:
  sub=user-17, audience=orders, scope=orders.read, exp=12:10

Token T2:
  sub=user-17, audience=billing, scope=billing.read, exp=12:15

Token T3:
  sub=user-17, audience=orders, scope=orders.write, revoked=true
```

If the cache key is only `user-17`, a request with T3 could mistakenly retrieve T1/T2's principal. That is no longer a performance bug—it is an **authorization bypass**.

A safe key can be designed as:

```text
cache key = HMAC-SHA256(
  secret_cache_key,
  canonical_context || length_prefix(raw_opaque_token)
)

canonical_context includes:
  trusted AS alias
  resource server / expected audience alias
  authentication policy version
  tenant/trust partition when AS policy requires it
```

**HMAC reduces the exposure surface of raw tokens in keys/logs/metrics**, but you still need to protect the key and cache metadata; a hash does not itself verify that the token is active. Key context must come from **trusted deployment config/verified identity**, not directly from an untrusted Host/header to select an AS or inject a tenant.

With a single fixed RS/AS, a simple token HMAC may suffice **within that cache's scope**; with a shared L2 across multiple issuers/resources, explicit namespace/policy partitioning is required.

## 18. Negative caching: raises hit ratio while masking user demand

If clients repeatedly send invalid tokens, a negative cache can reduce requests to the AS. However, **this does not mean improved ability to serve valid access tokens**.

```text
Before negative cache:
  100 active token verifications -> 80 positive hits
  900 unknown token attempts     -> 0 negative hits
  total storage hit              -> 80/1000 = 8%

After negative cache:
  100 active token verifications -> 80 positive hits
  900 unknown repeated attempts  -> 890 negative hits
  total storage hit              -> 970/1000 = 97%
```

A “97% hit!” dashboard can hide that the **active-user positive hit ratio is still 80%**, and the AS/RS still have to process many malicious/broken requests.

**Separate:**

- `positive_valid_hit_ratio` for the efficiency of verified active tokens.
- `negative_hit_ratio` for the rate of AS load reduction from repeated invalid attempts.
- `invalid_token_rate`, `caller_rejected`, and AS dependency health so malicious traffic is not turned into a healthy KPI.

**Negative caching is risky** when the AS uses eventual-consistency replicas: a newly issued token may temporarily appear as `active:false`; a negative cache will mask the newly available state. If you choose negative caching, it requires a **very short TTL, caller/context isolation, and a clear AS contract**. Never cache **network timeout/5xx/caller 401** as `active:false`.

## 19. Thundering herd: concurrent misses flood the AS

Suppose 200 requests carry the same token T1 on one pod when the cache entry expires:

```text
Without single-flight:
  200 cache misses
  200 parallel introspection HTTP calls

With correctly scoped single-flight:
  200 cache misses
  1 in-flight AS introspection load
  199 waiters reuse its verified result
```

**Single-flight** differs from a cache hit: the 199 requests can be **coalesced waiters**, not positive hits at lookup time. If lumped into hits, document it clearly because the ratio will look prettier even though calls had to wait on the AS.

For Caffeine cache, `cache.get(key, mappingFunction)` synchronizes computation of the mapping for the same key within a single cache instance; cross-instance behavior is not automatic. With a shared L2, a suitable coalescing/lease/distributed-lock mechanism is needed, or bounded fan-out must be accepted.

**Limitations:**

- Single-flight does not eliminate AS latency for waiters; it only avoids duplicate load.
- HTTP call timeouts must have a **bounded deadline**; do not hold thousands of waiters indefinitely.
- Retries must be bounded/jittered; if all 200 requests retry independently after a failure, they cause a storm.
- Do not apply a single global lock across all tokens: it easily turns the cache into a bottleneck and DoS vector.
- Cache key/loader must distinguish issuer/audience/policy and never coalesce unrelated tokens.

## 20. Cold start, auto-scaling, and cache warm-up

A new RS pod's local cache starts empty:

```text
Pod A (warm): hit 97%
Pod B (warm): hit 96%
Pod C (new):  hit 0% during first seconds

Load balancer shifts 30% of traffic to Pod C
  -> AS QPS spike even if global cache dashboard lags.
```

Causes of temporary cache miss spikes:

- Rolling deploys/auto-scaling introduce new pods with an **empty local cache**.
- Changing the HMAC key/policy version creates a **new namespace**.
- Changing eviction/maximum size drops hot entries.
- Short token lifetimes or clients rotating access tokens en masse.
- Mass logout/revocation/forced cache invalidation.
- AS region failover or trust configuration changes.

**Do not warm up by harvesting raw tokens from logs.** Only cache on real requests with valid authorization; if pre-warming is needed, it must use a clearly defined **synthetic/authorized** approach without breaking privacy or spreading credentials.

Mitigations: gradual rollout, per-pod QPS caps/bulkheads, request coalescing, AS capacity headroom, monitoring per-pod hit ratio and AS physical QPS, and testing before/during/after rollout. Do not rely on **AS capacity at 99% steady-state hit** and ignore the cold-cache peak.

## 21. Spring Boot Resource Server: introspection and cache placement

In **Spring Boot 3.x / Spring Security 6.x Servlet API**:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("com.github.ben-manes.caffeine:caffeine")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: rs-orders
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

app:
  security:
    expected-issuer: https://auth.example.test
    expected-audience: https://orders.example.test
    positive-cache-max-ttl: 2s
```

**This is a synthetic configuration snippet**, not a complete runnable application. The Spring Boot starter can provide an `OpaqueTokenIntrospector` from `opaquetoken` properties; the custom example below wraps a delegate and injects the guarded bean. Read `app.security.*` using `@ConfigurationProperties`/typed config depending on the project.

Flow:

```text
BearerTokenAuthenticationFilter
  -> AuthenticationManager / OpaqueTokenAuthenticationProvider
  -> VerifiedCachingIntrospector (custom)
       -> getIfPresent(key): positive hit?
       -> cache miss/expiry -> trusted NimbusOpaqueTokenIntrospector
            -> POST RFC7662 to AS
       -> validate issuer/audience/exp
  -> authenticated principal
  -> route scope / object / sender-binding authorization
```

**Important:** Spring `.opaqueToken()` **does not automatically enable a positive cache that is safe with respect to `exp`/revocation SLOs**. Caching requires an explicit design/bean, not an assumption based on the name `OpaqueTokenIntrospector`.

### SecurityFilterChain using the injected introspector

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfig {
  @Bean
  SecurityFilterChain ordersChain(
      HttpSecurity http,
      OpaqueTokenIntrospector cachingIntrospector) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(cachingIntrospector)))
        .build();
  }
}
```

**Disabling CSRF in this example applies only to stateless APIs authenticated via Bearer headers**, not unconditionally to BFF/cookie sessions. `securityMatcher("/api/**")` does not protect other URLs; the application must have a **fallback security chain** or explicit, tested protection scope.

## 22. Java/Caffeine: positive cache with hard TTL and expiry guard

The example below is an **educational sample for a fixed RS/AS**, requiring `iss`, `aud`, and `exp` in the AS–RS contract and **caching only positive introspection**. The `cacheKey` function is injected as an **HMAC token + trusted namespace** function (Section 23). The cache lasts at most **2 seconds**, while always checking `exp` at use time.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.function.Function;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class VerifiedCachingIntrospector
    implements OpaqueTokenIntrospector {

  private static final Duration MAX_POSITIVE_TTL = Duration.ofSeconds(2);

  private record Entry(
      OAuth2AuthenticatedPrincipal principal,
      Instant expiry,
      Instant hardDeadline) {}

  private final OpaqueTokenIntrospector delegate;
  private final Function<String, String> cacheKey;
  private final Clock clock;
  private final String expectedIssuer;
  private final String expectedAudience;
  private final Cache<String, Entry> positive;

  public VerifiedCachingIntrospector(
      OpaqueTokenIntrospector delegate,
      Function<String, String> cacheKey,
      Clock clock,
      String expectedIssuer,
      String expectedAudience) {

    this.delegate = delegate;
    this.cacheKey = cacheKey;
    this.clock = clock;
    this.expectedIssuer = expectedIssuer;
    this.expectedAudience = expectedAudience;
    this.positive = Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(MAX_POSITIVE_TTL)
        .recordStats()
        .build();
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    String key = cacheKey.apply(rawToken);
    Entry hit = positive.getIfPresent(key);

    if (hit != null && stillUsable(hit)) {
      return hit.principal();
    }
    if (hit != null) {
      positive.invalidate(key);
    }

    // Caffeine coalesces computation of same key within this cache instance.
    Entry fresh = positive.get(key, ignored -> loadFromAS(rawToken));

    // Recheck after potentially long AS round trip.
    if (!stillUsable(fresh)) {
      positive.invalidate(key);
      throw new BadOpaqueTokenException("Access token is no longer usable");
    }
    return fresh.principal();
  }

  private Entry loadFromAS(String rawToken) {
    OAuth2AuthenticatedPrincipal principal = delegate.introspect(rawToken);

    Object issuer = principal.getAttribute("iss");
    Object audience = principal.getAttribute("aud");
    Instant exp = parseExpiry(principal.getAttribute("exp"));
    Instant now = clock.instant();

    if (!expectedIssuer.equals(issuer)
        || !expectedAudience(audience)
        || exp == null
        || !exp.isAfter(now)) {
      throw new BadOpaqueTokenException("Trusted resource token policy failed");
    }

    // Hard-deadline check remains even if Caffeine has not yet evicted.
    Instant deadline = now.plus(MAX_POSITIVE_TTL);
    return new Entry(principal, exp, deadline);
  }

  private boolean expectedAudience(Object value) {
    if (value instanceof String single) {
      return expectedAudience.equals(single);
    }
    return value instanceof Collection<?> many
        && many.contains(expectedAudience);
  }

  private static Instant parseExpiry(Object value) {
    try {
      if (value instanceof Instant instant) return instant;
      if (value instanceof Number number) {
        long epochSeconds =
            new BigDecimal(number.toString()).longValueExact();
        return Instant.ofEpochSecond(epochSeconds);
      }
    } catch (NumberFormatException
             | ArithmeticException
             | DateTimeException invalid) {
      return null;
    }
    return null;
  }

  private boolean stillUsable(Entry entry) {
    Instant now = clock.instant();
    return entry.expiry().isAfter(now)
        && entry.hardDeadline().isAfter(now);
  }
}
```

### What does the sample code guarantee and not guarantee?

**Demonstrates:**

- Positive caching; **does not cache AS timeouts, 5xx, or `active:false`** as a principal.
- A positive entry is created **only after the trusted delegate introspects and issuer/audience/expiry profile checks pass**.
- `expireAfterWrite` does not reset TTL on hits; hardDeadline and `exp` are checked **before every return**.
- Loads for the same key **are coalesced by Caffeine within the same instance**.
- Does not store the raw token as the cache key when `cacheKey` is a properly implemented HMAC.

**Not production-ready for every topology:**

- `MAX_POSITIVE_TTL=2s` is just an **example policy**; it does not guarantee a revocation SLO if AS replica lag or grant state propagation is longer.
- No **event invalidation/tombstone/fencing**; a stale in-flight AS response can create a positive snapshot after revocation, and staleness depends on TTL/AS consistency.
- Cache lookup + invalidate + load **is not an atomic transaction**; concurrent invalidation can cause extra misses, races, and a need for stronger synchronization depending on security requirements.
- `Clock` and the Caffeine ticker must be coordinated in **tests using fake time**.
- Does not provide a bounded total deadline, request throttling, connection pool, HTTP retries, mTLS/DPoP verifier, or multi-AS routing.
- Whole-second NumericDate `exp` or `Instant` is a **contract assumption**; fractional seconds or custom parsers must be handled separately.
- Does not cache **route/object authorization decisions**; every request must still verify scope, tenant, owner, and sender-binding.
- `cacheKey` must not log the raw token or take an HMAC key from a client-provided header.

**Do not use this code to claim automatic compliance.** HTTP AS contract tests, load tests, synthetic revocation tests, and security reviews are mandatory.

## 23. HMAC cache key: reduces token exposure but does not grant authority

An illustrative implementation:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TokenCacheKeys {
  private TokenCacheKeys() {}

  public static String hmacKey(
      String rawToken, String trustedNamespace, byte[] hmacSecret) {
    try {
      Mac mac = Mac.getInstance("HmacSHA256");
      mac.init(new SecretKeySpec(hmacSecret, "HmacSHA256"));

      byte[] context = trustedNamespace.getBytes(StandardCharsets.UTF_8);
      byte[] token = rawToken.getBytes(StandardCharsets.UTF_8);

      mac.update(ByteBuffer.allocate(Integer.BYTES)
          .putInt(context.length).array());
      mac.update(context);
      mac.update(ByteBuffer.allocate(Integer.BYTES)
          .putInt(token.length).array());
      mac.update(token);

      return Base64.getUrlEncoder().withoutPadding()
          .encodeToString(mac.doFinal());
    } catch (GeneralSecurityException ex) {
      throw new IllegalStateException("HMAC cache key setup failure", ex);
    }
  }
}
```

Example trusted namespace:

```text
as=primary-auth;resource=orders-api;policy=v5
```

**The namespace must be built from trusted configuration** (AS registry, expected audience, policy version), never taken directly from client-sent query/header/Host values to pick an AS arbitrarily.

When caching across multiple ASs or multiple resources, **each cache partition** must have an appropriate key context/metadata. The HMAC key needs strong entropy, must be stored in a secret manager, must have a rotation/versioning plan, and must never appear in traces. An HMAC digest **does not prove a token is active** and does not replace RFC 7662 introspection.

This is a **logical sample**, not a complete cryptographic key lifecycle solution. Creating a new `Mac` per call has overhead; benchmark before optimizing with `ThreadLocal` (which carries key-rotation/thread-retention risks), and never use an insecure global mutable `Mac`.

## 24. Spring wiring: separating delegate, policy, and cache bean

Explicit wiring example (requiring appropriate imports for Spring 6.x):

```java
import java.time.Clock;
import java.util.function.Function;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueTokenCacheConfig {

  @Bean
  OpaqueTokenIntrospector verifiedCachingIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret,
      @Value("${app.security.expected-issuer}") String expectedIssuer,
      @Value("${app.security.expected-audience}") String expectedAudience) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

    // HMAC key là giả định injected từ approved secret manager:
    Function<String, String> keyFactory =
        raw -> trustedTokenCacheKeyFactory(raw); // app-defined

    return new VerifiedCachingIntrospector(
        delegate, keyFactory, Clock.systemUTC(),
        expectedIssuer, expectedAudience);
  }

  // trustedTokenCacheKeyFactory là method app-defined, không phải Spring API.
}
```

**This snippet is a wiring skeleton, not a standalone runnable class:** `trustedTokenCacheKeyFactory` must be implemented using an HMAC secret + trusted namespace injected from a secret manager; the code above **intentionally contains no real secrets**. `NimbusOpaqueTokenIntrospector` and its constructors must be checked against the Spring Security version in use; HTTP connect/read/pool/total deadlines must be configured on the appropriate HTTP client rather than relying on defaults.

**Do not create two competing `OpaqueTokenIntrospector` beans** and leave `SecurityFilterChain` using the plain delegate. Verify that the chain actually calls the wrapper using a test Bearer header and a fake/HTTP test AS.

### Place cache before or after a custom validator?

Safe model:

```text
Raw token
  -> trusted token namespace/HMAC
  -> caching wrapper that enforces hard deadline on every hit
     -> AS delegate and resource policy validation on every miss
  -> per-request authorization/sender-binding
```

If **policies change rapidly**, the cached principal must carry a **policy version** or be invalidated—never bypass new policy for the sake of hit ratio. Do not cache a boolean “user may refund any order” based on the token, because object ownership/tenant state can change.

## 25. Metrics with Micrometer: storage hits vs. valid positive hits

With **Spring Boot 3.x + Micrometer**:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Inside the wrapper, results can be recorded at the **application boundary**:

```java
// Gợi ý thêm field MeterRegistry (Micrometer) vào wrapper.
// Các counter names và bounded labels là application-specific.

void recordLookup(
    io.micrometer.core.instrument.MeterRegistry registry,
    String outcome) {
  registry.counter(
      "oauth.rs.cache.lookups",
      "resource_server", "orders-api",
      "outcome", outcome)
    .increment();
}

// Gọi đúng một lần cho mỗi eligible logical lookup:
// recordLookup(registry, "positive_valid_hit");
// recordLookup(registry, "negative_hit"); // only if implemented
// recordLookup(registry, "miss");
// recordLookup(registry, "stale_rejected");
```

**Avoid double-counting** when a stale storage hit is invalidated and then leads to a miss: pick one `outcome` per eligible lookup and add a separate `cache_stale_rejected_total` counter if needed.

If using `Caffeine.recordStats()` and `cache.stats()`, Caffeine records **storage-level hit/miss/load/eviction**, unaware of RS security guards or issuer/audience/expiration policies. Comparison:

| Metric | Source | Meaning |
| --- | --- | --- |
| `cache.stats().hitRate()` | Caffeine | Lookup hit at storage level |
| `oauth_rs_cache_lookups_total{outcome="positive_valid_hit"}` | App wrapper | Positive entry that passed the hard guard |
| `oauth_rs_introspection_http_attempts_total` | HTTP adapter | Each network AS call attempt |
| `oauth_rs_verification_unavailable_total` | Auth outcome | Unable to verify due to dependency |
| `oauth_rs_token_rejected_total{reason="expired"}` | Security policy | Expired token blocked by policy |
| `oauth_rs_revocation_staleness_seconds` | Synthetic E2E probe | AS commit → RS last accept, not cache hit |

Do not include **raw tokens, `sub`, email, raw cache keys, session IDs, or dynamic tenant IDs** in Micrometer tags. With the Prometheus exporter, counter name `oauth.rs.cache.lookups` is normally normalized, but **inspect the actual metrics at `/actuator/prometheus`** rather than assuming spelling/`_total` suffixes across versions.

**A pretty hit ratio does not grant authority to a token**; metrics only observe behavior, while the security validator decides.

## 26. PromQL: computing positive valid hit ratio with the right denominator

Suppose the application instruments counter `oauth_rs_cache_lookups_total` with a single outcome per eligible lookup, along with `resource_server` and `region` labels. Outcomes: `positive_valid_hit`, `negative_hit`, `miss`, `stale_rejected`.

**Denominator — total eligible cache lookups:**

```promql
sum by (resource_server, region) (
  rate(oauth_rs_cache_lookups_total[5m])
)
```

**Numerator — positive hits that passed the hard expiry/policy guard:**

```promql
sum by (resource_server, region) (
  rate(oauth_rs_cache_lookups_total{
    outcome="positive_valid_hit"
  }[5m])
)
```

**Ratio:**

```promql
sum by (resource_server, region) (
  rate(oauth_rs_cache_lookups_total{
    outcome="positive_valid_hit"
  }[5m])
)
/
clamp_min(
  sum by (resource_server, region) (
    rate(oauth_rs_cache_lookups_total[5m])
  ),
  1e-9
)
```

**Meaning:**

- Do not add `negative_hit` to the numerator of **positive valid hit ratio**.
- `miss` and `stale_rejected` are eligible lookups, so they belong in the denominator.
- `clamp_min` prevents division by zero for existing series; **it does not create missing series**.
- If there are no `positive_valid_hit` events in the window, the numerator series may be absent and the result becomes **NoData**, rather than returning zero automatically. In production rules, `or on (...) 0 * denominator` or a tested zero-fill mechanism is needed.
- If the numerator and denominator are measured across **different instances or different windows**, the result is meaningless.
- Counter resets on pod restart are handled by `rate` under the counter model, though missed scrapes or changing series labels still require telemetry health checks.

### L1/L2 ratios do not share a denominator

Measure separately:

```text
L1 positive hit ratio = L1 good hits / L1 eligible lookups
L2 positive hit ratio = L2 good hits / L2 eligible lookups

Combined ratio = (L1 good hits + L2 good hits)
                 / all relevant authentication lookups
```

The third formula is valid only if L1/L2 hits **do not overlap** and both cache paths cover the same request set. Do not average the two ratios.

## 27. SLI/SLO: why hit ratio should not be the sole SLO

An internal **performance objective** can be defined:

```text
Orders RS, steady-state:
  positive valid hit ratio >= 90% for user API traffic
  RS auth p99 latency <= 150 ms under baseline load
  AS introspection physical calls <= approved capacity budget

Security invariants:
  no expired token accepted
  revoked token not accepted beyond approved SLO
  wrong issuer/audience/tenant/sender binding must be denied
  AS verification unavailable must fail closed
```

However, **hit ratio should not be the sole user-facing SLO**, because:

1. 99% hits while 1% misses take 10 seconds gives users terrible p99.
2. 99% hits thanks to negative caching fake tokens leaves legitimate users slow.
3. 99% hits while the cache is stale and accepts revoked tokens past the deadline.
4. 90% hits with a very fast AS yields good API p99 and timely revocation.

**Useful SLI set:**

| SLI | How to measure | What to distinguish |
| --- | --- | --- |
| Positive valid hit ratio | App-level bounded counts | Cache hits vs. malformed/no-token |
| AS physical request rate | RS HTTP client attempts | Logical loads vs. retries |
| Authentication p99 | Histogram of all auth attempts | Hits, misses, timeouts |
| Protected API p99 | HTTP server latency | Auth time vs. DB/business time |
| Verification unavailable | Failed-to-verify outcomes | Legitimate inactive AS verdict vs. outage |
| Revocation staleness | Synthetic AS commit → last RS accept | Window/failure model/clock |
| Memory/eviction | Cache storage stats | Size vs. hot set/TTL |

**Security is a hard constraint**, not a “hit ratio SLO” whose error budget can be burned to buy latency. An attack or bug allowing a revoked token to access an API even once past the deadline must be handled at security severity.

## 28. Eviction, maximum size, and hot working set

Caffeine can evict an entry when:

- **TTL is reached**, per policy.
- Cache exceeds **maximumSize**/weight limit.
- Memory pressure or explicit invalidation.
- Credential/policy version changes leave the old namespace unaccessed.

```text
Configured cache maximumSize = 50,000 entries
Concurrent distinct active tokens = 300,000
Hot set accessed in last 2 seconds = 80,000

-> Even without revocation, many hot entries cannot fit.
-> Eviction/miss ratio may rise.
```

**Increasing `maximumSize`** can raise hits but introduces:

- Higher heap occupancy and longer GC pauses.
- Potential retention of more PII/token metadata.
- Risk of memory exhaustion under a token-cardinality attack.
- Longer warm-up and invalidation times.

**Do not size mechanically from total system users.** Measure:

```text
distinct synthetic/legitimate token references
active hot set within TTL
value size (principal authorities/metadata)
cache entry overhead
eviction count/rate and causes
GC heap pause, memory bound
throughput under skew and churn
```

Distinguish **high misses caused by a security-mandated TTL** from **high misses caused by insufficient cache RAM**; adding RAM only solves the second group.

## 29. Cost model: accounting for AS savings alongside cache CPU/RAM cost

A rough model:

\[
\text{Net saving}
\approx
\text{avoided AS cost}
-
\text{cache maintenance cost}
-
\text{observability/network/secret-ops cost}.
\]

Example:

```text
Eligible API lookups:          10,000/s
Positive valid hit ratio:         95%
AS calls without cache:       10,000/s
AS calls with simple cache:      500/s
AS calls avoided:              9,500/s
```

However:

- Local caches incur memory/GC cost on every pod.
- HMAC cache keys have CPU overhead; benchmark before applying global optimization.
- L2 Redis adds network latency and operational cost; sometimes **L1-only** is simpler and sufficient.
- AS introspection QPS may have fixed capacity costs (DB connections, TLS, rate limiting).
- A single production incident from a stale revoked token carries a security cost far exceeding routine CPU savings.

**Do not use cost alone to pick `TTL=1 hour` when the revocation budget is 5 seconds.** Enforce hard constraints first, then optimize within the feasible design space.

### When no caching can be better

A highly sensitive money-transfer endpoint requiring near-real-time grant state may **skip positive caching** or recheck authoritative state before committing. When the AS has sufficient capacity and a fast network, that choice can strike a better balance. There is no single ideal hit ratio for every operation.

## 30. Benchmark design: workloads must reflect real token behavior

Benchmarks must **capture both traffic distribution and token lifecycle**:

| Workload | Impact on hit ratio | Why test it |
| --- | --- | --- |
| Same 1 token sent 100,000 times | Near 100% after warm-up | Unrealistic performance ceiling |
| 10,000 active tokens with Zipf repetition | Depends on hot set and TTL | Closer to many API user flows |
| High token churn (refresh/rotate) | Lowers hit ratio | Mobile/BFF token managers rotate tokens |
| Many single-use tokens | Near 0% | Batch/API clients or adversarial |
| 20% repeated invalid tokens | Negative cache may inflate raw hits | Verify denominator and security metrics |
| Some tokens revoked before `exp` | Forces invalidation/recheck | Measure security staleness |
| Burst traffic after pod scale-up | Cold cache, AS load spike | Capacity headroom |
| Cache flush across multiple pods | Miss storm | Cold restart failure mode |
| AS p99 rises / timeouts occur | Hits shield some traffic while misses stall | Check degradation mode |

**Benchmarking with a single repeated token** creates an artificial 99.99% hit ratio and misses the largest source of misses: user token churn and hot/cold distributions.

### Variables to record

```text
System parameters:
  pods, CPU/memory, cache maximum size/TTL
  AS instances, DB pool, HTTP connection pool
  RS→AS network latency + timeouts
  positive/negative cache strategy
  token issuer/audience/security policy versions

Workload parameters:
  API request RPS
  number of distinct tokens
  per-token request frequency distribution
  token expiry distribution
  refresh/rotation rate
  revoke rate and event propagation
  invalid/sender-binding failure rate

Output:
  app-level positive hit ratio, miss ratio
  physical AS calls/s and retries
  auth/API latency distributions and errors
  CPU/heap/GC, DB pool utilization
  revocation staleness and expiry guard violations
```

**Separate performance tests from security conformance tests**, while keeping validators enabled during performance tests. Never disable issuer/audience/expiry/sender-binding just to benchmark higher throughput.

## 31. Unit testing the Spring cache: hit, miss, and expiry boundary

A useful test must prove that **a repeated valid Bearer token does not call the AS every time**, while a token that has reached `exp` is rejected **even if storage cache has not evicted it yet**.

### Fake clock instead of `Thread.sleep`

Java 17 example:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {
  private final AtomicReference<Instant> time;
  private final ZoneId zone;

  AdjustableClock(Instant startingAt) {
    this(new AtomicReference<>(startingAt), ZoneOffset.UTC);
  }

  private AdjustableClock(AtomicReference<Instant> time, ZoneId zone) {
    this.time = time;
    this.zone = zone;
  }

  void advance(Duration duration) {
    time.updateAndGet(now -> now.plus(duration));
  }

  @Override public ZoneId getZone() { return zone; }
  @Override public Clock withZone(ZoneId other) {
    return new AdjustableClock(time, other);
  }
  @Override public Instant instant() { return time.get(); }
}
```

### JUnit verifying that a second hit does not call the AS again

Sample unit tests using `VerifiedCachingIntrospector` from Section 22:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class VerifiedCachingIntrospectorTest {
  private static final Instant T0 =
      Instant.parse("2030-01-01T12:00:00Z");
  private static final String ISS = "https://auth.example.test";
  private static final String AUD = "https://orders.example.test";

  @Test
  void secondLookupHitsPositiveCache() {
    AdjustableClock clock = new AdjustableClock(T0);
    AtomicInteger asCalls = new AtomicInteger();
    OpaqueTokenIntrospector fakeAS = token -> {
      asCalls.incrementAndGet();
      return principal(T0.plusSeconds(60));
    };

    var cache = new VerifiedCachingIntrospector(
        fakeAS, raw -> "synthetic-HMAC-key-" + raw,
        clock, ISS, AUD);

    assertEquals("test-user", cache.introspect("T1").getName());
    assertEquals("test-user", cache.introspect("T1").getName());
    assertEquals(1, asCalls.get());
  }

  @Test
  void localExpGuardRejectsEvenIfCaffeineEntryStillExists() {
    AdjustableClock clock = new AdjustableClock(T0);
    AtomicInteger asCalls = new AtomicInteger();
    OpaqueTokenIntrospector fakeAS = token -> {
      asCalls.incrementAndGet();
      return principal(T0.plusSeconds(1));
    };
    var cache = new VerifiedCachingIntrospector(
        fakeAS, raw -> "synthetic-HMAC-key-" + raw,
        clock, ISS, AUD);

    cache.introspect("T2");
    clock.advance(Duration.ofSeconds(1));
    assertThrows(BadOpaqueTokenException.class,
        () -> cache.introspect("T2"));
    assertTrue(asCalls.get() >= 1);
  }

  @Test
  void failuresAreNotCachedAsPositive() {
    AdjustableClock clock = new AdjustableClock(T0);
    AtomicInteger asCalls = new AtomicInteger();
    OpaqueTokenIntrospector downAS = token -> {
      asCalls.incrementAndGet();
      throw new IllegalStateException("Synthetic AS unavailable");
    };
    var cache = new VerifiedCachingIntrospector(
        downAS, raw -> "synthetic-HMAC-key-" + raw,
        clock, ISS, AUD);

    assertThrows(IllegalStateException.class,
        () -> cache.introspect("T3"));
    assertThrows(IllegalStateException.class,
        () -> cache.introspect("T3"));
    assertEquals(2, asCalls.get());
  }

  private static DefaultOAuth2AuthenticatedPrincipal principal(
      Instant expiresAt) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "test-user",
        Map.of("iss", ISS, "aud", List.of(AUD), "exp", expiresAt),
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
  }
}
```

**Important:**

- The cache key lambda `"synthetic-HMAC-key-" + raw` **is for testing only**: it is **not an HMAC** and must not be used in production.
- `AdjustableClock` changes **application time**; Caffeine defaults to the **system ticker**. The unit test above still blocks the expired token via the hard `exp` guard, **without testing Caffeine's eviction timer**. To test eviction accurately, inject a controllable Caffeine `Ticker` or use a fake ticker.
- Token `exp` is fixed in the fake AS rather than regenerated as `now+60s` on every AS call, which would hide an expiry bug.
- The AS outage test uses a synthetic exception to demonstrate **not caching a positive result**, not production HTTP 503 mapping.
- `@Test` only verifies the wrapper; it does not prove that the Spring Bearer filter routes through the right bean or hits a real AS over HTTP.

## 32. Integration test: Bearer header, introspector, and AS HTTP stub

To know that the caching wrapper **is actually used by Spring**, you need to test the Servlet filter chain rather than just calling `cache.introspect("T1")` directly.

```mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc integration test
    participant F as BearerTokenAuthenticationFilter
    participant C as Caching introspector
    participant A as Stub AS RFC7662
    participant S as Protected controller/service
    T->>F: GET /api/orders/42 + Bearer T1
    F->>C: introspect(T1)
    C->>A: Cache miss: POST /introspect
    A-->>C: HTTP 200 active=true + trusted metadata
    C-->>F: Validated principal
    F->>S: Route/object permission checks
    S-->>T: 200
    T->>F: GET /api/orders/42 + Bearer T1 again
    F->>C: introspect(T1)
    Note over C: Valid positive hit
    C-->>F: Cached principal, no AS call
    F->>S: Authorization checked again
    S-->>T: 200
```

**Test recipe:**

1. Run `@SpringBootTest + @AutoConfigureMockMvc` with **filters enabled**.
2. Point a real `NimbusOpaqueTokenIntrospector` at a test-only AS URL using WireMock/MockWebServer.
3. Stub `POST /introspect` to return `active:true` with valid `iss/aud/scope/exp`.
4. Send two `GET` requests with the same `Authorization: Bearer synthetic-T1`.
5. Assert that **both protected operations** receive proper authentication/authorization.
6. Assert **one AS HTTP call** when the second request hits the valid cache; the API does not bypass the bearer filter.
7. Send a different Bearer token `T2` and assert a **separate AS lookup**.
8. Advance fake time or ticker and assert hard expiry/revalidation.
9. Have the AS return `active:false` for Trevoked; assert **401 Bearer `invalid_token`** and that the controller does not run.
10. Simulate AS timeout; assert **fail closed** and proper error mapping policy rather than treating it as expired.

```java
// HTTP-level test skeleton (not a complete compilable test class).
// SpringBootTest, MockMvc, stub AS and expected controller must be set up.
mockMvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer synthetic-T1"))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer synthetic-T1"))
    .andExpect(status().isOk());

// Verify stub AS received exactly ONE /introspect call for T1.
// Verify caching introspector app metric recorded 1 positive_valid_hit.
```

**Spring Security Test's `opaqueToken()` post-processor can bypass introspection network and cache**, so **do not use it to assert that HTTP caching works**. It is suitable specifically for authorization tests.

**If there are two `SecurityFilterChain` beans**, ensure routes match the intended chain. A fake principal or `permitAll` route can produce 200 in tests even when the Caffeine bean is completely unused.

## 33. Fault injection: AS outage, invalid tokens, and RS credential errors

Caching can protect part of traffic during an AS outage, but **must never grant access when an entry is expired or unverified**.

| AS/RS scenario | Cache state | Security expectation | Metric |
| --- | --- | --- | --- |
| AS healthy, token active | Miss | AS `active:true`, cached per TTL | `miss` then `load_success` |
| AS healthy, token inactive | Miss | Do not issue principal | `inactive_rejected` |
| AS healthy, token still valid | Valid hit | No AS call; scope/object still checked | `positive_valid_hit` |
| AS timeout | Miss | **Fail closed** | `load_failure_timeout` |
| AS timeout | Valid positive hit within TTL/budget | Snapshot may be used per policy | `positive_valid_hit`, separate AS outage alert |
| AS timeout | Expired positive entry | **Do not use stale-if-error indefinitely** | `stale_rejected` + availability error |
| AS HTTP 401 due to wrong RS caller secret | Miss | Do not treat user token as expired | `caller_rejected` |
| AS HTTP 429 | Miss | Bounded backoff/circuit/bulkhead; no fail-open | `rate_limited` |
| AS HTTP 5xx | Miss | Do not synthesize active or negative state | `server_error` |
| AS returns HTTP 200 missing `active` | Miss | Contract error, do not trust | `invalid_response` |
| AS returns `active:true` with past `exp` | Miss | Reject | `expired_rejected` |
| AS returns `active:true`, wrong `aud` | Miss | Reject | `audience_rejected` |

**Reporting a high hit ratio during an AS outage can hide requests requiring fresh verification that cannot be served.** Place **verification_unavailable rate**, **RS API 5xx/latency**, AS 429/timeouts, and cache hit ratio side by side.

**Do not automatically convert an AS timeout into `BadOpaqueTokenException("Expired")`** because that causes clients to refresh continuously, creating an AS token-endpoint storm. If HTTP 503 is desired for an authentication dependency error, it requires **typed error mapping and integration tests** rather than assuming Spring always maps the right status by default.

## 34. Multi-pod, multi-region, and consistency: hit ratio is a local number

Suppose:

```text
Region A:
  orders pod 1: 99% valid hit
  orders pod 2: 97% valid hit
  AS primary state: fresh

Region B:
  orders pod 3: 94% valid hit
  AS replica state: 4 seconds behind revoke
  positive cache TTL: 2 seconds
```

Region B can have a **good hit ratio** yet accept a token revoked at the AS primary for too long. This cannot be solved merely by raising or lowering the hit ratio target.

**Checks needed:**

- AS replica freshness/lag and strong consistency for operations requiring rapid revocation.
- AS failover to a replica that has not caught up.
- Cache key isolation by trusted issuer/resource/policy.
- An `active:true` snapshot from a stale AS replica getting cached for another TTL.
- Outbox/invalidation events that are delayed, lost, duplicated, or out of order.
- Late `active:true` introspection responses arriving after invalidation (revoke-vs-load race).
- Per-pod cold caches after auto-scaling and AS capacity during region failover.
- HTTP retries/bulkheads per AS region to avoid cascading failure.

```mermaid
sequenceDiagram
    autonumber
    participant R as RS pod B loader
    participant A as AS replica B
    participant P as Primary token store
    participant E as Invalidation events
    R->>A: Introspect T before revoke
    A-->>R: Delayed active:true old snapshot
    P->>P: Commit revoke T
    P->>E: Publish revoke event
    E-->>R: Invalidate T / set tombstone
    Note over R: Old response may arrive after invalidation
    R->>R: Avoid resurrecting stale positive cache entry
```

**Generation/fencing/tombstones** are techniques that can guard against late loaders if the AS–RS has a trustworthy version/invalidation protocol. **They are not required fields of RFC 7662.** If the system relies on TTL alone, accept the corresponding bounded staleness and measure it directly rather than claiming immediate revocation.

## 35. Sender-constrained tokens: cache metadata, do not cache proof verification

Opaque access tokens can be sender-constrained:

- **DPoP (RFC 9449)**: `cnf.jkt` binds the token to a public-key thumbprint; each request carries a DPoP proof properly signed with `htm`, `htu`, `ath`, `jti`, `iat`, and nonce if applicable.
- **mTLS-bound access token (RFC 8705)**: `cnf["x5t#S256"]` binds the token to the authenticated certificate on the Client→RS TLS connection.

A positive introspection cache can store **trusted `cnf` metadata**, but cannot by default cache “proof valid” across requests.

| Token cache | Request proof | Decision |
| --- | --- | --- |
| Valid positive hit, token not expired | Current DPoP proof valid | May proceed to scope/object authorization |
| Valid positive hit | DPoP proof missing/wrong signature/`ath` | **Deny** |
| Valid positive hit | DPoP `jti` replay | **Deny** within replay window |
| Valid positive hit | mTLS peer certificate mismatch | **Deny** |
| Token revoked, cache still positive within budget | Sender proof valid | Must honor revoke SLO and risk policy; proof does not make token active |
| Token expired or AS `active:false` | Proof/cert valid | **Deny** |

**Do not achieve a high hit ratio by skipping the DPoP/mTLS verifier on a cache hit.** Test the real proof/request path, and do not use Spring's `opaqueToken()` fake principal alone to prove sender binding.

A `cache hit` only means **no need to repeat HTTP introspection within the approved window**; DPoP signatures, nonce/replay caches, TLS peer certs, and per-request `htm/htu/ath` checks still carry their own cost. Thus **total HTTP authentication latency** can be noticeably larger than pure cache lookup latency.

## 36. Dashboards and alerts: measuring performance without missing security

A minimal dashboard should place **signals side by side**, without separating hit ratio from the AS:

| Panel | Suggested metric | How to read |
| --- | --- | --- |
| Positive valid hit % | `positive_valid_hit / eligible_lookups` | App-level cache effectiveness |
| Negative hit % | `negative_hit / eligible_lookups` | Volume of repeated invalid tokens blocked |
| Miss/s, coalesced waits/s | Count/rate | AS load demand vs. duplicate loads |
| AS physical calls/s, retries/s | HTTP adapter | Actual AS capacity |
| RS authentication p95/p99 | Histogram | Cost experienced by users |
| AS introspection p95/p99, timeouts | HTTP client | Tail latency and outages |
| Caffeine evictions, size, heap/GC | Cache/JVM | Memory pressure |
| Invalid/expired/audience rejects | Security policy counters | Avoid confusing token errors with cache |
| Revocation commit → last accept | Synthetic probe | **Security staleness SLO** |
| AS replica lag / event consumer lag | AS/events | Risk of stale positives |
| Missing scrapes/metric series | Telemetry health | Avoid treating “NoData as healthy” |

### An alert for a hit-ratio drop (custom-designed metric names)

Example warning when positive hit ratio falls below 80% **and there are at least 1,000 eligible lookups in 10 minutes**:

```promql
(
  sum by (resource_server, region) (
    rate(oauth_rs_cache_lookups_total{
      outcome="positive_valid_hit"
    }[10m])
  )
  /
  clamp_min(
    sum by (resource_server, region) (
      rate(oauth_rs_cache_lookups_total[10m])
    ),
    1e-9
  )
) < 0.80
and on (resource_server, region)
(
  sum by (resource_server, region) (
    increase(oauth_rs_cache_lookups_total[10m])
  ) >= 1000
)
```

**Do not page directly on every `H<80\%`.** It could be a legitimate cold start, a wave of token churn, or a route with a less cacheable usage pattern. Correlate with **AS QPS, AS errors, and RS p99** to determine user impact.

**Security:** Alerts for **revoked-token accepted**, `exp` bypass, or wrong audience accepted can be critical severity even when hit ratio and latency look great.

**PromQL note:** the `positive_valid_hit` numerator may not exist in a window, producing an empty result; zero-fill/test missing-series rules separately. The `for` duration, traffic threshold, and page routing must be calibrated from historical real workloads.

### Cache thrash alert

A thrashing cache may show:

```text
positive hit falls 95% -> 42%
evictions jump 10x
AS QPS jumps 9x
JVM heap not exhausted, but hot set > maximumSize
```

This is a **working set/cache capacity** issue. If misses rise without evictions rising, the cause may be **a security-compliant TTL or client token churn**—do not blindly increase `maximumSize`.

## 37. Case study: 99% hit ratio, yet revoked tokens are still used

### 37.1. Architecture and security contract

A synthetic SaaS system:

```text
AS primary:          Region A (authoritative token state)
AS read replica:     Region B (eventually consistent)
RS:                  8 orders-api pods in two regions
L1 positive TTL:     max 3 seconds
L2 cache:            none
AS revocation SLO:   max 5 seconds commit -> final new auth acceptance
OAuth token type:    opaque bearer reference
RS admission:        Spring Security opaque introspection
```

Dashboard:

```text
global L1 positive hit: 99.1%
AS physical introspection QPS: 180/s
RS authentication p95: 2 ms
AS replica Region B lag: 7.0 s
revocation synthetic canary last-accept: 9.2 s
```

**All performance indicators look good except the revocation SLO**. A token T1 is revoked at the AS primary at `t0`, yet AS Region B still returns `active:true` from the stale replica. RS Region B takes that snapshot and caches it for another 3 seconds. A request after `t0+5s` can still be accepted.

### 37.2. Why does increasing the hit ratio make things worse?

A wrong proposal during the incident:

```text
Current: 3 seconds positive TTL, 99.1% hit
Proposal: increase TTL to 60 seconds to reduce AS QPS
```

This can reduce misses and QPS, but **extends the stale positive cache window** far beyond the revocation requirement. If `expireAfterAccess` is used, continuous requests can even renew the entry indefinitely based on activity.

**Never resolve a security incident by increasing the hit ratio.**

### 37.3. Detection and remediation procedure

1. Use **synthetic T1 with valid audience/scope/owner** and verify the RS accepts it before revocation.
2. Revoke T1 at the AS primary and record the **authoritative commit timestamp**.
3. Probe each RS pod/region directly, not just through a load balancer.
4. Check whether AS Region B introspection from an authorized caller returns stale `active:true`.
5. Measure AS replica lag and remaining RS cache TTL on every probe.
6. Check whether an old in-flight introspection response arrives **after invalidation**.
7. If a 5s SLO is required, fix **consistency/read path/fencing/invalidation/TTL** per the security design, not merely reducing AS requests.
8. Add a regression test for **AS commit → last RS accept** across multi-region.
9. Continue verifying RS p99, AS capacity, and that unrelated token U is not wrongly blocked.
10. Do not log raw tokens into traces/case tickets; use fixture IDs and request correlation IDs.

### 37.4. Results to report

```text
Before:
  positive hit       99.1%
  AS calls           180/s
  observed revoke lag 9.2s (SLO 5s FAIL)

After (illustrative):
  positive hit       96.5%
  AS calls           620/s
  observed revoke lag 2.8s (SLO 5s PASS)
  RS p99 within approved latency SLO
```

**Hit ratio decreased**, yet the system is **safer** and the AS remains within designed capacity. This can be the right optimization outcome if user-facing latency, cost, and security SLOs are all met.

**Case study conclusion:** Performance reports for an opaque introspection cache must always include **AS QPS/latency, security staleness, and explicit assumptions**, not just `cache hit percentage`.

## 38. Matrix of 72 test scenarios for cache hit ratio and token safety

The matrix below combines **performance measurement**, **correctness**, **security policy**, and **fault tolerance**. Scenarios can be divided into unit, Spring integration, AS HTTP contract, load/chaos, and multi-region tests. Not every scenario applies to a single-AS/RS system.

| ID | Scenario | Expectation / what to measure |
| --- | --- | --- |
| H01 | Active token first time | Cache miss, one AS load leader |
| H02 | Active token repeated within TTL | Positive valid hit, no extra AS call |
| H03 | Two different tokens with same subject | Separate cache keys, no scope/expiry confusion |
| H04 | Two tokens with same Client, different audience | Do not mix RS resource metadata |
| H05 | Raw token with different casing | Do not normalize to the same token |
| H06 | No Bearer header | Do not increment eligible cache lookups |
| H07 | Malformed Bearer | Resolver rejects before introspector per policy |
| H08 | Protected API vs. public ping | Properly scoped denominator |
| H09 | L1 positive hit | Generates no L2/AS call |
| H10 | L1 miss, L2 hit | L2 hit measured over L1-miss denominator |
| H11 | L1 miss, L2 miss | Exactly one leader AS call per topology |
| H12 | Global hit across pods | Weighted hits/lookups, do not average percentages |
| H13 | Negative cache hit | Not added to positive valid hits |
| H14 | Stale storage hit rejected by `exp` guard | Not counted as a valid hit |
| H15 | Cached entry deleted by revoke event | Invalidation and subsequent miss |
| H16 | Cache entry TTL 2s, token valid for 60s | New miss when TTL expires |
| H17 | Cache TTL 30s, `exp` in 3s | Not accepted after `exp` |
| H18 | `now==exp` | Token expired under zero-leeway policy |
| H19 | AS returns `exp` as Unix seconds | Parse accurately, do not confuse with milliseconds |
| H20 | AS returns unsupported `exp` type | Fail closed per AS–RS contract |
| H21 | AS omits `exp` when contract requires it | Do not create positive cache entry |
| H22 | AS omits `aud`/`iss` when contract requires them | Do not accept principal |
| H23 | AS `active:false` HTTP 200 | Invalid token, do not cache active |
| H24 | AS `active:true` with valid claims | Can authenticate and then authorize |
| H25 | AS `active:true` with wrong audience | Reject, do not cache positive |
| H26 | AS `active:true` with wrong issuer | Reject, do not trust wrong AS |
| H27 | Token active but missing `orders.read` | Route 403, do not count as cache miss |
| H28 | Token active with right scope but wrong owner | Object-level deny, do not cache wrong decision |
| H29 | Tenant mismatch with active token | Deny tenant policy, still measure hit at right layer |
| H30 | Token state revoked before `exp` | Not accepted beyond revocation budget |
| H31 | AS replica lag after revocation | End-to-end security SLO test |
| H32 | Duplicate cache event | Idempotent, does not resurrect positive entry |
| H33 | Out-of-order cache event | Version/tombstone does not regress |
| H34 | In-flight active response arrives after revoke invalidation | No stale reinsertion violating contract |
| H35 | Newly scaled-up RS pod | Cold-cache miss spike, AS capacity not overloaded |
| H36 | Cluster-wide cache flush | Bounded miss storm, AS maintains throughput policy |
| H37 | Maximum size smaller than hot set | Explainable eviction/ratio drop |
| H38 | Very large max size increase | Check heap/GC, no OOM |
| H39 | Hot token Zipf distribution | H and p99 reflect realistic workload |
| H40 | One-time-use tokens | Do not assume high hit expectations |
| H41 | Refresh token rotation increasing churn | Hit may drop, AS QPS rises |
| H42 | 1,000 repeated invalid tokens | Negative hits separated from positive KPIs |
| H43 | AS HTTP 429 | Miss load failure, bounded retries |
| H44 | AS HTTP 5xx | Fail closed, do not cache fake active/inactive |
| H45 | AS HTTP 401 due to RS caller secret | Do not treat user token as expired |
| H46 | AS TLS handshake/certificate error | No HTTP fallback, fail closed |
| H47 | AS read timeout | No new principal, classify unavailable |
| H48 | AS sends slow-drip response | Total deadline test, do not wait indefinitely |
| H49 | Cache expired + AS outage | No `stale-if-error` outside security contract |
| H50 | Cache valid positive + AS outage | Usable within TTL/budget if policy allows |
| H51 | AS 200 malformed JSON | Contract error, not active |
| H52 | AS 200 missing `active` | Contract error, do not assume true |
| H53 | AS 200 `"active":"true"` string | Reject wrong boolean type |
| H54 | 100 concurrent misses for same token | Coalescing, one leader AS load/pod |
| H55 | 100 concurrent misses for 100 tokens | Bounded concurrency/bulkhead, no global lock |
| H56 | AS timeout while 199 waiters wait | All fail closed per deadlines |
| H57 | Excessive retries per miss | Detect AS physical QPS amplification |
| H58 | Cache hit service p99 < miss p99 | Histograms measured separately for hit/miss |
| H59 | 99% hit and 2s AS miss latency | User-visible p99 must not look falsely good |
| H60 | Histogram omits timeout samples | Error-rate chart catches blind spot |
| H61 | Caffeine `hitRate()` differs from app positive hit ratio | Display/explain both |
| H62 | Traffic floor below threshold | Do not page on noisy ratio-only alert |
| H63 | No positive hit series in Prometheus | NoData/zero-fill test |
| H64 | Prometheus pod restart counter reset | `rate`/aggregation stays sensible |
| H65 | L1 70%, conditional L2 80% | Combined savings ≈94% under assumptions |
| H66 | Raw token/HMAC key appears in logs | Privacy/security test FAIL |
| H67 | Cache key by raw `sub` | Test detects token-confusion |
| H68 | HMAC key rotation | New namespace does not reuse old cached principal under wrong policy |
| H69 | DPoP token positively cached but proof invalid | Deny per request, no bypass |
| H70 | mTLS-bound token cached but cert wrong | Deny per request |
| H71 | AS token revoked, unrelated token U active | U remains usable, rules out false-positive outage |
| H72 | Cache hit high yet revoked T accepted past deadline | **Critical security FAIL** regardless of KPI |

### Test layering

- **Unit:** H01–H04, H13–H25, H54, H61, H65. Test `Clock`/fake ticker, key function, status counters, expiry boundary.
- **Spring HTTP filter integration:** H05–H08, H26–H29, H43–H53, H69–H70. Use real Bearer headers, fake/HTTP AS stub, assert `WWW-Authenticate`.
- **Load/benchmark:** H09–H12, H35–H42, H54–H60, H62–H64. Measure AS physical calls and p99 alongside hit ratio.
- **Security/distributed:** H30–H34, H49–H50, H66–H72. Test authoritative AS revocation state, multi-pod/region, event races, fail closed.

**Layering is indicative, not exclusive:** a scenario may require two layers. For instance, H30 is not proved merely by faking `BadOpaqueTokenException`; it requires AS revocation integration and the RS protected API receiving T after commit.

### Minimum release gate

For a Resource Server with only an **L1 local positive cache** and no event bus/mTLS:

```text
Correctness: H01-H08, H13-H30
Availability: H35-H36, H43-H53, H54-H60
Metrics: H61-H64, H66-H68
Security: H30-H31, H49-H50, H67, H71-H72
Not applicable: L2, event bus, DPoP/mTLS unless deployed
```

In the report, clearly record **which tests were simulated and which had a real AS**, Spring/Caffeine versions, and topology scope. Never state “revoke guarantee verified globally” from one request against a single pod.

## 39. Production checklist, runbooks, and 40 anti-patterns on cache hit ratio

### 39.1. Checklist before enabling introspection caching

| Question | PASS evidence |
| --- | --- |
| Is the scope of eligible cache lookups clear? | Data contract, mutually exclusive counters |
| Are positive/negative/stale hits separated? | App-level metric tests |
| Are AS physical attempts separated from logical verifications? | HTTP client instrumentation + load tests |
| Are L1/L2 denominators and global ratio correct? | Weighted aggregation tests |
| Does RFC 7662 `active:false` produce no principal? | HTTP AS contract tests |
| Is missing/malformed `active` rejected? | AS stub negative tests |
| Are issuer/audience/expiry checks enforced on cache misses? | Trusted AS metadata policy tests |
| Does the hard `exp` guard run on **every positive hit**? | `Clock.fixed` boundary tests |
| Does positive TTL stay within the revoke staleness budget? | Security policy review |
| Do AS replicas/regions have appropriate freshness bounds? | Multi-region revoke probe |
| Does the cache key avoid `sub`/`client_id`? | Token-confusion test |
| Do HMAC key/namespace come from trusted config? | Secret manager/IAM/config review |
| Do raw tokens stay out of storage keys/logs? | Synthetic dump/log scan |
| Does a cached principal not bypass scope/tenant/object checks? | Per-request route/business tests |
| Are DPoP/mTLS per-request proofs still verified? | Sender-bound negative tests if used |
| Is Caffeine TTL expire-after-write or a hard cap? | Repeated hits do not extend deadline |
| Is single-flight concurrency tested? | Deterministic parallel test |
| Are AS total HTTP timeouts/retries bounded? | Slow-drip/pool fault injection tests |
| Are AS 401 caller, timeouts, and 5xx not cached as `active:false`? | Dependency error classification tests |
| Does expired cache + AS outage fail closed? | Integration test + no side effects |
| If negative caching is used, are TTL/consistency reviewed? | Newly issued token visibility tests |
| Do L1 eviction/maximum size have a load baseline? | Hot set/heap/GC benchmark |
| Do cold starts/full flushes have AS capacity headroom? | Rolling deploy/chaos test |
| Are RS p95/p99 good under realistic miss distributions? | Load test histograms |
| Are AS p99 and failures co-located on dashboards? | RS/AS telemetry correlation |
| Does ratio PromQL avoid averaging per-pod %? | Prometheus rule unit tests |
| Are low traffic/NoData handled? | Missing-series alert tests |
| Are cache invalidation races tested if events exist? | Barrier + stale-loader test |
| Is revoke commit → last RS accept measured end-to-end? | Synthetic E2E test |
| Do latency/availability/security SLOs all have owners? | Security + SRE signoff |
| Is rollback/disabling cache still safe? | Bypass prevention and AS capacity plan |

**Do not sign off on caching merely because `cache.stats().hitRate() > 95%`.** Evidence must include **token-state correctness**, issuer/audience/scope, and revocation controls.

### 39.2. Runbook: hit ratio drops and AS QPS rises

**Step 1 — verify scope:**

1. Use the **same window and same scope** for positive valid hits, eligible lookups, and AS physical calls.
2. Check whether metric taxonomy changed outcome/label names after deployment.
3. Compare H **per-pod and per-region**, not just global weighted H.
4. Check RS authentication p99 and AS 5xx/timeouts to assess user impact.
5. Classify the increase in misses: **cold start**, **token churn**, **maximumSize/eviction**, **TTL/exp**, **cache key/policy version**, **AS error**.

**Step 2 — inspect load spikes:**

6. Check autoscaling/rolling deploys, count of new pods, and cache warm state.
7. Check `maximumSize`, evictions, heap/GC, and hot token set cardinality.
8. Check `single-flight`/coalescing; distinguish leader loads from waits.
9. Check retries/backoff, AS HTTP connection pool, and request deadlines.
10. Check for token rotation, mass revocation, or client refresh storms.

**Step 3 — remediate safely:**

11. Do not raise TTL beyond `exp`/revoke budget just to push hit numbers up.
12. If cold-start overloads the AS, slow down rollouts, throttle/bulkhead, and protect the AS with capacity headroom.
13. If the cache is smaller than the hot set, measure memory/GC before increasing `maximumSize`; do not cause JVM OOM.
14. If most traffic uses one-time tokens, accept low H and optimize AS capacity/latency.
15. During an AS outage, fail closed on misses; do not use stale positives indefinitely.

**Step 4 — verify:**

16. H returns to a level explainable by the workload, without needing a fixed target number.
17. AS calls/s/retries drop and p95/p99/API error rates meet SLO.
18. Synthetic expired/revoked tokens are blocked within the hard deadline/revocation SLO.
19. Active token U with valid issuer/aud/scope still succeeds; avoid a fake PASS during an AS outage.
20. Record root cause, load test scenario, regressions, owner, and rollout guardrails.

### 39.3. Runbook: high hit ratio, yet revocation test FAILS

**Security incident priority**:

1. Confirm the AS authoritative state revoked T, its commit timestamp, and grant scope.
2. Check new requests after commit and last acceptance on each RS pod/region.
3. Check `expireAfterAccess`, TTL, `exp` guard, AS replica lag, and event consumer lag.
4. Check for stale loaders after invalidation and cache generation/tombstones if supported by the architecture.
5. If necessary, lower TTL or disable positive caching per a reviewed plan while ensuring AS capacity; do not fail open.
6. Fix read consistency/invalidation rather than just tuning hit KPIs.
7. Re-test AS state, protected API 401, zero side effects, and unrelated valid token U.
8. Never paste raw Bearer tokens/RS secrets into incident tickets/alerts.

### 39.4. Common anti-patterns

1. **“Closer to 100% hit means safer.”** Wrong: security is not measured by hits.
2. **“High hit ratio means the AS doesn't need HA.”** Wrong: cold misses/retries/outages still occur.
3. **“A Caffeine hit is always a usable principal.”** Wrong: the token may have expired or policy may have changed.
4. **“Negative cache hits count as valid-user cache hits.”** Wrong denominator/numerator.
5. **“Repeated fake tokens boosting hit KPIs prove health.”** No.
6. **“No need to separate logical verifications from AS retries.”** Distorts capacity planning.
7. **“Averaging per-pod hit % yields global hit %.”** Wrong when workloads differ.
8. **“L1 70%, L2 80% means combined is 75%.”** Wrong conditional denominator.
9. **“Overall p99 equals the average of hit p99 and miss p99.”** Statistically wrong.
10. **“A latency histogram excluding timeouts is enough.”** Fails to show the failure tail.
11. **“TTL can exceed `exp` because the token was once `active:true`.”** No.
12. **“`expireAfterAccess` is harmless when tokens are requested continuously.”** Can prolong stale state.
13. **“Fix clock skew by adding an hour to TTL.”** Widens the risk window.
14. **“Revoke 200 means every RS cache has invalidated.”** No propagation guarantee.
15. **“AS replica is stale, but a 2s cache TTL guarantees revocation under 2s.”** No.
16. **“Deleting the entry is enough even if an in-flight loader is about to write it back.”** Needs race review.
17. **“Token `sub` is unique, so cache by user.”** Multiple tokens can exist with different policies.
18. **“Scope `orders.read` grants access to every order.”** Object/tenant policy is separate.
19. **“Tenant context from a client's Host header is trustworthy.”** No.
20. **“An HMAC cache key verifies the token is still active.”** HMAC only identifies the lookup.
21. **“Log raw tokens to count distinct active sessions.”** Leaks Bearer credentials.
22. **“Changing a static HMAC secret in code is enough for rotation.”** Requires secret lifecycle/namespacing.
23. **“AS timeouts can be cached as `active:false`.”** Wrong state classification.
24. **“On AS timeout, return cached principals past TTL indefinitely.”** Fail-open.
25. **“AS HTTP 401 means the user token expired.”** The RS caller secret may be wrong.
26. **“AS `active:false` is an outage.”** Could be valid revocation/unknown token.
27. **“Missing Bearer filter doesn't matter if controller tests still return 200.”** Bypass risk.
28. **“`opaqueToken()` mock proves AS cache hits.”** Can skip introspection completely.
29. **“A single global single-flight lock for all tokens is optimal.”** Can become a bottleneck/DoS.
30. **“Single-flight turns every waiter into a cache hit.”** Requires a separate coalesced metric.
31. **“L2 Redis is always faster than no cache.”** Has network/operational cost.
32. **“CORS allowed origin is an authorization policy.”** No.
33. **“A valid DPoP proof can skip introspection/revocation.”** No.
34. **“A valid mTLS certificate allows an expired token.”** No.
35. **“No need to test TLS/network/AS timeouts because cache hit is high.”** Misses/outages still happen.
36. **“If cache is expired and AS is down, let some traffic through.”** Never outside approved budget.
37. **“No Prometheus positive-hit series means hit=100%.”** NoData is not healthy.
38. **“Increasing max size fixes misses caused by a 2s exp TTL.”** Does not change the security bound.
39. **“Benchmarking one token repeated 100,000 times reflects production.”** Lacks churn/hot-set realism.
40. **“Cache hit ratio is a higher goal than revocation SLO.”** Wrong security priority.

## 40. Self-check questions, design exercise, and key takeaways

### 40.1. Self-check questions

1. Which numerator/denominator should define **cache hit ratio** for an opaque introspection cache?
2. Why does raw Caffeine hit rate not guarantee a cached principal is still usable?
3. What are `positive_valid_hit`, `negative_hit`, `stale_rejected`, and `miss`?
4. Why can negative caching raise the global hit ratio while valid-user performance stays unchanged?
5. Which HTTP requests should be excluded from the eligible cache lookup denominator?
6. How many logical verifications and physical AS calls can one protected API request generate?
7. Why do retries increase AS physical QPS even when the cache hit ratio does not drop?
8. What is single-flight, and why are coalesced waiters not necessarily positive cache hits?
9. L1 hit 70% over all lookups, L2 hit 80% over L1 misses: what is the combined hit ratio?
10. Why should cache hit percentages across RS pods not be averaged when traffic differs?
11. With 20,000 eligible requests/s and 95% hit, what is the estimated AS QPS without retries/coalescing?
12. How is mean authentication latency approximated from hit/miss latencies?
13. Why does overall p99 not equal a weighted average of hit p99 and miss p99?
14. Why can a 99% hit ratio still lead to bad AS tail latency on the remaining requests?
15. Is `exp` in RFC 7662 required in every success response? When might an RS require it?
16. If a token has 2 seconds left until `exp` while the cache max TTL is 30 seconds, until when may the RS use it?
17. Why is `expireAfterAccess` dangerous for a token verification cache?
18. How does clock skew where the RS is slow/fast affect expiry enforcement?
19. From which timestamp to which timestamp should a revocation staleness SLO be measured?
20. How can a 7s AS replica lag plus a 3s TTL violate a 5s revocation budget?
21. Why does RFC 7009 HTTP 200 from the revocation endpoint not prove all RS caches invalidated?
22. How does using `sub` or `client_id` as a cache key cause token confusion?
23. What does an HMAC key over token and trusted namespace help with, and what does it **not** help with?
24. Why must untrusted `Host`/`X-Tenant` headers not be used as a trusted cache namespace?
25. Why can an access token be `active:true` at the AS yet rejected by the RS for wrong `aud`?
26. Should AS HTTP 5xx/401 caller/timeouts be cached as `active:false`?
27. Can a still-valid positive cache entry be used when the AS is down? Under what conditions?
28. How must an expired positive cache + AS outage be decided?
29. Can negative caching cause a newly issued token to be rejected longer?
30. How can AS request coalescing work inside one pod yet fail cross-pod?
31. By what mechanism do rolling deploys create cold-cache miss storms?
32. Why does increasing `maximumSize` not improve misses caused by short TTL/expiry?
33. Which heap/GC metrics should be inspected when increasing Caffeine cache size?
34. What are the limitations of a benchmark repeating a single token continuously?
35. Why should workloads generate token churn, Zipf popularity, and revoke events?
36. Does Spring Security Test's `opaqueToken()` post-processor verify HTTP introspection caching?
37. Why must tests assert real Bearer headers, AS stub call counts, and controller side effects?
38. May a cached DPoP token skip checking DPoP `jti`/`ath` or mTLS cert on a cache hit?
39. Does PromQL with no positive-hit series mean hit ratio is 0, 100, or insufficient data?
40. In the case study, why was lowering hit ratio from 99.1% to 96.5% the right engineering decision?

### 40.2. Exercise: design and verify caching for orders-api

Hypothetical system:

```text
Authorization Server:
  https://auth.test.example
  OAuth 2.0 opaque access tokens, RFC 7662 /introspect
  RFC 7009 /revoke
  token lifetime 600 seconds

Resource Servers:
  orders-api, 5 pods/region, 2 regions
  Spring Boot 3.x / Spring Security 6.x Servlet
  issuer: https://auth.test.example
  audience: https://orders.test.example
  scope: orders.read / orders.write
  object + tenant authorization per request

Positive cache candidate:
  L1: Caffeine
  max TTL: 2 seconds
  maximumSize: 50,000 entries/pod
  cache key: HMAC(token, trusted AS+resource+policy context)
  no negative caching initially

Security contract:
  expired token never accepted past exp
  revoked-token staleness SLO <= 5 seconds
  fail closed on invalid/no trusted verification

Test load:
  20,000 protected requests/s
  50,000–300,000 distinct tokens in rolling hot set
  1% token invalid attempts
  refresh rotation and revoke events
  AS p99 from 80 to 600 ms under stress
```

**12 required deliverables:**

1. **Flow diagram** Client → Bearer filter → L1 → AS introspection → scope/object decision; mark cache hits, misses, and load failures.
2. **Metric contract** defining eligible lookup, positive valid hit, negative hit, stale reject, logical verification, physical AS attempts, and low-cardinality counters.
3. **Arithmetic calculations** for estimated AS QPS at H=0%, 80%, 95%, 99% and a scenario with 1.5 retry attempts/miss leader.
4. **L1/L2 analysis** (if L2 is proposed) with conditional denominators and weighted global ratio across pods/regions.
5. **Cache threat model** covering raw token leakage, cache key token-confusion, revoke staleness, wrong audience/tenant, and DPoP/mTLS bypass.
6. **Java/Caffeine wrapper** demonstrating `expireAfterWrite`/hard TTL, `exp` guard, positive-only caching, single-flight, and fail-closed AS errors.
7. **HMAC key design** with secret manager, trusted context/version, and rotation/invalidation plan; no token logging.
8. **Unit tests** with `Clock`/ticker: first miss, second valid hit, `now==exp` boundary, missing claims, wrong `aud`, AS timeout.
9. **Spring MockMvc + HTTP AS stub tests** using real Bearer headers; confirm the caching wrapper is used by the filter chain and AS HTTP call counts are exact.
10. **Load test** with Zipf token popularity, refresh-token churn, invalid traffic, AS latency injection, cold-start pods, and heap/GC metrics.
11. **Distributed revocation test** from AS commit to last acceptance across all pods/regions, including replica lag and stale loader responses.
12. **Dashboard/runbook** including positive valid hit %, AS QPS/retries, auth/API p99, cache eviction/heap, verification unavailable, and revocation lag; specify an owner for each alert.

### 40.3. Evaluation criteria

A design passes if:

- It accurately measures **positive valid hits**, without mixing negative hits/stale storage hits to inflate KPIs.
- It correctly computes the **system-wide denominator**, distinguishing AS physical calls from cache misses and coalesced waiters.
- It explains **p99** via distributions rather than using only hit ratio or mean latency.
- Cache keys do not cause confusion across tokens/issuers/resources/tenants and do not expose Bearer tokens in telemetry.
- **Every positive hit** remains within `exp` and hard TTL; not extended automatically by `expireAfterAccess`.
- Revocation propagation is tested end-to-end against AS authoritative commits and SLOs, not just `/revoke` 200.
- AS timeouts, 5xx, caller auth failures, and `active:false` are classified distinctly, and none **grant unverified access**.
- The Spring filter chain actually uses the introspector wrapper, and object/tenant/sender proofs still run on cache hits.
- Cold-cache, token churn, high distinct-token cardinality, and failovers are benchmarked with representative loads.
- Dashboards juxtapose **hit %, QPS, p99, error rates, AS saturation, revocation staleness, and security test outcomes**.
- Every performance optimization is bounded by **security invariants**, with no fail-open paths.

**Key takeaway:** **Cache hit ratio** in an **OAuth 2.0 opaque access token** system measures how often the RS reuses **verified introspection results** over the right denominator; it **does not prove a token is still active, unexpired, or authorized to access a resource**. Distinguish **positive valid hits, negative hits, stale entries, cache misses, coalesced waiters, and AS physical retries**; calculate the global ratio via **total hits / total lookups**, and L1/L2 via conditional denominators. Caching can sharply reduce **AS QPS and mean latency**, yet **p99, cold-cache storms, and thundering herds** must be measured separately. **Hard TTL must never exceed `exp` or the revocation budget**, cache keys must isolate token/issuer/audience/trust context, and every hit must still pass **scope, tenant, object, and sender-binding** checks. **Never turn AS timeouts/5xx into an active token or extend stale positives indefinitely.** A good cache design is one that improves performance **while still rejecting expired/revoked tokens accurately and preserving the Resource Server's safe verification guarantees**.
