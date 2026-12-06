# Connection Pooling

**Chapter:** Performance  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

A **Resource Server (RS)** using OAuth 2.0 **opaque access tokens** typically has to send an HTTP `POST` to the **Authorization Server (AS)** via **token introspection** (RFC 7662) to determine whether a token is still `active`. If the application opens a new TCP/TLS connection on every verification, the cost of connect, TLS handshake, DNS when needed, socket allocation, and CPU can increase sharply. However, if the **connection pool** is misconfigured, requests waiting for verification can queue up, one tenant can exhaust all connections, idle connections can be closed by a load balancer, or credentials/certificates can be used against the wrong AS.

**Connection pooling** is the technique of keeping and distributing **reusable HTTP/TCP/TLS connections** across multiple network requests, instead of creating new ones repeatedly. For opaque tokens, the specific goal is to reduce the cost of **RS → AS introspection** while accurately maintaining **issuer, audience, scope, expiration, revocation, tenant, OAuth client authentication, and sender binding**.

> **Security point:** A connection pool **is not a token validation cache**. Having an open HTTP connection to the AS **does not prove the access token is still valid**. If the AS does not return a trustworthy result, the RS must **fail closed**; never skip introspection, disable TLS, or send raw tokens to another host just to avoid waiting on the pool.

The examples are primarily based on **Spring Boot 3.x / Spring Security 6.5.x Servlet Resource Server**, Java 17+, and **Apache HttpClient 5 classic/blocking**. Other versions, especially Spring Boot 4 / Spring Security 7.x, have different APIs and defaults; always check the BOM, Javadoc, and actual tests. All URIs, tokens, client secrets, and ms/connections/RPS numbers in this lesson are **fixtures or illustrative assumptions**, not standard benchmarks.

## 1. What should you understand after this lesson?

After this lesson, you will be able to:

1. Explain **HTTP persistent connection / keep-alive**, pool lease/release, idle/TTL, and the scope of a `route`.
2. Distinguish **connection pools**, **authentication cache**, **thread pools**, **token issuance/refresh**, and **request retries**.
3. Trace the critical path **Bearer filter → opaque introspector → HTTP pool → AS → authorization**.
4. Read metrics for **leased, available, pending, pool-acquire wait, connect/TLS/read latency, and timeout**.
5. Estimate connection demand using **Little's Law** and understand when enlarging the pool overloads the AS.
6. Configure a shared HTTP client with **total/per-route limits**, connection TTL/idle eviction, request timeouts, and TLS validation.
7. Wire a **pooled `RestOperations`** into `SpringOpaqueTokenIntrospector` properly in Spring Security 6.x.
8. Verify **HTTP Basic or mTLS RS credentials** are not sent to the wrong issuer/proxy/tenant.
9. Test **pool exhaustion**, stale idle connections, AS failover, rolling restarts, credential rotation, and timeouts.
10. Optimize p95/p99 without weakening **active/audience/scope/exp/revoke/fail-closed** standards.

## 2. Where in the authentication flow is the pool actually used?

A typical request:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant POOL as RS HTTP Connection Pool
    participant AS as Authorization Server
    C->>RS: GET /orders/42 + Bearer A
    RS->>RS: BearerTokenAuthenticationFilter
    RS->>POOL: Lease connection for trusted AS route
    alt Idle reusable connection exists
        POOL-->>RS: Existing authenticated transport connection
    else New connection allowed under pool limit
        POOL->>AS: DNS/TCP/TLS setup
        AS-->>POOL: Established connection
        POOL-->>RS: New connection
    else Pool saturated
        Note over RS,POOL: Wait bounded by pool lease timeout
    end
    RS->>AS: POST /introspect token=A; RS caller credentials
    AS-->>RS: HTTP 200 {"active":true,...}
    RS->>POOL: Release reusable connection
    RS->>RS: Validate aud/scope/exp/tenant/owner
    RS-->>C: 200 / 401 / 403 by security policy
```

**Responsibilities of each layer**:

| Layer | What does it do? | What must it NOT do? |
|---|---|---|
| OAuth Client | Sends the Bearer access token to the protected API. | Must not choose an arbitrary AS introspection URL for the RS. |
| Spring Security filter/provider | Creates or rejects Authentication based on the token. | Must not allow access on AS timeout just because “a connection existed”. |
| `OpaqueTokenIntrospector` | Receives active/metadata results from the AS. | Must not infer `active:true` from HTTP 200 while ignoring the `active` field. |
| HTTP client + pool | Leases/reuses connections to the **trusted AS route**, enforces timeout/TLS/proxy. | Must not cache token permissions or switch AS/credentials arbitrarily. |
| Authorization Server | Authenticates the RS caller, verifies the token, and returns `active`. | Must not disclose metadata to an RS unauthorized to introspect. |
| Domain authorization | Checks audience/scope/tenant/object per policy. | Must not assume `active:true` means permission to read any data. |

### Where is the pool NOT located?

- `SecurityContextHolder` is not an HTTP connection pool.
- An `OAuth2AuthenticatedPrincipal` cache is not a socket pool.
- A database connection pool (HikariCP) is a different dependency from the HTTP pool to the AS.
- A token cache inside the AS is a state-lookup cache, unlike the RS→AS pool.
- **Refresh token grant** belongs to OAuth Client→AS, not done by the Resource Server itself.

## 3. Without pooling: each request sets up a new TCP/TLS connection

With an HTTP client that creates a new connection for every `POST /introspect`:

```text
Request #1
  -> DNS if needed -> TCP connect -> TLS handshake -> POST -> AS -> close

Request #2
  -> DNS if needed -> TCP connect -> TLS handshake -> POST -> AS -> close

Request #3
  -> DNS if needed -> TCP connect -> TLS handshake -> POST -> AS -> close
```

Typical costs include:

- **TCP handshake**, RTT, socket setup, and kernel resources.
- **TLS handshake**/certificate verification, CPU, and network RTT; TLS 1.3/session resumption can change the cost but does not make it zero.
- **mTLS client certificate/key operations**, if the introspection caller uses mTLS.
- **DNS resolution** when the DNS cache has expired, not necessarily on every request.
- **Connection cleanup**, ephemeral ports, and TIME_WAIT when creating/closing many connections.
- **AS/Load balancer accept rate**, SYN queues, and TLS termination capacity.

**Do not assume every request does a DNS lookup**: HTTP clients and the OS cache DNS; measure the actual DNS layer in your environment.

### Illustrative latency model

| Component | Per request without pooling | Pool hit (hypothetical) |
|---|---:|---:|
| Pool lookup/lease | Negligible | 0,2 ms |
| TCP connect | 8 ms | 0 ms |
| TLS handshake | 18 ms | 0 ms |
| HTTP request/AS/response | 30 ms | 30 ms |
| Release/cleanup | 2 ms | 0,2 ms |
| **Illustrative total** | **58 ms** | **30,4 ms** |

The numbers are only a **hypothetical trace**, not a benchmark. If the AS is in a distant region, RTT is higher; if an idle connection was closed, the pool “hits” but reuse fails and must reconnect. If the AS is queueing for 300ms, saving 26ms of handshake does not solve the main bottleneck.

## 4. HTTP keep-alive and a pool are not completely identical

**HTTP persistent connection / keep-alive** means a single connection can be used for multiple requests per protocol and server/client policy. A **pool** manages **a collection of connections** that are waiting or in use:

```text
Trusted AS route: https://auth.example.test:443

Pool slots:
    C1: leased to request A
    C2: leased to request B
    C3: idle / available
    C4: expired (to be discarded)

Request C:
    -> lease C3 (reuse)
    -> POST /introspect
    -> consume/close response body
    -> release C3 to pool
```

### Important states

| State | Meaning | Metric |
|---|---|---|
| **Leased/active** | Connection is currently used by a logical operation. | `leased` |
| **Available/idle** | Connection returned to the pool, leasable if still healthy. | `available` |
| **Pending/waiters** | Requests waiting for a connection slot. | `pending` |
| **Max total** | Connection ceiling at the connection manager. | `maxTotal` |
| **Max per route** | Connection ceiling for a specific route. | `defaultMaxPerRoute` or route override. |
| **Expired/stale** | No longer reusable per TTL/idle/health. | Evicted/stale counts if instrumented. |

**Connections ≠ concurrent requests in all HTTP versions**: with **classic HTTP/1.1** there is typically one in-flight request per leased connection; with **HTTP/2 multiplexing**, multiple streams can share a single connection, so concurrency limits must account for **max streams and HTTP client capabilities**. Do not apply HTTP/1.1 math unchanged to HTTP/2.

## 5. Lifecycle: create, lease, use, release, and evict

```mermaid
flowchart TD
    Q["New introspection request"] --> P{"Available trusted route connection?"}
    P -->|"yes"| V["Validate reusable / lease"]
    P -->|"no"| C{"Below per-route and total caps?"}
    C -->|"yes"| N["Open TCP + TLS to trusted AS"]
    C -->|"no"| W["Pending lease queue"]
    W --> T{"Lease timeout or cancellation?"}
    T -->|"yes"| F["Fail closed; capacity/dependency error"]
    T -->|"no, slot available"| V
    N --> X["POST token introspection"]
    V --> X
    X --> Y{"Transport response completed?"}
    Y -->|"yes, fully consumed"| R["Release reusable connection"]
    Y -->|"broken/timeout/closed"| D["Discard connection"]
    R --> E{"TTL/idle/keep-alive still allows reuse?"}
    E -->|"yes"| ID["Available for next request"]
    E -->|"no"| D
```

**Actual behavior is determined by the client library**. On lease, a connection previously closed by the AS/LB may raise an error; an unconsumed/unclosed response body can prevent the connection from returning to the pool, causing `leased` to grow forever.

### Role of the response lifecycle

With an HTTP client managing `ClientHttpResponse` or streaming directly:

- Read the body/parse according to the schema.
- Close the response properly even on exceptions.
- Do not hold the InputStream open after the request finishes.
- Do not consume an unbounded body if the AS returns oversized JSON.
- Test that pool `leased` returns to baseline after success, 401/503, malformed bodies, and timeouts.

Spring `RestTemplate` generally manages responses per its contract, but **custom interceptors/request callbacks** can still leak resources if mishandled.

## 6. HTTP/1.1 vs HTTP/2 multiplexing

| Aspect | HTTP/1.1 pooled connections | HTTP/2-capable client/AS |
|---|---|---|
| Concurrent requests per connection | Typically one in-flight request/connection. | Multiple streams can be concurrent. |
| TCP/TLS overhead | Reduced by reusing multiple connections. | Can reduce connection count via multiplexing. |
| Concurrency limit | Per-route/total pool slots. | Streams/connection + client/server limits + pool policy. |
| Head-of-line | Each connection serves one request; waits on pool when slots run out. | May encounter TCP-level HOL or stream scheduling; does not remove HOL at all layers. |
| Tuning | Leased/pending/connect/reuse. | Active streams, max concurrent streams, flow control, reconnect. |
| Java implementation | Apache HttpClient 5 classic `PoolingHttpClientConnectionManager`. | Requires an HTTP/2-capable async client/stack tested for compatibility. |

**Do not claim `RestTemplate + HttpComponentsClientHttpRequestFactory` will multiplex HTTP/2** just because the server supports HTTP/2. Check the actual HTTP client implementation/ALPN/negotiated protocol.

### When can HTTP/2 help?

A regional AS endpoint with many concurrent small requests can benefit from multiplexing if client/server support is solid; however, AS processing limits, rate limits, and client certificates still apply. Benchmark cold/warm and under load rather than switching protocols assuming every p99 will drop.

## 7. What is a Route in Apache HttpClient?

**Per-route** does not necessarily correspond to per-tenant, per-URI path, or per-application hostname. An `HttpRoute` can include **target host + scheme/port + proxy/local route/tunnel characteristics**.

```text
https://auth.example.test:443/oauth2/introspect
https://auth.example.test:443/realm/acme/introspect
https://auth.example.test:443/realm/globex/introspect

