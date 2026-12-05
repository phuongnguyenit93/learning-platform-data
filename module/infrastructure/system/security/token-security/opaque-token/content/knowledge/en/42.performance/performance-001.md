# Remote Introspection Overhead

> **Chapter:** Performance  
> **Lesson:** Remote introspection overhead  
> **Scope:** OAuth 2.0 opaque access tokens, Resource Server (RS), Authorization Server (AS), RFC 7662 Token Introspection, Spring Security Resource Server, HTTP/TLS, caching, resilience, capacity planning, and performance observability.  
> **Objective:** Quantify how remote introspection affects **latency, throughput, concurrency, tail latency, Authorization Server load, and operational cost**; know how to design measurement experiments; apply connection pooling, timeouts, bounded retries, and caching by `exp`/revocation/tenant context **without trading off into fail-open authentication**.

## 1. Where Is Remote Introspection Expensive?

An opaque access token is typically a string from which the Resource Server **cannot infer validity state and access rights merely by reading the token contents**. When a decision is needed, the RS sends the token to the AS to obtain its status via the introspection protocol.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders Resource Server
    participant N as Network/TLS
    participant A as Authorization Server
    participant D as Token state store

    C->>R: GET /orders with Bearer T
    R->>N: POST /introspect (T, RS credentials)
    N->>A: HTTP request
    A->>D: Lookup/validate token and policy
    D-->>A: Token state, scopes, audience, expiry
    A-->>N: 200 active true/false
    N-->>R: Introspection response
    R->>R: Check audience, scope, tenant and ACL
    R-->>C: Authorized data or denial
```

A business request that might seem to only require **querying a local database** may have to wait for an additional HTTP call, connection/TLS, queue on the AS, token store lookup, JSON serialization, and network response.

The cost is not just **CPU**. It includes **wait time**, **connection pools/threads**, **network egress**, **AS capacity**, **cache infrastructure**, and **the risk of depending on another service on the critical path**.

## 2. What Does RFC 7662 Specify Exactly?

[RFC 7662 `2.1](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1) describes the RS sending an introspection HTTP **POST** in `application/x-www-form-urlencoded` format, containing the `token` field and optionally `token_type_hint`.

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <introspection-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"],
  "exp": 1893499200
}
```

**Do not infer that HTTP 200 means the token is active**: the AS can also return HTTP 200 `{"active":false}`. You should not retry when a token is inactive just to improve success rate.

The AS authenticates the **introspection caller** of the RS; an AS HTTP 401 due to wrong caller credentials is different from `active:false`. TLS server validation, caller credentials, and response privacy remain mandatory when optimizing performance.

## 3. Cost Model of an API Request

An approximate model:

\[
L_{\text{API}} \approx L_{\text{edge}} +
L_{\text{authn}} +
L_{\text{authorization}} +
L_{\text{business}} +
L_{\text{response}}
\]

In which, if the RS performs introspection synchronously on the critical path:

\[
L_{\text{authn}} =
L_{\text{pool-wait}} + L_{\text{connect}} + L_{\text{TLS}} +
L_{\text{network}} + L_{\text{AS-queue}} +
L_{\text{AS-validate}} + L_{\text{parse}}
\]

This is a **qualitative model for finding bottlenecks**, not a formula for every HTTP client. With keep-alive, `L_connect` and `L_TLS` per request can be very small; with a cache hit, the remote path portion can be skipped; some parallel stages will not add linearly.

Each part must be measured using timestamps/tracing. Taking a single `p95 latency` number of the API and attributing all of it to the AS is an unfounded conclusion.

## 4. Why Do Opaque Tokens Usually Create a Network Hop?

An opaque token does not necessarily have to be a unique random code or always stored in an SQL table: token format and how the AS processes it are **implementation details**. However, the RS should not decode tokens itself without a self-validation contract; it uses the AS as the source of truth for `active`, `scope`, `aud`, `exp`, and related metadata.

In a Spring Security Resource Server configuration using `OpaqueTokenIntrospector`, if **there is no self-implemented cache/decorator**, verifying a Bearer token typically requires calling introspection for **every request needing authentication**. Spring Security documentation states the model of checking state with the AS on each request and allows customizing the introspector; do not implicitly assume Boot creates token caching for you.

This puts AS latency on the request processing path, and all RS pods share the load to the AS. If the AS experiences an outage, the RS has no source of fresh verification, unless there is a previously verified entry that is still valid according to the cache/security policy.

## 5. Latency Example: Without Cache vs. With Cache

Suppose an Orders endpoint in a test environment has the following **illustrative** numbers, not an actual benchmark:

| Component | Without cache | Cache hit |
| --- | ---: | ---: |
| Gateway + routing | 4 ms | 4 ms |
| Remote introspection + parse | 42 ms | 0 ms |
| Local cache lookup/parse | 0 ms | 0.4 ms |
| Domain authorization | 5 ms | 5 ms |
| DB/business work | 25 ms | 25 ms |
| Response serialization | 3 ms | 3 ms |
| **Approximate total** | **79 ms** | **37.4 ms** |

A cache hit reduces latency from roughly 79 to 37.4 ms under this assumption. However, one cannot say “every request is 2x faster” if the cache hit rate is low, AS tail latency increases, remote Redis caching takes 5–10 ms, or the business path is heterogeneous.

And **average latency does not tell the whole tail latency story**: requests occurring when the AS or connection pool is overloaded can be tens of times slower.

## 6. Do Not Directly Add the p95 of Multiple Layers

A measurement mistake:

```text
p95 authn = 80ms
p95 DB = 60ms
=> p95 API = 140ms
```

This is **incorrect as a percentile transformation**. The percentile of a sum of random variables depends on the correlation and distributions of the components. For a synchronous chain, per-request latencies can add; however, `p95(X+Y)` does not equal `p95(X)+p95(Y)` in general.

The right way:

- Trace each end-to-end request.
- Record duration per layer for the **same correlation ID**.
- Recompute the distribution from the actual sums.
- Measure `p50`, `p90`, `p95`, `p99`, `max` with sufficient samples.
- Categorize by cache hit/miss, AS response type, endpoint, region.
- Distinguish cold-start handshakes from keep-alive warm pools.
- Monitor queue wait during saturation.

SLOs must be based on **end-user observable latency**, not just AS service time.

## 7. Upstream QPS Cost: Baseline Model

Let:

- `λ_api`: request rate requiring OAuth authentication (RPS).
- `h`: probability of an introspection cache hit **that can be safely reused**.
- `n`: number of introspection points per logical request, if there are multiple RS hops.
- `a`: average number of HTTP introspection attempts **per miss**, including retries.

An approximation when hops are independent with the same rate/cache policy:

\[
\lambda_{\text{AS}} \approx \lambda_{\text{api}} \times n \times (1-h) \times a
\]

If there is only one RS, no cache, and no retries: `h=0,n=1,a=1` so `λ_AS ≈ λ_api`.

**This is a capacity model, not an exact law**: tenants, cache hit rates, AS retries, gateway authentication, and fan-out may differ; some requests have 0 or multiple token checks. Real metrics must be used to calibrate `n`, `h`, and `a`.

## 8. Example: 5,000 RPS and Cache Hit Rate

Assuming `λ_api=5,000 RPS`, one RS requiring introspection per request, no retries:

| Cache hit rate | AS requests/s | Share of AS load vs. no cache |
| --- | ---: | ---: |
| 0% | 5,000 | 100% |
| 50% | 2,500 | 50% |
| 90% | 500 | 10% |
| 95% | 250 | 5% |
| 99% | 50 | 1% |
| 99.9% | 5 | 0.1% |

This is only a load calculation **in the case where the request distribution permits reuse**. A system at 5,000 RPS where every request uses **a new access token** may achieve near-zero cache hits. Conversely, a mobile client reusing a token for several minutes can generate many hits.

Do not promise a 99% cache hit rate before measuring **token reuse distribution, TTL, number of issuers, RS caller projections, and request patterns**.

## 9. Multiple Resource Servers Create Multiple Introspection Calls

Architecture:

```text
Client -> Gateway -> Orders -> Billing -> Shipping
```

If each service receives/checks the same bearer token using remote introspection, and each hop requires its own AS check, one logical request can generate multiple calls.

Assuming each remote service check takes 35 ms and the calls are **serial on the critical path**:

```text
Gateway introspection     +35ms
Orders introspection      +35ms
Billing introspection     +35ms
Shipping introspection    +35ms
-------------------------------
Remote authn portion     ~140ms
```

If 3 services execute in parallel, latency will differ. You cannot skip verification downstream just because the gateway checked it: doing so requires **clear trust boundaries, authenticated workload identity, audience/delegation semantics, and protection against spoofed identity headers**.

Do not forward the same raw bearer token across every backend without defining token audiences, least privilege, and a threat model. Do not optimize performance by removing downstream protection.

## 10. Why Do Tail Latency and Jitter Spike Sharply?

An AS can have `p50=12ms` yet `p99=300ms` because of:

- Network congestion and cross-region latency.
- TLS handshakes during connection churn.
- Connection pool exhaustion, queueing.
- AS thread/event-loop/CPU saturation.
- Token store/query cache misses, DB locks, or replication lag.
- HSM/KMS/token cryptography when required.
- GC pauses, autoscaling/cold starts.
- Per-client AS rate limiting.
- RS or gateway retry/backoff.
- Concurrent request bursts when cache entries expire.

An API with a business p99 of 100 ms can breach its SLO when a remote introspection p99 greater than 200 ms sits on the critical path.

Measure **histograms** and concurrency instead of only `avg`; some "fastest on average" optimizations still worsen the tail by opening too many connections or retrying simultaneously.

## 11. Little’s Law and the Number of In-Flight Requests

In steady state, a queueing model satisfies:

\[
N \approx \lambda \times W
\]

where:

- `N`: average number of requests/introspection operations **in the system**.
- `λ`: steady-state throughput, in operations/s.
- `W`: time an operation spends in the system, in seconds.

For example, `λ_AS=2,000 requests/s`, average latency `W=45ms=0.045s`:

\[
N \approx 2.000 \times 0{,}045 = 90
\]

That means roughly **90 in-flight introspection operations** on average, including queue/processing depending on the measurement scope. If response time rises to 200 ms at the same throughput, the figure becomes **400 in-flight operations**.

**Little’s Law does not recommend creating 400 threads**. It is a tool for reasoning about connection pressure, queues, memory, and saturation. You must measure actual queue capacity, backpressure, AS processing concurrency, and the client connection pool.

## 12. Connection Pool Is Not the Entire Concurrency Budget

A system has:

```text
AS capacity ≈ 2.000 RPS ở p95 target
RS pods = 20
HTTP pool per pod = 100
Max potential connections = 2.000
```

If all pods simultaneously send up to 100 requests, the AS can be overwhelmed even though each pod considers a pool of 100 reasonable.

Calculate a **global budget**:

- Total concurrent in-flight requests from all RS pods.
- AS max active requests and database connections.
- Tenants/issuers sharing the same AS.
- Gateway retries and autoscaling that can multiply demand.
- Cache miss rate during deploys/restarts/TTL rollover.
- Load of the token endpoint, revocation, and login **on the same AS**.
- Headroom for an AZ/region outage.
- Emergency revoke/failover traffic.

Client-side pool limits are **one component**; you need an overall bulkhead/rate budget per AS and monitoring.

## 13. Resource Cost at the Resource Server

While waiting for the AS response, the RS holds or consumes:

- Thread and thread stack with a synchronous Servlet HTTP client (depending on implementation).
- Socket/connection in the HTTP pool.
- Request/response buffers.
- Pending futures or Reactor subscribers with a reactive client.
- Context, trace span, correlation metadata.
- Timeout scheduling and retry state.
- Memory for cached principals and TTL metadata.
- Domain request holding an open connection to the client.

Switching from blocking to nonblocking can reduce **thread-per-wait** but **does not eliminate remote latency, AS throughput limits, or token validation cost**. In an MVC app, using a reactive client does not automatically make the entire controller pipeline nonblocking.

Measure heap, thread count, pool wait time, event-loop utilization (if WebFlux), request queue length, and GC.

## 14. Cost on the Authorization Server Side

An introspection request may require:

```text
Authenticate RS caller
  -> Rate limit / policy check
  -> Parse form and validate token type
  -> Lookup token reference/state or decrypt/verify structure
  -> Verify issuer, exp, nbf, grant/session/revocation
  -> Apply caller/resource-specific visibility
  -> Load scopes/audience/subject metadata
  -> Serialize response
