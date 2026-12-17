# Identifying Pool Exhaustion, Leaked Connections, and Stale Connection Reuse

A Java service handles around 200 requests per second. After a deployment, response latency spikes; thread dumps show many threads waiting to acquire a connection. Logs show `Timeout waiting for connection from pool`, `Connection is not available`, and occasionally `Connection reset` on the very first request after an idle period. One proposed fix appears: "Raise pool size from 20 to 200, enable retries on every request, and restart the app every night."

That treats symptoms rather than causes, risking downstream overload while hiding the real bug. **Pool exhaustion**, **connection leaks**, and **stale pooled connection reuse** are three distinct failure modes. They can overlap, yet verifying and fixing them requires examining failure timing, connection lifecycle, pool metrics, JVM state, and the actual TCP/TLS path.

This lesson belongs to the **Java Applications** chapter in the **NETWORK_TROUBLESHOOTING** module. The module emphasizes identifying symptoms, scoping impact, and inspecting DNS, IP/routing, TCP, TLS, and HTTP using measurement tools, packet captures, and logs rather than guesswork configuration changes. This lesson covers both **HTTP connection pools** (JDK `HttpClient`, Apache `HttpClient`, OkHttp, Reactor Netty) and **JDBC pools** (HikariCP) to highlight shared mechanics and differences. APIs, settings, and metric names vary across library versions; examples depend on specific libraries and should be checked against your running build.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain `active/leased`, `idle/available`, `pending/waiting`, and `max` states, distinguishing a physical connection from a borrowed logical handle.
2. Use metrics, thread dumps, timers, and request traces to distinguish **pool saturation**, **resource leaks**, **long holds**, **slow downstreams**, **thread starvation**, and **stale reuse**.
3. Trace a request's path: **wait for pool -> create/reuse connection -> DNS/TCP/TLS -> write request -> read response -> return connection**.
4. Recognize `ConnectionPoolTimeoutException`, `SQLTransientConnectionException`, `NoHttpResponseException`, `SocketException: Connection reset`, EOF, and TLS errors in proper context.
5. Explain why HTTP/2 multiplexing, stream limits, per-route pools, connection reuse, and keep-alive cause OS TCP socket counts to differ from concurrent request counts.
6. Audit JDBC connections/transactions/`ResultSet`/`Statement` and HTTP response bodies/streams, applying `try-with-resources` properly.
7. Separate `pool acquisition timeout` from `connect timeout`, `TLS handshake timeout`, `read/response timeout`, and `end-to-end deadline`.
8. Align `maxLifetime`, `maxIdleTime`, keep-alive, idle eviction, and validation-on-borrow against load balancer, database, or NAT timeouts.
9. Collect and interpret evidence from `HikariMXBean`/JMX/Micrometer, Apache HttpClient/Netty metrics, JVM thread dumps/JFR, `ss`, `lsof`, `tcpdump`, and server logs.
10. Design controlled labs and incident investigations with load limits, preserved evidence, minimal targeted changes, canary rollouts, and rollback while verifying end-to-end business behavior rather than merely silencing exceptions.

