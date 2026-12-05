# Caching Inactive Responses

**Chapter:** Introspection caching  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

When a Resource Server (RS) receives an **opaque access token**, it usually cannot inspect the token string itself to determine whether the token is still valid, has been revoked, belongs to which audience, or has what scopes. The RS sends a **token introspection** request to the Authorization Server (AS) according to **RFC 7662**. A `{"active": false}` response indicates that the AS **does not recognize the token as active in the context of the introspecting party at the time of the response**.

**Caching inactive responses** (or *negative caching*) means **temporarily and boundedly** storing the `active:false` conclusion so that subsequent checks for the **same token in the same trust context** do not repeatedly call the AS. This approach can reduce load when a Client accidentally sends an invalidated token or an attacker fires a burst of repeated requests with an invalid token. However, **a negative cache is not a permanent token revocation list**. A currently inactive token may become active later due to `nbf`, newly issued token synchronization lag, or specific AS rules; caching it incorrectly will cause **false denials**, break availability, and even create a state-leakage channel.

This lesson designs a negative cache from the **RFC 7662 response contract** to **Spring Security `OpaqueTokenIntrospector`** in practice: properly classifying `active:false` versus infrastructure errors, choosing a small TTL or disabling the cache, respecting `Cache-Control`, isolating caches by issuer/RS/tenant/audience, protecting keys with HMAC, preventing cache-exhaustion DoS, handling races, and writing tests. Connections to **JWT, scope, expiration, revocation, positive caching, timeout, fail-closed, and sender-constrained tokens** are placed at the proper trust boundaries.

> **Scope:** OAuth 2.0 Token Introspection (**RFC 7662**), Spring Security **Servlet Resource Server 6.5+/7.x**, Java 17+. The code examples illustrate a small-scale local cache using Caffeine; a production HTTP adapter must check the JSON schema, introspection caller permissions, cache-control headers, and the AS contract. There is no rule stating that **every `active:false` response may be cached** or that **Spring Security enables negative caching by default**.

## 1. What is negative caching? How does it differ from positive caching?

Suppose a Client sends the same invalid token multiple times:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_INVALID_TOKEN
```

The RS calls the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opa_DEMO_INVALID_TOKEN&token_type_hint=access_token
```

The AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

If the AS–RS policy **allows storing for a very short window**, the RS can record a safe marker:

```text
cache key: HMAC(secret, trusted_namespace || token)
cache value: INACTIVE
expires: monotonic_now + permitted_negative_ttl
```

When a subsequent request with the **same token and same context** hits the negative cache, the RS **rejects the credential** without calling the AS again. Once the marker's TTL expires, the RS must **introspect again** if it needs to know the current state.

| Aspect | Positive cache | Negative cache |
|---|---|---|
| What is stored | Conclusion `active:true` along with necessary metadata. | Marker `active:false`, usually **without needing PII or claims**. |
| Impact when stale | May **allow** an expired/revoked token. | May **reject** a token that later became active. |
| TTL relative to `exp` | Must not exceed token expiration and freshness policy. | Usually **no reliable `exp`** from an inactive response to derive TTL. |
| Privacy contract | Store only metadata needed by the RS. | Do not store `username`/`sub` or invalidation reason if not disclosed by the AS. |
| Load risk | Positive cache reduces calls from valid tokens. | Negative cache helps when the **same invalid token repeats**, while random token guessing can fill up the cache. |
| On AS timeout | Do not turn errors into success; use unexpired entries only if permitted. | **Do not create a negative entry from a timeout**. |

**Negative caching is a performance optimization with freshness/availability risks**, not a mandatory OAuth 2.0 requirement. **The safest default without an AS–RS contract is not to cache inactive responses.**

## 2. RFC 7662: the exact meaning of `active:false`

According to RFC 7662, **`active` is a required Boolean field** in a valid introspection response. Information such as `scope`, `sub`, `aud`, `exp`, `client_id`, `iss`, etc. is generally **optional** and depends on the permissions the AS grants to the querying party.

### Active token

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "ord_sub_abc",
  "client_id": "orders-web",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

### Inactive token

```json
{
  "active": false
}
```

An `active:false` response **does not disclose the specific reason**. The AS may return this because the token does not exist, has expired, has been revoked, is not yet valid, or the querying party **is not authorized to receive token information**. The RS must not assume the token is definitely "permanently revoked" and cache it indefinitely.

### AS HTTP 200 does not imply a valid credential

The AS can process an introspection request successfully and return HTTP 200 while the body still contains `active:false`. Conversely, an AS returning HTTP 401 due to an invalid **RS credential** is an **RS→AS authentication** error, not a conclusion that the Client's token is `active:false`.

| Outcome | Evidence received by the RS | Is it a negative-cache candidate? |
|---|---|---|
| HTTP 200 + `{"active":false}` valid schema, from a trusted AS. | **Conclusion that the token is not active** at that time/for that caller. | **Possibly**, if AS policy and HTTP cache directives permit. |
| HTTP 200 + `{"active":true,...}`. | Token is active at introspection time. | **No**; belongs to the positive path, must validate audience/scope. |
| HTTP 200 + `{"active":"false"}`. | Invalid schema (string instead of Boolean). | **No**; protocol error, fail closed. |
| HTTP 200 + body missing `active`. | Contract violation. | **No**. |
| AS HTTP 401/403. | Wrong RS credential/authorization or request rejected. | **No**. |
| AS HTTP 429. | Rate limit/throttling. | **No**. |
| AS HTTP 5xx. | AS or dependency unavailable. | **No**. |
| DNS/TLS/connect/read timeout. | No trustworthy token decision. | **No**. |
| Proxy returns HTML/JSON error, truncated response. | No valid introspection body. | **No**. |
| Local audience validation fails with `active:true`. | Token may be active but **not intended for this RS**. | **Should not** be cached as global `active:false`; it is an audience policy denial. |

**Dangerous pitfall:** A `BadOpaqueTokenException` in Spring Security **does not by itself prove the AS actually returned `active:false`** if the exception could come from an audience/tenant checking decorator, a custom converter, or a metadata error. Only create a negative entry at a **boundary where the AS outcome is definitively classified**, do not catch every `AuthenticationException` indiscriminately.

## 3. Processing flows without cache and with negative cache

### Without negative caching

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer A (invalid)
    RS->>AS: POST /introspect token=A
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
    C->>RS: Retry same A
    RS->>AS: POST /introspect token=A
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

### Controlled negative caching

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant N as Negative Cache
    participant AS as Authorization Server
    C->>RS: Bearer A
    RS->>N: lookup(key(A, trusted_context))
    N-->>RS: MISS
    RS->>AS: POST /introspect token=A
    AS-->>RS: active=false; cache permitted
    RS->>N: put INACTIVE with short TTL
    RS-->>C: 401 invalid_token
    C->>RS: Retry A before TTL
    RS->>N: lookup(key(A, same_context))
    N-->>RS: HIT: INACTIVE
    RS-->>C: 401 invalid_token
    Note over RS,N: Khi TTL hết, phải kiểm AS lại
