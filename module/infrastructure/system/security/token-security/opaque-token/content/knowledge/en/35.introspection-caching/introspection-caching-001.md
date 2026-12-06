# Why Caching Is Needed

## 1. The core problem: verifying an opaque token may require a network call

In OAuth 2.0, an **opaque access token** is a string that a Resource Server (RS) does not need—and usually cannot—decode on its own to know whether the token is still valid, has been revoked, which API it is intended for, or which scopes were granted. To verify it, the RS typically calls the **Authorization Server (AS)** via the **token introspection** endpoint under **RFC 7662**.

A typical request:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
~~~

Behind the scenes, the RS sends a request to the AS using the RS's own identity:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <authenticated-rs-client-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

The AS may return:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

If **every request** repeats this query, the performance and availability of the Orders API begin to depend tightly on the RS → AS round-trip. A web page can load dozens of API calls within a few seconds; many calls carry **the same access token**. Querying the AS repeatedly for the same token within a very short time window usually creates redundant overhead.

An **introspection cache** stores an **accepted, time-bounded verification result** so that the RS can reuse it within policy limits instead of sending every request to the AS. The goal is not to make the token valid for longer, but to reduce **repeated** verification work within an agreed safety boundary.

This is the **Why Caching Is Needed** lesson in the **Introspection caching** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module: learn how opaque tokens differ from JWTs, how the RS introspects, scope/audience/expiration/revocation, caching, and fault tolerance to design secure token authentication.

### 1.1. Learning objectives

After this lesson, learners can:

1. Explain why **per-request introspection** creates network cost, AS load, and tail latency.
2. Estimate the number of introspection calls reduced by the cache hit ratio **without confusing** it with the request success rate.
3. Distinguish **caching verification decisions** from HTTP/business data caching and JWT/JWKS caching.
4. Describe the **trade-off between performance ↔ token state freshness ↔ the risk of a revoked token still being accepted**.
5. Design a positive TTL that does not exceed `exp`, a cache key with issuer/RS caller/audience context, and cautious negative caching.
6. Explain cache stampede, single-flight, local versus shared cache, outages, and fail-closed behavior.
7. Evaluate when **caching must not be used**, when TTL must be reduced, or when near-real-time invalidation is required.
8. Read a Spring `OpaqueTokenIntrospector` caching decorator example, a test matrix, and a production checklist.

## 2. Without cache and with cache: two processing flows

### 2.1. Without cache

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/1 + Bearer T1
    RS->>AS: POST /introspect token=T1
    AS-->>RS: active=true + metadata
    RS-->>C: Response sau scope/ACL
    C->>RS: GET /orders/2 + Bearer T1
    RS->>AS: POST /introspect token=T1
    AS-->>RS: active=true + metadata
    RS-->>C: Response sau scope/ACL
    C->>RS: GET /orders/3 + Bearer T1
    RS->>AS: POST /introspect token=T1
    AS-->>RS: active=true + metadata
    RS-->>C: Response sau scope/ACL
~~~

With three requests carrying the same token, there can be **three introspection network calls**, even though permissions and state have not changed at all. When 10,000 clients behave similarly, the AS must handle a very large volume of lookups.

### 2.2. Caching the verified result

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant K as Bounded Introspection Cache
    participant AS as Authorization Server
    C->>RS: GET /orders/1 + Bearer T1
    RS->>K: Lookup fingerprint(T1), trusted context
    K-->>RS: MISS
    RS->>AS: Authenticated introspection T1
    AS-->>RS: active=true + verified metadata
    RS->>K: Store positive decision with hard TTL
    RS-->>C: Response sau scope/ACL
    C->>RS: GET /orders/2 + Bearer T1
    RS->>K: Same key, before hard expiry
    K-->>RS: HIT (validated principal)
    RS-->>C: Response sau scope/ACL
    C->>RS: GET /orders/3 + Bearer T1
    RS->>K: Same key, before hard expiry
    K-->>RS: HIT
    RS-->>C: Response sau scope/ACL
~~~

After **one miss**, subsequent **hits** can avoid the AS round-trip. However, the RS must still check request/record permissions, sender binding conditions when required, and policy constraints that must not be arbitrarily cached.

### 2.3. Which steps does caching save, and which does it not?

| Step | Can it be avoided by introspection cache? | Why |
| --- | --- | --- |
| Extracting token from `Authorization` | No | Each request needs credential parsing |
| Calling HTTPS to the AS for the same token | **Yes on cache HIT** | A valid decision already exists within the expiry window |
| Looking up token state/metadata at the AS | **Yes on cache HIT** | Reduces AS load |
| Checking hard TTL, issuer/audience/context | **Must not be skipped** | Avoids expired data or wrong RS |
| Verifying DPoP proof or mTLS client cert per request | **No** | Proof/certificate binding is tied to each individual request |
| Checking `SCOPE_orders.read` | Still required | Different endpoints require different permissions |
| Checking which tenant/user an order belongs to | Still required | Data/ACL varies per resource |
| Writing valid audit logs and clearing SecurityContext | Still required | Not eliminated by caching |

**Do not cache “allow=true for every request from user-42”.** An active token may have read scope but not write scope; having permission to read order 1 does not mean having permission to read order 2.

## 3. First benefit: reducing HTTP calls to the AS

If the cache hit ratio is `H` and the request rate arriving at the RS is `R` requests/second, the expected number of introspection calls in a simple model is approximately:

\[
Q_{\mathrm{AS}} \approx R \times (1-H)
\]

This is an **idealized model**: it ignores expiry bursts, retries, multi-region cache isolation, prefetching, negative traffic, and requests that do not require authentication.

### 3.1. Example: 5,000 requests/second

| Hit ratio H | AS introspection calls/second (estimated) | Reduction compared to no cache |
| ---: | ---: | ---: |
| 0% | 5,000 | 0% |
| 25% | 3,750 | 25% |
| 50% | 2,500 | 50% |
| 80% | 1,000 | 80% |
| 90% | 500 | 90% |
| 95% | 250 | 95% |
| 99% | 50 | 99% |

If each introspection call requires the AS to look up token state and return metadata, reducing from 5,000 down to 500 calls/second can be very significant for an AS using a database, cryptographic checks, network hops, or a policy service.

**Do not infer** that the entire system's throughput increases by exactly 10x: the API also spends time on controllers, databases, ACLs, serialization, TLS, logging, and other dependencies. This is the **reduction in AS introspection calls**, not a full-API speed benchmark.

### 3.2. Why is request count not the same as unique token count?

An example:

~~~text
1000 active users, mỗi user có 1 token.
Mỗi user gọi 6 API requests trong 10 giây.

No cache:
    khoảng 6000 calls introspection.

Cache TTL 10 giây, requests phân bổ thuận lợi và cache đủ lớn:
    khoảng 1000 calls introspection.
~~~

Caching is primarily useful when **a single token is used repeatedly within the TTL window**. For a system where each token is used exactly once (one-shot token), the hit ratio can be low even if the cache is very large.

### 3.3. Hit ratio must be measured against real traffic

You cannot take the number of active tokens and assume you can calculate the cache hit ratio. Factors that affect it:

- Whether tokens are reused many times or used once.
- Whether the TTL is short or long.
- How many pods/regions requests are distributed across.
- Whether the load balancer uses sticky routing or random routing.
- Whether the cache is local or shared.
- Whether token rotation/refresh creates many new tokens.
- The proportion of invalid/random tokens sent by attackers.
- Cache eviction due to limited memory.

A cache achieving 99% hit in a single-token benchmark does not prove 99% hit under multi-user/multi-tenant traffic and token churn.

## 4. Second benefit: reducing average latency and tail latency

An HTTP introspection miss typically incurs these costs:

1. Waiting on connection pool, DNS, or TLS handshake if a connection is not reused.
2. Network RTT from RS to AS.
3. The AS authenticating the introspection caller, checking policy, and looking up the token.
4. The AS processing status/revocation/metadata and sending JSON.
5. The RS parsing the response, building the principal, and mapping scopes/authorities.

A cache hit usually only needs a hash/key lookup and an expiry check in memory or a single call to a shared cache.

### 4.1. A hypothetical latency example

Suppose in a test environment:

| Component | Illustrative value |
| --- | ---: |
| Local cache lookup | 0.2 ms |
| AS network + introspection processing | 24 ms |
| Parse/normalize claims, policy validation | 1 ms |
| Non-introspection API/DB/ACL logic | 15 ms |

An uncached request might take:

~~~text
15 ms API + 24 ms introspection + 1 ms parse = 40 ms
~~~

A cache hit request might take:

~~~text
15 ms API + 0,2 ms local lookup = 15,2 ms
~~~

These are **illustrative figures, not a Spring benchmark or an SLO commitment**. A shared Redis cache adds network latency; a cache miss also has lookup overhead in addition to the AS cost.

### 4.2. Expected latency formula

Suppose `L_hit` is the request latency on a cache hit, `L_miss` on a miss:

\[
E[L] \approx H \times L_{\mathrm{hit}}
       + (1-H) \times L_{\mathrm{miss}}
\]

With an 80% hit ratio, `L_hit=15,2 ms` and `L_miss=40,2 ms`:

\[
E[L] \approx 0.8 \times 15.2 + 0.2 \times 40.2 = 20.2\,ms
\]

Compared to 40 ms when every request introspects, **average cost drops significantly**, but this is only a model: it does not account for queueing, burstiness, cache eviction, AS slowdowns, or parallel calls.

### 4.3. Tail latency cannot be inferred from the average

P95/P99 can be heavily impacted when:

- Some cache misses hit a 500 ms AS timeout.
- The AS or network experiences queueing during a spike.
- Cache entries expire simultaneously in bulk.
- A shared Redis cache becomes slow, adding another dependency.
- Token refresh timing increases concurrent misses.

For example: 95% fast hits, but 5% misses taking 300 ms will still cause **high P99**. To reduce tail latency, caching must be paired with **single-flight, TTL jitter, timeouts, and capacity planning**, not merely "enabling cache".

## 5. Third benefit: reducing AS load and preventing amplification effects

An Authorization Server may serve **multiple Resource Servers**: Orders, Payments, Inventory, Reports, Gateway, Mobile Backend. If every RS introspects on every request, the AS becomes the **central bottleneck bearing the verification traffic** of the entire system.

~~~mermaid
flowchart TD
    CL[OAuth clients] --> GW[API Gateway]
    GW --> O[Orders RS]
    GW --> P[Payments RS]
    GW --> R[Reports RS]
    O --> AS[Authorization Server introspection]
    P --> AS
    R --> AS
    AS --> DB[(Token State Store)]
    AS --> PO[Policy/Directory dependency]
