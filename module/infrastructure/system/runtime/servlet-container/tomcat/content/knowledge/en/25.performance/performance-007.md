# Timeouts and Protection When Downstream Systems Are Slow

In a Java web application running on **Apache Tomcat**, HTTP responses can become slow even when the Connector, JVM, and application are still healthy. The culprit is often a **downstream dependency**: a database waiting on locks, an unresponsive payment service, slow DNS, an exhausted JDBC connection pool, an HTTP client holding sockets too long, or a remote API repeatedly failing. If every request waits without bounds, Tomcat's threads, connections, and memory get consumed; a localized downstream slowdown can cascade into **an outage of the entire servlet container**.

Setting `timeout` properly is not just picking a number in `server.xml`. You must distinguish **which layer enforces the limit**, **when the timer starts**, **what work gets cancelled upon expiry**, and **whether enough time remains for the next step**. Defenses such as **end-to-end deadlines, bounded connection pool waits, bulkheads, circuit breakers, budgeted retries, load shedding, and backpressure** isolate failures—yet inconsistent settings can introduce extra queues, retry storms, or ambiguous business states.

This lesson is part of the Tomcat architecture and operations module: connecting Connector configuration, sync/async Servlets, JDBC/JNDI, reverse proxies, monitoring, performance, and production troubleshooting into one fault-tolerance model. Examples assume modern Tomcat, Jakarta Servlet API (Tomcat 10.1), and Java 17+ where relevant; **exact attribute names and defaults must be verified against your specific Tomcat branch, Spring Boot version, JDBC driver, and HTTP client**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the chain **slow dependency → request backlog → thread/connection exhaustion**.
2. Distinguish connect, socket/read, response, acquisition, transaction, request, and overall deadlines.
3. Recognize that Tomcat Connector's `connectionTimeout` is **not** a total Servlet processing limit.
4. Allocate an end-to-end timeout budget rather than picking disconnected timeouts.
5. Configure limits across reverse proxy, Tomcat, Java HTTP clients, JDBC/pools, and Servlet async.
6. Distinguish timeout, cancellation, rollback, and work that continues running after the client gives up.
7. Apply bounded queues, bulkheads, circuit breakers, retry budgets, and proper fallbacks.
8. Build RED/USE monitoring, saturation alerts, and slow-downstream runbooks.
9. Test slowness, hangs, connection drops, and recovery scenarios in staging.
10. Establish a production protection checklist while avoiding band-aids like unbounded thread increases.

## 2. Motivating Example: One Slow API Brings Down Tomcat

Suppose Tomcat's `POST /orders` endpoint performs three steps:

- Validate input and user authorization.
- Call the database to reserve inventory.
- Call a payment service over HTTPS.

Normally the database takes 30 ms, payment takes 120 ms, and the whole request finishes under 300 ms. Suddenly, the payment service takes 20–30 seconds or stops responding.

```mermaid
flowchart LR
    CLIENT["Client"]
    LB["Reverse proxy / LB"]
    TOMCAT["Tomcat<br/>worker threads"]
    DB["JDBC pool → Database"]
    PAY["HTTPS → Slow payment service"]
    CLIENT --> LB --> TOMCAT
    TOMCAT --> DB
    TOMCAT --> PAY
```

If code uses a blocking HTTP client **without an appropriate deadline**, every request awaiting payment holds a Tomcat worker thread. Continuing traffic produces these consequences:

1. Busy threads hit their limit.
2. New requests queue at the Connector or upstream.
3. Sockets, memory, transactions, and JDBC connections may stay held.
4. Proxies and clients time out on their own, yet backend work may not have stopped.
5. Clients retry, adding more incoming requests.
6. Endpoints **unrelated to payment** also slow down because they share pools/threads.

This is a **cascading failure** or **resource exhaustion from a slow dependency**. Timeouts are one piece of the defense, not the whole solution.

## 3. Little's Law: Why Longer Waits Raise Concurrency

In a relatively stable state, Little's Law states:

```text
L = λ × W

L: average number of work items in the system
λ: arrival rate (requests/second)
W: time spent in the system (seconds)
```

Example at 200 requests/second:

| Request duration | Average concurrent requests, under simple model |
|---|---:|
| 0.2 seconds | 40 |
| 1 second | 200 |
| 5 seconds | 1,000 |
| 20 seconds | 4,000 |

These are **mathematical estimates**, not direct thread measurements: requests may be async or queued across layers, and traffic bursts. Still, they show that a 10x rise in duration can multiply in-flight work 10x while `maxThreads` stays fixed.

When most blocking requests hold a worker thread, Tomcat exhausts workers before downstreams return explicit errors. Thus you must **shorten resource hold times**, **bound concurrency**, and **reject excess load cleanly** when capacity runs out.

## 4. Classifying Timeouts: No Single Timeout Covers Everything

| Limit type | Typical start/end scope | Responsible component |
|---|---|---|
| **TCP connect timeout** | Waiting to open connection to target host | HTTP client, JDBC driver, proxy |
| **TLS handshake timeout** | Waiting for TLS negotiation per API/component | HTTP client, Connector, proxy |
| **Socket/read timeout** | Waiting to receive data over an interval per library semantics | HTTP client, JDBC driver |
| **Response timeout** | Waiting for HTTP response or exchange per library definition | HTTP client, reverse proxy |
| **Pool acquisition timeout** | Waiting to borrow a connection from pool | HikariCP, DBCP, HTTP connection pool |
| **Query timeout** | Bounding SQL statement execution per API/driver | JDBC `Statement`, database |
| **Transaction timeout** | Bounding transaction scope per transaction manager | Spring/transaction coordinator/DB |
| **Servlet async timeout** | Async processing time tracked by the Servlet container | `AsyncContext` |
| **Proxy upstream timeout** | Waiting for backend connect/send/receive per operation | Nginx, ingress, LB |
| **End-to-end deadline** | From task start until final completion deadline | Application/gateway/orchestrator |

Timeout names **can collide without sharing meaning**. For example, a library's `readTimeout=5s` may reset after every packet received; it **does not necessarily** stop a server dripping a few bytes per second for minutes.

Whenever configuring a timeout, ask: **does this timer include DNS? TLS? Pool wait? Response body? Retries? CPU steps?** If unclear, check library docs and test against the deployed version.

## 5. How Timeouts Differ from Deadlines

A **timeout** is typically the maximum duration for a single operation, such as "call payment API for at most 400 ms".

A **deadline** is an **absolute** point in time by which the whole task must finish, such as "this request must respond before 12:00:01.200", or a relative cap tracked as remaining time.

Suppose a request has a 1,000 ms budget:

```text
Total deadline                1000 ms
 ├─ auth/parse                 100 ms
 ├─ wait for JDBC connection   100 ms
 ├─ SQL transaction            250 ms
 ├─ downstream HTTPS call      400 ms
 └─ serialize + margin         150 ms
                             --------
Total                         1000 ms
```

If the first step took 220 ms instead of 100 ms, **do not still grant the downstream the full 400 ms and continue through all subsequent steps** without checking the total deadline. Child timeouts must be capped by **remaining budget**.

