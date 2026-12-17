# ConnectionPool, Dispatcher, and Concurrent Call Limits in OkHttp

## 1. The Problem: Why Does an HTTP Client Need Two Coordination Mechanisms?

An application may issue hundreds of HTTP calls at the same time. If every call opens a fresh socket, DNS/TCP/TLS handshakes inflate latency and consume resources. Conversely, if the application fires too many concurrent requests at a service capable of handling only a limited number, the server can become overloaded; growing queues, timeouts, and retries can then make matters worse.

OkHttp provides two components with distinct roles:

- **`ConnectionPool`** manages *retaining and reusing* eligible HTTP connections, particularly idle ones.
- **`Dispatcher`** manages *scheduling and limiting the number of asynchronous calls* made via `Call.enqueue(...)`, including both global client-wide and per-hostname limits.

This lesson belongs to the **OkHttp** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Within the scope of designing reliable HTTP clients for service-integrating applications, we will connect these two components with URIs, headers, methods, and responses, alongside configuring timeouts, retries, connection management, observability, and abnormal-network testing. Examples focus on OkHttp's Java API in package `okhttp3`, using Java 17 and APIs common across OkHttp 4.x/5.x. During real integration, verify APIs and default values against the **exact version in use**.

After this lesson, you will be able to:

1. Distinguish an *HTTP call* (call), a *physical connection* (connection), an *HTTP/2 stream*, and an *execution thread* (thread).
2. Explain why `ConnectionPool`'s idle-connection limit is not a concurrent-call limit.
3. Configure `Dispatcher.maxRequests` and `maxRequestsPerHost` for your workload and understand their exact scope.
4. Reuse `OkHttpClient`, close response bodies properly, and avoid blocking callback threads.
5. Configure timeouts, bound queues, monitor running/queued calls, and test overload scenarios.

## 2. Four Concepts That Must Not Be Equated

| Concept | Unit Counted | Role |
|---|---|---|
| `Call` | One OkHttp request execution, potentially spanning redirects/recovery | Created via `client.newCall(request)`; executed once via `execute()` or `enqueue()` |
| `Connection` | TCP/TLS connection (or connection to proxy) | Transports bytes; may be reused across multiple calls |
| HTTP/2 stream | One HTTP exchange over an HTTP/2 connection | Multiple streams can run concurrently on one connection, depending on peer and protocol |
| Thread | JVM execution thread | `execute()` blocks caller thread; `enqueue()` runs work/callbacks via dispatcher executor |

Because these measure different units, **10 running calls does not imply exactly 10 TCP connections**. With HTTP/1.1, multiple concurrent calls to the same host often require multiple connections; with HTTP/2, multiple streams can share a single connection. Thread counts do not always equal socket counts either.

Examples:

- 20 simultaneous HTTP/1.1 requests to one host may create multiple separate connections, depending on network policy and pool state.
- 20 HTTP/2 requests to the same host may use fewer connections thanks to multiplexing, though still subject to server-side stream limits.
- 20 `execute()` calls from 20 caller threads are **not** throttled by the dispatcher's `maxRequestsPerHost` in the way 20 `enqueue()` calls are.

All three situations can occur simultaneously inside one application.

## 3. Call Lifecycle: Where Does Dispatcher Act, and Where Does ConnectionPool Act?

```mermaid
flowchart TD
    A["Create Request and Call"] --> B{"Execution mode?"}
    B -->|"enqueue (async)"| C["Dispatcher: ready queue"]
    C --> D{"Global / per-host slot available?"}
    D -->|No| C
    D -->|Yes| E["Dispatcher executor runs call"]
    B -->|"execute (sync)"| F["Caller thread runs call"]
    E --> G["Interceptors, DNS, route, and transport"]
    F --> G
    G --> H{"Reusable connection in pool?"}
    H -->|Yes| I["Use eligible connection"]
    H -->|No| J["Open new connection: TCP/TLS"]
    I --> K["Send request, receive headers/body"]
    J --> K
    K --> L["App consumes and closes body"]
    L --> M["Connection may become idle and be retained"]
    M --> N["Pool eviction per policy"]
    L --> O["Async callback completes, releasing Dispatcher slot"]
```

This diagram illustrates a typical flow. In practice, once the response body closes, actual reuse still depends on connection health, HTTP version, mid-stream errors, and whether unread data can be discarded. For async calls, when the callback finishes also determines dispatcher slot release; the moments when the socket/connection and the dispatcher slot are released do not necessarily coincide.

## 4. ConnectionPool: Retaining Idle Connections for Reuse

### 4.1. What Does the Pool Store?

`ConnectionPool` tracks connections managed by OkHttp, both active and idle. A connection is eligible for reuse when its address, proxy, TLS/security attributes, and connection state match a new request. HTTP/2 includes *connection coalescing* across hostnames under strict certificate, address, configuration, and route conditions; never assume two hostnames share a socket merely because they resolve to the same IP.

