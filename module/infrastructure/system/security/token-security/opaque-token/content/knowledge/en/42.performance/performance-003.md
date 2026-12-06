# Resource Server Throughput

> **Chapter:** Performance  
> **Lesson:** Resource server throughput  
> **Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` — understand opaque access tokens vs. JWTs, how a Resource Server verifies tokens via OAuth 2.0 introspection, scope/audience/expiration/revocation checks, caching, and fault tolerance.  
> **Goal:** Independently measure and explain the **sustainable throughput of a Resource Server (RS)** when processing Bearer opaque access tokens; design meaningful benchmarks, locate bottlenecks across CPU/JVM/HTTP pools/AS/DB, and make optimization decisions **without skipping authentication, without violating audience/scope/tenant/ACL, and without failing open when the AS fails**.

## 1. What is “Resource Server Throughput”?

**Throughput** is the amount of work a Resource Server processes per unit of time. For a REST API, it is usually measured in requests/second (RPS), but the definition must be clear:

- **Offered load**: the number of requests/s that the load generator actually *sends in*.
- **Received RPS**: the number of requests/s reaching the listener after the gateway/WAF/rate limit.
- **Completed RPS**: the number of responses/s the RS returns within the measurement interval, including 2xx/4xx/5xx.
- **Authorized successful RPS**: the number of operations authenticated, authorized, and successfully processed according to the API contract.
- **Useful business throughput**: the number of completed business operations, for example orders created/s, which may differ from RPS due to retries, polling, caching, or batching.
- **Sustainable throughput**: the load that can be sustained after warm-up **without allowing latency, errors, queues, and resources to grow uncontrollably**.

An API returning `401` for 100.000 junk tokens per second may have **high HTTP throughput** but **zero useful business throughput**. Conversely, a system with 6.000 successful RPS and a p99 of 80ms may be better than a system that “reaches 9.000 RPS” but times out 40% of requests.

The goal must be tied to **workload, success definition, SLO, and security invariants**.

## 2. Resource-consuming pipeline of a Bearer request

```mermaid
flowchart LR
    C[OAuth client] --> E[Gateway/LB]
    E --> F[Spring Security filter]
    F --> B[Bearer token resolver]
    B --> AM[Authentication manager]
    AM --> CACHE{Valid cached token fact?}
    CACHE -->|Miss| AS[AS RFC 7662 introspection]
    CACHE -->|Fresh hit| P[Verified principal]
    AS -->|active=true| P
    AS -->|active=false| DENY[401 deny]
    AS -->|unavailable| FAIL[Fail closed]
    P --> A[Audience / scope / tenant / ACL]
    A -->|Deny| FORBID[403/404]
    A -->|Allow| DB[DB / business code]
    DB --> OUT[2xx response]
```

Each request can use CPU to parse headers, serialize JSON, run cryptographic metadata checks, store SecurityContext, call the AS over HTTP, check authorities, call the DB, and build the response. **An opaque token is not by default a JWT decoded locally at the RS**; Spring Security typically uses `OpaqueTokenIntrospector` to call the AS if there is no cache/custom mechanism.

Different layers in the pipeline have **different resource pools and throughput ceilings**. When one layer saturates, end-to-end throughput does not increase even if another layer is scaled.

## 3. Throughput and concurrency are not the same

Three concepts must be distinguished:

| Quantity | Symbol | Unit | Question |
| --- | --- | --- | --- |
| Arrival/offered rate | `λ_in` | requests/s | How many requests arrive per second? |
| Completion rate | `λ_out` | responses/s | How many requests finish processing per second? |
| Concurrency/in-flight | `N` | operations | How many requests are waiting/being processed? |
| Response time | `W` | seconds | How long does a request stay in the system? |
| Saturation | `U` | ratio | Which resource is near its limit? |

Concurrent clients can be increased from 100 to 1.000 while **throughput does not increase**, if the AS or database is already saturated. In that case, requests only queue longer, p99 rises, and timeouts occur.

A load test that “reaches 10.000 virtual users” does not prove 10.000 RPS was achieved. You must measure **completed requests/s, status mix, latency distribution, and backend work**.

## 4. Maximum throughput differs from maximum *sustainable* throughput

A typical curve when increasing load:

```text
Offered RPS     Achieved RPS     p99 latency      Error rate
  500              500              35 ms             0.0%
