# Keep-Alive, Time-to-Live, Idle Connections, and Stale Connection Checking

## 1. The real-world problem: connection reuse is fast yet risky

In the **Apache HttpClient 5** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, an HTTP client must be designed to reuse connections to external services while remaining resilient when networks, proxies, or load balancers change state. Every fresh HTTPS connection incurs TCP and TLS setup overhead. Reusing connections reduces latency and resource consumption, but if the server side closed an idle connection, the very first request after a quiet period can fail with an I/O error.

A payment system calling a provider in bursts may hit this sequence:

1. The client opens TCP/TLS, completes a request, and returns the connection to the pool.
2. During 90 seconds with no traffic, the partner's load balancer closes idle connections after 60 seconds.
3. The client still has an entry in the pool and attempts to reuse it.
4. Without detecting the dead connection, the next send fails with a read/write error or missing response.
5. If a retry involves a side-effecting `POST`, idempotency and unknown remote outcomes must be evaluated; not every socket error is safe to replay.

This lesson explains **HTTP keep-alive, connection time-to-live (TTL), idle timeout, eviction, and validate-after-inactivity** in Apache HttpClient 5, along with how they combine with timeouts, retries, pool lifecycle management, observability, and testing. The primary configuration examples target **Apache HttpClient 5.6.x with classic (blocking) I/O**. Compatibility notes identify where APIs differ in 5.2–5.5; do not apply classic code verbatim to an async client.

## 2. Persistent connections and the Apache HttpClient 5 pool

### 2.1. Not every HTTP request creates a new socket

With HTTP/1.1 persistent connections, when the previous request/response ends cleanly and the protocol permits, the client can reuse the same TCP/TLS connection for the next request. That avoids opening a new socket, running the TLS handshake, and repeating setup work.

**HTTP-layer keep-alive** governs whether a connection may stay open for reuse after a response and for how long. It **differs from TCP `SO_KEEPALIVE`**, an OS-level probing mechanism to detect dead peers under OS-configured timers. Enabling TCP keepalive cannot replace a connection pool's expiration strategy.

Example HTTP/1.1 response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: keep-alive
Keep-Alive: timeout=15

{"ok":true}
~~~

`Keep-Alive: timeout=15` hints that a persistent connection may remain idle for about **15 seconds** before becoming unsuitable for reuse. It is not the maximum processing time of a request. A server or proxy may still close the socket sooner. A `Connection: close` header indicates the sender does not want to keep the connection open after this response; the client must not try to reuse it.

In HTTP/1.1, persistent connections are the norm unless signaled otherwise or disallowed by protocol rules. Do not inject `Connection: keep-alive` on every request trying to “force” the server to keep sockets open.

With HTTP/2, multiple streams are multiplexed over one connection and connection management differs from HTTP/1.1. Connection-specific headers like `Connection` are not used in the HTTP/1.1 manner. The `PoolingHttpClientConnectionManager` examples below serve **classic I/O**; when using HTTP/2/async, consult the corresponding client and manager configuration instead of extrapolating from HTTP/1.1 keep-alive headers.

### 2.2. Connection manager and pool states

`PoolingHttpClientConnectionManager` maintains connections by route (target, proxy, and path elements), enforcing total and per-route limits.

~~~mermaid
flowchart LR
    A["Application requests"] --> B["Request connection lease"]
    B --> C{"Matching connection in pool?"}
    C -- "Yes, usable" --> D["Lease existing connection"]
    C -- "No; quota available" --> E["Open new TCP/TLS"]
    C -- "Quota exhausted" --> F["Pending, wait for slot"]
    D --> G["Send HTTP request and receive response"]
    E --> G
    G --> H{"Response consumed/closed?"}
    H -- "Yes, reusable" --> I["Release: Available/Idle"]
    H -- "No or error" --> J["Keep lease or discard connection"]
    I --> C
    F --> B
~~~

Commonly observed counters:

| Pool metric | Meaning | Example interpretation |
| --- | --- | --- |
| `leased` | Connections currently checked out to active requests | Sustained high value may reflect real concurrency or unreleased responses |
| `available` | Idle connections eligible to be considered for reuse | High count is not inherently an error, though it holds sockets/resources |
| `pending` | Requests waiting to be granted a connection from the pool | Sustained growth suggests pool exhaustion, slow requests, or response leaks |
| `max` | Connection limit for the queried stats scope | Compare against concurrent traffic and target service capacity |