Reuse reduces the cost of:

- DNS lookup and TCP connect for fresh connections.
- TLS handshakes and protocol negotiation.
- Continual socket creation and teardown.
- Latency for consecutive calls to the same upstream.

The pool **does not** turn a broken connection into a healthy one and cannot guarantee every call finds a reusable connection. DNS, proxies, network conditions, `Connection: close` headers, socket age, and security requirements can all force OkHttp to open a fresh connection.

### 4.2. Defaults and Three Core Parameters

In common OkHttp versions, `ConnectionPool` defaults to retaining up to **5 idle connections** with an idle keep-alive duration of **5 minutes**. This is an *idle-connection retention* policy and may vary across versions; verify against the source/Javadoc of your exact version.

```java
ConnectionPool pool =
    new ConnectionPool(8, 5, TimeUnit.MINUTES);

OkHttpClient client = new OkHttpClient.Builder()
    .connectionPool(pool)
    .build();
```

Meaning in this example:

- `8` is the **maximum number of idle connections retained**, not the total number of connections that can be open.
- `5, TimeUnit.MINUTES` is how long an **idle** connection is kept alive; it is not a request timeout.
- When idle connections exceed the limit or exceed the idle duration, the pool evicts older connections per its cleanup policy.
- Connections actively serving calls are not forcibly cut merely because `maxIdleConnections` is 8.

**Common mistake:** "`ConnectionPool(8, ...)` allows at most 8 concurrent requests." False. To limit concurrent asynchronous calls, use `Dispatcher`; to enforce an overall admission cap including synchronous calls, use a dedicated semaphore/executor/gateway layer.

### 4.3. Observing the Pool

Useful APIs:

```java
ConnectionPool pool = client.connectionPool();

int totalConnections = pool.connectionCount();
int idleConnections = pool.idleConnectionCount();

int nonIdleConnectionsApprox =
    totalConnections - idleConnections;
```

`nonIdleConnectionsApprox` gives an approximate snapshot of currently non-idle connections; it **does not** strictly equal the number of running requests. One HTTP/2 connection can serve multiple requests, and reading consecutive counters is not guaranteed to be an atomic snapshot.

`pool.evictAll()` closes and evicts **idle connections**, and is not a mechanism to cancel active running calls. Use it primarily in tests, resource lifecycle teardown, or deliberate operational interventions; never call it before every request, as doing so destroys connection reuse.

### 4.4. The Most Critical Requirement: Closing Response / ResponseBody

Once finished reading an HTTP response, the client must release resources by closing `Response` or `ResponseBody`. Leaving a response body open can keep the connection held, prevent effective reuse, and cause resource accumulation.

Proper synchronous example:

```java
Request request = new Request.Builder()
    .url("https://catalog.example/api/items/42")
    .get()
    .build();

try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("Unexpected HTTP status: " + response.code());
    }

    ResponseBody body = response.body();
    if (body == null) {
        throw new IOException("Expected a response body");
    }

    String json = body.string(); // Suitable only for size-bounded payloads.
    // Parse JSON, map to DTO, and continue processing.
}
```

`Response` implements `Closeable`, so it works with *try-with-resources*. `ResponseBody.string()` loads the body into memory; for very large responses, stream incrementally and enforce size limits rather than buffering everything into a String.

Never close responses only for 2xx statuses. **4xx/5xx errors, decode failures, and business exceptions must all pass through cleanup.** When a body is closed without being fully read, OkHttp may discard the connection rather than reuse it; closing is still required to prevent resource leaks.

## 5. Dispatcher: Coordinating Asynchronous Calls

`Dispatcher` manages the queue and execution of calls submitted via `enqueue()`. It dispatches work onto an `ExecutorService` managed by OkHttp or supplied by the application.

Two main limits (commonly defaulting to **64** and **5** in popular OkHttp releases):

| Setting | Purpose | Scope |
|---|---|---|
| `maxRequests` | Maximum **concurrent running asynchronous calls** in the dispatcher | Across all hosts using that dispatcher |
| `maxRequestsPerHost` | Maximum **concurrent running asynchronous calls** per hostname | Based on URL host, not per IP/port like a connection pool |
| Ready queue | Holds async calls awaiting a slot | Waits for slots; not a bounded load-admission queue |
| Executor | Runs async work and callbacks | May spawn threads; dispatcher limits do not equate to an absolute independent thread cap |

Example:

```java
Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(24);
dispatcher.setMaxRequestsPerHost(6);

OkHttpClient client = new OkHttpClient.Builder()
    .dispatcher(dispatcher)
    .build();
```

An enqueued request without an available slot sits in the ready queue until a slot opens, it is cancelled, or it expires under call timeout policy. **Dispatcher does not reject new calls by default merely because the queue grows long.** The application must design admission/backpressure limits if it wants to prevent thousands of calls from piling up in memory.