All logs, connection counts, hostnames, IPs, and timestamps below are hypothetical examples. Address ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` and domain `api.example.com` are reserved for documentation. Generate traffic and capture thread dumps/packets only in authorized environments; pool configurations and diagnostics can expose DB credentials, internal hosts, and sensitive metadata.

## 2. Three Primary Failure Modes: Do Not Lump Them into "Slow Network"

### 2.1. Pool Exhaustion (Saturation)

Every eligible connection is currently **leased/active**, or the pool cannot create more within its cap, forcing new requests to wait in `acquire/borrow`. Once their wait exceeds the threshold, they fail **before obtaining a connection to send the request**.

~~~text
Pool max = 20
Leased/active = 20
Idle/available = 0
Pending/waiting borrowers = 80
Acquire p95 = 1,900 ms
Acquire timeout = 2,000 ms
~~~

Initial finding: **the pool is saturated**. You cannot yet conclude the pool is too small without knowing whether those 20 connections are held by legitimate slow queries, leaks, DB locks, slow DNS/TCP, overloaded upstreams, or blocking operations failing to return handles.

### 2.2. Connection Leaks

A request **borrows** a connection and fails to return it promptly due to a missing `close()`, an exception skipping cleanup, an unclosed/unread response body, a stalled transaction, or async/cancellation paths dropping handles. To the pool, the connection stays leased. An OS socket may look alive yet be **unavailable to any other borrower**.

Distinguish:
- **True leak:** execution paths can permanently fail to return the handle even after work finishes.
- **Long hold:** work genuinely has not finished yet, e.g., a 60-second DB query or long-running HTTP stream; do not reflexively call it a leak.
- **Intentional reservation:** the pool/driver holds resources for streaming/transactions by design; ensure matching SLOs/capacity.

A threshold like "connection held 30 seconds" is a **suspected-leak warning**, not proof the handle can never be returned.

### 2.3. Stale Pooled Connection Reuse

A pool keeps an idle TCP/TLS connection for reuse. While idle, the backend, load balancer, firewall, or NAT may close it via FIN/RST or silently expire state. Unaware—or detecting it too late—the pool hands out the broken socket, and the next use hits `EOF`, `Connection reset`, `Broken pipe`, or a read timeout.

~~~text
14:00:00 — Client completes HTTP response; socket returns to idle pool
14:01:00 — LB idle timeout or NAT state expires
14:02:00 — Client borrows old socket from pool
14:02:00 — First request hits EOF/RST or timeout
14:02:01 — Fresh TCP connection succeeds
~~~

Suggestive pattern: **first request fails after idle while retry on a fresh connection passes**, and the pool is not necessarily maxed out. Still, RST/EOF can also result from server crashes, TLS shutdowns, deployments, proxies, or benign close races; confirm with packet/log timestamps before declaring stale reuse.

### 2.4. Quick Recognition Matrix

| Signal | Pool Exhaustion | Leak / Long Hold | Stale Reuse |
| --- | --- | --- | --- |
| Leased/active | Typically hits max | Climbs steadily without returning | Often low/normal |
| Idle | Typically 0 | Drops to 0 over time | Often plenty available |
| Pending acquisitions | Rises | Rises once pool drains | Does not usually spike |
| Acquisition latency | High, timeouts | High after leaks accumulate | Typically not main signal |
| Common error | Wait/borrow timeout | Leak warnings, later wait timeouts | EOF/RST/no response/timeout on reuse |
| Raising pool temporarily | Delays saturation | Merely extends time until exhaustion | Usually fails to stop stale errors |
| After idle period | Not necessarily worse | Leaked handles remain held | Often easy to reproduce |
| Direct new connection | May pass | May pass outside pool | Usually passes if backend healthy |
| Key evidence | Metrics + per-request hold time | Borrow/return traces, close paths | PCAP FIN/RST, NAT idle/lifetime |

These are **patterns**, not mutually exclusive bins. Multiple faults can overlap, such as long-held JDBC connections queueing pool waiters alongside stale HTTP errors through a separate gateway.

## 3. Connection Lifecycle Model: Borrow, Use, and Return

### 3.1. What Resources Do Pools Manage?

Connection pools manage **expensive-to-create connection objects** instead of opening fresh ones on every request.

- **HTTP/1.1:** persistent TCP/TLS connections serve sequential requests depending on keep-alive and response framing.
- **HTTP/2:** one TCP/TLS connection multiplexes multiple HTTP/2 streams; stream concurrency limits do not equal OS socket counts. HTTP/2 `GOAWAY`/stream resets carry distinct semantics.
- **JDBC:** pools hold database connections. The `Connection` given to app code is normally a **proxy/logical handle**; calling `close()` returns it to the pool without necessarily closing the underlying physical socket.
- **Redis/message brokers/gRPC:** differ in pooling/multiplexing/channel lifecycles; never apply a naive "1 request = 1 socket" rule everywhere.

### 3.2. States in a Typical Pool

~~~mermaid
flowchart LR
  REQ["Request arrives"] --> BORROW{"Idle connection available?"}
  BORROW -->|Yes| LEASE["Borrow / lease"]
  BORROW -->|No| CREATE{"Below max and creation allowed?"}
  CREATE -->|Yes| CONN["DNS / TCP / TLS / authentication"]
  CONN --> LEASE
  CREATE -->|No| QUEUE["Pending acquire queue"]
  QUEUE -->|Released before timeout| LEASE
  QUEUE -->|Deadline expired| FAIL["Acquire timeout"]
  LEASE --> WORK["Execute request / query"]
  WORK --> RELEASE{"Response/ResultSet closed cleanly?"}
  RELEASE -->|Yes, connection healthy| IDLE["Return to idle pool"]
  RELEASE -->|Error, expired, close requested| EVICT["Discard / close physical connection"]
  RELEASE -->|No| HOLD["Leased indefinitely / long-held"]
  IDLE --> BORROW
~~~

Implementations differ in creation, validation, eviction, retries, pending queues, and limits; this is a mental model rather than any single library's formal state machine.

### 3.3. Critical Clocks to Separate

~~~text
Request start
  |-- [A] Wait to borrow connection (acquire/pool wait)
  |-- [B] DNS lookup (if opening new connection)
  |-- [C] TCP connect (if opening new connection)
  |-- [D] TLS handshake/auth (if applicable)
  |-- [E] Write request/query
  |-- [F] Wait first response byte / DB execution
  |-- [G] Consume response body / ResultSet
  |-- [H] Return/close logical handle
Request complete
~~~

**Separately measuring [A] and [E–G]** is essential. A coarse metric saying "HTTP took 2s" hides whether 1.9s went to pool wait or 1.9s to the backend. Under HTTP keep-alive, [B–D] are skipped; under JDBC, auth/handshake usually runs only on physical connection creation.

### 3.4. Returning Does Not Mean Physical Close

Example JDBC HikariCP:

~~~text
Application:
  Connection c = dataSource.getConnection()  // borrows logical handle
  ...
  c.close()                                   // returns handle to pool

Pool:
  keeps connection idle for next borrower
  or retires/closes physical connection if expired/broken
~~~

Thus "opening and closing connections 20 times" in app logic **does not** generate 20 immediate TCP FINs on the OS. Never diagnose a JDBC leak solely because sockets stay `ESTABLISHED` after requests finish; that is pooling working as designed.

## 4. Essential Metrics When Suspecting Pool Exhaustion

### 4.1. Leased, Idle, Pending, Max

| Metric | Meaning | Pitfall |
| --- | --- | --- |
| `max connections` | Configured ceiling, global or per-route | Does not represent backend capacity |
| `active / leased / in-use` | Connections/handles currently checked out | Includes legitimate streaming or long transactions |
| `idle / available` | Reusable connections per policy | Idle does not prove healthy; may be mid-validation/eviction |
| `pending / waiting` | Borrowers queued | Sometimes tracks threads vs. async waiters differently |
| `total / allocated` | Physical connections managed | Not always equal to active + idle mid-creation/close |
| `acquire duration` | Wait from lease request until granted | Check whether connect/validation time is included |
| `creation duration` | DNS/TCP/TLS/auth on fresh connections | Spikes from downstream/network, not leaks |
| `usage/hold duration` | How long handles stay borrowed | Long holds stem from slow queries, streaming, or leaks |
| `idle duration / age` | Time unused / physical socket lifetime | Relates to stale reuse/TTL, does not prove health |

In HTTP/2, "active connections" and "pending streams" do not map 1:1. In Apache HttpClient, **max per route** can throttle one origin even while `total leased` stays far below `max total`. In JDBC, one connection does not multiplex dozens of concurrent queries the way HTTP/2 does.

### 4.2. Never Look Only at Averages

Track in the same UTC window:
- P50/P95/P99 acquisition latency and acquire timeout counts.
- `leased`, `idle`, `pending`, `max` for the **exact pool instance and route/host**.
- Request concurrency, ingress QPS, error rate, retries, and timeout budgets.
- Hold duration / query duration / downstream response latency.
- Physical connection create/evict/reuse/validation counts and connect/TLS errors.
- Backend `max_connections`, queues, CPU, GC pauses, DB locks, server keep-alive/lifetime, and LB idle timeouts.

One snapshot showing `leased=20, max=20` during peak traffic does not prove a leak: it may be legitimate concurrency demand. Inspect **behavior over time** and verify whether connections return once traffic drops.

### 4.3. Little's Law: Why 20 Connections Can Be Insufficient

In a stable system, mean concurrency \(L\) approximates arrival rate \(\lambda\) multiplied by average hold time \(W\):

\[
L \approx \lambda W
\]

Suppose throughput is 100 requests/second and each holds a JDBC connection for **0.10 seconds**:

\[
L \approx 100 \times 0{,}10 = 10\ \text{connections}.
\]

If DB slowness stretches hold time to **0.50 seconds** at the same arrival rate:

\[
L \approx 100 \times 0{,}50 = 50.
\]

A pool capped at 20 immediately develops pending queues and timeouts **even with zero leaks**. Under burst traffic and heavy-tailed latency, capacity requires headroom, concurrency bounds, and SLO alignment; Little's Law is not a sole sizing formula, and when arrival rate exceeds steady-state drain rate, queues grow unboundedly outside steady state.

## 5. Timeouts and Deadlines That Must Be Separated

### 5.1. Timeout Matrix

| Timeout Type | Starts / Ends | Example Symptom |
| --- | --- | --- |
| **Pool acquisition / connection request** | Waiting for a lease from the pool | `Timeout waiting for connection from pool`; Hikari wait timeout |
| **DNS resolution** | Hostname lookup | `UnknownHostException`, resolver stalls |
| **TCP connect** | New socket creation, SYN/SYN-ACK | `ConnectException` / `SocketTimeoutException: connect timed out` |
| **TLS handshake** | TLS negotiation/cert/mTLS | `SSLHandshakeException` or handshake timeout |
| **Response / read** | Waiting to read data after sending | `SocketTimeoutException: Read timed out` |
| **Query execution** | Running SQL on the DB | JDBC query timeout/SQL exception; not pool wait |
| **Idle timeout / keep-alive idle** | Unused socket duration | LB/DB/NAT close or pool eviction |
| **Max lifetime / TTL** | Physical connection age since creation | Pool retires aged sockets |
| **End-to-end deadline** | Total allowed business budget | Request deadline exceeded, cancellation |

Config names and coverage vary across HikariCP, Apache HttpClient 5, OkHttp, Reactor Netty, JDK `HttpClient`, DB drivers, and proxies. **Never assume `connectTimeout` caps pool wait**, nor assume `readTimeout` acts as a total business deadline.

### 5.2. Structuring a Timeout Budget

A request with a 2,000 ms SLO/deadline needs explicit allocation:
- Bounded pool wait.
- If opening a new physical connection: DNS + connect + TLS/auth.
- Server execution / response body consumption.
- Retries/backoff (if permitted), serialization, and app overhead.

Illustrative example (**not a universal default**): acquisition <= 200ms, connect <= 300ms, response <= 1,000ms, leaving room for serialization/GC/retries. Never add sequentially when timers overlap; check exact library semantics and total deadline. Avoid setting pool wait to 30s inside a 2s end-to-end request deadline, leaving threads waiting long after callers gave up.

### 5.3. Retries Can Worsen Pool Exhaustion

During saturation, automatically retrying every failed request increases queued demand, drives connection churn, and triggers a **retry storm** against downstreams. Enforce retry budgets, exponential backoff with jitter, concurrency limits, circuit breakers, and idempotency checks. A `POST` that reached the server before a dropped response **must not be unconditionally retried**, as it can duplicate side effects; use idempotency keys or reconciliation.

## 6. HTTP Connection Pools: Per-Route Limits, Keep-Alive, and HTTP/2

### 6.1. HTTP/1.1 Persistence Does Not Make Every Response Reusable

Clients normally reuse TCP connections if server/proxy keep-alive permits, the response body is **fully consumed or closed**, the connection is healthy, and idle/lifetime policies are unmet. Aborting a response body mid-stream may force the client to **close the physical socket** rather than return it to idle; in some clients, neglecting to close bodies holds resources indefinitely.

Inspect:
- `Connection: close` headers in HTTP/1.1 signaling connection closure per hop/protocol.
- Clean response framing (`Content-Length`, chunked, `END_STREAM` in h2) marking body completion.
- Long-lived streaming responses requiring explicit lifecycle/cancellation management.
- Server/LB/proxy keep-alive timeouts shorter than client pool idle timeouts.

### 6.2. Per-Route Quotas

Example HTTP pool config:

~~~text
maxTotal = 100
maxPerRoute = 10

Call traffic:
  api-a.example.com:443   300 concurrent requests
  api-b.example.com:443    10 concurrent requests

Observed:
  leased total = 12
  pending for api-a = 250
  idle for unrelated routes = 30
~~~

In pools enforcing **per-route limits**, `api-a` throttles at 10 connections despite idle capacity globally. Raising `maxTotal` solves nothing while `maxPerRoute` stays 10. Route identity can include scheme/host/port/proxy/TLS context depending on client; read **per-route metrics**, not solely global totals.

### 6.3. HTTP/2 Multiplexing and Stream Limits

HTTP/2 multiplexes many logical streams on one TCP/TLS connection; peer concurrency caps (e.g., `SETTINGS_MAX_CONCURRENT_STREAMS`) can queue requests **even when OS sockets number only a handful**. `GOAWAY`, `RST_STREAM`, and stream flow control affect streams without necessarily closing the connection.

~~~text
HTTP/1.1 conceptual:
  10 concurrent requests -> may need up to ~10 active sockets

HTTP/2 conceptual:
  10 concurrent streams -> may use 1 TCP/TLS connection
  if peer stream limits and client implementation allow
~~~

Never conclude "pool size 1 always suffices" for HTTP/2; throughput, flow control, peer limits, failover, CPU, streaming RPCs, and client policies often require multiple connections/channels.

### 6.4. Proxies and Gateways Alter Pool Targets

A Java app may send HTTP `CONNECT` through a corporate proxy, Service Mesh sidecar, or Envoy egress. The Java pool manages connections to the **proxy** or tunnel while the proxy opens separate connections upstream. On timeouts, determine whether waiting happened in the **client HTTP pool**, proxy upstream pool, backend DB pool, or NAT state. A proxy log like `upstream reset before response started` does not automatically mean the Java connection pool exhausted.

## 7. JDBC Pools: Connections, Transactions, and `ResultSet`

### 7.1. Closing a Logical `Connection` Returns It to the Pool

JDBC `DataSource.getConnection()` returns a pooled logical handle. Calling `Connection.close()` in app code **returns** or invalidates that logical handle; the physical socket stays open for reuse. Let HikariCP manage lifecycle/eviction rather than mixing per-request `DriverManager.getConnection()` calls outside the pool.

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class UserRepository {
    private final DataSource dataSource;

    public UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean userExists(long userId) throws SQLException {
        String sql = "SELECT 1 FROM users WHERE id = ?";
        try (Connection c = dataSource.getConnection();
             PreparedStatement stmt = c.prepareStatement(sql)) {
            stmt.setLong(1, userId);
            stmt.setQueryTimeout(2); // seconds; driver/database semantics vary
            try (ResultSet rs = stmt.executeQuery()) {
                return rs.next();
            }
        }
    }
}
~~~

`try-with-resources` closes `ResultSet`, `PreparedStatement`, and logical `Connection` even on exceptions. `setQueryTimeout` behavior varies by JDBC driver and DB; it never replaces **pool acquisition timeout** or end-to-end deadlines. SQL/schema shown are illustrative; index design and query plans belong to the real DB.

### 7.2. Long Transactions Are Not Automatically Leaks

~~~text
HTTP request starts
  -> borrow JDBC connection
  -> begin transaction
  -> query
  -> call remote HTTP service (holds connection while waiting)
  -> update
  -> commit
  -> return connection
~~~

If the remote service takes 10 seconds, the JDBC connection remains held 10 seconds even for a 20ms query. The clean fix is **narrowing transaction scope** so remote HTTP calls do not hold DB connections unless transactional semantics require it (considering consistency/locks/compensation). Simply inflating max pool size floods the DB with idle-in-transaction sessions.

### 7.3. Leak Detectors Are Signals, Not Verdicts

HikariCP warns when a connection stays checked out past `leakDetectionThreshold`, logging the borrow stack trace to pinpoint where code took the handle. However:
- Valid long transactions still trigger warnings.
- Returning a handle past the threshold may emit a "previously reported leaked ... returned to pool" message (wording varies by version).
- Silence never disproves leaks if the threshold is high, logging is disabled, or another client pool leaks.
- Setting thresholds too low generates noise, overhead, and sensitive stack logs; configure deliberately.

### 7.4. Never Expand JDBC Pools Merely for More HTTP Threads

On one DB instance, total connection pressure equals `replicas x maximumPoolSize` plus other clients and admin jobs. For instance, 20 replicas x 50 connections already puts **1,000 DB sessions** before batch jobs. Always weigh DB `max_connections`, CPU, locking, session memory overhead, traffic shaping, and p95 latency rather than sizing each instance in isolation.

## 8. Resource Ownership: What to Close and When?

### 8.1. Ownership Rules

- Whoever borrows a **JDBC `Connection`** must ensure return in `finally` or `try-with-resources`, unless delegated cleanly to framework transaction management.
- Whoever opens an **HTTP streaming response** must consume/close it per contract; never return infinite streams up the call stack without handing over close responsibility.
- Whoever constructs an app-level **HTTP client/pool** must **reuse** it and close it on shutdown; never instantiate a fresh client per request.
- Code using **futures/reactive streams** must enforce cleanup across success, error, and cancellation—not merely happy paths.
- Long-lived **WebSocket/SSE/gRPC streams** represent intentional **long-lived resource reservations**; size capacity accordingly rather than labeling open streams as leaks.

### 8.2. JDBC Anti-Pattern Example

~~~java
// ILLUSTRATION OF BUG — DO NOT USE IN PRODUCTION
Connection c = dataSource.getConnection();
PreparedStatement st = c.prepareStatement(sql);
ResultSet rs = st.executeQuery();
if (!rs.next()) {
    return null; // Connection/Statement/ResultSet never closed
}
~~~

This creates a **real leak path** when frameworks do not auto-clean up and `finally` is missing. Fix via `try-with-resources` as in Section 7.1. If exceptions can happen mid-acquisition before `try`, structure resource construction safely.

### 8.3. Leaks Are Not Fixed by TCP Keep-Alive

TCP keepalive is kernel socket liveness probing; HTTP keep-alive governs persistent HTTP reuse; pool lifetime/validation governs pool eviction. Enabling TCP keepalive **cannot force Java code holding a JDBC Connection to close it**, and increasing `maxLifetime` never fixes missing `close()` calls.

### 8.4. Framework Transactions Require Understanding Ownership

In Spring or container-managed transactions, the framework checks out, binds, and returns connections across transaction boundaries. Calling `dataSource.getConnection()` manually or spanning async tasks outside `@Transactional` alters ownership. Never bypass proxies to close underlying physical connections managed by frameworks, nor hold transactions inside detached async callbacks. Trace from transaction begin/commit/rollback down to borrow/return with proper instrumentation.

## 9. JDK `HttpClient`: Reusing the Client and Closing Response Streams

### 9.1. Maintain a Long-Lived `HttpClient` Instead of Creating Per Request

Since Java 11, `java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2 pooling and reuse internally. Creating a new `HttpClient` per request spawns separate internal pools/threads, increasing TCP/TLS handshakes, sockets, and DNS/proxy overhead. Share one or a few long-lived clients per app, splitting only when security/proxy/TLS configs differ.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HealthProbe {
    // Java 11+; shared across service lifecycle.
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .version(HttpClient.Version.HTTP_2)
            .build();

    public static int status(String url) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> response = CLIENT.send(
                request, HttpResponse.BodyHandlers.ofString());
        // BodyHandlers.ofString buffers whole body; safe only for small payloads.
        return response.statusCode();
    }
}
~~~

`version(HTTP_2)` sets **preference/negotiation**, not a guarantee the origin/proxy uses HTTP/2: wire protocol still depends on ALPN/h2c/implementation. Lifecycle/close/shutdown APIs vary by JDK version; never assume Java 11–17 `HttpClient` exposes newer `AutoCloseable` APIs.

### 9.2. Streaming Responses Must Be Closed or Consumed

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class StreamingProbe {
    private static final HttpClient CLIENT = HttpClient.newHttpClient();

    public static int downloadAndDiscard(String url) throws Exception {
        HttpRequest req = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(10))
                .GET().build();

        HttpResponse<InputStream> resp =
                CLIENT.send(req, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = resp.body()) {
            body.transferTo(OutputStream.nullOutputStream());
        }
        return resp.statusCode();
    }
}
~~~

`BodyHandlers.ofInputStream()` returns a stream the caller **owns and must manage**. For large responses, streaming, or SSE, enforce byte/time/cancellation bounds and explicit body closing; use the snippet above only against **authorized small test endpoints**. Closing early may terminate the underlying HTTP/1.1 socket rather than reusing it; **proper resource closure** and **physical connection retention** do not always yield the same behavior. Never abandon open streams just to "keep keep-alive."