```

Do not assume a simple DB lookup is enough: an AS implementation may call a cache, DB, entitlement service, revocation store, or signing/HSM integration. An "opaque" token also does not force the AS to always read a DB row; internally the AS may use a self-validating structure.

AS load tests need to separate:

- `active:true` tokens (state/metadata returned).
- `active:false` unknown/revoked tokens.
- Caller credential failures.
- Cache hits/misses of the AS token state store.
- Long/short token values and parse limits.
- Multiple issuers/clients/tenants/regions.
- Revoke/rotate operations under high traffic.

**`active:false` is usually a successful protocol result**, not a service failure requiring retry.

## 15. Authn Cost, Authz Cost, and Business Cost Are Three Separate Items

Do not attribute all security-related slowness to remote introspection.

| Layer | Work | How to measure |
| --- | --- | --- |
| Bearer parsing | Extract token, validate transport | Filter timer |
| Remote authn | AS HTTP introspection + parse | HTTP client timer + custom introspection timer |
| Token validation | Audience/issuer/exp/nbf/sender binding | Validator timer |
| Authorization | Scope/tenant/membership/ACL | Policy/DB instrumentation |
| Business | Query + aggregation + external service | Domain spans |
| Response | JSON serialization, egress | Server span |

Cutting domain owner/ACL checks to "reduce security overhead" is a serious authorization change; you must measure and optimize data sources/authorization strategies properly.

## 16. Remote Introspection vs. JWT Local Verification: What Are the Trade-Offs?

| Aspect | Opaque token + remote introspection | Signed JWT + local verification |
| --- | --- | --- |
| Validation network call | Usually yes if uncached | Usually no per request, once keys are obtained |
| AS/token store liveness | Can check current state per request | Depends on exp/keys, hard to revoke immediately without a state check |
| p50 latency | Adds RTT/AS time | CPU cryptography and local validation |
| AS capacity | Close to protected request load when uncached | Usually lower on the request path |
| Data exposure | AS controls metadata returned per caller | JWT claims are readable by the token holder unless encrypted |
| Revocation | Can reflect fresh state on introspection | Delayed until exp or requires a revocation channel |
| Availability | RS depends on AS on cache miss | RS can continue when AS is down if keys/claims remain valid |
| Complexity | HTTP client, pool, timeouts, AS caller secrets, cache | JWKS/key rotation, signature/issuer/audience, claims trust |

There is no "JWT is always better" answer: organizations may **deliberately choose opaque introspection** for revocation, privacy, central policy, or compliance. If a JWT is also forced to be introspected on every request, the remote cost still exists.

This is an **architectural comparison**, not a recommendation to arbitrarily switch token formats to solve latency.

## 17. When Is Remote Introspection the Right Choice?

It can be reasonable when:

- The business needs a small, measured revoke-to-deny window.
- The AS needs to check grant, session, or device state.
- The AS wants to restrict per-resource metadata.
- Users/tenants have frequently changing lifecycles.
- Resource Servers must not decode token internals.
- Audiences/scope mapping rely on central policy.
- Tokens/PII must not distribute claims across multiple services.
- The system already has sufficiently strong AS capacity, topology, and SLOs.

The goal is not "eliminate every remote call," but **meet security objectives within verifiable latency and availability bounds**.

## 18. Questions to Answer Before Optimizing

1. How many times does each request currently call introspection?
2. Are there caches in the app/gateway/AS that the team is unaware of?
3. Are the AS and RS in the same zone/region?
4. What is the p50/p95/p99 introspection breakdown?
5. What AS caller credentials/connection pool are being used?
6. Across how many requests is a token reused within its expected TTL?
7. Which issuers/RSs/callers/tenants have different projections?
8. How are the revoke-to-deny budget and token `exp` specified?
9. How are fail closed, fresh cache, and expired cache handled during an AS outage?
10. Does cost increase when replicas autoscale or cold start?
11. Does the AS rate limit apply per caller or per client?
12. Which sensitive endpoints require fresh checks?
13. Are there scope/tenant/owner checks after introspection?
14. Are there metrics on cache misses, queue waits, and client retries?
15. Is sender-constrained token security checked per request?

An optimization that "saves 30ms" while breaking revocation, audience checks, or tenant isolation is not a valid improvement.

## 19. Diagnosing from Traces: The Remote Call Must Be Visible Separately

A distributed trace should break down:

```text
GET /api/orders/101 (server span)
  parse Authorization header
  opaque-token introspection (authn span)
    POST https://auth.example.test/oauth/introspect (client span)
  check SCOPE_orders:read
  check tenant membership / owner
  SELECT orders where tenant_id = ? (DB span)
  serialize response