`maxRequestsPerHost` is keyed by URL **hostname**; different hostnames resolving to the same IP or sharing a proxy can still impose combined load on one physical system. It is not a rate limiter by IP, tenant, or account.

### 5.1. Simple Calculation Scenario

Suppose `maxRequests=10` and `maxRequestsPerHost=3`. Initially, the application calls `enqueue()` 12 times targeting the same `api.example`, with none finishing yet.

- At most **3** calls to that hostname run concurrently.
- The remaining **9** calls sit in the queue.
- Even though the global limit is 10, the 7 remaining slots cannot be used by a host already at its per-host cap of 3.
- Calls to other hostnames can still use those remaining global slots.

If each callback finishes in 250 ms and the server is fast enough, 12 calls to the same host would take roughly 4 rounds to complete, excluding jitter and other delays. This is an illustrative model, not a latency guarantee; slow callbacks, HTTP/2, retries, and timeouts all affect actual completion times.

### 5.2. execute() Is Not Throttled by These Async Limits Like enqueue()

`Call.execute()` is **synchronous**. It runs on the caller's thread while `Dispatcher` registers it for tracking and state management; `maxRequests` / `maxRequestsPerHost` primarily govern **scheduling `enqueue()` calls**.

```java
// If 30 different threads run this block simultaneously,
// Dispatcher.maxRequestsPerHost = 5 does NOT cap them at 5.
try (Response response = client.newCall(request).execute()) {
    consume(response);
}
```

Therefore, if a backend spawns 200 worker threads concurrently calling `execute()`, dispatcher async limits **do not protect downstream**. You must enforce concurrency caps around `execute()`, such as a semaphore, bulkhead, or a bounded worker/queue executor.

On Android, never call `execute()` on the UI/main thread. Use `enqueue()` or an appropriate background mechanism and marshal results back to the UI thread as needed.

### 5.3. When Is an Async Call Actually Considered Finished?

For `enqueue()`, the callback runs on a dispatcher thread; the dispatcher slot is typically released only once the callback returns, not the instant response headers arrive.

This causes two issues:

- Callbacks that read/parse huge payloads, run blocking database queries, or perform heavy CPU work hold dispatcher slots and stall other calls.
- Callbacks that forget to close the response body can keep the connection busy even after the callback finishes.

**Recommendation:** read, inspect status, and close the response body with `try-with-resources`; offload heavy processing to a dedicated executor when appropriate. If processing happens after closing the response, copy/extract the required bounded data first; never pass a closed `ResponseBody` to another thread.

Minimal callback example:

```java
client.newCall(request).enqueue(new Callback() {
    @Override
    public void onFailure(Call call, IOException failure) {
        // Classify network/timeout/cancel and record outcome.
        recordFailure(failure);
    }

    @Override
    public void onResponse(Call call, Response response) {
        try (Response ignored = response) {
            int status = response.code();
            ResponseBody body = response.body();

            String payload =
                body == null ? "" : body.string();

            // Hand size-bounded data off to next processing stage.
            handOffResult(status, payload);
        } catch (IOException readFailure) {
            // Body-read errors occurring inside onResponse must be handled here.
            recordFailure(readFailure);
        }
    }
});
```

`recordFailure` and `handOffResult` are illustrative helpers. `handOffResult` should be fast; blocking or heavy work belongs on another executor. `onFailure()` handles errors during OkHttp's call execution; do not assume exceptions thrown inside `onResponse()` automatically trigger `onFailure()`.

### 5.4. Dispatcher Counters

```java
Dispatcher dispatcher = client.dispatcher();

int queued = dispatcher.queuedCallsCount();
int running = dispatcher.runningCallsCount();
int maxGlobal = dispatcher.getMaxRequests();
int maxPerHost = dispatcher.getMaxRequestsPerHost();
```

In standard OkHttp Java APIs, `getMaxRequests()` and `getMaxRequestsPerHost()` are property accessors; in Kotlin, property syntax may differ. `queuedCallsCount()` reflects queued async calls; `runningCallsCount()` reflects calls tracked as running by the dispatcher, which may **include synchronous calls** depending on implementation details. Therefore, do not treat `runningCallsCount()` alone as proof that async limits were exceeded.

Point-in-time counter snapshots do not replace latency histograms or per-host call counts. To diagnose which host is saturating, add per-host metrics in the application adapter or detailed instrumentation.

## 6. How Do HTTP/1.1 and HTTP/2 Change the Call–Connection Relationship?

### 6.1. HTTP/1.1: Typically One Active Response per Connection

In typical HTTP/1.1 usage with OkHttp, a connection processes one request/response exchange at a time. Many parallel requests to the same host can require multiple TCP connections.

The pool retains idle connections afterward when eligible for reuse; a small `maxIdleConnections` does not prevent the client from opening active connections to serve higher concurrency.

### 6.2. HTTP/2: Many Streams Share One Connection