Account for client, proxy, and network overhead as well. For example, client cap 1,500 ms, proxy max 1,250 ms, application logic deadline 1,000 ms, and shorter downstream caps—illustrative numbers, not Tomcat defaults. Across any topology, outer timeouts must leave inner layers time to **return a meaningful error**, rather than severing the socket before the app fails fast.

## 6. Representing Deadlines with Monotonic Time

Within one JVM, measure elapsed time using a monotonic clock such as `System.nanoTime()` instead of wall-clock time which NTP adjustments can shift. Example time-budget helper:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class RequestBudget {
    private final long startedAt = System.nanoTime();
    private final long budgetNanos;

    public RequestBudget(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        this.budgetNanos = budget.toNanos();
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - startedAt;
        long left = Math.max(0L, budgetNanos - elapsed);
        return Duration.ofNanos(left);
    }

    public boolean expired() {
        return remaining().isZero();
    }

    public long remainingMillisOrThrow() {
        long nanos = remaining().toNanos();
        if (nanos <= 0) {
            throw new IllegalStateException("request deadline expired");
        }
        // Round up so 0 ms is not interpreted as infinite by libraries.
        return Math.max(1L, TimeUnit.NANOSECONDS.toMillis(nanos - 1) + 1);
    }
}
```

This snippet expresses budget tracking inside **one process**. Propagating deadlines across microservices requires HTTP/gRPC metadata propagation with validation, trusted header boundaries, and clock-skew handling; never treat an untrusted client-supplied header as license to wait indefinitely.

**Never pass `timeout=0` if a library treats 0 as infinite.** Once the budget expires, fail fast before calling downstreams; when almost no budget remains, abort instead of starting an operation with no chance of finishing.

## 7. Timeouts Along the Chain Proxy → Tomcat → Dependencies

A request typically crosses multiple layers:

```mermaid
flowchart LR
    CLIENT["Browser / API client"]
    EDGE["Reverse proxy / LB"]
    TOMCAT["Tomcat Connector + Servlet"]
    HTTP["Downstream HTTP client"]
    DB["JDBC pool / DB"]
    CLIENT --> EDGE --> TOMCAT
    TOMCAT --> HTTP
    TOMCAT --> DB
```

Illustrative budget example:

| Layer | Limit | Meaning |
|---|---:|---|
| Client total | 1,500 ms | Max time client will wait |
| Reverse proxy upstream | 1,250 ms | Wait limit per proxy semantics |
| Application deadline | 1,000 ms | Target by which Servlet must try to finish |
| JDBC borrow | 100 ms | Waiting for pool connection, not query |
| SQL | 250 ms | Budget for query/transaction |
| HTTP dependency | 400 ms | Budget for downstream call |
| Margin | 150 ms | Serialization, scheduling, writes, jitter |

This table assumes sequential steps; numbers **do not sum mechanically** when dependency calls run in parallel. Crucially, each step draws from remaining budget at the moment it starts.

If proxy timeout is **shorter** than the app's ability to detect failure and respond, the proxy returns `504 Gateway Timeout` and clients miss controlled app error payloads. If proxy timeout is **too long**, business-failed requests keep sockets and queues tied up.

## 8. Connector `connectionTimeout` Does Not Cap Servlet Execution

In Tomcat's HTTP/1.1 Connector, `connectionTimeout` governs waiting for incoming request data per Connector semantics (notably waiting for the request line after accepting a connection). It is **not an overall clock** spanning:

```text
HTTP receive → Servlet → JDBC → HTTP downstream → JSON → response
```

Illustrative Connector snippet:

```xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="10000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxThreads="200"
    maxConnections="10000"
    acceptCount="100" />
```

Distinctions to keep clear:

- `connectionTimeout`: waits for incoming request bytes per protocol/setting; **never aborts a 30-second SQL query**.
- `keepAliveTimeout`: waits for the next request on an idle keep-alive connection, not business execution.
- `maxKeepAliveRequests`: caps HTTP requests reusing one connection per config.
- `maxThreads`: caps Connector worker threads when no shared `Executor` is used.
- `maxConnections`: caps connections managed by the Connector, **not concurrent executing requests**.
- `acceptCount`: affects OS/network connection backlog when limits are hit; OS and Connector dependent.

**Note:** attribute names, defaults, and behavior vary across NIO/NIO2/APR and Tomcat versions; using an `Executor` can make Connector `maxThreads` ineffective. Verify effective config via JMX/metrics and load tests.

## 9. Slow Request Uploads and Body-Read Timeouts

A client can send HTTP headers quickly and then trickle the request body very slowly. This differs from a slow database after the Servlet starts.

Tomcat's HTTP Connector provides upload-related settings such as `disableUploadTimeout` and `connectionUploadTimeout` in supporting versions. **Illustrative** example:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="10000"
    disableUploadTimeout="false"
    connectionUploadTimeout="30000"
    maxPostSize="2097152"
    maxSwallowSize="2097152" />
```

Do not confuse:

- `connectionUploadTimeout` applies while reading request bodies per Connector semantics.
- `maxPostSize` bounds container-parsed form/parameter data; **it does not cap every raw request body in every API**.
- `maxSwallowSize` bounds how much unread body Tomcat drains when rejecting/aborting a request; not a general upload limit.
- Rate/size enforcement at reverse proxies or application parsers may also be needed.

Coordinate timeouts, size limits, streaming APIs, and edge protections against slow-client/slow-body attacks. Never **rely on Connector upload timeouts to rescue threads blocked on an external API**.

## 10. Synchronous Servlets: Where Threads Stay Held

In a synchronous Servlet:

```java
@WebServlet("/pricing")
public class PricingServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        // Illustration: if this blocks for 20 seconds,
        // the request worker stays occupied for that duration.
        String price = blockingPricingService.fetchPrice();
        response.getWriter().write(price);
    }
}
```

This snippet assumes `blockingPricingService` is provided; it is not a standalone compilable Servlet. The key point is that **blocking call wait time drives how long a worker stays occupied**.

If workers block for 20 seconds, raising `maxThreads` from 200 to 1,000 merely admits more requests only to shove pressure onto the database, HTTP connection pools, heap, or downstream services—never speeding up the dependency.

Fixes include client timeouts, concurrency caps, shorter pool waits, appropriate async handling, and controlled failure modes.

## 11. Servlet `AsyncContext`: Frees the Request Thread Without Removing Load

Servlet async lets the initial HTTP thread **return to the container** while work awaits completion or an event; once ready, the response completes later.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat request thread
    participant A as AsyncContext
    participant D as Downstream async client
    C->>T: HTTP request
    T->>A: startAsync()
    T-->>T: Return request worker to pool
    A->>D: Start async operation
    D-->>A: Response / error / timeout
    A->>C: HTTP response + complete()
```

Important points:

- `AsyncContext.setTimeout(...)` bounds the **Servlet async lifecycle** in the container; it does not configure JDBC driver or HTTP client timeouts.
- If `AsyncContext` times out without downstream cancellation, background work can keep running on another thread.
- Spawning unbounded background threads/tasks simply shifts saturation from Tomcat workers to the application executor.
- After an async response completes or the client disconnects, late callbacks must never write to the response.
- Error and timeout handlers must guarantee **`complete()` runs once per design**, avoiding indefinite retention of request/session references.

Servlet async improves worker efficiency for long-lived I/O **when the pipeline is truly non-blocking or bounds blocking tasks**. It does not speed up slow backends or grant infinite capacity.

## 12. Example `AsyncContext` Timeout in a Servlet

Minimal example demonstrating Servlet async timeouts (assuming an existing async client):

```java
import jakarta.servlet.AsyncContext;
import jakarta.servlet.AsyncEvent;
import jakarta.servlet.AsyncListener;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.atomic.AtomicBoolean;