1,000            1,000              40 ms             0.0%
2,000            2,000              55 ms             0.1%
3,000            2,950             105 ms             1.7%
4,000            3,020             400 ms            24.5%
6,000            3,000           1,200 ms            50.0%
```

These are **hypothetical numbers** to illustrate the “knee”/breaking point. Peak completed RPS around 3.020 is **not** suitable capacity for the SLO if p99 has already exceeded the threshold.

A measurable definition:

\[
T_{\mathrm{sustainable}}=
\max\{\lambda_{\mathrm{completed\ useful}}:
p99 \le L_{\mathrm{SLO}},
e \le e_{\mathrm{budget}},
\text{queues bounded, security invariants hold}\}
\]

This function is only an **operational definition**; the success rate conditions, latency window, resource limits, and stability requirements must be agreed upon by the team before benchmarking.

## 5. Observe the “knee” instead of only looking for the highest RPS

When systematically increasing load, record:

- Successful throughput and all statuses separately.
- `p50/p90/p95/p99` by endpoint, tenant-tier, and cache hit/miss.
- Active threads, pool queue, HTTP AS connections, outbound requests.
- CPU saturation, container throttling, heap, GC pauses.
- DB pool utilization, slow queries/locks.
- AS 429/503, AS introspection latency, and retry amplification.
- Memory growth, rate of uncompleted requests, resets/timeouts.
- Error proportions `401/403` (legitimate) vs unexpected `5xx`/client timeouts.

The **knee** is the region where completion rate starts flattening while latency/saturation rises rapidly. Choose a target throughput **below the knee with headroom and verified failure scenarios**, rather than declaring capacity based on a random 30-second peak.

## 6. Little’s Law: relating throughput to in-flight requests

In steady state:

\[
N \approx \lambda_{\mathrm{completed}}\times W
\]

For example, an RS serves **2.500 requests/s** with an average response time of **80ms = 0,08s**:

\[
N \approx 2.500\times0{,}08=200
\]

The estimate is about **200 average in-flight requests** within the measured system boundary. If average latency rises to 240ms at the same throughput, in-flight requests are close to **600**.

Little’s Law **does not say to set 200 server threads**: it describes the amount of work currently in the system including waiting, processing, and I/O. A synchronous Servlet may need threads for waiting requests depending on configuration; WebFlux can hold more in-flight operations with fewer threads but is still subject to AS/DB/socket constraints.

## 7. Processing chain limits: the bottleneck determines throughput

A minimal model for a serial pipeline:

\[
T_{\mathrm{RS}}\lesssim
\min\left(
T_{\mathrm{edge}},
T_{\mathrm{authn}},
T_{\mathrm{authz}},
T_{\mathrm{business}},
T_{\mathrm{egress}}
\right)
\]

Assuming each layer has independent capacity:

| Layer | Estimated capacity |
| --- | ---: |
| Edge/gateway | 12.000 RPS |
| RS CPU/security filters | 9.000 RPS |
| AS introspection (after hit rate) | 4.500 effective API RPS |
| Database/ACL queries | 6.000 RPS |
| Response egress | 10.000 RPS |

Increasing RS CPU from 9.000 to 15.000 RPS **will not** push the system past **4.500 effective RPS** if the AS remains the bottleneck.

The `min` formula is an approximation when there is no feedback, retries, warm/cold cache transitions, or fan-out. In real systems, queueing, backpressure, and interdependent state make bottlenecks more complex. Load testing is required to confirm.

## 8. Authn throughput differs from authorization throughput

Two stages:

1. **Authentication** checks Bearer token `active`, issuer, audience, expiration, and token profile.
2. **Authorization** checks scope, tenant membership, owner/ACL, principal kind, and business constraints.

An introspection cache can help `T_authn`, but if every request still has to read tenant/owner permission tables in the DB, `T_authz` can become the bottleneck.

Do not cut domain authorization to raise throughput. You can optimize query plans/indexes, batch entitlements, or use a bounded authorization cache **keyed accurately to subject/tenant/resource/action/policy version** and invalidation budget.

Cached `active:true` is **not** permanent permission to access every endpoint.

## 9. The difference between 401 throughput and 2xx throughput

An attacker sending non-existent random tokens can cause the AS to return `active:false` with HTTP 200, and the RS to return `401`. This load still consumes:

- TCP/TLS ingress, header parsing.
- Bearer resolver/filter.
- Introspection HTTP client (if not safely rejected early).
- AS token lookup and caller auth.
- Logging, metrics, and error serialization.

In benchmarks, measure all of:

```text
total_completed_rps
authenticated_authorized_2xx_rps
legitimate_denial_401_403_rps
invalid_bearer_attack_rps
unexpected_5xx_rps
client_timeout_rps
```

A valid `401` is **not** a service availability failure in the same sense as `500`, but too many `401`s also consume AS capacity and can DoS legitimate users. Rate-limiting, bounded per-caller cost, and monitoring are needed.

## 10. Throughput per pod and non-linear scale-out

Suppose 1 RS pod handles 1.500 successful RPS in a test with spare AS/DB capacity. One might expect 4 pods ≈ 6.000 RPS. However:

- 4 pods contend for the same AS client quota.
- 4 pods contend for the same DB pool/row locks.
- Unshared L1 token cache increases AS calls after scaling.
- Kubernetes CPU quotas cause different throttling behavior.
- Load balancer distribution/sticky sessions are uneven.
- Shared Redis/AS TCP connection pools hit limits.
- Requests involve multiple AS hops and upstream service calls.
- Global per-tenant rate limits cap effective throughput.

Measure **scale efficiency**:

\[
E(n)=\frac{T(n)}{nT(1)}
\]

For example `T(1)=1.500`, `T(4)=4.800`:

\[
E(4)=\frac{4.800}{6.000}=0{,}8=80\%
\]

Do not treat 80% as a universal standard benchmark. You must compare **the same load mix, AS/cache state, data size, hardware class, and SLO**, not just replica count.

## 11. CPU-bound throughput: parsers, serialization, filters

In a Java RS, CPU can be spent on:

- TLS termination if not offloaded.
- JSON serialization/deserialization.
- Logging/tracing overhead.
- Audience/scope/tenant validation loops.
- Repeated token fingerprint/HMAC computation.
- ACL mapping, database row transformations.
- Spring Security filter/method-security proxy overhead.
- Repeated creation of HTTP clients, Objects/Collections.
- Excessive exception creation/stacktrace formatting.
- Garbage collection due to high allocation rate.

A simple test **without AS network calls** can establish a CPU/pipeline baseline, but you must distinguish test `opaqueToken()` principal injection from actual production authentication.

Profile under load using Java Flight Recorder, async-profiler, or an appropriate APM tool; do not infer a CPU bottleneck solely from 70% total CPU if one core is hot, cgroup throttling, or GC pauses are the real limit.

## 12. I/O-bound throughput: threads waiting on AS and DB

A Servlet RS using a synchronous HTTP client can hold a request thread while waiting for introspection. When the AS is slow, the number of waiting threads rises even though RS CPU is low.

```text
AS average round trip = 60 ms
RS protected traffic = 3.000 RPS
Assume one remote introspection per request
Average concurrent AS operations ≈ 3.000*0.060=180
```

If the HTTP client pool only allows 50 active AS requests and has no bounded queue, the rest must wait, causing p99 to rise. Yet you should not immediately set 180 connections: **the AS may not withstand that level of concurrency**, and HTTP/2 multiplexing changes the socket ↔ in-flight request relationship.

What to measure:

- Pool acquire wait.
- Active in-flight introspection.
- AS processing capacity.
- Server busy threads and queue.
- Deadline/timeouts.
- RS CPU when wait increases.
- End-to-end useful RPS.

## 13. AS quota becomes the RS throughput ceiling

Let:

- `T_AS`: AS capacity for processing introspection attempts/s within SLO.
- `h`: fresh cache hit ratio per check.
- `n`: number of introspection points per logical API request.
- `a`: average AS HTTP attempts per miss, including retries.

Under the same traffic mix and with no other bottleneck:

\[
T_{\mathrm{RS,AS-limited}}\approx
\frac{T_{\mathrm{AS}}}{n(1-h)a}
\]

For example, the AS safely accepts **800 calls/s**, one RS check/request, 80% hit rate, 1,05 average attempts/miss:

\[
T_{\mathrm{RS,AS-limited}}\approx
\frac{800}{1\times0{,}20\times1{,}05}
\approx3.810\ \mathrm{RPS}
\]

**Do not commit to 3.810 RPS**: edge, JVM, DB, and p99 still remain; the hit rate during bursts/cold-start can drop sharply.

## 14. Sensitivity table: same AS capacity, different hit rates

Assuming `T_AS=1.000 calls/s`, `n=1`, `a=1` and requests require authn:

| Fresh hit rate | AS calls / API request | AS-limited useful API RPS (theoretical) |
| --- | ---: | ---: |
| 0% | 1,00 | 1.000 |
| 50% | 0,50 | 2.000 |
| 80% | 0,20 | 5.000 |
| 90% | 0,10 | 10.000 |
| 95% | 0,05 | 20.000 |
| 99% | 0,01 | 100.000 |

The table does **not** say a 99% cache makes a real RS reach 100.000 RPS: it is only the **AS-limited ceiling** in a model that ignores all other bottlenecks, and the cache hit rate must be valid under security policy.

If tokens are freshly issued on every request, the hit rate is very low. If AS projection depends on issuer/RS caller, do not cheat with a shared cache using the wrong trust context just to get a high hit rate.

## 15. Formula including AS calls from gateway and downstream

Suppose a logical request flows:

```text
Client -> Gateway -> Orders -> Billing
```

The Gateway checks the token once, Orders once, Billing once. If the same token passes through all three but has separate AS caller/audience projections, `n≈3` before caching.

For example 4.000 logical RPS, no cache:

\[
\lambda_{\mathrm{AS}}\approx4.000\times3=12.000\ \mathrm{calls/s}
\]

If each hop has `h=90%` and `a=1` (only when those cache hits are valid), about 1.200 AS calls/s remain.

An optimization saying "the gateway already checked it, skip checking downstream" **can break the trust boundary**. Only do so with a design for workload identity, signed/trusted identity propagation, downstream audience/delegation, and independent authorization; never accept raw spoofable headers.

## 16. Retry amplification shifts the throughput ceiling

Suppose normal `a=1`, but the AS is overloaded so each miss is retried twice (`a≈3` attempts). With 4.000 RPS, 80% hit rate, one introspection point:

```text
Normal AS attempts = 4.000*0.20*1 = 800/s
Outage/retry storm  = 4.000*0.20*3 = 2.400/s
```

More retries starve the AS of capacity further, the RS holds connections longer, and error rate increases. You need bounded retries, jitter/backoff, a circuit breaker, per-AS bulkhead, and a global retry budget.

**Do not retry `active:false`**; it is an inactive-token result, not an AS service failure. **Do not map AS timeouts to `invalid_token`** because clients may continuously refresh/login and trigger a second storm.

## 17. Open-loop vs closed-loop load generation

**Closed-loop:** a virtual user sends a request, waits for a response, pauses for think time, then sends the next request. When the server slows down, users send fewer requests → arrival rate drops automatically.

**Open-loop/constant arrival rate:** the tool attempts to generate requests on a predetermined RPS schedule, independent of response time. When the server slows down, concurrency grows, exposing queueing/saturation.

Example:

```text
Closed-loop 500 VUs -> server slows -> effective offered RPS falls.
Open-loop target 5.000 RPS -> arrival attempts persist -> queues grow.
```

To find **sustainable throughput**, test **constant arrival rate** with sufficiently large VUs and inspect the dropped iterations metric. To simulate 200 concurrent users with realistic think time, closed-loop is still useful, but do not use it as evidence of peak capacity when offered load drops below target.

## 18. Coordinated omission hides tail latency

**Coordinated omission** occurs when the load generator waits for slow results and fails to send new requests on schedule, leaving periods where the server is stalled with few or “missing” latency samples.

Symptoms:

- Tool reports 1.000 RPS target but actual offered rate drops when p99 rises.
- Not enough threads/VUs to generate sufficient arrivals.
- Dropped/scheduled iterations are omitted from the report.
- Endpoint p99 looks decent while the AS is already saturated.

You must:

1. Define planned vs actual arrival rate.
2. Measure request scheduling delay and dropped iterations.
3. Use an appropriate load model (e.g., k6 constant-arrival-rate).
4. Record client errors/timeouts, not just successful response durations.
5. Use latency histograms on **both server and load generator**, and cross-check them.
6. Never publish capacity from a generator-bottlenecked test.

An honest benchmark must state **whether the tool actually generated enough load**, not just a p99 screenshot.

## 19. Percentiles p95/p99 and tail amplification

A service has AS p50 of 15ms but p99 of 250ms. If the Orders endpoint also has DB p99 of 150ms and gateway p99 of 50ms, end-to-end p99 can exceed the budget significantly. **You must not compute total p99 by simply summing component p99s**; the percentile of a sum depends on correlation.

Measure end-to-end traces on the same request, including:

```text
api_request_total
  gateway_duration
  bearer_authn_duration
    AS_http_client_duration
    connection_pool_wait
    cache_lookup
  domain_authorization_duration
  business_db_duration
  response_serialization_duration