```

**A cache HIT is not equivalent to a fresh AS verification.** Metrics `lastVerifiedAt` and `cacheValidUntil` must reflect real timestamps, rather than updating `lastVerifiedAt` on every hit.

## 4. Why do people want to cache inactive responses?

### Scenario A: Client repeatedly uses an expired token

A mobile Client encounters a refresh error and keeps sending `Authorization: Bearer A` hundreds of times. Each request to the RS can trigger an introspection call, causing unnecessary load. A very short negative cache TTL can avoid repeating AS checks for the **same token**.

### Scenario B: A revoked token is replayed

A Client logs out but has an old request queue, or an attacker holds a copy of the raw token. The AS has already returned `active:false`; negative caching helps quickly reject repeated requests within an **approved window**.

### Scenario C: Load spikes or bot token probing

An attacker can repeatedly send a single invalid token. Negative caching reduces remote calls **if the token is identical**; however, if the attacker sends **millions of distinct random strings**, each string is a miss and a new cache entry candidate.

| Traffic pattern | Is negative caching helpful? | Additional measures needed |
|---|---|---|
| Same expired token sent 1,000 times. | **Can** significantly reduce introspection calls. | Rate limit the Client, fix refresh logic. |
| 1,000 distinct random tokens. | Almost **no**, hit rate near 0. | Rate limit, quota, bulkhead, pool cap, skip insert when full. |
| Request retries due to AS timeout. | **No**, because timeouts must not be cached as inactive. | Timeout budget, circuit breaker, dependency error classification. |
| Newly issued token with replica lag. | **Harmful** if cached false for too long. | Short/zero TTL, issuer consistency, and instrumentation. |
| Invalid RS introspection credential. | **No**; not an inactive token. | Alert/configuration fix, never cache false. |

**Question before enabling:** Is the proportion of requests using the **same repeated inactive token** high? If not, negative caching may consume memory without significantly reducing AS costs.

## 5. Reasons `active:false` can change over time

Do not treat the inactive state as an immutable law for every AS. Real-world scenarios:

1. **Future `nbf`:** the token is not yet valid at `T0`, but may become active at `T1` once past `nbf`.
2. **Issuance replication lag:** the AS primary has issued the token, but the introspection replica has not seen the record yet, so it temporarily returns false.
3. **Grant/Client policy changes:** internal systems may have mechanisms to lock/re-enable grants or policies that affect active status.
4. **Introspection authorization context:** RS A is not permitted to inspect the token so it receives false; RS B has permission and receives active metadata.
5. **Audience/tenant routing changes:** the token is recognized by the AS in another trusted context; a shared key could cause a false response to be misapplied.
6. **Deployment migration / token-store restore:** unsynchronized rollouts can cause temporary false negatives in one region.
7. **Token string reuse:** in a flawed system design, an old token might be reissued with the same string — **do not design relying on token reuse**, though tests help detect violations.

### False negative timeline due to replication lag

```text
T0: AS primary phát token A -> trả A cho Client.
T0+20ms: Client gọi RS ở region B.
T0+30ms: AS introspection replica B chưa thấy A -> active=false.
T0+35ms: RS cache INACTIVE(A) trong 30 giây.
T0+80ms: Replica B đã nhận token A -> active=true.
T0+100ms: Client retry A, RS cache hit -> vẫn từ chối.
...
T0+30s: Cache hết TTL, RS hỏi AS lại -> active=true.
```

In this example, the AS only lagged by **50ms**, yet the negative cache turned a transient error into **30 seconds of lost access** for a valid token. Therefore, **the TTL for inactive responses typically needs to be much shorter than the positive TTL**, or 0 when consistency is not yet guaranteed.

### User-visible consequences

- Login just succeeded, yet the API continuously returns 401.
- The Client thinks the token is invalid and refreshes/re-logins repeatedly, overloading the AS further.
- RS nodes have different caches, so users encounter unstable 401/200 responses.
- One region becomes "stuck inactive" longer than the AS replication delay.

**Do not fix this by returning `active:true` on a cache miss.** The right approach is to measure consistency, manage TTLs, and query the AS authoritatively for active status.

## 6. Revoked and expired tokens: why still not cache indefinitely?

A revoked or expired token **usually** does not return to active under standard policies, but an RFC 7662 response only tells the RS `active:false` and **is not required to state the reason**. If the AS does not provide a distinction, the RS cannot know whether that entry is terminal or temporary.

Even if the AS indicates "revoked" in an authorized extension, the cache still needs to consider:

- Is the token guaranteed **never to be reissued with the same opaque value**?
- Does the AS have grant/Client restoration rules or policy changes that affect active status?
- Does the response have `Cache-Control: no-store` or a specific maximum cache lifetime?
- For which RS/audience is the introspection caller permitted to use that information?
- Are there privacy/data-deletion or retention requirements for cache markers?

**Do not use the positive cache TTL or token `exp` to derive the negative TTL** because an inactive response may **lack `exp`**. The marker's TTL must be decided by **an independent freshness contract**.

## 7. TTL selection rules: short, bounded, or no caching

A conservative design formula:

```text
if NOT trusted_AS_response_active_false:
    do_not_negative_cache()

if HTTP_Cache_Control_no_store OR policy_forbids_cache:
    do_not_negative_cache()

if no_explicit_AS_RS_freshness_contract:
    do_not_negative_cache()

negative_ttl = min(
    local_negative_ttl_cap,
    AS_allowed_negative_ttl,
    consistency_freshness_budget
)

if negative_ttl <= 0:
    do_not_negative_cache()
```

The variables `local_negative_ttl_cap`, `AS_allowed_negative_ttl`, and `consistency_freshness_budget` are **system-defined limits**, **not** mandatory RFC 7662 JSON fields. Consider `max-age` and other HTTP directives per the AS contract if present.

### Illustrative arithmetic example

```text
Local maximum negative TTL:          3 seconds
AS permits caching for at most:      2 seconds
Measured issuance consistency SLA:  500 milliseconds

Effective negative TTL:
    min(3s, 2s, 0.5s) = 0.5s
```

The numbers above **are not a universal best practice**. If the AS does not guarantee that the inactive state remains stable for at least 500ms, or if the AS enforces `no-store`, the result is **do not cache**. The "2 seconds" value in this lesson is merely a **learning fixture**, not a recommended production configuration for all services.

### Comparing negative TTL with positive TTL

```text
Positive:
    cap by token exp, AS policy, revocation freshness, no-store.
    Main risk if stale: unauthorized access.

Negative:
    cap by AS permission, consistency/future activation budget, no-store.
    Main risk if stale: valid token denied.
```

**Do not set the TTL using `expires_in` from the token issuance response** or `exp` when looking at an `{"active":false}` lacking corresponding metadata.

## 8. `Cache-Control` and the AS–RS contract

Introspection responses may include HTTP cache directives, for example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

`no-store` directs **not storing the response**. For an application cache derived from the response, the safe policy is **not to store derived inactive markers either** if the intent is to prevent retaining a conclusion the AS forbids caching. Do not simply "discard the body but store the boolean active:false" and claim compliance.

### Four policy scenarios

| AS response/policy | Recommended behavior |
|---|---|
| `Cache-Control: no-store` | **Do not negative-cache** the response or any marker derived from it. |
| AS forbids caching in docs/contract even if the header is absent. | **Do not negative-cache**. |
| AS permits at most 1 second, local cap is 3 seconds. | TTL **at most 1 second**, still subject to the consistency budget. |
| Unclear whether AS permits caching inactive responses. | **Disable negative cache by default**. |

**Important for Spring Security:** `OpaqueTokenIntrospector.introspect(String)` typically returns a **principal** or throws an exception; this interface **does not return raw HTTP response headers** to the caller. A wrapper that merely catches `BadOpaqueTokenException` cannot know on its own whether the AS sent `no-store`. If policy-compliant negative caching is needed, you must design an **adapter at the HTTP introspection layer** or have a sufficiently explicit AS contract enforced at the transport layer.

### HTTP cache vs. application cache

Do not confuse:

- Reverse proxy/shared cache inspecting HTTP introspection responses.
- Local in-memory cache on the RS.
- Distributed Redis/Memcached storing markers.
- Caching inside the AS/Token Store.

These layers have different **trust boundaries** and permissions to view responses. A proxy using a cache key consisting only of the `/introspect` URI while ignoring the body/token or caller credentials can **return the wrong status across tokens or RSes** — a critical bug. **Do not rely on a shared HTTP cache** unless cache keys, auth handling, and directives are guaranteed.

## 9. Negative cache keys: not just the raw token

An `active:false` conclusion may depend on **who queries the AS**. A proper key needs to bind the **token and the trust context**:

```text
key = HMAC-SHA256(
    cache_secret,
    encode(
      AS_or_issuer_id,
      resource_server_id,
      introspection_caller_identity,
      audience_or_resource_context,
      trusted_tenant_namespace,
      token_kind_if_semantically_required,
      policy_version,
      raw_token
    )
)
```

### Why is a namespace needed?

| Component | What could happen if omitted? |
|---|---|
| AS/issuer | A token queried at AS A receives false, causing the RS to reject a token with the same string that is valid at AS B. |
| Introspection client/RS identity | AS returns false because RS A lacks permission, and RS B shares the cache and wrongly rejects it. |
| Audience/resource policy | False for API A is misapplied to B, or cached data does not belong to the target route. |
| Tenant boundary | Cross-tenant caching causes denial or leaks metadata via correlation. |
| Policy version | Audience/scope/tenant rules change, yet old markers remain invalidly effective. |
| Raw token | Fails to distinguish different credentials. |

**Only include context from a trusted source in the namespace.** Do not take `issuer`, `tenant_id`, or `audience` directly from self-declared Client headers and use them as the basis for AS routing or authorization.

### Is `token_type_hint` needed in the key?

Under RFC 7662, `token_type_hint` is a **hint**, not proof of token kind. If a compliant AS ignores the hint when necessary and the conclusion has the same semantics, the key does not necessarily need the hint. If the system has a **specific profile/endpoint contract** where results differ by token kind/caller, the key must reflect the **context that actually has an effect**, without trusting an arbitrary hint as verified evidence.

## 10. Do not put raw bearer tokens into Redis keys or logs

An opaque access token is still a **bearer credential**: anyone possessing the token can try using it until it expires or is revoked. If Redis keys, metrics, traces, or logs record raw tokens, the cache can become a new source of secret leakage.

### Key representation options

| Representation | Impact |
|---|---|
| Raw token string. | **Should not** be stored as readable keys/labels in logs, metrics, or exports. |
| Unkeyed `SHA-256(token)`. | Reduces direct exposure, but low-entropy/predictable tokens can be guessed offline; does not guarantee hiding the source. |
| **`HMAC-SHA256(secret, context || token)`**. | Keyed lookup tag hard to verify offline without the cache secret; better suited to avoid exposing tokens in keys. |
| Random cache entry ID unattached to token. | Does not support stable lookup unless a separate mapping is maintained and protected. |

### Requirements when using HMAC

1. The HMAC key must be generated with sufficient randomness and stored in a **Secret Manager/KMS**.
2. Use **framing/length-prefix encoding** to prevent collisions from concatenating unseparated fields.
3. Do not put the HMAC key or raw token into exceptions/logs.
4. Plan for **key rotation**: cache entries under old keys cannot be looked up with the new key; flushing the cache/starting a new namespace version is usually acceptable.
5. An HMAC tag does not replace authorization checking scope/audience; it is only a lookup key.
6. Protect the Redis/cache service with TLS, ACLs, and appropriate encryption; **expire TTLs and delete data** per retention policy.

**No hash makes a token leaked outside the cache harmless.** The original token secret must be protected in HTTP headers, introspection POST bodies, memory dumps, and telemetry.

## 11. Do not cache errors: classify at the right layer

A common anti-pattern:

```text
try:
    introspect(token)