May share the same target route/transport pool.
The path does NOT automatically create a different pool.
```

Therefore:

- `setMaxConnPerRoute(40)` typically limits **within a route**, and does not automatically separate Acme/Globex if they share a host.
- If two tenants use the same AS host with different mTLS certificates, **you cannot rely on path alone** to isolate connections.
- `MaxConnTotal` limits the entire manager, which can let one AS consume another AS's capacity.
- A proxy can alter the route key, affecting reuse and TLS tunneling.

### Do not let Client data choose the route

Opaque tokens do not carry a readable issuer under the standard contract. **Never take the AS URL from `X-Issuer`, a self-decoded `iss` from an opaque string, or a Client request query** to send raw tokens to an arbitrary host; that can lead to SSRF/token exfiltration.

Select the AS from a **trusted tenant/resource registry** and keep it fixed for a logical introspection request; if failover exists, only fail over among approved endpoints in the same trust domain.

## 8. Max total and max per-route

Two main limits in Apache classic pooling:

```text
maxTotal = 120
defaultMaxPerRoute = 40

AS A route:
    <= 40 live pooled connections

AS B route:
    <= 40 live pooled connections

Across all routes:
    <= 120 pooled connections
```

This is a **hypothetical configuration**. If four AS routes each need 40 connections, total demand could be 160, yet `maxTotal=120` forces some requests to wait even when individual routes have not hit their per-route cap.

### Do not set MaxTotal = RPS

`RPS` is a rate in requests/second. `Connections` is the number of concurrent in-flight transports that may be needed. The two quantities are related through **duration and concurrency**, not equality.

### Changing the numbers carries risks

| Change | May improve | May worsen |
|---|---|---|
| Increase per-route limit | Reduces pool waiting when a healthy AS has spare capacity. | AS overload/429, high TLS CPU/FD usage. |
| Increase maxTotal | Reduces contention across routes. | Ephemeral port/FD exhaustion or exceeding AS capacity. |
| Decrease per-route limit | Protects the AS from bursts/retries. | High pending queue/API p99 rise if too low. |
| Decrease maxTotal | Reduces resource footprint. | Noisy-neighbor effects, multi-route pool starvation. |

**Choose pool sizes based on measured offered load, AS capacity, concurrency, and tail latency**, instead of copying `maxConnTotal=200` from an official example as a “standard value”.

## 9. Little's Law for estimating connection demand

For a stable system, **Little's Law**:

\[
L = \lambda W
\]

Where:

- \(L\): average number of operations inside the measured boundary.
- \(\lambda\): throughput in operations/s.
- \(W\): average time an operation spends inside the boundary (seconds).

### In-flight introspection example

Suppose an RS pod handles **600 introspection calls/s** with an average remote service time of **50ms**:

\[
L_{\mathrm{inflight}} \approx 600 \times 0.05 = 30
\]

About **30 average in-flight calls**. If AS latency rises to 200ms while throughput stays 600/s:

\[
L_{\mathrm{inflight}} \approx 600 \times 0.2 = 120
\]

If the pool has 40 connections, requests will **pend/queue** and throughput may not hold 600/s. When including pool wait in \(W\), \(L\) represents **leased + queued** correspondingly, not directly open sockets alone.

### Headroom, peaks, and distribution

A pool size of 30 matching average concurrent calls **usually lacks headroom for bursts and p99**. Yet setting 300 is also bad if the AS can only handle 50 active calls. You must measure:

1. `leased`/`pending` p50/p95/p99 and peak per route.
2. Connection acquisition latency.
3. AS p95/p99 latency and 429/503/timeouts.
4. CPU, FDs/memory, network, and client thread count.
5. Traffic burst shape/token reuse/cache misses.
6. Rate limits/quotas per RS introspection credential.

**Little's Law is an average-case estimate**, not the sole algorithm for computing a safe pool size.

## 10. Connection pooling vs authentication caching

Both mechanisms are often loosely called “caches” yet mean completely different things:

| Mechanism | What does it cache/reuse? | Still need to send AS requests? | Revoke/exp impact |
|---|---|---|---|
| **Connection pool** | TCP/TLS transport connections. | **Yes**, every introspection still sends a request. | Does not make `active:true` stale; does not replace AS decisions. |
| **Positive introspection cache** | Verified `active:true` and principal/metadata. | Possibly **no** on allowed cache hits. | Can delay revocation; TTL ≤ `exp`, policy/no-store. |
| **Negative introspection cache** | Verified `active:false` marker if allowed by AS. | Possibly **no** on cache hits. | Can false-deny if replication lags/TTL is long. |
| **AS token-store cache** | AS backend lookup/status. | RS still sends HTTP calls. | Depends on AS consistency. |
| **Client refresh token state** | Credential Client uses to get new access tokens. | Does not replace RS introspection. | Separate grant rotation/revocation. |

### Key illustration

```text
Persistent TCP/TLS connection reused 10,000 times:
    + saves repeated connection setup
    + each AS introspection still checks token state

Cached active result reused 10,000 times:
    + may avoid AS HTTP calls
    - token state freshness/revocation must be bounded
```

**Optimizing pooling before increasing authentication cache TTL** is usually an option with fewer security freshness tradeoffs, since it still queries the AS on every request. However, pooling also has credential/issuer/TLS and capacity risks that must be tested.

## 11. Idle timeout, connection TTL, and token `exp` are three different things

Three concepts easily confused:

| Concept | Subject | Example | Decision |
|---|---|---|---|
| **Idle timeout** | An unused TCP/TLS connection. | Close connection after 30s idle. | Can the pool reuse an idle connection? |
| **Connection TTL** | Maximum lifetime of a pooled connection. | Discard after 5 minutes despite many reuses. | How long before needing to reconnect/renegotiate? |
| **Access token `exp`** | Validity of the OAuth credential. | Token expires after 10 minutes. | May the RS grant access for the credential? |
| **Introspection cache TTL** | Age of an AS-verified `active:true` result. | Cap at 5s per revoke SLA. | Can the remote call be skipped on a cache hit? |

**Never use connection TTL as the validity duration of an access token.** A connection reused for 30 minutes does not keep a token sent 30 minutes ago active. Every independent introspection request needs a valid AS result/verified cache entry.

### Idle and lifetime operate independently

```text
Connection C1 created at T0
T+10s: introspection A uses C1
T+20s: introspection B uses C1
T+30s: introspection C uses C1

Idle timeout = 15s
    -> no idle period exceeded; may remain alive

Absolute connection TTL = 25s
    -> C1 should not be reused at T+30s
    -> establish replacement connection
```

**Idle timeout** does not replace **absolute TTL**: with continuous traffic, idle timeout may never trigger. Conversely, too short a TTL causes reconnect/TLS churn even on healthy connections.

## 12. Keep-Alive header, server idle timeout, and load balancers

The AS or a reverse proxy can close an idle connection before the RS attempts to reuse it. Example:

```text
AS load balancer idle timeout:  20s
RS pool idle reuse limit:       60s

T+0:  connection C1 established
T+2:  response complete, C1 idle
T+22: LB closes C1
T+30: RS leases C1 thinking it is reusable
T+30: request may fail on stale connection
```

### Consequences

- TCP reset/`NoHttpResponseException` when using a dead connection.
- Higher p99 due to reconnects/retries.
- Unexpected spikes in AS call counts.
- If the HTTP request was already processed by the AS before the response was lost, the outcome is indeterminate and retries need a contract.

### Strategy

1. Know the **AS/LB idle timeout** if a reliable contract exists.
2. Set client idle expiry/eviction **moderately shorter** than the upstream idle timeout, accounting for network zones and resources.
3. Enable validation-after-inactivity/stale checks when supported by the client library and its overhead has been measured.
4. Evict connections past TTL/idle; do not reuse suspected broken sockets.
5. Do not auto-retry every `POST` on stale connections; verify the RFC 7662 introspection repeatability contract.
6. Test idle gaps longer than the AS/LB timeout with fault injection/real sockets, not just JSON stubs.

**Do not rely on `Connection: keep-alive` as a guarantee the server will keep the connection open forever**. HTTP/1.1 persistent connections can be closed at any time; the pool must handle closed state and fall back to a new connection per policy.

## 13. Stale connection validation and check overhead

A previously healthy connection can become stale due to:

- AS rolling restarts or Load Balancer rebalancing.
- NAT/firewall idle cleanup.
- Idle timeouts at the AS or an intermediary.
- Half-open network state, TCP resets, route/proxy changes.
- AS actively sending `Connection: close` after a response.

The HTTP client's **validation after inactivity** can help detect closed sockets before sending a request. However, stale checks do not always catch every network break immediately, and they also carry overhead.

### Decisions requiring measurement

| Symptom | Investigate |
|---|---|
| First requests after 30–60s idle frequently reset. | Idle eviction/validate-after-inactivity. |
| Every request opens a new connection. | Pool lifecycle, keep-alive/server close. |
| Pool `leased` never drops. | Unclosed responses, streaming leaks, cancellations. |
| Too many idle connections despite low RPS. | Idle eviction and max idle/capacity. |
| Long-lived connections sent to a draining AS node. | Connection TTL/DNS/LB behavior. |

### Distinct from timeouts

`validateAfterInactivity` is not **connectionRequestTimeout**, nor does it replace **connectTimeout**, **responseTimeout**, or the **overall authentication deadline**. Each timing layer must be measured separately.

## 14. DNS, IP rotation, and “sticky connections”

An AS hostname can resolve to multiple IPs that change during rollouts:

```text
auth.example.test -> 10.0.1.10, 10.0.1.11 at T0
auth.example.test -> 10.0.2.10, 10.0.2.11 at T1
```

A pool can reuse an existing TCP/TLS connection to an old IP because **DNS is only consulted when opening a new connection**. Therefore:

- Lowering DNS TTL does not automatically close existing live connections.
- Connection TTL should not be pinned forever if the AS/LB requires rotation.
- Too short a TTL causes TLS/connect churn; too long a TTL can slow failover.
- A circuit breaker/routing policy must target a trusted **AS issuer/domain**, never switching endpoints based on a Client's opaque token.

### Verifying rolling restarts

```text
Start:
    AS node 1 and node 2 healthy
    RS has 20 pooled connections

During:
    Node 1 drained/shutdown
    DNS/LB removes node 1

Expected:
    Existing requests handled or fail within deadline
    Broken connections discarded
    New connections reach healthy trusted endpoints
    No unknown-host/HTTP downgrade/token leak
    Resource Server continues to enforce active/aud/scope