### 9.3. `CompletableFuture` and Cancellation

Async HTTP requests can fail exceptionally or get canceled. When returning subscribers/response bodies to callers, define **who cancels/closes on every branch**. `CompletableFuture.orTimeout` completing above the transport does not guarantee underlying I/O stops instantaneously; monitor pending work, cancellation propagation, and pool leases. Avoid fire-and-forget futures that leak capacity and tempt raising pool caps.

## 10. HikariCP: Configuration, Metrics, and Detecting Long Holds

### 10.1. Core Parameters

| HikariCP Setting | Purpose | Cannot Fix By Itself |
| --- | --- | --- |
| `maximumPoolSize` | Ceiling on physical connections | DB locks/slow queries, leaks, network timeouts |
| `minimumIdle` | Minimum idle target maintained per config | Cannot guarantee connections remain healthy |
| `connectionTimeout` | Wait budget to borrow from pool | Query/TCP connect/read end-to-end deadlines |
| `validationTimeout` | Timeout for validation checks when run | Race where peer closes right after validation |
| `idleTimeout` | Evicts surplus idle connections | Never reclaims actively leased connections |
| `maxLifetime` | Retires aged physical connections | Does not kill active in-use JDBC transactions |
| `keepaliveTime` | Checks/keeps **idle** connections alive per Hikari lifecycle | Leaked borrowed handles; all NAT blackholes |
| `leakDetectionThreshold` | Logs suspected long checkouts | Does not prove permanent leak; false positives possible |

Many HikariCP parameters use **milliseconds**, yet never rely on memory for defaults/minimums/interactions: check your library version. Specifically, `idleTimeout` only applies when idle connections exceed `minimumIdle`; fixed-size pools behave differently. Sync `maxLifetime`/`keepaliveTime` with backend/infra timeouts and DB session policies.

### 10.2. Illustrative Hikari Config (Not a Production Baseline)

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class DatabasePoolFactory {
    public static HikariDataSource create() {
        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl(System.getenv("JDBC_URL"));
        cfg.setUsername(System.getenv("JDBC_USER"));
        cfg.setPassword(System.getenv("JDBC_PASSWORD"));

        cfg.setMaximumPoolSize(20);
        cfg.setMinimumIdle(5);
        cfg.setConnectionTimeout(2_000);       // borrow wait: 2 seconds
        cfg.setValidationTimeout(1_000);       // validation timeout
        cfg.setIdleTimeout(300_000);           // example 5 minutes
        cfg.setMaxLifetime(1_200_000);         // example 20 minutes
        cfg.setLeakDetectionThreshold(10_000); // warn if held >10s

        return new HikariDataSource(cfg);
    }
}
~~~

Requires HikariCP dependency, matching JDBC driver, real DB, and env vars; **never hardcode secrets or deploy sample values blindly into production**. Values only explain semantics, not recommended sizing. Any `keepalive`/`connectionTestQuery` config must fit driver, DB, LB/proxy timeouts, and Hikari version; never put expensive test queries that overload pools and masquerade as network latency.

### 10.3. Reading `MXBean` from a Live Pool

~~~java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

public final class PoolObservation {
    public static void logSummary(HikariDataSource ds) {
        HikariPoolMXBean pool = ds.getHikariPoolMXBean();
        if (pool == null) {
            return; // datasource not initialized or state unsupported
        }
        System.out.printf(
                "active=%d idle=%d total=%d waiting=%d%n",
                pool.getActiveConnections(),
                pool.getIdleConnections(),
                pool.getTotalConnections(),
                pool.getThreadsAwaitingConnection());
    }
}
~~~

If Spring injects `DataSource` behind a proxy/wrapper, never blindly cast to `HikariDataSource`. Read framework-exposed metrics tagged by bean/pool name. `getThreadsAwaitingConnection()` reflects threads blocked at Hikari right then, not total service backlog.

### 10.4. Hypothetical Output and How to Read It

~~~text
t=00s active=4 idle=11 total=15 waiting=0
t=30s active=20 idle=0 total=20 waiting=15
t=60s active=20 idle=0 total=20 waiting=52
t=90s active=20 idle=0 total=20 waiting=70
t=120s active=20 idle=0 total=20 waiting=70
Incoming traffic subsided yet active stayed 20.
~~~

This points far more strongly to **long-held connections or leaks** than a transient load spike. Pair with thread dumps and hold-duration traces/DB query logs to separate missing `close()` from long DB locks. If active drops back to 2 within 10 seconds after load subsides, that suggests **temporary pool saturation**, not a leak.

### 10.5. Transaction Timeout Differs from Connection Timeout

A borrowed JDBC `Connection` running a transaction can block on row locks or network I/O. Hikari's `connectionTimeout` only governs **borrow/wait**, never aborting active SQL statements. Inspect query timeouts, transaction timeouts, lock-wait timeouts, JDBC driver socket/read timeouts, and DB idle-session killers. Measure connection hold duration from `getConnection()` to `close()`.

## 11. Apache HttpClient 5: Leased/Available/Pending and Per-Route Caps

### 11.1. Usage Pattern

Apache HttpComponents HttpClient 5 provides `PoolingHttpClientConnectionManager` with global and per-route limits. APIs below target HttpClient 5 **classic**; never copy verbatim to HttpClient 4.x or async clients with different APIs.

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.pool.PoolStats;
import org.apache.hc.core5.util.Timeout;

public final class HttpPoolExample {
    public static void runOnce() throws Exception {
        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(80)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        // Real lifecycle: keep client app-scoped, close on shutdown.
        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .build()) {
            HttpGet get = new HttpGet("https://api.example.com/health");
            int code = client.execute(get, response -> {
                EntityUtils.consume(response.getEntity());
                return response.getCode();
            });
            System.out.println("HTTP status=" + code);

            PoolStats stats = manager.getTotalStats();
            System.out.printf(
                    "leased=%d available=%d pending=%d max=%d%n",
                    stats.getLeased(), stats.getAvailable(),
                    stats.getPending(), stats.getMax());
        }
    }
}
~~~

This **API sample depends on exact HttpClient 5.x version**, requiring matching dependencies and authorized endpoints. Overloads/deprecations and timeout methods shift across releases; verify against your build's javadocs. `execute` with a response handler ensures proper consumption/closure; manual streaming requires reading/closing per API contract. `manager.getTotalStats()` captures an instant snapshot—printing **after** response completion typically shows `leased=0`. Measure saturation under active load over time.

### 11.2. "Connection Request Timeout" Differs from "Connect Timeout"

`setConnectionRequestTimeout` caps pool borrow wait. `connect timeout` caps TCP connect when establishing new physical sockets (configured via `ConnectionConfig`/manager/request config depending on version). `responseTimeout` bounds waiting for response data per client semantics, not total RPC deadline. If failures happen inside `pending acquire`, tweaking socket connect timeout misses the problem.

### 11.3. Global Stats Hide Per-Route Saturation

If `leasedTotal=10/80` yet `pendingRoute=60` on `api-a:443` with `leasedRoute=10/10`, the bottleneck is the **per-route cap** or slow upstream endpoint. Call `manager.getStats(route)` per route—including proxy routes—alongside global stats. Never blindly raise `maxTotal`.

### 11.4. Expired/Idle Eviction and Stale Validation

HttpClient 5 supports connection TTLs, idle eviction/validation, and keep-alive strategies varying by version/config. Align these below server/LB idle timeouts. Eviction acts only on **non-leased** connections per implementation rules; it cannot reclaim an unclosed response stream retained by application code.

## 12. OkHttp: Managing `Response` and `Dispatcher` Limits

### 12.1. Shared Client Reuse

~~~java
import okhttp3.ConnectionPool;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import java.util.concurrent.TimeUnit;

public final class OkHttpExample {
    private static final ConnectionPool POOL =
            new ConnectionPool(10, 5, TimeUnit.MINUTES);

    private static final OkHttpClient CLIENT = new OkHttpClient.Builder()
            .connectionPool(POOL)
            .connectTimeout(3, TimeUnit.SECONDS)
            .readTimeout(5, TimeUnit.SECONDS)
            .callTimeout(10, TimeUnit.SECONDS)
            .build();

    public static int status(String url) throws Exception {
        Request req = new Request.Builder().url(url).get().build();
        try (Response response = CLIENT.newCall(req).execute()) {
            // If reading body, use appropriate API/byte limits for the use case.
            return response.code();
        }
    }
}
~~~

`try-with-resources` calls `Response.close()`, ensuring response body/connection cleanup. This sample omits full logging/metrics and needs OkHttp dependencies plus an authorized endpoint. Never instantiate `new OkHttpClient()` per request.

### 12.2. Pool Metrics and Dispatcher Limits Are Distinct

OkHttp's `ConnectionPool.connectionCount()` and `idleConnectionCount()` report pooled physical sockets; they do not expose per-route `leased/pending` counts like Apache HttpClient. Meanwhile `Dispatcher` enforces **async call concurrency limits** and queues (`maxRequests`, `maxRequestsPerHost`); synchronous calls execute on caller threads, so do not assume every acquire flows through the `Dispatcher` queue.

Rising `Dispatcher.queuedCallsCount()` may indicate async concurrency throttling rather than an exhausted physical socket pool. Check `Dispatcher.runningCallsCount()`, call latency, failures, and connection event listeners.

### 12.3. HTTP/2 Connection Sharing

Under HTTP/2, many calls share one TCP connection. Few physical sockets in `ConnectionPool` do not imply pool starvation; inspect stream concurrency/flow control, connection health, body consumption, and async queues. `GOAWAY`/stream resets frequently occur cleanly during rolling deployments; any retries must respect idempotency.

## 13. Reactor Netty and Reactive Pools: Pending Waiters Are Not Blocked Threads

### 13.1. `ConnectionProvider` Uses an Async Pending Queue

Conceptual Reactor Netty HTTP client setup:

~~~java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

public final class NettyPoolExample {
    public static HttpClient build() {
        ConnectionProvider provider = ConnectionProvider.builder("outbound-api")
                .maxConnections(50)
                .pendingAcquireMaxCount(100)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .metrics(true)
                .build();

        // provider must be shared and disposed on app shutdown.
        return HttpClient.create(provider)
                .responseTimeout(Duration.ofSeconds(5));
    }
}
~~~

This illustrates Reactor Netty 1.x style APIs; methods/metrics vary by version, and production apps register providers as managed beans disposed cleanly on shutdown. `pendingAcquireMaxCount` caps waiting borrowers, not TCP sockets. Creating an `HttpClient` per request accidentally spawns unbounded connection providers.

### 13.2. Event-Loop Blocking Skews Pool Diagnosis

In WebFlux/Reactor Netty, running blocking JDBC/HTTP calls on event-loop threads stalls response callbacks, delaying connection returns and spiking pending acquisitions. Here "pool exhaustion" is a secondary **symptom of event-loop starvation**. Thread dumps/logs reveal event loops running blocking JDBC/file I/O or `Thread.sleep` on the wrong scheduler. Fix blocking placement, cancellation propagation, and concurrency bounds before raising max connections.

### 13.3. Common Metrics

Metrics prefixed like `reactor.netty.connection.provider.*` expose `active.connections`, `idle.connections`, `pending.connections`, or pending acquire timers depending on version/config. Never hardcode metric names from memory without checking actual Micrometer/Actuator output; tags (`name`, `id`, `remote.address`, pool provider instance) matter heavily, as reactive clients often create separate pools per host/remote target.

## 14. When an Idle Socket Dies Without the Pool Knowing

### 14.1. Graceful Close vs. Abrupt Reset

**FIN** signals one-way TCP half-close/graceful shutdown; **RST** immediately aborts the connection. Servers/LBs often send FIN on idle timeout; client TCP stacks learn the close, yet a race between idle eviction and checkout can surface EOF on the next request. With RST, exceptions typically report connection reset; **not every RST is stale reuse**.

~~~text
t0    Request #1 finishes; socket returns to idle pool
t+50  Backend/LB hits idle timeout, sends FIN or RST
t+60  Pool checks out stale socket in race / without validation
t+60  Request #2 fails immediately during write/read
t+61  New TCP/TLS connection succeeds
~~~

Captures at client, gateway, and server distinguish "server initiated idle close" from "client sent RST after early body abort." Record 5-tuples and pre/post-reuse timestamps.

### 14.2. Silent Drops in NAT/Firewalls