~~~

### 5.1. Total load formula

If Resource Servers have request rates `R_i` and hit ratios `H_i`:

\[
Q_{\mathrm{AS}} \approx \sum_{i=1}^{N} R_i(1-H_i)
\]

Example:

| RS | RPS | Hit ratio | Approximate AS calls/s |
| --- | ---: | ---: | ---: |
| Orders | 4,000 | 90% | 400 |
| Payments | 800 | 0% (policy no-cache) | 800 |
| Reports | 1,200 | 75% | 300 |
| Inventory | 2,000 | 85% | 300 |
| **Total** | **8,000** | — | **1,800** |

Without cache: ~8,000 introspection calls/s. Per the table: ~1,800. **Do not force Payments to cache merely to boost the overall hit ratio** if charges/refunds require the freshest revocation state.

### 5.2. Reducing load helps the AS reserve capacity for other critical work

The AS may also serve:

- Token issuance/refresh.
- Revocation endpoint.
- Authorization/code exchange.
- Client authentication.
- Consent/identity policy.
- Auditing and other security flows.

An introspection spike can slow down token refresh/issuance as well if they share compute, databases, or connection pools. Caching at the RS helps relieve pressure, **but does not replace AS autoscaling, quotas, HA, and resource isolation**.

### 5.3. Each cache hit also avoids downstream dependency risk

An introspection call may force the AS to query a database/permission service. A valid cache hit at the RS **not only saves one HTTP request**, but can also avoid a multi-tier lookup chain. This is why caching can improve overall system stability during traffic bursts.

**Warning:** if the AS changes roles/scopes in real time, avoiding that lookup simultaneously creates a **window of stale permission information**. The very source of savings is also the source of security freshness risk.

## 6. Fourth benefit: reducing network dependency on the request path

No caching means even a token that the RS just verified on the previous request must still incur the latency and failure risk of **RS → AS** on the next request. Some causes:

- Network jitter or packet loss.
- DNS/TLS handshake failures.
- Another AS region being overloaded.
- An incident in the AS token state database.
- The AS setting an introspection rate limit too low for a spike.
- RS credential rotation out of sync with the AS.

With a **positive cache entry still within its hard TTL**, the RS can continue verifying some requests without immediate dependency on the AS. This is **a short-term dependency reduction**, not a mechanism to bypass the AS permanently.

### 6.1. Three availability scenarios

| Scenario | Should the token be accepted? | Explanation |
| --- | --- | --- |
| Cache hit, entry valid and matches RS/issuer/audience | **May be accepted**, if cache policy allows | There is a verified AS decision still within hard TTL |
| Cache miss, AS healthy | Only after valid introspection | A cache miss is not evidence of an active token |
| Cache miss, AS timeout/5xx | **No** | No fresh verification decision exists |
| Entry past hard TTL, AS outage | **No** | Do not extend validity to mask an outage |
| AS HTTP 401 due to wrong RS client secret | **Do not use as fresh result** | This is a caller-auth error, not an inactive token |
| Token `exp` reached or passed | **No** | Cache does not allow a token to live past expiration |

### 6.2. Caching does not replace fail-closed behavior

Anti-pattern:

~~~text
try:
    result = AS.introspect(token)
except ASUnavailable:
    return allow_everything()  # NGUY HIỂM
~~~

Right direction:

~~~text
if valid_positive_cache_entry(token, trusted_context, now):
    return cached_verified_principal

result = authenticated_introspect_at_trusted_AS(token)

if AS_failed or token_inactive or policy_invalid:
    do_not_create_authenticated_principal()
~~~

A cache is **time-bounded verified evidence**, not a “turn on when AS is down” flag.

### 6.3. Do not claim caching guarantees zero downtime

During an outage longer than the TTL, cache entries eventually expire. New uncached tokens also cannot be authenticated. At the same time, a shared Redis cache can suffer its own outage.

True HA also requires independent AS instances/regions, timeouts, bounded retries, connection pools, monitoring, credential rotation runbooks, and safe rollbacks.

## 7. But why not cache everything?

**Performance benefits** must be balanced against **authorization correctness**. A cache holds a result that was true **at the time the AS answered**, not proof that the result remains true at all future times.

Example:

~~~text
10:00:00  AS nói T1 active=true, orders.write.
10:00:02  RS cache trong 60 giây.
10:00:05  User logout; AS revoke T1.
10:00:06  AS introspection mới sẽ trả active=false.
10:00:20  RS vẫn có entry active=true từ 10:00:00.
10:01:00  Cache entry hết hạn, RS mới hỏi AS lại.
~~~

During that window, an attacker who obtained T1 can continue sending requests to the RS **if there is no invalidation or other control**. This is a practical risk explicitly noted by RFC 7662.

### 7.1. Four types of changes that can make the cache wrong

| Change after caching | Where can the cached value become stale? | Consequence |
| --- | --- | --- |
| Access token revoked | `active:true` | Accepting a revoked token |
| Token expired | `exp` reached | Allowing a token to live past expiry if TTL is not capped |
| Scope/role/tenant membership revoked | Cached attributes/authorities | User retains previously held permissions |
| AS changes caller-scoped policy | Cached metadata no longer permitted for the RS caller | Metadata leakage or cross-resource authorization |

Additionally, sender-constrained tokens (DPoP/mTLS) require proof **on every request**. You must not cache “proof was once valid” and skip checking fresh proofs.

### 7.2. An active token does not mean every request is allowed

The RS may cache:

~~~text
active=true
sub=user-42
aud=Orders
scope=orders.read
exp=...
~~~

but **must not cache** the decision:

~~~text
user-42 được đọc tất cả order IDs mãi mãi
~~~

Business ACL/ABAC depends on order ID, tenant, data owner, version, time, state, and other conditions. If business authorization decisions are also cached, that is **a second cache** with its own key/freshness/invalidation policy.

## 8. RFC 7662 allows caching, but sets clear limits

RFC 7662 describes that an introspection response may be cached by the RS to improve performance and reduce AS load. The standard also warns that **long caching reduces information freshness**, especially when a token is revoked.

Key normative point:

> If the response contains an `exp` parameter, the response **MUST NOT** be cached past that `exp` time.

This is a brief Vietnamese paraphrase of the requirement in **RFC 7662, Section 4**. This lesson applies an even stricter boundary: do not cache a positive decision without sufficient contract to enforce expiry/issuer/audience; hard TTL must be short according to sensitivity.

### 8.1. `active` is a required Boolean; remaining metadata is optional

~~~json
{"active": false}
~~~

Is a **valid** response when the AS accepted the introspection call, but the token is inactive or the caller is not allowed to know further state.

~~~json
{"active": true}
~~~

Is a response that may conform structurally to the RFC, yet is **insufficient for every RS** if policy requires `iss/aud/exp/scope` or the AS provides no equivalent guarantee.

For this reason, the cache must store **the result that has passed the RS's validation policy**, not merely store a raw HTTP 200 JSON and assume it is trusted.

### 8.2. An `active:false` response usually contains no other metadata

RFC 7662 recommends that the AS **not disclose additional data** for an inactive token. A negative cache should therefore also avoid trying to store internal reasons such as:

~~~text
inactive because employee terminated
revoked because suspected fraud
expired but belonged to user@example.com
~~~

Such information can turn the endpoint/cache/logs into a user-state probing vector.

### 8.3. The AS may respond differently depending on the introspection caller

An AS can filter scopes or return `active:false` depending on **which protected resource is calling**. Example:

~~~text
Orders RS introspects T1:
    active=true, aud=Orders, scope=orders.read

Payments RS introspects same T1:
    active=false (hoặc chỉ metadata được phép)
~~~

If the cache key only contains T1, Payments could read the result meant for Orders. Therefore **the cache is evaluated and partitioned by trust context**, not just token text.

## 9. TTL: trading latency for freshness under a measurable contract

**TTL (time to live)** indicates the maximum duration an entry may exist. For an introspection cache, TTL is not just performance tuning; it is a **security** parameter.

Example of three policies:

| Policy | Illustrative positive TTL | Benefit | Residual risk |
| --- | ---: | --- | --- |
| No-cache | 0 seconds | Freshest introspection every time | High AS load/call latency |
| Short cache | 5 seconds | Reduces repeated requests, short cache-induced revoke lag | Revoked token may be used for at most a short window |
| Moderate cache | 20 seconds | Better hit ratio when tokens are reused | Revoke/role changes may be delayed longer |
| Long cache | 5 minutes | Strongly reduces AS calls with token reuse | Large staleness, usually unsuitable for sensitive APIs |

**These TTLs are only examples to illustrate trade-offs, not default production recommendations.** There is no “safe number for every system”; it must be based on risk classification, revocation SLO, token lifetime, AS SLA, and traffic testing.

### 9.1. Hard TTL differs from sliding TTL

Hard TTL:

~~~text
Entry created at 10:00:00, TTL=20s.
10:00:10 HIT -> still expires 10:00:20.
10:00:19 HIT -> still expires 10:00:20.
10:00:20 expired -> re-introspect.
~~~

Sliding TTL (dangerous if unbounded):

~~~text
Entry created at 10:00:00.
10:00:10 HIT -> extend to 10:00:30.
10:00:25 HIT -> extend to 10:00:45.
...
Token could remain accepted indefinitely if no hard expiry.
~~~

For introspection, a positive cache should have a **hard absolute expiry**. If a caching library supports `expireAfterAccess`, do not use it as the sole limit.

### 9.2. TTL formula bounded by token expiry

A conservative policy:

\[
TTL_{\mathrm{cache}}
= \max(0,\min(TTL_{\mathrm{policy}}, exp-now-\delta))
\]

Where:

- `TTL_policy`: maximum approved by the security team for the route/token class.
- `exp`: NumericDate of the token verified by the AS, converted to a UTC instant.
- `now`: trusted clock at the RS.
- `δ`: finite safety margin for clock skew/processing delay.

Example:

~~~text
now = 12:00:00
token exp = 12:00:09
TTL_policy = 30 seconds
delta = 2 seconds

effective TTL = max(0, min(30, 9-2)) = 7 seconds
~~~

Even if the hit ratio would be higher with 30 seconds, **a cached response must not be kept past token expiry**.

### 9.3. Negative TTL is a separate matter

Not-yet-active, unknown, or revoked tokens may populate a negative cache. However, an overly long negative TTL can reject a newly issued token when AS replicas have not synchronized yet or when an issuer re-attaches state under a special policy.