```

**Never retry AS B with a different issuer** to “achieve availability”; failover may only go to endpoints within the same trust domain with approved token-state consistency.

## 15. Sockets, file descriptors, and ephemeral ports

Having no pool or over-creating pools consumes OS resources:

- **File descriptors/sockets** on both RS and AS.
- **TCP TIME_WAIT** after many short-lived connections; client ephemeral ports per network tuple/OS behavior.
- **Memory for TLS sessions**, buffers, and connection state.
- CPU for TLS handshakes/cert validation.
- SYN backlog/accept queues at the AS or ingress.

### Production symptoms

```text
connect errors increase
too many open files
ephemeral port exhaustion / cannot assign requested address
AS TLS handshake CPU spikes
short-lived connections >> actual introspection request count
```

### Do not fix only with sysctl

Increasing FD/ephemeral port ranges can help per capacity policy, but check first:

1. Is `new RestTemplate/new HttpClient` accidentally created per request?
2. Is the pool shared/singleton properly across the application lifecycle?
3. Are response bodies/HTTP clients closed/released?
4. Are connections receiving `Connection: close` from the AS/proxy or request factory?
5. Is idle eviction closing every connection too early?
6. Is a retry storm multiplying attempts?

Never tune OS TCP settings to mask an application connection leak.

## 16. Connection leasing queue and three distinct timeouts

In Apache HttpClient 5, distinguish:

| Timeout | Effect | Error/symptom when exceeded |
|---|---|---|
| **Connection request / lease timeout** | Maximum time **waiting for a slot** from the connection manager. | Pool saturated, pending requests time out. |
| **Connect timeout** | Time to connect to the remote transport endpoint, per HTTP client/TLS semantics. | Connect timeout, route/network issue. |
| **Response timeout** | Limit waiting for a response per HTTP client transport semantics. | AS slow/read timeout; not automatically an end-to-end operation deadline. |
| **Total introspection deadline** | Limit across waiting + connect + TLS + HTTP + parsing + retries. | Logic protecting the request's authn budget. |

### Example

```text
T0:          request needs to introspect A
T0 + 120ms:  waited for pool lease
T0 + 140ms:  TCP established
T0 + 160ms:  TLS handshake finished
T0 + 400ms:  AS response received

Pool wait = 120ms
Connect/TLS = 40ms
Network/AS response = 240ms
Total authn remote path ~400ms
```

If you only measure `time_to_first_byte`, the **120ms pool wait** is hidden; adding AS CPU may not fix it. If you only measure the network span without queueing, metrics can easily lead to the wrong choice.

### Pool timeout is not fail-open

When the lease times out, the RS **has not verified the token**; it must not treat the token as `active:true`. Classify it as a dependency/capacity failure, **fail closed**, and if the API contract permits, map to 503 rather than saying “token expired”.

## 17. Total deadline and retries must not extend indefinitely

An illustrative policy:

```text
Total authn budget:                  650ms
Pool acquisition timeout per try:   100ms
Connect timeout:                    150ms
Response timeout:                   350ms
Retry:                              at most 1 retry, only transient errors
Backoff:                            up to 50ms + jitter
```

Do not sum `100 + 150 + 350` and conclude it fits: response reads, DNS, TLS, parsing, and retries can exceed the budget. **The total deadline must cap attempts by remaining time**, including pool waits.

### Timeline

```text
T+0:   initial lease pending
T+80:  connection leased
T+280: response timeout
T+280: backoff request 50ms; remaining 370ms
T+330: second attempt starts
T+650: total deadline reached before valid AS result
Result: fail closed, no principal, no stale cache bypass
```

### Retryable vs terminal

| Outcome | Retry? | Why? |
|---|---|---|
| HTTP 200 `active:true` | No. | AS decision obtained; check local policy. |
| HTTP 200 `active:false` | No. | Token inactive per AS; do not retry to “find active”. |
| AS HTTP 401/403 RS credentials | No. | Caller/config error, not a transient network fault. |
| HTTP 429/502/503/504 | Conditional. | Retry-After, deadline, backoff, AS policy. |
| Connect/lease timeout | Conditional. | Pool overload may require **fast rejection** rather than immediate retry. |
| TLS certificate mismatch | No. | Must not downgrade TLS or pick an unknown host. |
| Wrong `aud`/tenant/scope | No. | Local authorization/policy denial. |

**POST introspection is not treated as idempotent by HTTP defaults**. Only retry network errors when the AS contract confirms appropriate repeatability and you have evaluated that the request may already have been processed before the response was lost.

## 18. Retry amplification and pool exhaustion

Suppose **1.000 cache misses/s** hit the AS, with each logical request trying up to 3 attempts on AS 503. Worst case:

```text
1000 logical introspections
  × 3 HTTP attempts
  = up to 3000 HTTP requests to AS
```

With a pool size of 50, these retries compete for the same connections as initial requests. **Putting a retry decorator outside the HTTP client** without a per-operation deadline can cause `pending` and Servlet threads to pile up.

### Prevention

1. **Small, fixed max attempts**, clearly counting the initial call in `maxAttempts`.
2. **Exponential backoff with jitter** per AS contract.
3. **Retry-After** on AS 429/503, without sleeping past the request deadline.
4. **Bulkhead/concurrency cap** for AS introspection, with bounded queues.
5. **Circuit breaker** that does not count `active:false` as a dependency failure.
6. **Disable hidden automatic retries** in the HTTP client if the application already manages retry policy.
7. **Single-flight** for multiple requests with the same token/context on cache miss, when applicable and within freshness policy.

**A larger pool will not solve a retry storm caused by code sending three times as many requests.**

## 19. TLS session resumption, mTLS, and performance

TLS has two main cost layers:

- **New connection setup**: TCP + TLS handshake/certificate validation.
- **Reusing an existing connection**: avoids re-handshaking on every request while the transport connection stays open and healthy.

Session resumption can reduce the cost of **handshakes on new connections**, but it is not equivalent to keeping the same socket; it depends on TLS version, server policy, certificate rotation, and the Java TLS provider.

### When using mTLS RS→AS

The AS requires the Resource Server to present a client certificate to introspect. The pool must be built with the **right TLS context/client identity for the AS**:

```text
RS orders -> AS Orders, certificate orders-rs
RS payments -> AS Payments, certificate payments-rs

DO NOT share a TLS connection authenticated as orders-rs
for requests that require payments-rs identity.
```

**Do not just swap the Basic header and assume the TLS client identity changed**. A pooled mTLS connection that already handshook with an old certificate does not switch to a new certificate when an application secret/cert changes.

### Certificate rotation

When rotating an mTLS certificate or trust roots:

1. Load the new TLS context via validated configuration.
2. Create a new HTTP client/pool or drain/close the old pool per rotation strategy.
3. Verify the AS accepts the new certificate and corresponding client identity.
4. Verify no old connections continue carrying a disallowed identity.
5. Monitor handshake errors and request failures, with rollback/time-bounded dual trust windows.

Never disable hostname verification or use trust-all SSL to “reduce latency”. That leaks raw bearer tokens and RS credentials to MITM attacks.

## 20. HTTP Basic RS authentication and connection reuse

An introspection caller may use `client_secret_basic`; every `POST` must carry the proper authentication header:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opa_SYNTHETIC_TEST_TOKEN&token_type_hint=access_token
```

### Does a shared connection “stick” to the previous token?

No. A TCP/TLS connection is a transport; `Authorization: Basic` and the `token` form body belong to **each individual HTTP request**. Reusing the same connection for token A and then B under **the same RS identity/AS** can be completely valid, provided the client does not share mutable request bodies/headers or mis-cache principals.

### Two distinct types of identity

| Credential | Path | Role |
|---|---|---|
| `Authorization: Bearer A` | OAuth Client → RS. | Access token being verified. |
| `Authorization: Basic <RS credential>` | RS → AS introspection. | RS caller authorized to query token status. |
| Token `cnf`/mTLS/DPoP proof | Client → RS per profile. | Sender proof; does not replace AS introspection caller auth. |

**Never forward Bearer A as the RS's Basic credentials**. Also never log the `token=A` request body or Basic header when HTTP client debugging is enabled.

### Basic secret rotation

Unlike mTLS certificates, Basic credentials are sent **on every request**; during rotation:

- Use a secret provider/bean/interceptor designed for atomic rotation.
- Never let tenant A's request use tenant B's secret over a shared pooled connection.
- If an interceptor holds an immutable old secret, replace the HTTP client or create a new interceptor per policy rather than expecting the pool to update itself.
- Verify **AS HTTP 401** after rotation; that is an RS client auth issue, not proof that the access token expired.

## 21. Per-AS, per-issuer, per-tenant pool isolation

A multi-tenant Resource Server may call:

```text
Tenant Acme:
    endpoint: https://as-acme.example.test/introspect
    credential: acme-orders-rs

Tenant Globex:
    endpoint: https://as-globex.example.test/introspect
    credential: globex-orders-rs
```

If sharing the same connection manager:

- Two hosts can be two distinct routes with per-route caps.
- Yet they still **share maxTotal**, which can cause noisy-neighbor issues.
- Proxies and DNS routing can change route semantics.
- mTLS client identities do not automatically separate by tenant when routing only by URL path.

### Isolation approaches

| Topology | Approach |
|---|---|
| One AS, one RS credential | One dedicated singleton pooled HTTP client for introspection. |
| Multiple AS hosts, same trust/identity policy | One manager with per-route caps + global fairness, if the security contract permits. |
| Multiple ASs, different mTLS client certs | Separate TLS contexts and **separate pools/clients**, preventing wrong-identity reuse. |
| Multiple tenants sharing an AS host with different credentials/quotas | Separate clients/interceptors and a **logical bulkhead** per tenant; if strict transport isolation is needed, separate pools. |
| AS A has 429/503, AS B healthy | Prevent A from consuming all of maxTotal/queues; per-AS circuit/backpressure. |

### Protecting token data

Select the issuer/AS from a **trusted registry**, not from token bytes or Internet-controlled headers. Caches, if present, must be namespaced by AS/tenant/RS caller/audience; **pool isolation and authentication-cache isolation are two separate problems**.

## 22. How does Spring Security opaque token connect by default?

A Spring Boot Resource Server can be configured with:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}
```

When no custom introspector bean is provided, Spring Boot/Spring Security creates an opaque token introspection implementation via autoconfiguration/DSL. However, **configuring those three properties does not explicitly specify pool size, idle TTL, lease timeout, or an AS-specific total deadline**.

**Do not guess that the framework “pools well enough automatically”.** Check:

- Spring Boot/Spring Security version and the actual `ClientHttpRequestFactory`/HTTP transport;
- Whether a custom `RestOperations` is supplied;
- Whether the request factory uses an Apache HttpClient pooled manager, JDK HTTP client, or another type;
- Whether the existing HTTP client enables auto retries/redirects/cookies;
- Whether there is a connection pool for the same AS/RS credential identity or fragmentation per request;
- Observed connections/leasing metrics under real workload.

### Integration contract

In **Spring Security 6.5**, `SpringOpaqueTokenIntrospector(String introspectionUri, RestOperations restOperations)` accepts an application-provided `RestOperations`. **That HTTP client must perform its own client authentication** against the introspection endpoint; this constructor does not take `clientId/clientSecret` from arguments. This is the appropriate extension point for configuring pooling with Apache HttpClient 5.

### What NOT to do

```java
// Anti-pattern: mỗi lần introspect tạo một RestTemplate/HTTP client mới.
// Điều này phá reuse và lifecycle quản lý connection manager.
public OAuth2AuthenticatedPrincipal introspect(String token) {
    RestTemplate client = new RestTemplate();
    // ...
    throw new UnsupportedOperationException("illustrative only");
}
```

Create the HTTP client/pool as a **lifecycle-managed singleton bean**, not with `new` on the hot path. When scaling to multiple RS pods, each pod has its own pool; you must calculate total connections across the deployment.

## 23. Dependencies for Spring Boot 3 + Apache HttpClient 5

A sample Gradle build:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.apache.httpcomponents.client5:httpclient5")

    // Optional: metrics/monitoring.
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.wiremock:wiremock:3.9.2")
}
```