```

OpenTelemetry defines the HTTP client duration metric `http.client.request.duration` in seconds; names of custom authn spans/metrics must be defined by the team. Do not assume a built-in `oauth.introspection.duration` metric exists in Spring.

Do not put **raw Bearer tokens**, HTTP Basic secrets, `token=...` request form bodies, or introspection JSON PII into spans/traces/logs.

Distinguish **remote HTTP network duration** from **end-to-end authn duration** to identify queue/parse/cache overhead.

## 20. Latency Budget by Endpoint and Business SLO

Illustrative example `p95 end-to-end API ≤ 180ms`. Allocate a budget:

| Layer | Illustrative observed budget |
| --- | ---: |
| Edge/gateway | 15 ms |
| Authentication remote/cache path | 35 ms |
| Authorization tenant/owner | 20 ms |
| DB/business | 85 ms |
| Serialization + transit | 25 ms |
| **Sum of budgets** | **180 ms** |

These numbers are **allocations** for design, not proof that whole-API p95 equals the sum of layer p95s. You must check the end-to-end distribution under load.

For a latency-sensitive 50ms endpoint, a 45ms cross-region AS call can consume nearly the entire budget. For a 10s batch export, a 50ms remote call is not a major bottleneck. Optimization decisions must follow **endpoint SLO and risk tier**, not apply a single TTL/cache policy to every API.

## 21. Optimize Connections Before Caching Tokens

An optimization approach with minimal impact on revocation semantics is **reusing the HTTP client and HTTPS connections** instead of creating a new client, socket, and SSL context on every request.

Checklist:

- Is HTTP keep-alive/pooling enabled?
- Does the HTTP client pool for the right AS host/route?
- Are pool queue wait, active connections, and idle timeout bounded?
- Are frequent DNS/TLS handshakes occurring due to connection churn?
- Does the load balancer close idle sockets before the client does?
- Are TLS hostname validation and the AS certificate chain still correct?
- Are Basic introspection caller credentials from different AS registrations mixed?
- Does HTTP/2 help in the actual topology, or does request multiplexing just shift the bottleneck to the AS?
- Are there metrics for connect time, pool wait, and TLS errors?

Connection reuse reduces connection/TLS setup overhead; **it does not eliminate AS validation cost**. Switching to a reactive HTTP client can reduce blocked threads, but **does not automatically make the latency of a remote round trip zero**.

## 22. Cold Connection, Warm Connection, and Latency Distribution

```text
Cold HTTPS:
  DNS + TCP setup + TLS handshake + POST/AS processing + response

Warm pooled HTTPS:
  POST/AS processing + response
```

Measure warm and cold separately:

- `p50`, `p95`, `p99` of the AS HTTP client.
- Connections created/closed per second.
- TLS handshakes/negotiation failures.
- Pool wait and in-flight queues.
- HTTP 5xx/429, connection resets, read timeouts.
- AS processing/query latency.
- Distribution by AZ/region/RS caller identity.

Do not compare a 1ms local mock AS latency against a 40ms cross-region production AS and conclude you need an extremely long cache. Benchmarks must use topology, payload, concurrency, and token-state sources resembling the target environment.

## 23. Timeouts Must Fit Within the Total API Deadline

Suppose the public API deadline is **250ms**. Illustrative budget:

| Component | Budget |
| --- | ---: |
| Edge/gateway | 10 ms |
| Remote introspection (all attempts) | 65 ms |
| Authorization tenant/owner | 20 ms |
| Business/DB | 120 ms |
| Serialization/network | 20 ms |
| Safety margin | 15 ms |
| **Total** | **250 ms** |

It makes no sense to have a 60-second introspection read timeout when the public API SLA is only 250ms. You must bound **total pool acquire + connect + read + retry delays**.

Timeouts come in multiple types, not a single knob:

```text
pool-acquire timeout
connect timeout
response/read timeout
total operation deadline
outer API deadline
```

A short connect timeout does not guarantee a short total operation. When the deadline expires: **fail closed**, do not create an authenticated principal.

## 24. Retry Amplification When the AS Is Overloaded

Example of 1,000 introspection misses/s:

```text
One attempt per miss:                 1.000 AS calls/s
Two attempts when all first fail:     2.000 AS calls/s
Three attempts when all first fail:   3.000 AS calls/s
```

Indiscriminate retries can make an AS outage much worse.

Policy:

- Retry selectively for transient 5xx/network failures while deadline remains.
- Cap attempts, backoff, jitter, and global budget.
- **Do not retry `active:false`**: this is a rejected token per RFC 7662.
- AS 401/403 caller credential/policy errors usually require a config fix, not retrying the same secret.
- AS 429 must respect the rate budget; do not conflate AS caller limits with API client rate limits.
- Do not retry an entire non-idempotent business POST just because the authn call failed.
- Do not disable TLS certificate checking to reduce errors.

Track `attempts_per_miss`; the `remote introspection RPS` metric must include retries.

## 25. Bulkhead, Circuit Breaker, and Fail-Closed Response

A **bulkhead** caps in-flight introspection calls so a down AS does not exhaust all connections/threads. A **circuit breaker** blocks new requests when the dependency is genuinely failing heavily, avoiding long queues.

However:

```text
HTTP 200 active:false -> token rejected, not AS outage.
HTTP 401 to introspection caller -> credential/config failure.
HTTP 429 -> AS caller rate limit.
HTTP 503 / timeout -> dependency unavailable.
```

If the breaker counts every invalid token as an AS failure, an attacker can fire random tokens to trip the breaker OPEN. If the breaker is OPEN and the app returns a default principal "to be fast," that is a severe fail-open bug.

**AS unavailable + cache miss/expired = DENY/fail closed.** Mapping a public HTTP status such as `503` is an API policy to implement at the filter boundary, not something Spring Security guarantees automatically.

## 26. Calculating AS Calls/Day and Operational Cost

At `1,000 authenticated RPS` sustained continuously for one day:

\[
N_{\mathrm{API/day}} = 1.000\times86.400 = 86.400.000
\]

If each request calls the AS once with no retries: 86.4 million introspection calls/day. With a 90% cache hit rate under the same request distribution, roughly **8.64 million calls/day** remain.

Total cost model:

\[
C_{\mathrm{total}}\approx
N_{\mathrm{AS}}\cdot c_{\mathrm{AS-call}}
+ V_{\mathrm{egress}}\cdot c_{\mathrm{network}}
+ C_{\mathrm{cache}}
+ C_{\mathrm{operations}}
\]

The values of `c`/`C` must be supplied from actual pricing and infrastructure; do not extrapolate a dollar bill from RPS without data.

Cost categories include AS compute, token-state DB IOPS, bandwidth/TLS, log/trace storage, Redis/Caffeine memory, SRE overhead, and opportunity cost from p99 breaching SLO.

## 27. Caching Reduces Remote Calls but Creates a Stale-Authority Window

[RFC 7662 `4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) permits caching introspection responses but requires considering **revocation liveness**. In particular: **if the response contains `exp`, it must not be cached past `exp`**.

```mermaid
flowchart TD
    R[Bearer request] --> KEY[Scoped HMAC key]
    KEY --> L1{L1 local cache hit?}
    L1 -->|Valid| FRESH[Check absolute expiry and policy]
    L1 -->|Miss| L2{L2 Redis cache hit?}
    L2 -->|Valid| FRESH
    L2 -->|Miss| AS[POST /introspect]
    AS -->|active=true| V[Validate issuer/audience/tenant contract]
    V --> W[Store bounded positive entry]
    W --> ACL[Always check membership, scope, owner, ACL]
    FRESH --> ACL
    AS -->|active=false| DENY[DENY token]
    AS -->|timeout/error| ERR[Fail closed unless approved fresh cache]
```

A cache hit is not an "ALLOW all resources" decision. Token-state caches and authorization-decision/response caches require different security keys and TTLs.

## 28. TTL Must Respect Both `exp` and the Revoke Budget

A design model:

\[
TTL_{\mathrm{effective}} = \max(0,\min(
TTL_{\mathrm{config}},\,
T_{\mathrm{exp}}-T_{\mathrm{now}}-M,\,
B_{\mathrm{revoke}},\,
B_{\mathrm{claim-freshness}}
))
\]

Where:

- `TTL_config`: local TTL cap.
- `T_exp - T_now - M`: remaining validity time minus clock margin `M`.
- `B_revoke`: stale-token budget per security owner.
- `B_claim-freshness`: maximum claim age per AS policy.
- `max(0,...)`: if no time remains, do not cache.

This is a **design formula, not an RFC definition**. The RFC mandates hard expiry if the response has `exp`; do not apply one fixed number of TTL seconds across all systems.

If the AS does not return `exp`, do not assume the token lives forever: choose a short TTL per contract or do not cache. You must also account for AS replica lag and revocation-event propagation when promising an SLO.