```

The names above are **illustrative logical spans**, not a claim that Spring Boot emits all of them out of the box.

CPU throttling, waiting HTTP pools, or shared Redis on a few pods can cause a **long tail** even while average throughput stays near target.

## 20. Throughput SLO must go hand in hand with correctness and security

A design SLO statement might look like:

> With a workload of 70% GET Orders, 20% POST updates, 10% denied/malformed Bearer, and 10.000 active tokens with a production-like reuse distribution, the system achieves **≥4.000 authenticated useful RPS for 30 minutes**, **p99 ≤180ms**, unexpected `5xx` ≤0,1%, zero unauthorized successes, and no sustained queue/backlog growth; retaining headroom when one RS pod is lost.

All numbers are **examples** and must be finalized from an actual baseline.

**Do not claim success** if you only hit 4.000 total responses/s by returning 401/429/503 very quickly. And **do not increase useful RPS by disabling token, audience, scope, tenant/owner checks or accepting expired cached principals**.

## 21. Establishing a baseline to locate where the bottleneck is

A benchmark design should have four modes **in test environments only**:

| Mode | Authn | Domain/DB | Purpose |
| --- | --- | --- | --- |
| `P0` Static test endpoint | No sensitive data access, dedicated benchmark route | None | HTTP/JVM/serialization ceiling |
| `P1` Simulated Authentication | Spring Security Test/isolated test configuration | Mock data | Policy/scope/ACL cost |
| `P2` HTTP AS stub with real Bearer | Filter + introspection protocol via test AS | Controlled DB | Authn network/filter cost, concurrency |
| `P3` Production-like end-to-end | AS test instance + realistic state | Real DB/gateway | Sustainable useful throughput |

**Never use P0/P1 to replace P3 in security performance reports.** A test that bypasses authorization or mocks `active:true` can be fast and useful for isolating bottlenecks, but it does not prove production achieves that throughput.

Do not ship benchmark-only bypass filters into the production runtime. Use isolated test-only configuration and tests to prevent benchmark routes from being exposed.

## 22. Basic Spring Security Resource Server configuration

A Servlet SecurityFilterChain:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
class OrdersSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

Spring Boot introspection properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth/introspect
          client-id: orders-resource-server
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

Appropriate Spring Security/Boot BOM and imports are required. `securityMatcher("/api/**")` only matches these routes; there must be a chain/fallback protecting routes outside this pattern. Do not `permitAll` a new API just because benchmarks show authn is slow.

**The throughput goal** is to increase verified and authorized requests, not replace `hasAuthority` with `permitAll` to report higher RPS.

## 23. Verify `BearerTokenAuthenticationFilter` is actually used

A request with `Authorization: Bearer T` is typically processed by Spring Security via `BearerTokenAuthenticationFilter`, `AuthenticationManager`, and `OpaqueTokenAuthenticationProvider`, ultimately calling `OpaqueTokenIntrospector`. When the token is active, introspection scopes are typically mapped to `SCOPE_...` authorities.

The benchmark must verify:

- The client sends exactly one Bearer token in the header.
- The filter chain runs on the protected route.
- The AS stub receives an HTTP POST form with the correct Basic caller credential.
- `active:false` does not become a successful principal.
- `active:true` with the right audience but missing scope produces `403`.
- Domain tenant/owner ACL still runs after successful authentication.
- `WWW-Authenticate` preserves Bearer error semantics.
- There is no hidden filter chain bypass or test custom principal injection.

Spring Security Test `.with(opaqueToken())` **skips remote introspection** by creating a mock `Authentication`, so it should only be used to measure authorization after authentication and cannot be used as end-to-end throughput for an opaque-token RS.

## 24. Introspection HTTP connections and reusable pools

Spring Security reference describes `RestClientOpaqueTokenIntrospector` as able to use `RestClient`, while `SpringOpaqueTokenIntrospector` supports a `RestOperations` path in supported versions.

Structural illustration for a version with a builder:

```java
@Bean
OpaqueTokenIntrospector introspector(
        @Value("${app.introspection.uri}") String uri,
        @Value("${app.introspection.client-id}") String clientId,
        @Value("${app.introspection.client-secret}") String secret) {
    return RestClientOpaqueTokenIntrospector.withIntrospectionUri(uri)
        .clientId(clientId)
        .clientSecret(secret)
        .build();
}
```

`app.introspection.*` are **custom configuration keys** and only work if those properties are bound in the application. To configure pools/timeouts, you must build an appropriate `ClientHttpRequestFactory`/`RestClient` with a reused connection manager and pass it to the constructor/builder suitable for **the Spring Security version in use**.

**Do not create `new RestClient` inside `introspect()` on every request**, because it loses keep-alive benefits and easily causes TLS handshake/port/connection churn. However, a shared HTTP transport does not by itself prove that credentials/AS callers of different tenants are isolated; this must be tested on the wire.

## 25. Sizing the connection pool: start from demand, but cap at the AS

Steady-state example:

```text
RS pod receives authenticated: 1,000 RPS
Cache safe hit rate:            70%
AS miss rate:                  300 req/s
Average AS latency:            40 ms
Mean AS in-flight:             ~12
```

By Little’s Law, `300 × 0,04 ≈ 12` average in-flight. That does not mean setting the pool to exactly 12: you need headroom for bursts/tail, yet you should not set 1.000 if the AS quota limits 500 calls/s.

A sizing checklist:

- Pool active maximum and max per AS route.
- Pool acquire queue size/timeout.
- AS max concurrent requests / rate limit.
- Number of RS replicas and shared AS users.
- HTTP/1.1 sockets vs HTTP/2 multiplexing.
- Timeout/response deadline, retries, and failover behavior.
- AS `p99` latency, not just `avg`.
- Connection idle lifetime and LB idle timeout.

Keep a **bounded queue**; do not grow the pool unboundedly to hide latency caused by AS saturation.

## 26. Servlet, WebFlux, and virtual threads: there is no “RPS magic”

Three common concurrency models:

| Model | Characteristics | What to measure |
| --- | --- | --- |
| Spring MVC Servlet with platform threads | Typically holds a thread during blocking introspection/DB | Busy threads, blocking time, pool wait |
| Spring MVC with Java virtual threads (if supported by config/runtime) | Cheaper for many I/O waits, but downstream limits still apply | Pinning, memory, network pool, AS capacity |
| Spring WebFlux reactive | Non-blocking HTTP/DB path when drivers are truly non-blocking | Event-loop stalls, backpressure, subscriptions, AS/client pools |

Using WebFlux does not automatically make the AS return `active:true` faster. Virtual threads do not increase `T_AS` or DB throughput. If WebFlux code calls blocking `RestTemplate` on the event loop, throughput can get even worse.

**The bottleneck determines throughput, not the name of the concurrency model.** Compare using identical workloads, JVM/CPU quotas, and AS topologies.

## 27. How to measure JVM and container CPU limits on throughput

Measure these metrics:

- CPU usage per pod/process and **CPU throttling** in cgroups.
- JVM heap committed/used, allocation rate, GC pauses.
- Live threads, runnable vs waiting, lock contention.
- Connection pools, executor queues, event-loop delay.
- Java Flight Recorder CPU samples, allocation/GC/locks.
- Response serialization and request body sizes.
- Spring Security policy invocation time.
- Histogram of secured vs unsecured test endpoints.
- JIT warm-up and class-loading after deploy.

Do not see 60% pod CPU and conclude there is 40% headroom: a single core may be saturated, container quotas may be throttled, or the AS pool may be the bottleneck leaving CPU idle while RPS fails to rise.

CPU tuning (JIT/GC/thread pool) must be profile-driven and *must not* weaken security checks.

## 28. Memory/GC and allocation hot paths

A high-throughput API can allocate many objects per request: `Authentication`, `GrantedAuthority`, JSON trees/maps, HTTP bodies, trace attributes, log arguments, domain DTOs.

Symptoms:

```text
RPS grows -> allocation rate grows
Heap under pressure -> frequent GC
Stop-the-world pauses -> p99 latency spikes
Client timeouts -> retries -> more load
```

Safe optimizations:

- Use a reused HTTP client/object mapper instance.
- Choose an appropriate parser and do not retain the full introspection JSON if only minimal fields are needed.
- Bound cache memory; do not cache raw tokens/PII indefinitely.
- Reduce stacktrace generation for expected `active:false` in metrics/logs without dropping required audits.
- Avoid per-request dynamic regex/expensive object creation if profiling proves it hot.
- Preserve token validation for type, scope, audience, and expiry.
- Profile before/after with JFR and p99.

Do not cache mutable Spring SecurityContext/Authentication as a global session across users to reduce allocations.

## 29. Database and authorization can bottleneck after caching authn

Suppose AS RTT drops from 30ms to 1ms thanks to caching; now every `GET /orders` still runs:

```sql
SELECT id, tenant_id, owner_subject, amount
FROM orders
WHERE tenant_id = :authorizedTenant
  AND id = :orderId
  AND owner_subject = :verifiedSubject;
```

If the orders table lacks a suitable index, queries can become the bottleneck. Optimizations:

- Indexes aligned with the tenant/resource/owner access path, verified by the query planner.
- Bounded connection pool and per-request transaction scope.
- Avoid N+1 membership/owner queries.
- Pagination/limits on list endpoints.
- Optimize policy-store batch lookups without skipping checks.
- If using row-level security, test with the real DB engine/role.
- Never allow a cache hit on the same object ID from tenant A to return tenant B's order.

Resource Server throughput depends on **the full authorized data path**, not just the `OpaqueTokenIntrospector` bean.

## 30. Opaque introspection cache reduces AS load, does not raise every ceiling

Per [RFC 7662 `4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4), an RS may cache responses, with a tradeoff against revocation. If the response contains `exp`, **it must not be cached past `exp`**.

A cache hit reduces `AS HTTP calls` for a verified token, but does not eliminate:

- Bearer header parser and filter overhead.
- Cache lookup/deserialize/HMAC cost.
- Audience/tenant-bound profile validation.
- Scope/method/owner authorization.
- Business DB/HTTP calls.
- Response serialization/bandwidth.
- DPoP proof/mTLS certificate checks for the current request.

A cache achieving a 99% hit rate may remove the AS as the bottleneck, but DB/CPU/Redis will become the new ceiling. Re-measure after every change.

## 31. TTL and revocation budget are hard constraints on throughput

Design TTL can be bounded by:

\[
TTL_{\mathrm{effective}}\le\min(
TTL_{\mathrm{policy}},
T_{\mathrm{exp}}-T_{\mathrm{now}}-M,
B_{\mathrm{revoke}},
B_{\mathrm{claim-freshness}}
)
\]

with clock margin `M` and budgets approved by the policy owner. If `TTL_effective ≤ 0`, do not use a positive cache entry.

**This is a design formula, not an RFC formula mandated for every AS.** RFC 7662 mandates the hard `exp` cap if present and requires considering stale revocation.

Increasing TTL from 2s to 60s to “hit 20.000 RPS” can be an **access-control** change: a revoked token can remain active in cache longer. Test revoke-to-deny under load and distinguish AS propagation, revocation event, and L1/L2 cache age.

## 32. L1/L2 cache: throughput vs added dependency

```text
RS -> Caffeine L1 -> Redis L2 -> AS
```

| Hit/miss | Cost | Risk |
| --- | --- | --- |
| L1 hit | Local lookup, HMAC/hash/clock check | Per-pod staleness, memory, and invalidation |
| L1 miss / L2 hit | Redis RTT/deserialize | Network/Redis saturation, ACL/namespace |
| L1/L2 miss | AS HTTP introspection | AS quota, latency, caller credentials |
| Redis unavailable | Fresh L1 or AS miss | Must not fail open with stale entry |
| AS unavailable | Only fresh approved state if any | Expired entry must deny |