**No hardcoded version for Apache HttpClient 5** so Gradle uses Spring Boot's BOM/dependency management if present. For projects without a BOM, pick a verified compatible version. The WireMock version above is **illustrative** and does not imply the latest release.

### Why choose HttpClient 5 classic?

- Spring Framework 6.x `HttpComponentsClientHttpRequestFactory` supports Apache HttpComponents 5.
- `PoolingHttpClientConnectionManager` supports max total/per-route and connection lifetime/idle eviction.
- `CloseableHttpClient` can be managed as a singleton Spring bean and closed on application shutdown.
- Request timeout/redirect/automatic retry policies have corresponding extension points.

**Do not confuse Apache HttpClient 4 packages with HttpClient 5:** the code uses `org.apache.hc.client5.*` and `org.apache.hc.core5.*`, not the legacy `org.apache.http.*`.

## 24. Configuring ConnectionManager: capacity and lifetime

This example uses **a single AS introspection trust domain** and **hypothetical** values; production must tune based on metrics/SLOs:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class IntrospectionHttpPoolConfiguration {

    @Bean("introspectionConnectionManager")
    PoolingHttpClientConnectionManager introspectionPool() {
        ConnectionConfig connectionPolicy = ConnectionConfig.custom()
            .setConnectTimeout(Timeout.ofMilliseconds(150))
            .setSocketTimeout(Timeout.ofMilliseconds(500))
            .setTimeToLive(TimeValue.ofMinutes(5))
            .setValidateAfterInactivity(TimeValue.ofSeconds(15))
            .build();

        return PoolingHttpClientConnectionManagerBuilder.create()
            .setMaxConnTotal(80)
            .setMaxConnPerRoute(40)
            .setDefaultConnectionConfig(connectionPolicy)
            .build();
    }
}
```

### Parameter explanations

| Option | Example value | Meaning |
|---|---|---|
| `setMaxConnTotal` | 80 | Total connection ceiling across the manager. |
| `setMaxConnPerRoute` | 40 | Connection ceiling per route. |
| `setConnectTimeout` | 150ms | Connection establishment limit per HC5 transport. |
| `setSocketTimeout` | 500ms | Baseline socket I/O timeout; response-specific timeouts can override. |
| `setTimeToLive` | 5 minutes | Maximum lifetime to reuse a pooled connection. |
| `setValidateAfterInactivity` | 15 seconds | After an idle interval, check if the connection is stale before re-leasing. |
| `evictIdleConnections` (Section 25) | 30 seconds | Actively close old idle connections via the HTTP client evictor. |

**A manager does not automatically create 80 connections at startup**. The pool opens connections based on demand/capacity and keeps idle ones if allowed. Prewarming, if any, is a separate configuration and can raise AS startup load.

### Do not set TTL equal to token lifetime

`TimeToLive(5 minutes)` in code is the **connection lifetime**, not the access token TTL, and does not cause `active:true` to be cached for 5 minutes.

### Version-specific API

`ConnectionConfig` and `PoolingHttpClientConnectionManagerBuilder` are Apache HttpClient 5 APIs; setter names can change across minor versions. Check the Javadoc for your exact dependency BOM before copying. Never disable TLS verification just because local HTTP tests succeed.

**Important version note:** `ConnectionConfig.Builder.setIdleTimeout(Timeout)` was added in Apache HttpClient **5.6**. The example above **does not use 5.6-only APIs**, using `setValidateAfterInactivity` together with `HttpClients.evictIdleConnections` in the next section instead. If actually using 5.6+, you can configure `setIdleTimeout(Timeout.ofSeconds(30))` as an alternative or aligned per policy, while avoiding confusing idle expiry with stale validation.

## 25. Configuring pooled `CloseableHttpClient` with timeouts and redirect policy

Add the bean to the same `IntrospectionHttpPoolConfiguration` class from the previous section:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean(name = "introspectionApacheClient", destroyMethod = "close")
CloseableHttpClient introspectionApacheClient(
        @Qualifier("introspectionConnectionManager")
        PoolingHttpClientConnectionManager pool) {

    RequestConfig requestPolicy = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(100))
        .setResponseTimeout(Timeout.ofMilliseconds(400))
        .build();

    return HttpClients.custom()
        .setConnectionManager(pool)
        .setDefaultRequestConfig(requestPolicy)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .disableCookieManagement()
        .evictExpiredConnections()
        .evictIdleConnections(TimeValue.ofSeconds(30))
        .build();
}
```

### Why disable certain default behaviors?

- **`disableAutomaticRetries()`**: avoids an unchecked re-execution layer overriding OAuth introspection retry policy; if retries are needed, manage the error set, attempts, AS contract, and deadline explicitly.
- **`disableRedirectHandling()`**: prevents automatically sending the `token` form body or RS credentials to another host via redirects; the introspection endpoint must be trusted/pinned.
- **`disableCookieManagement()`**: machine-to-machine introspection should not carry unnecessary browser cookies/session state.
- **`evictExpiredConnections()`**: cleans up expired connections, reducing FD leaks/stale routing.
- **`evictIdleConnections(...)`**: actively cleans up long-idle connections; requires testing overhead and LB idle contract.

### Background eviction lifecycle

Apache HC5 may spawn evictors/background resources depending on builder configuration. A Spring bean with `destroyMethod="close"` ensures the HTTP client and its resources shut down cleanly with the lifecycle. **Never create a new client per HTTP request** or omit shutdown, which causes test suites/rolling deploys to leak threads/connections.

### No hard total deadline guarantee

`connectionRequestTimeout=100ms`, `connectTimeout=150ms`, and `responseTimeout=400ms` are **per-layer limits**, **not automatically combined into a 650ms overall cap**. If retries or DNS/queue/body parsing are involved, a separate **request-scoped overall deadline/cancellation policy** is required.

## 26. Creating `RestOperations` with RS Basic authentication

Still in the configuration class, add:

```java
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestOperations;
import org.springframework.web.client.RestTemplate;

@Bean("introspectionRestOperations")
RestOperations introspectionRestOperations(
        @Qualifier("introspectionApacheClient")
        CloseableHttpClient apacheClient,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String rsClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String rsClientSecret) {

    var factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);
    var restTemplate = new RestTemplate(factory);

    restTemplate.getInterceptors().add((request, body, execution) -> {
        request.getHeaders().setBasicAuth(
            rsClientId, rsClientSecret, StandardCharsets.UTF_8);
        return execution.execute(request, body);
    });

    return restTemplate;
}
```

### Credential path

This `restTemplate` **is only for the trusted introspection endpoint**, never shared with arbitrary external URLs. `setBasicAuth` sets the header on every request; pooling only reuses the transport.

**RFC 6749 Section 2.3.1** requires form-encoding `client_id`/`client_secret` before constructing the HTTP Basic credential in OAuth. With the simple ASCII fixture above, there are no reserved characters; **if RS credentials contain `:`, `+`, non-ASCII, or special characters**, you must verify the AS's exact OAuth Basic encoding/profile. Do not assume `setBasicAuth` performs OAuth client-secret form-encoding; use a codec/interceptor tested against the RFC/AS contract.

### Basic secret lifetime

The example intentionally captures the secret when the bean is created. If the secret rotates in Secret Manager, the application needs to **replace the bean/client or use an atomic refresh-capable credential provider**; the pool does not refresh `rsClientSecret` automatically.

### Failures to test

```text
AS 200 active=true + correct RS Basic -> principal accepted subject to policy
AS 401 Basic wrong                    -> fail closed, no client token expired claim
AS 302 to unknown host                -> no follow to host, no token leak
AS TLS certificate invalid            -> reject, do not skip verification
```

## 27. Wiring `SpringOpaqueTokenIntrospector` to the pooled transport

Spring Security 6.5.x provides a constructor accepting `RestOperations`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.web.client.RestOperations;

@Bean
OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Qualifier("introspectionRestOperations")
        RestOperations http,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String introspectionUri) {

    return new SpringOpaqueTokenIntrospector(introspectionUri, http);
}
```

### Why does this constructor fit?

Per Spring Security Javadoc:

```text
SpringOpaqueTokenIntrospector(String introspectionUri,
                              RestOperations restOperations)

The provided RestOperations should perform its own
client authentication against the introspection endpoint.
```

**This means `RestOperations` must set HTTP Basic/mTLS credentials itself**; do not pass `clientId/clientSecret` alongside this constructor expecting Spring to configure Basic auth.

### Security filter chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> {}));
    return http.build();
}
```

**Do not declare two unqualified `OpaqueTokenIntrospector` beans** if the app already has one; verify the chain actually uses the pooled bean. With multiple filter chains, test matcher/order/bean selection and the catch-all deny policy. Other APIs have different requirements; the example only illustrates GET Orders.

### Pooling does not replace authorization

After `introspect(rawToken)`, the RS still needs **exact issuer/audience, token expiration, scope/tenant, and object ownership** per application profile. If principal caching is enabled, inspect TTL/no-store/revocation separately. The pool only reduces TCP/TLS setup latency.

## 28. Spring Security 6.5 builder and 7.x: do not mix APIs

In the same application you may encounter docs showing:

```java
// Spring Security 6.5+ convenience builder:
OpaqueTokenIntrospector simple =
    SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
        .clientId(clientId)
        .clientSecret(clientSecret)
        .build();
```

The convenience builder suffices for demos without transport customization, but **does not guarantee pool size/idle TTL like the example in section 24**. When explicit HTTP client control is needed, the `(String, RestOperations)` constructor with a pooled HTTP transport is an appropriate path in Spring Security 6.x.

### Spring Security 7.1+

Spring Security 7.1+ introduces `RestClientOpaqueTokenIntrospector` using Spring `RestClient`. **Do not import that class for version 6.x or assume 7.0 already has it**. When migrating:

- Revisit the HTTP client/request factory pooling setup.
- Verify how HTTP Basic or mTLS RS credentials are attached.
- Verify timeout/redirect/retry semantics of `RestClient`.
- Check security filter integration, `active:false`, and metadata mapping.
- Re-run pool metrics/reuse/stale-connection tests.

**You cannot infer that a pool exists simply because the API is `RestClient` instead of `RestTemplate`**. What matters is the actual transport factory + connection manager.

## 29. Enable HTTP pooling only for the right dependency

If the application has multiple HTTP clients, avoid sharing a single global pool/`RestTemplate` across:

```text
Introspection AS client:
    fixed issuer endpoint
    RS Basic or mTLS credential
    no arbitrary redirect
    strict AS timeout/fail-closed

Payment provider client:
    different credential and retry semantics
    business idempotency

Public API scraper:
    untrusted outgoing URLs
    SSRF rules
```