catch (any exception):
    cache.put(token, INACTIVE, ttl=10min)
    deny()
```

**Wrong:** an AS outage or TLS error is turned into "token inactive" held for up to 10 minutes; even after the AS recovers, valid users remain locked out in the negative cache.

### Classify outcomes into separate classes

```text
Trusted introspection outcome
  |
  +-- ACTIVE
  |     -> Principal / positive validation path
  |
  +-- INACTIVE (HTTP 200, strict boolean active:false)
  |     -> Deny token
  |     -> Optional short negative cache if explicitly permitted
  |
  +-- AS_AUTH_ERROR (401/403)
  |     -> Dependency/configuration error
  |     -> Never negative-cache token
  |
  +-- AS_RATE_LIMITED (429)
  |     -> Dependency throttling/backoff
  |     -> Never negative-cache token
  |
  +-- AS_UNAVAILABLE (timeout/network/5xx)
  |     -> Fail closed without untrusted state
  |     -> Never negative-cache token
  |
  +-- PROTOCOL_ERROR (malformed JSON or missing active)
        -> Fail closed, surface integration error
        -> Never negative-cache token
```

**Safe way to implement:** at the HTTP adapter layer, distinguish strict `active:false` from a **trusted AS response**, transport errors, and policy errors; only then decide whether to cache a marker. An `OpaqueTokenIntrospector` decorator wrapping all validators may **no longer have enough semantics** to cache properly.

### Do not classify a `401` from the RS as a negative response from the AS

An HTTP 401 that the **Resource Server returns to the Client** can result from an invalid token, missing bearer token, malformed header, or policy. Only the **authenticated introspection HTTP response body from the AS** is the source of `active:false` for a negative-cache decision. **Do not cache all API 401s by token**.

## 12. Cache key cardinality and DoS

Opaque tokens are designed with high entropy. An attacker can send **a different token on every request**, leading to:

```text
1,000 HTTP requests/second
1,000 different fake tokens/second
AS responds active=false
Negative cache attempts 1,000 inserts/second
```

If each entry holds 256 bytes of metadata + overhead (just an example), an unbounded cache can consume massive memory. The risk is not just RAM:

- GC/CPU pressure for HMAC, allocations, and eviction.
- Cache hit rate near 0 while every request still calls the AS.
- Eviction of the **useful positive cache** if sharing a budget.
- Higher Redis network traffic from writing negative entries for one-off tokens.
- Cache miss storms while the AS endures token guessing.

### Mandatory measures if enabling negative caching

1. Explicit **maximum entries / memory weight**, short TTL, and automatic eviction.
2. **Separate budgets** for positive and negative caches so token guessing does not evict valid entries.
3. **Rate limit** by credential source/client/IP/network policy before or alongside introspection, preventing the AS from being used as a token oracle.
4. **Bulkhead/concurrency cap** and bounded queue for HTTP introspection.
5. **Do not cache all API 401s**, only AS strict inactive.
6. **Monitor hit rate and unique keys inserted/sec**; disable negative caching if write-amplification outweighs benefits.
7. An **admission policy** caching only after a token repeats can be used, but the extra state to store must be measured and protected against attacker abuse.

**Do not treat negative caching as the primary defense against token guessing.** It works best when **invalid tokens repeat**, not when an attacker sends unlimited random tokens.

## 13. Single-flight, cache stampede, and concurrency

Even if all requests use **one** invalid token, if they arrive simultaneously on a cache miss:

```text
Request 1: cache MISS -> call AS
Request 2: cache MISS -> call AS
Request 3: cache MISS -> call AS
...
Request 200: cache MISS -> call AS

AS replies inactive after 200ms.
All 200 requests have already generated remote calls.
```

Negative caching **alone does not prevent a stampede before the first entry appears**.

### Per-key single-flight

```text
key = HMAC(context, token)

if negative_cache.contains(key):
    deny
else:
    join_or_create_one_inflight_introspection(key)
    wait_with_deadline()
    if AS says trusted active:false and cache_allowed:
        insert_short_negative_marker(key)
    else if AS says active:true:
        validate_token_and_return_principal()
    else:
        propagate_dependency_error()