## 29. Example of Calculating TTL and Stale Limits

Assumption:

```text
Token exp còn             45 s
Clock safety margin        2 s
Configured cache TTL      20 s
Revocation freshness       5 s
AS claim freshness        12 s
--------------------------------
Effective positive TTL     5 s
```

For sensitive data, 5 seconds may still be too long. Without out-of-band revoke notification, a token revoked right after cache insertion can be treated as active by the RS for nearly 5 seconds.

**A 5s TTL does not by itself prove revoke-to-deny ≤5s** if AS propagation, network, clock skew, cache restore, or in-flight stale responses have not been checked.

Do not use a "4% higher cache hit rate" as a reason to violate committed revocation limits.

## 30. Hard Expiry and Preventing `expire-after-access`

Bug:

```text
At 12:00:00 AS says active:true, cache TTL=10s.
At 12:00:09 a hit resets TTL until 12:00:19.
At 12:00:18 another hit resets TTL until 12:00:28.
...
```

A revoked token can continue to be accepted if cache hits occur steadily.

Solution: store `validatedAt` and **absolute `notAfter`**; cache hits must not extend the deadline. Use `expire-after-write` or bounded custom expiry and check `now.isBefore(notAfter)` at read time rather than relying solely on background eviction.

**A cache miss while the AS is down must not extend the TTL**. Allowing a special grace period is a security posture change requiring approval/quantification, not "default resilience."

## 31. Hit Rate Depends on Reuse Distribution and Cardinality

A 30-second cache may be ineffective if every request uses a new token. A 2-second cache can hit very well if one token is used hundreds of times.

Factors that change the hit rate:

- Number of distinct access tokens active.
- Requests per token per minute.
- Rotation/token minting cadence.
- Number of RS callers/audiences/issuers.
- Tenant-specific introspection projections.
- Pod restarts, autoscale, cold L1.
- Cache capacity, eviction, negative-token flood.
- Rate of revoke/policy updates.
- Single-flight coalescing and retry behavior.

Measure `L1_hits`, `L2_hits`, `AS_misses`, `evictions`, and the number of unique token indices **without logging raw tokens or creating high-cardinality metrics**.

Do not increase TTL before understanding **miss causes**.

## 32. Cache Only the Minimal Required and Verified Content

Retain verified token facts:

```text
issuer/trust context
resourceServerId/introspectionCallerId
validatedAt
absoluteNotAfter
subject reference
audience and approved scopes/authorities
relevant token confirmation metadata
policy/config version
revocation generation if supported
```

There is no need to store every AS PII claim. Only cache after `active:true` and after verifying the token is used for the right RS/audience/tenant-bound profile.

**Do not cache an authorizing principal on AS timeout/401/503.** Do not skip domain owner/ACL/membership checks after a cache hit. A token-state cache also does not replace per-request mTLS/DPoP security evidence.

## 33. Cache Keys Must Reflect the Trust Context

Illustrative pattern:

```text
environment | issuer | resourceServer | introspectionCaller
  | trustedTenantPartition-if-response-context-dependent
  | policyVersion | HMAC-SHA256(K_cache, rawToken)
```

RFC 7662 allows the AS to return different projections depending on the protected resource: for the same T, Orders might see `active:true` while Billing sees `active:false`. A cache keyed only by token is wrong when the AS response depends on the caller.

**Tenant is not required in every token-state key** if AS projections are tenant-independent within the same issuer/RS/caller; however, membership/decision/response caches need tenant and visibility per the security contract.

Do not put raw tokens into cache keys/logs/metrics. The HMAC key must be protected/rotated. A trusted tenant partition does not mean an unauthenticated raw `X-Tenant-Id` is proof of authorization.

## 34. Negative Caching: Its Own Trade-Offs

`active:false` can be cached briefly if the AS profile allows it, but:

- Caller A `active:false` does not automatically mean caller B `active:false`.
- A future `nbf` token can transition from inactive → active.
- AS replication may not have converged yet.
- Random unique bad tokens give the negative cache high cardinality.
- AS HTTP 503/timeout is **not** a negative token result.
- A negative cache must not "turn" a network error into a future active entry.

If an attacker sends a random token every time, negative cache hits can be near 0. You need pre-auth rate limits, bounded admission, bulkheads, and an AS request budget.

## 35. L1 Caffeine vs. L2 Redis: Cost Comparison

```text
RS Pod 1 -> Caffeine L1 -> Redis L2 -> AS
RS Pod 2 -> Caffeine L1 -> Redis L2 -> AS
```

**L1:** fast local lookup, but per-pod duplicated state, harder invalidation, and per-instance memory.

**L2:** shares entries across pods, raises hit rate after autoscale, but adds Redis RTT, serialization, network/ACL/residency, and another dependency.

Must test:

1. An L2 entry with 2s left is not promoted to L1 with a 30s TTL.
2. L1/L2 share the same issuer/RS/caller/tenant partition semantics.
3. A Redis timeout does not grant `active:true`.
4. Stale positive cache is denied after `notAfter`.
5. Invalidation/epoch reaches all pods.
6. Cache values containing PII are protected and retained per policy.
7. Cold cache load spikes do not take down the AS.

**Adding caching is not guaranteed to be cheaper**: compare cache infrastructure cost + miss reduction + p99, not just cache hit rate.

## 36. Single-Flight to Prevent Stampede

When entry T expires and 100 concurrent requests miss:

```text
Without coalescing: ~100 introspection calls.
With per-context single-flight: ~1 call + 99 waiters.
```

Single-flight must be keyed by **trusted scoped cache key**, not just HMAC(T) if AS projections differ.

Test:

- Same T/same context → bounded AS calls.
- Same T/different AS caller → independent results.
- AS active:false → all waiters denied.
- AS error → all waiters fail closed, future cleaned.
- Cancellation/timeouts → no stuck references.
- Revoke event arrives while AS response is in-flight → stale response not inserted or used beyond policy.

Single-flight reduces bursts; **it does not extend TTL and does not replace domain ACLs**.

## 37. TTL Jitter May Only Shorten Hard Expiry

If 100,000 entries expire at the same instant, the AS can suffer a burst. You can randomize TTL **less than or equal to** the cap:

```text
configured max TTL 5s
actual TTL random from 3 to 5s
hard expiry still min(exp, revocation budget, claim budget)
```

Do not let randomization stretch the TTL to 6–8s if the budget is 5s. Also do not prefetch by reading production tokens from logs; tokens are credentials.

Traffic warm-up should rely on readiness, pool prewarming, load shaping, and AS scaling, not real user accounts/sensitive tracing.

## 38. Why a "Good" Cache Hit Can Be a Security Bug?

Suppose the AS returns:

```text
Orders caller + T -> active=true, scope=orders:read
Billing caller + T -> active=false
```

If the shared Redis key is only `HMAC(T)`, Billing can hit Orders' projection → AS call count drops and cache hit rate rises, yet authentication is wrong.

Proper test:

1. AS stub with caller-specific responses.
2. Seed the Orders cache.
3. Billing with the same T must not hit Orders' principal.
4. Verify Billing's AS caller is called or an equivalent fresh validated context is used.
5. Verify no Orders scopes/sub leaked.
6. Reverse request order; same deny behavior.

**Performance metrics cannot legitimize reuse across the wrong trust context.**

## 39. Revocation Events, Fences, and Operational Complexity

Model:

```text
AS token T revoked
  -> publish trusted event
  -> RS invalidate L1/L2
  -> current and future requests revalidate or deny
```

Risks:

- Duplicate, lost, late, or out-of-order events.
- A disconnected pod still holds a positive entry.
- An older in-flight AS `active:true` response arrives after invalidation and rewrites the cache.
- Redis restores an old snapshot.
- AS grant/session revoke semantics differ from access-token revoke.
- Epoch/tombstone is rolled back.
- Forged events cause DoS.

Add a **revocation fence / monotonic generation** if the system supports it, test atomic check+cache write, and measure actual revoke-to-deny under concurrency. Epoch is an internal design, not a mandatory RFC 7662 claim.

## 40. Measure Optimization Effectiveness Including Security Freshness

Before/after changes should not report only:

```text
p95 API latency: 150ms -> 70ms
AS request rate: 5.000/s -> 250/s
```

They must also report:

- `p99` and error rate when the AS is slow.
- Cache age distribution and positive stale window.
- Measured revoke-to-deny p95/p99/max from tests.
- `exp` boundary compliance.
- Invalid token false accept = 0 in negative tests.
- Tenant/issuer/RS cross-context cache reuse = 0.
- Fail-closed behavior when AS/cache is unavailable.
- Membership/owner ACLs still running.
- AS 429/503 rate, retry amplification, and pool queue wait.
- Cost of cache/Redis/ops compared to AS requests saved.