@WebServlet(value = "/recommendations", asyncSupported = true)
public class RecommendationServlet extends HttpServlet {

    private final RecommendationClient downstream = null; // Inject in real app.

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();
        async.setTimeout(1_000L); // milliseconds

        AtomicBoolean finished = new AtomicBoolean();
        async.addListener(new AsyncListener() {
            @Override
            public void onTimeout(AsyncEvent event) throws IOException {
                if (finished.compareAndSet(false, true)) {
                    HttpServletResponse res =
                        (HttpServletResponse) async.getResponse();
                    if (!res.isCommitted()) {
                        res.sendError(504, "Dependency deadline exceeded");
                    }
                    async.complete();
                }
            }

            @Override public void onComplete(AsyncEvent event) {}
            @Override public void onStartAsync(AsyncEvent event) {}
            @Override public void onError(AsyncEvent event) {
                if (finished.compareAndSet(false, true)) {
                    async.complete();
                }
            }
        });

        CompletionStage<String> call = downstream.fetchAsync();
        call.whenComplete((value, error) -> {
            if (!finished.compareAndSet(false, true)) {
                return; // Late result after timeout/complete.
            }
            try {
                HttpServletResponse res =
                    (HttpServletResponse) async.getResponse();
                if (!res.isCommitted()) {
                    if (error != null) {
                        res.sendError(503, "Recommendation unavailable");
                    } else {
                        res.setContentType("text/plain; charset=UTF-8");
                        res.getWriter().write(value);
                    }
                }
            } catch (IOException ignored) {
                // Client may have disconnected; log/metric with care.
            } finally {
                async.complete();
            }
        });
    }

    interface RecommendationClient {
        CompletionStage<String> fetchAsync();
    }
}
```

**This is educational sample code, not production-ready.** Wire real dependency injection instead of `= null`, cover all error/timeout races, run only I/O compatible with container executor/callback policies, and **cancel the downstream request** on budget expiry when the client supports it. In real apps, battle-tested framework async support manages lifecycles more reliably than hand-rolled listeners.

The `finished` guard prevents double-writing responses across these sample branches, yet does not solve every race or reclaim downstream resources automatically.

## 13. Java `HttpClient`: Connect Timeout and Request Timeout

With Java 11+ `java.net.http.HttpClient`, configure both connection and per-request timeouts:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PricingClient {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(300))
        .build();

    public String fetch(String itemId) throws Exception {
        URI uri = URI.create(
            "https://pricing.internal.example.test/api/prices/" +
            java.net.URLEncoder.encode(
                itemId, java.nio.charset.StandardCharsets.UTF_8));

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofMillis(700))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Pricing dependency returned " + response.statusCode());
        }
        return response.body();
    }
}
```

Notes:

- `connectTimeout` waits to establish a new connection per `HttpClient` semantics; pooled/reused connections may involve no new TCP connect step.
- `HttpRequest.timeout` bounds the request per Java `HttpClient` contract; check behavior with streaming bodies and cancellation in your app.
- `HttpClient.send()` is **blocking**. If the waiting thread is interrupted, handle `InterruptedException` properly, typically restoring the interrupt flag when exiting the boundary.
- Never instantiate a new `HttpClient` per request if you want connection pooling and resource reuse; manage the client as a long-lived instance.
- A request timeout does not guarantee the downstream server halted execution or rolled back its transaction.

In production, URI hosts/paths must come from trusted config and validated data; never let users supply arbitrary URLs (SSRF risk).

## 14. Downstream Call Failures: Classify Before Retrying

Different HTTP dependency failures carry different meanings:

| Category | Example | Should you retry? |
|---|---|---|
| TCP connect timeout | Failed to connect in time | Possibly, if budget remains and dependency may recover |
| DNS error | Hostname resolution failed | Depends on cause; tight-loop retrying rarely helps |
| TLS certificate/hostname mismatch | PKIX or SNI/cert error | **Do not** retry infinitely; fix security config |
| Read/request timeout | No response within limit | Retry only if operation is safe/idempotent |
| HTTP 429 | Downstream rate limiting | Honor `Retry-After` when appropriate and budget allows |
| HTTP 502/503/504 | Temporary proxy/upstream failure | Limited retries with backoff |
| HTTP 400/401/403 | Bad input / authn / authz | Usually do not retry blindly |
| HTTP 409 | Business conflict | Requires business logic, never auto-retry blindly |
| Circuit breaker open | Call path blocked for protection | Fail fast/fallback; never bypass breaker |

**A timeout never proves the request did not execute.** When a client times out waiting on a payment POST, the downstream may have committed the charge just before the connection dropped; retrying blindly can **double-charge** if the API lacks idempotency.

## 15. Budgeted Retries: When They Help vs. When They Cause Storms

Retries recover from transient network glitches, yet also inject extra calls into an already overloaded system.

Suppose:

```text
1 client request
→ API A calls B (up to 3 attempts)
→ B calls C (up to 3 attempts each)
→ C calls D (up to 3 attempts each)

In the worst case, 1 original request can
trigger up to 3 × 3 × 3 = 27 attempts at layer D.
```

That is **retry amplification**. Under high traffic, it turns a brief 503 into a prolonged outage.

A sound retry policy has:

1. Small, explicit **max attempts**.
2. Retries limited to errors classified as transient.
3. Exponential backoff plus jitter to prevent synchronized waves.
4. A **remaining deadline** check before every attempt.
5. **Idempotency keys** or inherently idempotent semantics for side-effecting operations.
6. Respect for rate limits/`Retry-After` where appropriate.
7. A system-wide retry budget rather than independent retries at every hop.
8. Metrics on attempts/retries without logging thousands of stack traces per failure.

For instance, an 800 ms budget with 250 ms attempts and 100 ms backoff does not guarantee three full attempts; stop once remaining time is too short to succeed.

## 16. Idempotency: Prerequisite Before Retrying Writes

An idempotent API ensures repeated calls sharing a logical identifier cause no unwanted duplicate side effects.

Example payment request:

```http
POST /payments HTTP/1.1
Host: payments.internal.example.test
Idempotency-Key: order-7f15-payment-v1
Content-Type: application/json

{"orderId":"7f15","amount":125000,"currency":"VND"}
```

This is a conceptual example; `Idempotency-Key`, TTL, and semantics are implemented by the **providing API**, never automatically by Tomcat/JDBC/HTTP. The server must enforce uniqueness, in-flight locking, durable result storage, and behavior when payloads differ under the same key.

Distinguish these outcomes:

- Client timed out before the server processed the request.
- Server committed, then the response was lost in transit.
- Server is currently still processing a request with the same key.
- Retry landed on a different cluster node.
- Downstream failed after a partial side effect occurred.

**Never retry a POST/transaction write purely on `SocketTimeoutException`** without an idempotency contract, transaction-state check, or reliable reconciliation.

## 17. JDBC Connection Acquisition Timeout