An idle connection is one not leased to an active request, remaining in the pool awaiting reuse. Being idle long **does not automatically mean it is broken**, and a socket that appears open **is not guaranteed to be usable**: the peer or network path may have closed it before the client noticed.

### 2.3. Returning connections to the pool properly

With the classic client, prefer `execute(request, responseHandler)` because HttpClient handles consuming the response entity and releasing the connection once the handler finishes. If using a raw response stream, close the response on every branch, including exceptions.

~~~java
int code = client.execute(
        new HttpGet("https://api.example.com/health"),
        response -> response.getCode());
~~~

This snippet is abbreviated and assumes `client` is already created in the application. The response handler releases resources per library mechanics; this pattern works well when only the status is needed. If response bodies can be large or untrusted, enforce bounded reading strategies at the data layer rather than letting a handler buffer unbounded payloads.

## 3. Five mechanisms that are frequently confused

| Mechanism | Measured from when? | What does it decide? | What it is NOT |
| --- | --- | --- | --- |
| **HTTP keep-alive duration** | After a response when the connection becomes idle | How long the connection may remain pooled for reuse per policy/response | HTTP request processing timeout |
| **Connection TTL** | When the connection was created | Maximum total age a connection remains eligible for reuse | DNS TTL; business deadline |
| **Idle timeout** | Time spent inactive in the pool | Connections idle too long are no longer eligible for reuse | TCP read timeout |
| **Validate after inactivity** | Idle interval since last activity | Before leasing a connection after a long pause, run a quick stale check | Periodic background ping or guarantee the connection will work |
| **Eviction** | Sweep triggered by code or background worker | Proactively closes idle/expired connections in the pool | A command to abort in-flight requests |

For a connection to be reused, it must satisfy **all** applicable criteria simultaneously: HTTP reuse is allowed, relevant time limits have not expired, pool conditions are met, and any required stale check passes. When any check fails, the client opens another connection if capacity permits.

### 3.1. Keep-alive duration: server hints, client caps

`ConnectionKeepAliveStrategy` determines how long an idle connection may be kept based on the HTTP response and context. In HttpClient 5, the default strategy checks `Keep-Alive: timeout=...` hints when present; `RequestConfig.setConnectionKeepAlive(...)` sets the default duration when the response omits such a hint.

Example:

~~~http
HTTP/1.1 200 OK
Keep-Alive: timeout=10
~~~

If the response permits reuse, this hint targets an idle duration of roughly 10 seconds. Still, the server or an intermediate proxy can close the socket after 5 seconds due to other policies. Client strategy **cannot force the server to keep a connection open**.

If the response carries `Connection: close`, a 30-second keep-alive strategy will not make that connection reusable. Whether reuse is permitted and **how long** it may stay idle are two separate decisions.

When an API needs a custom policy, configure `setKeepAliveStrategy(...)`, while respecting server headers and infrastructure behavior and testing against real proxies. Setting a value too long when servers close early increases stale socket errors; setting it too short increases new connects and TLS handshakes.

### 3.2. TTL: preventing a connection from living forever

`ConnectionConfig.setTimeToLive(TimeValue)` bounds a connection's total lifespan from creation. For example, a 5-minute TTL means a connection used across many requests over 5 minutes will not continue to be reused past that cap under manager policy.

TTL is useful when:

- Target infrastructure rotates IPs or load-balanced backends over time.
- Long-lived connections cause clients to stay pinned to an older backend instance.
- Operational policy calls for periodic connection rotation.

**Connection TTL is not DNS record TTL.** Lowering connection TTL increases new connection frequency—which may trigger fresh DNS lookups per client/resolver behavior—without directly altering DNS caching. Nor is TTL a watchdog that kills an active request mid-flight at the exact expiration instant: it primarily restricts reuse at pool management points. Use request/operation timeouts and deadlines to stop slow requests.

### 3.3. Idle timeout: a socket cannot sit unused forever

Starting in **Apache HttpClient 5.6**, `ConnectionConfig.Builder.setIdleTimeout(Timeout)` lets you cap maximum idle duration before a connection becomes ineligible for reuse. For example, `Timeout.ofSeconds(45)` means sockets idle longer than that threshold should not be reused.

TTL and idle timeout serve different goals:

- Connection A was created 4 minutes ago but served a request 1 second ago: **low idle time, high age**.
- Connection B was created 40 seconds ago and has been idle for 35 seconds: **high idle time, low age**.

On TTL alone, A approaches expiration while B looks fresh. On idle timeout alone, B faces removal before A. Combining both bounds behavior along both dimensions.