If latency drops while revoked tokens stay alive beyond policy, that is **not** a successful optimization.

## 41. Spring Security: Identifying the Actual Remote Call Point

Spring Security Resource Server checks Bearer tokens via `BearerTokenAuthenticationFilter` and an `AuthenticationManager`. For opaque tokens, `OpaqueTokenAuthenticationProvider` uses an `OpaqueTokenIntrospector` returning an `OAuth2AuthenticatedPrincipal` after the token has been verified.

```mermaid
flowchart LR
    R[HTTP request] --> B[BearerTokenAuthenticationFilter]
    B --> M[AuthenticationManager]
    M --> P[OpaqueTokenAuthenticationProvider]
    P --> I[OpaqueTokenIntrospector]
    I --> A[AS HTTP POST /introspect]
    I -->|verified principal| C[SecurityContext]
    C --> AU[Scope/tenant/ACL]
```

Spring Security documentation describes the Resource Server sending tokens for introspection on every request in the uncached model. `OpaqueTokenIntrospector` is a reasonable extension point to wrap observability/caching/validation, **not a place that allows dropping domain ACLs**.

If the app declares a custom introspector bean, verify whether the default Spring Boot configuration is still used. Do not raise TTL using a nonexistent property and assume caching is enabled.

## 42. Basic Spring Boot Opaque Token Configuration

A single AS/RS configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth/introspect
          client-id: orders-rs
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

Points to verify:

- `introspection-uri` matches the AS trust domain; HTTPS, hostname validation.
- `client-id/client-secret` are **RS introspection caller credentials**, not user access tokens.
- Secret is sourced from a secret manager/env, not committed to source.
- Outbound connection/read/deadline config exists per the **actual HTTP client implementation**.
- The Spring Security/Boot BOM version determines the API for customizing the HTTP client.
- The custom `OpaqueTokenIntrospector` path is actually used by the Resource Server.
- Do not assume the configuration above automatically sets up caching, bulkheads, or custom metrics.

Setting the right URI and secret makes AS calls succeed; **it does not automatically optimize QPS**.

## 43. Reusing the HTTP Client with Timeouts: Implementation Idea

For an introspection HTTP client, distinguish two levels:

```text
One reusable HTTP client / connection pool
  used by introspection requests
    per-request Basic caller credential
    shared transport TLS settings
    bounded pool connections
    bounded acquire/response/total deadlines
```

Some Spring Security versions provide a builder for `SpringOpaqueTokenIntrospector`, or allow supplying a `RestClient`/`RestOperations` with a custom HTTP request factory. Check against the **Spring Security reference/Javadoc matching your BOM** rather than copying an API from another version.

Pattern using the builder with client credentials:

```java
@Bean
OpaqueTokenIntrospector httpOpaqueTokenIntrospector(
        @Value("${app.security.introspection-uri}") String uri,
        @Value("${app.security.introspection-client-id}") String clientId,
        @Value("${app.security.introspection-client-secret}") String secret) {

    return SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
        .clientId(clientId)
        .clientSecret(secret)
        .build();
}
```

**This is a wiring example**, needing imports and dependencies matching your version. To configure timeouts/pool, create a reusable HTTP client/request factory and pass it through the constructor/builder appropriate for your application's implementation. `app.security.*` are custom properties, **not Boot auto-config keys**.

An HTTP AS stub test is needed to verify pooling/timeouts and correct credentials actually apply; testing `@ConfigurationProperties` is not enough.

## 44. Safe Caching Introspector Wrapper Architecture

A chain with clear responsibilities:

```text
Trusted AS registration selected
  -> CachingIntrospector with context-scoped key
       -> cache hit? verify absolute notAfter
       -> miss: delegate.introspect(rawToken)
  -> validate audience/issuer/tenant-bound policy
  -> build Authentication
  -> perform current membership/resource owner checks
```

**Order of validator and cache:** If the cache stores results before audience/tenant validation, every cache hit must run full validation. A lower-risk design is a decorator wrapping **a delegate introspector that already attaches a validator for the right RS registration**, caching only verified facts for the right trust context.

Do not cache an `OAuth2AuthenticatedPrincipal` fabricated from AS HTTP 503. Do not store/serialize `rawToken` in the cache key. Do not use a cache hit to escalate authority.

## 45. Pseudocode for an `OpaqueTokenIntrospector` Cache with Hard Expiry

An **illustrative** Java sample, intentionally omitting full concurrency/revocation plumbing:

```java
record CacheEntry(
    OAuth2AuthenticatedPrincipal principal,
    Instant notAfter
) {}

final class BoundedCachingIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector validatedDelegate;
    private final Cache<String, CacheEntry> cache;
    private final Function<String, String> hmacIndex;
    private final Clock clock;
    private final Duration maxTtl;

    BoundedCachingIntrospector(
        OpaqueTokenIntrospector validatedDelegate,
        Cache<String, CacheEntry> cache,
        Function<String, String> hmacIndex,
        Clock clock,
        Duration maxTtl
    ) {
        this.validatedDelegate = validatedDelegate;
        this.cache = cache;
        this.hmacIndex = hmacIndex;
        this.clock = clock;
        this.maxTtl = maxTtl;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // This instance is bound to one trusted issuer/RS/caller profile.
        String key = hmacIndex.apply(token);
        Instant now = clock.instant();

        CacheEntry old = cache.getIfPresent(key);
        if (old != null && now.isBefore(old.notAfter())) {
            return old.principal();
        }

        OAuth2AuthenticatedPrincipal verified =
            validatedDelegate.introspect(token);

        // No successful delegate result => no cache entry.
        Object rawExp = verified.getAttribute("exp");
        if (!(rawExp instanceof Number seconds)) {
            return verified; // Policy: no positive cache without exp.
        }

        Instant expiresAt =
            Instant.ofEpochSecond(seconds.longValue());
        Instant notAfter = now.plus(maxTtl);

        if (expiresAt.isBefore(notAfter)) {
            notAfter = expiresAt;
        }
        if (now.isBefore(notAfter)) {
            cache.put(key, new CacheEntry(verified, notAfter));
        }

        return verified;
    }
}
```

**Must understand the limitations of the sample:**

- `hmacIndex` must be HMAC-SHA256 **actually using a secret**, not hashing raw tokens or logging raw tokens.
- The cache is created **separately or key-scoped** for issuer/RS/caller/tenant profiles that can produce different AS responses.
- The delegate must validate token/audience/tenant policy **before** caching.
- `maxTtl` must be validated as positive, incorporating the revoke budget and clock margin; the illustrative code does not yet show these constraints.
- `exp` may not be returned by the AS; the sample does not positively cache if exp is missing, **and does not treat the token as expired on its own**.
- Production must handle `exp` overflow, invalid types, clock skew, cache capacity, and concurrency.
- An entry may remain in cache storage after `notAfter`, so **lookup must reject it**; eviction should still be configured.
- There is no single-flight, revocation fence, L2/Redis, or event invalidation in the sample.
- Do not use this cache for membership/owner decisions in place of authorization.
- `Instant.now()` after the delegate may need to be sampled after the call for accurate actual TTL; the illustrative code uses `now` before the delegate, which may cause earlier cache expiration. Production should read the clock after receiving the verified result.

This is **not a production-ready cache**; the key lesson is storing **absolute expiry** and failing closed rather than treating a cache hit as unlimited authorization.

## 46. Why Wrapping `OAuth2AuthenticatedPrincipal` Is Not Enough for Every Security Profile?

An introspection result may contain:

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "user-42",
  "aud": ["https://api.example.test/orders"],
  "cnf": {
    "jkt": "public-key-thumbprint"
  }
}
```

Caching token facts does not replace checking:

- Scope on the specific endpoint.
- Audience/issuer restrictions.
- Tenant-bound token/membership.
- Owner/ACL for the current order.
- DPoP proof for the **current request**, if the token is sender-bound.
- mTLS certificate binding for the **current connection**.
- Replay/nonce policy.
- Consent/grant/session state with separate freshness.

In particular, a cached `active:true` with `cnf` does not prove the DPoP signature/certificate of a subsequent request; sender possession must be verified per request.

## 47. Observability via Micrometer/OpenTelemetry

Create custom metrics with **low-cardinality tags**:

```text
oauth_introspection_duration_seconds
  tags: result=active|inactive|error
        issuer_group, resource_server, cache_level

oauth_introspection_attempts_total
  tags: outcome=success|timeout|as_401|as_429|as_5xx

oauth_token_cache_requests_total
  tags: result=l1_hit|l2_hit|miss|stale_rejected

oauth_introspection_inflight
  tags: caller_group