When a Servlet calls `DataSource.getConnection()`, it may have to **wait for an idle connection in the pool**. That wait is distinct from SQL execution time.

Example HikariCP settings in a Spring Boot app:

```properties
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.connection-timeout=1000
spring.datasource.hikari.validation-timeout=500
```

Understand:

- `maximum-pool-size` caps connections the pool retains per policy.
- HikariCP's `connection-timeout` is the wait to borrow a connection from the pool, **not** the JDBC driver's TCP connect timeout.
- `validation-timeout` bounds connection validation checks; it must satisfy version-specific constraints against `connectionTimeout`.
- Tomcat DBCP2 pools use attributes like `maxTotal` and `maxWaitMillis`, not these Hikari property names.

**Warning about sample values:** some HikariCP versions enforce a minimum `connectionTimeout` and require `validationTimeout` to be smaller than `connectionTimeout`. Check startup configuration logs to verify values actually take effect.

When Tomcat supplies a container-managed JNDI DataSource, editing `spring.datasource.hikari.*` inside the WAR **does not automatically control** the Tomcat-level DBCP2 pool.

## 18. JDBC Query Timeout and Its Limits

JDBC supports `Statement.setQueryTimeout(int seconds)`, for example:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public String readStatus(DataSource ds, long orderId)
        throws java.sql.SQLException {

    try (Connection connection = ds.getConnection();
         PreparedStatement ps = connection.prepareStatement(
             "SELECT status FROM orders WHERE id = ?")) {

        ps.setQueryTimeout(2); // seconds; driver/DB dependent.
        ps.setLong(1, orderId);

        try (ResultSet rs = ps.executeQuery()) {
            return rs.next() ? rs.getString(1) : null;
        }
    }
}
```

However:

- `setQueryTimeout(2)` normally bounds **statement execution** per the JDBC driver, excluding prior wait to borrow the Connection.
- Not every driver/database cancels queries promptly or identically.
- A query may hold locks or a transaction; client-side cancellation does not mean server-side rollback finished instantly.
- Reading result sets over the network may still interact with driver socket timeouts or DB-specific settings.
- Because this API takes **seconds**, never pass milliseconds thinking it uses the same unit.

Add database-side limits where supported, such as statement/lock/idle-in-transaction timeouts per DB engine. Syntax and semantics vary across engines; never apply PostgreSQL settings blindly to MySQL or Oracle.

## 19. Transaction Timeouts and Long Lock-Holding Risks

Within one request, a transaction may span multiple SQL statements, CPU work, and even external HTTP calls.

**Never keep a DB transaction open while waiting on a slow external dependency** if the workflow can be split. A lock-holding transaction slows other requests, pins pool connections, and triggers latency cascades.

Problematic pattern:

```text
BEGIN TRANSACTION
  UPDATE inventory
  HTTP call payment service (may wait 20 seconds)
COMMIT
```

Even with an HTTP client timeout, the transaction still holds locks throughout that call. Alternatives, depending on business rules:

- Split steps into a workflow/saga with explicit intermediate states.
- Use outbox/inbox patterns and idempotent consumers for async steps.
- Keep transactions short, wrapping only DB work needing atomicity.
- Add reconciliation when payment outcomes are uncertain.
- Use DB transaction timeouts, lock timeouts, and long-transaction monitoring.

These techniques alter business contracts; never convert a payment flow to async without specifying consistency, retries, and compensation.

## 20. JDBC Driver Socket Timeout: Another Layer to Bound

Beyond query timeouts, JDBC drivers have network-level parameters. For example, PostgreSQL JDBC supports properties like `connectTimeout` and `socketTimeout`, though **units, defaults, and scope must be checked in your exact driver docs**.

Illustrative PostgreSQL example (units in seconds per typical PG JDBC driver):

```text
jdbc:postgresql://db.internal.example.test:5432/orders
    ?connectTimeout=3
    &socketTimeout=5
    &sslmode=verify-full
```

Wrapped across lines for readability; a real JDBC URL must be a valid single-line string. `sslmode=verify-full` enforces certificate/hostname verification with proper trust material—**not** a timeout mechanism.

Keep in mind:

- **Driver connect timeout** is not **Hikari connection acquisition timeout**.
- **Socket read timeout** bounds I/O waits, not necessarily transaction deadlines.
- **Statement/query timeout** may send a DB cancel packet, which can still fail or lag.
- Database-side limits (lock/statement/idle) prevent runaway server work after clients vanish.
- Always state time units explicitly: ms, s, nanoseconds.

## 21. Waiting for an Outbound HTTP Connection Can Also Slow the System

HTTP clients use connection pools with per-host and total caps. A request can **wait to borrow a connection from the pool** before any TCP connect or send begins.

Example flow:

```mermaid
flowchart TD
    REQ["Request needs to call payment"]
    POOL{"HTTP connection pool has slot?"}
    WAIT["Wait to acquire up to timeout"]
    CONNECT["TCP/TLS connect"]
    SEND["Send HTTP request"]
    READ["Wait for response"]
    DONE["Success / error / timeout"]
    REQ --> POOL
    POOL -->|"No"| WAIT --> CONNECT
    POOL -->|"Yes"| CONNECT --> SEND --> READ --> DONE
```

In Apache HttpClient, Reactor Netty `WebClient`, and other clients, **pending-acquire timeout** can be separate from connect/read/response timeouts; exact property names depend on the library.

When a dependency slows down, raising pool size without limits just pushes extra load onto a struggling backend and raises error rates. **Both pool size and pending-acquire queues must be bounded** to downstream capacity.

## 22. Spring Boot HTTP Clients: Match Settings to the Actual Library

In Spring Boot applications, HTTP client options include:

- `RestClient` or `RestTemplate` backed by a specific `ClientHttpRequestFactory`.
- `WebClient` running on Reactor Netty or another client connector.
- `java.net.http.HttpClient` directly.
- Feign or another HTTP client with its own settings.

`connectTimeout`, `readTimeout`, `responseTimeout`, and `pendingAcquireTimeout` are **not interchangeable** across libraries. If `RestTemplate` uses one request factory while you configure Reactor Netty properties, your timeouts may do nothing at all.

Example Reactor Netty client with connect and response timeouts:

```java
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import java.time.Duration;

HttpClient nettyClient = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 300)
    .responseTimeout(Duration.ofMillis(700));
```

To use with Spring `WebClient`, wire this client into `ReactorClientHttpConnector` alongside pool, TLS, and route configs. The snippet above is **not** a complete `WebClient` and enforces no overall deadline across retries or multi-step calls. 300/700 ms are illustrative only.

Never call `block()` carelessly inside reactive/event-loop pipelines; blocking event-loop threads stalls the app even while Tomcat worker threads appear free.

## 23. Bounded Queues and Admission Control: Do Not Accept Infinitely

When a downstream loses capacity, unbounded queues only stockpile requests **that have already expired** before ever running.

```mermaid
flowchart LR
    ARRIVE["Incoming requests"]
    GATE["Admission control"]
    QUEUE["Bounded queue"]
    WORKER["Bounded worker/connection pool"]
    DOWN["Downstream service"]
    REJECT["Fast reject / 503 / 429"]
    ARRIVE --> GATE
    GATE -->|"Capacity available"| QUEUE --> WORKER --> DOWN
    GATE -->|"Overloaded"| REJECT