Stateful NAT/firewalls can **evict mappings silently** on idle without emitting FIN or RST. The guest OS still displays `ESTABLISHED`, fooling the pool; when the app writes new data, packets vanish -> retransmissions and timeout. OS TCP keepalive probes can detect half-open states depending on OS timers, yet **cannot guarantee** detection before business deadlines nor return handles held by application code.

### 14.3. Stale Reuse Differs from TCP `CLOSE_WAIT`

`CLOSE_WAIT` on the client means the peer sent FIN while the local app has not yet closed its socket. Many persistent `CLOSE_WAIT` sockets point to **local code failing to close sockets/streams** after peer closure or lifecycle bugs—distinct from pool exhaustion. Conversely, `TIME_WAIT` is normal TCP tuple protection after active closes, not a leak by itself.

### 14.4. Why "Passing on Retry" Is Not Complete Proof

Retries often open a fresh connection or hit another endpoint, bypassing the dead socket. Yet retries can also succeed due to backend recovery, alternate DNS A records, completed leader elections, or load drops. Check event details: did attempt 1 **reuse an aged socket**, did attempt 2 **open a new socket**, and what do FIN/RST packets, routes, and idle ages show? Never enable blind retries on `POST`/non-idempotent writes without idempotency keys.

## 15. Keep-Alive, Max Age, Idle Timeout, and Validation Policies

### 15.1. Distinct Timeouts Measured from Different Clocks

| Setting | Measured From | Typical Effect |
| --- | --- | --- |
| Client pool `maxIdleTime` | Last return to idle pool | Evicts sockets idle past threshold |
| Client `maxLifeTime`/TTL | Physical connection creation | Caps maximum socket age |
| Server keep-alive idle timeout | Last HTTP request/activity | Closes inactive persistent sockets |
| LB/proxy idle timeout | Zero traffic on flow per policy | Sends FIN/RST or drops state |
| NAT mapping idle TTL | Last packet/flow activity per NAT | Drops mapping, often silently |
| DB idle session timeout | Inactive session time per DB | Server terminates session |
| Pool keepalive/validation | Periodic check or checkout | Catches some broken idle sockets |
| TCP keepalive | OS idle socket probes per config | Detects dead half-open peers; not HTTP keep-alive |

Exact behavior **varies by product and version**. Never assign one guessed timeout (e.g., 60s) across AWS ALB, NGINX, Envoy, DB, NAT, and Java clients indiscriminately; inspect real configs and logs.

### 15.2. Rule of Thumb for Preventing Stale Reuse

If an LB reliably closes idle sockets at 60s, configure client idle eviction/validation **below that threshold** with safety margin, backed by safe retries for races. Because intermediate hops may enforce shorter timeouts, find the **minimum effective idle threshold along the full path**. Too low causes connection churn, DNS/TCP/TLS overhead, and NAT port pressure; too high raises stale reuse failure rates.

### 15.3. Validation-on-Borrow Does Not Eliminate All Races

Pre-checkout validation leaves a **time-of-check/time-of-use** window: peers can close right after validation before the query arrives. Furthermore, simple TCP-open checks pass even when the server app is failing. Combine tight idle/TTL/validation settings, idempotent app retries, and graceful backend draining; never expect `isValid()` to guarantee immortal sockets.

### 15.4. HikariCP Idle Keepalive vs. Active Transactions

Hikari keepalive probes **idle connections**, never interrupting an active transaction holding a connection. When DB/Postgres proxies kill idle sessions, keepalive helps swap sockets cleanly; when app transactions sit idle holding connections open, pools cannot safely replace them mid-transaction. Watch server-side `idle_in_transaction_session_timeout` (or DB equivalent) and narrow transaction scopes; never turn on Hikari keepalive expecting it to cure long active holds.

## 16. Common Java Exceptions: Why Exception Names Alone Mislead

| Example Exception / Log | First Layer to Suspect | Cannot Yet Conclude |
| --- | --- | --- |
| `SQLTransientConnectionException: Connection is not available, request timed out` | JDBC pool borrow timeout | DB unreachable vs. specific code leak |
| `Timeout waiting for connection from pool` / `ConnectionPoolTimeoutException` | HTTP pool borrow queue | Backend TCP SYN timeout |
| `java.net.ConnectException: Connection refused` | TCP RST/active reject, port/listener | Silent packet drop or permanent DNS failure |
| `java.net.SocketTimeoutException: connect timed out` | Fresh TCP connect failed | Which hop (DNS/return path/firewall) dropped |
| `java.net.SocketTimeoutException: Read timed out` | Waiting on response bytes | Pool acquisition timeout |
| `java.net.SocketException: Connection reset` | TCP RST on active socket | Guaranteed stale reuse; could be deploy/proxy/crash |
| `java.net.SocketException: Broken pipe` | Writing to closed/reset socket | Guaranteed server crash vs. LB idle close |
| `EOFException` / unexpected end of stream | Early close / missing bytes | Guaranteed network drop; server/framing bug also possible |
| `NoHttpResponseException` (Apache HttpClient) | Peer sent no valid HTTP response; possible stale reuse | All HTTP servers down |
| `SSLHandshakeException` | TLS negotiation/trust/mTLS/ALPN | Missing TCP route |
| `UnknownHostException` | DNS/name resolution | Pool capacity exhaustion |
| `RejectedExecutionException` | Thread/executor queue rejection | HTTP pool max hit |
| `TimeoutException` / `CancellationException` | Abstraction deadline/cancel | Remote failed to process request |

Exception names, messages, and stack traces vary across JDBC drivers, Apache HC4/HC5, OkHttp, Reactor Netty, and JDKs. **An exception log marks where failure was detected, not necessarily where it originated**: read timeouts can stem from server thread starvation; borrow timeouts can stem from slow SQL.

### 16.1. Pinning Exceptions to Request Phases

~~~text
Request ID = 8f2... (illustrative)
pool.acquire.start  09:10:00.000
pool.acquire.ok     09:10:01.800
tcp.connect         skipped (reused socket)
http.request.sent   09:10:01.810
http.response.start 09:10:01.830
response.closed     09:10:01.835
request.end         09:10:01.840

Total = 1,840 ms
Pool wait = 1,800 ms
Backend HTTP = 25 ms
~~~

Looking only at total `1,840 ms`, someone might blame slow backend networking. In fact nearly all time **was spent waiting before any network I/O occurred**, pointing to pool queueing/hold time rather than raising TCP connect timeouts.

## 17. JVM Thread Dumps: Waiting, Holding, or Blocked?

### 17.1. Controlled Thread Dump Capture

With authorization and compatible JDK tools on the host/container, verify PID and collect **a few UTC-timestamped snapshots**:

~~~bash
# Linux example; run only on authorized JVM processes.
jcmd -l

# Replace PID with real Java process ID.
jcmd PID Thread.print -l

# If jstack is available and permitted:
jstack -l PID
~~~

`jcmd -l`/`jstack` fail in JRE/distroless images, across PID namespaces, without attach privileges, or when attach is disabled. Never assume the service "has no threads" because attach failed. In containers, verify exact namespace/process PID; never attach to a similarly named sibling JVM.

Thread dumps expose stacks, class names, hostnames, SQL/query clues, and request attributes; handle per internal data policy. Several spaced snapshots outperform a single dump. Avoid continuous minute-long dump loops in production without assessing overhead.

### 17.2. Spotting Waiting Borrowers

In HikariCP, Apache HttpClient, Netty, or async stacks, waiters cluster at borrow calls (exact methods vary by version):

~~~text
HTTP request worker thread:
  ... Awaiting connection lease / acquire
  ... Pool.getConnection / leaseConnection

JDBC request worker:
  ... HikariPool.getConnection
  ... DataSource.getConnection

Separate worker thread:
  ... executeQuery / socketRead / remote HTTP call
~~~

Never equate `WAITING` state with a "connection leak": Java threads naturally wait in thread pools, schedulers, queues, and normal backpressure. Always inspect the **stack at the wait point**, pool `leased/idle/pending`, and request IDs.

### 17.3. Finding Resource Holders

Threads stuck inside `PreparedStatement.executeQuery` or `SocketInputStream.read` while holding JDBC connections starve other borrowers. Threads holding monitors or transaction locks likewise extend holds. Use borrow traces and sanitized lease instrumentation (zero secrets) linking **lease ID** to call stacks, transaction IDs, and app request IDs.

Thread dumps **cannot always reveal which specific `Connection` object is leased**, particularly with virtual threads or reactive callbacks. Rely on instrumentation, metrics, and provider diagnostics rather than guessing from thread names.

### 17.4. Virtual Threads and Event Loops

Virtual threads (on supporting JDKs) let active tasks vastly exceed platform threads, yet **never expand physical DB connection limits**. If thousands of virtual threads block on `DataSource.getConnection()`, pool max remains the hard ceiling, and legacy thread dumps may omit virtual stacks depending on JDK/tool. Use version-matched JFR/virtual-thread diagnostics. In event-loop clients, blocking just a handful of platform event-loop threads delays release callbacks and spikes queues despite low thread counts.

## 18. Java Flight Recorder, GC, and CPU: Indirect Causes

### 18.1. Measure Instead of Guessing

JDK Flight Recorder (JFR) captures socket read/write events, allocations, thread scheduling, locks, GC, and runtime metrics per JDK build/settings. Many events require explicit enablement and do not instrument every native/Netty I/O path. Never assume JFR tracks "pool acquire events" for Hikari/HttpClient natively without library/app instrumentation.

Example **only when authorized**:

~~~bash
# Illustrative command; writes a JFR file in the operator's working context.
jcmd PID JFR.start name=network-diagnosis settings=profile duration=60s filename=network-diagnosis.jfr

# Inspect recording state for exact PID.
jcmd PID JFR.check
~~~

JFR introduces some overhead and captures internal metadata. Store recordings within authorized retention/permissions; verify `jcmd PID help JFR.start` on your exact runtime. Avoid heavy profiling mid-outage on overloaded services without impact assessment.

### 18.2. GC Pauses Raise Pending Counts Without Leaks

Long STW GC pauses delay callbacks and resource returns, causing temporary pending queues and latency spikes. This is not a connection leak; line up **GC pause timelines** with leased/pending/throughput metrics. If active counts normalize right after GC clears, address memory/GC pressure or load rather than tweaking Hikari `maxLifetime`.

### 18.3. CPU Throttling and Executor Starvation

Container CPU quotas/throttling slow response body consumption, future completion/cancellation, and worker execution. Borrowed handles stay leased longer, creating secondary pool exhaustion. Capture CPU usage, throttling counters, run queues, executor active/queued metrics, event-loop delays, and app histograms together. Expanding pools gives zero extra CPU and fails to fix blocking loops.

### 18.4. JFR Socket Events Differ from Wire Packets

JFR `SocketRead`/`Write` events record Java/OS wait times or byte counts, yet Netty async ops and kernel buffers behave differently, and JFR logging "wrote 10 KB" never proves the remote host received those bytes. Cross-check PCAPs, TCP retransmissions, and server logs before blaming the network.

## 19. Linux TCP States and File Descriptors: Complementary, Not Replacements

### 19.1. Inspecting Sockets by PID and Endpoint

On an authorized Linux host/container:

~~~bash
# Summary of TCP states.
ss -s

# TCP sockets with owning process/PID if permitted.
ss -tanp

# Filter remote port/host by text; verify exact tuples.
ss -tanp | grep ':443'

# File descriptors and socket ownership (requires lsof installed).
lsof -Pan -p PID -iTCP

# Process resource limits.
cat /proc/PID/limits
~~~

`PID` is a placeholder. Inside containers, `ss` shows only the **current network namespace**, hiding host or sibling Pod traffic. Never use clean host `ss` results to clear an app Pod/sidecar namespace; verify from the exact vantage point.

### 19.2. What Do TCP States Suggest?

| State | General Meaning | Do Not Automatically Conclude |
| --- | --- | --- |
| `ESTABLISHED` | Local stack completed TCP handshake | App successfully borrowed/consumed data |
| `SYN-SENT` | Connecting, waiting for `SYN-ACK` | Pool acquisition is waiting |
| `CLOSE-WAIT` | Peer sent `FIN`; local side has not closed socket | Guaranteed JVM leak without stack/FD timeline |
| `FIN-WAIT-1/2` | Local side initiated close, awaiting completion | All sockets stuck |
| `TIME-WAIT` | Normal TCP tuple reuse protection post-close | A leak by itself; often routine |
| `LAST-ACK` | Local waiting final ACK to `FIN` | Specific pool saturation state |
| `CLOSED` | No active established flow | Logical handle cleanly returned to pool |

`ESTABLISHED` socket counts can be **higher, lower, or uncorrelated** with leased/pending counts due to HTTP/2 multiplexing, multiple origins, proxies, inbound server connections, idle keep-alive sockets, and logical JDBC handles.

