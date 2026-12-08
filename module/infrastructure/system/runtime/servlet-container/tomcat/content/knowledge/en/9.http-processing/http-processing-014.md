# Distinguishing Connector Timeouts from Business Timeouts

Tomcat enforces multiple timeouts at different stages of an HTTP connection. Some cap how long it waits for a request line, upload data, or the next request on a keep-alive connection. Others govern the lifecycle of asynchronous requests. Meanwhile, waiting for a database connection, running a SQL statement, calling an external API, or completing a business workflow belongs to the application and its dependencies.

These timeouts are not interchangeable. For instance, an HTTP Connector's `connectionTimeout` does not cap total execution time of `doGet()`; an `AsyncContext` timeout does not automatically cancel a running SQL query; and a reverse proxy timeout can close the client connection while Tomcat continues working. To avoid hanging requests and resource exhaustion, bind each timeout to its exact stage and coordinate them with a bounded business deadline.

## 1. A Timeout Caps One Specific Wait

### 1.1. A Request Moves Through Multiple Stages

An HTTP request typically progresses through these stages:

1. Client opens a TCP connection to the load balancer, reverse proxy, or Tomcat.
2. Tomcat accepts the connection and waits for the request line and initial HTTP input.
3. Client sends request headers and body.
4. Tomcat dispatches the request to Filters/Servlets.
5. Application executes business logic, potentially waiting on queues, databases, HTTP APIs, or other systems.
6. Application produces a response; Tomcat transmits bytes to the client.
7. If the connection stays open, Tomcat waits for the next request on the keep-alive connection.

Each stage can need its own timeout. A long-lived TCP connection does not automatically mean a Servlet is running slowly; a slow Servlet does not necessarily mean the Connector is stalled waiting on network input.

```mermaid
flowchart TD
    A[Client connect] --> B[Tomcat accept socket]
    B --> C[Wait for request line / HTTP input<br/>Connector connectionTimeout]
    C --> D[Read request body<br/>connectionTimeout or connectionUploadTimeout]
    D --> E[Filter and Servlet]
    E --> F[Business deadline]
    F --> G[Database / downstream HTTP<br/>pool, query, connect, response timeout]
    G --> H[Build and write response]
    H --> I{Keep connection?}
    I -->|Yes| J[Wait for next request<br/>keepAliveTimeout]
    I -->|No| K[Close connection]
    J --> C
```

This diagram illustrates HTTP/1.1 conceptually. HTTP/2 multiplexes streams and frames over a single connection, so keep-alive and idle timeouts apply at the connection or stream level per protocol documentation.

### 1.2. Technical Timeouts vs Business Timeouts

**Technical timeouts** bound a specific infrastructure wait, such as waiting on a socket, a connection pool, or an HTTP response. **Business timeouts** bound the total wall-clock time a use case may spend delivering a result per product requirements.

For example, an order-creation workflow might have an 8-second deadline. Within those 8 seconds, the application might allocate at most 1 second to acquire a database connection, 3 seconds for SQL, 2 seconds for a payment API call, and the rest for processing and writing the response. Each step needs a timeout no larger than the remaining budget. Setting a 30-second Connector timeout does not stop the workflow from exceeding 8 seconds.

### 1.3. Timeouts Do Not Automatically Cancel Work

A timeout may only perform one of the following:

- Stop waiting on an operation and return an error to the caller.
- Close a socket or connection.
- Invoke a timeout callback.
- Flag an async request as timed out.
- Request that a driver or client cancel work if supported by its API.

A timeout at one tier does not automatically stop work below it. For instance, a reverse proxy can return 504 to the client while a database query continues executing; `AsyncContext` can invoke `onTimeout()` while a background worker thread keeps running. Design cancellation, deadline propagation, and cleanup explicitly across dependencies.

## 2. Key Tomcat HTTP Connector Timeouts

### 2.1. `connectionTimeout`

`connectionTimeout` sets the number of milliseconds the Connector waits after accepting a connection for the request URI line to arrive. In Tomcat 11, the Configuration Reference lists a default of 60,000 ms (60 seconds), whereas the default `server.xml` shipped with Tomcat configures 20,000 ms (20 seconds). Always verify the active configuration on your running instance.