```

Protective controls:

1. Limit **in-flight** requests using semaphores/bulkheads.
2. Limit **queued** requests and maximum queue wait.
3. Stop admitting new work when queue depth or latency crosses thresholds.
4. Return **503 Service Unavailable** or **429 Too Many Requests** aligned with API semantics and contracts.
5. With `Retry-After`, emit values grounded in real recovery policies without assuming every client obeys.
6. Separate queues for critical operations so batch work cannot starve interactive requests.
7. Never let a request near deadline sit in a queue longer than its remaining value.

Load shedding means **rejecting excess load intentionally early to keep serving healthy traffic**, not ignoring errors.

## 24. Bulkheads: Isolating Failures Across Dependencies

A **bulkhead** caps concurrency per work group or dependency. Suppose an app calls two APIs:

- Payment API: max 20 in-flight calls.
- Recommendation API: max 10 in-flight calls.

If Recommendation hangs, it only exhausts its own 10-slot quota instead of consuming every shared worker and HTTP connection.

```mermaid
flowchart TB
    TOMCAT["Tomcat request handlers"]
    PAY["Payment bulkhead: 20"]
    REC["Recommendation bulkhead: 10"]
    DB["DB write bulkhead: 30"]
    PAYAPI["Payment service"]
    RECAPI["Recommendation service"]
    DATABASE["Database"]
    TOMCAT --> PAY --> PAYAPI
    TOMCAT --> REC --> RECAPI
    TOMCAT --> DB --> DATABASE
```

Options include semaphores, thread-pool bulkheads, or framework concurrency limiters, each with trade-offs:

- Semaphores bound concurrent executions, yet blocking calls still hold the calling thread while running/waiting.
- Thread-pool bulkheads isolate executors, requiring **bounded** queues and explicit rejection policies.
- In reactive/async apps, use non-blocking concurrency limits that never block event loops.
- Limits set too low reject valid traffic; limits set too high fail to shield downstreams.

A bulkhead **does not replace timeouts**. A task inside a bulkhead can still hang forever without deadlines/cancellation.

## 25. Fail-Fast Semaphore Bulkhead Example

Java example bounding concurrent calls to one dependency:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class PaymentBulkhead {
    private final Semaphore permits = new Semaphore(20);

    public <T> T call(ThrowingSupplier<T> operation)
            throws Exception {

        boolean acquired = permits.tryAcquire(
            50, TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new DependencyBusyException(
                "Payment bulkhead at capacity");
        }

        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface ThrowingSupplier<T> {
        T get() throws Exception;
    }

    public static final class DependencyBusyException
            extends RuntimeException {
        public DependencyBusyException(String msg) {
            super(msg);
        }
    }
}
```

This shows **bounded concurrency + bounded permit wait**. It **does not bound operation execution time**; still configure HTTP client/downstream timeouts. If remaining request deadline is under 50 ms, shrink the permit wait to match remaining budget.

If `tryAcquire` throws `InterruptedException`, handle interruption cleanly per API contract and never release a permit that was never acquired. Track available permits, active calls, rejections, wait durations, and downstream outcomes.

## 26. Circuit Breakers: Shedding Calls to Already-Failing Downstreams

A **circuit breaker** monitors error/slow-call rates over a window and decides whether new calls should pass through.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error/slow-call threshold exceeded
    OPEN --> HALF_OPEN: Open-wait duration elapsed
    HALF_OPEN --> CLOSED: Probes succeed per policy
    HALF_OPEN --> OPEN: Probe fails
```

States:

| State | Behavior |
|---|---|
| `CLOSED` | Allows calls and records outcomes |
| `OPEN` | Fails fast instead of piling load onto the downstream |
| `HALF_OPEN` | Allows a small number of probe calls to test recovery |

Key parameters to design:

- Failure-rate and slow-call-rate thresholds.
- Count-based or time-based sliding window.
- Minimum number of calls before evaluating rates.
- Open-state wait duration and half-open probe count.
- Which HTTP/network exceptions count as failures.
- Breaker state-transition/rejection metrics and fallback behavior.

**A circuit breaker does not cancel in-flight calls automatically** and should not treat every HTTP 4xx as a system outage. Tripping on tiny sample sizes during low traffic causes flapping; size windows, minimum calls, and alerts appropriately.

## 27. Fallbacks Must Preserve Business Semantics

When a dependency slows or its breaker is `OPEN`, certain paths can serve a safe fallback:

- Recommendations: return a curated default list.
- Catalog reads: serve slightly stale cached entries within TTL and flag freshness.
- Non-critical features: omit personalization while keeping core pages working.
- Notifications: enqueue onto a bounded durable queue instead of sending synchronously.

Fallbacks that are **unsafe** if applied carelessly:

- Payments: returning "success" when the downstream times out.
- Inventory: treating no response as "in stock".
- Authentication: allowing login when the Identity Provider errors out.
- Authorization: skipping permission checks because the authz service is slow.
- Money transfers: retrying transaction creation without idempotency/reconciliation.

Fallbacks belong to **business and security contracts**, never `catch (Exception) { return defaultValue; }`.

## 28. Timeouts Do Not Guarantee Cancelled Downstream Work

One of the most dangerous misconceptions:

> "The client timed out, so the downstream stopped processing."

In reality:

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant P as Payment service
    C->>T: POST /payments
    T->>P: Create payment
    P->>P: Commit payment
    Note over T: Request deadline exceeded
    T-->>C: Timeout/error or connection closed
    P-->>T: Late success / socket already closed
```

The client saw a timeout, yet the payment **may have committed**. Controls across layers:

1. Cancel I/O when the client API supports it.
2. Enforce server-side deadlines in downstreams so tasks do not run indefinitely.
3. Never hold transaction locks unboundedly.
4. Design idempotency keys and "pending/unknown" states with reconciliation where required.
5. Never write a response twice if the request already completed or the client disconnected.
6. Clean up connections, tasks, and executors after timeouts.
7. Before retrying, verify commit state via a reliable business protocol.

Even when calling `Future.cancel(true)`, a blocking operation may **ignore interrupts** depending on the driver/library. Cancellation is a request, not a guarantee that side effects never happened.

## 29. Capacity Math Across Threads, Pools, and Dependencies

If Tomcat has `maxThreads=200`, Hikari pool `maximumPoolSize=20`, and an HTTP client allows 50 in-flight calls to one service, effective concurrency varies per request path.

Example:

```text
Tomcat worker pool           200 threads
JDBC pool                     20 connections
Payment HTTP concurrency      50 calls
Recommendation concurrency    10 calls
```

A JDBC-only request stalls at pool size 20 long before Tomcat uses 200 threads. A Recommendation call gets shed by its bulkhead at 10, shielding other APIs' resources.

With 4 Tomcat nodes each configured for 20 DB connections, the DB sees ~80 connections from that pool alone, excluding other services. Raising each node to 100 "to stop timeouts" could throw 400 connections at the DB and make query latency much worse.

**Capacity planning spans the entire system**, including downstream rate limits, LB retries, queue depths, JVM heap, thread stack memory, and database `max_connections`.

## 30. Reverse Proxy Timeouts: Nginx Does Not Control SQL in Tomcat