```

**Be careful with single-flight on active results:** In architectures where the AS returns different metadata per Resource Server, do not share in-flight keys across different RSes/tenants/audiences. And with **per-request sender binding** (DPoP/mTLS), **introspection metadata** may be shared, but the **proof validation conclusion** from a previous request must **not** be shared.

### Deadlines and cleanup

- Requests joining single-flight must have their **own deadline**; do not wait indefinitely on the leader.
- When the leader times out or the AS errors, **remove the in-flight entry** so later retries are possible; **do not** store errors as inactive.
- Prevent an attacker-controlled token from keeping a leader alive indefinitely or creating global lock contention.
- If the cache is down, do not use a "fake negative result" to mask the error; either call the AS with a bulkhead or fail closed per dependency policy.

## 14. Race conditions between cache and AS

Concurrent requests can produce results at different timestamps:

```text
T0: Request A introspect token X -> AS replica 1 trả inactive.
T1: Replica 2 đã thấy token X newly issued -> active.
T2: Request B introspect X -> active.
T3: Kết quả A đến muộn và ghi negative cache.
T4: Request C nhận negative-cache hit -> 401 dù token active.
```

**An older negative marker must not override newer active evidence**, if the system has a reliable versioning/ordering mechanism to distinguish them. Several options:

- Very short or **zero** TTL when the AS state can transition from false→true.
- **Single-flight per token/context** to reduce conflicting outcomes within the same window.
- Upon seeing **verified active**, invalidate the corresponding negative marker before letting the request proceed.
- If the AS has an authenticated **monotonic version/generation** and the contract allows, attach the version to cache updates using compare-and-set.
- For distributed caches, use transactions/CAS or policies preventing **late stale writes**; test races across multiple nodes.

**Do not resolve this by "always preferring active" regardless of time:** a token can be revoked later. When positive/negative results compete, clear **temporal ordering and authority** are needed, rather than setting a default choice that could fail open.

## 15. Isolating multi-tenant, multi-AS, and multiple Resource Servers

In distributed systems:

```text
Issuer A / Tenant A --- orders-api --- RS credential orders-rs
Issuer A / Tenant B --- payments-api --- RS credential payments-rs
Issuer B / Tenant A --- reports-api --- RS credential reports-rs
```

A token may be **inactive when one RS is not permitted to introspect**, while the AS still holds an active state for another RS. If the cache key is only `HMAC(token)` and the cache is shared, RS A's negative marker could cause a **cross-service denial** at RS B.

### Minimum isolation contract

| Dimension | How to isolate |
|---|---|
| AS/issuer | Separate namespace and credentials per AS; do not send tokens to the wrong AS. |
| Resource Server identity | RS has its own introspection permissions; scope cache markers to the exact caller. |
| Audience | Policy of the target route/RS; do not take self-declared audience from the Client. |
| Tenant | Separate namespace or cache instance by trust boundary. |
| Token kind | If the AS/contract distinguishes outcome semantics by kind, include verified context. |
| Policy version | Flush/rotate keys when validation policy changes invalidate old results. |

**Do not forward AS A's raw token to AS B just to see which one returns active.** For opaque tokens, issuer routing must rely on trusted configuration and trust boundaries to avoid SSRF and bearer credential leakage.

## 16. Spring Security: which layer should hold the negative cache?

In Spring Security Servlet, the typical path:

```mermaid
flowchart TD
    A["Client: Authorization Bearer A"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["OpaqueTokenAuthenticationProvider"]
    C --> D["OpaqueTokenIntrospector"]
    D --> E{"Negative cache HIT?"}
    E -->|"Có"| F["Deny token: BadOpaqueTokenException"]
    E -->|"Không"| G["Trusted AS HTTP introspection client"]
    G --> H{"Kết quả đã phân loại"}
    H -->|"active=true"| I["Principal -> audience/scope validation"]
    H -->|"active=false, caching allowed"| J["Insert negative marker, deny"]
    H -->|"active=false, caching forbidden"| K["Deny, không cache"]
    H -->|"HTTP error/timeout/protocol"| L["Fail closed, không cache"]
```

There are two integration approaches:

| Location | Pros | Risks/scope |
|---|---|---|
| **Inside the HTTP introspection adapter**, right after parsing the response. | Has HTTP status, body, and `Cache-Control` headers for accurate classification. | Must write/configure the adapter per RFC 7662, RS authentication, and HTTP client limits. |
| `OpaqueTokenIntrospector` wrapper outside the adapter. | Easy to reuse the Spring Security pipeline and pass via DSL/bean. | **Cannot directly see HTTP response headers** and easily confuses exceptions from an audience decorator with AS `active:false`. |

**Architectural recommendation:** Deciding **"whether negative caching is allowed"** should sit at a layer with **sufficient information about the AS HTTP response and policy**. An outer cache layer should only receive **classified outcomes**; it should not infer them from every `BadOpaqueTokenException`.

### A policy placement diagram

```text
Spring Security Resource Server
  |
  +-- OpaqueTokenIntrospector
         |
         +-- negative-cache lookup (scoped key)
         |
         +-- trusted introspection transport
         |      +-- HTTPS + RS credential
         |      +-- strict active Boolean parser
         |      +-- HTTP Cache-Control and AS policy
         |      +-- distinguish inactive / AS auth error / timeout
         |
         +-- only confirmed inactive may insert marker
         |
         +-- confirmed active -> principal
                |
                +-- audience/issuer/tenant validations
                +-- authorities/scope
                +-- request and object authorization
```

**Important:** If audience validation sits in front of a wrapper cache and throws `BadOpaqueTokenException` itself, a wrapper catching all `BadOpaqueTokenException`s could cache an **active** token as "inactive". Keep the boundary between **AS inactive vs. local policy denial** separate.

## 17. Defining a typed outcome to avoid confusing inactive with errors

A safe Java design is to have the HTTP adapter return a **classified outcome**, instead of forcing all states into an exception lacking source semantics.

```java
import java.time.Duration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public sealed interface VerifiedIntrospectionOutcome
        permits VerifiedActive, VerifiedInactive {
}

public record VerifiedActive(OAuth2AuthenticatedPrincipal principal)
        implements VerifiedIntrospectionOutcome {
}

public record VerifiedInactive(Duration allowedCacheTtl)
        implements VerifiedIntrospectionOutcome {
}
```

**Meaning of `VerifiedInactive.allowedCacheTtl()`:**

- `Duration.ZERO`: must not be cached (e.g., AS returned `no-store`, `no-cache` requiring revalidation, or there is no AS–RS contract).
- Positive duration: **maximum lifetime verified by transport/policy**; the cache layer must still cap it against the local budget.
- Never a "self-chosen default" value after catching an exception.

### Error outcomes do not belong to `VerifiedInactive`

If the AS returns HTTP 401, TLS fails, timeout occurs, JSON has an invalid schema, or AS returns 500, the adapter **throws an appropriate dependency/protocol exception**. It does **not** return `VerifiedInactive(Duration.ZERO)` just for coding convenience, because that confuses telemetry and HTTP error classification.

A real HTTP transport needs to handle:

1. HTTP POST form-urlencoded with the proper `token` and RS credentials.
2. TLS/certificate verification, HTTP status, and introspection permissions.
3. Connect/read/total timeout limits, response size, and concurrency.
4. Strict JSON schema: `active` must be Boolean; do not use string truthiness.
5. Only create `VerifiedInactive` when `active:false` comes from a trusted AS.
6. Read **HTTP Cache-Control and policy** before granting `allowedCacheTtl`.
7. For `active:true`, build `OAuth2AuthenticatedPrincipal` per the mapping/contract, without blindly trusting Client-sent claims.

**This is an illustrative application-defined abstraction**, not a built-in class in Spring Security or RFC 7662. The negative cache implementation in the next section uses this abstraction so that **a timeout cannot be mistakenly cached as inactive** just because of a shared exception type.

**When integrating into a real Java project:** each `public` top-level type (`VerifiedIntrospectionOutcome`, `VerifiedActive`, `VerifiedInactive`) must be declared in its **own `.java` file matching the type name** or adjusted to nested types per project conventions. The snippet above shows the three types side by side for clarity, not to suggest placing three `public` declarations in a single source file.

## 18. Java pattern: negative-cache wrapper with HMAC and bounded TTL

The example uses **Caffeine** to demonstrate a bounded cache. In Gradle Spring Boot:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("com.github.ben-manes.caffeine:caffeine")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Keep versions compatible with the project's BOM. If the Spring Boot BOM does not manage a specific dependency, pin the version under control rather than copying version numbers from old guides.

### Wrapper class: a short marker, no PII

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Duration;
import java.util.HexFormat;
import java.util.Objects;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import com.github.benmanes.caffeine.cache.Cache;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class NegativeCachingIntrospector
        implements OpaqueTokenIntrospector {

    @FunctionalInterface
    public interface TrustedTransport {
        VerifiedIntrospectionOutcome inspect(String rawToken);
    }

    private static final Duration LOCAL_MAX = Duration.ofSeconds(2);

    private final TrustedTransport transport;
    private final Cache<String, Boolean> negatives;
    private final byte[] hmacKey;
    private final String trustedNamespace;

    public NegativeCachingIntrospector(
            TrustedTransport transport,
            Cache<String, Boolean> negatives,
            byte[] hmacKey,
            String trustedNamespace) {
        this.transport = Objects.requireNonNull(transport);
        this.negatives = Objects.requireNonNull(negatives);
        if (hmacKey == null || hmacKey.length < 32) {
            throw new IllegalArgumentException("HMAC key must be >= 32 bytes");
        }
        this.hmacKey = hmacKey.clone();
        this.trustedNamespace = Objects.requireNonNull(trustedNamespace);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        if (rawToken == null || rawToken.isBlank()) {
            throw new BadOpaqueTokenException("Missing access token");
        }

        String key = cacheKey(rawToken);
        if (Boolean.TRUE.equals(negatives.getIfPresent(key))) {
            throw new BadOpaqueTokenException("Inactive access token");
        }

        // Transport MUST return typed results ONLY for trusted AS replies.
        VerifiedIntrospectionOutcome outcome = transport.inspect(rawToken);

        if (outcome instanceof VerifiedActive active) {
            // An active reply can supersede an older local negative marker.
            negatives.invalidate(key);
            return active.principal();
        }

        if (outcome instanceof VerifiedInactive inactive) {
            Duration permitted = inactive.allowedCacheTtl();

            // Demo uses a FIXED 2s Caffeine TTL. Insert ONLY if the verified
            // AS/policy allows at least that entire duration.
            if (permitted != null
                    && !permitted.isNegative()
                    && permitted.compareTo(LOCAL_MAX) >= 0) {
                negatives.put(key, Boolean.TRUE);
            }

            throw new BadOpaqueTokenException("Inactive access token");
        }

        // No implicit fall-through to authenticated success.
        throw new IllegalStateException("Unrecognized introspection outcome");
    }

    private String cacheKey(String token) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));

            byte[] namespace =
                    trustedNamespace.getBytes(StandardCharsets.UTF_8);

            // Length-prefix prevents ambiguous concatenation of namespace/token.
            mac.update(ByteBuffer.allocate(Integer.BYTES)
                    .putInt(namespace.length).array());
            mac.update(namespace);
            mac.update(token.getBytes(StandardCharsets.UTF_8));

            return HexFormat.of().formatHex(mac.doFinal());
        }
        catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC is unavailable", ex);
        }
    }
}
```

### Why does the code intentionally cache only when the AS allows at least 2 seconds?

In the example, the Caffeine cache has **a fixed TTL of 2 seconds**. If the AS only allows 500ms, it is **not possible** to store a 2-second marker and still honor the contract. Therefore, the sample chooses **not to cache** when `allowedCacheTtl < 2s`.

This is an **illustrative tradeoff to keep the code easy to verify**. In production, to utilize smaller dynamic TTLs, use **per-entry expiration** (e.g., `Caffeine Expiry` or entries with their own monotonic deadline) and compute:

```text
effective_ttl = min(
    AS_allowedCacheTtl,
    local_negative_ttl_cap,
    consistency_freshness_budget
)
```

**Do not multiply `LOCAL_MAX` by cache hit count and do not reset TTL on hits.** If sliding expiration is used and each hit extends the lifetime by another 2 seconds, a repeatedly sent token can stay locked out forever without ever being introspected again.

### Intentional code limitations

- `TrustedTransport` is an **HTTP adapter the application must implement**; do not infer `VerifiedInactive` from `catch (Exception)`.
- The sample assumes `allowedCacheTtl` has already evaluated **`no-store`, `no-cache`, AS policy, and local consistency** before reaching the cache wrapper.
- `trustedNamespace` must be internal configuration, including trusted issuer/AS, RS identity, caller permission, audience/tenant scope, and policy version when needed; do not use raw self-declared Client headers.
- The cache must be created with **`maximumSize` + `expireAfterWrite(2s)`**, do not use an unbounded cache.
- The sample does not fully handle **distributed races / stale late writes**; single-flight, version/CAS, or disabling caching under eventual-consistency ASes is required.
- The sample does not hide the HMAC key from memory dumps; in production, Secret Manager, key rotation, and runtime protection are needed.
- This is **lesson code**, not a complete security library, and does not include authorization/sender binding/HTTP transport.

## 19. Creating a bounded cache and configuring Spring Resource Server

`Caffeine` is used to bound negative entries by **size** and **TTL counted from write time**:

```java
import java.time.Duration;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, Boolean> negativeCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofSeconds(2))
        .build();
```

**`10_000` entries and `2 seconds` are just examples**, not Spring Security defaults or universal recommendations. Choose based on actual traffic, together with confirmation that the AS allows caching for a full 2 seconds. If the AS returns `no-store`, `TrustedTransport` must provide `allowedCacheTtl=Duration.ZERO` and the wrapper **does not insert**, regardless of how the cache instance is configured.

### Integrating via an `OpaqueTokenIntrospector` bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class IntrospectionCacheConfiguration {

    @Bean
    OpaqueTokenIntrospector introspector(
            NegativeCachingIntrospector.TrustedTransport transport,
            Cache<String, Boolean> negativeCache,
            IntrospectionCacheSecrets secrets) {

        return new NegativeCachingIntrospector(
                transport,
                negativeCache,
                secrets.hmacKey(),
                "as=auth-primary|caller=orders-rs|aud=api://orders|policy=v1");
    }
}
```

`IntrospectionCacheSecrets` is an **application-defined interface/collaborator** with a `byte[] hmacKey()` method configured via Secret Manager. `TrustedTransport` is the custom adapter from section 17; it must **be registered as a Spring bean** and properly implement RFC 7662, HTTPS, RS authentication, response parsing, and `Cache-Control`. The code above is a **wiring fragment** and will not work on its own without building those beans.

### Application configuration: negative cache disabled by default

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  introspection:
    negative-cache:
      enabled: false
      max-size: 10000
      local-max-ttl: 2s
```