HTTP/2 supports multiplexing, allowing multiple request/response streams to coexist on a single connection. Consequently:

- 10 asynchronous calls can share one TCP/TLS connection if both server and client support it, route conditions match, and stream capacity remains available.
- `maxRequestsPerHost` remains the Dispatcher-layer policy coordinating async calls; it does not vanish simply because the socket speaks HTTP/2.
- Concurrent stream capacity also depends on peer-advertised limits and connection health.

If a dashboard shows `connectionCount()=1` with 6 running calls, that can be completely valid HTTP/2 behavior. **Never use socket count as a proxy for in-flight HTTP requests.**

### 6.3. Disambiguation Table

| Question | Component to Inspect |
|---|---|
| How many sockets are active or idle? | `ConnectionPool` and transport metrics |
| How many async calls are waiting for a slot? | `Dispatcher.queuedCallsCount()` |
| How many async calls may start concurrently? | `Dispatcher.maxRequests` and `maxRequestsPerHost` |
| Is a host handling too many concurrent transactions? | Application/downstream metrics, admission limits, covering both sync and async |
| How many streams are on an HTTP/2 connection? | Protocol/transport instrumentation, not inferred from `connectionCount()` |
| How long does a Call take from enqueue to completion? | `callTimeout`, end-to-end timing, and queueing latency |

## 7. Configuring a Shared OkHttpClient for the Application

Example creating a client with explicit async limits and timeouts:

```java
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

public final class CatalogHttpClientFactory {
    public static OkHttpClient create() {
        Dispatcher dispatcher = new Dispatcher();
        dispatcher.setMaxRequests(32);
        dispatcher.setMaxRequestsPerHost(8);

        ConnectionPool connectionPool =
            new ConnectionPool(10, 5, TimeUnit.MINUTES);

        return new OkHttpClient.Builder()
            .dispatcher(dispatcher)
            .connectionPool(connectionPool)
            .connectTimeout(500, TimeUnit.MILLISECONDS)
            .readTimeout(2, TimeUnit.SECONDS)
            .writeTimeout(2, TimeUnit.SECONDS)
            .callTimeout(4, TimeUnit.SECONDS)
            .build();
    }
}
```

In production, these numbers are **illustrative values**, not "optimal defaults." Determine peak load, host count, p95/p99 latency, upstream capacity, process resource limits, and deadline budgets.

Create the client once at startup and share it. `OkHttpClient` is designed to be shared across threads. Instantiating a new client per request fragments connection pools, dispatchers, and executors, increases socket/thread counts, and makes limits hard to enforce.

### 7.1. Using newBuilder for Client Variants

`OkHttpClient.newBuilder()` creates a builder seeded from the base client's configuration, typically sharing components such as the connection pool and dispatcher unless explicitly replaced.

```java
OkHttpClient shared = CatalogHttpClientFactory.create();

OkHttpClient slowReports = shared.newBuilder()
    .callTimeout(12, TimeUnit.SECONDS)
    .build();
```

In this example, both clients can share the pool and dispatcher, while `slowReports` applies a different deadline. Replacing `connectionPool(...)` or `dispatcher(...)` with new instances creates independent pooling/scheduling. Giving multiple separate dispatchers to the same downstream can push combined concurrency beyond what the team believes it capped.

Separating upstreams with distinct security requirements or quotas may justify independent clients/dispatchers; treat that as an intentional architectural decision, measured and managed under an overall resource budget.

### 7.2. Timeouts Cannot Be Replaced by maxRequests

| Setting | What It Limits | What It Does Not Replace |
|---|---|---|
| `maxRequests` | Concurrent running async calls in dispatcher | Timeouts, admission queue size, sync concurrency |
| `maxRequestsPerHost` | Concurrent running async calls per hostname | Per-second rate limiting, TCP connection limit, cluster-wide limit |
| `maxIdleConnections` | Idle connections retained by pool | Busy connection count, call count |
| `connectTimeout` | Time to establish a new TCP connection | Total call duration |
| `readTimeout` | Transport wait limit during reads | Total deadline including queueing and retries |
| `writeTimeout` | Transport wait limit during writes | Body size limits or business deadlines |
| `callTimeout` | Total span for one OkHttp call per API scope | End-to-end business deadline spanning multiple calls, DB, and external work |

`callTimeout` covers a call's phases including DNS, connect, request write, server processing, response read, and—for `enqueue()`—queueing wait before execution actually starts. It also spans redirects/recovery attempts within that same call. Check exact API/version semantics when choosing deadlines; timeout cancellation never proves the server did not process the request.

Example: `maxRequestsPerHost=5`, each request takes 700 ms, and 100 calls to the same hostname are enqueued. Later calls wait far longer even with short connect/read timeouts. `callTimeout` can expire while still waiting for a slot—a saturation symptom requiring admission control and load shedding.

## 8. The Dispatcher Queue Is Not Complete Backpressure