### Risks of sharing

- An HTTP interceptor may send RS Basic credentials to a payment/public URL.
- Automatic retries may replay a payment POST.
- A slow service consuming all of maxTotal causes introspection starvation.
- TLS trust/client cert of service A gets used for B.
- Shared observability accidentally logs the introspection body/Authorization.

**Recommendation:** create a named HTTP client/pool dedicated to **the trusted AS introspection dependency**. For multiple distinct AS trust domains, separate clients/managers may be needed, or at least tested per-route/bulkhead + credential isolation.

## 30. Apache HttpClient 5 pool metrics

In classic pooling, `PoolingHttpClientConnectionManager.getTotalStats()` provides these states:

```java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.pool.PoolStats;

PoolStats stats = pool.getTotalStats();

int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
```

### Interpretation

| Metric | What an increase indicates |
|---|---|
| **leased** | AS calls actively using connections; rises with load/AS latency. |
| **available** | Idle sockets ready for reuse; too high may waste FDs. |
| **pending** | Requests waiting for a lease; sustained growth means pool/AS bottleneck. |
| **max** | Capacity ceiling at manager/route level; not the actual open socket count. |

### Alerting strategy

- Sustained `pending > 0` when `leased≈max` and AS p99 is high.
- Pool acquire p95/p99 exceeds budget (e.g., >50ms; threshold from real measurement).
- `leased` does not return to baseline after workload ends ⇒ suspect response leak.
- `available` drops to 0 while `connect`/TLS handshake rate rises ⇒ poor reuse.
- FD/socket count grows while logical request rate is flat ⇒ lifecycle/churn.
- AS 429/503 rises after increasing pool size ⇒ AS is overloaded.

**Do not look at `available=0` alone and conclude the pool is broken**: under high load, having all connections leased is normal. Look at **pending + latency + AS capacity**.

## 31. Exposing pool statistics via Micrometer

Example bean registering gauges from the created `PoolingHttpClientConnectionManager`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean
Object introspectionPoolMeters(
        MeterRegistry registry,
        @Qualifier("introspectionConnectionManager")
        PoolingHttpClientConnectionManager pool) {

    registry.gauge(
        "oauth.introspection.pool.leased",
        pool,
        manager -> manager.getTotalStats().getLeased());

    registry.gauge(
        "oauth.introspection.pool.available",
        pool,
        manager -> manager.getTotalStats().getAvailable());

    registry.gauge(
        "oauth.introspection.pool.pending",
        pool,
        manager -> manager.getTotalStats().getPending());

    registry.gauge(
        "oauth.introspection.pool.max",
        pool,
        manager -> manager.getTotalStats().getMax());

    return new Object();
}
```

**This instrumentation bean example** illustrates the API. Production should use a dedicated `MeterBinder` with a clear lifecycle, avoiding duplicate gauge registration during context reloads/test context caching, and confirming the registry is configured. An `Object` bean solely to trigger side-effect registration is not an optimal pattern for large projects.

### Metric naming

`oauth.introspection.pool.*` are **custom app metrics**, not Spring Security defaults. A Micrometer exporter may translate them into Prometheus names such as `oauth_introspection_pool_leased`; check actual output from Actuator/registry.

### Route-level metrics

Pool totals can hide a saturated AS A while AS B sits idle. With `getStats(HttpRoute)`/route instrumentation, measure per-AS route **using a low-cardinality alias**, never putting full arbitrary URLs, queries, or bearer tokens into labels.

### Do not see pending and blindly enlarge the pool

High pool pending can be caused by rising AS response time; enlarging the pool can make the AS even slower. Measure alongside:

```text
as.introspection.request.rate
as.introspection.remote.duration
as.introspection.outcome (active/inactive/429/503/timeout)
pool.leased / pool.available / pool.pending / pool.max
pool.lease.wait.duration
tcp.connect.duration
tls.handshake.duration
retry.attempts_per_logical_call
```

If the HTTP client does not export a pool lease histogram, instrument directly at **lease acquisition**, or use bounded tracing/debug instrumentation; never take full introspection duration and call it pool wait.

## 32. Prometheus: spotting saturation and pool capacity

Illustrative queries, assuming the exporter produces matching metric names:

```promql
# Fraction of currently leased connections vs configured max
oauth_introspection_pool_leased
/
clamp_min(oauth_introspection_pool_max, 1)
```

```promql
# Pending lease requests. Alert only if sustained with slow AS/request latency.
oauth_introspection_pool_pending
```

If the application exports HTTP pool waiting histograms (custom):

```promql
histogram_quantile(
  0.95,
  sum by (le, as_cluster) (
    rate(oauth_introspection_pool_acquire_duration_seconds_bucket[5m])
  )
)
```

### Reading the graphs properly

- `leased/max≈100%` for a few milliseconds during a burst is not necessarily dangerous.
- Sustained `pending>0` + rising authentication p99 ⇒ pool/capacity bottleneck.
- `available≈max` while AS attempts still open new connections ⇒ pool routing/lifecycle bug.
- `remote AS p99↑`, `leased↑`, and `pending↑` ⇒ slow AS is draining the pool.
- `lease p99↑` while remote AS p99 is steady ⇒ investigate pool size, fairness, leaks, or RS overhead.

**Never put `rawToken`, `sub`, unbounded tenant IDs, or credential digests into metric labels.** Labels should be controlled-set aliases like `service`, `as_cluster`, `route_class`, `outcome`.

## 33. Tracing: separating pool lease, connect/TLS, and AS processing

A suggested distributed trace:

```text
HTTP GET /api/orders/42              310 ms
  security.authentication             260 ms
    opaque.introspection.logical      255 ms
      pool.acquire                     90 ms
      tcp.connect                      22 ms
      tls.handshake                    30 ms
      as.http.response                 110 ms
      json.parse/principal.map          3 ms
  security.authorization               10 ms
  orders.business                      30 ms
  http.response                        10 ms
```

**This is a hypothetical trace**. Not every transport emits all spans; a keep-alive hit in the pool normally has no connect/TLS spans on each request.

### Questions the trace answers

1. Did the AS actually spend 110ms processing the token, or did pool wait take 90ms?
2. Is every request cold-connecting because the pool is recreated?
3. Did the AS endpoint change region/route after deployment?
4. Did retries multiply HTTP calls inside a single logical introspection?
5. Is the authorization DB/object policy slow even though the AS is fast?

### Trace privacy

Never export:

```text
Authorization: Bearer <raw_token>
Authorization: Basic <rs_secret>
POST body: token=<raw_token>
DPoP proof body or private key material
Opaque token as span name/attribute
```

Keep `trace_id`, AS alias, outcome, and timings; sanitize HTTP instrumentation/exception messages. **Incoming trace context from the Internet must not automatically carry PII/token baggage to the AS**.

## 34. Testing that HTTP keep-alive is actually reused

A unit test calling `introspect(...)` twice and returning principals both times only proves **functionality**, not necessarily reuse:

```text
Test:
    POST /introspect token=A -> HTTP 200 active=true
    POST /introspect token=B -> HTTP 200 active=true

Incorrect conclusion:
    "Two 200 responses prove TCP connection reuse."
```

### What to observe

- AS/test server **accepted TCP connections count** or TLS handshake count.
- RS HTTP client pool `available/leased/pending`.
- Same route/transport context, without `Connection: close` from the server.
- Full response body consumed/closed and singleton pool lifecycle.
- No hidden redirects/proxies altering the path.

**WireMock request journal only proves HTTP requests were sent, not that the same socket/TLS connection was reused**. To prove reuse, use a server/proxy with **connection-level instrumentation** (accepted socket counter, TLS handshake metrics, packet capture in staging) or HTTP client metrics combined with a test transport.

### Single-threaded reuse scenario

```text
Given:
    Pool maxTotal=4, maxPerRoute=2
    Single trusted AS route with keep-alive
    No AS redirects, no caching of token decisions

When:
    Introspect 10 distinct synthetic tokens sequentially

Then:
    10 AS HTTP POSTs (if no cache)
    no unbounded connection creations
    observed accepted TCP connections materially < 10
    leased returns to zero after each operation
    all principal validations still run
```

**Do not assert “exactly one TCP connection” across all OS/test stacks** if the server closes or health policies evict. Record expected bounds and protocol/idle config, or use a deterministic transport fixture if an exact number is desired.

## 35. Testing pool exhaustion with held AS responses

Set a tiny test pool and intentionally delay the fake AS:

```text
Pool maxTotal = 2
Per-route max = 2
Lease timeout = 100ms
AS delay = 500ms
Concurrent protected requests = 10
```

Without a token cache:

1. The first two requests can lease connections.
2. The remaining eight enter the pending queue.
3. Requests failing to obtain a slot within 100ms fail closed with a dependency/capacity error.
4. No protected business side effects occur when authentication does not complete.
5. Once the two responses finish and bodies are consumed, `leased` returns to 0; `pending` clears.

### Fake HTTP AS snippet

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

// Part of a WireMockServer-backed integration fixture.
as.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("""
        {
          "active": true,
          "scope": "orders:read",
          "aud": ["api://orders"]
        }
        """).withFixedDelay(500)));
```

**This code is only a stub fragment**, not a complete test. You need a random-port Spring Boot app, custom pool bean pointing to the fake AS, concurrent HTTP clients, a CountDownLatch/Barrier to synchronize arrival, and assertions on status/pool stats/AS call count/no side effects.

### Why not assume 8 failures by default?

Thread scheduling, response completion, retries, and request arrival can vary the count of pending/failures. Before asserting **exactly 8**, you need **controlled synchronization** and a sufficiently large server delay; otherwise, the test should assert bounds and `leased≤2` along with fail-closed invariants.

### Testing leaks on exceptions

Repeat requests with the AS returning:

- HTTP 200 `active:false`.
- HTTP 200 malformed JSON.
- HTTP 401 due to wrong RS secret.
- HTTP 503.
- Response read timeout and socket reset.

**After operations finish, pool `leased` must not grow unboundedly**. Use a bounded eventual assertion rather than an arbitrary `Thread.sleep`.

## 36. JUnit: checking capacity/lifecycle invariants

Example unit test directly on the pool manager, without starting an AS:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.junit.jupiter.api.Test;

class IntrospectionPoolCapacityTest {

    @Test
    void configuredLimitsAreExposedByPoolStats() {
        var pool = PoolingHttpClientConnectionManagerBuilder.create()
            .setMaxConnTotal(12)
            .setMaxConnPerRoute(4)
            .build();
        try {
            assertEquals(12, pool.getTotalStats().getMax());
            assertEquals(0, pool.getTotalStats().getLeased());
            assertEquals(0, pool.getTotalStats().getPending());
            assertEquals(0, pool.getTotalStats().getAvailable());
            assertEquals(4, pool.getDefaultMaxPerRoute());
        }
        finally {
            pool.close();
        }
    }
}
```

**This test proves configuration/initial pool state**, **not socket reuse, TLS security, or timeouts**. Do not present that simple test as proof that p99 is optimized; HTTP integration/load tests are required.

### Testing startup/shutdown lifecycle

```text
Start Spring ApplicationContext
    -> one CloseableHttpClient singleton
    -> one PoolingHttpClientConnectionManager

Run 50 introspection calls
    -> pool active/idle within configured limits