oauth_introspection_retry_attempts_total
  tags: reason=timeout|transient_5xx
```

These names are **application custom metrics**, not Spring defaults. For HTTP client metrics, OpenTelemetry has the standard name `http.client.request.duration`. Check semantic conventions versions if using older SDKs/collectors.

Do not use `sub`, user email, raw bearer token, token fingerprint, IP, or very high-cardinality tenant IDs as metric labels. For tenant SLAs, you can use **bounded tenant tier/region groups** and access-controlled traces/audits.

## 48. Distinguishing Hit Rate from Miss Latency

A dashboard showing only:

```text
cache hit rate = 95%
```

does not reveal:

- L1 vs. L2 hit rate.
- Latency on Redis hits.
- AS p99 latency on misses.
- Stampede frequency.
- Which tenants/issuers are experiencing cache misses.
- Redis CPU/network cost.
- Number of requests using cached metadata after revocation.
- Whether cache-key collisions are creating a fake "good hit rate."
- AS error-induced retries and false negatives.

With 95% hits and 5% misses, `p99 end-to-end` can still fall in the **remote misses** group; optimizing `p50` may look great while `p99` misses the SLO. You must inspect distributions split by hit/miss, endpoint, and peak hours.

## 49. Capacity Planning for Bursts, Not Just Averages

Assumption:

```text
Steady API request rate: 4.000 RPS
Expected cache hit: 95%
Steady AS calls:      200 RPS (no retries)

After L1/L2 flush, before cache warms:
Possible AS calls:   up to 4.000 RPS
```

**20 times** the steady AS QPS can appear temporarily. If the AS can only handle 500 RPS, a cold-start burst can trigger rate limits, retry amplification, and circuit breakers.

The design needs:

- Reduced simultaneous cache expiry/cold starts.
- Single-flight per scoped token.
- Bounded global AS concurrency and retries.
- Progressive traffic ramp-up, pod readiness.
- Separate AS capacity for login/token endpoints vs. introspection.
- AS resource scaling, queue/pool metrics.
- Chaos test "flush cache under peak traffic."
- Never increase TTL past the revoke budget to hide a bottleneck.

## 50. Cost When an AZ/Region Fails

Example topology:

```text
Region East:  AS endpoint healthy
Region West:  RS pods fail over into East
Redis West:   cache unavailable
```

Even with high steady-state cache hits, failover can cause:

- All West L1 caches to become cold.
- Cross-region RTT to increase.
- AS East to receive multiple times normal traffic.
- TLS/client pools to open anew simultaneously.
- Shared Redis East load to rise.
- Protected APIs to queue up.
- Authn 503s across multiple tenants simultaneously.

DR scenario tests should cover error budgets, cache rewarming policy, AS traffic shaping, and fail closed. Do not define failover as "read cached active forever" unless it is a specially approved security posture—and in that case document the revoked-token risk.

## 51. Proper Benchmarking: Defining Workload and Baseline

A meaningful benchmark needs to specify:

- API endpoint/method, number of RS hops.
- AS caller credentials/issuers/tenants.
- RPS/concurrency and request arrival pattern.
- Token cardinality and reuse frequency.
- Cache warm/cold, hit/miss distribution.
- HTTP keep-alive/pool/TLS settings.
- AS token-store state (hot/cold, valid/invalid tokens).
- Token payload/claim sizes and scope count.
- Business DB load.
- Read/write ratio and data volume.
- Region/zone, RTT, network impairment.
- Ramp-up, steady, cool-down durations.
- Error/retry/idempotency policy.
- Revoke events and AS outage phases.

You cannot compare test A at 100 RPS on localhost with test B at 5,000 RPS cross-region and conclude which library is faster.

## 52. Benchmark Stages: Cold, Warm, Spike, Fail

```text
Stage 1: Baseline
  cache disabled, stable AS, moderate RPS

Stage 2: Warm cache
  same token distribution, cache enabled

Stage 3: Cold start / deploy
  empty L1/L2, steady high RPS

Stage 4: Token churn
  one unique token per request

Stage 5: Spike traffic
  3x steady RPS, bounded burst duration

Stage 6: AS slow / 429 / 503
  injected latency + transient failure

Stage 7: Revocation
  active token revoked while cached

Stage 8: Recovery/failover
  AS returns, caches rewarm, retries stabilize
```

Each stage records p50/p95/p99, RPS, errors, AS calls/attempts, cache hit/miss, in-flight, pool wait, CPU/memory, revoke-to-deny lag, and zero unauthorized successes.

Avoid running high-traffic tests against a production AS without approval and traffic limits; use a load environment with equivalent trust config.

## 53. HTTP AS Stub and Fault Injection in Integration Tests

With WireMock/MockWebServer, you can simulate:

```http
POST /oauth/introspect
Authorization: Basic <test-only-client-secret>
Content-Type: application/x-www-form-urlencoded

token=it-valid-T
```

Responses:

```json
{"active":true,"scope":"orders:read","exp":1893499200}
```

```json
{"active":false}
```

```text
HTTP 401 (RS caller credentials wrong)
HTTP 429
HTTP 503
Connect/read timeout
Malformed JSON
```

Tests must verify:
- RS sends **form POST** with correct caller credentials.
- `active:false` does not retry and does not create a principal.
- AS 401/503/timeout fails closed, without blindly labeling the user token as revoked.
- Total duration/attempts are bounded.
- Cache-hit requests do not call the AS if fresh.
- Cache-miss requests call the AS once or per retry policy attempt limits.
- Do not use `MockMvc.with(opaqueToken())` to pretend the network was tested: that helper builds an Authentication directly.

## 54. Load Testing with Structured Token Reuse Traffic

A synthetic workload should include:

```text
60% requests reuse 100 hot tokens
25% requests reuse 2,000 warm tokens
10% requests use 10,000 cold tokens
 5% requests use unique token every time
```

Proportions are **illustrative** and must be tuned to the production distribution.

Run each workload with cache disabled, TTL=2s, TTL=5s, TTL=10s (only if all TTLs stay within the approved security budget). Do not pick a TTL merely because throughput rises; compare revoke-to-deny lag and false-positive access tests.

A workload using **only a single token for 30 minutes** produces an unrealistic cache-hit rate and hides cardinality issues.

## 55. Revalidation Cost and Token Revocation Churn

When tokens are frequently revoked or user memberships change, cache misses/invalidations rise.

```text
Authentication state:
  token T active at AS / expires at T_exp / revoked at T_revoke

Authorization state:
  Alice member tenant A until M_revoke
  Role changed at R_change
  Order owner changed at O_change