Suppose Nginx sits in front of a Tomcat HTTP Connector:

```nginx
upstream tomcat_app {
    server 127.0.0.1:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location / {
        proxy_pass http://tomcat_app;
        proxy_http_version 1.1;
        proxy_set_header Host app.example.test;

        proxy_connect_timeout 2s;
        proxy_send_timeout 5s;
        proxy_read_timeout 2s;
    }
}
```

**Correct interpretation:**

- `proxy_connect_timeout` bounds establishing the connection to upstream.
- `proxy_send_timeout` bounds time between consecutive request writes to upstream, not necessarily total upload duration.
- `proxy_read_timeout` bounds time between consecutive response reads from upstream, **not total response time**. If the backend drips bytes steadily, the connection can stay open far beyond 2 seconds.
- TLS here terminates at Nginx; the Nginx → Tomcat hop uses HTTP over loopback.
- Tomcat can keep processing the HTTP request after Nginx times out unless the app/downstream enforces deadlines and cancellation.

This example shows **illustrative topology only**; it omits full TLS hardening, rate limits, and forwarded-header sanitization. Align proxy timeouts **with** application deadlines and verify behavior when backends disconnect.

## 31. Distinguishing 502, 503, 504, and 429 in Slow Scenarios

| Status | Typical interpretation | Example |
|---|---|---|
| **502 Bad Gateway** | Proxy received invalid/failed upstream response | Tomcat reset connection, upstream protocol error |
| **503 Service Unavailable** | Service temporarily unable to handle requests | Bulkhead full, server draining, breaker `OPEN` |
| **504 Gateway Timeout** | Gateway/proxy received no timely response from upstream | Nginx timed out waiting on Tomcat |
| **429 Too Many Requests** | Client rate-limited per policy | User/API key exceeded quota |
| **408 Request Timeout** | Server did not receive full client request in time | Slow client / request input timeout |

A Servlet acting as a downstream gateway may pick response codes per API contract; there is no rigid rule that "every downstream timeout = 504" across all apps. When a reverse proxy emits the status itself, Tomcat's access log may contain no matching entry.

Return consistent error payloads without leaking internal hostnames or stack traces, logging `error.type` and correlation IDs. When sending `Retry-After`, base it on real recovery expectations to prevent synchronized retry waves.

## 32. RED/USE Monitoring: Know Where Requests Are Waiting

A slow-dependency diagnostic dashboard spans multiple layers:

| Group | Metrics to watch | What it reveals |
|---|---|---|
| HTTP RED | Request rate, 5xx ratio, p95/p99 latency | User impact |
| Tomcat threads | Busy/current/max threads, executor queue | Servlet worker saturation |
| Tomcat connections | Current/active connections, rejections/backlog | Socket buildup |
| JVM | CPU, heap, GC pauses, live threads, FDs | Container resource exhaustion |
| JDBC pool | Active, idle, pending, borrow timeouts | Connection pool contention |
| HTTP client | Pending acquire, in-flight, connect/read timeouts | Slow or down remote APIs |
| Resilience | Retry attempts, bulkhead rejects, breaker open duration | Protective mechanisms firing |
| Database | Query/lock latency, active transactions, max connections | Root cause inside DB |
| Proxy | 502/503/504, upstream response time, retries | Edge-visible failures |

Typical pattern:

```text
http p95 latency ↑
Tomcat busy threads ↑
CPU relatively low
JDBC pool pending ↑
DB lock wait ↑
```

This combination points to requests **waiting on I/O or locks** rather than scarce CPU. Raising JVM CPU limits or `maxThreads` rarely helps; inspect transactions/SQL/locks and pool sizing instead.

## 33. Mapping Timeouts to Diagnostic Metrics and Structured Logs

A bare `java.net.SocketTimeoutException` is hard to investigate without knowing which operation, which dependency, which timeout type, and how much request budget remained.

Emit structured logs:

```json
{
  "timestamp": "2026-11-28T08:10:12.345Z",
  "level": "WARN",
  "service": "orders-web",
  "request_id": "req-71a9",
  "dependency": "payment",
  "operation": "create-payment",
  "failure_type": "response_timeout",
  "duration_ms": 405,
  "budget_remaining_ms": 120,
  "retry_attempt": 1,
  "breaker_state": "CLOSED"
}
```

Values are examples; never log credentials, tokens, sensitive request bodies, SQL parameters, or secret-bearing URLs.

Metric tags must stay **low-cardinality**:

- `dependency=payment`.
- `operation=create_payment`.
- `outcome=timeout/error/success/rejected`.
- `timeout_type=connect/read/pool/query/deadline`.

Never use request IDs, order IDs, full URLs, user emails, or exception messages as metric tags. High-detail identifiers belong in access-controlled logs and traces with appropriate retention.

## 34. Tracing: Identifying Which Step Exhausted the Deadline

Distributed tracing breaks a 1-second request into spans:

```text
HTTP POST /orders                     1000 ms budget
  ├─ authentication                   35 ms
  ├─ JDBC pool borrow                 90 ms
  ├─ SQL stock reservation           180 ms
  ├─ HTTP payment call               410 ms  ← near timeout
  └─ serialization / response         45 ms

Total observed: 760 ms
Remaining ≈ 240 ms
```

In failure traces, spans record outcomes such as `DEADLINE_EXCEEDED`, `timeout`, or exception types per tracing library. Because tracing is often sampled, not every failing request is recorded in full.

Key practices:

- Propagate **trace context** cleanly without capturing sensitive headers.
- Span completion does not prove downstream side effects rolled back.
- Separate connection-pool borrow spans from SQL execution spans where possible.
- In async Servlets/reactive code, propagate context across executors/callbacks properly.
- Clocks across hosts can skew; local span durations are usually more trustworthy than subtracting timestamps across JVMs.

Tracing complements metrics and logs—it does not replace timeout policies.

## 35. Failure Mode: Client Times Out While Tomcat Keeps Working

A common sequence:

1. Client sets a 2-second timeout.
2. Reverse proxy waits up to 5 seconds.
3. Tomcat calls a downstream with no overall deadline.
4. Client gives up after 2 seconds.
5. Tomcat holds the worker and connection for many more seconds.
6. Client retries, piling extra work onto Tomcat.
7. Connection pools or bulkheads exhaust.

Mitigations:

- Set an **application deadline aligned with and shorter than client SLAs**.
- Use client-side cancellation where supported.
- Propagate cancellation to active downstream steps.
- Check `response.isCommitted()` and lifecycle state before writing output.
- Prevent duplicate side effects with idempotency.
- Monitor `client disconnects`, request age, and work continuing past deadlines.
- Bound concurrency and queues, failing fast when remaining budget is insufficient.

Do not offload all timeout responsibility onto the reverse proxy. A proxy closing its socket does not automatically stop a Java thread waiting on the database.

## 36. Failure Mode: Request Times Out While Database Still Holds Locks

Example:

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant P as JDBC pool
    participant D as Database
    C->>T: POST /orders
    T->>P: getConnection()
    P-->>T: Connection
    T->>D: UPDATE inventory (acquires lock)
    D->>D: Wait on lock / slow query
    Note over T: App deadline expires
    T-->>C: Timeout response
    D-->>T: Late result / cancel arrives