Dispatcher queues async calls exceeding its concurrency limits, yet an application can enqueue faster than calls complete. If arrival rate exceeds service rate for a sustained period, queued calls grow, consuming memory and inflating latency. **Do not treat this queue as a safe unbounded buffer.**

An approximate model using Little's Law:

\[
L = \lambda \times W
\]

In a stable system, `L` is the average number of requests in the system, `\lambda` is the average throughput (requests/second), and `W` is the average time in the system (seconds). For example, 100 requests/second with an average latency of 0.2 seconds corresponds to roughly 20 concurrent requests within that measurement scope. The formula alone does not dictate what `maxRequestsPerHost` should be, as tail latency, bursts, server quotas, and saturation also determine safe bounds.

For deliberate backpressure, add:

- **Admission limits:** accept only a bounded number of pending/running calls; reject early or shed load when exceeded.
- **Bulkheads/semaphores:** isolate quotas per upstream or tenant. Apply across both sync and async paths if enforcing a shared limit.
- **Bounded work queues:** throttle upstream producers or drop stale work that has lost value.
- **Rate limiters:** pace requests/second when an API enforces rate quotas; concurrency limits do not replace rate limits.
- **Deadlines/cancellation:** abort work whose caller has already given up; verify retry safety.
- **Circuit breakers and retry budgets:** avoid multiplying calls when an upstream is already overloaded.

Illustrative admission control before enqueueing:

```java
Semaphore permits = new Semaphore(40);

void submit(Request request) {
    if (!permits.tryAcquire()) {
        rejectOverloadedRequest();
        return;
    }

    try {
        client.newCall(request).enqueue(new Callback() {
            @Override
            public void onFailure(Call call, IOException error) {
                try {
                    recordFailure(error);
                } finally {
                    permits.release();
                }
            }

            @Override
            public void onResponse(Call call, Response response) {
                try (Response ignored = response) {
                    handleResponse(response);
                } finally {
                    permits.release();
                }
            }
        });
    } catch (RuntimeException submitFailure) {
        permits.release();
        throw submitFailure;
    }
}
```

This is a conceptual pattern using application-defined helpers. The semaphore caps calls admitted to this async layer (including those queued in the dispatcher), not per-hostname concurrency. Production code needs cancellation handling, lifecycle synchronization, and metrics for permits in use; callbacks must always terminate and release their permit.

If the application dispatches additional calls through other entry points bypassing `submit()`, the semaphore no longer represents a global cap. Centralize calls in a single adapter/gateway without bypass routes.

## 9. Choosing Limits Based on System Capacity

No single formula fits every project. A solid starting workflow:

1. **Measure demand:** request rate, bursts, hostname count, p50/p95/p99 latency, error rate, and retry rate.
2. **Measure downstream capacity:** server concurrency, quotas, rate limits, connection and thread pools.
3. **Set conservative initial limits:** client-wide `maxRequests`, per-dependency `maxRequestsPerHost`; add admission caps if a hard ceiling is needed.
4. **Run load tests:** ramp load incrementally while tracking queue length, timeouts, throughput, tail latency, CPU, memory, and sockets.
5. **Check HTTP version:** HTTP/2 multiplexing changes socket counts without eliminating server resource limits.
6. **Tune against SLOs:** raise concurrency only when throughput genuinely improves and latency/error stay within thresholds.
7. **Test failure modes:** simulate 429/503, slow bodies, and network resets; retries can multiply effective load.

### 9.1. Configuration Simulation Example

A service receives 120 requests/second targeting an upstream averaging 200 ms latency. Average concurrency sits near 24, though bursts go higher. Allowing only 5 async calls/host will build a long client queue even when the downstream still has headroom.

During load tests, try stepping `maxRequestsPerHost` from 5 → 10 → 20 while monitoring p95/p99 and error rates. If the server starts returning 503 or p99 spikes sharply at 20, **do not** keep raising the cap merely to shrink the client queue. Pick a safe threshold and address overload via admission control, caching, batching, or architectural adjustments.

These numbers illustrate how to test, not a claim that any given upstream handles 120 requests/second.

### 9.2. Why Must maxRequests Account for Multiple Hosts?

Suppose one client calls 4 upstreams, each able to handle 15 async calls. If `maxRequests=20`, all 4 hosts still share those 20 slots; one slow upstream can hog slots and starve the other three. When isolating multiple upstreams strictly, consider separate dispatchers/clients paired with process-wide resource bounds.

Conversely, setting `maxRequests=100` across 10 separate dispatchers hitting the same downstream makes the effective total limit very large. **Concurrency limits apply only within the scope of the shared dispatcher instance.**

## 10. How Do Slow Response Bodies, Cancellation, and Retries Affect Concurrency?

### 10.1. Response Bodies Determine Connection Lifetime

For large downloads or streaming responses, a connection remains busy for the entire duration the body is consumed. `execute()` typically returns once response headers are ready; the application still has to read and close the body. In async mode, the callback receives headers and continues reading the body, holding its dispatcher slot until the callback completes.