Close ApplicationContext
    -> HTTP client closed
    -> sockets/eviction workers cleaned up
    -> no "too many open files" after repeated context start/stop
```

Especially when CI runs hundreds of `@SpringBootTest` contexts, leaking HTTP clients/evictors can destabilize the test suite even if every test passes individually.

## 37. Testing idle eviction and stale sockets

Goal: the AS/LB closes a connection while idle, yet the RS still holds the pool entry.

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant POOL as HTTP Connection Pool
    participant AS as Fake AS / LB
    RS->>POOL: Lease C1
    POOL->>AS: POST introspect(A)
    AS-->>POOL: HTTP 200 active=true, keep-alive
    POOL-->>RS: Verified response
    RS->>POOL: Release C1 idle
    Note over AS: Close idle socket at T+20s
    RS->>POOL: Next request at T+30s
    alt C1 detected stale
        POOL->>AS: Open new TCP/TLS C2
        AS-->>POOL: Trusted connected route
    else Stale C1 incorrectly reused
        POOL--xAS: Connection reset / no response
    end
```

### Test cases

| Setting | Expectation |
|---|---|
| RS idle expiry 15s, LB idle 20s. | RS does not reuse C1 after >15s, avoiding common stale reuse. |
| RS idle expiry 60s, LB idle 20s. | May hit stale connection; adapter fails closed and discards. |
| AS sends `Connection: close`. | Connection is not returned as idle reusable. |
| AS rolling restart between requests. | Old connections discarded; new trusted connections per policy. |
| DNS records change with old connections open. | Do not assume DNS TTL closes TCP; verify rotation behavior. |
| TLS certificate changes. | New connection must validate cert per trust policy; do not reuse untrusted cert state arbitrarily. |

**Never use raw production tokens in fault injection**. Staging should use synthetic access tokens/caller credentials and a test AS realm; network captures need redaction/scoping.

## 38. Connection pool fairness across multiple issuers/tenants

A shared pool might look like:

```text
maxTotal=100
maxPerRoute=80

AS A: 80 leased, 30 pending
AS B: 10 leased, 0 pending
AS C: 10 leased, 20 pending
```

Even though AS C is below its per-route limit, **total is full**, so C queues. If AS A is slow or returning 503, it can become a noisy neighbor slowing down C's users.

### Mitigation approaches

- Per-AS rate limit/bulkhead, **fair scheduling** if needed.
- Separate pools with dedicated capacity for business-critical ASs or different mTLS identities.
- Circuit breaker on AS A so A does not hold slots indefinitely during an outage.
- Priority/isolation by permitted workload, never treating a Client-claimed tenant string as authoritative.
- Quotas paired with deadlines, avoiding unbounded pending queues.

### Tradeoffs of separate pools

**Pros:** isolates AS identity, certs, max connections, latency, and failure domains.  
**Cons:** more idle sockets and resources, harder global utilization, configuration overhead.

Never create one pool **per user/token**; the pool count would grow unboundedly and lose reuse benefits. Pool by **trust domain/HTTP client identity**, not per individual Bearer credential.

## 39. Benchmarking pooling impact with a realistic workload

A minimal benchmark should compare:

| Variant | Setup | What to measure |
|---|---|---|
| **A — No persistent reuse** | Client intentionally closes connections per test. | Connect/TLS overhead, FDs/TIME_WAIT, request p95/p99. |
| **B — Pool 10/10** | One AS, total/per-route=10. | Pool pending, AS QPS, p99. |
| **C — Pool 50/50** | Same workload, only pool size changed. | Saturation/latency, AS capacity. |
| **D — Pool 200/200** | Same workload, higher concurrent AS calls. | Does it improve or drive up 429/503? |
| **E — Pool 50/50 + eviction** | Idle timeout < AS LB idle close. | Reuse reliability, stale/reset rate. |
| **F — Multi-AS isolated pools** | Per-AS caps and same traffic mix. | Noisy-neighbor fairness and credential separation. |

### Conditions that must match

1. Same RS pods/CPU/memory/GC limits.
2. Same AS test cluster, token verification logic, and DB state.
3. Same RPS/token distribution/AS active vs inactive ratio.
4. Same HTTPS/mTLS settings; do not disable TLS on the candidate.
5. Same TTL/no-store/revocation freshness policy.
6. Same HTTP client retry and overall timeout.
7. Same Gateway route/network region.
8. Same warm-up/cold-start measurement protocol.

**Do not benchmark pooling while simultaneously enabling a longer positive cache** and attribute the entire p99 improvement to pooling.

## 40. Example k6 API benchmark under steady load

To measure pooling impact on **user-visible request latency**, point the load generator at the **RS API**, not directly at the introspection endpoint. Example k6 for a **staging/test realm**:

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    pooled_as_introspection: {
      executor: 'constant-arrival-rate',
      rate: 250,            // offered HTTP requests per second
      timeUnit: '1s',
      duration: '2m',
      preAllocatedVUs: 80,
      maxVUs: 300,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<200', 'p(99)<500'],
    http_req_failed: ['rate<0.01'],
  },
};

const apiUrl = __ENV.STAGING_ORDERS_URL;
const accessToken = __ENV.SYNTHETIC_ACCESS_TOKEN;

export default function () {
  if (!apiUrl || !accessToken) {
    throw new Error('Missing staging-only test configuration');
  }

  const response = http.get(apiUrl + '/api/orders/42', {
    headers: { Authorization: 'Bearer ' + accessToken },
    tags: { route_class: 'orders-read' },
    timeout: '2s',
  });

  check(response, {
    'authorized GET succeeded': (r) => r.status === 200,
  });
}
```

### Limitations of the script above

- A heavily reused token can cause **auth cache hits**, leaving the introspection pool mostly idle. When benchmarking pooling, **intentionally disable the auth cache in staging** or use a token pool issued by the real/test AS to produce controlled cache misses.
- Never pass real tokens through command-line history/logs; use managed test secrets.
- p95/p99 thresholds are **hypothetical for testing**, not Spring/OAuth SLOs.
- **Constant arrival rate** differs from closed-loop VUs: if the load generator lacks VUs, actual RPS will drop. Track `dropped_iterations` and achieved RPS.
- Never benchmark a production issuer/AS without load-testing authorization.

### Collect results from both sides

```text
k6:
    offered RPS, achieved RPS, http p50/p95/p99, errors

Resource Server:
    oauth.introspection.pool.{leased,available,pending,max}
    pool acquire duration
    HTTP remote introspection p95/p99
    AS attempts and retries
    security outcomes 200/401/403/503

Authorization Server:
    introspection RPS, AS p95/p99, CPU, DB pool, 429/503
    TLS handshakes/accepted connections if available