### 19.3. "Too Many Open Files" and Ephemeral Ports

Hitting process `ulimit -n` file descriptors or exhausting ephemeral/SNAT ports breaks new TCP socket creation, cascading into pool connect failures and queues. This is **not necessarily a logical connection leak**; track FD counts over time, OS logs, `ss` states, and client retries/churn. Never bump host-wide FD limits or ephemeral ranges merely to mask code endlessly spawning unclosed sockets.

### 19.4. Sampling Same Process and Time

Example snapshot:

~~~text
09:00 JVM PID=1234, pool leased=4/20, idle=12, pending=0
09:05 JVM PID=1234, pool leased=20/20, idle=0, pending=65
09:05 ss: ~24 TCP connections to DB:5432, mostly ESTABLISHED
09:05 jcmd Thread.print: workers waiting in DataSource.getConnection
09:05 DB: 20 sessions from service, 18 blocked waiting on row lock
~~~

Sound reading: the JDBC pool is saturated, and the direct bottleneck is **DB lock contention** keeping handles borrowed—never label 20 `ESTABLISHED` DB sockets a "leak." Confirm via DB query/lock/transaction telemetry.

## 20. Packet Capture: Catching Stale FIN/RST and Silent Blackholes

### 20.1. Capture Exact Source, Destination, and Port

When authorized in labs or approved production:

~~~bash
# Capture only the authorized test flow to the allowed target.
sudo tcpdump -ni any 'host 192.0.2.20 and tcp port 443'

# If writing PCAP, cap size/duration and protect contents.
# Under TLS, payloads are encrypted yet metadata remains sensitive.
~~~

`192.0.2.20` is illustrative—**never run against documentation ranges**. Client-side PCAPs miss RSTs if middleboxes silently drop NAT mappings; align client/server flow logs, NAT timeouts, and idle-reproduction tests.

### 20.2. Comparing Requests With and Without Idle Gaps

~~~text
t=00s: client opens TCP/TLS connection #A, HTTP 200
t=01s: response cleanly closed, connection enters idle pool
t=75s: LB idle policy drops mapping (confirmed in config/logs)
t=90s: client reuses #A, TCP data retransmitted / connection reset
t=91s: client opens connection #B, handshake OK, HTTP 200
~~~

Confirming stale reuse requires proving **socket #A was reused**, matching an actual middlebox timeout, keeping the destination unchanged, and observing failures post-idle. If opening fresh connection #B still fails identically, inspect routing/TLS/backends/DNS instead of stale pooling.

### 20.3. FIN/RST Timelines

~~~text
Pattern graceful idle close:
  Server: FIN -> client
  Client: ACK
  Client should eventually close/recycle socket per pool policy

Pattern abortive close:
  Server/proxy: RST -> client
  Java: read/write fails with reset/EOF (semantics vary)

Pattern silent NAT blackhole:
  No FIN/RST visible at client
  Pool socket still shows ESTABLISHED
  After reuse, client retransmits data; zero reply
~~~

A `FIN` does not always mean the socket is "unreadable immediately": TCP half-close is directional, and HTTP framing/client policy govern reusability. Never treat an idle `FIN` as a security flaw or kernel bug—it is standard lifecycle cleanup.

### 20.4. Wireshark Display Filters

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.lost_segment
tcp.stream == N
ip.addr == 192.0.2.20 && tcp.port == 443
~~~

These are **Wireshark display filters**, not `tcpdump` BPF capture filters. Sequence/ACK progression, retransmission counts, and direction connect Java exceptions to wire events. Under HTTP/2 multiplexing, one TCP stream multiplexes many logical HTTP/2 streams; PCAPs cannot isolate Java request IDs without tracing/log correlation.

## 21. Proper Observability Design: Avoiding High Cardinality and Missing Context

### 21.1. Metric-to-Purpose Table

| Metric | Safe Tags/Labels | Avoid |
| --- | --- | --- |
| Pool active/idle/pending/max | Service, pool name, client/backend group | Raw usernames/passwords, full URLs with tokens |
| Pool acquire duration histogram | Pool name, endpoint group, outcome | Per-request UUIDs as metric labels |
| Connection hold duration | Pool name, operation class | Raw SQL containing PII in metric tags |
| New connect/TLS duration | Remote service group, IP family | Full IP:ephemeral port causing cardinality explosions |
| Timeout/error count | Phase (acquire/connect/read/TLS), error class | Lumping everything into a generic "network" tag |
| Retry attempts | Method safety class, downstream, outcome | Recording only final success while hiding failed attempts |
| Downstream server latency | Route template, status class | Raw paths with user IDs |
| JVM GC/event-loop metrics | JVM instance/pod/region | Unsecured heap dumps |
| LB/NAT idle resets | Gateway/target group/zone | Labeling every TCP RST a leak |

### 21.2. Tracing One Request Across Pools

~~~text
trace_id=trace-123  (illustrative)
HTTP ingress            t=0ms
DB acquire start        t=5ms
DB acquire success      t=640ms      acquire=635ms
DB execute              t=650..670ms
DB connection returned  t=675ms      hold=35ms
Outbound HTTP acquire   t=680ms
HTTP write              t=690ms
HTTP first byte         t=730ms
Response closed         t=740ms
Application end         t=745ms
~~~

Here DB **acquisition wait** consumed ~635/745ms while DB hold was just 35ms. Reporting only "DB query took 20ms" hides why p95 spiked; visualize pool queueing and borrower holds cleanly using consistent clocks without logging secrets.

### 21.3. Monitor Individual Pool Instances Rather Than Blindly Aggregating Replicas

Across 10 replicas each capped at max 20, one Pod might sit at `leased 20/20, pending 80` while 9 sit idle. Cluster averages look healthy while that Pod constantly times out. Dashboards need per-instance/pod breakdowns keyed by pool name, route/origin, and time. Global sizing must respect aggregate downstream limits; never scale every replica just because one instance lost network connectivity.

### 21.4. Conditional Borrow/Return Logging

When hunting leaks, instrument the data-access layer with sampled **borrow time, return time, operation, and sanitized stack traces**. Never log credentials, raw SQL parameters, HTTP Authorization/Cookies, or response bodies. Keep sampling rates sufficient to catch stuck borrows without flooding disks/CPU mid-incident.

## 22. Twelve-Step Isolation Workflow

1. **Pinpoint symptom:** verbatim exception, request/trace ID, failing stage, UTC window, replica/host count, trigger (deploy, idle, load spike), rate and p95.
2. **Identify exact pool:** JDBC, HTTP/1.1 per-route, HTTP/2 streams, Reactor/Netty, Redis, or proxy pool; exact library and version.
3. **Read effective config:** `maxTotal`/`perRoute`/`minIdle`, pending limits, acquisition/response/connect timeouts, idle/lifetime/keepalive, LB/DB idle policies.
4. **Plot metrics over time:** `active/leased`, `idle`, `pending`, `allocated`, acquisition/hold/connect/response histograms, reuses/evictions.
5. **Classify behavior:** Pool maxed out? Borrowers queued? Handles stuck or slow to return? Failures strictly after idle/first request?
6. **Take bounded thread dumps/JFR:** spot waiters, holder stacks, DB locks, event-loop blocking, GC pauses across spaced snapshots.
7. **Audit resource ownership:** JDBC `try-with-resources`, HTTP body consume/close, error/cancellation cleanup, app-scoped client lifecycle.
8. **Measure actual downstream:** DB query/transaction time/locks, HTTP targets/statuses, proxy/LB health, CPU/load/connection caps.
9. **Check OS/network on connect/reset/EOF:** source netns/NIC, socket states, FIN/RST/SYN/retrans, NAT/LB idle policies, DNS/IPv4/IPv6.
10. **Run safe comparative tests:** low vs. high load, post-idle, fresh connection vs. pooled, identical host/port/identity with bounded request rates.
11. **Fix the right layer:** close leaked handles, narrow transactions/locks, adjust per-route/concurrency caps, tune idle eviction/validation, align LB/NAT/DB idle timeouts, add safe retries only where idempotent.
12. **Post-change verify:** leased drops when load drops, pending/acquire p95 recovers, stale errors disappear, downstream throughput/capacity holds, and TLS/HTTP/SQL business workflows pass.

### 22.1. Decision Flowchart

~~~mermaid
flowchart TD
  A["Which stage fails?"] -->|Acquire/borrow| P["Read leased/idle/pending/per-route"]
  A -->|TCP connect/TLS| C["DNS/TCP/TLS + selected endpoint"]
  A -->|Read/first response after idle| S["Inspect stale reuse / server/LB/NAT close"]
  P --> B{"Leased climbs without recovering?"}
  B -->|Yes| L["Trace holders, leaks, or long transactions"]
  B -->|No| O["Burst concurrency + downstream latency"]
  C --> N["Network path, listener, handshake, timeout phase"]
  S --> I["FIN/RST/blackhole proof; idle/lifetime/validation"]
  L --> V["Fix close/transaction scope, verify return"]
  O --> V
  N --> V
  I --> V
  V --> H["Canary + metrics + business validation"]
~~~

If exceptions report `Read timed out` while leased/pending also climb, **slow reads may be causing long holds**, with acquire timeouts as the downstream symptom. One root cause can show up across branches; never solve all branches by raising pool max.

### 22.2. Tests Separating Timing Behavior

~~~text
Probe A: Steady 5 RPS, idle never > 5s
Probe B: 5 RPS, pause idle 90s, send 1 request
Probe C: 50 concurrent requests in approved lab
Probe D: Direct fresh connection to same backend bypassing pool
Probe E: Identical source with response body fully consumed/closed
~~~

Never run simultaneous probes that overload the target; keep source/dest/protocol/URL/identity consistent. If only Probe B fails its first post-idle request while A passes, suspect stale idle reuse. If C fails hitting max leased/pending, suspect saturation. If pool remains maxed even after stopping tests, suspect leaked/unreturned handles or stalled blocking calls.

## 23. Bounded Lab: Inducing Saturation to Practice Reading Metrics

### 23.1. Safety Preconditions

This lab uses Java 17+ with HikariCP + H2 in-memory DB (matching build-compatible versions). **Zero production DB** or external network access is needed. Without those dependencies in your project, treat this strictly as illustrative teaching code rather than auto-run scripts; do not create extra files/projects inside this repo. Parameters solely demonstrate behavior in a test harness.

### 23.2. Long-Hold Experiment with Clean Return

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

import java.sql.Connection;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class PoolPressureLab {
    public static void main(String[] args) throws Exception {
        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl("jdbc:h2:mem:pool_lab;DB_CLOSE_DELAY=-1");
        cfg.setUsername("sa");
        cfg.setMaximumPoolSize(2);
        cfg.setMinimumIdle(0);
        cfg.setConnectionTimeout(500); // milliseconds, pool wait

        try (HikariDataSource ds = new HikariDataSource(cfg)) {
            ExecutorService workers = Executors.newFixedThreadPool(6);
            try {
                List<Future<?>> tasks = new ArrayList<>();
                for (int i = 0; i < 6; i++) {
                    tasks.add(workers.submit(() -> {
                        try (Connection c = ds.getConnection()) {
                            // Simulate a long hold, NOT a missing close.
                            Thread.sleep(1_500);
                        } catch (Exception ex) {
                            System.out.println(ex.getClass().getSimpleName());
                        }
                    }));
                }
                for (Future<?> task : tasks) {
                    task.get();
                }
                HikariPoolMXBean mx = ds.getHikariPoolMXBean();
                System.out.println("active=" + mx.getActiveConnections()
                        + " idle=" + mx.getIdleConnections()
                        + " waiting=" + mx.getThreadsAwaitingConnection());
            } finally {
                workers.shutdown();
                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    workers.shutdownNow();
                }
            }
        }
    }
}
~~~

Exact output varies by scheduling: two tasks borrow connections while others time out waiting >500ms. **Zero leaks exist here**, because `try-with-resources` returns handles after sleeping; this models **long holds triggering pool exhaustion**. Observe metrics **mid-flight**, not solely at the end when active drops back to 0. Never place `Thread.sleep` inside production transactions.

### 23.3. Observing Leak Warnings Safely

In another lab exercise, enable Hikari's `leakDetectionThreshold` and hold a handle past the threshold **before still calling `close()`** so you observe both the warning and return event. Never ship unclosed connections or infinite holds toward production. Focus on **borrow stack + hold duration + return event**, not just the text "leak detected."

### 23.4. Stale Connection Lab Requiring Controlled Middlebox/Proxy