```

Optimizing the token introspection cache **does not automatically optimize membership/ACL**. Facts that change at other sources should have separate TTLs/epochs/invalidations.

If a sensitive request needs a **fresh membership DB lookup** every time, an AS cache hit may help but total authz latency stays high. You must measure and optimize the policy store independently.

## 56. Applicable Capacity Estimation Table

A worksheet template for engineering teams to fill with real numbers:

| Variable | Unit | Illustrative example | How to verify |
| --- | --- | ---: | --- |
| `λ_api` peak | request/s | 6,000 | API load balancer |
| Authenticated request fraction | % | 95% | Route/server metrics |
| Average introspection points/request | points | 1.2 | Distributed trace |
| Safe cache hit rate per point | % | 90% | Cache metrics |
| Attempts per miss incl retry | attempts | 1.05 | HTTP client attempts |
| AS average latency | ms | 40 | AS/client histograms |
| AS p99 latency | ms | 180 | AS/client histograms |
| Target AS headroom | % | 30% | Capacity policy |
| Max revoke freshness | s | 5 | Security policy |
| Max exp-aware cache TTL | s | ≤5 | Cache config/Clock tests |

Estimate:

\[
\lambda_{\mathrm{AS}} =
6.000 \times 0{,}95 \times 1{,}2 \times (1-0{,}90)\times1{,}05
= 718{,}2\ \text{calls/s}
\]

Under steady-state conditions, the AS needs to serve roughly **718 calls/s** according to the model. At 40ms average latency:

\[
N_{\mathrm{AS,inflight}}\approx718{,}2\times0{,}040\approx28{,}7
\]

About 29 in-flight operations **on average**, not a recommended pool configuration. With 30% headroom calculated on nominal capacity:

\[
\mathrm{AS\ capacity\ target}\ge
\frac{718{,}2}{1-0{,}30}
\approx1.026\ \text{calls/s}
\]

This is only a **steady-state estimate**; bursts/cold-cache/retry storms can be much higher. Validate capacity with load tests, AS database headroom, and failure scenarios.

## 57. The "Cost" of Different Error Types

The same HTTP responses from the AS have very different performance interpretations:

| AS observation | Meaning | Retry/caching |
| --- | --- | --- |
| HTTP 200 `active:true` | Token usable for AS caller, needs local policy | Bounded positive caching possible if profile allows |
| HTTP 200 `active:false` | Token not usable for caller | No retry; very cautious negative TTL if allowed |
| HTTP 401 caller credential | RS–AS authentication/config issue | Do not retry same secret; alert, fail closed |
| HTTP 403 caller policy | AS does not allow caller to inspect | Do not pretend token inactive; fail closed |
| HTTP 429 | AS caller is rate limited | Bounded retry/backoff if contract allows |
| HTTP 500/503 | AS transient failure | Bounded retries; do not create principal |
| TLS/timeout | AS trust/network unavailable | Fail closed, alert/limited retries |
| Malformed `active`/claims | AS response protocol invalid | Do not create principal if unvalidated |
| Circuit breaker open | No fresh verification available | Fresh cache per policy or fail closed |

If a system turns AS timeouts into `active:false` and caches them for 10 minutes, it creates an availability issue and masks the AS outage. If a timeout causes the app to default to `active:true`, that is a **security failure**.

Measure **business denied requests** and **authentication dependency failures** separately; do not mix them into a single "token_invalid" error metric.

## 58. Case Study 1: Cache Improves p50 but p99 Still Exceeds SLO

Assumption:

```text
API target p99 < 120 ms
Business/edge steady latency: 30 ms
Introspection hits (95%): ~0.5 ms local
Introspection misses (5%): ~170 ms at AS p99
```

Qualitative result:

- API `p50` is very fast because most requests hit the cache.
- API `p95` may sit near the hit/miss distribution boundary.
- `p99` is likely still dominated by remote misses, exceeding 120 ms.
- A good mean latency does not guarantee the tail-user experience.
- Increasing TTL may raise the hit rate but widens the stale revocation window.
- Retrying misses while the AS is slow makes p99 worse.

Investigation plan:

1. Trace the exact `p99` requests, tagging `l1_hit/l2_hit/as_miss`.
2. Measure pool wait and AS p99 separately.
3. Check AS cross-region RTT, token store locks, cold connections.
4. Increase AS capacity/connection reuse, coalesce duplicate misses.
5. If extending cache TTL, obtain security owner approval per revocation budget.
6. Regression-test revoked tokens and `exp`.
7. Re-measure p99 with the same token distribution/traffic shape.

Lesson: **a good p50 does not mean remote introspection has left the critical path at p99**.

## 59. Case Study 2: Retry Storm When the AS Is Rate Limited

Suppose the AS can serve 1,500 introspection calls/s at target latency, yet the RS is sending 2,000 misses/s. The AS returns 429/503 for a portion of requests.

Mistake:

```text
2.000 misses/s -> 429/503
Every failure retried 3x without jitter
Actual AS offered load grows far above 2.000/s
Pool wait increases -> timeout -> more retries
Circuit breaker misclassifies active:false as failure
All clients refresh tokens due public 401 invalid_token
```

Failure layers:

- Availability: clients do not receive protected data.
- Performance: p99 spikes, threads/pools saturate.
- Security: if "rescued" with default allow, unverified tokens are granted access.
- Correctness: AS caller 429/503 is misclassified as invalid token.
- Cost: AS/DB CPU and egress increase while useful traffic drops.

Remediation/tests:

1. Bounded AS concurrency and global retry budget.
2. Clear response timeout + total deadline.
3. Classify `active:false` as token rejection, not breaker failure.
4. Retry only transient cases, backoff+jitter; respect quota.
5. Do not let client SDKs refresh tokens due to a dependency 503.
6. Test burst/cold-cache with an AS stub and load harness.
7. Fail closed when no verified fresh state exists.
8. Measure `attempts_per_miss`, AS offered load, queue depth, and time-to-recovery.

**Resilience does not mean "retry as many times as possible."**

## 60. Matrix of 64 Test Cases for Remote Introspection Overhead

| # | Condition | Outcome/metric to prove |
| --- | --- | --- |
| 1 | Cache disabled, 1 RS, 1 request | 1 introspection call if request requires authn |
| 2 | 1,000 RPS no cache | AS QPS matches request arrival, no hidden multiplier |
| 3 | 90% safe cache hit | AS miss rate drops accordingly under matching token reuse |
| 4 | Very high cache hit rate yet bad p99 | Traces separate miss vs. hit tail |
| 5 | L1 Caffeine warm | No HTTP AS call on fresh hit |
| 6 | L1 miss, L2 Redis hit | No AS call, L2 latency measured |
| 7 | L1/L2 miss | Correct AS caller and form request |
| 8 | Distinct token every request | Cache effectiveness drops, no fabricated hits |
| 9 | Hot token reused continuously | No extra AS call while TTL remains |
| 10 | Cache entry hard notAfter passed | Must revalidate or deny |
| 11 | Repeated hits near expiry | Does not reset TTL |
| 12 | Cached `exp` before local TTL | Does not accept/cache past exp |
| 13 | AS does not return `exp` | No infinite cache assumption |
| 14 | Negative `active:false` | Deny, no unnecessary retry |
| 15 | Negative cache key caller A vs. B | No cross-projection reuse |
| 16 | Token-state cache issuer A vs. B | No cross-issuer positive reuse |
| 17 | Token-state cache Orders vs. Billing | No cross-RS scope/subject mix |
| 18 | Token-bound A presented at B | DENY, cache does not escalate privileges |
| 19 | Global token membership B revoked | DENY per membership freshness |
| 20 | Same raw T different AS caller | Correct per-caller introspection |
| 21 | HMAC index generated | No raw token in Redis key/log |
| 22 | Cache HMAC key rotated | Old entries do not extend expiry |
| 23 | L2->L1 copy with 2s left | Max 2s additional cached validity |
| 24 | Redis failure with L1 fresh | Reuse only if policy permits |
| 25 | Redis failure with L1 expired | Fail closed on AS miss/outage |
| 26 | AS outage with cache disabled | Fail closed, no principal |
| 27 | AS outage with positive cache expired | Fail closed, no stale allow |
| 28 | AS outage with approved fresh cache | Enforce absolute expiry and ACL |
| 29 | AS HTTP 200 `active:false` | Token rejected; not dependency outage |
| 30 | AS HTTP 401 wrong caller secret | Not mistaken for expired user token |
| 31 | AS HTTP 429 | Retry budget bounded |
| 32 | AS HTTP 503 | No fail-open, classify unavailable |
| 33 | AS read timeout | Total deadline bounded |
| 34 | AS connect timeout | Total deadline bounded |
| 35 | AS TLS trust failure | Do not disable certificate checks |
| 36 | Pool exhausted | Bounded acquire queue/wait |
| 37 | 20 pods each pool 100 | Global in-flight capacity budget observed |
| 38 | HTTP client recreated each request | Test/instrumentation catches connection churn |
| 39 | Warm connection pool | Handshake rate drops vs. cold baseline |
| 40 | Mixed AS hosts/credentials | Correct caller isolation; no secret mix |
| 41 | Token with long scope/claims | Parse cost/memory bounded |
| 42 | AS token store cold | Record AS DB read latency |
| 43 | 100 concurrent misses same T | Single-flight avoids huge duplicate calls |
| 44 | 100 misses with different trust contexts | No cross-context coalescing |
| 45 | AS returns active:false to all waiters | All denied |
| 46 | AS timeout in single-flight | All waiters fail closed, futures cleaned |
| 47 | Cache entries expire simultaneously | Bounded AS spike/jitter within hard TTL |
| 48 | AS revoke during inflight active result | No cache resurrection beyond fence policy |
| 49 | Revocation event lost/delayed | Revoke visibility SLO measured |
| 50 | Redis restored old snapshot | No revoked/expired entry resurrection |
| 51 | AS outage at same time as cold cache | Graceful denial, no allow fallback |
| 52 | New pods autoscale rapidly | No uncontrolled AS connection surge |
| 53 | One AZ fails over to other region | Cross-region RTT/AS saturation measured |
| 54 | Two RS hops serially introspect | Logical request AS calls measured |
| 55 | Gateway validates token then downstream | Downstream trust boundary still valid |
| 56 | Local scope check after token cache hit | No bypass of authorization |
| 57 | Tenant owner/ACL check after hit | No cross-tenant/business data leak |
| 58 | DPoP cached token, proof invalid | DENY despite cached active |
| 59 | mTLS cached token, cert wrong | DENY despite cached active |
| 60 | Metrics labels include raw bearer | Privacy test fails |
| 61 | APM includes AS Basic secret/form body | Privacy test fails |
| 62 | AS p99 slow while API p50 good | End-to-end p99 identifies bottleneck |
| 63 | Retry attempts increase during AS 503 | Alert on amplification, bounded |
| 64 | Valid token, healthy AS, correct resource | Authenticated positive path works |

**Test design:** performance rows require benchmarks with clear workloads and baselines; security rows require negative assertions on **no principal/data/side effects**; cache rows require a fake Clock and possibly multi-pod Redis integration. Never "mock AS to always return active:true" and declare all caching/resilience verified.

## 61. Safe Performance Implementation Checklist

### Measurement and Estimation

- [ ] Measured actual authenticated RPS, fan-out, and AS attempts/miss.
- [ ] Clear visibility into AS p50/p95/p99, client pool-wait/connection metrics, and API p99.
- [ ] Classified L1/L2 hits, misses, AS active/inactive, and AS errors.
- [ ] Distinguished mean latency vs. percentile of the sum.
- [ ] Little's Law used only to understand in-flight/queues, not to pick thread counts directly.
- [ ] Capacity budget covers AS, token store, DB, and login/token endpoints.
- [ ] Tested cold-cache, autoscale, failover, retry storms, and token churn.
- [ ] Estimated AS calls/day, compute, egress, and cache/ops costs from real numbers.

### Connections, Timeouts, Retries

- [ ] Reuse HTTPS client/connection pool; validate TLS.
- [ ] Measure connect, read, pool acquire, and total operation deadline.
- [ ] Total authn budget fits within the API deadline.
- [ ] Do not create unlimited threads, pending calls, or queues.
- [ ] Retries have cap/backoff/jitter; never retry `active:false`.
- [ ] AS 401 caller credential errors trigger alerts, not user-revoked labels.
- [ ] AS 429/503/timeouts are distinguished and fail closed.
- [ ] Circuit breaker does not treat invalid tokens as an AS outage.
- [ ] No default authenticated principal when the dependency is down.

### Cache and Freshness

- [ ] Positive cache stores verified token facts, not raw tokens.
- [ ] `exp` is a hard cap if present in the response; missing exp does not become infinite TTL.
- [ ] TTL is further bounded by revoke/claim freshness and clock margin.
- [ ] Cache hits do not extend positive TTL.
- [ ] Cache key includes issuer/RS/caller/tenant profile when results depend on them.
- [ ] Membership/decision/response caches use separate tenant/owner scopes.
- [ ] Negative cache has appropriate TTL/admission/caller context.
- [ ] L1/L2 keep the same absolute notAfter, without resetting TTL on copy.
- [ ] Single-flight coalescing keys on the right trust-context key.
- [ ] Invalidation/epoch fence prevents delayed responses from resurrecting entries.
- [ ] Redis restore/cold start/evictions do not fail open.
- [ ] DPoP/mTLS proofs and ACLs are still checked on cached state hits.

### Spring/Observability and QA

- [ ] Spring Security bean actually wires the right `OpaqueTokenIntrospector`.
- [ ] Do not assume Boot config includes custom caching/timeouts/metrics automatically.
- [ ] WireMock/MockWebServer HTTP AS contract tests are in place.
- [ ] `opaqueToken()` helper is not used to claim remote calls were tested.
- [ ] Tests cover scope/audience/tenant and wrong-caller projections.
- [ ] Dashboards cover p99, AS errors, retry amplification, pool queue, and cache age.
- [ ] Metric tags are bounded; no raw token/sub/email/PII.
- [ ] Benchmarks compare under identical token distribution/topology/load.
- [ ] Tests cover AS outage + expired cache and revoke-to-deny.
- [ ] Security owner approves every change to TTL/revocation semantics.
- [ ] Release gate runs tests that fail if the cache drops context or accepts an expired T.

## 62. Self-Check Questions

**1. Why does remote introspection increase latency?**  
It adds an AS HTTP round trip, TLS/pool wait, AS processing/token-store lookup, and parsing onto the critical path.

**2. Does an opaque token force the RS to call the AS on every request?**  
If verification is required and there is no cache or alternative security contract, usually yes; caching per RFC 7662 can be used with a freshness trade-off.

**3. Is AS HTTP 200 `active:false` a service failure?**  
No. It is a valid introspection response for a token unusable by the current caller.

**4. Why can you not infer `p95 API = p95 AS + p95 DB`?**  
The percentile of a sum depends on distributions and correlation; you must measure end-to-end.

**5. 2,000 calls/s and 45ms average latency correspond to how many in-flight operations under Little’s Law?**  
Roughly 90 operations.

**6. 5,000 API RPS, 95% safe hit, one AS check/request, no retries → how many AS RPS?**  
Roughly 250 calls/s under the simple model.

**7. Does a 99% cache hit rate guarantee good API p99?**  
No. The 1% misses can still determine p99 and remain exposed to AS tail latency.

**8. What does RFC 7662 require if the AS response contains `exp`?**  
The response must not be cached past exp.

**9. What risks does a long cache TTL carry?**  
Extending stale state across revocations and claim/membership/policy changes.

**10. Why is expire-after-access dangerous for a positive token cache?**  
Continuous requests can reset expiry and prolong revoked access.

**11. Why not use the raw token as a Redis key?**  
Bearer tokens are credentials; cache dumps/logs can expose them for replay.

**12. Is a cache key based solely on HMAC(T) sufficient?**  
No, when the AS response depends on issuer, RS caller, resource, or tenant trust context.

**13. What happens when the AS is down and the cache is expired?**  
Fail closed; do not fabricate a principal.

**14. How does single-flight reduce cost?**  
It coalesces multiple concurrent misses for the same token/trust context into one in-flight call.

**15. Should `active:false` be retried to improve availability?**  
No. It is a token rejection; retrying only adds load.

**16. Should a circuit breaker count every invalid token as an AS error?**  
No; otherwise an attacker can trip the breaker OPEN using random bad tokens.

**17. Does switching from a Servlet client to reactive eliminate AS latency?**  
No; it can reduce blocked threads but does not remove the network hop or AS capacity limits.

**18. Why is a benchmark using only one hot token unreliable?**  
It creates an unrealistic cache hit rate, hiding cache-cardinality and cold-token misses.

**19. What conditions allow a cache optimization to be considered successful?**  
Reduced latency/calls/cost while still honoring `exp`, revoke-to-deny, audience/tenant/ACL, fail closed, and privacy.

**20. Core takeaway?**  
**Measure end-to-end cost; reduce remote calls and queues/handshakes/retries in a controlled way; never turn a cache hit or AS outage into unverified access.**

## 63. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS–AS introspection protocol and caching considerations.
- [RFC 7662 `2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): HTTP POST, form-urlencoded token, token_type_hint.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active, caller-specific projection, and caching.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): revoke liveness, stale cache, hard `exp`.
- [RFC 7662 `5 — Privacy Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-5): limiting PII exposure in introspection results.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token/grant revocation semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer request/challenge; preventing token leaks.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): replay prevention/audience/sender restriction.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource-specific audience.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender binding and request proofs must not be cached as blanket permission.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, default AS check, customization.
- [Spring Security — Servlet Resource Server Architecture](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): authentication filter/provider pipeline.
- [Spring Security — MockMvc OAuth 2.0 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` mock Authentication and testing limitations.
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive AS introspection pipeline.
- [OpenTelemetry — HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): `http.client.request.duration` and network/client metrics.
- [OpenTelemetry — HTTP Spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP client spans, retries/redirects.
- [Caffeine — Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction): expire-after-write, expire-after-access, and cache policies.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): server-side key TTL.
- [WireMock — Fault Simulation](https://wiremock.org/docs/simulating-faults/): latency, network faults, and AS HTTP stubs.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default and per-resource authorization.
- [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): trust-bound tenant context and cache/data isolation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): never log tokens, secrets, or PII.
- [Little’s Law — Queueing Theory Reference (Wikipedia overview)](https://en.wikipedia.org/wiki/Little%27s_law): `N=λW` for stable systems, understanding concurrency/queueing.

> **Key Takeaway:** **The cost of remote introspection is not just one HTTP RTT**; it increases AS QPS, network/TLS/connection-pool waits, concurrency, token-store IOPS, and tail latency, especially with multiple RS hops, retries, or cache cold starts. **Measure before optimizing** using AS attempts/miss, end-to-end p50/p95/p99, `http.client.request.duration`, pool queues, cache hits/misses, and AS error categories. Connection reuse, deadlines, bounded retries, single-flight, and L1/L2 caches can reduce overhead, but RFC 7662 requires never caching past `exp`, and security policy must still enforce stale-revoke bounds, issuer/RS caller/tenant contexts, ACLs, and sender proof. **When the AS cannot verify a token and there is no verified fresh cache entry, the Resource Server must fail closed; low latency must never be bought with unauthorized access.**