```

**A low API p99 is not enough** if protected requests failed open or scope/audience validation was turned off. Run negative auth tests in parallel at controlled volume.

## 41. Connection pooling and security test matrix

The matrix covers **lifecycle/reuse**, **capacity/timeout**, **routing/credentials**, **security & resilience**, and **observability/rollout**. For cases requiring HTTP sockets/TLS, run against staging/test AS with transport instrumentation; WireMock response bodies alone do not prove reuse.

### Group A — Lifecycle, keep-alive, and idle state

| ID | Condition | Expectation |
|---|---|---|
| **C01** | Start Spring context with singleton pool bean. | One manager/HttpClient per config, not created per request. |
| **C02** | Ten sequential introspections, AS keep-alive. | Connection-level evidence of reuse; AS requests remain 10 without auth cache. |
| **C03** | AS returns `Connection: close`. | Pool does not reuse closed connection. |
| **C04** | AS keeps idle connection healthy. | Connection reused per idle/TTL policy. |
| **C05** | AS/LB closes idle socket before RS. | Stale discarded or bounded transient failure, fail closed. |
| **C06** | Connection exceeds absolute TTL despite continuous use. | Not reused past TTL; token validity does not depend on transport TTL. |
| **C07** | Connection exceeds idle eviction threshold. | Idle connection closed, no FD leak. |
| **C08** | Validation-after-inactivity enabled. | Detects stale when possible; not assumed to catch every network break. |
| **C09** | HTTP response body not closed in custom code. | Test catches `leased` growth/leak. |
| **C10** | AS HTTP 200 valid body and consumed. | `leased` returns to baseline; `available` may rise. |
| **C11** | AS HTTP 200 malformed JSON. | Client releases connection, no principal. |
| **C12** | AS HTTP 401/503. | Client releases/closes connection cleanly, no credential leak. |
| **C13** | Socket read timeout/connection reset. | Broken connection discarded, not reused blindly. |
| **C14** | Spring application shutdown/restart. | Pool and evictor threads closed, no FD leak. |
| **C15** | Multiple ApplicationContexts in CI. | No accumulation of pooled clients after context close. |

### Group B — Capacity, fairness, and deadlines

| ID | Condition | Expectation |
|---|---|---|
| **C16** | Pool total=10, perRoute=4. | Config/stats reflect limits accurately. |
| **C17** | 12 concurrent AS calls, perRoute=4. | Never exceeds 4 leased for route; pending bounded. |
| **C18** | Lease timeout 100ms, AS holds 500ms. | Pending requests fail closed within budget; no principal created. |
| **C19** | Pool has slots but AS returns continuous 503. | Does not enlarge pool/retry endlessly; circuit/backpressure triggers. |
| **C20** | MaxTotal filled by AS A, AS B needs a slot. | Fairness/noisy-neighbor metrics detect starvation. |
| **C21** | Separate pools for AS A/B. | A outage does not consume B transport capacity. |
| **C22** | Pool size raised 20→100, low AS capacity. | Test detects p99/429/503 may worsen. |
| **C23** | Pool size shrunk too small. | `pending`/lease p99 rises, does not spawn unbounded requests. |
| **C24** | Unbounded pool pending queue. | Test must detect/fix with deadlines/bulkhead. |
| **C25** | Enough slots exist yet AS p99 rises. | Do not mistake AS bottleneck for pool bottleneck. |
| **C26** | Connect timeout at trusted AS. | Connection does not hang forever; fails closed. |
| **C27** | TLS handshake hangs or cert invalid. | Proper timeout/validation; never disable TLS. |
| **C28** | Slow response headers. | Read/response timeout per adapter policy. |
| **C29** | Slow-streamed response body. | Practical overall deadline/cancellation, no infinite hang. |
| **C30** | Pool wait+connect+read exceeds authn budget. | Stop/fail closed, not merely summing per-stage caps. |
| **C31** | Backoff retry after pool timeout. | Attempts/deadline bounded; does not multiply queue. |
| **C32** | AS `Retry-After: 2`, remaining deadline 300ms. | Do not retry before 2s or sleep past 300ms; stop. |

### Group C — Routing, DNS, mTLS, and RS credentials

| ID | Condition | Expectation |
|---|---|---|
| **C33** | AS DNS changes IP after deploy. | Trusted new connections follow DNS/route policy; no dead socket pinned forever. |
| **C34** | AS rolling restart of one replica. | Stale connections discarded, bounded reconnect; no fail-open. |
| **C35** | Same hostname, different URI paths for tenants. | Do not assume per-route limits split tenants by path. |
| **C36** | Introspection URL taken from untrusted `X-Issuer`. | Do not send token to user-supplied host; SSRF test fails. |
| **C37** | AS returns 302 to attacker host. | Redirect not followed; 0 token/Basic leaks. |
| **C38** | Proxy changes route/tunnel. | Route accounting/cert identity matches topology. |
| **C39** | AS TLS cert untrusted. | Fails closed, no trust-all. |
| **C40** | mTLS RS client certificate A used toward AS B. | Strict identity separation; request blocked. |
| **C41** | Rotate RS client mTLS certificate. | Drain/replace affected old pooled TLS sessions. |
| **C42** | Rotate HTTP Basic RS secret. | New requests use new secret atomically; no tenant mix-up. |
| **C43** | AS rejects Basic HTTP 401. | Fails closed; does not claim user access token expired. |
| **C44** | Credentials contain `:`, `+`, or Unicode. | Test OAuth client-secret Basic encoding per AS contract. |
| **C45** | RS shares RestTemplate with external untrusted URL. | Detect/prevent RS Basic credential egress. |
| **C46** | AS A 503, different-issuer AS B returns `active:true`. | No token fishing/cross-issuer fallback. |
| **C47** | Route uses DPoP/mTLS-bound access token. | Sender proof still checked every protected request, not bypassed by pool. |
| **C48** | Gateway client spoofs `X-Client-Cert` header. | Do not treat Internet header as mTLS proof. |

### Group D — Token semantics, cache, and retries

| ID | Condition | Expectation |
|---|---|---|
| **C49** | AS HTTP 200 `active:true`. | Principal granted only after aud/scope/exp/tenant validation. |
| **C50** | AS HTTP 200 `active:false`. | 401 invalid_token; no retry, no principal. |
| **C51** | AS HTTP 200 missing `active`. | Protocol error, fail closed. |
| **C52** | AS HTTP 503/timeout. | Do not cache false or accept stale last-known-good. |
| **C53** | Pool connection reused for token A then B. | Two separate introspection requests; never reuse A's principal for B. |
| **C54** | Positive cache hit. | If caching allowed, AS call may be 0 yet policy/expiry still checked. |
| **C55** | Cached active past `exp`. | Deny; connection pool TTL does not rescue the token. |
| **C56** | AS revokes token while positive cache remains. | Revoke-to-deny within freshness SLA; do not raise TTL due to pool. |
| **C57** | AS `Cache-Control: no-store`. | Do not cache introspection principal against policy. |
| **C58** | Cache key omits issuer/RS identity. | Test catches cross-tenant/resource contamination. |
| **C59** | HTTP client auto retries inadvertently enabled. | Detect duplicate POSTs/attempts beyond budget. |
| **C60** | Repeat POST after response lost. | Only when AS idempotency/repeatability contract permits; bounded. |
| **C61** | AS HTTP 401 on RS credentials. | Do not map to `active:false`/expired. |
| **C62** | AS healthy but client pool completely saturated. | Capacity error, never open authentication bypass. |

### Group E — Observability, benchmark, and rollout

| ID | Condition | Expectation |
|---|---|---|
| **C63** | Cache-warm benchmark uses a single token. | Report benchmark limit, do not misattribute p99 to pooling. |
| **C64** | Cold burst of many new tokens. | Pool pending/AS QPS/retry metrics within budget. |
| **C65** | Closed-loop load generator when API slows. | Compare against constant arrival rate, record offered/achieved load. |
| **C66** | HTTP client measures only remote response time. | Separate metrics exist for pool lease wait/connect/TLS. |
| **C67** | Traces attach raw Bearer/Basic to spans. | Privacy/security test fails, redaction required. |
| **C68** | Metrics attach `sub`/raw token as labels. | Cardinality/security test fails. |
| **C69** | Pool metric gauges registered twice across context reload. | Proper binder lifecycle, no duplicate metrics. |
| **C70** | Canary doubles pool size 2×. | Compare p95/p99, AS 429/503, FDs/GC/revoke SLA, rollback if worse. |
| **C71** | AS L7 load balancer idle timeout changes post-deploy. | Check stale/reset rate, tune eviction empirically. |
| **C72** | HTTP/1.1 client switched to HTTP/2. | Benchmark streams vs connections; authn security contract unchanged. |
| **C73** | AS outage lasts 60s. | Circuit/bulkhead, fail closed, no exhausted threads/FDs. |
| **C74** | Concurrent requests with broken response bodies. | All connections returned/discarded; no permanent leased leak. |
| **C75** | RS horizontal scale 1→10 pods. | Total potential AS connections/QPS capacity-planned. |
| **C76** | A route uses a different mTLS identity on the same manager. | Pool separation/route identity tests fail if mixed. |

**You do not need to run all 76 cases on every PR**. Security-critical smoke should cover **C01–C03, C09–C14, C16–C18, C26–C30, C36–C47, C49–C53, C55–C62, C67–C68, C73–C76**. Load/chaos/network failover tests need rate-limited staging and synthetic credentials.

### Three assertion levels

1. **Functional:** AS HTTP 200/active→401/403/200 accurate; object policy not bypassed.
2. **Transport:** correct AS target, no redirects, request count, pool leased/pending, and accepted sockets.
3. **Operational:** p95/p99, AS QPS, FD count, LB resets, retry amplification, no credentials in logs.

A test with only HTTP 200 that **does not measure pool reuse/egress** does not prove connection pooling is safe or effective.

## 42. Runbook: authentication p99 spikes due to connection pool

An incident often begins like:

```text
Before deployment:
    authn p99: 140ms
    pool pending: mostly zero
    AS 503 rate: near zero

After deployment:
    authn p99: 900ms
    pool leased: reaches max
    pool pending: sustained high
    AS 503 / reset: increasing
```

**These numbers are only examples.** Do not conclude “pool is too small” before inspecting AS latency and retries, because **a slow AS can be the reason the pool stays occupied** rather than a simple pool capacity issue.

### Step 1 — Look at the right timing segment

```mermaid
flowchart TD
    A["Authentication p99 high"] --> B{"Pool acquire p99 high?"}
    B -->|"yes"| C{"Leased near max?"}
    C -->|"yes"| D["Check AS response time, retry ratio, pool leaks"]
    C -->|"no"| E["Check route fairness, manager scheduling, metrics"]
    B -->|"no"| F{"Connect/TLS p99 high?"}
    F -->|"yes"| G["Check churn, keep-alive, DNS, cert, LB"]
    F -->|"no"| H{"AS response p99 high?"}
    H -->|"yes"| I["AS DB/quota/CPU/revoke store"]
    H -->|"no"| J["Principal mapping, authorization DB, request mix"]
```

Prioritize checking **pool acquire**, **connect/TLS**, **AS response**, and **business/authorization** with tracing/histograms, not just server HTTP p99.

### Step 2 — Check new connection creation rate

- Is there a singleton HTTP client or is one created per request?
- Is `available` high while the `connect` counter keeps rising? Wrong route/proxy, or keep-alive closed by AS?
- Is idle eviction set to 1s while request intervals are 2s?
- Is LB idle timeout smaller than the client idle policy?
- Did a DNS/IP change cause old connections to reset?
- Are there mTLS/TLS session resumption/hostname verification errors?

**Never disable TLS** to fix connect latency; certificate validation is a security requirement.

### Step 3 — Check pool saturation and the AS

- Pool `leased/max` and `pending` per AS/route?
- Did RPS/unique token churn/cold-cache misses just rise?
- Did AS p95/p99 and 429/503 rise at the same time?
- Is HTTP client auto-retry multiplying AS calls?
- Is a response body stream leak preventing leased from dropping?
- Is AS A hogging maxTotal and starving AS B?
- Did RS pod scaling push total AS connections past rate/capacity?

### Step 4 — Remediate by root cause

| Root cause | Appropriate action |
|---|---|
| Creating an HTTP client per request. | Use a singleton pooled client with proper Spring bean lifecycle. |
| Pool too small while AS has spare capacity. | Increase per-route/total in a controlled way; measure p99 and AS load. |
| AS already overloaded. | Reduce retries, rate limit/bulkhead, fix AS bottleneck; do not just enlarge the pool. |
| Idle sockets dying after LB timeout. | Tune idle eviction/validate-after-inactivity per LB contract. |
| DNS/IP rotation not reaching the pool. | Bound connection TTL reasonably, drain/rebuild pool on rollouts. |
| mTLS cert rotated while old connections still reused. | Swap TLS context + drain old pool and verify AS accepts new identity. |
| Unbounded pending queue. | Lease timeout + total deadline + bounded queue/bulkhead, fail closed. |
| Wrong-issuer egress. | Block route, investigate token exposure incident, fix trusted issuer registry. |
| AS HTTP 401 from wrong RS secret. | Rotate/fix credential; do not retry same secret or report Client expired. |
| Connection response leak. | Close/consume responses, inspect cancellation paths, add resource tests. |

### Step 5 — Verify after changes

```text
Leased returns to baseline after load
Pending and lease acquisition p99 are controlled
AS 429/503/timeout rate does not increase
TCP connections reused within trust boundary
No unexpected redirects/issuer-host egress
Active/expired/revoked token policy unchanged
Pool/HTTP client evictor closed on shutdown
No raw Bearer token or RS secret in logs
```

**Roll back** if p99 improves yet security regressions appear, such as shared mTLS identities or revoked tokens accepted due to a buggy custom cache/introspector customization.

## 43. Anti-patterns when configuring connection pooling

| Anti-pattern | Consequence | Correct approach |
|---|---|---|
| `new RestTemplate`/`HttpClient` inside every `introspect`. | No reuse, TLS churn, FD/TIME_WAIT. | Lifecycle-managed singleton pooled client. |
| Instantiating `PoolingHttpClientConnectionManager` and assuming Spring uses it. | Bean is not injected into the actual transport. | Verify `RestOperations` → factory → HttpClient chain. |
| Setting perRoute=5 for a 500 RPS AS, checking only HTTP 200. | High pool wait p99, throughput capped. | Little's Law and load tests against AS capacity. |
| Setting maxTotal=10.000 so it is “always enough”. | AS overload, high FD/memory/CPU. | Total/per-route caps + rate limit/bulkhead. |
| Using one global HTTP client for AS and external APIs. | Leaks Basic/mTLS identity; wrong retry semantics. | Dedicated introspection client/pool. |
| Relying on per-route limits to separate tenants sharing host/path. | Shared capacity/credential confused deputy. | Per-tenant credential context/bulkhead; separate pools if needed. |
| Caching token validation via connection lifetime. | `active:false` token “revived” or stale authorities. | Separate transport pool; separate token validation/introspection/cache policy. |
| Using token `exp` to close pooled sockets. | Connection closed even though later tokens use the AS. | Token expiry applies only to credential/cache, not shared sockets. |
| Treating `Connection: keep-alive` as a non-stale guarantee. | LB closes idle sockets, p99 resets. | TTL/idle eviction/stale validation. |
| Not closing HTTP response body. | Leased connections never released, pool exhausted. | Close/consume response on all paths. |
| Not closing HttpClient on shutdown. | Leaks connections/background eviction threads. | Spring bean `destroyMethod="close"`. |
| Retrying all exceptions from the introspector. | Retries `active:false`/audience denial, loads AS. | Typed retryable errors, total deadline. |
| Enabling Apache auto retries and application retries simultaneously. | Hidden duplicate HTTP POSTs. | Single retry owner, test attempts. |
| Setting only response timeout, omitting lease timeout. | Requests wait on the pool forever. | Bounded pool acquisition + overall authn deadline. |
| Treating per-attempt timeout as total timeout. | Retries/backoff/queues blow past SLO. | Overall deadline and cancellation. |
| Enlarging the pool on AS 429/503. | Worsens overload. | Backpressure/circuit/rate limit and AS fixes. |
| Following 302 from introspection to arbitrary URLs. | Token + RS credentials exfiltrated. | Disable redirects, trusted allowlist. |
| Skipping hostname/certificate verification because TLS is slow. | MITM, bearer credential leak. | Reuse connections/sessions, keep TLS security. |
| Sharing an mTLS pool across clients with different certs. | Wrong caller identity on reused TLS connection. | Separate TLS contexts/pools and rotate. |
| Rotating Basic secret while interceptor keeps the old value. | AS 401 after rotation, outage. | Atomic credential refresh or client replacement. |
| Setting infinite connection TTL during AS rolling updates. | Old connections do not drain, resets/stale sockets. | TTL/pool rebuild aligned with LB/DNS contracts. |
| Setting idle eviction too short. | Frequent reconnects and handshakes. | Benchmark keep-alive/idle gaps. |
| Asserting WireMock received 10 calls and concluding reuse. | Does not measure sockets/TLS. | Connection-level instrumentation. |
| Benchmarking with a single cache-warm token. | Hides AS workload/pool pressure. | Token mix, cold bursts, no-cache path. |
| Using only average latency. | p99 pool wait is masked. | Histograms and per-route pending/leased metrics. |
| Putting token/`sub`/RS secret into metric labels. | PII leak and cardinality explosion. | Bounded alias labels, redaction. |
| Skipping audience/scope/owner when the pool saturates. | Fail-open or cross-tenant reads. | Fail closed, shed load per policy. |

### A counter-example

```text
Before:
    pool maxTotal = 80
    AS response p95 = 70ms
    API p99 = 180ms