In an isolated lab with an HTTP server and reverse proxy, set **proxy idle timeout shorter than client pool idle policy**, send one GET, wait idle past the threshold, and send another GET. Observe:
- Did the proxy send FIN/RST or silently expire state?
- Did the client detect the closure and open a new socket cleanly?
- Did the post-idle request fail, and at which phase?
- Did the client finish consuming/closing the prior body?

**Labs do not always trigger errors**: healthy client pools catch FINs and evict sockets proactively, making "zero stale failures despite server close" an equally instructive result. Simulating silent NAT blackholes belongs strictly in isolated lab firewalls controlled by the lab owner, never production rules.

### 23.5. Lab Pass Criteria

You pass when you can:
- Record timestamps of pool `active`/`idle`/`pending` and exception classes.
- Separate **long holds** in H2 code from **unreturned logical handles**.
- Show acquisition timeouts happening before DB queries ever start.
- Confirm `active` drops once tasks return connections.
- Explain why bumping `maxPool` masks symptoms without curing leaks or slow SQL.
- In stale tests, document presence/absence of FIN/RST + retries/new connects without concluding beyond evidence.

## 24. Triage Matrix by Signature

| Signature | Collect Next | Priority Cause to Check | Do Not Immediately Do |
| --- | --- | --- | --- |
| `leased=max, idle=0`, `pending` rising | Hold durations, thread/DB locks, QPS | Saturation, long holds, leaks | Raise pool across all replicas |
| `leased` near max even after traffic drops | Borrow/return traces, stacks, open transactions | Leaks/unreturned handles or blocked work | Schedule nightly restarts as fix |
| `pending` rises while global `leased` stays low | Per-route stats, executor queues, HTTP/2 streams | Per-route cap, async queue, stream limits | Only raise `maxTotal` |
| Read timeouts rise, then pool fills | First-byte/downstream p95, DB locks | Slow downstream holding leases | Blame a pool bug |
| First request after 90s idle fails, retry passes | TCP FIN/RST, LB idle policy, reuse logs | Stale reuse/idle expiry/race | Unboundedly retry all POSTs |
| Socket `ESTABLISHED` yet zero replies | PCAP retrans, NAT state/return path | Silent state expiry/blackhole | Turn on validation alone blindly |
| `CLOSE_WAIT` climbs | FD ownership, stream close paths | Local app failing to close after peer FIN | Raise `ulimit` without auditing code |
| `TIME_WAIT` climbs with connection churn | Client lifecycle, new TCP rate, LB/NAT ports | Per-request clients/short idle/pool fragmentation | Label all `TIME_WAIT` a leak |
| `SQLTransientConnectionException` | Hikari MXBean, DB sessions, locks | Borrow wait; locate cause of holds | Raise JDBC query timeout |
| HTTP `NoHttpResponseException` | Idle age, peer FIN/RST, proxy logs | Stale reuse or abrupt close | Blame DNS |
| RST on fresh connection | Listener/remote deploy/LB health/host firewall | Active reject, service policy | Blame stale pool without reuse |
| Leak warning yet handle returned | Operation duration and threshold | Long transaction or false positive | Treat every long tx as permanent leak |
| Reactive pending climbs, event loop at 100% | Thread dumps/blocked tasks, Netty metrics | Event-loop starvation | Raise `maxConnections` blindly |
| JFR GC pauses align with pending spikes | Heap/CPU/GC + pool trends | CPU/GC stalls | Tweak only TCP timeouts |
| HTTP/2 streams queued, few TCP sockets | `SETTINGS`, stream limits/flow control | HTTP/2 multiplex bottleneck | Use OS socket count as leased count |

## 25. Scenario A — Burst Saturation Without Connection Leaks

**Hypothetical Context:** A Java API uses HikariCP max 16 connections per replica. During batch ingestion, DB latency climbs and pool borrows start timing out.

~~~text
Before burst (per replica):
  QPS using DB = 60/s
  connection hold p95 = 120ms
  Hikari active = 8/16, idle = 8, waiting = 0

During burst:
  QPS using DB = 120/s
  connection hold p95 = 600ms
  Hikari active = 16/16, idle = 0, waiting = 60
  acquisition p95 = 1,800ms; connectionTimeout = 2,000ms
  DB CPU > 90%, slow queries rising

After burst:
  active = 4/16, waiting = 0
~~~

**Analysis:** the pool filled during high load, yet **active returned to baseline once load dropped**. This fits concurrency saturation plus slow DB queries, with **no leak evidence**. By Little's Law, 120 req/s x 0.6s average hold demands ~72 concurrent leases (approximating steady-state rates/holds).

**Verify:** request concurrency, per-replica arrival rates, DB query/lock durations, acquire/hold histograms, retry amplification, and total DB connection budget. Separate slow queries **after acquiring a handle** from waits **before acquiring**.

**Targeted fix:** optimize DB/queries, cap concurrency/bulkheads, improve backpressure/retries; raise pool size only within DB session limits when capacity warrants. Never bump 10 replicas to 500 each and crush the database.

**Post-change:** waiting and acquire p95 drop, active recovers post-peak, downstream CPU/errors remain stable, and SQL/business paths succeed.

## 26. Scenario B — JDBC Connection Leak on Early Return Branch

**Hypothetical Context:** Repository code borrows a JDBC connection and returns early when a user is missing, skipping `Connection`, `Statement`, and `ResultSet` cleanup. Every 404 leaks one leased handle.

~~~text
UTC       Hikari active/20   idle   waiting
09:00           3           10       0
09:05           8            5       0
09:10          15            0      10
09:15          20            0      70
09:20          20            0     120

Traffic subsided yet active stayed 20.
Leak-warning borrow stack points to UserRepository.findById.
Code review: Missing close/finally on "not found" return path.
~~~

**Analysis:** monotonic active growth, zero recovery after traffic drops, and an **explicit unclosed code branch** confirm a leak. A lone leak warning is never proof alone, yet borrow/return telemetry, code inspection, and trend alignment establish it.

**Fix:** wrap every handle in `try-with-resources`, covering early returns, exceptions, and cancellation. Test found, not-found, and SQL error branches. Never raise `maximumPoolSize`, which merely delays exhaustion.

**Post-change:** active drains between requests, waiting drops to 0, zero abandoned checkouts occur, and total DB sessions across replicas stay within budget.

## 27. Scenario C — Long Transaction Triggers Leak Warning Yet Returns Handle

**Hypothetical Context:** Hikari `leakDetectionThreshold` is 10s. A transaction checks out a JDBC connection, updates the DB, and calls an external HTTP API that stalls 40 seconds before answering. At 41 seconds, the transaction commits and closes the connection.

~~~text
10:00:00   Borrow JDBC connection; begin transaction
10:00:00   SQL update A: 15ms
10:00:01   Remote HTTP call blocks for 40 seconds
10:00:10   Hikari suspected leak warning
10:00:41   Commit; logical Connection.close(); return to pool
10:00:41   Pool metrics active decreases; waiting resumes
~~~

**Analysis:** this is a **long hold**, not a permanent leak. Still, the warning flags poor resource hygiene: a transaction holds scarce DB connections and locks across slow external I/O, starving other requests even though `close()` runs eventually.

**Verify:** transaction/request traces, remote HTTP latency, DB locks/waits, borrow/return timestamps, and pairing of warnings with return events. Warnings lacking return events require stack traces to distinguish leaks from still-stuck operations.

**Fix:** redesign transaction boundaries so external HTTP calls run outside open DB transactions where business semantics permit (using outbox/saga/compensation for distributed consistency), enforce tight deadlines, and add idempotent retries. Never silence the leak detector to hide logs.

**Post-change:** hold p95 and DB lock times drop, transactional invariants hold, and borrow waits stay low even when upstream APIs slow down.

## 28. Scenario D — Apache HttpClient Hits `maxPerRoute` Despite Free `maxTotal`

**Hypothetical Context:** Outbound HttpClient 5 classic uses `maxTotal=100`, `maxPerRoute=10`. The billing API slows suddenly, leaving callers on that route queued.

~~~text
Total pool stats:
  leased=13, available=25, pending=65, max=100

Route billing-api.example.com:443:
  leased=10, available=0, pending=65, max=10

Response p95 billing API:
  4.5 seconds, formerly 100ms

Pool connection request timeout:
  2 seconds
~~~

**Analysis:** low global `leased` **does not rule out per-route saturation**. Billing's route sits at 10/10 busy with 65 pending waiters. The root driver may be rising upstream latency or unclosed response bodies rather than an overly small per-route cap.

**Verify:** exact `HttpRoute` (scheme/host/port/proxy), per-route `pending`/`leased`, response durations, body/stream closure, backend request IDs, retries, and downstream headroom.

**Fix:** address upstream latency, verify body cleanup and concurrency bounds, and adjust per-route caps only within downstream capacity—never just raise `maxTotal`. **Post-change:** acquire p95, route pending, and HTTP SLOs recover without overloading the billing backend.

## 29. Scenario E — Unclosed OkHttp `Response` on Error Branch

**Hypothetical Context:** A Java service calls a file API via OkHttp. On HTTP 404, code returns early without closing `Response`. As 404 volume rises, unclosed bodies/connections distort pool usage, FD counts, and latency.

**Anti-pattern:**

~~~java
// INTENTIONALLY BUGGY for analysis — DO NOT USE IN PRODUCTION.
Response resp = client.newCall(request).execute();
if (resp.code() == 404) {
    return null; // Response/body never closed
}
return resp.body().string(); // Success branch also skips closing Response
~~~

**Investigation signals:**

~~~text
App logs:
  Increased 404 responses after a feature deploy

Code:
  Response is never closed in the 404 branch

OkHttp:
  Connection counts/idle and Dispatcher metrics change
  More new connections or retained resources
  Some long waits and resource warnings
~~~

**Analysis:** mishandling HTTP response resources differs from JDBC leaks yet breaks the same **borrowed-resource-not-released** rule. Exact socket/pool impact depends on HTTP/1.1 vs. HTTP/2, OkHttp version, and body consumption. Never assert "1 unclosed response = 1 leaked socket" mechanically without instrumentation.

**Fix:**

~~~java
import java.io.IOException;
import okhttp3.Request;
import okhttp3.Response;

// Shared long-lived client, never new OkHttpClient() per request.
try (Response response = client.newCall(request).execute()) {
    if (response.code() == 404) {
        return null;
    }
    if (!response.isSuccessful()) {
        throw new IOException("HTTP " + response.code());
    }
    return response.body() == null
            ? ""
            : response.body().string();
}
~~~

For large payloads, never load everything into RAM via `string()`; stream with byte caps and cleanup. **Post-change:** all success, error, and cancel branches close responses cleanly, connection counts recover after bursts, TCP churn stops rising, and 404 semantics stay intact.

## 30. Scenario F — Upstream LB Closes Idle Socket Before Client Evicts It

**Hypothetical Context:** A Java HTTP pool keeps idle sockets longer than its upstream load balancer. The LB closes idle sockets after a shorter verified threshold (e.g., 60s). Continuous requests succeed, yet the first request after 90s idle intermittently throws EOF/RST.

~~~text
t=00s   HTTP response 200, body fully consumed
t=01s   Connection A enters idle pool
t=61s   LB idle close, sends FIN/RST according to behavior
t=90s   Client checks out A in a race; request fails early
t=91s   Client establishes B; new request succeeds

Pool:
  leased below max
  pending acquisition approximately zero
Exception:
  NoHttpResponseException / unexpected EOF / Connection reset
~~~

**Analysis:** fits **post-idle stale reuse**, though you must prove connection A was reused, match the LB close event, and align timestamps/5-tuples. Healthy Java clients catch FINs and drop dead sockets proactively, so knowing a 60s LB timeout **does not guarantee** 90s calls fail. RSTs can also stem from crashes, deployments, or proxy limits.

**Verify:** compare probes after 5s/30s/90s idle against the exact endpoint, inspect PCAP FIN/RST, connection IDs/ages, LB idle settings, failure phase, DNS selection, and client reuse vs. fresh-connect metrics.

**Fix:** configure client idle eviction/validation and max lifetime strictly below the effective path idle timeout (with safety margin), consume/close bodies, and handle close races via bounded idempotent retries (never infinite `POST` retries). **Post-change:** first-after-idle error rates drop to baseline without spiking TCP/TLS handshakes, CPU, or NAT port churn.

## 31. Scenario G — Silent NAT/Firewall Eviction Leaves OS `ESTABLISHED`

**Hypothetical Context:** Persistent HTTP keep-alive connections cross a stateful NAT/firewall. After 5 minutes idle, the NAT deletes state silently without sending FIN or RST. The JVM sees `ESTABLISHED`; the pool assumes the socket still works.