**Only cache negative responses validly returned by the AS**; do not cache network errors or introspection caller 401s as `active:false`. Negative TTL should be small, bounded, and approved independently of positive TTL.

### 9.4. What if there is no `exp`?

RFC 7662 only requires `active`; it does not mandate returning `exp`. A system may have an **AS–RS contract** guaranteeing token remaining validity or AS introspection by resource context.

Options:

1. Require the AS to return `exp` for this token type.
2. Do not positive-cache when `exp` is missing; keep introspecting every request.
3. Use another guaranteed lifetime if an official AS–RS contract documents and verifies it.

**Do not infer that “missing exp” means the token lives forever and allow infinite caching.**

## 10. Revocation window and SLO: caching is faster, but how much lag is acceptable?

A token is revoked at time `t_r`. If the RS cached a positive entry earlier, it may continue accepting the token until hard expiry.

Idealized model without invalidation:

\[
0 \le \text{cache-caused revocation lag} \le TTL_{\mathrm{remaining}}
\]

In practice there are also **AS replication lag, propagation across RS/gateways, clock skew, policy caches, and race conditions**.

### 10.1. Example with a 20-second TTL

~~~text
10:00:00  RS introspects T1 -> active=true, exp 10:30:00.
10:00:00  Cache entry hard-expiry 10:00:20.
10:00:02  Attacker steals T1.
10:00:03  Security team revokes T1 at AS.
10:00:04  AS fresh introspection returns active=false.
10:00:10  RS cache hit still says active=true.
10:00:20  Cache expires; RS rechecks -> inactive.
~~~

For an action reading only public-ish data, a short window may be acceptable per risk assessment. For refund, password change, sensitive data export, or admin actions, such a window may be **unacceptable**.

### 10.2. “Revoked immediately” and “RS sees the revocation immediately” are different

RFC 7009 describes how the AS revokes a token; in practice, how revocation becomes visible at the RS depends on the token model and verification path. An AS recording a token as revoked **cannot automatically delete every positive cache across every pod**.

Therefore, distinguish:

- **AS revocation completion:** the AS has updated authoritative state.
- **AS replica visibility:** do all introspection replicas return inactive yet?
- **RS cache visibility:** have all pods/regions holding a cached active entry invalidated/expired it yet?
- **Business authorization visibility:** has role/tenant access been updated yet?

Do not claim “instant system-wide revocation” just because the revoke endpoint returned HTTP 200.

### 10.3. Defining a revocation SLO

Example definition:

~~~text
For class HIGH_RISK:
  99.9% of affected RS instances stop accepting revoked tokens
  within 2 seconds from authoritative revocation event.
~~~

This is an **illustrative SLO**, not a mandatory OAuth standard. With a 20-second positive TTL and no invalidation, a 2-second SLO is virtually impossible to prove in the worst case.

A sound policy must align **TTL + invalidation + AS replication + testing** with the SLO.

## 11. Not every API should cache with the same TTL

Cache policy must be based on **the impact of using stale permission data**, not just measuring HTTP latency.

| API/action | Damage if revocation is delayed | Consideration |
| --- | --- | --- |
| Reading catalog without private data | Low | Short-to-moderate cache may be reasonable |
| Reading user's own orders | Medium; personal data exposure | Short TTL, per-order ACL |
| Exporting customer reports | High; large data volume | Very short TTL or fresh validation |
| Refunds/money transfers | Very high | Likely no cache; immediate revocation check |
| Changing credentials/MFA | Very high | Separate freshness/step-up, do not trust long cache |
| Internal telemetry | Depends on content | TTL per data protection policy |

**There is no “standard 30-second TTL” for every application under RFC 7662.** The numbers in this lesson are calculation examples, not default production recommendations.

### 11.1. A single token shared across multiple endpoints

Suppose T1 has scopes:

~~~text
orders.read orders.write orders.refund
~~~

If the entire Orders RS uses a single `OpaqueTokenIntrospector` caching positively for 60 seconds, the refund endpoint **can also be served using that 60-second entry** even though the refund route is high-risk. Setting “different TTLs at the controller” after the principal is already cached is not enough to guarantee fresh introspection.

Considerations:

- Choose a short maximum TTL for the whole RS if it has many sensitive endpoints.
- High-risk endpoints have an **explicit fresh verification policy** before acting.
- Separate high-risk APIs into an RS/chain/introspector with its own policy, preserving the right issuer/audience context.
- Perform the authorization/revocation check close to the time of the action within the transaction.

**Do not cache “fresh validation happened once” as sufficient proof for all subsequent refunds.**

### 11.2. Trade-off table

| Policy | AS load | Revocation visibility | Availability during AS outage |
| --- | --- | --- | --- |
| No-cache | High | Close to AS state (replica lag still exists) | Depends on AS on every request |
| Short hard TTL | Medium | Bounded by TTL/invalidation | Some cached requests still work |
| Long hard TTL | Lower | Long stale window | Longer hits but higher risk |
| Short TTL + push invalidation | Medium | Better if events are reliable | Requires event delivery and fencing |
| Stale-while-revalidate | Fewer blocking misses | **Dangerous** if stale is used to allow | Do not use arbitrarily for security decisions |

A production design must measure API P95, AS QPS, memory, revoke SLO, max-staleness, outage behavior, and blast radius on token compromise together.

## 12. Cache key: same token text but different trust context

A naive cache key:

~~~java
cache.put(rawToken, principal);
~~~

has problems:

1. A raw token is a **Bearer credential**; leaking cache keys or heap dumps poses a token theft risk.
2. The AS may return different responses depending on the RS caller/audience.
3. Multiple issuers/tenants may use different namespaces; token text is not enough to identify the trust context.
4. Policy versions change while cached authorities remain stale.
5. DPoP/mTLS tokens carry an additional sender-binding contract.

### 12.1. Suggested context-aware cache key

~~~text
cache_key = (
    trusted_issuer_id,
    authenticated_introspection_caller_id,
    expected_resource_audience,
    trusted_tenant_or_policy_partition,
    policy_generation,
    HMAC_SHA256(cache_fingerprint_key, opaque_access_token)
)
~~~

Issuer, caller ID, audience, tenant, and policy version must come from **trusted configuration/authorization context**, never accepted verbatim from client query parameters/headers.

### 12.2. Why HMAC instead of the raw token?

HMAC with a dedicated key:

- Does not place the raw Bearer credential directly as the cache key.
- Reduces the risk of unauthorized token candidate matching.
- Allows rotating the fingerprint key according to policy.
- Can prevent cache key monitoring/logging from accidentally exposing tokens.

**HMAC alone does not make cache values harmless**: the principal may contain `sub/aud/scope/tenant/roles`. IAM, encryption, TTL, and metadata minimization are needed. The HMAC hash only serves for lookup; **it does not verify that the token is active**.

### 12.3. Do not use the AS client secret as the HMAC key

~~~text
AS introspection client secret:
    chứng minh RS được quyền hỏi AS.

Local cache HMAC key:
    tạo fingerprint riêng không lộ raw token.
~~~

The two secrets must have separate lifecycles, read permissions, and rotation. Do not reuse the AS secret, and do not put either of them into logs.

### 12.4. Same token, two different RS responses

~~~text
Orders introspection caller:
    active=true, aud=Orders, scope=orders.read

Payments introspection caller:
    active=false hoặc metadata bị giới hạn
~~~

If a shared cache key only contains fingerprint(T1), Payments could read Orders' result and grant permissions wrongly. **Context partitioning** is a security boundary.

### 12.5. When policy mapping changes

~~~text
policy-v1:
    orders.read -> SCOPE_orders.read

policy-v2:
    orders.read + tenant-bound restriction
~~~

If the cache returns principal v1 to v2 code, the change may not have taken effect yet. You can version the cache key, invalidate, or re-map authorities from verified claims, depending on the freshness policy. Do not let caching accidentally delay fixing an authorization vulnerability.

## 13. Positive, negative, and exception caches: do not mix them

### 13.1. Positive cache

A logical positive entry:

~~~json
{
  "kind": "POSITIVE",
  "issuer_id": "commerce-as",
  "audience": "orders",
  "principal_id": "user-42",
  "authorities": ["SCOPE_orders.read"],
  "verified_at": "2030-01-01T12:00:00Z",
  "hard_expires_at": "2030-01-01T12:00:08Z",
  "policy_version": "orders-auth-v4"
}
~~~

This is a logical description; a real cache must protect metadata and not log raw entries. A positive cache entry is created only when the AS call is authenticated/authorized, `active:true`, issuer/audience/time checks pass, and the principal/authorities comply with policy.

### 13.2. Negative cache

The AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Only consider **short negative caching** for responses properly verified by the AS. Risks:

- A newly issued token may not yet be visible on another replica.
- A random token flood creates millions of unique keys, with a hit ratio near zero.
- `active:false` does not reveal the reason; it may be because the RS caller is not allowed to know about the token.
- An overly long negative cache causes prolonged 401s even after the system recovers.

Do not store user information/reason details in negative entries.

### 13.3. Do not cache exceptions as inactive tokens

Anti-pattern:

~~~java
try {
    return remoteIntrospection(token);
} catch (Exception ex) {
    cache.put(token, INACTIVE);
    throw invalidToken();
}
~~~

Because an AS timeout, TLS failure, or HTTP 401 **due to wrong RS introspection credentials** does not prove the token was revoked. They must be classified:

| Result | Can it be cached? | Meaning |
| --- | --- | --- |
| Validated `active:true` | Yes, bounded positive hard TTL | Verification decision within expiry |
| `active:false` from valid introspection | Possibly, very short negative TTL | Token inactive in the AS context |
| AS HTTP 401/403 | Do not cache as inactive token | RS caller is not authenticated/authorized |
| AS 429/5xx/timeout | Do not cache as inactive | AS dependency failure |
| Malformed JSON | Do not cache as active | AS contract/error |
| Active token but missing scope | Do not cache "deny endpoint" as invalid token | Authentication differs from authorization |

### 13.4. Negative caching does not replace rate limiting

If an attacker sends:

~~~text
fake-1, fake-2, fake-3, ... fake-1000000
~~~

then a negative cache may merely increase memory usage while the AS is still called every time. Rate limiting, bounded concurrency, circuit breakers, and appropriate AS-side protection are needed. Rejections due to system overload must follow an error contract, not falsely label the token as revoked.

## 14. Local cache or distributed cache?

A Resource Server running across multiple pods/regions must determine the cache sharing scope.