**Compatibility:** `setIdleTimeout(...)` is documented as of 5.6; if your project uses HttpClient 5.2–5.5, do not copy that call verbatim. Use an appropriate keep-alive limit and evict idle connections via `manager.closeIdle(TimeValue)` or the eviction mechanisms available in your version.

### 3.4. Validate after inactivity: check before lending again

When a pooled connection sits unused for a while, Apache HttpClient can run a lightweight `isStale()` check **before leasing** if idle time exceeds `validateAfterInactivity`.

For a 2-second threshold:

- Released 500 ms ago: normally skips the extra stale check.
- Unused for 15 seconds: runs the stale check prior to leasing.
- Detected as stale: discards the old connection, then finds or opens another.

**This is a threshold that triggers a check upon reuse, not a background job running every 2 seconds.** Nor is the check infallible: the peer or proxy can close the socket immediately **after** the check, or a half-open state might escape rapid detection. The client must still handle I/O errors during send/read.

Setting the threshold too low triggers frequent checks; setting it too high increases errors after quiet intervals. Choose a value based on load balancer idle timeouts, request cadence, check overhead, and observed stale reuse rates.

### 3.5. Eviction: proactively cleaning the pool

A connection whose TTL or keep-alive expired might only be noticed when the manager next evaluates it for a lease. If the application sends no requests for a while, expired sockets can linger in the pool until cleanup. **Eviction** proactively closes idle/expired connections to reclaim resources.

With classic `HttpClients.custom()`:

~~~java
HttpClients.custom()
        .setConnectionManager(manager)
        .evictExpiredConnections()
        .build();
~~~

This builds on an existing `manager`. Depending on ownership, HttpClient starts a background cleanup task for expired connections. **You must close `CloseableHttpClient` on shutdown** to stop the eviction thread. If `setConnectionManagerShared(true)` is configured, builder-level eviction does not apply per documentation; the external connection manager owner must schedule cleanup and close the manager explicitly.

You can also invoke `manager.closeExpired()` or `manager.closeIdle(TimeValue.ofSeconds(60))` from an application-managed scheduler. Avoid excessively tight polling loops if the system holds many connections; measure effectiveness and overhead.

## 4. A timeline walkthrough

Consider an illustrative configuration:

- Server returns `Keep-Alive: timeout=90`.
- Client defaults keep-alive to 30 seconds if the server gives no hint.
- `TTL = 5 minutes` from when the connection opens.
- `idle timeout = 60 seconds` while the connection sits inactive.
- `validateAfterInactivity = 2 seconds`.

For a connection created at second 0 whose first response completes at second 1:

~~~mermaid
timeline
    title Life of a pooled connection
    0s : TCP/TLS established
    1s : First request finishes, released to pool
    3s : Crosses validate threshold if leased again
    25s : Leased again, eligible for stale-check
    26s : Second request finishes, idle timer resets
    86s : Reaches 60s idle if no further requests arrive
    300s : Reaches TTL from connection creation
~~~

At second 25, the connection is still within expiration limits from the first response, yet having been idle over 2 seconds makes it eligible for a stale check before reuse. After the second request, idle duration resets; **TTL still counts from second 0**, never resetting.

When evaluating reuse, the effective deadline can be constrained by the prior response's keep-alive, idle timeout, and TTL combined. Never look at just one of those three values to guarantee a socket will be reused. Early remote closure can also force socket replacement at any time.

## 5. Practical configuration on Apache HttpClient 5.6.x (classic)

The snippet below configures a shared HTTP client for an integration app. Values are **starting points for testing**, to be tuned against actual load and partner policies.

~~~java
import java.io.IOException;

import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

public final class KeepAliveClientExample {
    public static void main(String[] args) throws IOException {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(3))
                .setSocketTimeout(Timeout.ofSeconds(10))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .setIdleTimeout(Timeout.ofSeconds(60)) // 5.6+
                .setValidateAfterInactivity(TimeValue.ofSeconds(2))
                .build();

        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(100)
                        .setMaxConnPerRoute(20)
                        .setDefaultConnectionConfig(connectionConfig)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(10))
                .setConnectionKeepAlive(TimeValue.ofSeconds(30))
                .build();

        // Manager is not marked shared; client owns resources.
        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .build()) {

            for (int i = 0; i < 3; i++) {
                int status = client.execute(
                        new HttpGet("https://api.example.com/health"),
                        response -> response.getCode());

                System.out.println("HTTP status = " + status);
            }

            // Observe leased/available/pending counts via manager.
            System.out.println("Pool = " + manager.getTotalStats());
        }
    }
}
~~~