~~~text
09:00  Client creates TCP connection A, GET /health => 200
09:01  Connection A returned to idle pool
09:06  NAT idle mapping removed silently (hypothesis)
09:08  Client reuses A, sends TCP data
09:08  PCAP: retransmissions, no response, no FIN/RST
09:08  Client read timeout
09:09  New TCP connection B with new mapping, HTTP 200
~~~

**Analysis:** missing FIN/RST + post-idle TCP retransmissions + matching NAT state/timeout logs point toward **silent state expiry**. Seeing `ss ESTABLISHED` proves nothing about end-to-end forwarding. Because rerouting, broken return paths, or server overloads produce similar symptoms, confirm with matched boundary/NAT telemetry.

**Verify:** UTC timestamps, pre-/post-NAT 5-tuples, NAT timeout logs, dual-ended captures, fresh-connection behavior, destination IP:port, pool idle age, and network policy. Never tweak host-wide TCP keepalive before confirming the path.

**Fix:** tighten idle eviction/validation, apply app heartbeats or TCP keepalive where cost/lifetime fit, or adjust NAT policy under approval. Keep bounded idempotent retries; protect non-idempotent mutations against duplicate execution. **Post-change:** probes exceeding the old idle threshold pass, NAT state and latency stay stable, and heartbeats do not flood traffic.

## 32. Scenario H — Reactor Netty Pending Queue Grows Due to Blocked Event Loop

**Hypothetical Context:** A WebFlux service configures Reactor Netty `ConnectionProvider` max 50. A new change invokes synchronous JDBC directly on reactive event-loop threads, stalling callbacks and response consumption. Pending acquisitions climb, tempting the team to raise max to 500.

~~~text
Netty pool:
  active near max=50
  pending acquisition rising
  pending timeouts increasing

Thread dump/JFR:
  event-loop threads blocked in JDBC or Thread.sleep

Backend:
  TCP connect RTT mostly normal for completed requests
  API processing p95 normal for received requests

After fixing event-loop blocking:
  pending falls, completion latency improves
~~~

**Analysis:** stalled event loops delay HTTP consumption, cancellation, and handle returns; pool queueing is the **effect**. Still rule out slow backends or HTTP/2 stream flow control. Raising physical socket counts never cures blocked event-loop threads.

**Verify:** JFR/Netty event-loop blocking detectors, Reactor provider `pending`/`active` metrics, response consumption traces, CPU throttling, backend-received vs. client-initiated request counts, and timeout phases.

**Fix:** offload blocking I/O to bounded worker schedulers or adopt nonblocking clients/drivers, bound concurrency, propagate cancellations/timeouts, close bodies, and avoid unbounded pending queues. **Post-change:** event-loop lag, pool pending, p95 latency, backend load, and error rates meet SLOs under equivalent traffic.

## 33. Thirty Self-Test Exercises with Answers

### Exercise 1 — Leased Handles vs. TCP Sockets

HikariCP shows `active=0, idle=10, total=10`. The OS lists 10 `ESTABLISHED` DB sockets. Is this a leak?

**Answer:** No. Connections sit idle in the pool awaiting reuse; closing a logical JDBC `Connection` returns it to the pool without immediately closing the physical TCP socket. Suspect leaks only when `leased` rises irreversibly or close paths are missing.

### Exercise 2 — Max Reached and Pending Rising

Pool max is 20, `leased=20, idle=0, pending=80`. Can you conclude the pool is definitely too small?

**Answer:** No. You observe **pool saturation**, which can stem from valid peak demand, slow queries, long transactions, leaks, thread starvation, or downstream limits. Measure hold times and throughput/DB latency before sizing.

### Exercise 3 — Long Hold vs. Permanent Leak

A JDBC connection stays borrowed 45 seconds waiting on a slow upstream call, then closes cleanly. Hikari logged a leak warning at 10s. Is it a permanent leak?

**Answer:** No. That is a long hold; the warning flags prolonged checkout, yet the handle returned. Narrow the transaction scope and check upstream latency/timeouts.

### Exercise 4 — Concurrency Formula

A steady service handles 80 operations/sec, holding one connection for 0.25 seconds on average. Estimate average concurrency demand.

**Answer:** \(L \approx \lambda W = 80 \times 0{,}25 = 20\) active connections. This reflects steady-state mean only, excluding tail latency, bursts, headroom, and downstream limits.

### Exercise 5 — Pool Wait vs. TCP Connect

A client gets `Timeout waiting for connection from pool` after 2s. Can you blame a firewall dropping TCP SYN for 2 seconds?

**Answer:** No. The request likely failed before borrowing a socket to send SYN. Inspect acquire/leased/pending metrics; if fresh physical sockets are concurrently failing, isolate connect duration separately.

### Exercise 6 — Hikari `connectionTimeout`

Does Hikari's `connectionTimeout=2000ms` abort an already-running SQL query after 2 seconds?

**Answer:** No. It limits waiting to borrow a handle from the pool. Driver/DB query timeouts, transaction timeouts, and business deadlines operate at separate layers.

### Exercise 7 — Per-Route Cap in Apache HttpClient

`maxTotal=100, maxPerRoute=10`; `leasedTotal=10` and `pending=100` for one API host. Why won't bumping `maxTotal` to 200 help?

**Answer:** That route stays capped at 10. Check per-route stats, hold times, upstream latency, and response closing; raise per-route caps only if backend capacity and concurrency policies allow.

### Exercise 8 — HTTP/2 One Socket, Many Requests

The OS shows 1 TCP/TLS connection while the app runs 30 concurrent HTTP/2 requests. Is socket counting broken?

**Answer:** No. HTTP/2 multiplexes logical streams over one TCP connection; peer stream concurrency/flow control and client queues operate above physical socket counts.

### Exercise 9 — HTTP/2 `GOAWAY`

Right after a rolling deploy, client logs show `GOAWAY` and some requests retry. Should you immediately call it a pool leak?

**Answer:** No. `GOAWAY` commonly signals graceful HTTP/2 draining; inspect stream IDs, retries, exceptions, connection age, and idempotency. Pool leaks require evidence of unreturned handles.

### Exercise 10 — JDBC Early Return

Code writes `Connection c = ds.getConnection(); if (notFound) return null;` without `finally`. How do you fix it?

**Answer:** Wrap `Connection`, `Statement`, and `ResultSet` in `try-with-resources`. Verify success, not-found, and SQL error execution paths.

### Exercise 11 — Java `HttpClient` `ofInputStream`

JDK `HttpClient` uses `BodyHandlers.ofInputStream()`. Why must callers manage the `InputStream`?

**Answer:** The stream ties directly to response/connection lifecycle. Consume or close it to release resources; abandoning it stalls connection reuse/cleanup. Closing early can drop the underlying HTTP/1.1 socket rather than returning it to idle.

### Exercise 12 — Unclosed OkHttp `Response`

OkHttp code returns early on HTTP 404 without closing `Response`. What can go wrong?

**Answer:** Response body/connection resources stay uncleaned, causing FD/socket churn or retained pool/queue failures depending on protocol/version. Use `try-with-resources` and handle body closure across error branches too.

### Exercise 13 — `Dispatcher` vs. `ConnectionPool` in OkHttp

`Dispatcher.queuedCallsCount()` grows while `ConnectionPool.idleConnectionCount()` has free sockets. Is the physical pool exhausted?

**Answer:** Not necessarily. `Dispatcher` enforces async concurrency caps independent of physical pooling; compare queued vs. running calls, stream limits, host identity, and response progress.

### Exercise 14 — Reactor Netty Pending

Pending acquires surge while all event-loop threads sit in blocking JDBC. Where should you inspect first?

**Answer:** Event-loop starvation blocking callbacks, cancellations, and handle releases. Offload blocking calls to proper schedulers and bound concurrency rather than blindly increasing `maxConnections`.

### Exercise 15 — Reading `HikariMXBean`

`active=20, idle=0, total=20, threadsAwaitingConnection=50`. Does that mean 50 TCP sockets sit in `SYN-SENT`?

**Answer:** No. Those are 50 Java threads blocked trying to borrow logical JDBC connections; they have not necessarily created sockets or sent SYN.

### Exercise 16 — Leak Detector "False Positive"

Hikari logs a suspected leak at 10s and logs connection returned at 20s. What is the takeaway?

**Answer:** One handle stayed borrowed past threshold before returning cleanly. Investigate long transactions, DB locks, or slow upstreams; the warning alone does not prove a permanent leak.

### Exercise 17 — TCP Keepalive vs. HTTP Keep-Alive

Does turning on OS TCP keepalive force Java code that forgot `Connection.close()` to return a JDBC handle to the pool?

**Answer:** No. OS keepalive only checks TCP liveness; app ownership/`Connection.close()` releases logical handles. HTTP keep-alive and pool idle TTL also operate independently.

### Exercise 18 — FIN After Idle

A PCAP shows the LB sending FIN on idle timeout. Does that guarantee the next request will fail?

**Answer:** No. Healthy pools/clients detect FIN and evict dead sockets before checkout. Only report stale reuse when evidence proves an already-closed socket was handed out and failed.

### Exercise 19 — RST Is Not Always Stale Reuse

A newly opened connection receives an immediate RST during initial TCP connect. Is that stale pooling?

**Answer:** No. A fresh socket was never idle in the pool. Check listener/port availability, active rejects, LB health, or server deployments, confirming the RST sender.

### Exercise 20 — Silent NAT Expiry

`ss` shows `ESTABLISHED`, yet post-idle client writes retransmit continuously with zero reply. Does `ss` prove the TCP path is healthy?

**Answer:** No. NAT/firewalls can drop mappings silently. Compare two-sided PCAPs, NAT logs/idle timers, return paths, and UTC timestamps.

### Exercise 21 — `CLOSE_WAIT`

A Java process accumulates persistent `CLOSE_WAIT` sockets. What should you suspect?

**Answer:** Peers sent FIN while local Java code has not closed sockets/streams promptly; inspect FD ownership, thread stacks, and stream/socket close logic. `CLOSE_WAIT` counts alone do not prove a logical JDBC pool leak.

### Exercise 22 — `TIME_WAIT`

Many `TIME_WAIT` sockets appear after changing code to create a fresh HTTP client per request. Is every `TIME_WAIT` a leak?

**Answer:** No. `TIME_WAIT` is normal post-close TCP state; elevated counts reflect connection churn/lack of reuse. Fix client lifecycle, idle policies, and NAT/ephemeral port pressure instead of calling it a leak.

### Exercise 23 — `Read timed out` Rising Alongside `pending`

HTTP client read timeouts spike as a backend slows, followed closely by rising pool pending waits. Which came first?

**Answer:** Slow backend responses kept leased connections occupied longer, filling pools and timing out subsequent borrowers. Trace exact phases; "pool exhaustion" can be a secondary consequence.

### Exercise 24 — Retrying a Stale `POST`

A `POST` was sent completely, then the response failed with EOF on connection reset. Can you auto-retry safely?

**Answer:** Not unconditionally if the mutation lacks idempotency. The server may have committed the `POST`; require idempotency keys, outcome reconciliation, and safe retry rules.

### Exercise 25 — Validated Healthy Yet Still Fails

A pool ran `Connection.isValid()` cleanly at t0, then the query at t1 failed with connection reset. Is that contradictory?

**Answer:** No. A time-of-check/time-of-use race allows peer/LB closure right after validation, or an unrelated query error occurred; validation never guarantees immortality.

### Exercise 26 — Does `maxLifetime` Kill Active Transactions?

A Hikari JDBC connection runs a long transaction exceeding `maxLifetime`. Can you rely on `maxLifetime` to abort that transaction cleanly?

**Answer:** Do not rely on it. Hikari retires physical connections per lifecycle and typically avoids killing active mid-transaction work crudely. Enforce transaction/query/deadline controls separately and shrink holds.

### Exercise 27 — Sizing Across Replicas

A service runs 15 replicas with Hikari max 30 each. How many DB connections can this service alone open at peak before counting other clients?

**Answer:** Up to roughly \(15 \times 30 = 450\) physical connections if every pool hits max, depending on state/lifecycle. Always verify total DB session limits and concurrent workloads before bumping limits.

### Exercise 28 — JFR vs. Network Packets

JFR reports writing 10 KB to a socket, yet the server never saw the HTTP request. Can you claim the server received 10 KB?

**Answer:** No. Java/OS socket writes completing only mean bytes moved out of Java buffers, not into the peer app. Inspect TCP ACKs/retransmissions/PCAPs/server logs and proxy/NAT hops.