| Criterion | Local in-memory cache | Shared cache (Redis or equivalent) |
| --- | --- | --- |
| Lookup latency | Very low, no extra network | Has network hop, pool, and TLS |
| Deployment | Simpler | Adds IAM/HA/schema/failure handling |
| Multi-pod hit ratio | Depends on token locality/pod count | Can be better due to sharing |
| Exposure | Heap/process of each pod | Adds another system holding principal metadata |
| Invalidation | Broadcast to each pod | Can delete shared state, though local tiers stay separate |
| AS outage | Valid local cache still works | Depends on both AS and cache service |
| Multi-region | Each region has separate state | Cross-region latency/consistency |
| Memory | Data duplicated per pod | Centralized memory |
| Use case | Short TTL, local token reuse, lean start | High load, many pods, sharing/invalidation desired |

### 14.1. Example: 8 pods

A user sends 10 requests with the same token in 10 seconds. The load balancer spreads them evenly across 8 pods, so each pod's local cache misses the first time. The system may introspect ~8 times instead of 1, depending on reality.

Sticky routing can increase the local hit ratio, but increases coupling to load balancing. A shared cache can reduce duplicate misses, but adds a network dependency and concentrates sensitive permission data in one place.

### 14.2. A local cache is often a measurable starting point

Advantages:

- No need to manage an additional cache server holding user metadata.
- Easy to bound max size/TTL.
- Hit path is just a memory lookup.
- Does not require a shared cache to serve requests during a short AS outage within the hard TTL.

Limitations:

- Misses can be duplicated across pods.
- No automatic simultaneous invalidation upon revocation.
- Each pod has a different stale window risk.
- New deployments/cold starts temporarily increase AS QPS.

### 14.3. A two-level cache must not increase the effective TTL

~~~text
L1: per-pod memory, 5 seconds.
L2: shared Redis, 20 seconds.
AS: authoritative introspection.
~~~

When L2 returns an entry with 8 seconds remaining until hard expiry, L1 **must not restart a 5-second TTL if that would extend past L2's hard expiry**. Both tiers must preserve the **absolute verified expiry**; one cache does not refresh permissions from another cache.

A stale L2 entry pushed into L1 can amplify risk. When push revocation exists, both tiers must be invalidated properly or use a generation fence.

### 14.4. Protecting cache values

The principal cache may contain `sub`, `client_id`, scopes, `aud`, tenant, and roles. Needed:

- Per-RS namespaces and read/write IAM.
- TLS/cache auth and encryption at rest per policy.
- Clear TTL/eviction; do not back up caches indefinitely.
- Restrict debug consoles, dumps, and traces.
- Do not use raw tokens as keys.
- Do not store the entire introspection JSON if the RS only needs scopes/sub/audience.
- Privacy/retention assessment and incident response if the cache is exposed.

## 15. Cache stampede: multiple misses for the same token can erase the benefit

A hand-rolled cache:

~~~text
if token_fingerprint not in cache:
    result = AS.introspect(token)
    cache.put(token_fingerprint, result)
~~~

has a race condition when many requests miss at the same time.

### 15.1. Example: 1,000 concurrent requests

~~~text
t0  Cache entry T1 expired.
t1  1000 requests T1 arrive in 10ms.
t2  Each sees MISS.
t3  Each calls AS.
t4  AS receives ~1000 introspections for the SAME token.
~~~

This is a **cache stampede/thundering herd**. The AS suffers a spike right when the cache expires, increasing 429/5xx/latency and retries.

### 15.2. Single-flight/request coalescing

Within a single process, synchronize requests with the same key so **one loader executes the AS call**, while other callers wait for the same result.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant K as Local cache/single-flight
    participant AS as Authorization Server
    A->>K: MISS T1
    K->>AS: Introspect T1 once
    B->>K: MISS T1 while loading
    Note over B,K: B awaits same in-flight loader
    AS-->>K: Validated active result
    K-->>A: Verified principal
    K-->>B: Same verified principal
~~~

Single-flight **within one pod** does not guarantee only one AS call across hundreds of pods. Distributed coalescing is complex, requiring lock expiry/recovery and protection against expiration. Bounded concurrency/rate limits and TTL jitter may suffice.

### 15.3. TTL jitter to avoid simultaneous expiry

If a batch of tokens is cached at exactly 20 seconds, many entries may expire at the exact same moment. Choose jitter that reduces TTL:

~~~text
policy max positive TTL = 20s.
per-entry random effective TTL = 18..20s,
also bounded by exp-now-margin.
~~~

Jitter **must only shorten the TTL**, never extend it past policy max or `exp`. The worst-case stale window must still remain within the SLO.

### 15.4. Retrying/backing off on the right errors

When the AS returns 401 due to a wrong RS client secret, retrying with the same credentials will not recover. On 429/5xx, use bounded exponential backoff with jitter and an overall request budget. Avoid 5 retries from each RS × 1,000 concurrent requests causing a retry storm.

The RS should have queues/concurrency caps/circuit breakers protecting the AS. When verification cannot be completed, **fail closed**; do not construct a principal from a token prefix or an expired stale entry.

## 16. Invalidation and races that can “resurrect” a revoked token

A short TTL may already suffice for some APIs. But when fast revocation is required, **event-driven invalidation** from the AS/security event stream can be added.

~~~mermaid
sequenceDiagram
    autonumber
    participant S as Security admin
    participant AS as Authorization Server
    participant B as Event bus
    participant RS as Resource Server
    participant K as Cache
    S->>AS: Revoke token T1
    AS->>AS: Commit authoritative revoked state
    AS->>B: Revocation event(token ID/generation)
    B->>RS: Authenticated event
    RS->>K: Invalidate T1 entry / advance generation
    RS-->>B: Ack processing
    Note over RS,K: Future request must introspect again
~~~

### 16.1. Event delivery does not automatically mean strong consistency

Questions that must be answered:

- Is the event emitted **after the AS commits** or before?
- How does the event mechanism handle durability/retries/ordering/duplicates?
- Will an offline pod receive missed events upon coming back?
- Can token ID mapping from the AS to the cache fingerprint be done safely?
- Does the cache value include a policy generation/version to detect staleness?
- Can lag from the AS to each RS instance/region be observed?

A system relying solely on best-effort pub/sub **should not claim instant revocation** if a disconnected consumer continues holding cached decisions.

### 16.2. Race: loading from the AS and invalidation arriving out of order

~~~text
1. RS bắt đầu introspect T1, AS lúc đó thấy active=true.
2. AS revoke T1 và gửi invalidation event.
3. RS xử lý event, xóa cached T1.
4. Introspection call cũ trả về active=true.
5. Loader ghi lại cached active=true SAU invalidation.
~~~

This is **stale resurrection**. Simply deleting the entry upon receiving an event **is not enough** if in-flight loads can insert old state afterward.

### 16.3. Generation fence

A possible design:

~~~text
before_load_generation = cache_generation(token)
response = AS.introspect(token)
after_load_generation = cache_generation(token)

if before_load_generation != after_load_generation:
    do_not_cache_response
    reject_or_revalidate_using_fresh_AS_state
else:
    store_only_if_not_past_hard_expiry
~~~

In production, atomicity, event ordering, crash recovery, and multi-node/region behavior must be verified. Do not use a volatile flag inside one pod and consider distributed invalidation solved.

### 16.4. AS consistency still matters

Even when the RS cache TTL expires, an AS replica that has not yet received the revocation may return `active:true`. Caching does not create AS consensus. If near-instant revocation is required, the AS token state store and replication strategy must meet the consistency/SLO, and the RS may need to route to an appropriate authoritative source.

### 16.5. Do not assume a principal still has permissions when the policy version changed

A cached `OAuth2AuthenticatedPrincipal` contains authorities derived from roles/scopes **under an old policy version**. When a security fix reduces permissions, the cache may need immediate invalidation via generation. Do not assume a new deployment automatically clears a shared Redis cache or caches in older pods.

## 17. Spring Security: where does caching sit in the processing flow?

In a Spring Security Servlet Resource Server, a Bearer request typically goes through:

~~~text
BearerTokenAuthenticationFilter
  -> AuthenticationManager
    -> OpaqueTokenAuthenticationProvider
      -> OpaqueTokenIntrospector.introspect(rawToken)
        -> Remote Authorization Server (RFC 7662)
      -> OAuth2AuthenticatedPrincipal
    -> BearerTokenAuthentication
  -> AuthorizationFilter
    -> Business ACL
~~~

**A manageable extension point:** a **caching decorator** wrapping an `OpaqueTokenIntrospector` with trustworthy validation.

~~~text
BearerTokenAuthenticationFilter
  -> OpaqueTokenAuthenticationProvider
    -> CachingOpaqueTokenIntrospector
      -> HIT: return verified principal only within hard TTL
      -> MISS: ValidatingOpaqueTokenIntrospector
          -> AS introspection
          -> issuer/audience/exp/policy validation
          -> build verified principal
          -> cache bounded positive entry
    -> AuthorizationFilter
    -> Domain ACL
~~~

### 17.1. Why not write a CacheAuthFilter placed after AuthorizationFilter?

If the cache is only checked after `AuthorizationFilter` has already decided, it does not reduce AS calls during Bearer authentication. Worse, a downstream filter “rescuing” a failed authentication with a cached `allow=true` can break the trust boundary.

The cache needs to participate **in the token verification decision**, with boundaries:

- Cache key based on **token fingerprint + trusted context**.
- Cache value is only the **verified token principal** or verified outcome.
- Positive hard TTL does not exceed `exp`.
- If lookup finds no valid entry, the delegate must introspect again.
- Do not build a principal from a raw token prefix.
- Do not use this cache in place of business authorization/mTLS/DPoP proof checks.

### 17.2. Spring Boot properties do not automatically guarantee a cache policy

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

These three properties configure the AS endpoint/RS caller credentials. **They do not automatically give you a positive cache with a 10/20-second TTL as in the example table.** To cache, you must verify the implementation in use, custom decorator, gateway, or designed/verified token-state cache.

### 17.3. Wrapper ordering

Prefer:

~~~text
CachingDecorator(
    TokenPolicyValidatingIntrospector(
        RemoteSpringOpaqueTokenIntrospector(...)
    )
)
~~~

On a cache MISS, policy validation has already run before the entry is stored. On a cache HIT, the principal has already passed that same policy. If the policy changes, invalidation/cache key versioning is needed.

Do not place a **caching wrapper solely around the raw remote AS response** and then skip issuer/audience/expiry checks on a cache HIT. If you must split wrappers, you must prove that **every return path** (HIT and MISS) still passes through all required validators.