Example:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
```

Key facts:

- It governs the HTTP input wait stage after the socket is accepted.
- It is not a client TCP connect timeout; TCP connect timeouts are configured on the client or network stack.
- It is not an overall execution limit for a Servlet/`service` method.
- Setting `-1` disables this timeout, which can let connections sit indefinitely if clients never send data.

Do not describe `connectionTimeout` as "maximum duration for a request". It governs only the Connector's connection/input read stage.

### 2.2. `keepAliveTimeout`

With HTTP/1.1 keep-alive, Tomcat can hold a TCP connection open after finishing a request so the client can send another request. `keepAliveTimeout` specifies how long the Connector waits for the next HTTP request before closing the socket. If unset, it defaults to `connectionTimeout`.

Example:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="10000"
    maxKeepAliveRequests="100" />
```

`keepAliveTimeout` bounds the idle gap between requests on a reused connection. It does not cap the execution time of an in-flight request. Too low a value forces clients into frequent TCP/TLS handshakes; too high a value ties up connection slots and resources with idle sockets.

In HTTP/2, `keepAliveTimeout` applies to HTTP/2 connection/frame and stream semantics. Do not copy HTTP/1.1 assumptions into HTTP/2 without reading the HTTP/2 Upgrade Protocol Configuration for your Tomcat version.

### 2.3. `connectionUploadTimeout` and `disableUploadTimeout`

Tomcat supports a separate, typically longer timeout while uploading request bodies. Two attributes work together:

- `connectionUploadTimeout`: timeout in milliseconds while data upload is in progress; Tomcat 11 documentation lists a default of 300,000 ms (300 seconds).
- `disableUploadTimeout`: when `true` (the default), the separate upload timeout is disabled and `connectionTimeout` continues to apply. Only when set to `false` does `connectionUploadTimeout` take effect during uploads.

Example:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    disableUploadTimeout="false"
    connectionUploadTimeout="120000" />
```

Here Tomcat waits 20 seconds for the request line and uses 120 seconds when reading upload data. This is a configuration illustration, not a universal recommendation for all endpoints.

Upload timeout does not cap post-upload business processing. Once the body arrives, virus scanning, writing to object storage, updating databases, or downstream calls still need their own business timeouts. For very large uploads, combine size caps, minimum transfer rates, edge/proxy upload durations, and abort policies.

### 2.4. `asyncTimeout`

`asyncTimeout` sets the default timeout for asynchronous Servlet requests. Tomcat 11 lists a default of 30,000 ms (30 seconds), matching the Servlet specification default.

Example:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    asyncTimeout="30000" />
```

Applications can override this per `AsyncContext` via `setTimeout()`:

```java
AsyncContext async = request.startAsync();
async.setTimeout(15_000); // 15 seconds for this async cycle
```

Per the Servlet API, a timeout of `0` or a negative value disables timeout on that `AsyncContext`. If `setTimeout()` is not called, the container applies the default readable via `getTimeout()`.

`asyncTimeout` governs only asynchronous processing lifecycles. It does not impose a blanket limit on synchronous Servlets inside `doGet()`/`doPost()`, nor does it automatically apply JDBC query timeouts.

### 2.5. Summary Table of Connector Timeouts

| Attribute | Stage | Default per Tomcat 11 docs | What it does NOT limit |
|---|---|---:|---|
| `connectionTimeout` | Wait for request URI line after accept; also applies to body if upload timeout is disabled | 60,000 ms in API reference; sample `server.xml` sets 20,000 ms | Does not limit total Servlet/business execution time |
| `keepAliveTimeout` | Wait for next request on an HTTP/1.1 keep-alive connection | Inherits `connectionTimeout` if unset | Does not limit the currently executing request |
| `connectionUploadTimeout` | Reading upload data when `disableUploadTimeout=false` | 300,000 ms | Does not limit post-upload processing or business deadlines |
| `disableUploadTimeout` | Controls whether a separate upload timeout is used | `true` | `true` means `connectionUploadTimeout` is not used |
| `asyncTimeout` | Async Servlet requests | 30,000 ms | Does not cancel JDBC/HTTP calls running on workers |