### Exercise 29 — Metrics Stay Maxed After Load Ends

Pool active remains at max 10 minutes after test traffic stopped. Is restarting the service the best first move?

**Answer:** Not unless emergency mitigation is required by incident protocol. Gather thread dumps/borrow stacks, open DB transactions, unclosed streams, cancellation branches, and close traces first; restarting wipes diagnostic evidence and guarantees recurrence.

### Exercise 30 — Criteria to Close an Incident

After raising max pool size, `Timeout waiting for connection` vanishes, yet backend p99 latency climbs and retries spike. Is the incident solved?

**Answer:** No. Confirm true root cause, verify leased/idle/pending headroom recovers, check borrow holds, downstream CPU/locks, end-to-end TLS/HTTP/SQL business success, retry ratios, and rollback/safety controls. Silencing borrow errors by bumping max often pushes overload into another failure layer.

## 34. Investigation Report Template for Pools, Leaks, and Stale Reuse

Fill out one template per **distinct pool and downstream group** on the exact JVM instance. If an app maintains multiple HTTP clients or JDBC pools, separate them cleanly rather than mixing JDBC `active` with Netty `pending`.

~~~text
INCIDENT:
Ticket / owner / severity / UTC start-end:
Business impact, failed endpoints, request rate, error ratio:
Exact exception class/message and full causal chain (sanitized):
First occurrence after deployment, idle period, load spike, or restart:
App version/commit, Java/JDK version, library versions:
Environment, node/pod/region/AZ, affected replicas:
Were retries or circuit breakers already active?

POOL IDENTITY:
Type: HikariCP JDBC / Apache HC5 / OkHttp / Reactor Netty / JDK HttpClient:
Pool instance name, target route/DB host, proxy/mesh path:
Total/per-route max, minIdle, pending queue limit:
Effective acquisition/connect/TLS/read/response/call deadlines:
Idle timeout, maxLifeTime, keepalive, validation, leak threshold:
Physical connection creation and app client lifecycle:
HTTP/1.1 or HTTP/2, multiplex/stream peer limits:
Server/LB/DB/NAT idle/absolute timeouts and policy:

TIMELINE / METRICS:
UTC sample interval and scrape rate:
Active/leased at T0/T1/T2, idle, pending/waiting, allocated, max:
Per-route active/pending/max if available:
Acquisition latency p50/p95/p99 and timeouts:
Connection hold duration p50/p95/p99:
Physical connect/TLS time and creation errors:
Downstream query/HTTP first-byte/full-body latency:
Request arrival concurrency and actual throughput:
Retry/backoff/cancel rate and queue size:
GC pauses, CPU throttling, event-loop stalls:
Backend DB sessions/locks/slow queries or HTTP target health:
Did connections return after traffic subsided? When?

RESOURCE OWNERSHIP:
JDBC Connection / Statement / ResultSet get/close lifecycle:
Transaction begin/commit/rollback and remote HTTP calls inside:
HTTP response stream fully consumed/closed or intentionally streaming:
Async future/reactive onComplete/onError/onCancel release paths:
Application-scoped pool/client vs. per-request client creation:
Hikari leak warning borrow stack and return event:
Thread dumps/JFR snapshots and holder stacks:
Suspected leak vs. legitimate long hold evidence:

NETWORK / STALE REUSE:
Actual DNS selected A/AAAA, source NIC/Pod IP, remote IP:port:
HTTP client->proxy->backend TCP legs, selected target:
Successful request followed by idle duration:
Connection ID/5-tuple, age, idle duration before checkout:
Server/LB/NAT/DB effective idle timeout:
Client pool idle/TTL/validation settings:
TCP FIN/RST/EOF/retransmissions or absence thereof:
Did first request after idle fail? Did fresh connection pass?
Guest OS ss/socket states, FD count and limits:
Client capture and server/NAT/LB logs with matched UTC:
NAT/SNAT translations and return-route ambiguity:
Packet capture completeness, proxy/mesh, or offload limitations:

HYPOTHESIS TEST:
Is pool active=max with pending? For which route/pool?
Did active return to baseline after load?
Is a code path missing close? What test reproduces it?
Is long hold caused by locks/queries/upstreams?
Did server/NAT close idle socket earlier than client eviction?
Did exception fire before borrow, during connect, during read, or post-response?
Did target endpoint, IPv4/IPv6, or protocol change across retries?
What observations would falsify each hypothesis?
What evidence is missing or unobservable?

CHANGE:
Confirmed root cause or leading hypothesis:
Smallest code/config change and rationale:
Close fix/transaction scope/idle-validation/pool cap/concurrency:
Downstream capacity budget: replicas x max connections:
TLS/HTTP idempotency and retry policy:
Owner/security/review, blast radius, and rollback:
Canary/traffic cap/stop criteria:
Will change increase connection churn or NAT/DB port pressure?

POST-CHANGE:
Identical source/route/pool/URL/protocol under same test conditions:
Acquisition p95/p99, active/idle/pending/max, and hold durations:
Post-load drop active returns and zero unexpected waiters:
Post-long-idle first request and fresh TCP connection pass:
Response/ResultSet closed across success/exception/cancellation paths:
Real TCP/TLS/HTTP or SQL/business operation passes:
Downstream CPU/DB sessions/LB/NAT state within capacity:
No retry storm/duplicate POST/latency regression:
Negative controls/security constraints preserved:
UTC validated, reviewer, unresolved unknowns:
~~~

### 34.1. Example Conclusion Lacking Sufficient Evidence

"Max 20 pool is full, must be a HikariCP leak. Bump max to 200 and restart to fix it."

**Missing:** whether `leased` returns after load drops, hold durations, DB queries/locks, borrow/return traces, replica totals, and backend capacity. Restarts wipe temporary symptoms while destroying evidence; raising max risks overwhelming the DB.

### 34.2. Evidence-Backed Conclusion Example: True JDBC Leak

"From 09:00–09:20 UTC, Hikari `active` on instance `api-3` climbed from 3/20 to 20/20, `idle` hit 0, and `threadsAwaitingConnection` reached 120 even after ingress QPS dropped. Leak warnings repeatedly captured borrow stacks in `UserRepository.findById`; testing the not-found path confirmed `Connection` skipped `close()` on early return while found paths returned cleanly. Code fix wraps `Connection`/`Statement`/`ResultSet` in `try-with-resources` across all paths. Canary before/after under matching load confirmed `active` returns to baseline, `waiting=0`, zero borrow timeouts, and DB session totals stay inside budget. Zero TCP network errors observed."

This report is valid only when **stacks, code branches, metrics, and canary tests were genuinely checked**. Never fabricate sample figures as incident evidence.

### 34.3. Qualified Conclusion Example: Suspected Stale Reuse

"Continuous requests to `api.example.com:443` succeed; after 90 seconds idle, the first call from `api-2` throws `NoHttpResponseException`, while retry on a fresh TCP socket returns HTTP 200. PCAP shows the old socket received FIN before reuse, though LB logs are unavailable to confirm which LB sent FIN; client pool idle TTL exceeds the proxy's documented idle timeout. Evidence supports stale reuse/race pending proxy hop confirmation. Propose lowering idle reuse age in canary and measuring first-after-idle error rate and fresh TCP/TLS handshakes, avoiding non-idempotent POST retries."

This wording cleanly separates **observations** from **closure-origin hypotheses** rather than asserting unverified middlebox claims.

## 35. Verification Checklist

- [ ] Lesson matches title **"Identifying Pool Exhaustion, Leaked Connections, and Stale Connection Reuse"** in the **Java Applications** chapter.
- [ ] Separated HTTP client pools, HTTP/2 streams, JDBC Hikari pools, proxy/NAT pools, and executor queues.
- [ ] Recorded exact **pool instance, route/DB target, library/JDK version, and app replica** failing.
- [ ] Distinguished physical sockets, logical JDBC handles, HTTP streaming responses, and active requests.
- [ ] Tracked `active/leased`, `idle`, `pending/waiting`, `total`, `max` with proper intervals and low-cardinality tags.
- [ ] Checked HTTP/1.1 `per-route` max/pending across distinct upstreams.
- [ ] Avoided equating TCP socket count with concurrent HTTP/2 stream count.
- [ ] Separated acquisition/pool wait, DNS, TCP connect, TLS, read/response, DB query, and end-to-end deadline.
- [ ] Read full exception classes/messages/causal chains rather than calling every timeout a routing error.
- [ ] Captured request/operation traces splitting borrow wait from hold duration.
- [ ] Tracked arrival load (QPS/concurrency), p95/p99 latency, retry/error rates, and backend capacity.
- [ ] Checked whether pool `active` **recovers after load drops** to distinguish saturation from leaks.
- [ ] Refused to label one leak warning or long transaction a permanent leak when return evidence exists.
- [ ] Inspected early-return/exception/cancellation code paths, not just happy paths.
- [ ] Closed JDBC `Connection`, `Statement`, `ResultSet` using clear ownership and `try-with-resources`.
- [ ] Accounted for HikariCP logical closes returning to pool while physical TCP stays `ESTABLISHED`.
- [ ] Verified Hikari `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime`, `idleTimeout`, `keepaliveTime`, and `leakDetectionThreshold` against your library version.
- [ ] Understood Spring/framework transaction ownership boundaries before touching physical connections.
- [ ] Avoided holding JDBC transactions across long remote HTTP/network calls unless required.
- [ ] Audited DB queries/locks/transaction times and aggregate DB `max_connections` across **all replicas**.
- [ ] Enforced HTTP streaming response consume/close across success, error, and cancellation branches.
- [ ] Reused long-lived HTTP clients/pools rather than instantiating per request unless isolation demands it.
- [ ] Distinguished OkHttp `Dispatcher` queued calls from physical connection pool exhaustion.
- [ ] Checked Reactor Netty for event-loop blocking, pending queues, cancellations, and backpressure.
- [ ] Accounted for HTTP/2 multiplexing, stream concurrency/flow control/`GOAWAY` before judging socket counts.
- [ ] Collected thread dumps/JFR/OS sockets from the **exact PID, container netns, and UTC window**.
- [ ] Distinguished `ESTABLISHED`, `CLOSE_WAIT`, `TIME_WAIT`, `SYN-SENT` instead of calling them all leaks.
- [ ] Checked FD/ephemeral/SNAT port exhaustion whenever new TCP creation fails.
- [ ] For post-idle errors, measured idle durations, client TTL/validation, and LB/NAT/DB idle timeouts.
- [ ] Verified whether sockets were reused or newly opened rather than relying on one `Connection reset`.
- [ ] Checked FIN/RST/silent timeouts via exact-target/time PCAPs/flow logs rather than ping.
- [ ] Recognized OS TCP keepalive cannot force Java code to release JDBC/HTTP handles.
- [ ] Kept idle eviction/keepalive/lifetime below path minimums with headroom while avoiding excess churn.
- [ ] Bounded stale-connection retries with backoff and idempotency checks; never blindly retried `POST`.
- [ ] Refused to raise pool limits blindly past DB/backend/NAT capacity or flush all state carelessly.
- [ ] Ran labs/probes only where authorized with timeout/concurrency caps to avoid self-DoS.
- [ ] Redacted secrets/PII from logs/JFR/PCAPs and kept raw URLs/UUIDs/SQL params out of metric labels.
- [ ] Grounded every fix with owner, impact assessment, canary, stop criteria, rollback, and pre/post baselines.
- [ ] Re-verified the real app/route: acquire p95, `leased/idle/pending`, hold durations, first-after-idle, and TCP/TLS/HTTP/SQL success.
- [ ] Verified pool recovery after load subsides and post-idle first-request error rate back at baseline.
- [ ] Confirmed zero regressions in downstream DB/HTTP SLOs, CPU/session caps, retry ratios, and security controls.
- [ ] Explicitly separated **evidence**, **conditional conclusions**, and **unproven gaps** instead of guessing by exception name.

**Core Principle:** **Pool exhaustion is running out of connections for borrowers; a leak is unreturned borrowed resources; stale reuse is handing out a pooled socket whose underlying TCP/TLS path already died.** Distinguish them by tracking **`leased`–`idle`–`pending` plus acquire/hold durations**, tracing `borrow -> use -> close/return`, and matching JVM threads/JFR against TCP FIN/RST, NAT/LB idle policies, and actual responses. When pools saturate, ask **who holds connections and why**; when the first post-idle request fails, ask **which socket was reused and when the peer/middlebox closed it**. Modify only the proven layer—resource cleanup code, transaction scope, concurrency limits, idle/TTL/validation settings, or middlebox configs—then verify end-to-end business behavior rather than guessing with oversized pools or unbounded retries.