**Clear distinction:** `spring.security.oauth2.resourceserver.opaquetoken.*` is the Spring Boot-supported property group for configuring opaque introspection. `app.introspection.negative-cache.*` are **sample properties the application must define and wire to bean/config logic itself**; Spring Security **does not automatically recognize the `enabled`, `max-size`, `local-max-ttl` fields here**. The value `enabled: false` represents the safe default when no AS–RS agreement exists. Even if enabled, it must still require AS permission to cache and respect `no-store`, rather than just flipping the flag.

### Do not duplicate introspection

When the application configures `oauth2ResourceServer(...opaqueToken(...))`, Spring Security automatically places `OpaqueTokenIntrospector` in the authentication pipeline. **Do not write an additional `HandlerInterceptor` that calls the AS on every request** and produces unsynchronized results; that easily causes two calls, two different policies, and stale-state disagreement.

### When should this cache not be deployed?

Do not enable negative caching if:

- The AS always returns `Cache-Control: no-store` or the contract forbids caching.
- The RS cannot distinguish a **strict inactive HTTP response** from AS failures.
- The AS issues tokens with replication lag / depends on `nbf` and lacks a clear freshness budget.
- Traffic is all one-off token guessing with near-0 hit rate.
- There are no RAM/entry limits, rate limits, or concurrency tests.
- Multiple RSes/tenants share the cache without namespace and trust-policy isolation.

## 20. Why not just `catch (BadOpaqueTokenException)` to cache?

A short but dangerous wrapper:

```java
// ANTI-PATTERN: Không sao chép vào production.
try {
    return delegate.introspect(rawToken);
}
catch (BadOpaqueTokenException ex) {
    cache.put(hmacKey(rawToken), true);
    throw ex;
}
```

Reason: `delegate` may be a **chain**, not a direct HTTP adapter:

```text
NegativeCacheWrapper
  -> AudienceCheckingIntrospector
      -> SpringOpaqueTokenIntrospector
          -> AS response active=true, aud=payments

AudienceCheckingIntrospector throws BadOpaqueTokenException
  -> Wrapper sees exception
  -> Wrapper caches "inactive" without AS ever returning active=false
```

**Consequence:** An active token intended for another RS is globally marked `active:false` in the cache, and if the key lacks audience/RS context, it will cause cross-service errors. Besides audience, another validation decorator could reject `scope`, `tenant`, `exp`, or malformed metadata in the same way.

**Solution:** Only cache when a **transport/parser** has observed **HTTP 200 + strict Boolean `active:false` from a trusted AS**, and has checked the cache-control/TTL policy. For a Spring adapter implementation that can distinguish a `BadOpaqueTokenException` from the AS, **pin the exact decorator position and exception contract by version**, rather than catching broadly outside all validators.

## 21. Unit tests: cache hit, TTL, and no-store with fake outcomes

The test code below uses `VerifiedIntrospectionOutcome` and `NegativeCachingIntrospector` from sections 17–18. It tests **cache logic**, **without making real AS HTTP calls**.

### Test caching a repeated inactive token

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import com.github.benmanes.caffeine.cache.Caffeine;

class NegativeCachingIntrospectorTest {

    private static byte[] demoKey() {
        byte[] key = new byte[32];
        java.util.Arrays.fill(key, (byte) 7); // ONLY for unit tests.
        return key;
    }