```

If connections/transactions are not closed and rolled back, other requests block behind those locks.

Defenses:

1. Use `try-with-resources` so Connections always return to the pool.
2. Ensure transaction managers roll back on exceptions and timeouts.
3. Configure database-side lock and statement timeouts.
4. Monitor active DB transactions, locks, wait events, and pending pool borrows.
5. Keep network calls out of long DB transactions where architecture allows.
6. Distinguish post-cancel `SQLException`s from committed business states.
7. Rehearse DB restarts/slow queries in staging; never inject intentional locks in production.

A JDBC query timeout **does not replace** a transaction deadline or DB-side lock timeout; each layer has distinct responsibilities.

## 37. Failure Mode: Retry Storm After a Brief Outage

Suppose 1,000 clients receive 503 simultaneously and retry right away. If each client retries three times with zero delay, the dependency gets hit with 3,000 calls in a tiny burst—right as it tries to recover.

```text
T=0s:  1000 client requests
T=1s:  1000 simultaneous retries
T=2s:  1000 simultaneous retries
       → prolonged overload
```

Defenses:

- Exponential backoff with jitter in clients/SDKs.
- Controlled retry budgets and max attempts.
- Avoid retrying the same operation independently at proxy, service A/B, and SDK layers.
- Per-user/service rate limits, bulkheads, and circuit breakers.
- Prefer gradual recovery probes (half-open) before reopening full traffic.
- When distributing work, use bounded queues, DLQs, and idempotent consumers.
- Monitor `retry_attempts_total`, `request_attempts_per_original_request`, and downstream saturation.

Where business rules allow, returning an async acceptance with a job ID is safer than holding an HTTP request open for 30 seconds awaiting side effects.

## 38. When to Use `202 Accepted` and Async Processing

Tasks inherently taking many seconds or minutes—large report exports, bulk emails, batch computation—easily exceed client, proxy, and Tomcat HTTP timeouts if handled synchronously.

Alternative pattern:

```mermaid
flowchart LR
    CLIENT["Client"]
    API["Tomcat API"]
    QUEUE["Durable bounded work queue"]
    WORKER["Background worker"]
    STORE["Job status store"]
    CLIENT -->|"POST /exports"| API
    API -->|"202 + jobId"| CLIENT
    API --> QUEUE --> WORKER --> STORE
    CLIENT -->|"GET /exports/{id}"| API
    API --> STORE