### 5.1. Reading the configuration with exact semantics

| Configuration line | Meaning |
| --- | --- |
| `setConnectTimeout(3s)` | Bounds new connection establishment; not the whole request timeout |
| `setSocketTimeout(10s)` | Connection-level I/O timeout in applicable scope |
| `setTimeToLive(5m)` | Maximum connection age eligible for reuse |
| `setIdleTimeout(60s)` | Maximum idle duration; API added in HttpClient 5.6 |
| `setValidateAfterInactivity(2s)` | Stale check before leasing a connection idle over 2s |
| `setMaxConnTotal(100)` | Up to 100 connections across the pool |
| `setMaxConnPerRoute(20)` | Up to 20 connections per route |
| `setConnectionRequestTimeout(2s)` | Wait time for acquiring a connection from the pool |
| `setResponseTimeout(10s)` | Response wait timeout per HttpClient semantics; not a deadline across retries |
| `setConnectionKeepAlive(30s)` | Default keep-alive duration when server omits a hint |
| `evictExpiredConnections()` | Proactive background eviction of expired connections |
| `try-with-resources` | Closes client when owner scope ends |

`manager.getTotalStats()` reports pool-level numbers, not granular DNS/TCP/TLS timing breakdowns. For production endpoints, manage the client across the application lifecycle or via dependency injection and close it on shutdown rather than wrapping every API method in `try-with-resources`.

### 5.2. Why use a response handler?

`client.execute(request, responseHandler)` ensures response entity processing finishes and resources are released per the classic HttpClient contract. Even when only reading status, the library consumes/discards the response entity before reusing the connection. When processing bodies, use a handler with bounded reads and schema validation.

Avoid this pattern:

~~~java
// Do not create a response and forget to close it:
var response = client.execute(new HttpGet(url));
// ... exit an error branch without closing/consuming the response
~~~

In modern HttpClient 5 versions, many `execute(...)` overloads returning `CloseableHttpResponse` are marked deprecated; documentation recommends overloads accepting `HttpClientResponseHandler`. If you genuinely must keep a stream open, use the appropriate API and close the response on every path. Response leaks push `leased` up indefinitely even with sound keep-alive/TTL settings.

### 5.3. Connection manager ownership

Two models exist:

- **Client owns manager:** the snippet above does not set `setConnectionManagerShared(true)`. Closing the client closes everything it manages, including the client's eviction worker.
- **Multiple clients share a manager:** use the shared configuration per API and designate one external owner responsible for closing the manager. Builder eviction may not run when the manager is shared; the owner must explicitly schedule cleanup and stop that scheduler cleanly.

Never close a manager while another client still uses it, and never assume closing a single response closes the connection manager.

## 6. Version differences between 5.2–5.5 and 5.6

Projects using Apache HttpClient 5 may pull different minor versions via a Spring Boot BOM or platform dependencies. Never assume major version `5` guarantees every 5.6 method exists.

| Need | HttpClient 5.6.x | When on 5.2–5.5 |
| --- | --- | --- |
| TTL | `ConnectionConfig.Builder.setTimeToLive(...)` | Available on `ConnectionConfig` (5.2+); check exact minor API |
| Validate after inactivity | `ConnectionConfig.Builder.setValidateAfterInactivity(...)` | Available on `ConnectionConfig` (5.2+); check exact minor API |
| Built-in idle timeout on ConnectionConfig | `setIdleTimeout(...)` | **Do not** copy this line: API introduced in 5.6 |
| Manual idle cleanup | `manager.closeIdle(TimeValue)` | Use the idle cleanup API available in your version |
| Manual expired cleanup | `manager.closeExpired()` | Available on supporting classic pools |
| Eviction via HttpClientBuilder | `evictExpiredConnections()` | Verify against your builder API |

Older builder methods such as `PoolingHttpClientConnectionManagerBuilder.setConnectionTimeToLive(...)` or `setValidateAfterInactivity(...)` were deprecated in favor of `setDefaultConnectionConfig(ConnectionConfig)`. Newer code should consolidate lifetime settings inside `ConnectionConfig`.

If your organization uses 5.5, the equivalent **intent** is setting TTL, validate-after-inactivity, and keep-alive appropriately while scheduling idle cleanup from the owner. Verify minor API differences before adopting the snippet above.