Change:
    pool maxTotal = 800

After:
    AS response p95 = 600ms
    AS 503 rate increases
    API p99 = 1300ms

Diagnosis:
    Pool increase overwhelmed AS; p99 became worse.
```

**These are hypothetical numbers**, emphasizing that **connection concurrency must match the AS's processing capacity**, not bigger-is-always-better.

## 44. Production checklist for RS→AS connection pooling

Before deploying pooled introspection to production:

1. **Proper scope:** Pool serves only trusted AS introspection; never share transport carrying RS Basic/mTLS credentials with arbitrary outbound HTTP.
2. **Proper Spring wiring:** Real `OpaqueTokenIntrospector` uses the pooled `RestOperations`/HTTP client, not overridden by another filter chain.
3. **Proper issuer/tenant routing:** AS endpoint fixed/trusted; never take URL from Client input or try multiple ASs on `active:false`.
4. **Proper client authentication:** RS Basic/mTLS credentials assigned to the right AS/tenant; never mixed with the Client's Bearer access token.
5. **Proper certificate/TLS:** Validate hostname/cert/CA, no trust-all; rotation/drain strategy in place for mTLS.
6. **Singleton pool and lifecycle:** Managed by Spring, closed on app shutdown, and eviction resources cleaned up.
7. **Max total/per-route:** Sized from workload/p95/p99/AS capacity, tested under load and multi-AS fairness.
8. **Pool acquisition timeout:** Finite, never waiting indefinitely when slots run out.
9. **Connect/response/socket timeouts:** Finite, measuring the transport's exact semantics.
10. **Overall authn deadline:** Covers lease, DNS/connect/TLS, HTTP read, parse, retries/backoff.
11. **Idle eviction and absolute connection TTL:** Matches AS/LB idle/rollout behavior, avoiding stale sockets and handshake churn.
12. **Stale validation:** Enabled per workload/library version, without assuming it catches every half-open socket.
13. **Response lifecycle:** Body consumed/closed, `leased` returns to baseline after success/error/cancel.
14. **Redirect policy:** Do not auto-follow AS redirects to untrusted hosts; test trap-AS egress.
15. **Retry ownership:** No duplicate automatic retries; retry only transient faults when the AS contract permits, within deadline.
16. **Bulkhead/rate limit/circuit:** Bound concurrent load/queues/retries, never fail open when AS is down.
17. **HTTP/1.1 vs HTTP/2:** Identify actual negotiated protocol and max streams; do not apply connection-concurrency formulas mechanically.
18. **Authentication-cache isolation:** If caching exists, bound by `exp`/revocation/no-store and namespace; the pool is not a token cache.
19. **Noisy-neighbor isolation:** Multi-tenant/multi-AS services have appropriate quotas/pools without mixing mTLS identities.
20. **Security invariants:** `active:false` denies; `active:true` still checks aud/scope/exp/tenant/owner/DPoP/mTLS proof.
21. **Pool observability:** `leased, available, pending, max`, per-route/AS wait histograms, and AS HTTP attempts/retries.
22. **Privacy:** Never log raw bearer tokens, RS secrets, full introspection form bodies, or PII.
23. **Load testing:** Covers cache-miss/cold-start/invalid-token mix, delayed/503 AS, and repeatable connection-level instrumentation.
24. **Chaos/failover:** Tests LB idle close, DNS rotation, AS rolling restart, cert rotation, pool exhaustion, and partial responses.
25. **Canary/rollback:** Compare p95/p99, AS capacity/429/503, FD/CPU resources, security tests/revoke SLA before expanding rollout.
26. **Version verification:** Cross-check Spring Security/Apache HC5/Boot Javadocs; avoid 5.6-only setters in older dependencies.

## 45. Review questions and conclusion

### Self-check questions

**1. Why can connection pooling reduce opaque-token introspection latency?**  
Because the RS can reuse established persistent TCP/TLS connections to the AS, avoiding part of the connect/handshake/socket setup cost for subsequent `POST /introspect` calls.

**2. Does reusing a connection mean the access token is still `active`?**  
No. A connection is transport; token validity comes from AS introspection or a valid, permitted verified cache entry.

**3. How do `maxTotal=100` and `maxPerRoute=20` differ?**  
A manager has at most 100 pooled connections total, with each route capped at 20. If multiple AS routes share the manager, the total limit can create contention and pending queues.

**4. Why are both connection request timeout and response timeout needed?**  
Connection request timeout caps waiting to acquire a slot from the pool; response timeout caps waiting for an AS reply per transport semantics. Neither replaces the overall authn deadline.

**5. Can HTTP pool size be derived directly from 1.000 RPS?**  
Not from RPS alone. You must estimate **concurrency = throughput × duration** via Little's Law, plus headroom and AS capacity limits.

**6. How do pooling and introspection response caching differ?**  
Pooling still sends AS requests while reusing connections; caching can skip AS requests when a verified entry is valid, in exchange for managing revocation freshness/`exp`/`no-store`.

**7. Why does idle timeout not replace connection TTL?**  
A continuously used connection may never stay idle long enough yet still live for a very long time. TTL caps connection age regardless of reuse.

**8. Why does an AS Load Balancer closing idle connections cause p99 spikes?**  
The RS may lease a stale socket and hit a reset, forcing a reconnect/retry within the deadline. Tune idle eviction/validation from the AS/LB contract to reduce failure probability.

**9. Does Spring Security automatically configure Apache pool sizes tailored to the AS?**  
Do not assume so. Inspect the actual `RestOperations`/request factory/`HttpClient`, and supply a pooled manager suited to the workload if needed.

**10. Why does the `SpringOpaqueTokenIntrospector(uri, RestOperations)` constructor require attention to Basic auth?**  
Because the supplied `RestOperations` must **authenticate the RS caller itself** to the AS. That constructor does not accept a client secret to add the Basic header automatically.

**11. Why not use a single pooled RestTemplate with a Basic interceptor for all external APIs?**  
It can send the RS secret to untrusted hosts, apply wrong retry/proxy/TLS policies, and create noisy-neighbor contention on the pool.

**12. Can an mTLS connection be shared between two different RS identities?**  
No, if the connection was authenticated with one identity's certificate while the other request requires a different identity. Separate TLS contexts/pools or use proven protocol isolation.

**13. When `pending` rises, should you immediately enlarge the pool?**  
Not yet. Check AS p99/429/503, retry storms, response leaks, and maxTotal fairness. Enlarging the pool when the AS is already overloaded can make things worse.

**14. Is AS `active:false` worth retrying on the same connection?**  
No. That is a terminal token decision, not a network error. The RS should reject the credential and not retry to “find active”.

**15. On AS 503 or pool lease timeout, what should the RS do?**  
Fail closed, optionally using a still-fresh verified positive cache if permitted by AS/policy. Never fabricate a principal or treat a dependency error as definitely an expired token.

**16. Why can't reuse be verified by WireMock request count alone?**  
Request count only measures HTTP calls, not how many TCP/TLS connections were opened. Connection-level metrics/socket instrumentation are needed.

**17. Does HTTP/2 mean one connection serves only one request at a time?**  
No. HTTP/2 has multiplexed streams when supported by client/AS, so max streams, connection limits, and negotiated protocol must be considered. The Apache classic HTTP/1.1 example code does not enable HTTP/2 automatically.

**18. Does lowering DNS TTL invalidate existing old pooled connections immediately?**  
No. Existing established sockets can keep using old addresses; connection TTL/eviction/drain aligned with rollouts is needed.

**19. If the Basic client secret rotates, does an open TCP connection automatically use the new secret?**  
The Basic header is set per request, but the interceptor/provider may hold the old value; the credential source/client must update atomically. With mTLS cert rotation, you must both swap the TLS context and drain connections handshaken with the old cert.

**20. What proves a connection pooling optimization succeeded?**  
Lower connect/TLS churn and pool wait, AS QPS maintained/reduced without overload, improved p95/p99 on a representative workload, no credential leaks, no fail-open, and full compliance with `active/audience/scope/tenant/exp/revocation`.

**Core takeaway:** **Connection pooling optimizes the RS→AS transport path, not token authentication decisions.** Use a **singleton pooled HTTP client** with total/per-route limits, idle/TTL/stale management, bounded lease/connect/response timeouts, and an overall deadline. Measure **leased/available/pending**, AS latency, and user-visible p95/p99; verify real connection reuse, credential and issuer isolation, mTLS rotation, and error handling. **Never enlarge the pool at all costs or skip introspection when the AS is slow**: a safe system must remain **fail-closed and within proper authorization scope** across both happy paths and overload/outages.

### Official references

- [RFC 7662 — OAuth 2.0 Token Introspection (Section 4: security, caching tradeoffs)](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — OAuth 2.0 Authorization Framework (client authentication)](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [Apache HttpComponents Client 5 — Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html)
- [Apache HttpClient 5 — PoolingHttpClientConnectionManagerBuilder Javadoc](https://hc.apache.org/components/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html)
- [Apache HttpClient 5 — ConnectionConfig.Builder Javadoc](https://hc.apache.org/components/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.Builder.html)
- [Apache HttpClient 5 — RequestConfig.Builder Javadoc](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html)
- [Spring Framework — HttpComponentsClientHttpRequestFactory API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/HttpComponentsClientHttpRequestFactory.html)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security 6.5 — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security — Servlet OAuth2 Resource Server Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [OpenTelemetry — Distributed Tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
- [Grafana k6 — Constant Arrival Rate executor](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/)