## 18. Java example: bounded positive cache around `OpaqueTokenIntrospector`

This is a **Servlet Spring Security, Java 17+, Caffeine 3.x** example. It focuses squarely on the lesson's goal: *why and how to reduce repeated introspection* without extending permissions past `exp`.

**Mandatory security assumption:** `validatingDelegate` has already handled RFC 7662 `active`, checked issuer/audience, and enforced all mandatory token-level rules. The `exp` claim after Spring normalization has type `Instant`. If the actual implementation differs, fix the converter/validator contract before using the cache.

### 18.1. Dependency

If using Gradle and Spring Boot dependency management:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    implementation 'com.github.ben-manes.caffeine:caffeine'
}
~~~

Choose a Caffeine version compatible with your Java/runtime and project dependency management; **do not take the dependency snippet as proof that you already have secure caching**.

### 18.2. Caching decorator with per-entry hard expiry

~~~java
package example.security;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.Objects;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class BoundedCachingIntrospector
        implements OpaqueTokenIntrospector {

    // Trusted configuration context, never supplied by a request header.
    private record Key(
            String issuer,
            String rsCaller,
            String audience,
            String policyVersion,
            String tokenFingerprint) {}

    private record Entry(
            OAuth2AuthenticatedPrincipal principal,
            Instant hardExpiresAt) {}

    private final OpaqueTokenIntrospector validatingDelegate;
    private final Cache<Key, Entry> cache;
    private final Clock clock;
    private final byte[] hmacKey;
    private final String issuer, rsCaller, audience, policyVersion;
    private final Duration maxTtl, clockMargin;

    public BoundedCachingIntrospector(
            OpaqueTokenIntrospector validatingDelegate,
            Clock clock,
            byte[] hmacKey,
            String issuer,
            String rsCaller,
            String audience,
            String policyVersion,
            Duration maxTtl,
            Duration clockMargin) {

        this.validatingDelegate = Objects.requireNonNull(validatingDelegate);
        this.clock = Objects.requireNonNull(clock);
        this.hmacKey = Objects.requireNonNull(hmacKey).clone();
        if (this.hmacKey.length < 32) {
            throw new IllegalArgumentException("HMAC key too short");
        }
        this.issuer = Objects.requireNonNull(issuer);
        this.rsCaller = Objects.requireNonNull(rsCaller);
        this.audience = Objects.requireNonNull(audience);
        this.policyVersion = Objects.requireNonNull(policyVersion);
        this.maxTtl = Objects.requireNonNull(maxTtl);
        this.clockMargin = Objects.requireNonNull(clockMargin);

        if (maxTtl.isZero() || maxTtl.isNegative()
                || maxTtl.compareTo(Duration.ofMinutes(1)) > 0
                || clockMargin.isNegative()) {
            throw new IllegalArgumentException("Invalid cache TTL policy");
        }

        this.cache = Caffeine.newBuilder()
            .maximumSize(30_000)
            .expireAfter(new Expiry<Key, Entry>() {
                @Override
                public long expireAfterCreate(
                        Key k, Entry e, long currentTime) {
                    return nanosRemaining(e);
                }

                @Override
                public long expireAfterUpdate(
                        Key k, Entry e, long currentTime,
                        long currentDuration) {
                    return nanosRemaining(e);
                }

                @Override
                public long expireAfterRead(
                        Key k, Entry e, long currentTime,
                        long currentDuration) {
                    // Không gia hạn hard TTL khi có cache HIT.
                    return currentDuration;
                }
            })
            .build();
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Key key = new Key(issuer, rsCaller, audience,
            policyVersion, tokenFingerprint(token));

        // Caffeine Cache.get coalesces concurrent loads of this key locally.
        Entry entry = cache.get(key, ignored -> loadVerified(token));

        // Double-check wall-clock hard expiry on return.
        if (!clock.instant().isBefore(entry.hardExpiresAt())) {
            cache.invalidate(key);
            throw new BadOpaqueTokenException("Token cache validity expired");
        }
        return entry.principal();
    }

    private Entry loadVerified(String token) {
        OAuth2AuthenticatedPrincipal principal =
            validatingDelegate.introspect(token);  // Throws on invalid token.

        Object expiration = principal.getAttribute("exp");
        if (!(expiration instanceof Instant exp)) {
            throw new BadOpaqueTokenException("Required expiry is invalid");
        }

        Instant now = clock.instant();
        Instant tokenDeadline = exp.minus(clockMargin);
        Instant policyDeadline = now.plus(maxTtl);
        Instant hardDeadline = tokenDeadline.isBefore(policyDeadline)
            ? tokenDeadline : policyDeadline;

        if (!now.isBefore(hardDeadline)) {
            throw new BadOpaqueTokenException("Token expiry is too close");
        }

        return new Entry(principal, hardDeadline);
    }

    private long nanosRemaining(Entry entry) {
        Duration remaining =
            Duration.between(clock.instant(), entry.hardExpiresAt());
        return remaining.isNegative() || remaining.isZero()
            ? 0L : remaining.toNanos();
    }

    private String tokenFingerprint(String token) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
            byte[] fingerprint =
                mac.doFinal(token.getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(fingerprint);
        }
        catch (GeneralSecurityException ex) {
            // Không đưa token hoặc key vào exception/log.
            throw new IllegalStateException("Cache fingerprint failed");
        }
    }
}
~~~

### 18.3. Why is this code useful?

| Component | Role |
| --- | --- |
| `validatingDelegate.introspect(token)` | Loads principal only from a verified token source |
| `Cache.get(key, loader)` | Capable of coalescing multiple concurrent loads of the same key within **one cache instance** |
| `Key(issuer,rsCaller,aud,policyVersion,fingerprint)` | Avoids reusing decisions across different contexts/policies |
| HMAC fingerprint | Avoids using the raw Bearer token as the cache key |
| `maximumSize(30_000)` | Bounds entry count in memory; does not prevent all DoS |
| `expireAfterCreate/Update` | Individual TTL per `hardExpiresAt` |
| `expireAfterRead` returns `currentDuration` | **No sliding-extend** of positive cache |
| Comparing `clock.instant()` with `hardExpiresAt` | Blocks using an entry past its absolute deadline |
| No `catch` on delegate error to create a principal | Does not fail open on AS errors |

The values for `maxTtl`, `clockMargin`, and max size must be decided according to risk/SLO and capacity, not copied directly from the illustrative numbers for production.

### 18.4. Important limitations: not a production-complete library

This code **does not yet include**:

- Revocation event consumer, generation fence, and handling of in-flight load races after invalidation.
- Multi-region/shared cache behavior or distributed coalescing.
- Explicit cache metrics, per-tenant quotas, key rotation rollover.
- Endpoint-specific freshness, DPoP/mTLS request proof verification.
- Timeout/backoff/circuit breaker for the HTTP client to the AS.
- Event-driven permission/role policy invalidation.
- A guarantee that `validatingDelegate` actually checked `iss/aud/scope/exp`; that is an explicit **precondition**.

**Do not use this code for payment/refund/high-risk flows just because it compiles.** This is an example of caching decorator structure and hard TTL; production implementation review, threat modeling, and tests are required.

### 18.5. Why does `exp` need `Instant`?

In RFC 7662, `exp` is a NumericDate in **Unix seconds**. The Spring introspector can normalize timestamps into `Instant`. If a custom delegate returns `Long`, the code above **fails closed** instead of casting:

~~~java
long exp = (Long) principal.getAttribute("exp");
~~~

A dedicated converter can be written when the AS contract requires a NumericDate Number, but range/overflow/type checks are needed. Do not blindly assume milliseconds are seconds.

### 18.6. Protecting the HMAC key

`hmacKey` must be generated from a sufficiently strong random source and managed as a dedicated secret. Do not use a literal value like `"test-secret"` in production. Key rotation changes fingerprints; accepting cache MISSes again after rotation can reduce complexity, accompanied by an AS capacity plan.

Do not log the HMAC key, raw access tokens, or cache keys in broad-access logs.

## 19. Wiring the caching introspector into a Spring Boot Resource Server

### 19.1. Properties configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

# Các thuộc tính sau là custom application config minh họa,
# KHÔNG phải Spring Security cache properties tự động.
security:
  introspection-cache:
    enabled: true
    max-ttl: 15s
    clock-margin: 2s
    policy-version: orders-token-policy-v4
~~~

**Important:** `security.introspection-cache.*` has no effect unless the application declares bindings and wiring in code. This document does not claim Spring Boot automatically caches with these properties.

### 19.2. Bean wiring with an inner validation layer

Java pseudocode using the Spring Security builder API:

~~~java
@Bean
OpaqueTokenIntrospector introspector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
        @Value("${CACHE_HMAC_KEY_BASE64}") String hmacKeyBase64,
        Clock securityClock) {

    OpaqueTokenIntrospector remote =
        SpringOpaqueTokenIntrospector
            .withIntrospectionUri(introspectionUri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();

    // Validator này là API ỨNG DỤNG, cần hiện thực tương ứng.
    OpaqueTokenIntrospector validating =
        new OrdersTokenPolicyIntrospector(
            remote,
            "https://auth.example.com",
            "https://api.example.com/orders",
            securityClock);

    return new BoundedCachingIntrospector(
        validating,
        securityClock,
        Base64.getDecoder().decode(hmacKeyBase64),
        "commerce-as",
        rsClientId,
        "https://api.example.com/orders",
        "orders-token-policy-v4",
        Duration.ofSeconds(15),
        Duration.ofSeconds(2));
}
~~~

This is **illustrative wiring**: imports, a `Clock` bean, and an implementation of `OrdersTokenPolicyIntrospector` checking issuer/aud/exp are needed to build/test the project. A custom bean may replace Boot's auto-created introspector; if the `oauth2ResourceServer().opaqueToken(...)` DSL overrides the bean directly, ensure the chain actually uses the caching decorator.

### 19.3. The API SecurityFilterChain does not change business authorization

~~~java
@Bean
SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/orders/**")
        .sessionManagement(s -> s.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(a -> a
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(o ->
            o.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

This snippet is only the token-related core; the application may need separate CSRF/CORS/session/Actuator/fallback chains according to its threat model. **Adding a cache does not turn a `POST` route into a `GET` permission** and does not let a user view orders of another tenant.

### 19.4. Do not confuse the RS `client-id` with the original OAuth client

~~~text
Configured RS introspection client-id: orders-rs-introspection
Introspection response client_id:    shop-web
~~~

The RS credential only proves that **the RS is allowed to query the AS**. The `client_id` in the response describes the OAuth client that was issued the token; token audience/scope/subject must still be checked. The cache key uses the **RS caller identity**, not mistakenly taking `shop-web` to identify the AS introspection caller.

### 19.5. Servlet caching wrapper differs from Reactive WebFlux

| Spring MVC/Servlet | Reactive WebFlux |
| --- | --- |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `OAuth2AuthenticatedPrincipal introspect(String)` | `Mono<OAuth2AuthenticatedPrincipal> introspect(String)` |
| Caffeine synchronous cache may be suitable | Non-blocking coalescing/reactive cache needs separate handling |
| Servlet thread waits for AS on cache MISS | Do not block the Reactor event-loop with remote calls or locks |

In WebFlux, avoid calling `.block()` inside a `Mono.map`/reactive chain just to reuse synchronous code. You can use reactive `Mono.cache(Duration)` with an appropriate lifecycle scope or an asynchronous cache/provider, but you must verify **TTL, invalidation, cancellation, negative/error handling, and context**; do not assume every Reactor operator gives correct security cache semantics.

## 20. Operating the cache safely: metrics, health, and capacity

A cache is created to improve performance/availability, so **it must be measured** to see whether it is truly helping or hiding security freshness bugs.

### 20.1. Metrics to observe

| Suggested metric | Used to answer |
| --- | --- |
| `introspection_cache_requests_total` | How many requests queried the cache? |
| `introspection_cache_hit_total` | Is the hit ratio by RS/issuer/context increasing? |
| `introspection_cache_miss_total` | Was the miss due to a new token, expiry, eviction, or invalidation? |
| `introspection_cache_evictions_total` | Is memory limit/size eviction causing increased AS calls? |
| `introspection_cache_entry_ttl_seconds` | Does effective TTL exceed policy/exp? |
| `introspection_remote_calls_total` | How much has actual AS QPS decreased? |
| `introspection_remote_latency_seconds` | What are AS p50/p95/p99 for miss paths? |
| `introspection_upstream_status_total` | Are AS 401/403/429/5xx and timeouts distinguished? |
| `introspection_singleflight_wait_total` | How many requests waited on a same-key loader? |
| `revocation_visibility_lag_seconds` | Until when can a revoked token still be used? |
| `cache_invalidation_events_total` | Which invalidations were received/executed? |
| `cache_policy_generation_mismatch_total` | Is the cache returning old policy state? |

These names are **suggestions**, not all automatically generated by Spring/Caffeine. In metric labels, **do not use raw tokens, `sub`, email, `jti`, or per-token HMAC fingerprints** to avoid privacy leaks/cardinality explosion.

### 20.2. Do not optimize based on hit ratio alone

A 99.9% cache hit ratio might:

- Provide very good latency.
- Yet still accept revoked tokens for 5 minutes.
- Or map the wrong audience because the key lacks RS context.
- Or retain old roles after an employee's permissions were revoked.

Therefore, success metrics must also include **revocation/authorization correctness**, not just cache speed.

### 20.3. Measuring reduced AS calls

Baseline example:

~~~text
Before cache:
  RS RPS                     = 4000
  AS introspection QPS       = 3990
  API p95 latency            = 90 ms
  token revocation stale lag = ~1s from AS replicas

After 10s cache:
  RS RPS                     = 4000
  AS introspection QPS       = 700
  API p95 latency            = 45 ms
  revocation stale lag       = up to ~10s (+ other delays)
~~~

These numbers are an **example of a reporting methodology**, not a benchmark. A change that improves performance but breaks the revocation SLO must still be reconsidered.

### 20.4. Hit ratio breakdown

Do not measure only a global 90%; break it down by **non-PII groups**:

- RS/service and region.
- Low/high-risk configuration.
- Local/shared cache tier.
- Positive/negative outcomes.
- Eviction/expiry/invalidation misses.
- Unique token count / token reuse patterns in aggregated form.

Note that metrics partitioned by specific tenant/user can create traffic-disclosure risks or high cardinality; use aggregate categories and access controls.

### 20.5. Memory capacity

A cache storing 30,000 principals has token fingerprints/claims/authorities/Java object overhead per entry. You cannot take the byte count of raw JSON as the exact memory cost. Needed:

- Measure heap footprint with a profiler/staging load test.
- Choose reasonable `maximumSize`/weight to avoid GC pauses.
- Do not store unnecessary sensitive custom claims.
- Bound cache key cardinality and rate-limit random-token attacks.
- Load-test cache cold starts and rolling deployments.

### 20.6. Health and readiness

An RS may have **liveness OK** while its introspection credential is wrong, causing every cache miss to get AS HTTP 401. Cache hits temporarily mask the outage.

Monitor:

- Liveness: process is still running.
- Readiness/dependency: ability to verify new/uncached tokens.
- AS caller authentication error rate.
- Expiry distribution: volume of cache entries about to reach TTL.
- Circuit breaker state and backlog.

**Do not use real production user tokens in per-second health probes**; they could be logged/dispatched elsewhere. A safe AS health/integration contract with dedicated test credentials and scoped dummy tokens is more appropriate if needed.

## 21. Case study: Shop Web, Orders, and Payments sharing an AS

### 21.1. Context

Suppose:

- AS at `https://auth.example.com` issues opaque access tokens.
- `shop-web` obtains tokens for users via Authorization Code + PKCE.
- Orders RS serves `https://api.example.com/orders`.
- Payments RS serves `https://api.example.com/payments`.
- Orders uses introspection identity `orders-rs-introspection`.
- Payments uses introspection identity `payments-rs-introspection`.
- RS instances have local hard-TTL caches; each service has its own risk class.
- The AS has a token store and revoke endpoint, though events may arrive late.

### A. One token reused 20 times on Orders within 10 seconds

Token T1:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

If the request time is before `exp` and the cache TTL covers 10 seconds:

~~~text
No cache:
  20 requests -> ~20 AS introspection calls.

Cache (single pod, no eviction, valid TTL):
  20 requests -> ~1 AS introspection call + 19 hits.
~~~

**Benefit:** reduced AS load/latency. **Still required:** every request must still check `SCOPE_orders.read` and the ACL corresponding to the order ID.

### B. Token T1 arrives at Payments

T1 only has `aud=Orders`. Payments must not use Orders' positive cache:

~~~text
Orders cache:
  Key=(commerce-as,orders-rs-introspection,Orders,HMAC(T1))
  Result=active/authorized for Orders context

Payments cache:
  Key=(commerce-as,payments-rs-introspection,Payments,HMAC(T1))
  Result=MISS -> AS/caller policy -> reject wrong audience
~~~

**Do not use a global cache key HMAC(T1) and share the verified principal between two RSs**, because the AS may return different introspection responses per caller.

### C. User logout causes the AS to revoke T1

~~~text
10:00:00 Orders caches active T1 until 10:00:10.
10:00:03 User logout -> AS revoke T1.
10:00:04 AS fresh result inactive.
10:00:07 Orders cached hit may remain active.
10:00:10 Cache expires, new request rechecks -> inactive.
~~~

If logout requires every RS to block faster than 10 seconds, this cache policy **falls short** without event invalidation or fresh checks. Performance gains must be evaluated alongside security requirements.

### D. Payments refund needs fresher state than Orders GET

Payments handles refunds. If a token is compromised, allowing another 20 seconds of use can be very risky. The security team may choose:

~~~text
Orders GET:
  policy allows bounded positive cache.

Payments REFUND:
  policy requires fresh introspection and recent authorization check.
~~~

This is **sensitivity-based policy**, not “Payments is always better than Orders”. Cache benefits at Orders are still preserved even if Payments accepts higher AS cost.

### E. AS timeout while T1's cache is still valid

Orders has a verified entry with 4 seconds of TTL remaining. If policy permits cached decisions, hit requests can succeed without calling the AS. Requests with a new uncached token T2 → cannot be verified → fail closed.

**Do not allow T2 just because T1 was active.**

### F. AS timeout after T1's hard TTL expires

A request for T1 arrives after expiry; the AS is unavailable. Do not pull stale `active:true` from the cache to “save availability”. Return a dependency error per contract; do not create a new principal.

### G. One region retains an old introspection secret

The AS rotates the credential of `orders-rs-introspection`. Region A receives S2, while B still uses S1; B has cache HITs so it appears healthy. When the cache TTL expires, B starts hitting AS HTTP 401.

**Monitor AS caller auth separately and check every region**, not just cache hit ratio/HTTP success.

### H. Rolling deployment makes caches cold

Before rollout, 90% hits. When replacing 50 pods simultaneously, all new caches are empty. The AS must handle a **cold-start introspection burst**. Staggered deployments, AS capacity planning, bounded concurrency, and controlled warmup help reduce outage risk.

**Do not warm up by loading thousands of production raw tokens from logs or DBs into an unauthorized service.**

### I. Attacker sends one million random tokens

Negative cache for each token:

~~~text
fake-1, fake-2, ..., fake-1000000
~~~

The tokens do not repeat, so the hit ratio is near zero; the cache consumes memory. Rate limiting and AS-side abuse protections are needed rather than relying solely on negative caching.

### J. Cache stampede at the top of the hour

10,000 requests with the same token T1 arrive right as the entry expires. Without single-flight, huge numbers of duplicate AS calls occur. Per-instance single-flight reduces the storm; multi-pod bursts still require capacity planning.

### K. Invalidation arrives before an old response

The AS revokes T1 while an old introspection call is in-flight. The invalidation event is processed, but the old `active:true` response arrives afterward and writes back to the cache. This is stale resurrection; use policy generation/fencing or fresh revalidation before caching.

### L. Policy mapping changes to reduce permissions

The RS changes a rule: `orders.export` now also requires role `DATA_EXPORTER`. The shared cache holds a principal with the old authority `PERMISSION_EXPORT`. Without invalidation/routing through the new mapping, requests may still use old permissions until expiry.

**Do not merely deploy new code and assume a shared cache automatically understands the new policy.**

### M. An AS replica has not received the revocation yet

The cache expires, but the RS queries a stale AS replica returning `active:true`. It re-caches the old state for a full TTL, extending revocation lag longer than expected. AS consistency/replication tests and possibly authoritative reads for high-risk flows are needed.

### N. DPoP-bound token cached without checking request proof

AS response:

~~~json
{
  "active": true,
  "cnf": {"jkt": "key-thumbprint"}
}
~~~

If the RS caches `active:true` and skips the DPoP proof on subsequent requests, the bound token is downgraded to a plain Bearer token. Signature, method/URI, proof freshness/replay, and binding to `cnf.jkt` must be verified **on every request**, including cache HITs.

### O. Cache key lacks tenant context

The AS/RS uses different roles per tenant A/B, yet the cache key contains only the token. A higher-privileged result from tenant A gets applied to tenant B. Partition by trusted context/policy, or do not cache tenant-specific authorization decisions in the introspection cache.

### 21.2. Case study summary

| Issue | Does caching help? | Security requirement |
| --- | --- | --- |
| Many requests with the same token | Yes | Short positive TTL, correct scope/ACL |
| API latency dominated by AS RTT | Yes | Context checks on both HIT/MISS |
| AS QPS too high | Yes | AS HA/rate limits still needed |
| Few-second AS outage | Partially | Only valid cached results within TTL |
| Revocation needed under 2 seconds | Long cache makes it harder | Short/no-cache, invalidation, and AS consistency |
| Sensitive payment refund | Likely should not cache | Fresh validation/transaction ACL |
| Cross-RS token reuse | Must not cache indiscriminately | Context-separated keys |
| Random token flood | Negative cache helps little | Rate limiting, bounded memory |
| Role/tenant changes | Cache becomes stale easily | Policy generation/invalidation |

## 22. Unit and integration tests for introspection caching

### 22.1. Decoupling test logic from a real AS

For the `BoundedCachingIntrospector` class in Section 18, a fake delegate can be created:

~~~java
AtomicInteger calls = new AtomicInteger();

OpaqueTokenIntrospector delegate = token -> {
    calls.incrementAndGet();

    return new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "iss", "https://auth.example.com",
            "aud", List.of("https://api.example.com/orders"),
            "exp", now.plusSeconds(60)
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
    );
};
~~~

This is only a **stub returning an assumed-valid principal** to isolate cache behavior; it does not test RFC 7662 `active:false`. Integration tests must use a mock AS returning real HTTP responses.

### 22.2. Testing a reused token

~~~text
Given:
  clock = 2030-01-01T12:00:00Z
  maxTtl = 10 seconds
  exp = now + 60 seconds
  same trusted issuer, audience, caller and policy version

When:
  introspect("synthetic-T1") 3 times before hard TTL

Then:
  delegate call count = 1
  each call returns trusted principal with SCOPE_orders.read
  no raw token logged
~~~

Do not assume calling `principal.getName()` proves authorization on every order; only test the authentication cache.

### 22.3. Testing hard expiry

~~~text
Given:
  maxTtl=10s
  exp=now+60s

When:
  first introspect T1 at t0
  advance controllable clock to t0+11s
  introspect T1 again

Then:
  cache must not return stale entry
  delegate called again or test fails closed if AS unavailable
~~~

With Caffeine, library expiry uses an internal ticker based on monotonic nanoseconds. If a test advances only the app's `Clock` without advancing Caffeine's `Ticker`, you may receive an entry not yet evicted by the ticker; the example decorator has an **additional wall-clock hard-expiry check** to guard against this. The best tests control **both Clock and Ticker** when eviction needs to be proven, instead of using `Thread.sleep` which causes flaky tests.

### 22.4. Testing capping by `exp`

~~~text
Given:
  maxTtl=30s
  token exp = now+8s
  margin=2s

Expected:
  entry hard expiry <= now+6s
  introspect after now+6s must not return old principal
  token must never be accepted at or after actual exp
~~~

### 22.5. Testing inactive tokens and AS errors

~~~text
Mock AS responses:
  T_ACTIVE  -> HTTP 200 {"active": true, "exp": future, ...}
  T_REVOKED -> HTTP 200 {"active": false}
  AS_AUTH   -> HTTP 401 (bad RS introspection credential)
  AS_ERROR  -> HTTP 503
  AS_TIMEOUT -> network timeout

Assertions:
  T_ACTIVE: can cache verified principal
  T_REVOKED: no positive cache, no Authentication
  AS_AUTH: error category remains upstream caller failure
  AS_ERROR/TIMEOUT: no cache entry converted to active or inactive
  No raw token/basic secret in logs
~~~

### 22.6. Testing cache context separation

~~~text
Same token text T1

Orders context:
  issuer=AS, caller=orders-rs, audience=Orders

Payments context:
  issuer=AS, caller=payments-rs, audience=Payments

Expected:
  cache key differs
  Orders active principal cannot authorize Payments
~~~

### 22.7. Testing concurrency/single-flight

~~~text
Given:
  100 threads request T1 on cold local cache
  delegate uses controlled latch and counts invocations

When:
  release the latch after all load attempts start

Then:
  one delegate load per key in a single Caffeine cache instance
  all callers get same validated result
  no exception is cached as active
~~~

**Do not infer** that a single-JVM test proves only one AS call occurs across 100 pods. Testing distributed behavior requires a multi-instance/integration harness.

### 22.8. Testing revocation and invalidation races

~~~text
1. Start AS introspection T1, response active=true pending.
2. Commit revoke T1 at AS.
3. Send authenticated invalidation event to RS.
4. Release old active=true response.
5. Verify it does NOT repopulate positive cache.
6. Verify new request is rejected after authoritative recheck.
~~~

This is a **production design test**. The Java wrapper in Section 18 **does not yet implement a generation fence**, so this test will require additional logic. Do not advertise the sample code as supporting instant revocation until this case has been tested.

### 22.9. Testing security side effects

For POST refund/export with an invalid/expired/revoked token:

- The controller must not execute the protected action.
- No DB mutation or queue event may be created.
- No sensitive data may be returned in the error body.
- No token/AS Basic credential may be logged.
- The error category accurately reflects token-invalid, insufficient scope, or dependency outage.

Returning HTTP 401/403 while a **business side effect has already occurred** is still a severe bug.

## 23. Test matrix: performance and security must both PASS

| Test case | Input / condition | Expected result |
| --- | --- | --- |
| Cold cache | T1 never cached before | Calls validating delegate/AS |
| Warm cache | T1 repeated before TTL | Cache HIT, no second AS call |
| Same token many requests | 100 concurrent requests for T1 | Single-flight within 1 instance |
| Unique tokens | 100 unique tokens | No principal mix-up, bounded capacity |
| 0% hit scenario | One-time-use tokens | No assumed performance gain |
| High AS RTT | AS 100 ms but cache hit | Hit path independent of AS RTT |
| Target AS QPS | RS RPS and target hit ratio | Q_AS close to measurable target, not exceeding AS capacity |
| P95/P99 latency | Realistic mixed load | Measure miss tail latency, do not infer from average |
| Max entries | >30k token keys | Bounded eviction, no OOM |
| Token fingerprint | Inspect cache key | Contains no raw opaque token |
| Short HMAC key | HMAC key lacks entropy | Reject startup/config |
| HMAC rotation | Rotate fingerprint key | Safe cache MISS, no raw token reuse |
| HMAC key leakage | Secret manager/access/logs | Alert/rotate per incident policy |
| Per-context key | Orders vs Payments | Keys do not collide/reuse |
| Per-issuer key | AS-A/AS-B same token text | Do not share active principal |
| Per-tenant key | Tenant-bound introspection response | No reuse across tenants |
| Policy generation | v1 → v2 | Stale authorities invalidated/recomputed |
| Positive cache | active=true, policy PASS | Cache verified principal within hard TTL |
| Inactive token | active=false | Do not cache positive principal |
| Malformed active | `"active":"true"` | Contract test detects invalid Boolean |
| AS HTTP 200 malformed JSON | Cannot be parsed | No principal, no positive cache |
| AS HTTP 401 | Wrong RS caller credentials | Do not cache as inactive token |
| AS HTTP 403 | Caller lacks introspection rights | Fail closed |
| AS HTTP 429 | Rate limited | Backoff/rate limit, do not fail open |
| AS HTTP 500 | Upstream error | Do not cache negative state |
| AS timeout | No valid cache | Fail closed, availability error |
| AS timeout | Valid positive hit | Use only within policy/hard TTL |
| Hard TTL | Hit right before TTL then after TTL | No sliding-extend |
| Token exp close | exp-now < configured TTL | Effective TTL does not exceed exp-margin |
| Token exp passed | now >= exp | Reject even if cache still holds bytes |
| Exp field missing | Contract requires exp | Reject/no positive cache |
| Exp wrong type | String or number when delegate contract is `Instant` | Fail closed, do not cast arbitrarily |
| Clock skew | Clock advances/goes backward | Hard expiry check follows policy |
| TTL zero policy | High-risk no-cache | Do not create positive cache |
| Jitter | Many entries created simultaneously | Jitter only shortens TTL, never extends |
| Cache refresh race | Token revoked while load pending | Does not resurrect stale entry after invalidation |
| Duplicate invalidation events | Same revoke event repeated | Idempotent, grants no access |
| Missing event | Offline pod reconnects | Event replay/fallback expiry per SLO |
| Event reordered | Old active event after revoke | Generation/sequence prevents resurrection |
| AS replica stale | AS A inactive, B active | Fails/revalidates per consistency design |
| Revocation SLO | Revoke at AS, requests across pods | Measure lag and do not exceed target |
| Role removed | Cached principal contains role | Correct permission invalidation/reevaluation |
| Scope changed | Old granted scope still cached | Cache state/policy contract remains correct |
| DPoP token cache hit | No valid per-request proof | Deny, do not reuse old proof |
| mTLS token cache hit | TLS cert mismatch | Deny |
| Wrong audience | Payments token at Orders | Deny even if cached active |
| Wrong issuer | Untrusted issuer with same token text | Deny |
| Missing ACL | User-42 requests order of user-99 | Deny, cache does not bypass ACL |
| Cross-RS shared cache | Shared Redis value context mismatch | Deny |
| Redis unavailable | Local L1 miss, shared cache outage | Delegate to AS or fail closed per policy |
| Local cache unavailable | Cache implementation error | Do not issue fake Authentication |
| Cold deploy burst | New pods all MISS | Bounded AS QPS, controlled rollout |
| Invalid token flood | Million unique fake tokens | Memory/rate bounded; no false active |
| Secret rotation | Old RS secret vs AS | Monitoring detects caller-auth failure |
| No token leakage | Logs/metrics/HTTP error | Contains no raw token or credentials |
| Stale principal in heap dump | Cache memory inspection | Access/retention restrictions |
| Cache policy disabled | Payment API risk policy | Fresh validation every request |
| Security fix rollout | Policy generation advanced | Old decision never grants rights post-fence |
| Business side effect | Failed token to POST export | No DB/job/payment mutation |

### 23.1. Measure test results against goals, not just “HTTP 200 pass”

A good test report states:

~~~text
AS QPS before/after
RS latency p50/p95/p99
cache hit/miss/evictions
token reuse distribution
revocation propagation p95/p99/max
AS caller-auth error rate
cache stale incidents
memory footprint/GC impact
wrong-audience/issuer rejections
negative security tests
~~~

**Do not test using raw production tokens in log/HAR files.** Use a mock AS/test tokens or a sandbox AS with dedicated registration, and scrub Basic headers and form bodies.

## 24. Production checklist: why cache and when not to enable it

### 24.1. Justifying economic/technical value

1. **AS QPS:** Were introspection calls/second measured before caching?
2. **Token reuse:** Is there evidence of multiple requests repeating the same token within the TTL?
3. **Hit ratio:** Is there a realistic estimate across pods/regions, not just a single-token benchmark?
4. **Latency:** Is AS RTT confirmed to be on the critical path?
5. **Tail latency:** Were p95/p99 measured during bursts/misses/outages?
6. **AS capacity:** Have AS token store/DB/policy dependencies been evaluated?
7. **Cost:** Was memory/cache ops compared against saved network/AS calls?
8. **Alternatives:** Have AS optimization, connection pooling, token lifespan, no caching, or an appropriate JWT architecture been considered?

### 24.2. TTL policy and token validity

9. **Positive only after validation:** Does the cache store only principals verified as `active:true`?
10. **Issuer:** Is expected issuer taken from trusted config, not from the request?
11. **Audience:** Is the token restricted to the right RS/resource?
12. **Scope:** Does caching avoid skipping per-endpoint `SCOPE_*` checks?
13. **Hard TTL:** Is unbounded sliding-extend avoided?
14. **Token exp:** Does absolute TTL never exceed `exp` (RFC 7662)?
15. **Missing exp:** Is there a field contract or no caching?
16. **Clock:** Are NumericDate/Instant interpreted properly with a clock margin?
17. **Risk:** Do high-risk endpoints have a sufficiently strict freshness policy/no-cache if needed?
18. **Negative caching:** If enabled, are TTL/size/rate bounded?
19. **Error category:** Are AS HTTP 401/5xx/timeouts prevented from being cached as inactive tokens?

### 24.3. Key/value security

20. **Raw token:** Is raw token text kept out of Redis/cache/log keys?
21. **HMAC:** Does the fingerprint use a dedicated secret rather than reusing the AS introspection client secret?
22. **Context:** Does the key include issuer, RS caller, expected audience, and tenant/policy where appropriate?
23. **Value minimization:** Does principal metadata contain only necessary data?
24. **Privacy:** Have retention, backups, heap dumps, and access controls been reviewed?
25. **Encryption:** Is cache data-in-transit/at-rest encrypted per policy?
26. **Multi-AS:** Are principals prevented from being reused across issuers and namespaces?
27. **Multi-RS:** Is Orders metadata prevented from being reused in Payments?
28. **Policy generation:** Is there invalidation/versioning when authority mapping changes?
29. **Cache integrity:** Are untrusted processes prevented from writing positive decisions?

### 24.4. Revocation and invalidation

30. **Revocation SLO:** Is there a quantitative target measured by multi-region tests?
31. **AS consistency:** Do AS replicas reflect revocations quickly enough?
32. **Push invalidation:** Are events authenticated, durable, and ordered/idempotent?
33. **In-flight race:** Is there a generation fence against stale resurrection if push events are used?
34. **Role changes:** Is there an invalidation plan when roles/tenant memberships are revoked?
35. **TTL max:** Does it stay within the risk window if an invalidation event is lost?
36. **Token lifetime:** Is a token prevented from coming back to life after exp/revoke?
37. **Proof-of-possession:** Are DPoP/mTLS proofs verified on every request including cache HITs?
38. **Business ACL:** Does authentication caching avoid bypassing resource/tenant ownership?

### 24.5. Reliability and concurrency

39. **Max cache size:** Is there bounded memory and eviction monitoring?
40. **Single-flight:** Are concurrent same-key misses prevented from multiplying AS QPS beyond capacity?
41. **Cold start:** Is there a load-storm plan for multi-pod deployments?
42. **TTL jitter:** If used, does jitter only shorten TTL without breaking security bounds?
43. **AS timeout:** Are there finite deadlines and connection pools?
44. **Retries:** Are retries bounded per error type without infinitely retrying AS HTTP 401?
45. **Rate limiting:** Is random-token abuse prevented?
46. **Cache outage:** Are Redis/local failures prevented from turning into allow-all?
47. **No stale rescue:** Are entries past hard TTL blocked from use during AS outages?
48. **Observability:** Are metrics for hit/miss/AS status/revocation lag separated?
49. **Runbook:** Is there a controlled procedure to disable caching if permission leakage is detected?
50. **Change control:** Do TTL, policy, key rotation, invalidation, and Spring Security upgrades have regression tests?

## 25. Decision process for enabling introspection caching

A decision tree to use before deployment:

~~~mermaid
flowchart TD
    START["Resource Server dùng introspection?"] -->|Không| N["Không cần introspection cache"]
    START -->|Có| NEED{"AS calls/latency là vấn đề đã đo?"}
    NEED -->|Không| WATCH["Đo baseline, chưa tối ưu quá sớm"]
    NEED -->|Có| RISK{"Action/token có yêu cầu revoke gần tức thì?"}
    RISK -->|Có| SEC["No-cache hoặc very-short TTL + proven invalidation"]
    RISK -->|Không| CONTRACT{"Có exp/issuer/audience contract đáng tin?"}
    CONTRACT -->|Không| FIX["Sửa AS-RS contract trước khi positive cache"]
    CONTRACT -->|Có| PILOT["Pilot local bounded positive cache"]
    PILOT --> TEST["Đo AS QPS, P95, revoke lag, negative tests"]
    TEST --> PASS{"Hiệu năng đạt & security SLO đạt?"}
    PASS -->|Có| PROD["Rollout canary + observability"]
    PASS -->|Không| REVISE["Giảm TTL, invalidate, tăng AS capacity hoặc tắt cache"]
~~~

### 25.1. Alternative comparison table

| Option | Advantages | Trade-off |
| --- | --- | --- |
| **Introspect every request** | State closest to AS, simple freshness | Costs network/AS QPS, depends on AS |
| **Introspection positive cache** | Reduces calls/latency, absorbs short outages | Revoke/role changes have a stale window |
| **Self-verifying JWT access token** | No AS call per request if signature/claims valid | Instant revocation is hard, key/claim validation is complex |
| **Short-lived token** | Limits abuse window | Token refresh/issuance increases and does not replace revocation |
| **Push revoke invalidation** | Reduces lag if events are guaranteed | Event integrity/ordering/reliability/races are complex |
| **Upgraded AS capacity/HA** | Increases ability to introspect fresh on every request | Infrastructure cost and system dependencies |

**Opaque and JWT are verification formats/semantics, while caching is a complementary choice.** A JWT can be introspected under RFC 7662, and a JWT offline flow can cache JWKS/verification artifacts; those caches **are not the same as** a positive introspection decision cache.

### 25.2. Pre-review design check question

> If a user's permissions are revoked right now, exactly when and by what mechanism do all Resource Servers stop accepting their token?

If the answer is only “we cache for 5 minutes to be fast”, the security policy is insufficient. You must be able to state the max TTL, event propagation, AS replication, error behavior, tests, and remaining limitations.

## 26. Conclusion: cache to reduce repeated verification, not to extend permissions

**Why is introspection caching needed?** Because the same opaque access token may be verified by an RS dozens or hundreds of times in a short period. Without caching, every request can cost a network trip to the AS, increasing latency, AS QPS, database load, and reliance on the connection path. **A bounded positive cache** lets you reuse a verified token decision within an allowed time window.

Yet the cache is also part of the **access control system**. It can keep `active:true` when a token is already revoked, retain old roles/scopes, mix up contexts across Resource Servers, or let a token live past `exp` if poorly designed.

Key takeaways:

1. **Load reduction can be estimated:** `AS QPS ≈ RPS × (1 − hit ratio)` is an initial estimate, not a benchmark and not proof of security.
2. **Measure tail latency too:** Fast hits can lower the average, but misses and outages still determine p95/p99; single-flight and bounded retries are needed.
3. **Hard TTL is a security boundary:** RFC 7662 forbids caching a response past `exp`; do not sliding-extend permissions indefinitely.
4. **Cache the right context:** issuer, authenticated RS caller, audience, tenant/policy generation, and HMAC token fingerprint; do not store raw Bearer tokens as keys.
5. **Distinguish outcomes:** Verified positive, legitimate inactive negative, and AS 401/5xx/timeouts are separate paths; do not cache exceptions as decisions.
6. **Revocation needs an SLO:** cache staleness may be acceptable on some endpoints but is insufficient for refund/admin; event invalidation must guard against races/stale resurrection.
7. **Does not replace authorization:** Caching a principal does not skip scope, DPoP/mTLS proof, tenant/record ACLs, or dynamic policies.
8. **Fail closed:** Without a still-valid verification result, do not grant Authentication, even if the AS is unavailable.

Safe path:

~~~text
Incoming opaque Bearer token
   -> Trusted context + HMAC fingerprint
   -> Positive cache HIT and hard TTL/exp/context valid?
        YES: verified principal
        NO: trusted AS introspection + token policy validation
              -> optionally cache positive with bounded hard TTL
   -> Per-request sender proof checks if bound
   -> Scope/route authorization
   -> Tenant/resource/business ACL
   -> Allow or deny with sanitized audit
~~~

**Caching should be enabled for measurable benefits, with accepted and tested staleness risk**, not merely because latency looks high. In a secure design, every permitted request must have **still-valid verification evidence belonging to the right resource context**.

## Standards and references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Section 2 response and Section 4 analyzing performance/security trade-offs of caching; **MUST NOT** cache past `exp`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation, propagation delay, and security context.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, OAuth roles, client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport, invalid token/insufficient scope challenges.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound token validation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): request proof validation and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token theft, security trade-offs, and defense-in-depth.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, default auth flow, and custom introspectors.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface contract.
- [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector`, WebFlux.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): runtime configuration and secret management.
- [Caffeine — Javadoc, Expiry and Caffeine builder](https://javadoc.io/doc/com.github.ben-manes.caffeine/caffeine): `Expiry` API, variable expiration, `maximumSize`, synchronous cache.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): token authentication caching does not replace business object authorization.