## 7. Other timeouts vs. keep-alive and TTL

An HTTP client often enforces several timers concurrently. Confusing them is a frequent cause of seemingly valid configs still hanging.

| Parameter | When does it start? | When exceeded |
| --- | --- | --- |
| `connectionRequestTimeout` | Request queues waiting for a pool lease | Fails due to pool quota even if network/server are healthy |
| `connectTimeout` | Starting a new connection | Connection error; do not infer the server returned an HTTP status |
| `responseTimeout` | Waiting for a response per exchange | Timeout error; does not automatically cap a whole retry loop |
| `socketTimeout` | During configured I/O operations | Read/write timeout; not connection age |
| `connectionKeepAlive` | When connection enters idle state after response | Disallows reuse past keep-alive duration |
| `timeToLive` | From connection creation | Connection ineligible for reuse past allowed lifespan |
| `idleTimeout` | During inactivity interval | Connection idle too long becomes ineligible for reuse |
| `validateAfterInactivity` | When considering leasing an idle connection | Triggers stale check; not directly a request timeout |

Suppose `connectionRequestTimeout = 1s`, `connectTimeout = 3s`, and `responseTimeout = 10s`. With three retries, total elapsed time can far exceed 10 seconds because each timer governs a separate scope. Add an **overall caller deadline**, cap retry counts, and budget backoff wait times.

For uploads or streaming responses, receiving headers does not mean body transfer finished; enforce byte/time limits on body reads. When a side-effecting `POST` times out, the server may already have processed it. Never treat `SocketTimeoutException` or `NoHttpResponseException` as proof the transaction did not occur.

## 8. Cleaning up idle connections properly

### 8.1. Two ways to clean the pool

**Option A — HttpClient-managed eviction:** configure TTL/idle timeout in `ConnectionConfig` and enable `evictExpiredConnections()`. Closing the client properly on shutdown is mandatory to stop the background thread. Convenient when the client owns the manager.

**Option B — Application-managed scheduler:** the owner holds the manager and invokes:

~~~java
manager.closeExpired();
manager.closeIdle(TimeValue.ofSeconds(60));
~~~

This snippet assumes `manager` is an active connection manager. The scheduler runs periodically at an interval chosen by operations and must stop on application shutdown. When one pool is shared across components, only the single owner should clean and close it.

`closeIdle(...)` proactively evicts connections idle longer than the specified threshold, even if they have not hit TTL. `closeExpired()` cleans entries expired per policy. Never use these calls to continually “reset” the entire pool or mask unreleased-response bugs.

### 8.2. Resource impact

Too many idle connections consume file descriptors, sockets, TLS state, management memory, and upstream quotas. Conversely, evicting too aggressively increases TCP/TLS handshakes, latency, and CPU.

A connection currently **leased** to an active request is not idle. Eviction targets idle/expired pool entries and must never replace request execution timeouts.

### 8.3. Choosing initial intervals and thresholds

An illustrative starting policy:

- Pool limits sized to concurrency and upstream quotas.
- Default keep-alive 20–30 seconds if the server gives no hint; honor server hints when provided.
- TTL 5–10 minutes to rotate connections periodically.
- Idle timeout ~30–60 seconds if the partner load balancer closes sockets after 60–120 seconds.
- Validate after inactivity 1–3 seconds when traffic arrives in spaced bursts.
- Periodic eviction matching resource reclamation needs and actual load.

**These are not universal defaults.** If a server uses a 10-second timeout or the client holds connections across tens of thousands of routes, adjust accordingly. Measuring before/after metrics on connection reuse, stale failures, latency, CPU, sockets, and timeout rates beats copying rules of thumb.

## 9. Stale connections: why validation alone is not enough

A stale connection is a socket still tracked by the pool that is no longer usable as the client expects. Common causes:

- Server or load balancer closes an idle TCP connection.
- Proxy reroutes, enforces NAT idle timeouts, or resets sockets.
- Server restarts, deploys, or drops a node.
- Network drop leaves the client unaware of closure.
- TLS termination proxy tears down the channel before the application reuses it.

~~~mermaid
sequenceDiagram
    participant C as HttpClient
    participant P as Connection pool
    participant L as Load balancer / proxy
    C->>L: GET /health over TCP/TLS
    L-->>C: HTTP 200
    C->>P: Release connection
    Note over P,L: Connection sits idle
    L--xP: Proxy closes socket on idle timeout
    C->>P: Lease for new request
    P->>P: isStale() if past validate threshold
    alt Detected unusable
        P-->>C: Discard old socket, open new connection
    else Undetected or closed right after check
        P-->>C: Return supposedly valid connection
        C->>L: Request may hit I/O error
    end