Defaults can vary across Tomcat releases or distribution config files. Always inspect your active `server.xml`, runtime effective config, and version-specific Configuration Reference.

## 3. Business Timeouts Belong to the Application

### 3.1. Defining Use-Case Deadlines

A business deadline is the latest point in time an operation is allowed to finish. Examples:

- Product search: max 2 seconds.
- Order creation: max 8 seconds.
- Synchronous payment confirmation: max 12 seconds.
- Large report export: offload to an async background job instead of holding an HTTP request open for minutes.

Base deadlines on product SLAs/SLOs, client expectations, normal latencies, and dependency capacities—never treat Tomcat's default Connector timeouts as business SLAs.

### 3.2. Use Absolute Deadlines Instead of Adding Per-Layer Timeouts

If three layers each enforce a 10-second timeout independently, a single request can stretch to nearly 30 seconds, blowing past the overall deadline.

Instead, compute a single deadline and pass the remaining budget down to each downstream step:

```java
long deadlineNanos = System.nanoTime()
        + TimeUnit.SECONDS.toNanos(8);

long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Business deadline exceeded");
}

long remainingMillis = Math.max(
        1,
        TimeUnit.NANOSECONDS.toMillis(remainingNanos));

// Pass remainingMillis to HTTP client, queue, or downstream service.
```

Use `System.nanoTime()` for elapsed-time math because it is monotonic and unaffected by wall-clock adjustments. Never use `System.currentTimeMillis()` to measure elapsed durations for internal timeouts. When propagating deadlines across services, transmit either a remaining budget or synchronized deadline per protocol, and convert to a local monotonic deadline on entry.

### 3.3. Distinguishing Database Timeouts

When using JDBC/DataSource, distinguish at least:

- **Connection acquisition timeout:** time spent waiting to borrow a connection from the pool, configured on the pool (e.g., `maxWaitMillis`/`maxWait` depending on pool and version).
- **Connection/login timeout:** time spent by the driver opening a physical database connection (`DriverManager.setLoginTimeout()` or pool/driver properties).
- **Query timeout:** max execution time for a SQL statement, configured in seconds via `Statement.setQueryTimeout(int)`.
- **Transaction timeout:** overall transaction cap enforced by a transaction manager, framework, or database.
- **Socket/network timeout:** read wait cap on the database socket via driver or network properties.

Query timeout example:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "select status from orders where id = ?")) {

    statement.setString(1, orderId);
    statement.setQueryTimeout(5); // seconds

    try (ResultSet resultSet = statement.executeQuery()) {
        // Read results
    }
}
```

`setQueryTimeout(5)` does not cap how long `dataSource.getConnection()` blocks. The connection pool needs its own timeout. Statement cancellation reliability and timeout granularity vary by JDBC driver and database; test with your real driver and verify queries actually abort on timeout.

### 3.4. Distinguishing HTTP Client Timeouts

When a Servlet calls an external API, separate:

- Connect timeout: time limit to complete TCP/TLS handshake to upstream.
- Request/response timeout: time limit waiting for a complete response for one request.
- Read timeout: idle gap limit between bytes/chunks in some HTTP client APIs.
- Overall business deadline: cap covering the entire call sequence including retries.

Java `HttpClient` example:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example.internal/items/42"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString());
```

This sets a 2-second connect timeout and a 5-second request timeout. Calling synchronous `send()` still blocks the calling thread until completion or timeout; configuring a timeout does not make the call asynchronous. With `sendAsync()`, callers get a `CompletableFuture`, though you still need deadlines, cancellation, and concurrency limits.

### 3.5. Queue and Executor Timeouts

A task can wait in an executor queue before ever starting execution. With unbounded queues or tasks lacking deadlines, a request may already have expired at the proxy yet still sit in queue and execute pointlessly later.

Best practices:

- Use bounded queues.
- Record enqueue timestamps.
- Check remaining budget before starting task execution.
- Drop already-expired tasks when results are no longer useful.
- Use explicit rejection policies to shed load gracefully.
- Cancel tasks when clients disconnect or async requests expire, if cancellation is supported.