```

Design requirements:

- Return `202 Accepted` only after the job is **durably accepted**, not merely pushed to an unbounded in-memory queue.
- Include job ID, status, expiration, authorization checks, and idempotency.
- Bound queue capacity with retry/backoff policies and DLQs.
- Give workers their own downstream timeouts/deadlines.
- Never leak another tenant's job results.
- Support cancellation/reconciliation appropriate to the job semantics.

This is not a default pattern for synchronous read APIs expecting immediate responses; choose based on UX and business contracts.

## 39. Controlled Load Testing: Measuring Waits and Saturation

To validate timeout policies, test **normal latency**, **slow dependencies**, **hard failures**, and **recovery**.

Test matrix:

| Scenario | Staging simulation | What to observe |
|---|---|---|
| Normal | Dependency p95 at baseline | Throughput, latency, pool idle |
| Slow response | Inject 300–2000 ms delay | p95, timeout ratio, busy threads |
| Hard timeout | Dependency stops responding within deadline | Fail-fast behavior, cleanup, breaker |
| Connection refused | Upstream port not listening | Connect errors and retries |
| DNS fail | Service name unresolvable | DNS/connect failure semantics |
| Pool exhausted | Tight concurrency cap in staging | Borrow waits, rejections |
| DB lock | Test transaction holds controlled lock | Query timeout/rollback |
| Burst | Brief RPS surge | Bounded queues/load shedding |
| Proxy timeout | Upstream delay exceeds proxy policy | HTTP 504, backend cancellation |
| Client disconnect | Client closes socket while waiting | Work cleanup and logging |
| Recovery | Remove injected fault | Circuit breaker `HALF_OPEN` → `CLOSED` |

Never run DB locks, network chaos, mass timeouts, or heavy load tests against production or shared environments without explicit approval and rollback plans.

## 40. SLO Metrics and Threshold Selection

An engineering team might define SLOs such as:

```text
99% of GET /catalog complete under 500 ms over 30 days
99.5% of POST /orders receive valid responses under 1200 ms
5xx ratio below 0.5% over the evaluation window
```

These are **illustrative SLOs** only. Real targets must reflect user expectations, network limits, dependency latencies, and business contracts.

Distinguish:

- **Latency SLO:** measures user experience at a defined point, usually edge/client.
- **Dependency timeout:** an internal engineering control inside a request.
- **Availability:** can still degrade if the server returns 200 with missing or wrong data.
- **Error budget:** governs acceptable risk for changes, not "permission to ignore" errors.
- **Apdex/p95/p99:** behave differently; p99 grows noisy in small sample windows.

Alert on user impact and sustained trends rather than paging on a single `SocketTimeoutException` during occasional downstream blips.

## 41. Production Investigation Runbook When Downstreams Slow Down

When 504 rates and latencies rise:

1. **Confirm impact:** affected routes, customers/tenants, start time, regions/instances.
2. **Identify the failing layer:** client, LB, Nginx, Tomcat, or dependency.
3. **Compare timings:** proxy upstream duration, HTTP p95, JDBC/HTTP client durations, and request deadlines.
4. **Check saturation:** Tomcat busy threads, current connections, executor queues, heap/GC, file descriptors.
5. **Check pools:** JDBC active/pending, HTTP pending acquires, bulkhead rejects.
6. **Check downstreams:** error/timeout rates, DB query/lock waits, saturation, and recent changes.
7. **Evaluate retries:** attempts/request, retry storms, circuit breaker states, rate limiting.
8. **Check cancellation:** when clients time out, are backend threads/transactions still held?
9. **Mitigate impact:** load-shed, enable approved fallbacks, disable non-critical features, drain nodes, or roll back deployments where appropriate.
10. **Preserve evidence:** structured logs, correlation IDs, controlled thread dumps/metrics; never log credentials.
11. **Verify recovery:** latency/5xx drop, queues drain, pools stabilize, breakers close cleanly.
12. **Postmortem:** fix timeout budgets, queues, SQL, or resilience policies; add alerts and regression tests.

**Never blindly raise all timeouts and `maxThreads` mid-incident** without locating the bottleneck. Longer timeouts hold resources longer and extend the outage.

## 42. Symptom-Based Troubleshooting

| Symptom | Possible cause | Diagnostic direction |
|---|---|---|
| Proxy returns 504 after exactly 60s | `proxy_read_timeout`/LB timeout or default | Proxy logs, inter-read gaps, backend duration |
| Tomcat responds very slowly yet CPU is low | Requests waiting on I/O, locks, or connections | Thread dumps, JDBC pending, downstream latency |
| Raising `connectionTimeout` does not fix slow requests | Attribute only governs one HTTP read phase | Configure timeouts in app and downstreams |
| Hikari reports connection borrow timeouts | Pool exhausted, slow DB, or leaks | Active/pending/max, slow SQL, transactions |
| JDBC `setQueryTimeout` set yet queries still run long | Driver cancellation not instant, lock/network semantics | DB query/statement timeout, driver docs |
| HTTP client connect timeouts rarely appear | Reused connections; failures are read or pool acquire | Pool metrics, request/response timeouts |
| Servlet async returns 504 while task keeps running | Cancellation not propagated | Async lifecycle, future cancel, client API |
| 502s when dependency restarts | Upstream connection reset / invalid response | Proxy logs, backend health, keepalive |
| 503s after bulkhead fills | Admission control protecting capacity | Rejected/in-flight metrics and SLOs |
| 429s climb alongside client retries | Rate limit and retry policy mismatch | `Retry-After`, jitter, budget |
| DB locks persist after client leaves | Transaction not rolled back/cancelled properly | Active DB sessions, JDBC lifecycle |
| p95 rises after raising `maxThreads` | Downstream hit with more concurrent load | Pool/DB metrics and throughput |
| Circuit breaker flaps `OPEN`/`CLOSED` | Window/sample too small or aggressive probes | Window size, minimum calls, half-open settings |
| Duplicate payment after timeout | Retrying non-idempotent operation | Idempotency keys, reconciliation |
| Only one Tomcat node is slow | Pool config drift, GC, connection leak, skewed routing | Per-node dashboards, recent deploys |
| Entire cluster slows during DB blip | Missing bulkheads/fail-fast, retry storm | Thread/pool states, dependency errors |
| Access log shows 200 yet users report errors | Client timed out before backend finished | Edge/client logs, request duration |
| Configured timeout has no effect | Wrong library/config scope or unit | Runtime config, active HTTP client factory |

One symptom can have multiple causes. Never rely solely on HTTP status codes to infer where a request failed; correlate request IDs, spans, and logs across layers.

## 43. Hands-On Exercise: Diagnosing a Slow Dependency on Staging Tomcat

**Objective:** prove timeouts are enforced at each proper layer, concurrency is bounded, and requests do not hoard resources when a dependency slows down.

### Preparation

- A staging Servlet/Spring Boot app running on Tomcat.
- A mock dependency configurable to respond in 50 ms, 500 ms, 3 seconds, or hang per test case.
- A demo `/pricing` API calling the dependency via a timeout-configured HTTP client.
- If needed, a staging PostgreSQL/DB or fake DB simulating pool waits.
- Dashboards for HTTP p95, Tomcat busy threads, HTTP client timeouts, and bulkhead state.
- A staging proxy with its own timeouts, keeping the backend private.
- Authorization to run load tests within the staging scope.

### Execution

1. Call the fast 50 ms dependency and record baseline response times and error rates.
2. Set HTTP connect and request timeouts in the client; verify effective values.
3. Inject a 3-second delay, hit Tomcat, and confirm fail-fast before the app deadline.
4. Compare edge, Tomcat, and downstream logs/statuses to see which layer enforced the timeout.
5. Send a slow HTTP/1.1 request line to Tomcat to distinguish `connectionTimeout` from business timeouts (inside an authorized lab).
6. Ramp concurrent traffic and watch busy threads and pool saturation.
7. Set a small semaphore bulkhead and confirm excess requests fail cleanly.
8. Enable a staging circuit breaker with suitable thresholds; observe `CLOSED` → `OPEN` → `HALF_OPEN` → `CLOSED`.
9. Enable retries with a small budget and measure attempts/request; add jitter to avoid synchronized bursts.
10. Disconnect a client before deadline and observe backend cancellation/cleanup.
11. Trigger a late downstream response; verify no double response writes and no duplicate side effects.
12. Simulate JDBC pool waits/slow queries and separate acquisition timeouts from query timeouts.
13. Restore the dependency, measure queue drain time, and verify return to baseline.
14. Confirm logs leak no tokens/credentials and metrics avoid dynamic request IDs as tags.
15. Restore pre-lab configs and archive a report of timeout values, request paths, and results.

### Expected Results

- Slow requests fail within a **defined budget** rather than hanging indefinitely.
- Resources remain bounded and queues do not grow uncontrollably.
- Bulkheads/circuit breakers shed load deliberately and recover per policy.
- Non-idempotent calls are never retried into duplicate side effects.
- Proxy timeouts, query timeouts, and Connector timeouts are clearly distinguished.
- Bottlenecks can be pinpointed via metrics/traces/logs in a single investigation.

## 44. Production Checklist: Timeouts and Slow-Dependency Protection

- [ ] Mapped the request path: client → proxy → Tomcat → DB/HTTP dependencies.
- [ ] Separated connect, read, pool acquire, SQL, transaction, Servlet async, and overall deadlines.
- [ ] Not treating Tomcat `connectionTimeout` as an overall Servlet processing limit.
- [ ] Enforced SLO-aligned application deadlines and per-step remaining budgets.
- [ ] Outer and inner timeouts align, leaving margin for controlled error responses.
- [ ] HTTP clients enforce connect/request/read/pool-wait settings matching the actual library.
- [ ] JDBC pools enforce acquisition limits, max pool sizes, and query/transaction timeouts.
- [ ] Avoided holding DB transactions open across slow external HTTP calls wherever possible.
- [ ] Configured DB-side statement/lock/idle timeouts where supported and needed.
- [ ] All connections/statements closed cleanly; rollback and cancellation behavior verified.
- [ ] Servlet async spawns no unbounded threads/queues; `AsyncContext` timeout is not mistaken for downstream cancellation.
- [ ] Bounded concurrency and pending queues; expired requests shed early.
- [ ] Bulkheads isolate dependencies or workloads with differing reliability/capacity.
- [ ] Circuit breakers have sensible failure/slow thresholds, minimum samples, and half-open probes.
- [ ] Retries enforce max attempts, exponential backoff + jitter, and global retry budgets.
- [ ] Non-idempotent writes are never retried when commit status is ambiguous.
- [ ] Fallbacks respect business/security contracts—no "fake success" for auth or payments.
- [ ] Rate limits/load shedding return proper status codes and `Retry-After` where helpful.
- [ ] Proxy timeouts and Tomcat response handling tested together.
- [ ] Request timeouts/cancellations are not mistaken for rolled-back downstream side effects.
- [ ] Monitoring covers HTTP RED, Tomcat workers/connections, JDBC/HTTP pools, retries, breakers, and queues.
- [ ] Metric tags stay low-cardinality; logs/traces carry request IDs without secrets.
- [ ] Capacity analyzed cluster-wide, not just per Tomcat node.
- [ ] Tested slow dependencies, connect failures, DB locks, pool exhaustion, client disconnects, and recovery.
- [ ] Have canary/rollback plans and runbooks for rising latency/5xx/504s.
- [ ] Timeout/resilience changes reviewed as SLO- and correctness-critical changes.
- [ ] Test results prove the system **fails fast under control** rather than merely waiting longer.

**Effective timeouts form an end-to-end time budget, not a single number in `server.xml`.** When dependencies slow down, Tomcat must limit how long requests wait, how many threads/connections can be tied up, what work can be cancelled, which retries risk duplicate side effects, and when to fail fast. Combining **deadlines, layer-accurate timeouts, bounded concurrency, bulkheads, circuit breakers, idempotent retries, and resource observability** stops a DB or API slowdown from taking down the entire servlet container and keeps healthy features serving.