~~~

**Validate after inactivity reduces stale-socket failures, without eliminating race conditions completely.** A socket can look healthy during the check and close an instant later. Even with a healthy socket, requests can fail due to DNS, TLS, server overload, or proxies. Exception handling, observability, and idempotency-aware retry policies remain essential.

Typical errors include `NoHttpResponseException`, `SocketException: Connection reset`, read I/O errors, or other `IOException`s. Never label every such exception “stale” from class name alone; identical exceptions can stem from other causes.

### 9.1. Should the validate threshold be set to 0?

Do not set it arbitrarily. Some API descriptions/versions specify negative values disable validation, whereas 5.6 connection management docs note non-positive values can disable it. To avoid minor-version ambiguity, **pick a clear positive threshold** and test your exact version's behavior. Checking on every single lease adds overhead without guaranteeing zero errors.

### 9.2. TTL does not fix all DNS issues

When reusing an open connection, the client skips DNS resolution for that call. TTL forces the pool to replace aging connections over time, yet **DNS caching** also depends on the JVM, OS, proxies, and resolvers. During DNS failover incidents, inspect live IPs, DNS TTLs, and runtime refresh policies alongside connection TTL.

## 10. Relationship with retries and error handling

A reliable HTTP client should not “fix” stale connections by infinitely retrying every request. Retry decisions depend on failure layer, HTTP method, replayability, and business state:

| Event | Certain conclusion | Recommended action |
| --- | --- | --- |
| Pool full, `connectionRequestTimeout` expires | Failed to lease connection in time | Investigate high `leased`/`pending`; cap concurrency |
| Idle connection detected stale on lease | Current connection should not be reused | Library can open another connection; track frequency |
| Socket reset while sending GET | Exchange failed at transport layer | Limited retry acceptable if GET is safe and budget remains |
| Timeout after sending payment POST | Unknown whether server committed | Use idempotency key/reconciliation; never retry blindly |
| HTTP `429` | HTTP response received; rate-limited | Check `Retry-After`, attempt count, and contract |
| HTTP `503` | Response from server/gateway | Bounded backoff, check side-effect risk |
| HTTP `200` with invalid payload | Network and HTTP succeeded, business contract failed | Report contract error; do not diagnose as stale socket |

For `GET`, retries can make sense if truly read-only and within deadline. For `POST`, lacking a response **does not prove the server did not create the transaction**. When the upstream supports `Idempotency-Key`, reuse the same key across attempts for the same logical operation per contract.

Automatic HttpClient retry policies must also be controlled. Never rely on the library to infer business safety; configure an explicit strategy and test actual request counts/side effects on the server. Because a `RetryStrategy` can handle I/O failures before callers see them, metrics must separate **attempts** from **logical operations**.

## 11. Monitoring the pool to decide when to tune

Useful signals:

~~~java
var stats = manager.getTotalStats();
System.out.println("leased=" + stats.getLeased());
System.out.println("available=" + stats.getAvailable());
System.out.println("pending=" + stats.getPending());
System.out.println("max=" + stats.getMax());
~~~

All fields here reflect pool stats, not machine-wide socket counts or HTTP/2 streams on another client.

| Signal | Possible cause | Verification step |
| --- | --- | --- |
| `pending` rises, `leased` near `max` | Pool under-provisioned or responses held too long | Check concurrency, response close, response timeout, downstream latency |
| Sustained high `available` | Many idle connections | Check real demand, eviction, idle timeout, file descriptors |
| Surge in TCP/TLS handshakes | Short keep-alive/TTL/idle, early proxy close, failed reuse | Compare latency, proxy timeouts, connection close logs |
| First request after idle burst fails | Stale reuse, server/proxy idle close | Review validate threshold, idle timeout, network logs |
| Fewer errors after lowering keep-alive, but latency rises | More fresh connections opened | Quantify trade-off instead of optimizing a single metric |
| Long pool wait while server is fast | Lease stall or undersized pool | Watch pool stats during peak load |
| Timeouts after POST increase | Risk of unknown remote state | Reconcile via idempotency, server logs, retry counts |

For metrics, use stable labels like `dependency`, `route template`, error category, status, and pool name. Never put raw URLs with queries, access tokens, customer IDs, or request IDs into metric labels. Log correlation IDs via controlled tracing to investigate individual incidents.