Never implement timeouts with `Thread.sleep()` or busy-wait loops. Use proper library timeout APIs, schedulers, or cancellation primitives.

## 4. `AsyncContext` Timeout Is Not Business Cancellation

### 4.1. When Does AsyncContext Start Counting Timeout?

`AsyncContext` is created when `request.startAsync()` is called. The timeout begins once the container-initiated dispatch returns control back to the container. If neither `complete()` nor any `dispatch()` variant is called before expiration, the container triggers a timeout event.

The Servlet API default is 30,000 ms. Read it via `getTimeout()` and adjust it via `setTimeout(long)`.

### 4.2. What Happens When AsyncContext Times Out?

Per Jakarta Servlet API, on async timeout:

1. The container invokes `onTimeout()` on registered `AsyncListener`s.
2. If no listener calls `complete()` or `dispatch()`, the container triggers an error dispatch with status `500 Internal Server Error`.

Applications can return a more specific response inside `onTimeout()`. Even so, timeout notification does not mean the container canceled an active JDBC query or application executor task.

### 4.3. Example: Registering an AsyncListener

```java
AsyncContext async = request.startAsync();
async.setTimeout(10_000);

async.addListener(new AsyncListener() {
    @Override
    public void onTimeout(AsyncEvent event) throws IOException {
        HttpServletResponse response =
                (HttpServletResponse) async.getResponse();

        if (!response.isCommitted()) {
            response.setStatus(HttpServletResponse.SC_GATEWAY_TIMEOUT);
        }

        event.getAsyncContext().complete();
    }

    @Override
    public void onComplete(AsyncEvent event) { }

    @Override
    public void onError(AsyncEvent event) { }

    @Override
    public void onStartAsync(AsyncEvent event) { }
});
```

This illustrates the timeout callback. Real applications must coordinate the listener and active worker using thread-safe state: request task cancellation, prevent the worker from writing after completion, and ensure only one path calls `complete()`. Never let a worker write to the response after the listener has ended the async cycle.

`504 Gateway Timeout` fits endpoints acting as gateways waiting on upstreams. For ordinary business APIs, pick error codes matching your API contract rather than returning 504 blindly for every timeout.

### 4.4. Canceling Tasks When Async Requests Time Out

If using `ExecutorService`, retain the task's `Future<?>` and call `cancel(true)` on async timeout. Keep in mind:

- `cancel(true)` only sets an interrupt; the task must cooperate with interrupts.
- JDBC drivers or HTTP clients might not abort immediately on thread interruption.
- Once a command reaches an external system, caller-side cancellation does not roll back external side effects.
- Configure dependency query timeouts, request timeouts, and native cancellation APIs.

For operations that cannot be safely aborted mid-flight, turn them into durable background jobs with status tracking, idempotency, and polling instead of holding an HTTP request open.

## 5. Reverse Proxy and Client Timeouts

### 5.1. Timeouts at Every Hop

A production request traverses multiple tiers:

```text
Browser / API client
       |
       v
CDN / WAF / Load balancer
       |
       v
Reverse proxy
       |
       v
Tomcat Connector
       |
       v
Servlet / Business service
       |
       +----> Database
       |
       +----> Internal HTTP service
```

Each tier enforces independent timeouts. Clients can time out before the proxy; the proxy can time out before Tomcat; Tomcat can keep processing after the proxy closes the upstream socket; and databases can keep running queries until query timeout or server cancel.

Because of this, inspect logs and metrics across multiple tiers to pinpoint where a timeout happened. A `504` seen by a client does not prove Tomcat's Connector timed out.

### 5.2. Proxy Read Timeout Is Not Necessarily Total Response Deadline

Some reverse proxies define read timeout as the max idle gap between consecutive reads from upstream, rather than total duration from request start to final byte. For example, Nginx's `proxy_read_timeout` resets on each read from the upstream server.

Consequently, a streaming response emitting data periodically can outlive the read timeout value as long as no silent gap exceeds the threshold. To cap total business duration, enforce an explicit deadline in the application or a gateway policy supporting total request deadlines.