    @Test
    void sameInactiveTokenCallsAsOnlyOnceWhileMarkerIsFresh() {
        AtomicInteger calls = new AtomicInteger();

        NegativeCachingIntrospector.TrustedTransport fake = token -> {
            calls.incrementAndGet();
            return new VerifiedInactive(Duration.ofSeconds(3));
        };

        var cache = Caffeine.newBuilder()
                .maximumSize(100)
                .expireAfterWrite(Duration.ofSeconds(2))
                .<String, Boolean>build();

        var inspector = new NegativeCachingIntrospector(
                fake, cache, demoKey(), "as=A|rs=orders|policy=v1");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("opaque-test-token"));
        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("opaque-test-token"));

        assertEquals(1, calls.get());
        assertEquals(1, cache.estimatedSize());
    }
}
```

**Do not use the `(byte)7` key in production**; it only ensures deterministic unit tests. The fake returns `VerifiedInactive(3s)` to simulate that the **AS permitted caching >=2s**; this is **not evidence from HTTP headers**.

### Test that `no-store` does not create a marker

```java
@Test
void cacheForbiddenResponsesAreNotStored() {
    AtomicInteger calls = new AtomicInteger();

    NegativeCachingIntrospector.TrustedTransport fake = token -> {
        calls.incrementAndGet();
        // Trusted transport mapped AS no-store to ZERO allowed TTL.
        return new VerifiedInactive(Duration.ZERO);
    };

    var cache = Caffeine.newBuilder()
            .maximumSize(100)
            .expireAfterWrite(Duration.ofSeconds(2))
            .<String, Boolean>build();

    var inspector = new NegativeCachingIntrospector(
            fake, cache, demoKey(), "as=A|rs=orders|policy=v1");

    assertThrows(BadOpaqueTokenException.class,
            () -> inspector.introspect("opaque-test-token"));
    assertThrows(BadOpaqueTokenException.class,
            () -> inspector.introspect("opaque-test-token"));

    assertEquals(2, calls.get());
    assertEquals(0, cache.estimatedSize());
}
```

This is an **additional method inside the same test class** from the previous snippet; imports for `AtomicInteger`, `Duration`, `Caffeine`, and JUnit are reused. **Independent tests for the HTTP adapter** must also prove that it actually maps `Cache-Control: no-store` to `Duration.ZERO`.

### Test that AS timeout does not create a negative entry

```java
@Test
void dependencyTimeoutDoesNotBecomeNegativeCacheHit() {
    AtomicInteger calls = new AtomicInteger();

    NegativeCachingIntrospector.TrustedTransport fake = token -> {
        calls.incrementAndGet();
        throw new IllegalStateException("Simulated AS timeout");
    };

    var cache = Caffeine.newBuilder()
            .maximumSize(100)
            .expireAfterWrite(Duration.ofSeconds(2))
            .<String, Boolean>build();
    var inspector = new NegativeCachingIntrospector(
            fake, cache, demoKey(), "as=A|rs=orders|policy=v1");

    assertThrows(IllegalStateException.class,
            () -> inspector.introspect("opaque-test-token"));
    assertThrows(IllegalStateException.class,
            () -> inspector.introspect("opaque-test-token"));

    assertEquals(2, calls.get());
    assertEquals(0, cache.estimatedSize());
}
```

Here `IllegalStateException` is just a **mock timeout fixture** to prove the wrapper does not catch and store a negative entry. In a real HTTP adapter, the exception type may be `OAuth2IntrospectionException` or a network wrapper depending on version. **Do not hardcode all timeouts to `IllegalStateException` in production**.

## 22. Testing TTL with a fake ticker, avoiding `Thread.sleep`

If the TTL is only a few seconds, tests do not need to actually wait. Caffeine supports a custom `Ticker`; inject a ticker backed by fake monotonic time:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

import com.github.benmanes.caffeine.cache.Caffeine;

class NegativeTtlTest {

    @Test
    void expiredMarkerMustBeRevalidated() {
        AtomicLong nanos = new AtomicLong(0L);
        AtomicInteger remoteCalls = new AtomicInteger();

        var negatives = Caffeine.newBuilder()
                .ticker(nanos::get)
                .expireAfterWrite(Duration.ofSeconds(2))
                .maximumSize(100)
                .<String, Boolean>build();

        NegativeCachingIntrospector.TrustedTransport remote = token -> {
            remoteCalls.incrementAndGet();
            return new VerifiedInactive(Duration.ofSeconds(3));
        };

        byte[] testKey = new byte[32];
        java.util.Arrays.fill(testKey, (byte) 7);

        var inspector = new NegativeCachingIntrospector(
                remote, negatives, testKey, "as=A|rs=orders|policy=v1");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("opaque-A"));
        assertEquals(1, remoteCalls.get());

        nanos.addAndGet(TimeUnit.MILLISECONDS.toNanos(900));
        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("opaque-A"));
        assertEquals(1, remoteCalls.get()); // cache HIT

        nanos.addAndGet(TimeUnit.MILLISECONDS.toNanos(1_200));
        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("opaque-A"));
        assertEquals(2, remoteCalls.get()); // cache expired -> AS call
    }
}
```

**Reason for using a fake ticker:** cache TTL is an elapsed duration, independent of wall clock/`Instant.now()`, and avoids `Thread.sleep` which makes tests flaky. In practice, clock skew still affects `exp` in positive caching; negative TTL typically does not rely on `exp` because inactive responses lack an authoritative expiration.

### Additional TTL tests needed

- `allowedCacheTtl=1s` while cache implementation has fixed 2s → **do not insert**.
- `allowedCacheTtl=Duration.ZERO` due to `no-store` → **do not insert**.
- When `trustedNamespace` changes, a token with the same string does not hit the old namespace's entry.
- When the HMAC key rotates, a cache miss is expected; do not forward old cache markers to the new namespace.
- If a token becomes active after the negative marker expires, the RS receives a valid principal and does not keep denying.
- Verify there is no **sliding TTL** under continuous cache hits.

## 23. Real HTTP tests: must distinguish AS inactive from AS error

Unit tests with fake outcomes **do not prove** that the HTTP adapter properly classifies responses. A fake AS (e.g., WireMock/MockWebServer) is needed to return protocol scenarios.

### Contract test for inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=2

{"active":false}
```

Assuming the AS contract permits application caching per caller and **at most 2 seconds**, the adapter can produce `VerifiedInactive(Duration.ofSeconds(2))`. If the AS forbids caching regardless of headers, the adapter must return TTL 0. **`private` does not mean every RS may share the entry**, and a distributed cache must enforce separate authorization.

### Contract test for no-store

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

Expectation: **deny the token without inserting a cache entry**. The second request must call the AS again, unless another optimization permitted by the contract avoids storing the forbidden conclusion.

### Contract test for AS failure

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 1

{"error":"temporarily_unavailable"}
```

Expectation: **do not create a negative marker**, do not assume the token is inactive. The RS protected request still **fails closed** without valid verification data; the RS's HTTP status depends on actual exception mapping, do not assume every Spring Security version automatically returns 503.

### Assertions that should be included

1. The AS receives **POST form-urlencoded** with `token`; do not send the token in the URL.
2. The RS uses its **own** introspection credentials, not the bearer token as client secret.
3. `active` is a strict Boolean; string `"false"` or a body missing `active` is not cached.
4. AS HTTP 401 (RS auth fail) is not cached as inactive.
5. 429/5xx/timeout/TLS failure is not cached as inactive.
6. No-store/no-cache directives are respected per contract.
7. AS returns `active:true` after negative TTL expires → authenticates normally and invalidates the marker if still present.
8. Cache is namespaced by AS/RS/tenant/audience; no cross-resource denial.

## 24. Race tests: newer ACTIVE is not overwritten by older INACTIVE

A concurrency test should intentionally control **response ordering**, rather than relying entirely on random timing:

```text
Thread A:
    request introspection token X
    AS result = inactive at version 10
    pause before cache insert

Thread B:
    request introspection token X
    AS result = active at version 11
    invalidate negative marker
    complete

Thread A:
    resume and attempts to write inactive(version 10)

Expected if AS provides authenticated versions:
    stale write rejected by compare-and-set / version policy

If AS has no comparable versions:
    avoid concurrent misleading writes with single-flight,
    use tiny/zero TTL or do not cache inactive under lag.
```

**Do not use "active always wins" unconditionally.** If the token is genuinely revoked later, an old `active:true` can be more dangerous than a newer `active:false`. Must distinguish **verification timestamps** and authoritative AS versions, if available.

### Single-flight test

Send 100 concurrent requests with the same token on a cache miss. With single-flight:

- Only **one** AS request for the same `(token, trusted context)`, or a very small policy-bounded number.
- Waiters have independent deadlines and do not wait on the leader forever.
- If the AS returns inactive and permits caching, the marker is written once.
- If the AS times out, all protected requests are denied **without creating a negative marker**.
- If the AS returns active, requests are checked for audience/scope/tenant/ownership **per request**.

With 100 **distinct** tokens, single-flight does not help; bulkhead/rate limit and cache size limits are needed.

## 25. What must the system do if the cache fails?

The cache can suffer Redis unavailability, pool exhaustion, eviction, serialization errors, flaky networking, or HMAC key rotation.

| Scenario | Safe approach |
|---|---|
| Negative cache MISS. | Introspect at the AS within deadline and rate/bulkhead policy. |
| Cache read timeout. | May bypass cache and call AS if budget remains, or fail closed; **do not conclude token is active**. |
| Cache write timeout after `active:false`. | **Still reject the token**; the cache marker is only an optimization, not mandatory. |
| Entire cache lost after restart. | Accept cache MISSes; do not restore from raw token logs. |
| Cache reaches maximumSize. | Evict/skip further inserts per policy; avoid OOM. |
| Cache metadata has invalid schema/namespace. | Discard entry, do not grant access based on untrusted data. |
| AS is also unavailable. | Fail closed if there is no permitted unexpired positive cache. |
| HMAC key rotation. | Miss old entries and re-introspect; do not cause an AS outage via retry storms. |

**Difference:** A failure of the **negative cache** should not allow an invalid token to gain access, because the token must still be checked via the AS or a valid verification source. Cache failure can **increase AS load**; circuit breakers, concurrency limits, and retry budgets must be ready.

### Is a distributed cache needed?

Not required. An in-memory negative cache:

- Simple, low latency, no Redis round trip needed.
- Each RS node has different markers/TTLs; denials may be briefly inconsistent.
- Node restarts lose the cache; acceptable if the cache is only an optimization.