### 11.1. Distinguishing connection limits from target service saturation

Raising `maxConnPerRoute` may lower pool wait times briefly, while raising concurrent load on the upstream. If a partner permits only low concurrency, limit concurrency, enforce rate limits, or add a circuit breaker rather than expanding the pool indefinitely. Connection pool settings must reflect **both sides' capacity**.

## 12. Testing keep-alive, TTL, idle, and stale behavior with a controlled server

Mocking `200` statuses cannot prove connection reuse. You need a real HTTP test server or test proxy tracking connection IDs, socket accept counts, and close timestamps.

| Test case | Setup | Expectation |
| --- | --- | --- |
| Reuse on back-to-back requests | HTTP/1.1 server keeps connection open; send two GETs | Reuses the same TCP connection when policy allows |
| `Connection: close` | Server sends close header | Next request opens a fresh connection |
| Short Keep-Alive timeout | Server returns `Keep-Alive: timeout=1`, call again after >1 s | Does not reuse connection past allowed duration |
| Short TTL | 2 s TTL, send requests across 3–4 seconds | Connection not reused past lifespan per policy |
| Idle timeout | Leave available socket idle past threshold | Manager drops overly idle connection on reuse/eviction |
| Validate after inactivity | Server closes idle socket unbeknownst to pool | Manager performs stale check before lease past threshold |
| Race after stale validation | Server closes immediately after check | Client still handles `IOException`; no absolute guarantee assumed |
| Manual eviction | Call `closeExpired()` and `closeIdle(...)` | Eligible available sockets evicted without disturbing leased requests |
| Pool quota | More slow requests than `maxConnPerRoute` | `pending` rises; `connectionRequestTimeout` fires as configured |
| Unconsumed response | Hold response stream open | `leased` stays elevated; test cleans up to avoid hanging |
| Background eviction | Enable builder eviction, keep client alive past interval | Expired connections evicted; closing client stops background thread |
| Shared manager | Mark manager shared, omit custom scheduler | Do not expect builder eviction to run automatically |
| POST fault retry | Server accepts request then drops connection before response | No duplicate side effects on retry/reconciliation |
| Proxy idle timeout | Proxy closes connection sooner than client | Stale failures reduced via policy and transport error handling |

### 12.1. Critical observation order

When testing TTL or idle timeout, verify in order:

1. **Was the connection actually released back to the pool?** Unclosed responses skew TTL tests with permanently leased connections.
2. **Does the server allow keep-alive?** If the server closes after every response, pool reuse cannot be demonstrated.
3. **Which policies are active on the manager?** Verify the exact Apache HttpClient version and connection config.
4. **When is the connection actually closed?** Policy expiration differs from immediate physical socket closure; eviction or the next lease attempt may trigger the close.
5. **Observe at the socket or connection-ID level:** seeing HTTP `200` alone proves nothing about connection reuse.

### 12.2. Tests that do not rely purely on Thread.sleep

Tests must observe expiration windows without brittle arbitrary sleeps. Use a server tracking connection counts, latches for ordering, or fake clocks at application-owned policy layers. For short-TTL real-network tests, include sensible margins and test deadlines to reduce flakiness. Never replace I/O verification with pure mocks that draw false conclusions about TCP reuse.

## 13. Operating with Spring RestClient/WebClient

Apache HttpClient 5 can serve as Spring `RestClient`'s transport when wired via `HttpComponentsClientHttpRequestFactory` with a classic Apache HttpClient. In that setup:

- Pool, keep-alive, TTL, and stale-validation policies live in the **Apache HttpClient**/connection manager passed to the request factory.
- Identify which bean owns `CloseableHttpClient` and the manager so shutdown closes them cleanly.
- Never construct a new factory/client/pool per API call.
- Callers must still distinguish Spring-reported HTTP errors from transport `IOException`s; retry policies belong at the appropriate integration layer.

With `WebClient`, never assume it uses an Apache classic connection manager: its default transport is typically Reactor Netty depending on environment and config. If using an Apache async connector, configure `PoolingAsyncClientConnectionManager` and the async client lifecycle; TTL/idle/validation concepts are similar, though APIs and execution differ from classic.

In systems mixing JDK `HttpClient`, Spring `RestClient`/`WebClient`, and Apache HC5, no single knob tunes every transport automatically. Identify **which connection manager is actually executing requests** before changing settings.

## 14. Design exercise: upstream closes idle connections early