Always check vendor documentation for your proxy/load balancer. Terms like `read_timeout`, `response_timeout`, `idle_timeout`, and `request_timeout` carry different meanings across products.

### 5.3. Ordering Timeouts Sensibly

For typical synchronous requests, a helpful guideline is:

- Business deadline < proxy response timeout.
- Proxy timeout ≤ client overall wait timeout, giving the server a chance to emit a controlled error before the client gives up.
- Individual dependency timeouts < remaining business budget at call time.
- `AsyncContext` timeout slightly above the business deadline so the application can handle business timeout and emit a response—or tuned per async policy when listeners handle completion cleanly.

This is not a rigid hierarchy for every workload. Connector timeouts such as `connectionTimeout`, `keepAliveTimeout`, and upload timeout apply outside or ahead of business execution, so they do not sit on the same linear comparison axis.

## 6. Designing End-to-End Timeout Budgets

### 6.1. Example Budget for an Order-Creation API

Suppose product requirements specify a maximum 8-second response time for order creation. Budget allocation might look like:

| Stage | Example timeout/budget | Notes |
|---|---:|---|
| Client wait for response | 12 seconds | Allows extra network transit and clean error rendering |
| Reverse proxy upstream | 10 seconds | Exceeds business deadline so controlled error responses pass through |
| Business deadline | 8 seconds | Overall use-case cap inside the application |
| AsyncContext timeout | 8.5 seconds | Applicable only if truly async; gives listener time to finalize |
| Connection pool wait | 1 second | Prevents requests queuing indefinitely |
| SQL query | Max 3 seconds | Pass remaining budget; never add 3s unconditionally |
| Payment API connect | 1 second | Caps upstream handshake |
| Payment API request | Max 2 seconds or remaining budget | Any retries must fit inside this same budget |

Values illustrate timeout relationships. Real wall-clock duration also includes CPU work, serialization, queuing, network transit, and response writes. Never sum timeouts linearly when steps run in parallel; budget against the overall use-case deadline.

### 6.2. Retries Must Fit Within the Same Deadline

Retries help recover from transient failures, yet granting each attempt a full timeout blows past the deadline.

Poor design:

```text
Business timeout: 8 seconds
Attempt 1: 5 seconds
Attempt 2: 5 seconds
Attempt 3: 5 seconds
Possible total duration: 15 seconds + backoff
```

Better design:

```text
Absolute deadline: T0 + 8 seconds
Attempt 1: uses remaining budget
Backoff: runs only if sufficient budget remains
Attempt 2: uses remaining budget
Deadline reached: stop retrying and return error
```

Retry only idempotent operations or operations guarded by idempotency keys/deduplication. Never blindly retry a payment or order-creation request when you do not know whether the downstream system already committed.

### 6.3. Timeouts and HTTP Status Codes

Choose status codes matching context:

| Code | Typical scenario |
|---|---|
| `408 Request Timeout` | Server did not receive the complete request from the client within allowed time |
| `504 Gateway Timeout` | Gateway/proxy did not receive a timely response from an upstream dependency |
| `503 Service Unavailable` | Service overloaded, shedding load, or dependency temporarily unavailable |
| `500 Internal Server Error` | Unclassified internal failure; avoid using as a catch-all for known timeouts |

Not every timeout inside Tomcat produces a fixed HTTP status automatically. Outcomes depend on which stage timed out, container behavior, application handlers, proxies, and whether the response already committed.

## 7. Controlled Connector Timeout Configuration

### 7.1. HTTP/1.1 Configuration Example

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    disableUploadTimeout="false"
    connectionUploadTimeout="120000"
    asyncTimeout="30000"
    maxThreads="200"
    maxConnections="8192"
    acceptCount="100" />