A distributed cache:

- Can raise the hit rate across multiple nodes for repeated invalid tokens.
- Adds dependencies, ACL/privacy/trust boundaries, TTL/CAS/races, and network cost.
- Can turn a local false negative into a **cluster-wide denial**.

**Choose a distributed negative cache only when the benefits truly outweigh the risks.** With an extremely short TTL and low cache hit rate, a local cache or **no cache** can be safer and simpler.

## 26. Operational observability: measuring the negative cache accurately

A cache without metrics easily hides false negatives and token guessing. Suggested metrics:

| Metric | Meaning |
|---|---|
| `introspection_negative_cache_hit_total` | Number of requests rejected from markers with remaining TTL. |
| `introspection_negative_cache_miss_total` | Number of requests without a marker; AS verification required. |
| `introspection_negative_cache_insert_total` | Number of markers stored after a trusted inactive response. |
| `introspection_negative_cache_admission_rejected_total` | Number of markers not stored due to policy/TTL/quota/no-store. |
| `introspection_negative_cache_eviction_total` | Entries evicted due to size/TTL. |
| `introspection_negative_cache_entry_age_seconds` | Marker age at hit time. |
| `introspection_http_outcome_total` | `active`, `inactive`, `timeout`, `as_error`, `protocol_error` separately. |
| `introspection_http_duration_seconds` | AS latency on cache miss. |
| `introspection_inflight` / `bulkhead_rejected_total` | Network load and concurrency limits. |
| `newly_issued_token_false_denial_total` | Use only when a reliable post-check verification mechanism exists, do not guess from HTTP 401. |

**These metrics are custom implementation suggestions**, not promises of built-in availability in Spring Security/Caffeine.

### Do not attach raw token labels

Do not use `raw_token`, `sub`, username, email, `jti`, or `request_id` as metric labels. They cause **cardinality explosion** and data leakage. Use bounded labels:

```text
service = {orders-api, payments-api}
as_cluster = {auth-primary, auth-secondary}
result = {hit, miss, insert, rejected}
reason = {no_store, insufficient_ttl, max_size, policy_disabled}
```

To audit a specific case, use a random request ID/trace ID in logs with proper permissions and retention; **there is no need to log raw bearer credentials**.

### KPIs to decide whether to keep or drop the negative cache

```text
remote_introspection_calls_saved
    = negative_cache_hits_that_would_have_required_AS_call

negative_cache_hit_ratio
    = negative_hits / (negative_hits + negative_misses)

write_amplification
    = negative_inserts / negative_hits
```

These measurements are **conceptual** and require precise counter definitions when coalescing/single-flight is present. If the hit ratio is low and inserts are high, the negative cache may **not be worth** the memory/consistency risk.

### Critical alerts

Monitor:

- Sudden spike in 401 rate **right after token issuance**.
- AS replication lag or authentication DB rollout.
- Old-age negative cache hits right near TTL expiry.
- High cache inserts with low hits (token guessing).
- RS regions with differing negative-hit rates.
- Invalid token errors rising alongside AS 5xx: likely **a layer is mistaking AS errors for inactive**.

## 27. Privacy, timing side channels, and token enumeration

The AS should avoid disclosing the reason for `active:false` or token metadata when the querying party is not permitted to know. The negative cache must preserve that spirit:

- **Do not cache username/email** or "reason=revoked/user-suspended" if the inactive response is not authorized to disclose it.
- **Do not differentiate HTTP error bodies** between existing and non-existent tokens, except under a protected contract.
- **Do not send `X-Negative-Cache: HIT` to the Client** or expose markers via debug endpoints.
- If a cache hit is faster than a miss, it can create a **timing signal** for tokens/callers that can be repeatedly probed. With high-entropy tokens the risk of guessing values is lower, but **token oracle, leakage, and rate limiting** must still be evaluated.
- Do not log the token HMAC tag in routine logs if it could become a **persistent correlator** across users/requests.
- Do not share distributed cache keys across RSes with different introspection permissions.

**Do not "add random response delays"** to mask side-channels without a threat model; it increases latency and does not address the root cause. Prioritize masking data in responses/logs, protecting query permissions, rate limiting, and isolation.

## 28. Full test matrix for inactive caching

| ID | Scenario | Expectation |
|---|---|---|
| **N01** | AS HTTP 200, `active:false`, caching allowed >= local TTL. | Cache short marker, reject token. |
| **N02** | Same token/context repeated before TTL. | Cache hit, no additional AS call. |
| **N03** | Same token/context after TTL. | Cache miss, introspect again. |
| **N04** | AS `Cache-Control: no-store`. | Deny token without inserting marker. |
| **N05** | AS `Cache-Control: no-cache` requiring revalidation. | Do not reuse marker against policy. |
| **N06** | AS permits 500ms TTL, local cache is fixed 2s. | Do not insert under the fixed-TTL sample, or use per-entry <=500ms. |
| **N07** | No AS–RS contract for negative caching. | Cache disabled. |
| **N08** | AS returns `active:true`. | Do not negative-cache; principal must still pass authorization. |
| **N09** | AS returns `"active":"false"` as a string. | Protocol error, do not cache. |
| **N10** | AS body missing `active`. | Protocol error, do not cache. |
| **N11** | AS HTTP 401 due to wrong RS credential. | Dependency auth error, do not cache token. |
| **N12** | AS HTTP 429. | Backoff/fail-closed, do not negative-cache. |
| **N13** | AS HTTP 500/503. | Do not create marker, do not grant access. |
| **N14** | DNS/TLS/connect/read timeout. | Do not create marker. |
| **N15** | Audience decorator rejects `active:true` token. | Do not cache as generic inactive. |
| **N16** | Token has future `nbf`, AS returns inactive before `nbf`. | Not falsely rejected long after token becomes active. |
| **N17** | Newly issued token not yet synced to AS replica. | Negative TTL sufficiently short/disabled; check consistency SLA. |
| **N18** | Same raw token across two ASes. | Separate namespaces. |
| **N19** | RS A is not permitted to introspect RS B's token. | A's false does not cause denial at B. |
| **N20** | Tenant A / tenant B tokens with different namespaces. | Do not mix cache entries. |
| **N21** | Rotate HMAC key or validation policy version. | Cache misses/invalidates properly, no raw token leakage. |
| **N22** | 100 concurrent requests with the same invalid token. | Single-flight/concurrency limit prevents 100 AS calls if configured. |
| **N23** | 100 requests with distinct random tokens. | Max size/rate limit/bulkhead bounds load and memory. |
| **N24** | An older inactive response arrives after a newer active one. | Race policy does not create prolonged denial violating the contract. |
| **N25** | Redis cache down while AS is still up. | Controlled cache bypass or fail closed; no forged access. |
| **N26** | Cache write fails after `active:false`. | Still deny, marker is only an optimization. |
| **N27** | AS down at the same time cache is unavailable. | Fail closed, do not treat token as active. |
| **N28** | Token revoked while positive cache on another node still has TTL. | Measure revocation freshness; a negative marker does not automatically fix a stale positive cache. |
| **N29** | Token expired, AS returns inactive. | Reject; negative TTL is independent of unreturned `exp`. |
| **N30** | HMAC key/opaque token appears in logs. | Security test detects and enforces redaction. |
| **N31** | DPoP-bound token with invalid proof. | Binding validator rejects, do not treat this as AS inactive. |
| **N32** | API route with valid scope but wrong owner/tenant. | Object authorization rejects even though introspection is active. |
| **N33** | Client receives debug header indicating cache hit. | Do not expose internals/correlator. |
| **N34** | Token guessing causes high cache inserts but low hits. | Alert and disable/apply admission-policy if needed. |
| **N35** | Cached data has marker older than updated policy. | Versioned namespace/CAS or invalidate. |
| **N36** | Spring Security changes exception mapping across versions. | Integration test proves only strict HTTP inactive can create a marker. |

### Tests that should be especially prioritized

At minimum, test **N04–N07, N09–N18, N22–N25, N30, and N36**. These are the places where an optimization easily turns into **false denial, outage amplification, cross-resource cache confusion, or policy-violating data storage**.

## 29. Runbook when negative-cache hits cause anomalous 401s

Typical symptom: Clients just received a new token, yet the API continuously returns 401 for a fixed duration.

### Step 1: Identify the source of 401

- Is the RS returning 401 from a **cached inactive marker** or did it just call the AS?
- Did the AS actually return `active:false` or did the RS conflate HTTP 429/500/timeout?
- Did the AS response include `Cache-Control: no-store` or a cache-forbidding policy?
- Is the negative-cache TTL fixed, sliding, or per-entry?
- Is there AS issuance/replication lag, a future token `nbf`, or a recent rollout change?