A ticketing app calls `https://booking.partner.example` using Apache HttpClient 5.6 classic:

- During peak hours, ~1,000 GETs and 100 POSTs per minute.
- Off-peak, the service may go idle for 2 minutes between bursts.
- An upstream proxy closes sockets idle over 45 seconds.
- Every order-creating POST carries a partner-supported idempotency key.
- Pool currently has `maxConnPerRoute=10`, `responseTimeout=10s`, and no `pending` telemetry yet.

Tasks:

1. Propose initial settings for `connectionKeepAlive`, TTL, idle timeout, and validate-after-inactivity. Explain why changing only `setKeepAliveStrategy(...)` may not solve stale sockets.
2. Collect `leased/available/pending` during peak load, lease wait time, new TCP/TLS connection counts, and `IOException` rate on the first request after quiet intervals.
3. Run a test proxy that drops idle sockets after 45 seconds; compare behavior before and after bounding idle reuse and validation.
4. Simulate a `POST` received upstream whose response is lost. Ensure retries reuse the same idempotency key or query status without booking two tickets.
5. Verify closing `CloseableHttpClient` and eviction workers on service stop. If the manager is shared, specify its owner and scheduler.
6. Report trade-offs across latency, handshake count, pooled sockets, failure rate, and resources.

**Completion criteria:** base policies on upstream measurements/contracts, cut stale failures without connection storms, control pool saturation, and keep side-effecting retries safe.

## 15. Pre-implementation checklist

1. What exact HttpClient version is pinned? `ConnectionConfig.setIdleTimeout(...)` requires 5.6+; do not copy it to 5.2–5.5.
2. Is the client using a classic or async pool; HTTP/1.1 or HTTP/2? Is there a proxy or shared connection manager?
3. Does the server send `Keep-Alive: timeout` or `Connection: close` hints? Does a proxy enforce its own idle policy?
4. Are default keep-alive, TTL, and idle timeout aligned with workload and upstream?
5. Does `validateAfterInactivity` have a positive threshold tested against half-closed sockets?
6. Where does eviction run, on what cadence, and who shuts down the scheduler and manager?
7. Are response entities consumed/closed on every branch, including errors?
8. Are `leased/available/pending/max` and lease wait times monitored?
9. Are connect, response, socket, pool-lease, and business deadlines kept distinct?
10. Do retries after stale sockets or timeouts preserve idempotency and distinguish network errors from HTTP/business errors?
11. Have thresholds been tested with proxies, server idle closures, slow responses, and concurrent load?
12. Do logs/metrics scrub tokens, sensitive queries, and high-cardinality IDs?

## 16. API reference links

- [Apache HttpComponents Client 5.6 — Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): pooling, TTL, idle timeout, validate-after-inactivity, eviction.
- [ConnectionConfig.Builder — Apache HttpClient 5.6 API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.Builder.html): `setTimeToLive`, `setIdleTimeout`, `setValidateAfterInactivity`.
- [RequestConfig.Builder — Apache HttpClient 5.6 API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html): `setConnectionKeepAlive`, `setConnectionRequestTimeout`, and `setResponseTimeout`.
- [HttpClientBuilder — Apache HttpClient 5.6 API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html): `evictExpiredConnections`, ownership, and shared-manager notes.
- [CloseableHttpClient — Apache HttpClient 5.6 API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/CloseableHttpClient.html): overloads taking response handlers for resource management.

## 17. Key takeaways

- **Keep-alive** is how long an HTTP connection may stay open for reuse after a response, subject to server signals and client policy.
- **TTL** caps total connection age from creation, whereas **idle timeout** caps how long a socket may sit unused; neither replaces the other.
- **Validate after inactivity** is a threshold triggering a stale check upon leasing after a pause. It is not a periodic ping and does not eliminate peer-close races entirely.
- **Eviction** proactively cleans the pool. With a shared manager, its owner must handle cleanup and closing rather than relying on client-builder eviction.
- **Proper response release** determines whether connections return to the pool. Even a large pool can run dry if responses are abandoned.
- **Timeouts and retries** must be designed separately: never treat TTL or keep-alive as a request deadline, and never blindly retry a `POST` after an I/O error.
- **Measure before optimizing**: monitor pool stats, connect times, handshakes, stale failure rates, and upstream load rather than guessing parameters.

Well-designed connection reuse lets Apache HttpClient 5 cut TCP/TLS overhead while avoiding overly aged sockets, detecting problematic old connections, and handling abnormal network conditions safely in service-integration systems.