An L2 entry with 1 second remaining must not be copied into L1 with a fresh 30-second TTL. A cache hit must not reset absolute expiry (`expire-after-access` must be bounded).

**L2 shared across pods can reduce AS QPS but increases Redis network traffic**, so you must benchmark both Redis p99 and cache cost.

## 33. Cache key and AS caller projection in multi-RS

RFC 7662 allows the AS to return different results depending on the protected-resource caller. A token T might be introspected by Orders as `active:true, scope=orders:read` while Billing receives `active:false`.

Illustrative cache key:

```text
environment|issuer|resource-server|introspection-caller
|tenant-partition-if-result-context-dependent|policy-version
|HMAC-SHA256(secret, raw-token)
```

**Do not cache by raw token alone** if AS projection differs by caller/resource/tenant context. **Do not turn a token fingerprint into a high-cardinality metric label.**

If a token-state fact is truly tenant-independent within the same trust context, the cache can be reused, but **authorization decisions/response caches must still be bound to tenant/subject/resource/permissions**. A performance test getting a high hit rate because the cache mixes tenants **is a security bug**, not an optimization.

## 34. Negative cache: effectiveness is limited when tokens are always new

`active:false` can be cached briefly and scoped to the proper caller context if the AS contract allows, but:

- Random unique invalid tokens → negative cache yields zero hits.
- Cache cardinality can grow unboundedly without bounded admission.
- `active:false` for caller A does not automatically apply to caller B.
- `nbf`/AS state can change from inactive to active depending on profile.
- HTTP 401 AS caller credential errors, 429/503/timeouts are **not** negative token results.
- Banned/revoked tokens require an appropriate TTL/expiry policy.

An attacker sending 100.000 random tokens/s can exhaust RS CPU and AS capacity; **rate limiting before introspection** may be necessary, but must rely on trusted client identity/IP/proxy policy and avoid falsely throttling other tenants.

## 35. Single-flight: reduces stampedes, does not skip authorization

When a cached token T expires, 100 concurrent requests with the same T can trigger 100 AS requests. With **single-flight keyed by trusted context**, one request performs the AS call while 99 wait for the result:

```text
100 same-token same-context cache misses
  -> 1 AS request + 99 coalesced waiters
```

Tests:

- Same caller context coalesces properly.
- Different issuer/RS caller does **not** coalesce improperly.
- AS `active:false` → all waiters deny.
- AS timeout → all fail closed; future cleaned up.
- Waiter count is bounded, total deadline respected.
- Revocation event cannot have a delayed `active:true` resurrect the cache.
- Cache fill does not race with a disabled tenant/policy version.

Single-flight helps throughput when many requests reuse a token concurrently, but **does not replace per-request ACLs** and must not coalesce false positives.

## 36. Backpressure and load shedding in Spring RS

When the RS receives more than its processing capacity, there are three options:

1. Allow queues to grow unboundedly → latency/memory grow and eventually time out.
2. Increase threads/connections unboundedly → overload downstream AS/DB.
3. **Bounded load-shedding** → reject/throttle early per policy, preserving system stability.

A sound design:

```text
Ingress rate limit (trusted tenant/client context if possible)
  -> Global and per-dependency in-flight limits
  -> Bounded HTTP AS pool
  -> Bounded DB pool/executors
  -> Fast fail with documented 429/503 as appropriate
```

`429` when a **client** exceeds its quota is different from `429` returned to the **AS introspection caller**. Do not blindly forward upstream AS `429`. Do not return `401 invalid_token` when the AS is merely slow/503, as clients may refresh simultaneously.

When no verified fresh token state exists, you must **fail closed**, even if that temporarily reduces useful throughput.

## 37. Rate limiting before authn: safety and fairness

A pre-auth limiter can cap bursts by IP/connection/proxy identity to protect the AS from a random-token flood. However:

- An IP behind NAT can represent thousands of users.
- Client-supplied `X-Forwarded-For` is untrusted without trusted proxy configuration.
- While the token is unverified, do not treat a `sub` parsed from the token as authoritative.
- Per-verified-client/tenant rate limits after authentication must only use trusted claims.
- Client ID from introspection and `client_id` in the request body have different meanings.
- Premium tenant quotas must be separated from global AS capacity.
- Retry attempts from the RS itself also consume AS quota.
- Limiter keys must be bounded-cardinality and privacy-respecting.

Separate **admission control** from **security authorization**. A limiter letting a request pass does not mean the token is active.

## 38. Multi-tenant throughput and noisy neighbors

In SaaS, tenant A sends 90% of traffic and tenant B sends 10%. If A triggers cache misses or AS 429s, B may slow down even though B is under quota.

A fair capacity model:

- Global AS in-flight budget.
- Per-tenant/token-profile local rate/concurrency budgets by trusted context.
- Fair queueing or weighted admission by tier.
- Per-tenant cache occupancy/eviction quotas where appropriate.
- Isolation of database pools/shared queries.
- Metrics with bounded tenant-tier/region (avoid unbounded tenant-ID labels).
- Burst borrowing when the system is idle, with a hard global cap.
- Load test A flood + B legitimate traffic, measuring B p99 and `success`.
- Do not let an unverified tenant selector bypass trusted quotas.

**Fairness does not always mean a separate pool per tenant**; you must measure scheduler behavior, contention, and SLAs. With a shared AS, tenants still compete for underlying quota/DB.

## 39. Logging, tracing, and audit also carry a throughput cost

Logging `Authorization: Bearer <token>` and the full introspection response both causes **credential/PII exposure** and consumes CPU/IO/storage at high RPS.

Safe optimizations:

- Do not log raw tokens, AS Basic credentials, client secrets, or `token=...` form bodies.
- Structured events with low-cardinality reasons: `active`, `inactive`, `as_timeout`, `denied_scope`.
- Intentional trace sampling while still auditing security-critical events per compliance.
- Avoid stacktraces for every expected `active:false` if policy does not require them.
- Log security failures sufficiently for investigation; do not delete all auditing to increase RPS.
- Async logging with a bounded queue and explicit backpressure/drop policy.
- Guard sensitive headers in APM/ingress/proxy collectors.
- Retention and RBAC for traces/audits.

If DEBUG network payload logging is enabled in a load test, review both privacy and benchmark results; it introduces overhead unrepresentative of production.

## 40. Response size and network egress are also throughput limits

An endpoint returning 1KB JSON and an endpoint returning 5MB JSON do not have the same RPS capacity.

Theoretical **100 Mbps** bandwidth example (≈12,5 MB/s, excluding protocol overhead):

- 5KB response → raw ceiling around 2.500 responses/s.
- 100KB response → raw ceiling around 125 responses/s.
- 1MB response → raw ceiling around 12,5 responses/s.

These numbers **are just bandwidth division**; HTTP/TLS headers, network stack, compression, CPU, retransmits, and uplink/downlink limits make real capacity different.

Optimizations: pagination, authorization-aware streaming, response size limits, business caching **scoped by tenant/user/ACL**, and compression balanced against CPU and compression/security side channels. Never put private data into a public CDN cache keyed only by `path`.

## 41. Observing throughput with Spring Boot Actuator/Micrometer

Spring Boot Actuator automatically instruments Spring MVC/WebFlux requests when metrics are properly configured; in some versions/conventions, the common Micrometer metric name is `http.server.requests`. **The name exported to Prometheus/OpenTelemetry may differ depending on semantic conventions, exporters, and versions**, so do not hardcode dashboards without inspecting actual series.

Illustrative configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true

app:
  security:
    observability:
      record-introspection-timing: true
```

`app.security.*` is a **custom property** and has no effect without code reading it. `http.server.requests`/histogram config must be verified against the exact Spring Boot + Micrometer version; if using OTel conventions, metric names and config may differ.

Do not expose `/actuator/prometheus` to the public Internet without appropriate authentication/network restrictions; metrics can leak routes, topology, and operational data.

## 42. Standard OpenTelemetry HTTP server/client metrics

In OpenTelemetry stable HTTP semantic conventions:

- `http.server.request.duration`: duration histogram of inbound HTTP requests, unit **seconds**.
- `http.client.request.duration`: duration histogram of outbound HTTP requests, unit **seconds**.

Attributes may include `http.request.method`, `http.response.status_code`, `http.route`, and `server.address` depending on context/semantic conventions.

Notes:

1. **Metrics from Boot/Micrometer do not necessarily have the exact OTel name directly in the registry**: naming depends on exporter/translation.
2. `http.route` should be a normalized route such as `/api/orders/{id}`, **not** a raw URL path containing object IDs.
3. Do not attach Bearer tokens, subject/email, full AS queries, or arbitrary tenant IDs as labels.
4. Histogram buckets must have sufficient resolution around the SLO region, not just 1s/10s.
5. Server spans and client spans should share trace correlation when sampled.
6. Metrics do not replace security audits; 401/403 categories must be properly classified.

Sources: [OpenTelemetry HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/) and [Spring Boot Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).

## 43. Measuring introspection separately: Micrometer Timer wrapper

An illustrative wrapper to time **the entire `introspect(token)` call**, including cache/delegate if placed outside:

```java
final class TimedIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry meterRegistry;

    TimedIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry meterRegistry) {
        this.delegate = delegate;
        this.meterRegistry = meterRegistry;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Timer.Sample sample = Timer.start(meterRegistry);
        String outcome = "error";
        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            outcome = "accepted";
            return principal;
        } catch (BadOpaqueTokenException invalid) {
            outcome = "inactive";
            throw invalid;
        } finally {
            sample.stop(Timer.builder("oauth.introspection.duration")
                .description("Opaque token introspector duration")
                .tag("outcome", outcome)
                .register(meterRegistry));
        }
    }
}
```

Spring Security, Micrometer, and Java imports are required; the `BadOpaqueTokenException` package depends on version. This is a sample custom metric:

- `outcome=accepted/inactive/error` has low cardinality.
- Does not record raw tokens or PII.
- If an AS network failure is wrapped by the delegate into `BadOpaqueTokenException`, the classification above is **insufficient**: you need a clear exception taxonomy separating AS unavailable vs invalid token.
- If `TimedIntrospector` wraps a cache, `duration` measures hits+misses; to isolate AS HTTP duration, instrument the HTTP client inside.
- A `Timer` call does not guarantee local JWT/opaque auth semantics.

The example above is not performance tuning by itself: **you must use the results to find the real bottleneck**.

## 44. Custom counters/gauges worth adding

An illustrative taxonomy:

```text
rs_authn_requests_total
  result = accepted | inactive | malformed | as_unavailable