```

Explanation:

- `connectionTimeout=20000`: waits up to 20s for the request URI line.
- `keepAliveTimeout=15000`: waits up to 15s for the next request on HTTP/1.1 keep-alive.
- `disableUploadTimeout=false`: enables the separate upload timeout.
- `connectionUploadTimeout=120000`: allows 120s for upload data reading.
- `asyncTimeout=30000`: default 30s for `AsyncContext` unless overridden per request.
- `maxThreads`, `maxConnections`, `acceptCount`: concurrency and queue bounds, not business timeouts.

Never copy this into production without evaluating traffic, upload limits, proxy timeouts, downstream capacity, and Tomcat version. Systems without large uploads rarely need a separate upload timeout enabled.

### 7.2. Verifying Active Runtime Configuration

Do not read only `server.xml`; confirm which `CATALINA_BASE` the running Tomcat instance uses, which Connector serves traffic, and whether settings loaded without errors.

Verification methods:

- Check startup logs for invalid attributes or configuration errors.
- Inspect Connector and thread pool state via secured JMX/management interfaces.
- Verify effective configuration in deployment automation / config management.
- Test with a client capable of delaying request lines, upload bodies, and keep-alive idle intervals.
- Measure timings at proxies, access logs, APM, and dependencies to confirm where timeouts fire.

Never expose JMX or Tomcat Manager publicly just to inspect timeouts. Lock down administrative interfaces with network controls and strong authentication.

## 8. Testing and Diagnosing Timeouts

### 8.1. Classifying Symptoms

| Symptom | Where to check first |
|---|---|
| Client opens TCP socket but sends no request line | Connector `connectionTimeout`, network, and client behavior |
| Upload aborts mid-transfer | `disableUploadTimeout`, `connectionUploadTimeout`, proxy upload/read timeout, and payload size |
| Idle connection closes before next request | `keepAliveTimeout`, proxy/client keep-alive policy |
| Synchronous Servlet runs slowly, busy threads climb | Business logic, JDBC/HTTP clients, locks, and dependency timeouts |
| Async request ends around 30 seconds | `asyncTimeout`, `AsyncContext.setTimeout()`, and listeners |
| Proxy returns 504 while Tomcat threads remain busy | Proxy timeout, cancellation propagation, async workers, and downstream queries |
| Database query keeps running after client times out | JDBC query/transaction timeouts and driver/DB cancellation |
| Requests queue long before starting | Executor queue, thread pool, connection pool, and overload shedding |

### 8.2. Using Timestamps and Correlation IDs

When investigating, stitch together events for one request across tiers:

1. Timestamp when client sent the request.
2. Timestamp when proxy received it and forwarded upstream.
3. Tomcat access log entry showing request/status/duration.
4. Application log timestamps for business start and dependency calls.
5. Downstream database/API logs matching correlation ID.
6. Timestamp when client received timeout or response.

Never log tokens, passwords, cookies, or sensitive payloads. Propagate correlation IDs uniformly across tiers and never use them for authentication.

### 8.3. Testing Each Timeout Independently

Build reproducible tests for:

- Client connects and delays sending the request line.
- Client sends headers then drips the upload body slowly.
- Client holds an HTTP/1.1 keep-alive socket idle.
- Synchronous Servlet waits on a mocked slow dependency.
- `AsyncContext` never completes until timeout fires.
- Intentionally slow database query or exhausted connection pool.
- Downstream HTTP service slow to connect or slow to respond.
- Proxy timing out before the application completes.

For every test, record which layer timed out, what status the client saw, Tomcat logs, worker thread state, and whether downstream work actually stopped.

### 8.4. Practical CLI Tools

Tools like `curl` help test and observe client-side timeouts:

```bash
# Send request with overall client time cap
curl --max-time 12 -v http://localhost:8080/orders

# Cap client TCP connect time and total time
curl --connect-timeout 2 --max-time 12 -v http://localhost:8080/orders

# Send large body or stream to test uploads
curl --max-time 120 -v \
  -H "Content-Type: application/octet-stream" \
  --data-binary @large-test.bin \
  http://localhost:8080/upload