If a stream runs for several minutes, one call holds resources for a long time; configure dedicated concurrency limits, inactivity/heartbeat timeouts, and explicit cancellation when the caller disconnects.

### 10.2. Cancel Does Not Guarantee Server Rollback

`Call.cancel()` tells OkHttp to abort the call, potentially closing the associated stream or connection; a call can be cancelled while queued or mid-exchange. Yet if the server already received a POST and persisted data, client-side cancellation does not reverse that transaction.

For write operations, enforce idempotency keys or contract-based deduplication/reconciliation. Timeouts, cancellation, and retries do not replace business correctness.

### 10.3. Retries Increase Both Concurrency and Duration

OkHttp has built-in recovery for certain connection/route errors per transport policy. Applications may also implement higher-level retries. When multiple layers retry simultaneously, total attempts can exceed expectations.

When evaluating retries:

- Retry only contractually recoverable errors; never blindly retry 400/401/403/422.
- Check POST idempotency and request body replayability.
- Cap attempt counts and use jittered backoff.
- Keep retries inside the business deadline budget.
- Track both logical call count and network attempt count.
- Coordinate with concurrency limits so retries do not saturate the dispatcher/pool.

`Dispatcher` bounds scheduled async calls, not the total number of *network exchanges* triggered by redirects, transport recovery, or multi-layer retries.

## 11. Observing with EventListener, Metrics, and Tracing

Diagnosing slowness requires combining multiple signals.

### 11.1. Easy-to-Collect Counters

| Suggested Metric | Source | Meaning |
|---|---|---|
| `okhttp.dispatcher.queued` | `queuedCallsCount()` | Async calls currently waiting |
| `okhttp.dispatcher.running` | `runningCallsCount()` | Calls dispatcher currently tracks as running |
| `okhttp.pool.connections` | `connectionCount()` | Connections currently tracked by the pool |
| `okhttp.pool.idle` | `idleConnectionCount()` | Idle connections |
| HTTP call duration histogram | Adapter instrumentation | End-to-end time caller waits for outcome |
| Failure/timeout/cancel counts | Callback/exception/transport | Error rate and failure classification |
| Admission rejected count | Admission/bulkhead layer | Requests rejected before entering queue |
| Retry attempts | Retry handler | Extra load generated by retries |

`ConnectionPool` and `Dispatcher` expose instantaneous gauges; they do not directly report per-host queue wait times. Depending on setup, measuring queue delay requires instrumenting admission entry and execution start in application/transport hooks.

### 11.2. EventListener Captures Network Milestones

OkHttp's `EventListener` provides callbacks such as:

- `callStart`, `callEnd`, `callFailed`.
- `dnsStart` and `dnsEnd`.
- `connectStart` and `connectEnd`.
- `secureConnectStart` and `secureConnectEnd`.
- `connectionAcquired` and `connectionReleased`.
- `requestHeadersStart/End`, `responseHeadersStart/End`.
- `responseBodyStart/End`.

A call reusing a pooled connection **will not emit** new DNS/connect/TLS callbacks. One logical call may undergo multiple connect phases due to route fallback. Never interpret absent events as broken metrics.

Example listener measuring total call duration:

```java
final class TimingEventListener extends EventListener {
    private long startedNanos;

    @Override
    public void callStart(Call call) {
        startedNanos = System.nanoTime();
    }

    @Override
    public void callEnd(Call call) {
        long duration = System.nanoTime() - startedNanos;
        recordDuration("success", duration);
    }

    @Override
    public void callFailed(Call call, IOException failure) {
        long duration = System.nanoTime() - startedNanos;
        recordDuration("failure", duration);
    }

    private void recordDuration(String outcome, long nanos) {
        // Record histogram tagged by service, route template, and outcome group.
    }
}

OkHttpClient observed = client.newBuilder()
    .eventListenerFactory(call -> new TimingEventListener())
    .build();
```

Imports and the real recorder are omitted for brevity. Creating a **separate listener per call** avoids state races on a shared listener. Use `System.nanoTime()` for elapsed durations; never use wall-clock time for short intervals.

`callStart` fires early in the call lifecycle, so the gap until `connectStart` is not purely dispatcher queue wait—it can include interceptors, route selection, cache lookups, or connection reuse. To measure queue delay accurately, define explicit boundaries between submission and execution start matching your OkHttp version.

### 11.3. Tracing Must Not Leak Data

When instrumenting, keep label cardinality bounded:

- HTTP method.
- Approved upstream name/hostname.
- Route template, e.g., `/api/items/{id}`.
- HTTP status class.
- Outcome: success / HTTP error / network error / timeout / cancel.
- Retry count and duration.

Never put full URLs with user IDs/query strings, tokens, cookies, request bodies, or trace IDs in metric labels. Trace IDs belong in logs and distributed traces, not per-request metric time series.