rs_token_cache_access_total
  layer = l1 | l2 | as
  result = hit | miss | expired

rs_introspection_attempts_total
  result = active | inactive | as_401 | as_429 | as_5xx | timeout

rs_authn_inflight
rs_introspection_pool_pending
rs_business_success_total
rs_admission_rejected_total
rs_authz_denied_total
```

Not every app needs all of these metrics; avoid double-counting and ensure clear definitions:

- Does `rs_authn_requests_total` count **logical authn attempts** or HTTP requests?
- `rs_introspection_attempts_total` counts **actual AS HTTP calls**, including retries.
- `rs_business_success_total` counts **business completions**, not all HTTP 200s.
- `rs_admission_rejected_total` distinguishes local quota 429 from local overload 503.
- `rs_token_cache_access_total` distinguishes L1 hits, L2 hits, and AS misses, without adding overlapping layers as independent ratios.

Tag metrics by allowlisted issuer-group/region/tier, **not** token hashes or unbounded tenant IDs.

## 45. Dashboard formulas: RPS, success, and error budget

When using custom counters following that contract:

\[
RPS_{\mathrm{received}} =
\frac{\Delta N_{\mathrm{requests}}}{\Delta t}
\]

\[
RPS_{\mathrm{useful}} =
\frac{\Delta N_{\mathrm{authorized\ success}}}{\Delta t}
\]

\[
\text{Unexpected error fraction} =
\frac{N_{\mathrm{unexpected\ 5xx}}+N_{\mathrm{client\ timeouts}}}
{N_{\mathrm{relevant\ requests}}}
\]

You must decide how intentional load-shedding `429` and `503` responses count toward the availability SLO — do not “hide” them by excluding them from the denominator if user-facing service still failed.

Also compare offered RPS from the load generator against server received RPS: requests rejected by the gateway before the RS do not appear in RS timers but still affect users.

## 46. PromQL histogram: example with custom metric names

Suppose the application exports a **custom histogram** named `rs_api_duration_seconds_bucket` with labels `route`, `result` and uses Prometheus:

```promql
# Useful RPS from a separately defined counter:
sum(rate(rs_business_success_total[5m]))

# p99 across selected route using pre-aggregated histogram buckets:
histogram_quantile(
  0.99,
  sum by (le) (
    rate(rs_api_duration_seconds_bucket{
      route="/api/orders/{id}"
    }[5m])
  )
)

# AS attempts per logical request:
sum(rate(rs_introspection_attempts_total[5m]))
/
clamp_min(sum(rate(rs_authn_requests_total[5m])), 1)
```

**Note:** This is an *illustrative schema*, not default Boot metrics. Some exporters/versions use different histogram names, native histograms, or different labels. Replace names according to your actual `/actuator/prometheus`/metrics pipeline. Do not apply `histogram_quantile` to a counter without `_bucket/le`.

To get p99 of **successful requests**, filter by result/status policy and do not omit timeouts lacking a response duration, as that can artificially make percentiles look “better”.

## 47. Distributed tracing helps attribute throughput

Example logical span tree:

```text
HTTP GET /api/orders/{id} [server]
  oauth.bearer.resolve
  oauth.opaque.introspect
    cache.lookup [L1 miss]
    redis.get [L2 miss]
    POST /oauth/introspect [HTTP client]
  authz.scope
  authz.tenant-membership
  db.orders.select
  response.serialize
```

Create custom `oauth.*` spans if needed, but ensure:

- AS client URL does not contain `token` in the query string.
- Never record Authorization/Basic headers or form bodies.
- No introspection response PII in span events.
- Trace IDs do not become public authorization tokens.
- Sampling strategy keeps slow traces/error traces without increasing overload.
- Monitor p99 and service saturation from metrics, **not just a single sample trace**.
- Trace status/latency distinguishes AS 200 `active:false` (token rejection) from AS 503 (dependency error).

Detailed tracing has CPU/memory/network overhead; compare throughput with production-like sampling.

## 48. k6 constant-arrival-rate scenario: preparation

Benchmark example **for test/staging only**:

```text
BASE_URL = https://rs-staging.example.test
TOKEN = synthetic opaque token known to test AS
ROUTE = /api/orders/101
TARGET_RPS = 500
DURATION = 2m
```

Requirements:

- Token is genuinely `active:true` at the test AS and has the right scope/audience.
- Route and database fixture have resource 101 for the right tenant/owner.
- Test AS credentials and user tokens exist only in the test environment.
- Never log/commit `TOKEN`.
- Never call endpoints that write/charge outside a sandbox.
- Client machine has sufficient CPU/network to generate load.
- Separate warm-up, steady-state, and recovery windows.
- Never treat `401/403` as successful useful operations.

The benchmark must verify authn per request or cache reuse per the tested configuration; if the token simulator is always injected with `opaqueToken()`, that is **not** wire performance.

## 49. k6 JavaScript: send scheduled requests and assert protected success

A simple `k6` script:

```javascript
import http from "k6/http";
import { check } from "k6";
import { Counter } from "k6/metrics";

const useful = new Counter("useful_business_responses");
const authDenied = new Counter("auth_denied_responses");