### Step 2: Isolate the trust namespace

- Is only one RS/tenant/audience experiencing errors, or the whole cluster?
- Is a Redis cache shared across introspection clients with different permissions?
- Could an audience decorator throw `BadOpaqueTokenException` and be mistakenly cached?
- Was there an HMAC key rotation or policy version change?

### Step 3: Safe remediation

1. **Disable negative caching or reduce TTL to 0** when false negatives are suspected.
2. **Do not disable AS introspection** and do not grant access to unverified tokens.
3. Invalidate the relevant namespace once cache pollution is confirmed; avoid broad deletion beyond the necessary scope while other data remains valid.
4. Limit AS load with rate limits/bulkheads if disabling cache increases the miss rate.
5. Diagnose AS replication lag/clock/permission issues and fix the state source.
6. Re-verify valid tokens via the AS from the proper RS caller, without exposing raw tokens in logs/tickets.

### Step 4: Confirm recovery

- Newly issued tokens are accepted by the RS when the AS recognizes them as active.
- Revoked/expired tokens remain rejected.
- AS outages do not generate new inactive markers.
- Cache hit/miss/insert rates return to expected levels, with no anomalous denials.
- Privacy audit finds no raw bearer tokens or user PII in logs.

**Do not "fix" this by accepting a token after a 401 while bypassing the AS.** When negative caching is wrong, the solution is to **temporarily disable the cache and re-check the AS**, not bypass security.

## 30. Common anti-patterns

| Mistake | Consequence | Right approach |
|---|---|---|
| Caching `active:false` forever. | Tokens that become active after `nbf`/replica lag stay denied forever. | Short TTL or disable without guarantees. |
| Deriving negative TTL from missing `exp`. | Unfounded TTL. | Separate freshness contract, default zero. |
| Ignoring `Cache-Control: no-store`. | Storing responses/markers against AS policy. | Do not cache. |
| Catching all exceptions and caching inactive. | AS outages turn into prolonged credential denial. | Only strict AS `active:false`. |
| Catching every `BadOpaqueTokenException` from the full decorator chain. | Mistakenly caches audience/policy denials as AS inactive. | Typed outcome from AS transport. |
| Using a key that is only the raw token without namespace. | False at one RS/tenant misapplied elsewhere. | Trusted context + HMAC. |
| Redis key is the raw Bearer token. | Token leak via Redis/logs/exports. | Keyed HMAC lookup and secret management. |
| Using plain SHA-256 and calling it completely unguessable. | Risk for low-entropy tokens, correlation. | HMAC + high entropy + privacy controls. |
| Allowing token guessing to write unbounded cache entries. | Memory/CPU/Redis DoS. | MaximumSize/admission/rate limit. |
| Adding only negative cache without single-flight. | Concurrent cache misses still spam the AS. | Coalesce by key and deadline. |
| Cache hit auto-extending TTL. | Negative marker lives indefinitely on repeated tokens. | Expire-after-write or absolute TTL. |
| Using AS A's inactive cache at AS B. | Cross-AS/cross-tenant denial. | Issuer/RS caller namespace. |
| Treating `active:false` as definitely revoked. | Misdiagnosis, privacy leak. | Do not infer reason when AS does not disclose it. |
| Treating every RS 401 as AS active false. | Conflates malformed Bearer, missing auth, and dependency failures. | Cache only AS strict inactive. |
| Treating a cache hit as a fresh AS validation. | Wrong freshness/revocation metrics. | Separate last-verified timestamp. |
| Changing cache policy without invalidating old entries. | Old markers no longer reflect valid permissions. | Policy version namespace/flush. |
| Caching DPoP proofs to skip per-request checks. | Replay of sender-bound tokens. | Independent proof binding/replay checks. |
| Testing only mocked principals without testing AS headers. | Misses no-store/HTTP failure mapping. | HTTP contract + integration tests. |
| Logging cache keys that link users long-term. | Privacy leak and side-channel. | Low-cardinality metrics, controlled audit. |

## 31. Implementation checklist and review questions

Before enabling `active:false` caching in an opaque-token Resource Server:

1. **Data source:** markers come only from HTTP 200 Boolean `active:false` confirmed by a **trusted AS** with the RS's credentials.
2. **Error separation:** HTTP 401/429/5xx, timeout/TLS/schema errors, and local authorization denials do **not** become negative markers.
3. **Caching permission:** explicit AS–RS contract exists; `Cache-Control: no-store` or revalidation policy must be respected.
4. **TTL:** short, fixed/absolute, or policy-compliant per-entry; **do not cache** when freshness guarantees are lacking.
5. **State transitions:** consider `nbf`, issuance replication lag, and false→true possibility; do not conclude permanently invalid.
6. **Keys:** keyed-secret HMAC-SHA256, namespaced by trusted AS/issuer, RS caller, audience, tenant, and policy as needed.
7. **Privacy:** do not log raw tokens, do not store PII or sensitive inactive reasons, do not expose cache-hit headers to the Client.
8. **Capacity:** maximum entries/weight, TTL, eviction, quotas, and admission rules against token guessing.
9. **Concurrency:** single-flight/bulkhead and active/inactive race handling; do not let stale late writes override newer information.
10. **Cache failure:** markers are an optimization; cache failures do not create an authenticated principal.
11. **Spring Security:** wrapper at the right `OpaqueTokenIntrospector` layer, typed AS outcome; do not catch vague exceptions outside the decorator chain.
12. **Authorization:** positive path still checks `active`, scope, audience, tenant, ownership, expiration/revocation, and DPoP/mTLS proof if present.
13. **Metrics:** hit/miss/insert/quota/no-store, AS outcomes, and age; do not attach raw tokens/user IDs to labels.
14. **Tests:** fake ticker, AS HTTP protocol, no-store, 401/429/timeout, tenant isolation, race, cache flooding, and restart/rotation.
15. **Operations:** have a kill switch to disable negative caching while **still keeping introspection/authorization** when false denials are detected.

### Review questions

**1. Does `active:false` mean the token has definitely been permanently revoked?**  
No. RFC 7662 does not require disclosing the reason; the token could be unknown, expired, revoked, not yet active, or the RS may not be authorized to know the information.

**2. May an AS timeout be cached as `INACTIVE` to protect the system?**  
No. A timeout means **no valid conclusion**; caching that error as inactive creates false denials and masks infrastructure incidents.

**3. What traffic is negative caching best suited for?**  
Many requests **repeating the exact same inactive token within the same trust context**. Distinct random tokens yield a near-0 hit rate and increase memory writes.

**4. Why should the negative TTL be short or 0?**  
`active:false` can change to true due to `nbf`, replication lag, or AS policy; caching false for long prolongs authentication failures for valid tokens.

**5. If the AS returns `Cache-Control: no-store` but the wrapper only stores a boolean false, is that okay?**  
No. A false marker is still data derived from a response forbidden from storage; cache directives and the AS contract must be obeyed.

**6. Why does the cache key need the Resource Server identity?**  
The AS may return false because RS A is not permitted to view the token, while RS B is permitted. A shared cache would create cross-resource denial.

**7. Why not cache every `BadOpaqueTokenException`?**  
It may come from an audience/tenant validator or custom logic rather than only AS HTTP `active:false`. It must be classified at a trustworthy source.

**8. Is `SHA-256(token)` sufficient to protect cache keys?**  
Not in all threat models. HMAC with a secret and namespace helps reduce guessing/correlation, though high token entropy, cache ACLs, and no logging are still required.

**9. Should an active token missing `orders:read` be cached as inactive?**  
No. It **is active** but lacks authorization for this action; storing it as globally inactive can break other routes/RSes.

**10. If negative caching is turned off during an incident, is security turned off?**  
No. The RS still introspects tokens with the AS and checks permissions as usual; it only drops an optimization that risks causing false denials.

**Core takeaway:** **Caching inactive responses is a temporary memory of an `active:false` conclusion already made by a trusted AS, not a new source of authority about the token.** Cache only **strict inactive**, **when the AS permits**, with a **short or zero TTL**, **namespace/HMAC**, bounded capacity, and concurrency controls. **Do not cache timeouts, HTTP errors, malformed JSON, or local audience/scope denials as inactive.** Any negative-cache miss, TTL expiry, or policy change must fall back to **authoritative verification**; every successful authentication still requires proper **scope, audience, expiration, revocation status, and object permissions**, along with sender binding if applicable.

### References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — BadOpaqueTokenException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html)
- [Caffeine — Java in-memory caching library](https://github.com/ben-manes/caffeine)
- [Caffeine — Expiration and Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction)
- [Spring Security — OAuth2 MockMvc Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