## 12. Testing Concurrency and Connection Reuse

Tests must observe real HTTP client behavior rather than merely mocking a method returning a DTO. OkHttp offers MockWebServer to run a local HTTP server; packages and dependencies differ between 4.x and 5.x, so check the docs for your version. Testing true DNS/TCP/TLS failures may require fault injection or dedicated network tests.

### 12.1. Test Matrix

| Scenario | How to Set Up | What to Assert |
|---|---|---|
| 12 async calls to same host, per-host cap = 3 | Server blocks responses using latch/barrier | Initially at most 3 calls served; remaining calls queued |
| Two hostnames, small global limit | Issue concurrent calls to two servers | Total running async calls never exceeds global limit |
| Concurrent sync calls | Multiple threads calling `execute()` | Async limits do not block sync; requires separate semaphore |
| HTTP/1.1 connection reuse | Two sequential requests, read and close body | Healthy runs mostly reuse connection (verify via events/socket info) |
| Unclosed body | Keep first response open | Connection reuse/release degrades; leak warnings may appear |
| HTTP/2 multiplexing | HTTP/2 test server and concurrent requests | Multiple streams share one connection |
| Slow callback | Callback holds thread after headers | Dispatcher slot stays occupied until callback finishes |
| Large queue and short callTimeout | Enqueue many calls, slow server | Some calls time out/cancel while queued; queue drains after cleanup |
| Slow response body | Server sends headers early, body slowly | Timeouts/body lifecycle and metrics behave properly |
| Cancel queued call | Call not yet granted a slot | Callback receives cancellation error per policy; call does not succeed |
| Retry on 503 | Stub returns 503 then 200 per app policy | Attempt count bounded; overall deadline respected |
| TLS/DNS/TCP failure | Controlled test server/network setup | Transport failure classified properly, not mapped to HTTP 5xx |

### 12.2. Tests Independent of Fixed Sleeps

Reliable concurrency tests use `CountDownLatch` or barriers to pin waiting call states deterministically. Avoid assertions like "after exactly 100 ms there must be 3 running calls," as CI schedulers, CPU contention, and networking fluctuate.

Test outline for `maxRequestsPerHost`:

1. Create a dispatcher with `maxRequests=10`, `maxRequestsPerHost=2`.
2. Start a local HTTP server and hold the first two responses pending.
3. Enqueue five requests targeting the same hostname.
4. While the first two are held by the server, verify only two calls started and the rest remain queued.
5. Release one response, close its body, and let the callback finish.
6. Verify the third request starts and all responses eventually close.
7. Assert against server request counts and dispatcher counters; always enforce a max test timeout so CI never hangs.

Note: `MockWebServer` records requests once they actually hit the server over the network, so combining server counts with dispatcher counters distinguishes queued from running calls. To verify connection reuse, use `EventListener` or server-side connection sequence metadata; successful requests alone do not prove socket reuse.

## 13. Analyzing Three Common Incidents

### 13.1. Queue Grows While Pool Has Only a Few Connections

**Observation:** `queuedCallsCount()` climbs from 0 into the thousands while `connectionCount()` stays at 1–3. Possible causes include HTTP/2 multiplexing, `maxRequestsPerHost` set too low, or callbacks holding slots too long.

**Diagnosis:** inspect `maxRequests`, `maxRequestsPerHost`, negotiated protocol, call duration, active callback count, and response body sizes. Never conclude the pool lacks sockets solely from a low connection count.

**Remediation:** enforce admission caps, verify downstream capacity, and consider raising per-host limits after load testing if downstream has headroom. Move heavy CPU work out of dispatcher callbacks.

### 13.2. High Connection Count and Leak Warnings

**Observation:** connections are not released, socket count climbs with traffic, and logs warn about unclosed response bodies.

**Diagnosis:** audit every success, error, and exception branch—especially early returns on non-2xx HTTP statuses. Inspect streaming paths, body-reading interceptors, and async callbacks.

**Remediation:** enforce `try-with-resources` at response-reading boundaries, consume/close bodies properly, and avoid holding stream references beyond their intended lifecycle. Do not expect `evictAll()` to fix leaked active connections.

### 13.3. Raised maxRequests Yet Requests Still Time Out

**Observation:** global/per-host limits were increased, yet timeouts persist or p99 worsens.

**Likely causes:** downstream saturation, bottleneck outside the pool/dispatcher, network read/write stalls, excessive retries, DNS/TLS errors, or slow server response bodies.

**Remediation:** inspect EventListener/traces to isolate connect/TLS/header/body delays and error distributions; tune to true downstream capacity. If the upstream is already saturated, raising concurrency piles up more waiting requests and slows recovery.

## 14. Misconceptions to Avoid