export const options = {
  scenarios: {
    steady: {
      executor: "constant-arrival-rate",
      rate: 500,
      timeUnit: "1s",
      duration: "2m",
      preAllocatedVUs: 200,
      maxVUs: 600,
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<150", "p(99)<250"],
    dropped_iterations: ["count==0"],
  },
};

export default function () {
  const response = http.get(
    __ENV.BASE_URL + "/api/orders/101",
    {
      headers: {
        Authorization: "Bearer " + __ENV.TOKEN,
        Accept: "application/json",
      },
      tags: { endpoint: "orders_read" },
      timeout: "3s",
    }
  );

  const ok = check(response, {
    "authorized success": (r) => r.status === 200,
  });

  if (ok) useful.add(1);
  if (response.status === 401 || response.status === 403) {
    authDenied.add(1);
  }
}
```

**Thresholds are illustrative.** `http_req_failed` under k6 defaults may classify `4xx`/`5xx` differently than expected and does not replace a business success counter. `preAllocatedVUs/maxVUs` must be sufficient for latency/target rate; `dropped_iterations` can be non-zero when the load generator lacks VUs.

Run with test token environment variables in a secret runner, **never exposing tokens in command logs or artifacts**. You can run `k6 run -e BASE_URL=... -e TOKEN=... benchmark.js` when test info is synthetic, but in CI use secret injection with redaction.

## 50. k6 measures actual throughput, do not treat `rate` as the result

`rate=500` is only target arrivals; the script may fail to generate enough if VUs, CPU, or network are insufficient.

Comparison:

| Observation | Test example | Conclusion |
| --- | ---: | --- |
| Target arrival | 500 RPS | Load generation intent |
| Actual iterations started | 480/s | Generator under-loaded by 4% |
| HTTP responses completed | 470/s | Some still in-flight/timed out |
| Authorized HTTP 200 | 455/s | Useful success |
| 401/403 responses | 10/s | Authn/authz denial, check fixture |
| 5xx | 5/s | Unexpected/upstream failure |
| Dropped iterations | 20/s | Benchmark invalid for claiming 500 sustainable RPS |

Example numbers need not balance within every 1-second window because in-flight requests may complete in the next window. Use sufficiently long windows and trace generator errors.

**Never advertise target rate as achieved rate**.

## 51. Realistic workload mix instead of a single hot token

A test workload:

```text
70% GET /api/orders/{id}      - read, authenticated, owner ACL
20% POST /api/orders          - write, authenticated, idempotency key
 5% wrong-scope valid token   - 403 denial
 3% revoked/unknown token     - 401 denial
 2% AS failure injection      - fail-closed 5xx policy
```

And token distribution:

```text
50% traffic uses 200 hot tokens
25% traffic uses 2,000 warm tokens
20% traffic uses 20,000 cold tokens
 5% traffic uses distinct new tokens per request
```

These are **illustrative ratios**. Choose them based on traces/privacy-preserving distinct-token estimates. A benchmark using only one always-hit token `it-hot-A` will be **overly optimistic** on AS quota and cardinality; a benchmark with a new token per request can be overly pessimistic for apps that reuse tokens.

Every token must have the proper AS fixture, audience, scope, and tenant/owner; avoid measuring 401 rate and calling it useful RPS.

## 52. Ramp scenario toward the knee/maximum sustainable throughput

A sample protocol:

```text
Phase 0: JVM/DB warm-up and AS connection prewarming
Phase 1:  500 RPS for 5 min (baseline)
Phase 2: 1000 RPS for 5 min
Phase 3: 1500 RPS for 5 min
Phase 4: 2000 RPS for 5 min
Phase 5: 2500 RPS for 5 min
Phase 6: 3000 RPS for 5 min
Phase 7: recovery, observe queues and latency returning to normal
```

Choose durations based on system state; cache TTL, autoscaling, GC, token expiry, and AS DB state may require longer windows. Never test in production without safety limits/approvals.

At each phase record **offered / received / useful completed RPS**, p95/p99, queues, CPU/GC, AS QPS/errors, DB pool, cache hit/miss, tenant fairness, and security-negative outcomes. Stop when SLOs or risk thresholds are breached; do not try to “push until crash”.

## 53. JIT, pool, and cache warm-up must be reported transparently

Benchmarks are easily skewed when:

- The JVM has not JIT-compiled hot paths.
- TLS connections are not warm.
- The DB connection pool is not open.
- The AS/token store cache is cold.
- A new pod's L1 lacks entries.
- Redis L2 is already warm from a previous test.
- GC has not entered a steady pattern.
- The load generator has not allocated enough VUs.
- Kubernetes HPA just scaled out additional pods.

Report two scenarios separately:

1. **Warm steady-state:** state cache hit rate and warmed pods.
2. **Cold deploy/scale burst:** empty cache and new pods, recording recovery behavior.

**Never warm up by replaying production bearer tokens from logs.** Use a test AS and synthetic credentials; warm-up does not grant indefinite authorization.

## 54. AS capacity degradation and failover scenarios

Fault injection:

```text
AS normal: latency 20ms, no errors
AS degraded: latency 200ms, 15% 503
AS rate limit: return 429 on excess
AS unavailable: timeouts
Recovery: normal after 2 min
```

Ensure:

- RS **never authorizes an unverified token**.
- Fresh cache entries are used only within approved TTL/`exp`/revocation policy.
- Expired cache + AS down fails closed.
- Rate limiter/bulkhead keeps queues bounded.
- Never retry `active:false`/AS caller 401 like a transient 503.
- Expose 503/504 if app policy supports it; never disguise every AS timeout as a user `401 invalid_token`.
- Client SDK does not trigger refresh storms/logouts.
- Measure time-to-recovery when the AS comes back.
- Tenant B does not bear all consequences of tenant A flooding random tokens if fairness policy exists.

Fail-closed **can drop useful throughput to 0 on cache misses**. That is an intentional availability limit, not a reason to turn on fail-open.

## 55. Cache flush scenario during peak hours

Example:

```text
Steady 4.000 useful RPS
Safe cache hit rate = 95%
AS calls roughly 200/s (one check, no retries)

Redis L2 flush + pods restart
Safe hit rate temporarily = 0%
AS attempted calls can approach 4.000/s
```

If the AS can only handle 800 calls/s, a cache flush quickly overloads the AS.

Optimizations/tests:

- Staggered deploys/restarts.
- L1/L2 admission and single-flight.
- Per-AS concurrency caps and bounded queues.
- AS autoscaling/resource headroom.
- **Shortening** TTL jitter without exceeding max security TTL.
- Load shedding/retry backoff following contract.
- Never create an “active default” to preserve throughput.
- Observe cold-start AS QPS, 429/503, tenant p99, and recovery time.

**Sustainable throughput must account for cold-state resilience**, not just a dashboard after 30 minutes of warm cache.

## 56. Multi-pod RS and autoscaling scenarios

Test with `n=1,2,4,8` replicas under the same workload:

| Replicas | Useful RPS (hypothetical) | Scale efficiency vs 1 pod at 1.000 RPS |
| --- | ---: | ---: |
| 1 | 1.000 | 100% |
| 2 | 1.900 | 95% |
| 4 | 3.300 | 82,5% |
| 8 | 4.200 | 52,5% |

When adding pods does not yield linear throughput, investigate AS quota, Redis, DB, gateway, CPU throttling, and cold caches.

Do not double RS replicas when the AS is already saturated and `h` is low; that can increase AS offered load and worsen latency/errors. Check the HPA **scaling metric**: CPU does not always reflect I/O-bound AS waits. Consider concurrency/queue/SLO-driven scaling if supported by the platform and metrics are trustworthy.

## 57. Capacity report table should include both SLOs and limits

A template:

| Metric | Baseline | After optimization | Gate |
| --- | ---: | ---: | --- |
| Offered RPS | 2.000 | 2.000 | Equal workload |
| Useful completed RPS | 1.750 | 1.960 | ≥1.950 |
| p95 end-to-end | 180 ms | 110 ms | ≤130 ms |
| p99 end-to-end | 430 ms | 170 ms | ≤200 ms |
| Unexpected 5xx | 1,0% | 0,1% | ≤0,2% |
| AS attempts/s | 1.500 | 330 | Below AS budget |
| Cache safe hit rate | 20% | 85% | As approved |
| Expired cache accepts | 0 | 0 | **0 mandatory** |
| Wrong-tenant data leak | 0 | 0 | **0 mandatory** |
| Revocation visibility | 1s | 4s | ≤5s policy |
| DB pool pending | 40 | 9 | Stable/bounded |
| CPU throttling | high | low | Within capacity |

All numbers are **examples**, not real system numbers. Record workload IDs, source commit, image, JVM/Boot versions, AS config, TTL/revocation policy, test timestamp/topology, number of pods, load generator hardware, and confidence sample size.

Never “trade” the two mandatory security rows for better p99.

## 58. Acceptance criteria for optimization

A change counts as improving throughput when:

1. **Useful RPS** increases or holds at target load.
2. `p95/p99` and error budget pass.
3. AS/DB/Redis are not overloaded during steady/cold/partial outage.
4. Connections/threads/queues are bounded.
5. Cache `exp` and revoke-to-deny SLO remain valid.
6. Audience/scope/tenant/owner checks are not skipped.
7. AS caller trust/keys/DPoP/mTLS bindings remain intact.
8. Zero unauthorized successes in negative suites.
9. Logs/traces contain no raw tokens/secrets/PII.
10. Operational docs and rollback/canary plans are updated.

**A throughput increase in a synthetic benchmark is not enough to prove the app is safe and fast in production.** Error budgets, release gates, and regression benchmarks are required.

## 59. Cost of security controls and why not “disable them for speed”

Some wrong “optimizations”:

```text
Remove Bearer filter on /api/**.
Skip audience verification on cache hits.
Share token cache across all AS callers.
Accept expired cached active if AS down.
Use client-supplied X-Tenant-Id as authorization proof.
Return 200 without owner/ACL to avoid DB query.
Retry AS 503 indefinitely.
Disable TLS hostname checks because introspection errors.
Disable all rate limits and logging.
```

These changes can make a benchmark report pretty RPS numbers because **security obligations or proper processing were dropped**. Proper optimization **buys capacity** via connection reuse, AS scaling, bounded caching, legitimate batching, query indexing, token-state partitioning, load shedding, code profiling, and observability.

**Fast-but-unauthorized is not successful throughput.**

## 60. Comparing opaque introspection and JWT local validation from an RS throughput angle

| Axis | Opaque introspection | JWT local signature validation |
| --- | --- | --- |
| Remote AS call per request | Usually yes if uncached | Usually no, while keys remain local |
| Local CPU | Filter/parsing/claims mapping; HMAC cache index | Cryptographic verification, claims parsing |
| AS quota dependency | High on cache misses | Lower on the hot verification path |
| Live revocation | Can reflect updates closely depending on AS/cache | Usually needs state check/events/short expiry |
| Failure when AS is down | Misses fail closed | Can continue if keys/claims are valid and policy allows |
| Claim privacy | AS can return per-RS projection | Unencrypted JWT payload is usually readable |
| Local throughput ceiling | Likely AS/HTTP pool/DB | Likely CPU/crypto/DB |
| Ops complexity | HTTP clients, caller credentials, cache, retries | JWKS/key rotation, issuer/aud verification |

Do not conclude JWT always has higher useful throughput: JWT must still check audience, scopes, tenant ACL, signature, and may need a revocation store. A system using JWT **yet still introspecting every request** still pays the remote call cost.

Token format is an architectural/security decision, not something to swap just for a benchmark number.

## 61. Composite capacity problem: is 5.000 RS RPS feasible?

A target system:

```text
Target useful requests               5.000 RPS
Average introspection points         1,2 / API request
Safe fresh cache hit                  85%
AS HTTP attempts per miss            1,1
AS sustainable capacity              1.200 calls/s
Reserved AS headroom                 30%
RS end-to-end response mean          90ms
API p99 SLO                          200ms
```

AS attempts according to the model:

\[
\lambda_{\mathrm{AS}} =
5.000\times1{,}2\times(1-0{,}85)\times1{,}1
=990\ \mathrm{calls/s}
\]

Usable AS limit after reserving 30% headroom:

\[
T_{\mathrm{AS,budget}}=1.200\times(1-0{,}30)=840\ \mathrm{calls/s}
\]

With traffic mix/AS hit rate unchanged, safe target derived from the AS budget:

\[
T_{\mathrm{API,AS-budget}} =
\frac{840}{1{,}2\times0{,}15\times1{,}1}
\approx4.242\ \mathrm{RPS}
\]

**Conclusion:** 5.000 RPS **exceeds the 840 calls/s AS budget**, even though it is below the AS raw sustainable capacity of 1.200 calls/s. You must reduce legitimate AS attempts (connections/cache/single-flight), increase AS capacity, change fan-out/trust architecture in a controlled manner, or adjust SLA/headroom with owners.

Little’s Law at 4.242 RPS and 90ms mean end-to-end:

\[
N_{\mathrm{API}}\approx4.242\times0{,}09\approx382\ \mathrm{inflight}
\]

This is average in-flight, **not** the thread count to configure. The result does not guarantee p99 will pass: end-to-end benchmarking, AS/DB/pool queues, and traffic spikes must be tested.

## 62. Case study: adding replicas did not increase useful RPS

An operations team observes:

```text
Pods:            2 -> 8
RS CPU average:  40% -> 25%
Completed RPS:   3.200 -> 3.350
AS 429:          0% -> 8%
AS pool wait:    5ms -> 110ms
API p99:         120ms -> 600ms
```

These are **hypothetical incident figures**, not a real benchmark.

Diagnosis:

1. RS CPU is idle while outbound AS pool wait/AS 429 rises.
2. The AS is the shared bottleneck.
3. Scaling RS creates more AS callers/retries and cold L1 caches.
4. Retries can drive offered AS load higher.
5. Adding further RS pods usually will not help useful RPS.

Remediation:

- Preserve AS caller credentials/tenant partitions.
- Bound per-AS concurrency and reduce retries.
- Measure cache reuse distribution, single-flight, and cold-start.
- Scale AS capacity/token store infrastructure if appropriate.
- Use scoped L2 cache if security budget permits.
- Re-run load tests on the same workload, adding AS 429 and p99 gates.
- **Never skip token verification** to make RPS go up.

Lesson: **adding RS pods only increases throughput when the bottleneck is the RS, not a shared dependency.**

## 63. Case study: cache raised RPS but accidentally crossed a tenant boundary

An Orders/Billing system shares the same AS. Before optimization:

```text
Orders caller + T -> active:true, scope=orders:read
Billing caller + T -> active:false
```

After optimization, Redis cache uses key `SHA256(T)` only. Billing receives Orders' `active:true` from cache, AS calls drop sharply, and dashboards report a 40% throughput increase.

Failures:

- Cache key omitted the introspection caller/resource profile.
- Cached principal/authorities of Orders were reused by Billing.
- Wrong audience/tenant validation may have been skipped on the hit path.
- Security data leak despite “pretty” p50 and cache hit rate.

Required test suite:

1. Stub AS for the same T with different callers A/B.
2. Seed Orders result.
3. Billing request must deny and must not see `SCOPE_orders:read`.
4. Reverse request order; result does not change.
5. Test that cache hit still validates audience, tenant/owner/ACL.
6. Cache key uses HMAC with secret and scoped issuer/RS/caller.
7. Positive TTL bounded by `exp`, disallowing stale results.
8. Audit/anomaly detection does not log raw tokens.

**A throughput figure is valid only if all security invariants still hold.**

## 64. Matrix of 80 Resource Server throughput test scenarios

| # | Scenario | Must prove |
| --- | --- | --- |
| 1 | A client sends 500 requests/s | Offered and completed RPS are distinguished |
| 2 | 500 closed-loop VUs when RS slows | Offered RPS may drop; do not infer capacity |
| 3 | Constant-arrival-rate 500/s | Generator has enough VUs and zero/within-budget dropped iterations |
| 4 | Generator CPU saturated | Target rate is not reported as achieved rate |
| 5 | Fast p50, p99 exceeds SLO | Sustainable throughput is not declared achieved |
| 6 | Peak responses/s consists of 70% 401 | Useful authorized throughput is not inflated |
| 7 | Frequent AS `active:false` | Authn denials classified properly, not treated as AS outage |
| 8 | Valid token, right scope/ACL | Positive protected 2xx achieved |
| 9 | Valid token missing scope | 403, no side effect |
| 10 | Wrong audience token | Denied, not counted as business success |
| 11 | Wrong issuer token | Denied, no wrong-issuer cache reuse |
| 12 | Token expired | Denied, no cache hit past `exp` |
| 13 | Token revoked while L1 hit | Revoke visibility within SLO |
| 14 | Cached token, user loses tenant membership | Current authorization must deny |
| 15 | Cached token, owner changed | ACL accurate per freshness policy |
| 16 | 1 RS pod baseline | Clear RPS/CPU/AS/DB metrics |
| 17 | 2 RS pods | Scale efficiency measured |
| 18 | 4 RS pods | Shared AS/DB saturation identified |
| 19 | 8 RS pods, AS 429 rises | Linear RS scaling is not claimed |
| 20 | One pod removed | Headroom and p99 stay within target if committed |
| 21 | New HTTP client per request | Connection/TLS churn measured |
| 22 | Shared HTTP client | Reuses connections, correct AS Basic credentials |
| 23 | Pool maximum too low | Observable queue wait/p99 rise |
| 24 | Pool maximum too high | AS overload bounded by global budget |
| 25 | Connection acquire timeout | Bounded wait/fail closed |
| 26 | AS connect timeout | Bounded deadline, no principal |
| 27 | AS read timeout | Bounded deadline, no principal |
| 28 | AS HTTP 401 wrong caller secret | No user-token refresh storm |
| 29 | AS HTTP 429 | Bounded retry, no blind quota semantics forwarding |
| 30 | AS HTTP 503 | Fail closed, correct dependency error contract |
| 31 | AS `active:false` | Not retried as transient failure |
| 32 | AS circuit breaker OPEN | No authenticated fallback |
| 33 | Global AS inflight saturated | Bounded RS backpressure/load shedding |
| 34 | Local per-client quota exceeded | 429 rate limit per API policy |
| 35 | Tenant A high traffic, B normal | B success/p99 not broken outside SLO by noisy neighbor |
| 36 | Client-controlled `X-Tenant-Id` | Does not bypass admission/security quotas |
| 37 | Random bearer token flood | AS load/rate limits bounded |
| 38 | Positive cache disabled | AS call rate matches request/miss model |
| 39 | Safe L1 hit | Creates no AS HTTP call |
| 40 | L1 miss, L2 hit | L2 RTT measured; no AS call |
| 41 | L1/L2 miss | AS request uses right token/AS caller |
| 42 | Cache hit rate increases with high token reuse | AS attempts drop per model |
| 43 | Unique token per request | Cache does not report false hits |
| 44 | Same token different AS callers | Wrong projection not reused |
| 45 | Same token different tenants | Correct tenant-bound/global policy |
| 46 | Same token Orders/Billing | No cross-resource cached principal |
| 47 | Cached entry missing `exp` | Not cached indefinitely |
| 48 | Cached `exp` imminent | Remaining TTL does not exceed `exp` |
| 49 | Continuous cache hits | Does not reset positive absolute expiry |
| 50 | L2 entry copied to L1 | Absolute `notAfter` preserved |
| 51 | Redis outage + fresh L1 | Used only if security policy permits |
| 52 | Redis outage + expired L1 | Fails closed if AS unavailable |
| 53 | AS outage + all caches cold | No unauthorized success |
| 54 | 100 concurrent misses same token/context | Single-flight reduces AS fan-out |
| 55 | 100 misses different trust contexts | Does not coalesce improperly |
| 56 | Inflight AS active response after revoke | No out-of-policy cache resurrection |
| 57 | Redis restore old snapshot | Expired/revoked state does not reactivate |
| 58 | Caffeine L1 overflow | Bounded memory/eviction, no safety bypass |
| 59 | Redis p99 worsens | Cache benefit evaluated on total latency |
| 60 | JVM GC pause spike | JFR/GC metrics correlated with p99 |
| 61 | Container CPU throttling | Resource limits and CPU run queue measured |
| 62 | Servlet busy threads | Blocked AS/DB waits instrumented |
| 63 | WebFlux event loop blocked | Negative test/metrics present |
| 64 | Virtual threads with AS bottleneck | RPS does not rise automatically while AS quota holds |
| 65 | DB pool exhausted | Authz/business queue, bounded timeouts |
| 66 | Query missing tenant predicate | Security test fails even if faster |
| 67 | Same resource ID A/B | No cross-tenant response cache |
| 68 | Response size increases 100x | Egress/serialization ceiling measured |
| 69 | Logs include Bearer token | Privacy gate fails |
| 70 | 100% tracing vs production sampling | Observability overhead isolated |
| 71 | AS latency 200ms in fault test | RS p99 and in-flight/bulkhead verified |
| 72 | AS 503 causes 3 retries | Retry amplification alerted |
| 73 | Cache flush at peak load | Cold-AS spike bounded or degraded safely |
| 74 | New RS pods cold-cache | Autoscale/cold start measured |
| 75 | One AZ fails, AS cross-region | Failover headroom/p99/correctness |
| 76 | SecurityFilterChain bypass during benchmark | Test fails, not counted as useful RPS |
| 77 | `opaqueToken()` MockMvc injection | Not treated as a remote wire test |
| 78 | DPoP cached token without valid proof | Rejected despite throughput temptation |
| 79 | mTLS token wrong certificate | Rejected despite cached active |
| 80 | Sustained target RPS + p99 + success + all negative tests | Formally confirms sustainable throughput |

The matrix is a **quality assurance plan**, not 80 test methods merely asserting `status().isOk()`. Each row needs an appropriate environment and oracle: unit/MockMvc/WireMock, database/Redis integration, k6 open-loop, gateway E2E, or chaos. Performance figures must accompany workload/AS config/TTL/security policy.

## 65. Production checklist before increasing throughput

### Definitions and measurement

- [ ] Distinguished offered, received, completed, useful authorized, and business throughput.
- [ ] Throughput SLO **paired with** p95/p99, error budget, and security gates.
- [ ] Valid baseline and benchmarks covering warm-up/steady/recovery.
- [ ] Generator has enough VUs, tracking dropped iterations and scheduling lag.
- [ ] Measured p99 at client, RS, AS, Redis/DB, and pool queues.
- [ ] Not summing per-layer p99s into end-to-end p99.
- [ ] Separate metrics for authn/cache/AS attempts and business success.
- [ ] Trace/metric labels contain no Bearer tokens/secrets/PII.
- [ ] Stable reference hardware, JVM/Spring versions, DB size, and workload mix recorded.
- [ ] Capacity headroom exists when losing one pod/AZ and during cold cache.

### Resource Server and downstream

- [ ] Proper `SecurityFilterChain`, route matchers, Bearer authentication, and method-security rules.
- [ ] HTTP client/connection pool reused with full TLS server verification.
- [ ] Pool acquire/connect/read/total deadlines bounded, aligned with API SLO.
- [ ] Per-AS in-flight limit, retry budget, and circuit breaker per error category.
- [ ] Never retry `active:false`, AS caller 401 with same credential, or retry 503 indefinitely.
- [ ] Servlet threads/WebFlux event loops/virtual threads matched to drivers and workload.
- [ ] CPU/GC, cgroup throttling, heap, and request queues monitored.
- [ ] DB owner/tenant/ACL queries indexed and not skipped to raise RPS.
- [ ] Bounded rate limiter/load shedding keyed on trusted identity context.
- [ ] Noisy neighbor tenants cannot break shared capacity outside SLO.

### Cache and security posture

- [ ] Introspection `exp` is a hard cap if present; missing exp is never infinite validity.
- [ ] Positive TTL bounded by revoke/claim freshness and clock skew budget.
- [ ] Cache hits do not extend positive validity.
- [ ] L1/L2 preserve absolute `notAfter` and proper issuer/RS caller projections.
- [ ] Cache keys do not contain raw bearer tokens and do not mix trust contexts.
- [ ] Membership/decision/HTTP response caches are scoped to tenant/subject/resource/ACL.
- [ ] Single-flight has bounded waiters and context-scoped keys.
- [ ] Revocation/invalidation cannot be resurrected by stale in-flight responses.
- [ ] AS/cache outages never create a default authenticated principal.
- [ ] DPoP/mTLS proof verified **on every request** if the profile uses sender binding.
- [ ] `401/403` and AS errors properly classified per RFC 6750/7662.

### Testing and rollout

- [ ] Positive verified-token tests and negative expired/revoked/wrong-audience/tenant tests exist.
- [ ] Real AS HTTP stub test exists: Bearer filter → RFC7662 POST, not just `opaqueToken()` mock.
- [ ] k6 open-loop/closed-loop tests with production-like token distribution exist.
- [ ] Tests cover cold cache, AS 429/503, timeouts, Redis failure, burst, failover.
- [ ] Regression gate prevents caching wrong AS projection/cross-tenant data.
- [ ] Security owner approves every TTL/revoke-window change.
- [ ] Metrics/alerts distinguish AS timeout from inactive token.
- [ ] Canary, rollback, capacity worksheet, and incident runbook in place.
- [ ] No benchmark-only auth bypass or debug credential logs deployed.
- [ ] Capacity published only after sustained load passes p99, error, resource, and correctness checks.

## 66. Self-check questions

**1. What is Resource Server throughput?**  
The number of operations/requests completed per unit of time, though capacity must distinguish valid useful requests from all HTTP responses.

**2. Do 10.000 concurrent users equal 10.000 RPS?**  
No; concurrency, request arrival rate, and response time are different quantities.

**3. How does Little’s Law apply?**  
In steady state, `N≈λ×W`; it describes average in-flight work, not directly the thread count to configure.

**4. Why is peak RPS not sustainable throughput?**  
Peak may coincide with p99, error rates, or queues exceeding SLO and cannot be sustained.

**5. Why does 100.000 HTTP 401/s not prove 100.000 useful RPS?**  
401s are rejected requests, not successful business operations.

**6. If AS quota is 800 calls/s, hit rate 80%, 1 attempt/miss, and 1 check/request, what is the approximate AS-limited ceiling?**  
Around `800/0,20=4.000 RPS` assuming no other bottleneck.

**7. Does adding RS pods always scale throughput linearly?**  
No, because of shared AS/DB/Redis/gateway, cold caches, and retries.

**8. Is a larger pool always faster?**  
No; it can saturate the AS/DB, increasing queues and tail latency.

**9. Do WebFlux or virtual threads eliminate AS HTTP latency?**  
No; they mainly change waiting mechanisms and thread resource usage.

**10. How can a closed-loop load test yield overly optimistic results?**  
When the server slows down, clients wait and automatically lower offered RPS, masking overload.

**11. What does k6 `dropped_iterations` mean?**  
Some scheduled iterations were not launched; check VU allocation/generator and SUT latency before declaring the target met.

**12. Which unit does `http.server.request.duration` use in OpenTelemetry?**  
Seconds (`s`), as a histogram of inbound HTTP server request durations.

**13. Can a cached token `active:true` skip owner/ACL checks?**  
No, token state and domain authorization are distinct facts.

**14. What does RFC 7662 require for an introspection response with `exp`?**  
Do not cache the response past the expiry time.

**15. Is a cache key by raw token or HMAC(T) always sufficient?**  
No, because the AS can return different projections by issuer/RS caller/resource/tenant context.

**16. How to handle an AS outage when the cache has expired?**  
Fail closed; do not construct a privileged principal from stale state.

**17. Should AS `active:false` be retried to boost throughput?**  
No; that is a rejected token, and retrying adds useless load.

**18. What can cause good p50 alongside bad p99?**  
AS misses, pool waits, GC pauses, Redis p99, DB locks, retries, CPU throttling, or cold connections.

**19. Should TTL be increased from 5s to 60s to hit an RPS target?**  
Only if the security owner approves the freshness/revocation budget and tests confirm; never do so automatically.

**20. What is the core rule?**  
**Count useful throughput only when requests are properly authenticated/authorized; measure throughput alongside p99, errors, and resources; optimize bottlenecks safely without trading away unauthorized access.**

## 67. Runbook when Resource Server throughput drops suddenly

1. **Isolate:** API route, version, region, tenant-tier, time of deploy/rotation/scale, and error window.
2. **Distinguish:** Did offered RPS drop, received RPS drop, useful RPS drop, or 401/429/503 rise?
3. **Compare p99:** client, gateway, RS server span, outbound AS client span, DB/Redis.
4. **Check generator/traffic:** is real load up or is it an invalid-token bot flood? Never log raw tokens.
5. **AS health:** active/inactive ratio, 429/5xx, caller 401, CPU/database/quota, p99.
6. **RS pools:** HTTP AS pool pending, active connections, total deadlines, servlet threads/event loops.
7. **Cache:** hit/miss/evictions, cold start, L1/L2 outage, TTL/`exp`, wrong AS context hits.
8. **JVM/infra:** CPU throttling, heap/GC, thread lock contention, network/TLS errors, DB pool.
9. **Retries:** actual AS attempts per miss, circuit breaker/bulkhead state, SDK token-refresh storms.
10. **Tenant fairness:** is one tenant saturating shared capacity? Use trusted identifiers only.
11. **Mitigation:** reduce retries/bursts, shed load per contract, roll back deployment, adjust AS capacity/failover or connection pooling as planned.
12. **Never mitigate by failing open:** do not drop `active`/audience/tenant/ACL or use expired cache to save p99.
13. **Verify recovery:** useful RPS and p99 meet targets, 5xx/429 drop, AS is stable, security-negative tests pass.
14. **Post-incident:** add regression load/chaos tests, capacity headroom, AS/cache/RS SLOs, and caller-safe observability.

## 68. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS–AS introspection, `active`, and cache/revocation tradeoffs.
- [RFC 7662 `2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): POST form-token and AS caller authentication.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): `active:true/false`, per-RS caller projections.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): hard `exp` cache limit, revoke liveness.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer HTTP scheme, error challenges, and credential handling.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoke semantics, token/grant considerations.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): resource/issuer restrictions, security practices.
- [RFC 8707 — OAuth 2.0 Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html): audience/resource targets.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens and per-request proofs.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): filter/authentication pipeline, introspector, and scope mapping.
- [Spring Security — Servlet OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): authentication and Bearer token architecture.
- [Spring Security — MockMvc OAuth2 Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` injection, distinction from HTTP introspection.
- [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive introspection and resource server.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): HTTP server/client instrumentation, Micrometer/observations.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): observation registry and tracing integration.
- [OpenTelemetry — HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): `http.server.request.duration` and `http.client.request.duration` in seconds.
- [OpenTelemetry — HTTP Spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): server/client span semantics.
- [Grafana k6 — Constant Arrival Rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): open-model request scheduling.
- [Grafana k6 — Arrival-rate VU Allocation](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/arrival-rate-vu-allocation/): `preAllocatedVUs` and load-generator sizing.
- [Grafana k6 — Dropped Iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/): detect missing scheduled load.
- [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/): performance gates/CI.
- [Caffeine — Eviction Policies](https://github.com/ben-manes/caffeine/wiki/Eviction): expire-after-write/access and cache limits.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): bounded key lifetimes.
- [WireMock — HTTP Fault Simulation](https://wiremock.org/docs/simulating-faults/): AS latency/error injection.
- [Little’s Law — Queueing Theory](https://en.wikipedia.org/wiki/Little%27s_law): stable average in-flight operations, `N=λW`.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny-by-default, and object ACL.
- [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): tenant separation and trustworthy context.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): token/secret/PII log redaction.

> **Remember:** **Resource Server throughput must be measured in useful authorized business operations/s under a defined workload, not by VU count, target RPS, or fast responses that are mostly 401/503.** With opaque tokens, Spring Security typically has to introspect with the AS, so useful throughput can be limited by **AS quota, remote latency, HTTP pool/concurrency, cache hit rate, and number of RS hops**, shifting to CPU/DB/Redis once the AS is optimized. Quantify using offered/completed RPS, Little’s Law, p95/p99, AS attempts/miss, cache age, and security-negative tests; verify with k6 open-loop, WireMock, Actuator/OpenTelemetry, and cold/steady/burst/outage load scenarios. **Never increase throughput by dropping Bearer validation, issuer/audience/scope/tenant/owner checks, mis-sharing caches, or accepting expired tokens when the AS is down. Sustainable throughput is only meaningful when correctness, revocation, privacy, and fail-closed remain intact.**