```

These `curl` flags enforce client-side timeouts only; they do not configure Tomcat timeouts. Whenever a client times out, verify whether the server halts work or keeps executing.

## 9. Step-by-Step Timeout Design for a Production Endpoint

Consider `/orders/checkout`, which calls a database and a payment service.

**Step 1 — Establish the business SLA.** Product requires checkout to finish within 8 seconds. This becomes the application's business deadline.

**Step 2 — Map all hops.** Document client, CDN/WAF, load balancer, reverse proxy, Tomcat, database, and payment service, recording each tier's current timeouts.

**Step 3 — Review Connector settings.** Check `connectionTimeout`, `keepAliveTimeout`, upload timeouts, and `asyncTimeout`. Never use these as proxies for the checkout deadline.

**Step 4 — Allocate the budget.** Set pool acquisition, SQL query, payment connect/request timeouts, and queue budgets from remaining deadline time, deducting retries from the same deadline.

**Step 5 — Choose sync vs async.** If fast and predictable, use synchronous execution with bounded downstream timeouts. If using `AsyncContext`, configure timeout, listeners, and task cancellation.

**Step 6 — Size proxy and client timeouts.** Give proxies and clients enough margin above the business deadline to receive controlled error payloads. Verify whether proxy timeouts measure idle read gaps or total request duration.

**Step 7 — Failure testing.** Simulate slow databases, slow payment APIs, exhausted pools, and client disconnects. Verify workers, connections, and tasks are freed.

**Step 8 — Production observability.** Track latency percentiles, per-tier timeouts, busy threads, connection pools, retries, 4xx/5xx rates, and orphaned post-request work.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `connectionTimeout` as max Servlet execution time | Business code can still run indefinitely | Enforce business deadlines and dependency timeouts |
| Assuming `connectionUploadTimeout` is active by default | Uploads still use `connectionTimeout` when `disableUploadTimeout=true` | Configure both attributes together and verify Tomcat version |
| Confusing `keepAliveTimeout` with request timeout | Prematurely drops connections or leaks idle sockets | Apply only to idle wait between requests |
| Expecting `asyncTimeout` to cancel JDBC queries | Queries keep running after timeout callback fires | Set explicit query timeouts and cancellation logic |
| Configuring timeouts only at the proxy | Backend keeps working after proxy drops connection | Propagate deadlines and cancellation to app and dependencies |
| Granting full timeout to every retry attempt | Total duration exceeds SLA | Share one deadline across all retry attempts |
| Setting infinite timeouts (`-1` or `0`) arbitrarily | Requests/connections hold resources forever | Set explicit bounds and monitor timeouts |
| Assuming every 504 is a Tomcat timeout | Timeout may be at proxy or downstream dependency | Correlate logs, timestamps, and correlation IDs across tiers |
| Raising timeouts to "fix" slow requests | Threads and connections stay tied up longer, risking exhaustion | Find the bottleneck and align timeouts with SLA |
| Assuming timeouts roll back external operations | External systems may have already committed | Use transactions, idempotency, and reconciliation |

## 11. Key Takeaways

- Each timeout caps one specific stage or wait; no single Connector timeout covers an entire business workflow.
- `connectionTimeout` waits for the request URI line after accept; it is neither a TCP connect timeout nor a max Servlet runtime.
- `keepAliveTimeout` caps idle wait between requests on HTTP/1.1 keep-alive connections.
- `connectionUploadTimeout` applies only when `disableUploadTimeout=false`; `disableUploadTimeout` defaults to `true`.
- `asyncTimeout` is the default timeout for Servlet async requests, defaulting to 30 seconds in Tomcat 11; `AsyncContext.setTimeout(0)` or negative values disable timeout.
- Business deadlines must be enforced in application code, passing remaining budget down to queues, JDBC, HTTP clients, and dependencies.
- `AsyncContext` timeout does not automatically cancel running tasks, queries, or external calls.
- Proxy timeouts can fire before Tomcat stops processing; use cancellation and correlation IDs to track lingering work.
- Retries must operate within the same shared deadline and apply only to idempotent or idempotency-keyed operations.
- Always identify which layer timed out before adjusting any configuration.

## Official References

- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — HTTP/2 Upgrade Protocol Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html)
- [Jakarta Servlet 6.1 API — AsyncContext](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/asynccontext)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1)
- [Java SE — Statement.setQueryTimeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html#setQueryTimeout(int))
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