1. **"A pool of 5 connections means at most 5 calls run."** False: that limits idle retention, not active connections.
2. **"maxRequestsPerHost=5 applies to execute() too."** False: it coordinates async `enqueue()` calls; sync concurrency needs its own control.
3. **"Adding threads increases throughput endlessly."** False: bandwidth, server capacity, CPU, sockets, and deadlines remain finite.
4. **"HTTP/2 allows unlimited requests on one socket."** False: stream limits and resource caps apply on both client and server.
5. **"Once a callback receives a response, the call is immediately freed."** False: callback execution and body lifecycle still hold resources.
6. **"Just increase maxIdleConnections to stop timeouts."** False: that only adjusts idle connection retention.
7. **"The dispatcher queue rejects excess calls automatically."** False: application-level admission/backpressure is required.
8. **"Creating many fresh OkHttpClients improves pooling."** Usually the opposite: splitting pools and dispatchers destroys reuse and complicates load limits.
9. **"EvictAll cancels every running request."** False: it primarily clears idle connections.
10. **"Cancellation proves the server never ran the POST."** False: use idempotency and reconciliation.

## 15. Pre-Production Checklist

- [ ] Share one or a deliberate small set of `OkHttpClient` instances across the application lifecycle.
- [ ] Never create a new client, pool, or dispatcher per request.
- [ ] Distinguish and measure `Call`s, connections, HTTP/2 streams, and threads.
- [ ] Choose `maxRequests` and `maxRequestsPerHost` based on load testing and upstream capacity.
- [ ] Enforce separate concurrency bounds on all `execute()` paths where needed.
- [ ] Implement admission control / backpressure to prevent unbounded queue growth.
- [ ] Close every response body across all branches, including 4xx/5xx and exceptions.
- [ ] Keep callbacks short; never run heavy blocking tasks on dispatcher threads.
- [ ] Configure connect, read, write, call timeouts, and overall business deadlines appropriately.
- [ ] Bound retries safely with idempotency to avoid amplifying load.
- [ ] Collect queued/running call gauges, pool idle/total counts, latency histograms, and error metrics.
- [ ] Never include URLs with sensitive data, tokens, or bodies in metrics/logs.
- [ ] Test HTTP/1.1, HTTP/2, slow servers, slow bodies, cancellation, and network failures.
- [ ] Verify behavior under sudden concurrency spikes and downstream recovery.

## 16. Self-Check Exercises

1. What does `ConnectionPool(5, 5, TimeUnit.MINUTES)` actually cap? Can an application have 20 active connections at once?
2. One host receives 12 `enqueue()` calls with global=10 and per-host=3. Initially, how many calls run and how many wait? Why?
3. Under HTTP/2, why can `connectionCount()` be 1 while many requests are running?
4. If 100 threads call `execute()`, does `maxRequestsPerHost=5` protect the upstream from 100 concurrent requests? What additional layer is needed?
5. A callback receives headers and then runs a 5-second JSON processing task. What happens to the dispatcher slot and connection?
6. When a pool has many idle connections yet requests still time out, which components should you inspect before raising `maxIdleConnections`?
7. Why should call deadlines account for dispatcher queue wait and retries? If a POST times out, can you conclude the server did not persist data?
8. Design a test proving per-host limits work without relying on fixed `Thread.sleep(100)`.
9. If you create 5 OkHttpClients with 5 separate dispatchers, each having `maxRequests=64`, is the process-wide limit still 64 calls?
10. Explain the differences between `queuedCallsCount()`, `runningCallsCount()`, `connectionCount()`, and `idleConnectionCount()`.

## 17. References

- **OkHttp — Official Source Repository:** source code, releases, samples, and versioned docs. https://github.com/square/okhttp
- **OkHttp — Official README:** client reuse principles, connections, and Java/Kotlin integration. https://github.com/square/okhttp/blob/master/README.md
- **OkHttp — Dispatcher API:** configuring `maxRequests`, `maxRequestsPerHost`, and tracking queued/running calls. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-dispatcher/
- **OkHttp — ConnectionPool API:** retaining idle connections, `connectionCount`, `idleConnectionCount`, and `evictAll`. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-connection-pool/
- **OkHttp — Connections:** HTTP/1.1, HTTP/2, and connection reuse principles. https://square.github.io/okhttp/features/connections/
- **OkHttp — EventListener:** DNS, connect, TLS, request, response, and call lifecycle milestones. https://square.github.io/okhttp/features/events/
- **OkHttp — MockWebServer:** HTTP test server and network behavior testing. https://github.com/square/okhttp/tree/master/mockwebserver3
- **RFC 9113 — HTTP/2:** multiplexing and stream mechanisms. https://www.rfc-editor.org/rfc/rfc9113

**Remember:** `ConnectionPool` governs *which connections are retained for reuse*; `Dispatcher` governs *which asynchronous calls receive execution slots*; the application still needs *admission limits, deadlines, cleanup, and observability* to protect integrated systems against heavy load and network faults. Exact defaults and signatures can vary across versions; verify against the OkHttp version your project actually uses.
